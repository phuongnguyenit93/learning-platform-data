# Pre-Migration Inventory of Repositories, Users, Permissions, and Integrations

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, development teams organize their work through workspaces, projects, Git repositories, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls. When moving Bitbucket to a Cloud workspace, another Data Center cluster, or a new server, copying Git objects is only part of the job.

A successful migration must preserve required data, restore identities and access permissions accurately, re-establish integrations, and verify that teams can continue to review, build, release, and audit changes after cutover.

This lesson guides you through **pre-migration inventory**. The focus is turning the source environment into a catalog that can be reconciled against target capabilities and against the scope that the migration tool actually supports.

After this lesson, you will be able to:

1. Distinguish the three common migration paths: Data Center to Cloud, Data Center to Data Center, and moving a Data Center installation to another server.
2. Catalog projects, repositories, branches, tags, forks, Git LFS, submodules, PRs, and collaboration data.
3. Inventory users, groups, external directories, service accounts, project/repository permissions, branch restrictions, and exemptions.
4. Map webhooks, CI/CD, Pipelines, runners, build statuses, Marketplace apps, custom plugins, Jira/Bamboo links, and automation.
5. Identify which data is migrated, which data is not migrated, and which data must be manually recreated for each target.
6. Detect name, email, group, and repository slug conflicts, size limits, personal data, and privilege escalation risks.
7. Build an inventory with owner, evidence, disposition, mapping, and verification status.
8. Use pre-migration checks, test migrations, rehearsals, and cutover checklists to reduce data discrepancies.
9. Establish a post-migration comparison baseline and criteria for proceeding, stopping, or rolling back.

> **Scope:** The content uses Bitbucket Data Center and Bitbucket Cloud as primary examples. Details about Bitbucket Cloud Migration Assistant (BCMA) and Data Center Migration vary by version, workspace type, and tool updates. As of **15/12/2026**, use the pre-migration report of your exact BCMA version, the documentation corresponding to the running Data Center version, and Atlassian's confirmation as the final authority. Projects, repositories, users, URLs, and figures in examples are fictional. Do not perform cutover or change production permissions during hands-on exercises.

## 1. Why Inventory Before Migrating?

### 1.1. Migration Means Moving the Entire Workflow

A Git repository may contain all commits, branches, and tags, yet the team still cannot work if:

- Users cannot sign in or have not been invited to the target workspace.
- Group membership changes cause developers to lose access or gain unintended permissions.
- Branch restrictions, merge checks, or default reviewers are not recreated.
- Webhooks keep calling old URLs or use revoked secrets.
- Pipeline YAML exists in Git, but variables, deployment environments, runners, and credentials have not been configured at the target.
- Git LFS objects, submodule URLs, fork relationships, or PR attachments are missing at the target.
- Marketplace apps and app-generated data are not migrated.
- Jira/Bamboo links, build statuses, audit evidence, or release automation fail to work.

Therefore, the inventory must cover **data, configuration, identities, permissions, integrations, operations, and ownership**.

### 1.2. Four Questions for Each Object

For every repository, user, group, permission, or integration, answer four questions:

1. **What exists at the source?** Record the ID, name, owner, scope, status, count, and evidence.
2. **What does the target support?** Cross-check features, limits, schema, version, and migration tool.
3. **Where will the object go?** Migrate with the tool, recreate manually, replace with a Cloud service, archive, or retire?
4. **Who verifies it?** Assign an owner and a post-migration verification method.

Do not record secrets, tokens, or passwords in the inventory. Record the credential type, owner, scope, secure storage location, rotation schedule, and the person responsible for reissuing it.

### 1.3. Three Target Paths Do Not Share One Plan

~~~text
Source: Bitbucket Data Center
        |
        +-- Target A: Bitbucket Cloud
        |      Primary tool: Bitbucket Cloud Migration Assistant
        |      Must assess Cloud features, workspace, users/groups,
        |      permissions, app gaps, and service configuration.
        |
        +-- Target B: Another Bitbucket Data Center
        |      Tool: Data Center Migration export/import
        |      Must inventory users/directory, permissions, Git, PRs,
        |      attachments, LFS, and settings not exported/imported.
        |
        +-- Target C: New server/hosting, same Data Center installation
               Work: move database, BITBUCKET_HOME,
               installation, configuration, network, and service identity.
~~~

| Path | Goal | Items Requiring Special Inventory |
| --- | --- | --- |
| Data Center → Cloud | Move to Cloud service and workspace | Cloud readiness, user/group mapping, feature gaps, app replacement, secrets, and settings to recreate |
| Data Center → Data Center | Consolidate instances or move projects/repositories | Unified user directory, project/repo permissions, Git/PR/attachments, LFS, and excluded configurations |
| Data Center → another server | Move infrastructure while keeping installation | Database, BITBUCKET_HOME, installation, version, filesystem, certificates, network, and config |

**Do not use BCMA's "what gets migrated" list to plan a Data Center-to-Data Center migration.** The two tools have different data scopes.

## 2. Define Scope, Owners, and Target Architecture

### 2.1. Specify Source and Target

Create a migration charter record with at least:

| Field | Example |
| --- | --- |
| Migration ID | BB-MIG-2026-01 |
| Source | Bitbucket Data Center, production |
| Source version/build | 10.x.y / build number |
| Target | Bitbucket Cloud workspace or Data Center instance |
| Target version/plan | Cloud Standard/Premium or Data Center version |
| Migration path | BCMA / Data Center Migration / host move |
| Scope | Project keys, repositories, users, groups |
| Exclusions | Sandbox, archived repos, personal repos, legacy integrations |
| Business owner | Product/platform owner |
| Technical owner | Bitbucket administrator |
| Security owner | Identity/security lead |
| CI owner | Build/release platform team |
| Planned window | Date, time, and timezone |
| Downtime target | Acceptable downtime |
| Rollback authority | Decision-making authority |
| Source retirement date | Planned date for read-only/retiring source |

### 2.2. Identify Migration Type Before Detailed Inventory

- If moving to **Cloud**, determine whether the workspace belongs to an Atlassian organization or is a personal workspace; group and permission migration have specific limitations.
- If moving to **another Data Center instance**, determine whether to use Data Center Migration export/import or only a host move.
- If only changing servers or hosting providers, there is no need to recreate projects/repos as a logical migration; you must accurately transfer the database, BITBUCKET_HOME, installation, and configuration.
- If consolidating multiple sources, define mappings for project keys, repository slugs, user identities, and colliding group names.

### 2.3. Build a RACI Matrix

Legend: **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed.

| Task | Bitbucket admin | Repo owner | IAM/Directory | Security | CI/Platform | Migration lead |
| --- | --- | --- | --- | --- | --- | --- |
| Finalize scope | R | C | C | C | C | A |
| Repository inventory | A/R | R | I | I | C | C |
| User/group mapping | C | I | A/R | C | I | C |
| Permission mapping | A/R | C | R | C | I | C |
| App/webhook inventory | A/R | R | I | C | R | C |
| Secret rotation | C | I | C | A | R | I |
| Test migration | R | R | R | C | R | A |
| Cutover | R | C | R | C | R | A |
| Acceptance | C | A/R | C | C | R | A |
| Source retirement | R | C | C | A/C | C | A |

Every project/repository must have an actual owner who validates data and workflows after migration.

## 3. Inventory Projects and Repositories

### 3.1. Project Inventory

For each project, record:

- Project key, name, description, URL, and status.
- Project owner/admin and responsible team.
- Repository count and total size.
- Default branch conventions and branching model.
- Project permissions: users, groups, and public/default access if enabled.
- Branch permissions and project-level scope.
- Project links, Jira/Bamboo integrations, and related applications.
- Repository creation policy, naming conventions, and archive/retention rules.
- Applicable project-level webhooks, hooks, or automation.
- Criticality tier: Critical, Standard, Sandbox, or Retired.

A project key may be referenced in links, scripts, CI variables, REST APIs, and external apps outside Bitbucket. If changing a key or project slug, all these references must be audited.

### 3.2. Repository Inventory

Each repository needs a dedicated record:

| Field | Details to Record |
| --- | --- |
| Project key | Project containing the repository |
| Repository ID | Internal ID at the source |
| Repository name/slug | Display name and slug |
| Description | Description and purpose |
| Owner/team | Responsible team |
| Visibility | Private/public or access scope |
| Default branch | Default branch |
| Repository size | Git objects and LFS size separately |
| Branch count | Total branches and key branches |
| Tag count | Number of tags/releases |
| Commit count | Number of reachable commits |
| Fork relationships | Parent/child and PRs from forks |
| LFS | Enabled or not, size, and object count |
| Submodules | URLs and dependency repositories |
| PR status | Open, merged, declined, and counts |
| Repository permissions | Users, groups, access keys |
| Branch permissions | Rules, matchers, and exemptions |
| Merge checks | Inherited/override and configuration |
| Default reviewers | Users/groups |
| Webhooks | Destination URL, events, owner |
| Build statuses | Build keys, CI source |
| Marketplace apps | App, version, data owner |
| Hooks/scripts | Server-side, repository-level, automation |
| Retention | Keep, archive, retire |
| Migration disposition | Migrate, recreate, replace, archive |

### 3.3. Do Not Check Only Git Size

Distinguish between data types:

- **Git object database:** commits, trees, blobs, tags, and refs.
- **Git LFS:** binary objects outside the Git object database.
- **Pull request data:** metadata, comments, tasks, reviewers, attachments, and activity.
- **Repository configuration:** permissions, branch restrictions, webhooks, default reviewers, merge checks.
- **External data:** CI artifacts, package registries, container images, Jira issues, app databases, and build reports.

A repository with a small Git size may still have many LFS assets or PR attachments requiring a separate plan.

### 3.4. Inspect Branches, Tags, and Refs

In an authorized clone:

~~~bash
# List remote branches and tags.
git ls-remote --heads --tags origin

# Count existing local/remote refs.
git for-each-ref --format="%(refname)" refs/heads refs/remotes

# List tags.
git tag --list

# Count commits reachable from refs in the clone.
git rev-list --count --all

# Check local object database size.
git count-objects -vH
~~~

These commands help reconcile Git refs and object data, but do not automatically inventory project permissions, PRs, webhooks, or LFS storage. Note clearly that these metrics come from a local clone, not a server-wide report.

### 3.5. Inspect Git LFS

~~~bash
# List files tracked by Git LFS.
git lfs ls-files

# Check attributes associated with a file.
git check-attr filter -- path/to/large-file.bin

# View LFS configuration in the local clone.
git lfs env
~~~

Record whether LFS is enabled on the repository, file patterns in `.gitattributes`, total size/object count, LFS storage endpoint, credentials/service accounts, objects needed for builds/releases, and how LFS will be exported/imported.

**Do not assume Git migration transfers LFS objects.** Atlassian explicitly states that BCMA requires manual Git LFS migration afterward; Data Center Migration export/import also requires a separate LFS procedure.

### 3.6. Inspect Submodules

~~~bash
git submodule status --recursive
git config --file .gitmodules --get-regexp path
git config --file .gitmodules --get-regexp url
~~~

For each submodule, record: repository URL/owner, pinned commit SHA, read permissions/authentication, SSH/HTTPS, dependency on source hostname/context path, and whether the URL needs updating after the move.

The `.gitmodules` file does not update URLs automatically just because the repository was migrated. Submodule URLs must be inspected and fixed according to plan.

### 3.7. Forks and PRs from Forks

The fork graph can affect PR source branches, permissions, and review history.

Record the parent repository, all forks, owners, visibility, open PRs from forks, CI/webhooks attached to forks, and commits not yet in upstream.

With BCMA, forked repositories can be migrated, but the fork parent association may be lost and the repository is treated as a standalone repository. Atlassian recommends resolving open PRs from forks prior to migration to avoid losing associations or collaboration data.

With Data Center Migration, fork hierarchies are included in the preview and migrated in full according to documentation. Do not apply this conclusion to BCMA.

## 4. Inventory Pull Requests and Collaboration History

### 4.1. Pull Request Inventory

Record per repository: PR ID/URL, title/description, source branch/fork, target branch, status, author/reviewers, approvals, comments, inline/file comments, tasks, attachments, build statuses/Code Insights, Jira links, creation/update dates, and responsible owner.

### 4.2. Handle Open PRs

Atlassian recommends completing and merging or closing open PRs before moving from Bitbucket Server/Data Center to Cloud. This ensures new PRs are created directly in Cloud after cutover.

Before closing or migrating PRs:

1. Identify whether the PR has a source branch in a fork.
2. Check for unpushed commits or critical review comments.
3. Ask the owner to decide whether to merge, decline, close, or keep it.
4. Save necessary links and evidence.
5. Confirm that the target branch will exist at the destination.
6. Mark the disposition in the inventory.

Do not automatically close PRs just to make the migration report look cleaner. PRs are part of collaboration history and may carry technical decisions.

### 4.3. Compare PR Behavior by Target

| Component | BCMA to Cloud | Data Center Migration to DC |
| --- | --- | --- |
| PR title/description/status | Within migration scope | Yes |
| Code diff | Yes | PR metadata is migrated |
| Comments/tasks | Yes, though nested comments/tasks may appear flattened | Comments included; task support must be verified by version |
| Authors/reviewers | Metadata included | PR user info included |
| PR attachments | No | Included in supported entities table |
| PR activity feed | No | Not an overall preservation target |
| Fork relationship | Repository may become standalone, losing association | Fork hierarchy is previewed and migrated in full |
| Local uncommitted changes | No | Not included in Git/PR export |

BCMA may flatten nested comments/tasks; some comments that do not display as expected may be under outdated comments. PR review must be included in user acceptance testing.

## 5. Inventory Users and Identities

### 5.1. User Inventory

For each user, record source username/account ID, display name, email and verified/valid status, active/inactive/deleted state, external directory/IdP, group memberships, global/project/repository permissions, PR authorship/reviewer activity, commit authorship/committer mapping, service account vs. human account, owner/manager, and disposition.

Do not include passwords, API tokens, app passwords, or private SSH keys in the table.

### 5.2. Email and Username Mapping

For Cloud migrations, BCMA preflight checks that active users have unique and valid emails. Users with invalid emails can be migrated as inactive users if the corresponding option is selected.

Prepare to fix invalid/duplicate emails, verify domains, define a managed account/domain claim strategy, check existing Cloud accounts, map source username → Cloud account, handle duplicate or ownerless accounts, and address former employees who remain authors/reviewers on old PRs.

Do not use an identical email as the sole proof that two accounts belong to the same person. Verify account identity through IAM procedures.

### 5.3. User Directories and Data Center Migration

When moving Data Center to Data Center using Data Center Migration:

- User identities are not exported/imported as a standalone user list.
- Project/repository permissions are migrated and matched by **username**.
- Atlassian recommends connecting source and destination to the same user directory prior to migration.
- If a username does not exist at the destination, permissions may not be migrated and the import will log a warning.
- If the same username belongs to two different people due to different directories, permissions may be granted to the wrong person.

Therefore, user directory mapping is a critical security item, not merely a post-migration convenience step.

### 5.4. Service Accounts

Inventory accounts used by CI/CD, webhook consumers, repository automation, release bots, deployment tools, mirroring/replication, backup/monitoring, and custom scripts.

Record the owner, purpose, scope, repository/project, token/key reference, rotation date, expiry, and secret storage location. Create new credentials at the target following least privilege; do not copy private keys or tokens into the inventory.

## 6. Inventory Groups and Membership

### 6.1. Group Inventory

For each group, record group name/key, source directory/IdP, member count, nested group relationships, owners/admins, global/project/repository permissions, branch permission exemptions, service accounts, product access outside Bitbucket, and destination group mapping.

Groups with the same name but different memberships can create unintended new access permissions during migration.

### 6.2. Group Name Collision Risk on Cloud

BCMA may merge membership into an existing Cloud group with the same name. For example:

~~~text
Source:
  Group platform-dev:
    Alice
    Bob

Target already has:
  Group platform-dev:
    Bob
    Carol

After migration:
  Group platform-dev:
    Alice
    Bob
    Carol
~~~

A newly added user in the group may receive permissions in products or repositories they did not have before migration. Atlassian warns that this situation can grant users additional product/feature access.

Before migration, export memberships at both source and target; compare group names/casing/naming conventions; detect groups with matching names but different purposes; decide whether to rename, merge, or create new groups; audit app access and permissions post-merge; and obtain Security/IAM sign-off for sensitive groups.

### 6.3. When Syncing Groups via IdP

If Cloud already syncs users/groups from an IdP, Atlassian guidance advises considering:

- Selecting **Do not migrate groups**.
- Selecting **Migrate permissions for all users and groups** if permissions still need to be transferred.

BCMA will handle permissions for groups that already exist on Cloud with the same name in the corresponding case. Check IAM policies and group memberships before choosing; do not let BCMA create a group colliding with IdP-managed group provisioning without a plan.

### 6.4. Permission Groups to Classify

| Group Type | Example | Checks |
| --- | --- | --- |
| Platform admins | bitbucket-admins | Who is the owner? Is there a break-glass admin? |
| Project admins | core-project-admins | Which projects and what permissions? |
| Developers | payments-dev | Which repos have write access? |
| Reviewers | security-reviewers | Are there default reviewers or merge rules? |
| Release managers | release-managers | Are there branch restriction exemptions? |
| Automation | ci-bots | Which credentials and what scope? |
| External collaborators | partner-team | Contract, expiry, and access scope |

## 7. Inventory Permissions and Policies

### 7.1. Permission Layers

Record separately: global permissions, project permissions, repository permissions, branch permissions/restrictions, default reviewers/reviewer groups, merge checks, required builds, Code Insights merge checks, public/anonymous access, access keys/deploy keys, personal repository access, and service account exemptions.

Do not collapse everything into a single "Access" column. The same user may have Read at the project level but Write on one repository, or be blocked from pushing to `main` by a branch restriction.

### 7.2. Permission Matrix

Example:

| Identity | Project | Repository | Permission | Branch Restriction | Owner |
| --- | --- | --- | --- | --- | --- |
| group core-dev | CORE | orders-api | Write | No direct push to main | Core lead |
| group core-reviewers | CORE | orders-api | Read | Reviewer policy | Core lead |
| group release-managers | CORE | payments-api | Write | Conditional release exemption | Release owner |
| svc-ci-orders | CORE | orders-api | Write/API scope | Update approved refs only | CI owner |

### 7.3. Branch Restrictions and Merge Policies

Inventory each rule: project or repository level; branch name/pattern/branching model; Prevent changes without a pull request; Prevent rewriting history; Prevent deletion; Prevent branch creation (if supported by version); Prevent all changes; user/group/access-key exemptions; merge checks/required builds; and project inheritance or repository override.

Do not assume policies transfer intact to Cloud or DC. BCMA has a separate option to migrate branch permissions/branching models in certain workspaces; repository settings such as default reviewers, webhooks, merge checks, and build statuses remain in the group requiring recreation/reconciliation. Verify each item in the migration plan report.

### 7.4. Post-Mapping Permission Testing

| Source Identity | Target Identity/Group | Expected Access | Effective Access Test | Status |
| --- | --- | --- | --- | --- |
| user-a | cloud-account-a | Read orders-api | Login + browse | Pending |
| core-dev | cloud-core-dev | Write feature branches | Push test branch | Pending |
| svc-release | target-release-bot | Release scope only | API/SSH test | Pending |
| former-user | Inactive/no target access | No active access | Verify denied | Pending |

Test both **allowed** and **denied** cases. Testing only with an Admin user will not catch overly broad Write permissions.

## 8. Inventory Integrations and Automation

### 8.1. Webhooks

For each webhook, record webhook ID/owner, project/repository scope, destination URL, event types, authentication method, secret reference (never the value), TLS certificate/CA requirements, IP allowlist/network route, retry/timeout/delivery logs, consumer owner, and post-migration test method.

Webhooks may call Jenkins, Bamboo, Slack, deployment services, security scanners, or internal systems. If URLs or DNS change, events may be sent to old hosts or blocked by firewalls.

BCMA does not migrate repository webhook settings per the non-migrated data list. With Data Center Migration export/import, webhooks are also not included in migrated entities. Prepare a recreation list and test events after cutover.

### 8.2. CI/CD and Build Statuses

Inventory Bitbucket Pipelines YAML files and branch/tag triggers, Bamboo/Jenkins/CI server links, build status keys and commit associations, required build checks, build variables and secured variables, deployment environments/permissions, runner labels/workspace/repository scope, runner host OS/image/network/cache/disk, service accounts/SSH keys/API tokens/secret stores, build artifacts/package/container registries, OIDC trust/deployment credentials/cloud roles, scripts referencing Bitbucket base URL/project key/repo slug/REST API, and webhook events triggering builds.

**Pipeline YAML stored in Git** can travel with the repository Git data. However, do not infer that variables, secret values, runner registrations, deployment environments, build statuses, or CI server configurations are automatically migrated.

### 8.3. Marketplace Apps and Custom Plugins

For each app/plugin, record name/vendor/version/license, project/repository/global scope, business function, app-generated data, dedicated database/external storage, API/webhook dependencies, Cloud equivalent/alternative, export/import capability, vendor support contact, compatibility with target version, and data retention/decommission steps.

BCMA does not migrate Marketplace app data. With Data Center Migration export/import, third-party plugins and their data are also not transferred by default. Some vendors provide separate APIs or export/import procedures; verify directly with the vendor.

### 8.4. Atlassian Application Links and Issue Tracking

Record Jira/Bamboo base URLs and application links, OAuth/application link credentials, project/repository links, Smart Commits/commit issue keys, PR issue links, build status publisher, Jira issue tracker integration, user identity mapping between Bitbucket and Jira, bidirectional webhooks/automation, and service accounts/permission scopes.

Data Center Migration export/import does not migrate linked Jira issues per the unsupported entities list. For Cloud, Bitbucket's issue tracker/wiki are not supported in Atlassian-administered workspaces; wikis are separate repositories that can be cloned/exported, while issues need to be exported or moved to Jira as planned.

### 8.5. SSH Keys, Access Keys, Tokens, and Secrets

Inventory metadata only; do not export secret values:

| Credential Type | Where Used | Action Required |
| --- | --- | --- |
| User SSH key | Git clone/push | Users generate/register new keys at target |
| Repository access key/deploy key | Read-only automation | Recreate with owner and least-privilege scope |
| HTTP access token | REST/API/automation | Create new token with supported scope |
| CI service credential | Pipeline/runner | Reissue via secret manager |
| Webhook secret | Webhook consumer | Rotate and sync with consumer |
| OAuth/app link credential | Jira/Bamboo/custom app | Recreate integration |
| Signing key | Signed commits/tags | Verify key ownership and trust chain |

Do not copy private keys, access tokens, passwords, or webhook secrets into inventory files, CSVs, tickets, or chat. Use a secret manager and a rotation procedure.

## 9. Inventory Platform, Storage, and Network

### 9.1. For Data Center

Record Bitbucket version/build and installed apps, operating system/Java/runtime/database version, database engine/size/backup/connection settings, BITBUCKET_HOME path/size/filesystem/ownership, shared/local home and repository storage, Git repository count/size, LFS storage and attachments, search/indexing data, cluster nodes/load balancer/reverse proxy/context path, SSH/HTTP(S) ports/base URL/certificates/DNS, external directories/LDAP/SSO/group sync, SMTP/notifications/outbound network/proxy, backup/restore time/RPO/RTO, Mirrors/Mesh/replication topology, and scheduled jobs/hooks/scripts/cron/monitoring.

### 9.2. For Cloud

Record Atlassian organization/workspace ownership, Cloud plan/user licensing, workspace/repository naming constraints, security/compliance/data residency, SSO/Atlassian Guard/IdP/SCIM, API token/SSH authentication policy, IP allowlisting/network egress, repository size/LFS quotas under the current plan, Pipeline build minutes/concurrency, runner capacity/location, workspace/repository variables/deployment environments, Marketplace Cloud apps/license costs, and audit/retention requirements.

Do not copy limits from an old article into a sizing sheet. Use the preflight report and current Cloud plan limits at the time of migration.

### 9.3. For Moving a Data Center Server

Cross-check target: supported OS/database/hardware; new database created and configured; BITBUCKET_HOME and storage permissions; app installation directory/version; bitbucket.properties/database connection/base URL; DNS/reverse proxy/TLS/SSH fingerprints/ports; external directory availability; local System Administrator account to prevent lockout if external directories are unreachable; hook file executable permissions, especially when moving from Windows to Linux/Mac; and backup/archive/restore tests and outage window.

Atlassian outlines moving Data Center to another server in stages: preparation, moving data/database, moving installation and updating BITBUCKET_HOME, then updating bitbucket.properties if the database was exported/imported.

## 10. Data Differences by Migration Path

### 10.1. Data Center → Bitbucket Cloud via BCMA

BCMA can migrate:

- Git repository information including branches, tags, and commits.
- PR title, description, status, diff, comments, tasks, authors, and reviewers.
- User accounts based on selections in the migration plan.
- Groups, permissions, and branch permissions/branching models under conditional options for Atlassian-administered workspaces.

BCMA does not automatically transfer all repository and user configurations. Atlassian's current list specifies items that are not migrated or require separate handling:

- Git LFS objects: migrate manually afterward.
- Fork association: forked repositories may migrate as standalone repositories and lose their link.
- Submodule URLs/configuration: must be updated manually.
- PR attachments and PR activity feed.
- Open uncommitted changes on developer machines.
- Personal repositories (should be moved into regular projects beforehand).
- Repository settings such as default reviewers, webhook management, merge checks, and build statuses.
- User metadata such as settings, avatars, passwords, timezones, SSH keys, and app passwords.
- Marketplace app data.
- Project settings; project permissions depend on workspace type and migration options.
- Bitbucket Wiki/Issue Tracker in Atlassian-administered workspaces; wiki is a separate repo, while issues must be exported/moved via another process.

**Nuance regarding branch permissions:** BCMA provides an option to migrate branch permissions and branching models for Atlassian-administered workspaces, yet documentation also lists branch permissions among repository settings not transferred by default. Therefore, do not mark them "migrated" merely because the Git repo appeared in Cloud. Verify the plan option, pre-migration report, and effective settings at the target.

PR comments/tasks may be flattened; the review team must inspect a representative set of PRs, including outdated comments.

### 10.2. Data Center → Data Center via Data Center Migration Export/Import

The Data Center Migration tool serves for consolidating multiple instances, moving from Server to Data Center, or selectively exporting/importing projects and repositories between Data Center instances.

According to 10.4 documentation, listed supported data includes:

- Git repositories on disk.
- PR metadata, PR user info, comments, attachments, and file comments.
- Project description and project permissions (user/group/public/default).
- Repository default branch.
- Forks.
- LFS enabled flag.
- Repository permissions (user/group/public).
- Git hooks on disk.

Data not in the supported list, requiring separate transfer or recreation:

- Git LFS objects.
- Access keys and HTTP access tokens.
- Webhooks.
- Default reviewers and default tasks.
- Merge strategies and merge checks.
- Repository hooks/plugins.
- Branching model and branch permissions.
- Commit comments and commit file comments.
- PR tasks/likes/reactions per the unsupported table.
- Linked Jira issues.
- Build statuses.
- Watchers.
- Third-party plugins and plugin data.

Do not confuse **Git hooks on disk** (listed in entities) with **repository hooks/plugins** (not migrated). The LFS enabled flag may be preserved, but LFS objects still require separate migration.

### 10.3. Data Center → Another Server, Same Installation

This is an application/data move problem, not solely a repository import:

- Database and configuration data.
- BITBUCKET_HOME, including Git repositories, logs, plugins, SSH fingerprints, temporary files, and caches.
- Installation directory.
- BITBUCKET_HOME environment variable.
- bitbucket.properties and database connection parameters.
- OS-level permissions, hook executable bits, and filesystem ownership.
- Network, certificates, reverse proxy, base URL, and external directory connectivity.

Atlassian requires stopping Bitbucket, creating an archive of the home directory, copying it to the new machine, using the same version or corresponding installation, and updating BITBUCKET_HOME and DB configuration if needed. Before cutover, prevent users from updating data on the source.

## 11. Migration Coverage Comparison Table

| Object | BCMA → Cloud | Data Center Migration → DC | Host Move |
| --- | --- | --- | --- |
| Git commits/branches/tags | Yes | Yes | Yes, via home/repository storage |
| PR metadata | Yes | Yes | Yes, via DB/home |
| PR comments | Yes, display may differ | Yes | Yes |
| PR attachments | No | Listed in entities | Included in related home/DB data |
| Fork association | May lose association | Fork hierarchy supported | Preserved if full data moved |
| Git LFS objects | Manual | Manual | Must move corresponding storage |
| Users | Option to migrate | User directory not migrated as data; mapped by username | Preserved per database/directory config |
| Groups | Conditional by workspace | Uses target directory; check mapping | Preserved per database/directory |
| Project/repo permissions | Conditional by workspace/plan | Yes | Yes |
| Branch permissions | Option/plan-dependent; must verify | No | Yes |
| Webhooks | No | No | Included in same config if home/DB complete |
| Default reviewers | No | No | Yes |
| Merge checks | No | No | Yes |
| Build statuses | No | No | Yes |
| Access keys/tokens | No | No | Preserved if part of retained data/config; verify credential store |
| Marketplace app data | No | No | Plugins/data may move with home/DB, but must check compatibility |
| Pipeline variables/secrets | Recreate/verify | Recreate/verify per environment | Preserved if stored in data/config and secret store remains accessible |
| Runners | Recreate/register/verify | Recreate/verify | Verify runner host/registration and network |
| Jira links | Reconfigure/verify | Does not migrate linked Jira issues | Preserved if app links/config/database remain valid |

This table is a planning summary, not a technical guarantee for every version. Always compare against the migration report and version-specific documentation.

## 12. Pre-Migration Checks for Cloud

### 12.1. Prerequisites and Workspace

BCMA requires Bitbucket Server/Data Center version **7.0 or higher** per installation documentation. Before creating a plan:

- Install the latest supported BCMA version.
- Create or select an appropriate Cloud workspace.
- Prefer a workspace belonging to an Atlassian organization if centralized management of users/groups/permissions is needed.
- Confirm Standard or Premium plan per current preflight requirements.
- Do not use an individual user's personal default workspace as a shared workspace.
- If the source is behind a firewall, allow the domains/network access needed for BCMA to connect.
- Run only one migration plan at a time; Atlassian notes that running multiple migrations concurrently can cause migration failure.

### 12.2. Preflight Errors Checked by BCMA

Per current documentation, BCMA checks:

- Whether the latest migration assistant version is in use.
- Whether the workspace and plan are eligible.
- Whether the workspace is in Atlassian Administration when required.
- Whether active users have valid and unique emails.
- Whether project metadata is valid (length, format, characters).
- Whether repositories still exist at the source.
- Whether repositories are within current Cloud size limits.
- Whether repository names/slugs are unique and valid.

| Status | Meaning | Action |
| --- | --- | --- |
| Green/pass | Check passed | Save evidence |
| Warning | Can proceed, but risk exists | Assign owner, impact, and mitigation |
| Error/blocker | Cannot run migration until resolved | Fix issue, refresh checks, and re-verify |

Do not ignore a warning just because the Run button is enabled. Every warning must have a disposition, an approver, and a remediation plan.

### 12.3. Repository Name and Slug

Server can have multiple repositories with duplicate names or slugs; Cloud requires unique repository names/slugs within a workspace.

~~~text
Source project A / orders-api
Source project B / orders-api
Source project C / payments-api

Target workspace:
  orders-api already exists

Required decision:
  rename one repository before migration
  or map it to an existing target repository only after ownership review
~~~

Record the source project/repo → target project/repo mapping before running migration. Do not apply temporary renames without updating links, scripts, and consumers.

### 12.4. Forks, Personal Repositories, and Open PRs

- Resolve open PRs from forks before moving to Cloud.
- Migrating a forked repository does not guarantee preserving the fork association.
- Move personal repositories into regular projects beforehand if they need to be migrated.
- Complete or close open PRs per owner decisions.
- Save the list of PRs/branches that need to continue in Cloud.
- Verify that source branches exist after the move.

## 13. Pre-Migration Checks for Data Center

### 13.1. Data Center Migration Export/Import

Before exporting:

- Check target/source versions and compatibility.
- Use the preview REST endpoint to inspect export scope.
- Check project name conflicts; projects with colliding keys/names may be renamed on import.
- Check repository names in personal projects.
- Calculate disk space for export; documentation states export space needed is roughly Git data and attachments, plus space for Elasticsearch and database.
- Estimate export/import duration by dataset, load, and traffic; import also involves indexing/validation and therefore usually takes longer than export.
- Confirm source and destination share a user directory or have controlled username mapping.
- Check plugin/custom data and the list of configurations to recreate.
- Plan LFS export/import separately.

### 13.2. User Directory and Username

Project/repository permissions are mapped by username. If source and destination do not share a directory:

- Usernames may not exist at the destination.
- Permissions may not be applied.
- The same username may represent two different people.
- The wrong person may receive access.

Compare directory IDs, usernames, group memberships, and statuses before import. If sharing the same directory is impossible, obtain an IAM-approved mapping and test permissions with representative accounts.

### 13.3. Project Conflicts

Data Center Migration documentation notes that if a project name is already used at the destination, the imported project may be renamed. Because project keys/names are referenced by URLs, APIs, scripts, and links, you must:

1. Inventory project names/keys on both instances.
2. Establish target mapping.
3. Update related scripts/links.
4. Inspect import warnings.
5. Verify target projects and repositories after import.

### 13.4. Server Move Preflight

For a host move, verify supported OS/database/hardware, disk capacity/filesystem/permissions, database backup/restore, archive/copy of BITBUCKET_HOME, application version/license, bitbucket.properties, DNS/TLS/reverse proxy/SSH/base URL, local System Administrator account, and the outage and rollback plan.

## 14. Design the Inventory Workbook/CSV

### 14.1. Recommended Sheet Structure

| Sheet | Purpose |
| --- | --- |
| 00-Scope | Source/target, owners, dates, RACI |
| 01-Projects | Project catalog and mapping |
| 02-Repositories | Repo catalog, size, owner, disposition |
| 03-Git-Refs | Branches, tags, default branch |
| 04-Forks-LFS | Fork graph, LFS, submodules |
| 05-Pull-Requests | PRs, status, reviewers, attachments |
| 06-Users | User identity, email, active state |
| 07-Groups | Groups, members, directory, duplicate names |
| 08-Permissions | Global/project/repo/branch permissions |
| 09-Integrations | Webhooks, Jira, Bamboo, CI, apps |
| 10-Credentials | Credential metadata only, no secret values |
| 11-Platform | Database, home, storage, OS, network |
| 12-Gaps | Source/target feature differences |
| 13-Preflight | BCMA/DC checks, warnings, blockers |
| 14-Test-Cases | Rehearsal and acceptance evidence |
| 15-Cutover | Freeze, delta, DNS, communication, rollback |
| 16-Post-Migration | Reconciliation and sign-off |

### 14.2. Common Inventory Columns

~~~csv
object_type,source_id,source_name,source_scope,owner,criticality,source_state,target_id,target_name,target_owner,disposition,validation_method,evidence_uri,status,exception_id,reviewed_at
repository,repo-101,orders-api,CORE,team-orders,Critical,,orders-api,orders-api,team-orders,Migrate,Git refs and PR audit,,Pending,,
group,grp-20,core-dev,Global,iam-team,High,,core-dev,core-dev,iam-team,Map,Membership and permission diff,,Pending,,
webhook,wh-77,build-trigger,orders-api,ci-team,High,,,ci-team,Recreate,Test delivery and consumer logs,,Pending,,
~~~

Suggested disposition values: Migrate, Map, Recreate, Replace, Archive, Retire, Manual transfer, and Exception.

### 14.3. Sample Repository Inventory

~~~csv
project_key,repo_slug,repo_owner,default_branch,git_size,lfs_size,branches,tags,forks,open_prs,submodules,webhooks,branch_rules,merge_checks,ci_system,disposition
CORE,orders-api,team-orders,main,1.2GB,4GB,42,18,3,6,2,2,4,5,Jenkins,Migrate
CORE,legacy-importer,team-data,master,650MB,0,12,7,0,0,0,1,2,2,Bamboo,Archive
~~~

Do not use example figures as migration thresholds. Actual sizes must be gathered from the source and compared against current target limits.

### 14.4. Sample Permission Inventory

~~~csv
scope,project,repository,identity_type,identity,permission,branch_matcher,restriction,exemption,owner
Project,CORE,,Group,core-dev,Write,,,No,core-lead
Repository,CORE,orders-api,Group,release-managers,Write,release/**,Prevent branch creation,Yes,release-owner
Repository,CORE,orders-api,User,user-a,Admin,,,No,repo-owner
~~~

### 14.5. Sample Integration Inventory

~~~csv
integration_id,source_scope,type,consumer,events,auth_type,secret_reference,network_dependency,target_action,owner,test_case
wh-77,orders-api,Webhook,Jenkins,repo:push,Shared secret,vault/bitbucket/wh77,Internal DNS,Recreate,ci-webhook-01,ci-team
ci-12,CORE,Build status,Jenkins,commit status,Service account,vault/ci/bitbucket,HTTPS,Reconfigure,build-key-map,platform-team
app-4,Global,Marketplace plugin,Security scanner,PR update,OAuth,vault/scanner/oauth,Outbound HTTPS,Replace,app-assessment,security-team
~~~

### 14.6. Statuses and Evidence

| Status | Meaning |
| --- | --- |
| Not started | Not yet inventoried |
| Inventory complete | Source recorded |
| Mapping complete | Target/disposition defined |
| Ready | Has owner, evidence, and plan |
| Blocked | Has unresolved blocker |
| Rehearsed | Migration tested |
| Verified | Verified at target |
| Accepted | Owner signed off |
| Retired | Archived/retired per decision |

Evidence may be an export report, redacted API response, screenshot, log, test result, or approval ticket. Never attach secret values.

## 15. Inventory via REST API and Read-Only Tools

### 15.1. API Usage Rules

Use APIs to collect metadata when the inventory is large. Before calling, verify the instance's API version; use a read-only account or minimal scope; handle pagination; record the source base URL and timestamp; redact usernames/PII if the report is widely shared; never place credentials in shell history, URLs, Git, or logs; and never use POST/PUT/DELETE when merely inventorying.

### 15.2. API Categories to Inspect

| Data Category | Contents |
| --- | --- |
| Projects | Project keys, names, descriptions |
| Repositories | IDs, slugs, project mapping, sizes if supported by endpoint |
| Branches/tags | Refs and default branch |
| Permissions | Global/project/repository access |
| Branch restrictions | Matchers, restrictions, exemptions |
| Pull requests | Status, authors, reviewers, comments |
| Webhooks | URLs, events, enabled state |
| Build statuses | Build keys, states, commit associations |
| Required builds/merge checks | Conditions and enforcement |
| Users/groups | Directory identities and membership |
| Apps/plugins | Installed apps and version inventory |

Endpoint paths and required permissions differ by version. Use the REST API documentation matching the source version; do not copy Cloud endpoints for Data Center or vice versa.

### 15.3. Do Not Read Secrets from Endpoints Just for Inventory

If an endpoint returns token or credential metadata, record only the reference/ID and scope. Secret values belong in a secret manager; do not put them in CSVs or shared export reports.

## 16. Risk Assessment and Disposition Decisions

### 16.1. Risk Register

| Risk | Impact | Detection | Mitigation |
| --- | --- | --- | --- |
| Duplicate repo slug | Migration failure or wrong mapping | Name/slug diff | Rename with mapping |
| Invalid/duplicate user email | Inactive user or identity mismatch | BCMA preflight/IAM report | Fix/verify domain and account |
| Duplicate group name, different membership | Privilege expansion | Membership diff | Rename/merge with approval |
| Different user directory | Incorrect permission mapping | Username/Directory comparison | Shared directory or approved mapping |
| Lost fork association | PR workflow impacted | Fork graph + open PR list | Close/merge PRs from forks beforehand |
| LFS not transferred | Builds missing assets | LFS inventory | Manual LFS transfer and verify |
| Old submodule URL | Build/checkout failure | .gitmodules audit | Update URL and credentials |
| Old webhook endpoint | CI/automation fails to run | Webhook inventory | Recreate, test delivery |
| Lost Marketplace app data | Missing workflow/data | App assessment | Vendor export/import or replacement |
| Missing branch rules at target | Direct push or policy gap | Permission diff | Recreate and negative-test |
| Missing build status | PR checks do not function | Build key/status inventory | Reconnect CI and republish |
| Expired/invalid secret | Pipeline/deploy failure | Credential metadata review | Rotate/reissue |
| Project name conflict | URL/API mapping changes | Source/target project diff | Rename/mapping |
| Inconsistent DB/home backup | Instance fails to start or data loss | Restore rehearsal | Coordinated backup and freeze |
| Insufficient disk | Export/import fails | Capacity report | Expand disk and retest |
| Source still accepts writes | Delta lost | Freeze validation | Restrict writes and communicate |

### 16.2. Deciding to Keep, Migrate, Replace, or Retire

For each object:

- **Migrate:** the target tool transfers it directly with evidence.
- **Manual transfer:** requires a separate procedure, e.g., Git LFS.
- **Recreate:** configuration must be rebuilt, e.g., webhooks, merge checks, runners.
- **Replace:** old app/integration is replaced with a Cloud app or new service.
- **Archive:** keep read-only or export for reference.
- **Retire:** no longer needed, with approval.
- **Exception:** time-bound risk acceptance with an owner.

Do not leave the disposition field blank. An object without a clear handling plan is a planning blocker, not "migrate by default."

## 17. Rehearsal and Test Migration

### 17.1. Rehearsal Objectives

Rehearsal verifies that the tool can connect source and target, export/import scope is accurate, data and permissions reconcile, known gaps have remediation plans, actual migration/downtime duration is measured, UAT can run, and rollback is feasible within an acceptable timeframe.

Atlassian recommends running a trial in a testing/staging site or Cloud migration trial to catch errors, validate data, and build a timeline prior to production migration.

### 17.2. Select Representative Samples

Do not test only a small repository. Select small/large/multi-branch/multi-tag repos, repos using Git LFS, repos with submodules, repos with forks/open PRs, repos with multiple groups/permissions, repos with branch restrictions/merge checks, repos with webhooks/CI, repos using Marketplace apps/custom plugins, and critical repos with deployment pipelines.

### 17.3. Test Cases

| ID | Check | Expected Result |
| --- | --- | --- |
| MIG-01 | Repo name/slug mapping | Unique, correct project |
| MIG-02 | Commit count/HEAD | Matches baseline across refs |
| MIG-03 | Branch/tag refs | Required refs exist |
| MIG-04 | Git LFS | Objects accessible |
| MIG-05 | Submodules | Checkout succeeds |
| MIG-06 | PR history | Sample PRs, comments, and statuses accurate |
| MIG-07 | User mapping | Authors/reviewers recognized |
| MIG-08 | Group membership | No unintended privilege escalation |
| MIG-09 | Repository permissions | Positive and negative tests pass |
| MIG-10 | Branch restrictions | Direct push/force push properly blocked |
| MIG-11 | Merge checks | Non-compliant PRs blocked |
| MIG-12 | Webhooks | Events reach consumer, response valid |
| MIG-13 | CI build | Builds correct commit and publishes status |
| MIG-14 | Pipeline secrets | Secret references valid, not leaked in logs |
| MIG-15 | Runner | Job runs on correct runner |
| MIG-16 | Jira links | Issue/commit/PR links accurate |
| MIG-17 | Apps/plugins | Replacement functionality works |
| MIG-18 | Audit | Key events logged |
| MIG-19 | Performance | Clone/fetch/build within thresholds |
| MIG-20 | User acceptance | Owner confirms workflow |

### 17.4. Reconcile Counts and Data Samples

Compare project count, repository count, Git branches/tags/commits per repo, PR count by status, user/group mapping count, permission rules count and effective access, webhook/integration count, LFS object count/size, build key/CI coverage, and exception count.

Matching counts do not guarantee matching contents. Sample critical repositories and inspect commits, files, PR comments, user identities, permissions, and end-to-end pipelines.

## 18. Cutover Planning and Freeze

### 18.1. Pre-Cutover Preparation

- Finalize inventory and scope.
- Finalize project/repository/user/group mappings.
- Fix preflight blockers.
- Rehearse and sign off acceptance.
- Confirm backup/restore.
- Prepare target workspace/instance and admins.
- Prepare new secrets/keys.
- Recreate webhook/CI/app configurations.
- Prepare user communication and help desk.
- Define freeze window, DNS/base URL, and rollback authority.
- Designate verifiers for Git, PRs, permissions, CI, and security.

### 18.2. Freeze Source Writes

Before production migration:

1. Announce the freeze window and affected actions.
2. Require developers to push/merge work in progress before the freeze.
3. Complete or close PRs per the migration plan.
4. Halt automation that creates branches, tags, PRs, or pushes.
5. Block writes on the source during final export/import.
6. Record the freeze timestamp and status.
7. Verify zero new writes.
8. Run the migration.
9. Perform delta/reconciliation if supported by the tool and plan.
10. Do not reopen source writes until a cutover/rollback decision is approved.

Atlassian recommends locking the source or instructing users not to make changes during the migration window to prevent source and target data from diverging.

### 18.3. One Migration Plan at a Time

For BCMA, Atlassian notes not to run multiple migrations concurrently due to a known issue that can cause migrations to fail.

If a migration is Stopped/Failed:

- Check which repositories have already been partially migrated at the destination.
- Do not automatically rerun the plan without reading migration details.
- Before retrying, determine whether partially created repositories at the target need to be deleted.
- If target data was modified after the previous run, do not delete it arbitrarily.
- Document the retry plan and obtain owner approval.

BCMA can finish with a status of "Success with errors"; inspect actual data and error logs rather than relying solely on the completion status.

## 19. Post-Migration Acceptance

### 19.1. Repository Acceptance

- Repository exists under the correct project/slug.
- Default branch is correct.
- Required commits/branches/tags are present.
- Clone/fetch works.
- LFS objects can be downloaded.
- Submodules check out properly.
- Fork/PR workflow works as expected at the target.
- Repository visibility is correct.

### 19.2. Identity and Permissions Acceptance

- Users can sign in using supported methods.
- Groups and memberships are accurate.
- Admins/service accounts have proper owners.
- Developers have only necessary permissions.
- Revoked users no longer have access.
- Direct pushes are blocked on protected branches.
- PR reviews/merge checks function properly.
- Access keys/tokens are reissued and rotation is complete.

### 19.3. Integration Acceptance

- Webhook events reach the right consumers.
- CI builds run on the right commits.
- Build statuses attach to commits/PRs.
- Pipeline variables/deployment environments work.
- Runners are online and executing jobs.
- Jira/Bamboo links and notifications work.
- Marketplace/custom apps are replaced or confirmed no longer needed.
- Monitoring, auditing, and alerting operate properly.

### 19.4. Sign-Off Matrix

| Owner | Confirmation |
| --- | --- |
| Repository owner | Git data, PRs, branches, tags, LFS, submodules |
| IAM owner | Users, groups, directories, permissions |
| Security owner | Access, secrets, compliance, audit |
| CI/Platform owner | Pipelines, webhooks, runners, build status |
| Project owner | Workflow, reviewers, merge policy |
| Migration lead | Scope, reconciliation, exceptions, cutover |
| Business owner | Operational acceptance and source retirement timing |

## 20. Rollback and Source Retirement

### 20.1. Define Rollback Before Migration

The rollback plan must specify rollback triggers, decision-makers, how long the source instance remains intact, whether writes will resume on the source, whether the target has accumulated new commits, how to handle divergence if the target received writes, how DNS/base URLs/links revert, which secrets/tokens must be revoked or rotated, how data created at the target will be preserved, and RTO/RPO.

Do not treat rollback as a simple DNS switch if the target has already received new commits, PRs, or deployments.

### 20.2. Do Not Delete Source Immediately After Cutover

Retain the source per retention/contract requirements and organizational decisions: keep it read-only; retain restore-tested backups; retain export evidence/migration reports; retain audit logs per retention policy; retire only when business, Security, and platform owners sign off; and record the date, approver, and deletion/retirement method.

## 21. Common Error Scenarios

| Symptom | Cause | Resolution |
| --- | --- | --- |
| BCMA reports active user email invalid | Wrong, duplicate, or unverified email | Fix/verify identity and refresh preflight |
| Repository fails preflight | Duplicate slug, invalid project metadata, or exceeds Cloud size limit | Rename, fix metadata, handle size |
| Cloud group has unexpected extra members | Colliding group names merged | Compare memberships and audit app access |
| User has unexpected permissions | Overly broad permission/group mapping | Review effective permissions, revoke excess access |
| Branch restriction missing in Cloud | Not migrated or plan does not support option | Recreate, test direct push |
| LFS file returns pointer but fails download | LFS objects not transferred or bad auth | Transfer LFS separately, check credentials |
| Submodule clone fails | Old source URL or invalid auth | Fix `.gitmodules`, provision access |
| PR from fork loses parent association | BCMA migrates fork as standalone repo | Merge/close PRs from forks beforehand; handle mapping |
| Webhook does not trigger CI | Webhook settings not migrated | Recreate webhook, test delivery |
| Build status missing | CI not publishing to target commit | Configure new integration/build key |
| Default reviewers lost | Repo settings not migrated | Recreate reviewer rules |
| Merge checks not working | Policies not migrated | Recreate and test negative PR |
| Marketplace app data missing | App data outside migration scope | Vendor export/import or replacement |
| DC import fails to map permissions | Different user directory or missing username | Sync directory/username before import |
| DC import grants permissions to wrong user | Same username but different identity | Verify unique identity mapping before import |
| DC project renamed | Project name conflict | Map key/name, update links and scripts |
| Export/import missing LFS | LFS objects are a separate migration | Run LFS migration and verify |
| Host move fails to start | Bad BITBUCKET_HOME/DB/config | Check properties, permissions, DB, and logs |
| Hooks fail after Windows→Linux | Executable bits not preserved | Restore executable permissions per guide |
| BCMA Success with errors | Some entities failed migration | Read details, inspect target, and build retry plan |
| Retry reports Invalid repository | Destination retains repo from prior run | Inspect state and clean partial destination carefully |
| Pipeline secret fails after cutover | Secret/runner config not recreated | Provision via secret manager, test runner |
| Developer pushes to source after freeze | Freeze not enforced | Stop writes, assess delta, and run reconciliation |

## 22. Hands-On Exercise A — Inventory a Project Before Moving to Cloud

**Use only fictional data or an authorized sandbox.**

### Context

~~~text
Source: Bitbucket Data Center
Target: Bitbucket Cloud workspace in an Atlassian organization

Project: CORE
Repositories:
  orders-api
  payments-api
  customer-profile

Identity:
  85 active users
  12 inactive users
  9 groups
  3 groups already exist on Cloud with the same name

Integrations:
  4 webhooks
  Jenkins
  2 repositories use Git LFS
  1 Marketplace security plugin
  2 open PRs from forks
~~~

### Tasks

1. Build a repository inventory for the three repositories.
2. List users/groups and mappings.
3. Identify colliding group names and propose how to prevent privilege escalation.
4. Record project/repo/branch permissions.
5. List webhooks, CI build keys, LFS objects, and Marketplace app data.
6. Cross-check BCMA what-is/what-isn't migrated.
7. Flag data requiring manual transfer/recreation.
8. Identify which PRs must be merged/closed before migration.
9. Prepare preflight blockers/warnings.
10. Create post-migration acceptance tests.

### Pass Criteria

- Does not assume Git migration moves LFS/webhooks/merge checks.
- Has clear user/group mappings.
- Group collisions are reviewed by Security/IAM.
- PRs from forks are handled.
- Each manual transfer has an assigned owner.

## 23. Hands-On Exercise B — Inventory Data Center to Data Center

### Context

~~~text
Source DC: bitbucket-source
Target DC: bitbucket-target

Projects:
  CORE
  PAYMENTS
  LEGACY

Directory:
  Source uses LDAP-A
  Target uses LDAP-B

Data:
  220 repositories
  35 GB Git data
  14 GB Git LFS
  600 open/closed PRs
  7 Marketplace plugins
~~~

### Tasks

1. Select appropriate Data Center Migration export/import approach.
2. Use preview to determine scope.
3. Check project name conflicts and repository mappings.
4. Define how to map users between LDAP-A and LDAP-B.
5. Explain the risk of same username with different identities.
6. List migrated and non-migrated data.
7. Plan separate LFS migration.
8. List webhooks, access keys, tokens, branch permissions, and merge checks to recreate.
9. Calculate disk space for export, Elasticsearch, and DB.
10. Create a rehearsal plan and rollback plan.

### Pass Criteria

- Understands permissions map by username.
- Does not assume Data Center Migration automatically migrates users/groups identities or LFS objects.
- Separates Git hooks on disk from repository hooks/plugins.
- Has a plan for plugin data and unsupported settings.

## 24. Hands-On Exercise C — Move Data Center to a New Server

### Context

~~~text
Current:
  Bitbucket Data Center on Windows
  External database on host db-old
  BITBUCKET_HOME on storage-old
  Reverse proxy and HTTPS

Target:
  Linux host
  New supported database host
  storage-new
  Same Bitbucket version for the move
~~~

### Tasks

1. Inventory OS, database, hardware, and filesystem support.
2. Inventory BITBUCKET_HOME, repository data, plugins, logs, SSH fingerprints, and caches.
3. Plan backup/restore rehearsal for database and home.
4. Identify local System Administrator account.
5. Define how to block source writes.
6. Sequence stopping app, copying archive, installing app, and updating BITBUCKET_HOME.
7. Identify bitbucket.properties/database connection changes.
8. Check hook executable permissions when moving from Windows to Linux.
9. Test base URL, DNS, TLS, SSH, reverse proxy, and external directory.
10. Define rollback conditions and source retention.

### Pass Criteria

- Does not mix logical Cloud migration with a host move.
- Has a backup and outage plan.
- Uses the matching version during the move.
- Checks file permissions and database configuration.

## 25. Self-Check Questions

1. Why is a complete Git clone insufficient to consider migration finished?
2. What are the three main migration paths covered in this lesson?
3. Which fields are required in a repository inventory?
4. How does the Git object database differ from Git LFS?
5. Why must submodules be inventoried?
6. What types of PR data does BCMA migrate?
7. Does BCMA transfer Git LFS objects automatically?
8. Are fork associations preserved when migrating to Cloud?
9. Why should open PRs from forks be handled before migration?
10. What does Cloud require for repository names/slugs?
11. What does BCMA preflight check?
12. How does a warning differ from a blocker?
13. What minimum source version does BCMA require per documentation?
14. Why run only one migration plan at a time?
15. What risk can colliding group names on Cloud cause?
16. When syncing groups via IdP, what option should be considered in BCMA?
17. What workspace condition applies to user and group migration?
18. What layers does BCMA permission migration cover when supported?
19. Why must tokens/passwords not be put into the inventory?
20. Are webhooks migrated by BCMA?
21. How does Pipeline YAML differ from Pipelines variables/secrets?
22. Is Marketplace app data migrated by BCMA?
23. What Git/PR data types does Data Center Migration export/import support?
24. Does Data Center Migration migrate Git LFS objects?
25. Does Data Center Migration migrate branch permissions and merge checks?
26. Why should source and target use the same user directory during DC export/import?
27. Which attribute does Data Center Migration use to map permissions?
28. What happens if the same username belongs to two different people?
29. During a host move, what data does BITBUCKET_HOME contain?
30. Why is a local System Administrator account needed?
31. When moving from Windows to Linux/Mac, what permissions must be checked on hooks?
32. Why must source writes be blocked during cutover?
33. What does rehearsal help determine?
34. Why is a matching repository count insufficient to prove data integrity?
35. What conditions must be met before retiring the source?
36. When BCMA reports Success with errors, what should be done?
37. Why inventory webhooks and build statuses separately?
38. How does a Manual transfer disposition differ from Recreate?
39. How can rollback become complex if the target has already received writes?
40. Who must sign off on permission/security acceptance?

### Key Answer Hints

- **Q1:** Permissions, users, LFS, integrations, secrets, PR workflows, and settings may not be transferred.
- **Q2:** Data Center → Cloud, Data Center → Data Center, Data Center → new server.
- **Q4:** Git object database holds commits/trees/blobs; LFS stores binary objects outside Git.
- **Q7:** No, manual transfer is required.
- **Q8:** Repositories may migrate, but lose their fork association.
- **Q10:** Cloud requires unique repository names/slugs.
- **Q12:** Warnings allow proceeding after review; blockers must be resolved before Run.
- **Q14:** BCMA notes concurrent migrations can cause failures.
- **Q15:** Merged memberships can grant unintended permissions/product access.
- **Q16:** Do not migrate groups, and migrate permissions for users/groups if aligned with IdP guidance.
- **Q19:** Prevents credential exposure; store only reference, owner, and scope.
- **Q20:** No.
- **Q23:** Git data, PR metadata/comments/attachments/file comments, and certain listed project/repo settings.
- **Q24:** No, LFS objects require a separate procedure.
- **Q25:** No, those settings are on the non-migrated list.
- **Q26:** Because permissions map by username.
- **Q28:** Permissions may be granted erroneously to a different identity.
- **Q29:** Git repositories/data directories, logs, plugins, SSH fingerprints, temporary files, and caches.
- **Q30:** Avoids being locked out of the instance if the external directory is not yet operational.
- **Q31:** Executable file permissions on git-hooks and repository hooks.
- **Q32:** Prevents source and target from diverging during migration.
- **Q34:** Ref contents, LFS, PRs, permissions, and integrations may still be wrong.
- **Q36:** Read errors, check target, plan retry, and do not ignore partial data.
- **Q39:** Target may have new commits/PRs; returning to source requires reconciling divergence.
- **Q40:** IAM/Security, repository/project owners, and migration lead per RACI.

## 26. Pre-Approval Migration Checklist

### Scope and Ownership

- [ ] Clearly identified source, target, migration path, and version.
- [ ] Identified in-scope projects/repositories.
- [ ] Assigned an owner for each project/repository.
- [ ] Established RACI, change window, freeze window, and rollback authority.
- [ ] Assigned a disposition for every object: migrate, map, recreate, replace, archive, retire, or exception.

### Repository and Git

- [ ] Inventoried project keys, repository names/slugs, and owners.
- [ ] Checked for repository name/slug collisions.
- [ ] Measured Git size, LFS size, and storage requirements.
- [ ] Inventoried branches, tags, default branches, and forks.
- [ ] Inventoried Git LFS objects and planned separate transfer.
- [ ] Inventoried submodules and URLs/auth.
- [ ] Inventoried PRs, attachments, comments, tasks, and open PRs.
- [ ] Identified personal repos and repos to archive.

### Users, Groups, and Permissions

- [ ] Classified active/inactive users.
- [ ] Checked email/username/account mappings.
- [ ] Confirmed external directory/IdP mapping.
- [ ] Exported/reconciled groups and nested memberships.
- [ ] Resolved group name collisions.
- [ ] Inventoried global/project/repository/branch permissions.
- [ ] Assigned owners for branch exemptions, access keys, and service accounts.
- [ ] Prepared positive/negative tests for the permission matrix.
- [ ] Had Security/IAM review target permissions.

### Integrations and Security

- [ ] Inventoried webhooks, consumers, events, and secrets.
- [ ] Inventoried CI systems, build keys, statuses, and pipelines.
- [ ] Planned recreation of variables, secrets, deployment environments, and runners.
- [ ] Assessed Marketplace apps/custom plugins with vendors.
- [ ] Mapped Jira/Bamboo/application links.
- [ ] Planned rotation/reissue of SSH keys, tokens, and access keys.
- [ ] Checked network, DNS, TLS, proxy, and firewall dependencies.
- [ ] Verified compliance, data residency, retention, and audit requirements.

### Preflight and Rehearsal

- [ ] Reviewed BCMA/Data Center Migration preview.
- [ ] Resolved all blockers.
- [ ] Recorded owners, impact, and approvals for warnings.
- [ ] Verified sufficient disk/DB/storage capacity.
- [ ] Executed test migration on representative dataset.
- [ ] Passed repository/PR/permission/CI acceptance tests.
- [ ] Measured migration duration and downtime.
- [ ] Rehearsed backup/restore or rollback.

### Cutover and Post-Migration

- [ ] Notified users.
- [ ] Prepared enforcement and verification for source write freeze.
- [ ] Configured migration execution per tool concurrency policy.
- [ ] Reconciled target data.
- [ ] Tested webhooks/CI/runners/secrets.
- [ ] Obtained acceptance sign-off from project/repository owners.
- [ ] Obtained permission acceptance sign-off from Security/IAM.
- [ ] Kept source read-only/backed up per retention.
- [ ] Scheduled source retirement only after sign-off.

## Official Atlassian Documentation

- [Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/): Cloud data scope, security/compliance, app assessment, user cleanup, authentication, unique repository names, test migration, and cutover planning.
- [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/): prerequisites, workspace setup, user/group/permission options, branch permissions, preflight errors/warnings, and migration execution.
- [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/): migrated Git/PR data, non-migrated data, LFS, fork relationships, submodules, repository settings, and Marketplace app data.
- [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/): comparison of migration methods and BCMA's role.
- [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/): reviewing repository data, user permissions, and post-migration checks.
- [Bitbucket Data Center 10.4 — Export and import projects and repositories](https://confluence.atlassian.com/bitbucketserver104/export-and-import-projects-and-repositories-1822591900.html): Data Center Migration preview, disk requirements, project conflicts, user directory mapping, included/excluded entities, and LFS migration.
- [Bitbucket Data Center 11.0 — Migrating Bitbucket Data Center to another server](https://confluence.atlassian.com/bitbucketserver/migrating-bitbucket-data-center-to-another-server-776640406.html): preparation, downtime, database, BITBUCKET_HOME, installation, configuration, and permissions.
- [Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/bitbucket-cloud-migration-assistant/): BCMA overview documentation and roadmap.
- [Atlassian Marketplace](https://marketplace.atlassian.com/): check replacement apps and Cloud/Data Center version compatibility.
- [Atlassian Trust Center](https://www.atlassian.com/trust): security, privacy, and compliance when evaluating Cloud.

> **Key Takeaway:** The inventory must answer which data moves with the tool, which requires separate transfer, which must be recreated, and who is accountable for verification. Git repositories are the core, but users, groups, permissions, branch policies, LFS, webhooks, CI, runners, apps, and secrets determine whether teams can continue working safely after cutover. Use the migration report and rehearsal to validate every assumption before locking the source.
