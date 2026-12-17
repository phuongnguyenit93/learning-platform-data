# Choosing a Code Import Tool or Atlassian Migration Tool

## 1. Lesson Objectives

When bringing source code into Bitbucket Cloud, a team can import a Git repository by URL, create a target repository and push from a clone, or use Atlassian's dedicated migration tool. All three methods can bring Git commits to the destination, but their data scope and post-migration work differ significantly.

**Bitbucket Cloud Migration Assistant (BCMA)** is the tool developed by Atlassian to move repositories, pull requests, and partial user data from Bitbucket Server/Data Center to Bitbucket Cloud. **Import repository** is a feature for importing a Git repository by URL into a workspace. **Git mirror/push** is an approach where administrators actively copy Git refs to a new repository using the Git CLI.

This lesson belongs to the **Migration** chapter of the `COLLABORATION_BITBUCKET` module. The goal is to choose the right method based on the source platform, repository count, need to preserve collaboration history, network access, Git LFS, and configurations that must be recreated.

After this lesson, you will be able to:
- Distinguish between import repository, mirror/push, and Bitbucket Cloud Migration Assistant.
- Choose a tool for GitHub, GitLab, self-managed Git servers, Bitbucket Server/Data Center, or SVN.
- Identify which data BCMA transfers and which requires manual handling.
- Read pre-migration reports, recognizing blockers and warnings.
- Plan a phased migration for a single repository or multiple projects.
- Handle private repositories, PATs, SSH, Git LFS, submodules, forks, and large repositories.
- Understand workspace, plan, source version, and access requirements for BCMA.
- Prepare freeze windows, data checks, and cutover.
- Verify branches, tags, commits, PRs, permissions, webhooks, merge checks, and pipelines after migration.
- Avoid common mistakes such as duplicate slugs, missing LFS objects, incorrect group memberships, or broken fork links.

> **Scope:** This lesson focuses on bringing Git code into **Bitbucket Cloud**. BCMA is designed for moving Bitbucket Server/Data Center to Cloud; do not use BCMA as a general tool for Cloud-to-Cloud or Data Center-to-Data Center moves. When moving between two Data Center systems, a separate plan is required for Git data, database, shared home, apps, and configurations. Migration features and limits vary by version; always check Marketplace compatibility, pre-migration reports, and Atlassian documentation at implementation time.

## 2. Distinguish Git Repository Import from Platform Migration

### 2.1. What Does a Git Repository Contain?

Git stores source code history using commit, tree, and blob objects. A repository may contain:
- Multiple branches and tags.
- Commit history and author/committer metadata.
- Current files as well as past versions in history.
- Submodule references in the `.gitmodules` file.
- Git LFS pointer files pointing to binaries in LFS storage.

A Git clone/import/push operation normally transfers **Git repository data**. It does not automatically transfer objects outside Git such as pull requests, comments, users, groups, permissions, webhooks, build statuses, or repository settings.

### 2.2. Platform Migration Goes Beyond Copying Git Data

When migrating from Bitbucket Server/Data Center to Bitbucket Cloud, teams often need to keep additional items:
- Pull request titles, descriptions, statuses, and code diffs.
- PR comments, tasks, authors, and reviewers.
- List of users who need to exist in the new workspace.
- Groups, permissions, or branch models if supported by the BCMA version and workspace type.
- Jira links, CI/CD, webhooks, and review workflows.
- Branch protection rules, default reviewers, and merge checks.

Not all of the above are transferred by BCMA. Some data is only migrated in workspaces managed by Atlassian Administration; some must be reconfigured after migration.

**Key rule:** If the goal is solely to bring source code and Git history into a new repository, the importer or Git push is usually enough. If Bitbucket collaboration history must be preserved, evaluate BCMA first.

## 3. Three Primary Methods and How to Choose

| Method | Suitable Source | Primary Data | When to Choose |
| --- | --- | --- | --- |
| **Import repository** on Bitbucket Cloud | GitHub, GitLab, SourceForge, CodePlex, or Git server with a reachable URL | Git repository clone | Single or small number of independent repositories; no PR history or user metadata needed |
| **Git mirror / push** | Private, self-hosted, internal Git repositories, or sources needing scripting/batching | Cloned Git refs and objects; excludes platform metadata | Source unreachable from Cloud importer, CLI control needed, or automating many repositories |
| **Bitbucket Cloud Migration Assistant (BCMA)** | Bitbucket Server/Data Center to Bitbucket Cloud | Git repositories, partial PR data, users, and conditional groups/permissions | Bitbucket platform migration wanting to preserve review/collaboration history |

### 3.1. Decision Tree

```text
What is the current source?
       |
       +-- Bitbucket Server / Data Center
       |       |
       |       +-- Target is Bitbucket Cloud?
       |       |       |
       |       |       +-- Need PR history / users / migration report?
       |       |               |
       |       |               +-- Yes -> Evaluate BCMA
       |       |               +-- No -> Import URL or Git mirror/push
       |       |
       |       +-- Target is another Data Center?
       |               +-- Use a separate Git + platform migration plan
       |
       +-- GitHub / GitLab / other Git server
       |       |
       |       +-- Reachable URL, only Git history needed?
       |               +-- Yes -> Import repository
       |               +-- No -> Git mirror/push
       |
       +-- SVN or non-Git system
               +-- Convert to Git first, then import/push
```

### 3.2. Tool Selection Examples

- A team needs to bring a public GitHub repository into Bitbucket Cloud and only needs commits/branches/tags: use **Import repository**.
- A company is moving 150 repositories from Bitbucket Data Center and wants to keep pull requests and partial user/group metadata: evaluate **BCMA**, running trials by project and batch.
- A private Git server is only reachable over an internal VPN that Cloud importer cannot access: use **Git mirror/push** from an authorized migration host.
- An SVN system needs its history moved to Git: convert using an SVN-to-Git process first; then import/push the new Git repository.
- A team only wants to move one Bitbucket Data Center repository but still needs comments, tasks, and PR history: consider BCMA instead of simple clone/push.

## 4. What Is Bitbucket Cloud Migration Assistant?

BCMA is a migration app built and maintained by Atlassian. It is installed on Bitbucket Server/Data Center to create migration plans, connect to a Cloud workspace, select projects/repositories/users, run pre-migration checks, and monitor results.

Key benefits:
- Select specific projects and repositories to migrate.
- Migrate in phases rather than all at once.
- Provides a guided UI and pre-migration report.
- Detects certain issues with users, projects, repository names/slugs, and repository sizes before running.
- Can migrate partial PR data and user data alongside the Git repository.

BCMA is provided free by Atlassian to install and use. However, the target workspace must meet Bitbucket Cloud's plan and migration requirements; current documentation requires **Standard or Premium** for migration. Cloud subscription costs, user counts, and Marketplace apps must still be budgeted separately.

### 4.1. Prerequisites Before Installing

- Source must be Bitbucket Server/Data Center on a BCMA-supported version. Documentation states version **7.0 or higher**; check the Marketplace compatibility matrix for your exact Data Center version.
- Install the latest BCMA release compatible with the source instance.
- Have a target Bitbucket Cloud workspace; Atlassian recommends a workspace belonging to an organization managed via Atlassian Administration.
- Have necessary admin permissions on source and destination.
- Ensure connectivity from the source instance to required Atlassian services. If the source sits behind a firewall, check outbound access requirements to `atlassian.com`.
- Accept the connection step and allow Atlassian to access migration data per BCMA's workflow and terms.
- Verify the Standard/Premium plan and number of users to migrate.
- Prepare users with unique, valid emails; resolve invalid or duplicate emails before running.

### 4.2. Target Workspace Must Be Chosen Correctly

Create or select a workspace suitable for the organization. Atlassian recommends creating the workspace in `admin.atlassian.com`, especially if the organization already uses Jira or Confluence Cloud.

Do not use personal/default workspaces auto-created for individual accounts as the organization's target workspace. Renaming a personal workspace does not turn it into a team/shared workspace with full administrative capabilities.

### 4.3. Run Only One Migration at a Time

Current Atlassian documentation warns that running multiple migrations concurrently can cause migrations to fail. Schedule sequentially and wait for the current migration to finish before starting the next.

## 5. What Data Does BCMA Migrate?

Actual scope depends on version, workspace type, and migration plan selections. The table below summarizes Atlassian documentation; the specific plan's pre-migration report is the final authority.

| Data Category | Migration Capability | Notes |
| --- | --- | --- |
| Git repository | Yes | Commits, branches, and tags; target project is created or uses matching name |
| Pull requests | Yes | Title, description, open/merged/declined status, code diff, comments, tasks, authors, and reviewers |
| Users | Optional | All users or users related to selected repositories/PRs |
| Groups | Conditional | Applies only to workspaces managed by Atlassian Administration; group scope options available |
| Permissions | Conditional | Option to migrate user/group permissions in workspaces managed via Atlassian Administration |
| Branch permissions/branching models | Conditional | Separate option in workspaces managed by Atlassian Administration; still requires post-migration verification |
| Project settings | Incomplete | Do not assume all project configurations are preserved |
| Repository settings | Incomplete | Default reviewers, webhooks, merge checks, and build statuses need a reconfiguration plan |
| Marketplace apps and app data | No | Check with app vendors for separate export/import |

### 5.1. PR Comments May Display Differently

BCMA can transfer comments and tasks, but previously nested comments/tasks may appear flattened in the PR body and sidebar. Some older comments may appear in the outdated comments section.

Do not evaluate PR migration solely by total comment count. Open representative PRs and inspect authors/reviewers, status, diff, comments, tasks, and outdated comments.

### 5.2. Groups and Permissions Require Careful Assessment

Group/permission migration is only available in workspaces managed via Atlassian Administration. If Cloud already has a group with the same name as the source, BCMA may add source members to the existing group. This can grant some users unintended new access.

Before choosing to migrate groups:
1. Compare group names between source and Cloud.
2. Identify which groups are synced via IdP/SCIM.
3. Reconcile members and product permissions of each group.
4. Check for inactive users or invalid emails.
5. Run a test and audit permissions after migration.

If users/groups are synced via a third-party IdP, Atlassian documentation instructs considering **Do not migrate groups** and selecting permissions appropriate for existing Cloud groups. Do not choose options by name alone; understand the actual impact on memberships and permissions.

## 6. Data BCMA Does Not Automatically Transfer

Use this section to decide whether supplementary tools or a post-migration checklist are needed.

| Data/Relationship | Status | Handling Approach |
| --- | --- | --- |
| Git LFS binary objects | Not automatically transferred with Git repo | Migrate LFS objects separately and configure Git LFS in Cloud |
| Fork relationship | Repository may migrate but loses fork/origin link | Merge PRs from forks beforehand and document relationships to recreate |
| Git submodules | Repository Git data transfers, but submodule URLs do not auto-update | Edit `.gitmodules`, verify access permissions, and test recursive clone |
| PR attachments | Not transferred | Archive/export per policy and reattach necessary documents |
| PR activity feed | Not fully transferred | Save necessary evidence per audit policy |
| Repositories with duplicate names/slugs | May be excluded from migration or raise error | Rename/re-slug at source beforehand and establish mapping |
| Uncommitted changes on developer machines | Not transferred | Commit/push or stash and store safely before freeze |
| Personal repositories | Not supported as project repositories | Move into regular projects at source beforehand |
| Default reviewers | Not transferred as repository setting | Reconfigure in Cloud |
| Webhooks | Not transferred | Recreate endpoints, secrets, and event subscriptions |
| Merge checks | Not fully transferred | Reconfigure and verify enforcement |
| Build statuses | Not transferred | Reconnect CI/CD and publish new statuses |
| Marketplace app data | Outside BCMA scope | Work with app vendors, check Cloud equivalents |
| Passwords, SSH keys, app passwords, and user settings | Not transferred as usable credentials | Reconfigure SSO/SCIM, SSH keys, and tokens per policy |
| Project settings/permissions | Should not be assumed preserved | Review and recreate on Cloud |

### 6.1. Note on Forks

BCMA can migrate repositories in a fork hierarchy, but repositories in Cloud may lose their fork/origin link and become standalone repositories. Atlassian recommends merging open PRs from forks before migration to prevent data loss or broken collaboration context.

If fork relationships are important to the workflow, record source repositories, fork owners, PRs, and target branches. After migration, decide whether to recreate fork relationships per Cloud capabilities or adjust workflows.

### 6.2. Note on Git LFS

Git LFS pointers live in the Git repository, whereas the actual binaries live in LFS storage. Consequently, transferring commits/branches/tags does not mean LFS files have been transferred.

Before migration:
- List patterns in `.gitattributes`.
- Verify LFS objects exist and are downloadable.
- Identify LFS access permissions at the source.
- Prepare storage/allowance in Cloud.
- After migration, configure Git LFS and upload corresponding objects.
- Clone a branch containing LFS files to verify pointers resolve to actual content.

### 6.3. Note on Wiki and Issue Tracker

Bitbucket wikis are stored as separate repositories and can therefore be exported via `git clone`. In workspaces managed by Atlassian Administration, Bitbucket's wiki and issue tracker are not supported as equivalent Cloud features; issues can be exported or moved to Jira as needed.

Do not assume migrating a Git repository automatically moves the wiki, issue tracker, or Marketplace app contents.

## 7. Limits and Items to Verify Before Choosing BCMA

Atlassian documentation is not always updated simultaneously across pages. The Cloud migration methods overview page mentions a **4 GB** repository limit in one place, while the detailed "What gets migrated" page currently cites a maximum **10 GB** limit for very large repositories. This is a discrepancy between public documentation pages; do not treat a single number as a guarantee across all versions, plans, or repositories.

Proper approach:
1. Check actual repository sizes at the source.
2. Check repository limits of the target Cloud workspace.
3. Update BCMA to the latest supported release.
4. Create a migration plan and read the pre-migration report.
5. If a repository approaches/exceeds limits or triggers a warning, confirm with Atlassian Support before scheduling production.
6. Do not split or rewrite Git history solely to bypass limits without a plan preserving commit identities and PR history.

Additionally, older overview docs may describe permissions/groups as not migrated, while current detailed docs include options for groups, permissions, and branch permissions in Atlassian-administered workspaces. Rely on the options and check results shown in your exact running BCMA version; a post-migration permission audit is still required.

## 8. When to Use Import Repository?

Import repository is a fast option to bring a Git repository into Bitbucket Cloud when a reachable source URL is available.

### 8.1. Supported Sources

Atlassian states the importer can accept repositories from:
- GitHub.
- GitLab.
- SourceForge.
- CodePlex.
- Other Git-based hosting sites.
- Self-managed Git servers if a Git service is running and the URL is reachable.

For private GitHub/GitLab repositories, the importer requires appropriate credentials, typically a personal access token. If the source is an internal server unreachable from the Internet, the Cloud importer may fail to connect; in that case, use Git mirror/push from a migration host on an authorized network.

SVN is not a Git repository. Convert SVN to Git first before importing/pushing the new Git repository.

### 8.2. UI Import Repository Workflow

1. Open the target Bitbucket Cloud workspace.
2. Select **Create → Repository**.
3. On the create repository page, choose **Import repository**.
4. Select the source type or Git.
5. Enter the repository URL.
6. If the repository is private, provide source credentials/PAT as required.
7. Select the destination workspace and project.
8. Enter the repository name and check the slug.
9. Choose private/public per security policy.
10. Review advanced settings.
11. Select **Import repository**.
12. Once complete, clone the Cloud repository and verify Git history.

The importer creates a clone of the Git repository on Bitbucket Cloud. It is not a tool for migrating PR history, users, groups, permissions, or Bitbucket Server/Data Center settings.

### 8.3. Post-Import Verification

```bash
# Clone the new repository from Bitbucket Cloud:
git clone <bitbucket-cloud-repository-url>
cd <repository-folder>

# View branches and tags:
git branch -a
git tag --list

# Check recent commits:
git log --oneline --decorate -20

# Check remote:
git remote -v
```

Compare branches/tags and representative commit SHAs against the source. If the source has special refs or Git LFS, check them separately rather than assuming the importer transferred everything outside the Git object store.

## 9. When to Use Git Mirror/Push?

Mirror/push fits when:
- The source is private or only reachable on an internal network.
- The importer cannot reach the source URL.
- Repository creation and Git ref transfers need to be scripted in batches.
- The team wants control over fetch, freeze, and push timing.
- Only Git repository data is needed, not PR/user/platform metadata migration.

### 9.1. Mirror Clone and Push to an Empty Repository

Create an empty repository in Bitbucket Cloud first. Do not add a README, ignore file, or license during creation to avoid creating a target history that diverges from the source.

On a migration host authorized to access both source and destination:

```bash
# Create a mirror clone from source:
git clone --mirror <source-git-url> project-a.git
cd project-a.git

# Add destination remote:
git remote add destination <bitbucket-cloud-git-url>

# Inspect refs to be transferred:
git show-ref

# Push mirror to destination repository:
git push --mirror destination
```

The `git clone --mirror` command fetches refs advertised by the source and configures the repository in mirror mode. The `git push --mirror` command updates target refs to match the source mirror, including deleting target refs absent from the source.

**Only use `git push --mirror` when the target repository is empty or you have explicitly confirmed replacing all target refs.** Do not use this command to sync into a repository containing commits from others.

### 9.2. Verify Refs After Mirror Push

```bash
# In the mirror clone:
git ls-remote destination

# Compare with source:
git ls-remote origin
```

Reconcile:
- `refs/heads/*` for branches.
- `refs/tags/*` for tags.
- SHA of the default branch.
- Representative commit SHAs at key releases.

Git mirror does not transfer pull requests, comments, reviewers, users, group memberships, permissions, webhooks, merge checks, or build statuses. Treat it strictly as a Git data copy tool.

### 9.3. Do Not Use Mirror Push as a Platform Migration

Mirror push has no pre-migration report and does not understand Bitbucket business objects. It does not automatically:
- Create projects/users/groups matching the source structure.
- Transfer PR statuses, comments, or tasks.
- Map user identities in Cloud.
- Create webhooks, default reviewers, merge checks, or branch restrictions.
- Transfer Marketplace app data.
- Transfer Git LFS binary objects unless additional LFS steps are executed.

If the above data is needed, use BCMA or plan manual transfers via API and verify each data category.

## 10. Transfer Git LFS and Submodules Separately

### 10.1. Git LFS

First check whether LFS is used:

```bash
git lfs version
git lfs ls-files
git check-attr -a -- path/to/large-file.bin
```

When using a mirror clone, verify Git LFS is installed and authenticated at both source and destination. A reference workflow is fetching all LFS objects from the source remote, then pushing required LFS objects to the destination remote:

```bash
git lfs fetch --all origin
git lfs push --all destination
```

Run commands per the Git LFS/Bitbucket Cloud documentation for your version and confirm objects uploaded. Do not check only pointer files in Git; clone a commit containing an LFS file and open the actual content.

### 10.2. Git Submodules

Git submodules record secondary repository URLs in `.gitmodules`. After moving the main repository, old URLs may still point to the old server.

Check:

```bash
cat .gitmodules
git submodule status
git submodule update --init --recursive
```

Update submodule URLs to Cloud repositories, verify read permissions for developers/CI, and test recursive cloning from a clean machine.

If a submodule resides in another project or requires separate permissions, check the token/SSH key used by the pipeline. A successfully imported main repository does not prove all submodule dependencies moved.

## 11. Workflow to Create a Migration Plan with BCMA

### 11.1. Connect Source and Cloud Workspace

After installing BCMA:

1. Open **Manage your migration** or **Migrate to Cloud** in Bitbucket Server/Data Center.
2. Select **Create a new migration**.
3. Name the migration plan.
4. Connect to the prepared Cloud workspace.
5. Enter the source Bitbucket base URL.
6. Select the destination workspace.
7. Confirm the step allowing Atlassian access to migration data per UI prompts.
8. Confirm connection.

### 11.2. Select Repositories and Projects

- Filter by project or repository.
- Select projects/repositories to migrate.
- Select users to transfer: all users or only users associated with selected repositories/PRs.
- Select groups and permissions if supported by workspace/version.
- Select branch permissions and branching models if the option is available.
- Check colliding project names: if a project with the same name exists in Cloud, BCMA may place repositories into that project.
- Check duplicate repository slugs and resolve before running.

### 11.3. Read Pre-Migration Checks

BCMA can check:
- Whether BCMA is the latest version.
- Whether the Cloud plan is eligible.
- Whether the destination workspace is configured properly.
- Whether active users have unique/valid emails.
- Whether project names/descriptions have valid characters/lengths.
- Whether source repositories still exist.
- Whether repository sizes are within limits.
- Whether repository names/slugs collide or have invalid formatting.

Status meanings:

| Status | Meaning | Action |
| --- | --- | --- |
| Pass/green tick | Check passed | Continue review |
| Warning | Risk exists, but migration can proceed | Read details, assign owner and risk mitigation |
| Error/blocker | Cannot run migration | Fix error, refresh checks, and review again |

Do not ignore warnings just because the UI allows running. For example, duplicate group names can alter memberships; large repositories can hit storage issues; invalid emails can turn users inactive.

### 11.4. Review, Save, or Run

Before clicking Run:
- Read the pre-migration report.
- Confirm repository/project scope.
- Confirm user/group/permission options.
- Confirm warnings have been accepted by owners.
- Confirm the destination has no conflicting data.
- Confirm source backup and freeze window.
- Confirm support team availability during the migration window.

You can Save a migration plan to return after fixing blockers. When Running, monitor progress and error details in the dashboard.

Atlassian warns to run one migration at a time. Migration can take anywhere from minutes to hours depending on repository count, data size, and upload speed.

### 11.5. If a Migration Is Stopped or Fails

Stopping a running migration may require starting over. Partially transferred data may remain in the Cloud workspace. When rerunning, check which repositories were already created and resolve conflicts per Atlassian guidance; do not create duplicate copies with matching slugs or arbitrarily delete target data.

A migration may finish with a succeeded status yet still have errors on some items. Open the destination workspace, inspect specific repositories, and decide whether to rerun, handle manually, or contact Support.

## 12. Pre-Migration Checklist for All Three Methods

### 12.1. Inventory Source

List:
- Project, repository name, and slug.
- Repository size and growth rate.
- Branches, tags, default branch, and key commit SHAs.
- Fork hierarchy and open PRs from forks.
- Open/merged/declined PRs and reviewers.
- Git LFS files and storage usage.
- Submodules, wiki, issue tracker, and Downloads.
- Users, groups, permissions, and branch restrictions.
- Webhooks, merge checks, default reviewers, build statuses.
- Marketplace apps and external integrations.
- CI/CD systems, deployment keys, and credentials.

### 12.2. Prepare Destination

- Select an organization-managed workspace.
- Select a Standard/Premium plan matching user count and requirements.
- Verify repository name/slug uniqueness.
- Define project mapping.
- Check storage and LFS allowance.
- Prepare SSH keys, access tokens, and group mappings.
- Define public/private visibility policy.
- Prepare SSO/SCIM/Atlassian Guard if used by the organization.
- Prepare pipeline secrets, webhooks, and Jira integration.

### 12.3. Prepare Source and Users

- Merge or close unnecessary PRs, especially PRs from forks.
- Ask developers to commit/push unshared local changes.
- Delete/rename repositories with duplicate slugs per approved mapping.
- Handle personal repositories by moving them into regular projects if using BCMA.
- Verify unique/valid user emails.
- Review inactive users and group memberships.
- Announce freeze window and rules against writing to source during cutover.

### 12.4. Secure Credentials

- Use PATs/access tokens with minimal required permissions.
- Do not place tokens/passwords in URLs, source code, committed scripts, or shell history.
- Use a secret manager or appropriate credential store.
- Do not share source credentials across the entire migration team if only one service account needs them.
- Revoke or rotate temporary tokens after migration.
- Check migration logs to ensure no credentials were exposed.

## 13. Cutover and Post-Migration Verification

### 13.1. Verify Git Data

For each repository:
- Compare branch and tag counts.
- Compare default branch.
- Check commit SHAs at release milestones.
- Check merge base and commit history.
- Clone from Cloud using a clean machine.
- Verify Git LFS objects.
- Verify recursive submodule clone.
- Verify repository visibility and access.

### 13.2. Verify Collaboration Data

If using BCMA:
- Open representative PRs in each status.
- Compare title, description, status, diff, author, reviewer, comments, and tasks.
- Check outdated comments.
- Check branch permissions/branching models if migrated.
- Check user/group memberships and effective permissions.
- Verify whether fork relationships lost links as expected.

### 13.3. Reconfigure Non-Migrated Data

After migration, create a dedicated checklist for:
- Default reviewers.
- Branch permissions/restrictions.
- Merge checks.
- Webhooks and secret signing.
- Build statuses and CI integration.
- Jira links/commit associations.
- Marketplace apps and app data.
- SSH keys, access tokens, and credentials.
- Git LFS.
- Submodules.
- Wiki/issue tracker if still used.
- Project settings, descriptions, and permissions.

Do not treat a `COMPLETE` migration status as final acceptance. Acceptance is complete only when developers, reviewers, and CI can use the target repository per the agreed workflow.

### 13.4. User and CI/CD Cutover

1. Set the source to read-only or lock write permissions during the freeze window.
2. Run the final migration using the chosen tool.
3. Verify repository and PR data.
4. Update the remote URL in local clones:

`````````bash
git remote set-url origin <bitbucket-cloud-repository-url>
git remote -v
`````````

5. Update pipeline variables, SSH keys, access tokens, and webhook endpoints.
6. Run a test pipeline; verify clone/fetch/push and pull requests.
7. Publish new URLs, clone update instructions, and support contacts.
8. Keep the old source read-only during the reconciliation period per retention policy.
9. Decommission the old system only after owners sign off on data and workflow acceptance.

## 14. Selection Scenarios and Common Errors

| Scenario/Error | Cause | Resolution |
| --- | --- | --- |
| Import URL unreachable | Private source or firewall blocks Cloud importer | Use a valid PAT or Git mirror/push from internal network |
| BCMA fails to install | Incompatible source version or outdated app | Check Marketplace compatibility and update app |
| BCMA reports invalid workspace/plan | Unsuitable workspace or plan does not support migration | Prepare organization workspace and Standard/Premium |
| User converted to inactive | Invalid/non-unique email | Fix email before migration, review account mapping |
| Group migration grants extra user access | Colliding Cloud group name merged memberships | Assess group collisions before selecting migrate groups |
| Permissions differ from source | Workspace type or migration option lacks full support | Check Atlassian-administered workspace and audit permissions |
| Repository fails to migrate | Duplicate slug, invalid project, or exceeds size limit | Read preflight report and fix blocker |
| Forked repository loses link | BCMA transfers repository without fork association | Merge PRs from forks beforehand; note links to recreate |
| LFS file shows only pointer | LFS binaries not transferred | Transfer LFS objects separately and test clone |
| Submodule update fails | `.gitmodules` still points to old URL or missing credential | Update URLs and access permissions |
| PR missing attachments | Attachments outside migration scope | Export/retain separately per policy |
| PR comments display differently | Nested comments/tasks flattened or outdated | Check comments in sidebar/outdated section |
| Webhook does not trigger | Webhooks not migrated | Recreate URL, secret, events, and verify delivery |
| PR merge not blocked as before | Merge checks not reconfigured | Recreate checks and test policy-violating PR |
| Git mirror deletes target refs | Mirror push syncs deletions of refs absent at source | Push only to empty repository or with approval to replace refs |
| Mirror push missing PRs | Git refs do not contain PR metadata | Use BCMA if PR history is needed |
| SVN cannot import directly | SVN is not a Git repository | Convert SVN to Git before importing |
| Concurrent migrations fail | BCMA has known issue with concurrent migrations | Run one migration at a time |
| Migration stops mid-run | Partial data remains in destination workspace | Read migration details and handle partial repos before rerunning |
| Developer pushes accidentally to old source | Remote URL unchanged or source unlocked | Freeze source, update remotes, and check commit divergence |

## 15. Hands-On Exercise: Choosing Tools for Three Systems

### 15.1. Context

A company wants to centralize source code into Bitbucket Cloud. They have three sources:

| Source | Scale | Requirements |
| --- | --- | --- |
| GitHub organization | 4 public repositories, 2 private | Need only Git history and tags |
| Bitbucket Data Center | 35 repositories, many PRs, users, branch permissions | Want to keep PR history and partial user/group metadata |
| SVN | 1 legacy repository | Want to preserve commit history when moving to Git |

### 15.2. Part A — Choose Methods

- GitHub: use Import repository if URL/PAT is accepted and no PR metadata is needed.
- Bitbucket Data Center: build a BCMA plan, check destination workspace, users/groups, PR scope, and pre-migration report.
- SVN: convert into a Git repository via SVN-to-Git process, then push/import Git data.

Explain why using the same method for all three sources would create extra work or lose collaboration data.

### 15.3. Part B — Check Limits and Exceptions

Given a Data Center repository with:
- 8 GB Git data.
- 1 GB LFS data.
- 3 fork repositories.
- 12 open PRs.
- 4 webhooks.
- 2 Marketplace apps.

Create a table identifying:
- Which data BCMA can transfer.
- Which data must be transferred separately.
- Risks of forks and open PRs.
- Repository limits to confirm in preflight.
- Apps/integrations to verify with vendors.
- How to verify LFS after migration.

### 15.4. Part C — Design Cutover

Schedule:
1. Inventory and cleanup.
2. Create Cloud workspace and prepare plan.
3. Test migration.
4. Resolve blockers/warnings.
5. Freeze source.
6. Run migration or final import/push.
7. Validate repositories/PRs/users/permissions.
8. Reconfigure webhooks, merge checks, reviewers, CI.
9. Update remote URLs and announce.
10. Keep source read-only until acceptance sign-off.

### 15.5. Decision Record

`````````text
Migration project: [name]
Source platform: [GitHub / GitLab / Bitbucket DC / SVN / other]
Destination workspace: [workspace]
Destination plan: [Standard / Premium]
Chosen method: [Importer / Git mirror-push / BCMA / Convert to Git]

Repository inventory:
  Projects: [count]
  Repositories: [count]
  Largest Git repository: [size]
  LFS data: [size]
  Forks: [count]
  Open PRs: [count]
  Duplicate slugs: [count]
  Submodules: [count]

BCMA:
  Source version: [version]
  BCMA version: [version]
  Compatibility: [pass / needs review]
  Pre-migration blockers: [list]
  Warnings accepted by: [owner]
  Users/groups options: [selection]
  Branch permissions option: [selection]
  Migration window: [date/time]

Manual migration:
  LFS transfer: [owner/status]
  Submodule URL updates: [owner/status]
  Webhooks: [owner/status]
  Merge checks: [owner/status]
  Default reviewers: [owner/status]
  Marketplace apps: [vendor/plan]

Validation:
  Branch/tag/commit comparison: [pass/fail]
  PR review history: [pass/fail/not applicable]
  Permission audit: [pass/fail]
  LFS clone test: [pass/fail]
  CI/CD test: [pass/fail]
  Jira integration: [pass/fail]
  Cutover approval: [owner/date]
  Source retention: [policy]
`````````

## 16. Self-Check Questions

1. How does Import repository differ from BCMA?
2. When should Git mirror/push be used?
3. Which migration path is BCMA designed for?
4. Does BCMA transfer Git branches, tags, and commits?
5. Which PR data fields are transferred?
6. Why does Import repository not preserve source platform PR history?
7. What are the source version and Cloud plan prerequisites for BCMA?
8. Why should the target workspace be managed in Atlassian Administration?
9. Why should multiple BCMA migrations not run concurrently?
10. What types of issues does the pre-migration report detect?
11. How does a warning differ from a blocker?
12. Why can colliding group names in Cloud cause privilege escalation?
13. Under what conditions are branch permissions and branching models migrated?
14. Do Git LFS binary objects transfer automatically with the Git repository?
15. How do fork relationships change after BCMA?
16. Why must open PRs from forks be handled before migration?
17. Why must `.gitmodules` be updated after moving a repository?
18. Which repository settings usually must be reconfigured?
19. Under what circumstances can `git push --mirror` delete target refs?
20. What must be done to SVN before using the Bitbucket importer?
21. Why must the source be frozen during the cutover window?
22. Which checks must be completed before announcing the new Cloud workspace?

## 17. Completion Checklist

- [ ] I distinguish Git repository import, Git mirror/push, and BCMA.
- [ ] I choose a tool based on source, target, and metadata types to preserve.
- [ ] I know the importer creates a Git clone and needs a reachable URL.
- [ ] I know private sources require an appropriate PAT/credential or mirror push.
- [ ] I know SVN must be converted to Git first.
- [ ] I understand BCMA is for Bitbucket Server/Data Center to Cloud.
- [ ] I verify source version, BCMA compatibility, Cloud workspace, and plan.
- [ ] I know BCMA provides a pre-migration report and should not run multiple migrations simultaneously.
- [ ] I distinguish Git data, PRs, users, groups, permissions, and repository settings.
- [ ] I check size limits via preflight and current documentation.
- [ ] I handle duplicate repository slugs, personal repos, and fork hierarchies.
- [ ] I know Git LFS objects need separate transfer.
- [ ] I update submodule URLs after migration.
- [ ] I recreate default reviewers, webhooks, merge checks, and build statuses.
- [ ] I check Marketplace app data and Jira integrations separately.
- [ ] I use mirror push carefully, only when understanding its impact on target refs.
- [ ] I test migration in staging before production.
- [ ] I freeze the source and update remote URLs during cutover.
- [ ] I verify branches, tags, commits, PRs, permissions, LFS, and CI/CD.
- [ ] I conclude migration only when owners confirm acceptance.

**Conclusion:** Choose the tool based on the data scope to preserve. Import repository or Git mirror/push fits when only transferring Git history; Bitbucket Cloud Migration Assistant is better suited when migrating from Bitbucket Server/Data Center to Cloud and needing PR/user metadata. Regardless of the method, teams must still check Git LFS, submodules, fork relationships, repository settings, permissions, webhooks, merge checks, and CI/CD. Pre-migration reports, staging tests, freeze windows, and post-migration validation are decisive steps to prevent losing collaboration history or granting incorrect access permissions.

## Official References

- [Cloud migration methods for Bitbucket — Atlassian Support](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/)
- [Use the Bitbucket Cloud Migration Assistant to migrate — Atlassian Support](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [What gets migrated with Bitbucket Cloud Migration Assistant — Atlassian Support](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)
- [Bitbucket pre-migration checklist — Atlassian Support](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/)
- [After migrating to Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/)
- [Import a repository — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository/)
- [Import a repository from GitHub or GitLab — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository-from-github-or-gitlab/)
- [Import or convert code from an existing tool — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/import-or-convert-code-from-an-existing-tool/)
- [Migrate from SVN to Git — Atlassian Git Tutorial](https://www.atlassian.com/git/tutorials/migrating-overview)
- [Git convert: Migrate from SVN to Git — Atlassian Git Tutorial](https://www.atlassian.com/git/tutorials/migrating-convert)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Use Git LFS with existing Bitbucket repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/)
- [Git clone — Git Documentation](https://git-scm.com/docs/git-clone)
- [Git push — Git Documentation](https://git-scm.com/docs/git-push)
- [Bitbucket Cloud Migration Assistant — Atlassian Marketplace](https://marketplace.atlassian.com/apps/1226610/bitbucket-cloud-migration-assistant)
