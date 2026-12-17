# Migrating from Another Git Platform to Bitbucket Cloud

> **Module:** COLLABORATION_BITBUCKET — learn to organize development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; apply merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases.  
> **Chapter:** Migration.  
> **Scope:** Migrating repositories and collaboration workflows from GitHub, GitLab, Azure DevOps, self-managed Git hosts, or Bitbucket Server/Data Center to Bitbucket Cloud. The content distinguishes migrating Git data from migrating an entire ALM/CI/CD system.  
> **Reference Date:** 15/12/2026. UI, limits, BCMA features, and quotas may change; check the migration preflight report and documentation at execution time. URLs, workspaces, repositories, tokens, and figures in examples are fictional.

## Learning Objectives

After this lesson, learners will be able to:

1. Choose the right data migration method: Bitbucket importer, mirror clone/push, or Bitbucket Cloud Migration Assistant (BCMA).
2. Distinguish Git data (commits, branches, tags) from source platform metadata (pull requests, issues, reviews, permissions, CI/CD, webhooks).
3. Inventory repositories, owners, projects, branches, tags, forks, submodules, Git LFS, sizes, and dependencies before migrating.
4. Assess repository size limits, file size limits, Git LFS storage, and risks when history contains large binaries or secrets.
5. Use mirror clone to preserve Git history, branches, and tags when moving between Git hosting services.
6. Migrate all Git LFS objects separately and verify pointer files can be downloaded on Bitbucket Cloud.
7. Understand what data BCMA can migrate from Bitbucket Server/Data Center, including pull requests and user/group/permission/branch setting options.
8. Prepare Cloud workspaces, projects, repository privacy, tokens, groups, and access policies.
9. Migrate or redesign branch restrictions, merge checks, default reviewers, webhooks, Jira links, CI variables, and deployment environments.
10. Plan freeze, final sync, cutover, smoke tests, and rollback.
11. Diagnose import, LFS, authentication, repository size, branch ref, CI/CD, and permission mapping failures.
12. Complete a hands-on lab migrating a sample repository, verify integrity, and prepare an acceptance record.

## 1. Define Migration Scope

"Migrating Git to Bitbucket Cloud" can mean very different things:

- Migrating source code along with full commit history.
- Migrating branches, tags, and default branch.
- Migrating pull requests, comments, reviewers, users, and permissions.
- Migrating issues, wikis, releases, artifacts, and packages.
- Migrating CI/CD, secrets, variables, deployment environments, and runners.
- Migrating webhooks, integrations, branch policies, and merge checks.

A Git import does not automatically transfer the entire development management system of the source platform. Separate the scope into **Git data**, **collaboration metadata**, **identity/access**, **automation/integrations**, and **artifacts**.

### 1.1. Choose Method by Source Platform

| Source | Common Method | Primary Data Migrated | Separate Work Required |
| --- | --- | --- | --- |
| GitHub | Bitbucket importer or mirror clone/push | Git repository, branches, tags, commits | Pull requests, issues, Actions, secrets, environments, webhooks, rulesets, releases |
| GitLab.com / self-managed | Bitbucket importer or mirror clone/push | Git repository, branches, tags, commits | Merge requests, issues, CI variables, runners, protected branches, webhooks, packages |
| Azure DevOps Repos | Generic Git importer or mirror clone/push via Git URL | Git repository, branches, tags, commits | Pull requests, work items, pipelines, service connections, policies, variable groups |
| Self-managed Git server | Generic Git importer or mirror clone/push | Git repository reachable via Git service | Identity, reviews, permissions, hooks, CI, artifacts |
| Bitbucket Server/Data Center | **Bitbucket Cloud Migration Assistant (BCMA)** for metadata migration; mirror clone/push for Git-only | BCMA can transfer Git data, PR data, users, and certain permission/branch setting options | LFS objects, webhooks, Marketplace app data, some repo/project settings, and excluded data |
| Subversion (SVN) | Convert SVN history to Git first, then import/push | Commit history after conversion | SVN-specific metadata, review/work item history, CI, and permissions |
| Perforce or non-Git system | Use dedicated Git conversion tool per design | May convert files/changesets via mapping | Must validate author mapping, branch model, labels, review history, and metadata |

**Quick selection rules:**

- If you only need to bring code and Git history from GitHub/GitLab/Azure DevOps into Cloud, use the importer or mirror clone/push.
- If you need to preserve pull request and user metadata from Bitbucket Server/Data Center, evaluate BCMA.
- If you need to migrate issue trackers, CI, packages, or review workflows from other platforms, create a separate migration stream for each data type.
- If Git LFS is present, always create a dedicated workstream for LFS objects, even when using BCMA.

### 1.2. How Do Importer and Mirror Clone/Push Differ?

**Importer** is Bitbucket Cloud's UI workflow. Users create a new repository, select Import repository, enter the URL, workspace, project, name, and privacy. The importer takes a clone of the source repository and hosts it on Bitbucket Cloud.

**Mirror clone/push** provides direct control over syncing Git refs:

- Works with many Git hosts given read access at source and write access at destination.
- Allows inspection, backup, and running a final sync during a maintenance window.
- Preserves the Git commit graph, branches, and tags per pushed refs.
- Does not automatically create pull requests, comments, issues, users, groups, or pipeline settings.

The importer from GitHub/GitLab requires a source platform Personal Access Token to access private repositories. For self-hosted Git servers, the Git service must allow the Bitbucket importer to reach the source URL. If the URL is unreachable or the source is unsupported, use mirror clone/push from a migration host with connectivity to both ends.

## 2. Identify Which Data Will Be Migrated

### 2.1. Git Repository Scope

A typical Git repository contains:

- Commit objects and parent relationships.
- Branch refs.
- Annotated/lightweight tags.
- File trees and blobs.
- Commit author/committer metadata.
- Commit messages and timestamps.
- Git notes or custom refs if preserved and permitted by the target platform.

Git history stores author/committer names and emails as commit metadata. Preserving commits does not mean every email automatically maps to the right Atlassian Cloud account. Audit old emails, private/noreply emails, and author mappings so history attributes properly if required.

### 2.2. Platform Data Outside Git

| Data | Importer / Mirror Push from GitHub, GitLab, Azure DevOps | BCMA from Bitbucket Server/Data Center |
| --- | --- | --- |
| Commits, branches, tags | Yes, per imported/pushed Git refs | Yes |
| Commit author metadata | Included in Git objects | Included in Git objects |
| Pull request / merge request | Not auto-transferred | Can transfer supported PR fields |
| PR comments and tasks | No | Yes; some nested comments/tasks may be flattened |
| PR attachments and activity feed | No | Not transferred per current list |
| Issues / work items | No | Bitbucket Server Issue Tracker is not fully migrated by BCMA; separate plan needed |
| Users | Does not auto-create user list from Git commit authors | Can select user migration |
| Groups / permissions | No | Optional in Atlassian-administered workspaces; must verify conditions and mapping |
| Branch permissions / branching model | No | Optional in current BCMA flow for Atlassian-administered workspaces |
| Default reviewers | No | Must verify/recreate separately |
| Webhooks | No | Not transferred |
| Merge checks | No | Not transferred per current repo settings list |
| Build statuses | No | Not transferred per current repo settings list |
| Git LFS objects | Not auto-transferred with Git mirror | Not auto-transferred; must migrate separately |
| Fork relationship | No | Repository may transfer but loses fork link; some guides list fork migration as unsupported |
| Submodule URLs | Do not auto-update to new URLs | Submodule config requires manual check/update |
| Marketplace app data | No | Not transferred by BCMA |
| CI/CD pipelines, secrets, runners | No | Not auto-transferred as a complete pipeline |

BCMA can transfer pull request title, description, status, diff, comments, tasks, authors, and reviewers. Comments/tasks previously nested in threads may display differently after migration. Inspect critical pull requests during test migration.

**Do not substitute this table for the actual project migration report.** Atlassian recommends checking the pre-migration report in BCMA to see exactly which data is migrated, skipped, or flagged with warnings. Some overview docs and detailed guides may not be updated simultaneously; if they conflict, rely on the preflight results of your exact BCMA version and confirm with Atlassian Support.

### 2.3. Special Exceptions When Using BCMA

- Repositories with Git LFS: Git refs may transfer, but LFS objects must transfer separately.
- Forked repositories: may lose fork/parent relationship; open PRs from forks may be impacted. Handle those PRs before cutover and verify status in the BCMA report.
- Submodules: `.gitmodules` contains source repo URLs. These URLs do not automatically change to Cloud URLs; update them after dependent repositories have migrated.
- Personal repositories: Atlassian instructs moving them into regular projects before migration if needed.
- Large repositories: migration overview and preflight pages may cite different thresholds depending on timing/tooling. Do not treat an old figure as a guarantee; check BCMA's pre-migration checks and current Cloud limits.
- Users with invalid emails: may be migrated as inactive users; standardize emails before running.
- Marketplace apps: app data is outside BCMA. Ask vendors if separate export/import exists or if a Cloud app replacement is needed.
- Wikis and issue trackers: these features are not fully equivalent in Cloud workspaces managed by Atlassian Administration. Plan separate export/migration, or move issue workflows to Jira if appropriate.

## 3. Build an Inventory and Migration Plan

Do not start by running the importer across the entire organization. First build an inventory with clear owners and statuses.

### 3.1. Repository Inventory

| Field | Example | Why Needed |
| --- | --- | --- |
| Source platform | GitHub Enterprise | Choose importer/mirror/BCMA |
| Source organization/project | commerce-platform | Group by owner |
| Source repository | checkout-api | Source identifier |
| Destination workspace | commerce-eng | Cloud target |
| Destination project | PAY | Organize repositories |
| Destination repository | checkout-api | New name/slug |
| Repository owner | Payments team | Accountable owner |
| Visibility | Private | Prevent accidental source exposure |
| Default branch | main | Configure default branch |
| Branch count / tag count | 28 / 64 | Compare post-migration |
| Commit count | 18,450 | Verify history |
| Git size | 1.2 GB | Check limits |
| LFS usage | 3.4 GB | Check quota/objects |
| Forks | 3 | Handle fork relationships |
| Submodules | 2 | Update URLs |
| CI/CD | GitHub Actions | Plan pipeline migration |
| Webhooks | 4 | Recreate endpoints |
| Branch policies | main protected | Recreate branch restrictions |
| PR/issue dependencies | 32 open PRs | Plan cutover |
| Jira links | PAY-123 | Check issue keys/links |
| Migration strategy | mirror push | Selected method |
| Cutover window | 2 hours | Coordinate freeze |

### 3.2. Group Migration Waves

Repositories can be grouped into waves:

1. **Pilot:** one low-risk repository representing primary languages/build systems.
2. **Low-risk:** small repositories, few integrations, no LFS or complex forks.
3. **Business-critical:** services with CI/CD, deployments, webhooks, compliance, or many open PRs.
4. **Large/LFS:** large repositories, binary history, or high LFS storage.
5. **Retire/archive:** inactive repositories; determine whether to migrate or only archive.

Do not pick waves solely by project name. Pick by dependencies, owner, repo size, release calendar, and blast radius if cutover fails.

### 3.3. Migration Register

Maintain a centralized status table:

| Repo | Owner | Preflight | Seed Import | Final Sync | Validation | Cutover | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| checkout-api | Payments | PASS | PASS | Pending | Pending | Pending | READY |
| catalog-web | Commerce | WARNING | PASS | Pending | Pending | Pending | REVIEW |
| ml-models | Data | BLOCKED: LFS quota | N/A | N/A | N/A | N/A | BLOCKED |

Every warning/blocker must have an owner, remediation, and deadline. Do not mark `READY` without a destination owner, access policy, LFS plan, or validation criteria.

## 4. Prepare Bitbucket Cloud Workspace and Destination Repositories

### 4.1. Workspace and Projects

1. Create or select a shared organizational workspace.
2. Verify the workspace ID/slug because it appears in clone URLs, pipeline variables, APIs, and integrations.
3. Create projects by team/domain/product; standardize project keys.
4. Designate workspace administrators and project administrators.
5. Finalize naming conventions for repository slugs, branches, and deployment environments.
6. Check the plan and required features: private repositories, merge checks, access tokens, Pipelines, runners, and Git LFS storage.
7. Determine whether repositories must be public; default to private unless public exposure is approved.

Default workspaces tied to personal accounts do not necessarily provide full shared-workspace functionality. For organizations, create/select an appropriate workspace in Atlassian Administration and confirm admin rights.

### 4.2. Create Destination Repositories

For mirror push, create an empty repository first:

- Select the right workspace and project.
- Set repository name/slug per the migration register.
- Set private/public per data classification.
- Choose Git repository.
- Do not create an initial README, `.gitignore`, or license commit if pushing source history into an empty repository; two independent histories can cause unrelated histories when merging.
- Save SSH/HTTPS clone URLs and repository owner.
- Grant permissions to the migration operator.

If using the Import repository UI, the importer will create a new repository in the selected workspace/project. Do not pre-create a repository with the same slug if the importer needs to create the destination itself.

### 4.3. Permissions and Credentials for the Migration Operator

Use dedicated credentials for migration:

- Grant read-only access at the source.
- Grant write access to the destination repository.
- Use an SSH key or access token with minimal scope.
- Never embed tokens/passwords in shell history, URLs saved in files, pipeline YAML, or migration documents.
- Do not use long-lived personal tokens as automation credentials.
- Store credentials in an organization-approved secret manager.
- Revoke/rotate tokens post-migration and verify no jobs still depend on old tokens.

Repository/workspace access tokens have scopes limited by API category. Choose the right scopes for repositories, pull requests, webhooks, Pipelines, or runners if migration tooling calls corresponding APIs. Workspace-level access tokens are plan-dependent; verify current workspace entitlements.

## 5. Inspect Repository Size, Large Files, and Git LFS Before Moving

### 5.1. Bitbucket Cloud Size Limits

Per Atlassian's Reduce repository size documentation:

- Recommended to keep each repository under **2.0 GB** for fast clone/download.
- Bitbucket Cloud enforces a **4.0 GB** repository limit; upon reaching/exceeding the limit, new pushes may be rejected (except changes to undo recent commits per limit behavior).
- On the Free plan, a workspace has a total repository storage limit; current documentation cites **1 GB total**.
- Pushing files **larger than 100 MB** is blocked by default via the "Block pushes with files over 100 MB" setting; admins can configure this setting.
- Git LFS has plan-based quotas and additional storage can be purchased.

Limits may change by plan and Cloud policy. Check repository details, workspace billing, and LFS storage before moving; do not check only working tree directory size.

### 5.2. Measure Repository Size at Source

In a local clone/mirror:

```bash
# Total Git object database size and pack/loose object counts
git count-objects -vH

# Check bare/mirror directory size
du -sh checkout-api.git

# Analyze large objects in history
git filter-repo --analyze
```

On Windows, use equivalent filesystem tools to measure folder size. Measure all of:

- Git object database.
- Git LFS objects.
- Submodule repositories.
- Repository archives/releases.
- Artifacts/packages stored outside Git.

`git count-objects` does not include the LFS object store sitting outside the Git object database.

### 5.3. Handle Large Files

If a repository exceeds recommended thresholds:

1. Identify the largest files across full history, not just current files.
2. Classify files: source code, generated artifacts, dependency caches, models, media, installers, database dumps.
3. Remove generated files that do not need version control and add patterns to `.gitignore`.
4. If files must be versioned, evaluate Git LFS.
5. If binaries/secrets must be purged from history, use rewrite tools such as `git filter-repo`, BFG, or Git LFS migration per runbook.
6. Create a mirror backup before rewriting.
7. Test clone, build, and tag/branch references after rewrite.
8. Proceed to cutover only after owners accept commit ID changes.

Adding a file to `.gitignore` **does not delete** already committed blobs from history. Shrinking Git object history requires rewriting history; every commit hash downstream of the rewrite point can change.

### 5.4. Git LFS Is a Separate Data Stream

Git LFS stores pointer files in the Git repository and stores large content in LFS storage. Consequently:

- Mirror clone preserves Git refs/objects, but does not guarantee all LFS objects have been downloaded.
- Importer and BCMA do not automatically transfer the LFS object store through the normal Git flow.
- LFS quota must be verified in the destination workspace.
- LFS tracking patterns in `.gitattributes` must be preserved.
- Users and CI need compatible Git LFS clients.
- Bitbucket Cloud does not support Git LFS file locking per current limitations documentation; if workflows depend on locks, design an alternative before cutover.
- You cannot simply copy pointer files and conclude LFS migration is done.

For an LFS repository, general workflow:

```bash
# Clone mirror source
git clone --mirror <source-repo-url> checkout-api.git
cd checkout-api.git

# Fetch all LFS objects from source
git lfs fetch --all origin

# Add the destination remote
git remote add cloud <bitbucket-cloud-repo-url>

# Push Git branches and tags
git push --all cloud
git push --tags cloud

# Upload every LFS object reachable from the mirror
git lfs push --all cloud
```

Adjust specific commands for auth and LFS endpoints of source/destination. Inspect `git lfs env`, `git lfs ls-files`, LFS fetch/push output, and run a test clone from Bitbucket Cloud. If using BCMA, follow Atlassian's separate LFS migration guide after Git/PR migration completes.

## 6. Method A: Import GitHub/GitLab via Bitbucket Importer

### 6.1. When to Use?

- Repository is on GitHub or GitLab.
- Want to migrate one repository quickly.
- Have clone URL and source token.
- Do not need the importer to auto-migrate PRs/issues/reviews.
- Repository size/refs fit importer and Cloud limits.

### 6.2. UI Workflow

1. Open Bitbucket Cloud.
2. Select **Create → Repository**.
3. Select **Import repository**.
4. Enter the source URL.
5. Select workspace and project.
6. Set repository name.
7. Select private/public per policy.
8. For private GitHub/GitLab repositories, enter a source platform Personal Access Token as prompted by the importer.
9. Select **Import repository**.
10. Once import completes, clone the destination locally to verify.

The importer creates a clone of the Git repository and hosts it on Bitbucket. It does not automatically migrate GitHub Issues/PRs/Actions or GitLab Issues/Merge Requests/CI variables. If such metadata is important, plan a separate export/import.

### 6.3. Azure DevOps and Other Git Hosts

If the source provides a Git clone URL reachable by the Bitbucket importer, you can use the generic Git source/importer. If the importer cannot reach it due to private network, firewall, auth method, or host-specific behavior, use mirror clone/push from a migration host with connectivity to both ends.

For self-hosted Git servers, enable the Git service and provide a clone URL reachable by the importer/migration host. Do not expose a public endpoint solely for migration if a migration host inside a controlled network can be used.

## 7. Method B: Mirror Clone and Push to Bitbucket Cloud

Mirror clone/push is the general-purpose method when both source and destination are Git repositories.

### 7.1. Create Mirror and Backup

```bash
# Clone all refs from source into a bare mirror
git clone --mirror <source-repo-url> checkout-api.git

# Create an offline copy before changing remotes or rewriting history
# Example on Linux/macOS:
cp -a checkout-api.git checkout-api-backup.git

cd checkout-api.git

# Inspect configured refs/remotes
git remote -v
git show-ref --heads
git show-ref --tags
git count-objects -vH
```

A mirror clone is a bare repository without a standard working tree. It is designed to preserve refs and the object database. Keep the backup copy in a safe location separate from the migration working directory.

### 7.2. Add Destination Remote

```bash
git remote add cloud <bitbucket-cloud-repo-url>
git remote -v
```

Use an organization-approved SSH URL or HTTPS URL. With HTTPS, avoid putting credentials directly in the URL if possible; use a credential manager or securely stored token.

### 7.3. Push Branches and Tags

```bash
# Push all branch refs
git push --all cloud

# Push all tags
git push --tags cloud
```

Atlassian documents using a mirror clone followed by pushing all branches and tags to Cloud. On a newly created destination, verify there are no conflicting refs or independent initial commits before pushing.

**Caution with `git push --mirror`:** this command syncs all refs and can delete refs at the destination if they do not exist at the source. Do not use it blindly on a Cloud repository that already contains data, system refs, or is in active use by users. If exact state mirroring is required, understand every ref that will be written/deleted and test on an empty destination first.

### 7.4. Verify Results

```bash
# Compare source mirror refs
git show-ref --heads
git show-ref --tags

# Inspect destination refs without cloning
git ls-remote --heads cloud
git ls-remote --tags cloud

# Verify Git object database integrity locally
git fsck --full
```

Compare:

- Branch and tag names.
- Commit OIDs of key branches/tags.
- Commit counts on main refs.
- Default branch.
- Annotated tags and tag signatures.
- Submodule paths and URLs.
- Git LFS pointers/objects.

If a destination branch/tag is missing, identify which ref failed to push and why. Do not manually create a new branch with the same name just to make counts match.

### 7.5. Update Default Branch

After pushing:

1. Open Repository settings.
2. Select the default branch matching the source, e.g., `main`.
3. Verify branch protection/branch restrictions.
4. Check whether the branch requires build status or merge requirements to be recreated.
5. Verify new clone URLs in README, deployment manifests, and CI configs.

A Git repository may contain many branches, but the default branch setting is hosting-service metadata; it is not determined solely by which branches were pushed.

## 8. Method C: Bitbucket Cloud Migration Assistant for Server/Data Center

### 8.1. When to Use BCMA?

BCMA is built by Atlassian for moving **Bitbucket Server/Data Center to Bitbucket Cloud**. It is the appropriate choice when migrating Git repositories alongside pull requests and supported partial user data.

Do not use BCMA as a general tool to move GitHub, GitLab, or Azure DevOps to Cloud. For those sources, use importer/mirror and a separate migration stream for metadata.

### 8.2. Plan BCMA

1. Confirm source Bitbucket Server/Data Center meets BCMA's version requirements; migration methods documentation states Server 7.0+.
2. Install/update Bitbucket Cloud Migration Assistant on the source.
3. Create an appropriate target Cloud workspace, ideally inside an organization in Atlassian Administration if migrating groups/permissions.
4. Connect source Bitbucket to the destination workspace.
5. Select projects/repositories by migration wave.
6. Select users to migrate.
7. If the workspace is managed by Atlassian Administration, review options for groups, permissions, branch permissions, and branching models.
8. Run pre-migration checks and read all errors/warnings.
9. Save the migration plan and pre-migration report.
10. Run migrations by wave; do not run multiple migrations concurrently when tooling/docs warn only one migration should run at a time.
11. Monitor migration status and handle partial failures.
12. Verify destination before allowing developer cutover.

BCMA can create a Cloud project if a project with the same name does not exist yet; if one with the same name already exists, repositories may be added to that project. Therefore, check naming collisions and existing data in the target workspace before running.

### 8.3. Pre-Migration Checks

BCMA checks condition groups such as:

- Migration assistant version.
- Bitbucket Cloud plan and destination workspace.
- Active users having valid, unique emails.
- Project names/descriptions and formatting limits.
- Source repository existence.
- Repository size within tool/Cloud limits.
- Repository names/slugs not colliding or exceeding limits.
- Whether required migration data can be read from the source.

Preflight results usually fall into three types:

| Status | Meaning | Handling |
| --- | --- | --- |
| Pass | Check condition passed | Continue review |
| Warning | Risk exists, though tool may allow proceeding | Read details, assign risk owner |
| Error/blocker | Not eligible to run | Fix issue then refresh checks |

Do not ignore a warning simply because the Run button remains enabled. Document who accepts the risk and which data may not be transferred.

### 8.4. Users, Groups, and Permissions

- BCMA allows selecting all users or only users with permissions/PR participation in selected repositories.
- Users with invalid emails may be migrated as inactive users.
- Group and permission options are available in workspaces managed by Atlassian Administration.
- Branch permissions and branching models can be selected in the current BCMA flow.
- Permission mapping depends on whether users/groups were selected for migration and exist on Cloud.
- If using IdP/SCIM to sync users/groups, align on the identity source of truth before migration; avoid creating colliding group names or unintentionally aggregating members.
- Inactive users do not retain full permission/branch-model associations like active users.

Read the mapping report carefully and verify permissions at the destination. Do not only compare user/group counts; test sample roles: workspace admin, project admin, repo admin, write, read, branch merge access, and automation identities.

### 8.5. Pull Requests After BCMA

BCMA can transfer title, description, status, diff, comments, tasks, authors, and reviewers. However:

- Nested comments/tasks may be flattened.
- Some comments may appear in outdated comments.
- PR attachments and activity feed are not transferred per current list.
- Pull requests from forks may be affected if fork relationships are not preserved.
- Default reviewers, merge checks, build statuses, and webhooks must be verified/recreated separately.

After migration, pick sample PRs in open, merged, and declined states. Check diff, participants, comments/tasks, source/destination branches, links, and status.

## 9. Migrate Git LFS After Migrating the Git Repository

### 9.1. Why Separate LFS?

Git history holds pointer files, whereas LFS object binaries reside in separate storage. If you only push Git history, the destination may contain pointers without being able to download real files. This is a common mistake when cloning/importing repositories with LFS.

### 9.2. LFS Workflow Using Mirror

```bash
# From a mirror clone with source remote named origin
git lfs install --local

# Fetch all LFS objects from source history
git lfs fetch --all origin

# Confirm LFS endpoint and tracked paths
git lfs env
git lfs ls-files

# Push Git refs to the destination first
git push --all cloud
git push --tags cloud

# Upload all LFS objects to the destination
git lfs push --all cloud
```

If using BCMA, Atlassian provides a separate guide: after BCMA transfers the repository, mirror-clone from Server/Data Center, fetch all LFS objects, configure the LFS URL to Bitbucket Cloud, then push all LFS objects. Verify endpoint, authentication, and workspace LFS quota.

### 9.3. LFS History Rewrite

If the source has large files directly inside Git history that need to be moved into LFS:

- Merely adding `git lfs track` for new files does not remove old blobs from history.
- Use BFG or `git lfs migrate import` to rewrite history.
- Backup the mirror before rewriting.
- Freeze writes and ask all members to push changes beforehand.
- Verify LFS quota is sufficient for every file version in history.
- After rewriting, all commit IDs may change; developers must freshly clone the new repository.
- Force pushes must follow a change plan and occur only on a frozen destination.

Atlassian notes that BFG is a third-party tool not supported by Atlassian as a product; migration history rewrites can take time. Additionally, Bitbucket Cloud maintains internal refs to preserve diffs of merged PRs; therefore, reducing local Git size does not guarantee Cloud's reported repository size drops proportionally. Removing hidden refs requires working with Atlassian Support; this operation may impact PR history.

## 10. Recreate Access Model, Branch Policies, and Pull Request Workflows

### 10.1. Workspace/Project/Repository Access

Create a mapping from source groups to Cloud groups:

| Source Role/Group | Cloud Role/Group | Verification |
| --- | --- | --- |
| Organization owner | Workspace admin | Grant only to needed administrators |
| Team maintainers | Project/repository admin | Can manage settings, members |
| Developers | Write | Can push branches and create PRs |
| Reviewers | Read/Write depending on workflow | Can review/comment and merge if granted |
| CI service identity | Repository/workspace token with minimal scope | Accesses only required repos/APIs |
| External collaborator | Read or Write per contract | Check private repository access |

Do not assume source permissions carry over verbatim when the target system uses a different model. Apply least privilege and verify both direct grants and group-inherited permissions.

### 10.2. Branch Restrictions and Merge Checks

Once Git refs are migrated, recreate:

- Protected branch rules for `main`, `release/*`, `hotfix/*`.
- Specify who can write and who can merge via pull request.
- Minimum approvals/reviewer requirements.
- Build status checks.
- Merge checks for successful builds and unresolved tasks.
- Require re-approval when the source branch changes (if supported by plan/feature).
- Signed commit requirements if needed.
- Merge strategies (merge commit, squash, fast-forward per policy).
- Default reviewers at project/repository level.

Some merge check enforcement is only available on specific plans/features, such as Bitbucket Premium. Distinguish recommended checks from enforced checks. Check license/plan before designing policies.

### 10.3. Pull Request Workflow

- Set default reviewers at project/repository level.
- Verify default target branch.
- Check PR templates and review instructions in the repository.
- Verify merge strategy and delete-source-branch policy.
- Verify commit message conventions, Jira issue keys, and build status integration.
- Guide reviewers on finding old PRs after repository URLs change.
- Update PR links in wikis, runbooks, incident tickets, and release notes.

### 10.4. Webhooks and Integrations

Webhooks are not automatically transferred in many migration paths. Inventory each webhook:

| Field | Details to Record |
| --- | --- |
| Event | push, pull request, tag, deployment, issue (if used) |
| Destination URL | Receiver endpoint |
| Secret/signature | Secret to be reissued/rotated |
| Authentication | Header/token/mTLS if applicable |
| Retry behavior | Receiver idempotency |
| Owner | Responsible team |
| Test | Test event and receiver verification |

Create new webhooks on Cloud once the endpoint is ready. Do not keep both source and destination webhooks active during cutover if the receiver cannot handle duplicate events cleanly.

### 10.5. SSH Keys, Deploy Keys, and Access Tokens

- Developers must update SSH keys or credentials per Cloud accounts.
- Deploy keys/service credentials must be recreated and scoped to the right repositories.
- Create dedicated access tokens for automation.
- Do not copy source platform tokens to Cloud.
- Rotate tokens after cutover.
- Verify CI can clone private repositories using the right identity.
- Audit unused deploy keys and revoke keys of retired services.

## 11. Migrate CI/CD to Bitbucket Pipelines or Keep External CI

### 11.1. CI Does Not Have to Move Simultaneously with Git

Bitbucket Cloud can connect to Jenkins, Bamboo, or other CI tools. You can migrate repositories first, keep running the old pipeline during transition, and then migrate CI in waves.

If moving to Bitbucket Pipelines:

- Create `bitbucket-pipelines.yml` at repository root.
- Convert build stages, caches, artifacts, test reports, and deployment steps.
- Choose Cloud runners or self-hosted runners.
- Recreate workspace/repository/deployment variables.
- Recreate deployment environments and deployment permissions.
- Configure OIDC/secret manager if used by design.
- Configure concurrency, timeouts, caches, artifacts, and parallel steps.
- Run the pipeline on a test branch before enabling for `main`.

### 11.2. Migrating from Jenkins

Atlassian provides guides and a converter for declarative Jenkins pipelines (Groovy) to Bitbucket Pipelines YAML:

- The automated converter supports **declarative pipelines**; scripted pipelines are not supported by the converter.
- The tool only generates a starting point; the Jenkins plugin ecosystem cannot be converted completely automatically.
- Check which Jenkins plugins are supported by the converter.
- Manually recreate variables/secrets in Bitbucket Cloud.
- Reconfigure cron/scheduled builds in the Pipelines UI if needed.
- Test each stage, deployment, and artifact retention.
- For mission-critical workflows, roll out per repository and consider hybrid Jenkins + Pipelines during transition.

### 11.3. Variables and Secrets

Bitbucket Pipelines supports variables at workspace, repository, deployment, and pipeline levels. Deployment variables can override repository/workspace values per scope. Secured variables are encrypted/masked in logs; secrets must not be placed in YAML or commits.

Checklist:

- [ ] List variable names and scopes at source.
- [ ] Recreate non-secret variables.
- [ ] Issue new secrets; do not copy plaintext secrets into the migration register.
- [ ] Use secured variables or an external secret manager.
- [ ] Recreate deployment environments: test, staging, production.
- [ ] Recreate environment restrictions and deployment permissions.
- [ ] Rotate credentials and revoke source tokens after cutover completes.
- [ ] Verify logs do not leak secrets.

### 11.4. Self-Hosted Runners

If builds need access to private networks, internal registries, hardware, or proprietary tools:

- Evaluate self-hosted runners.
- Configure runner labels and repository/workspace associations.
- Grant network egress/ingress per least privilege.
- Do not share runners carrying production secrets with untrusted jobs.
- Verify Docker images, toolchains, caches, artifact paths, and concurrency.
- Check runner registration tokens and runner admin rights.

### 11.5. Minimal Pipeline Example

Illustrative example for a Node.js repository. Replace image, commands, and tests to fit the real project.

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Install, test, and build
        caches:
          - node
        script:
          - npm ci
          - npm test
          - npm run build
        artifacts:
          - dist/**

  branches:
    main:
      - step:
          name: Validate main
          caches:
            - node
          script:
            - npm ci
            - npm test
            - npm run build
```

Commit this YAML to a test branch, enable Pipelines in repository settings, and check results. Before attaching merge checks to `main`, verify build status updates on the right commit.

## 12. Freeze, Final Sync, and Cutover

### 12.1. Seed Migration

For large repositories or many users:

1. Create destination workspace/project/repository.
2. Run initial import or mirror clone/push.
3. Transfer LFS objects.
4. Recreate access policies, branch restrictions, and CI settings in a test environment.
5. Run smoke tests.
6. Keep the source active while users continue working, without announcing the destination as the primary source yet.

### 12.2. Freeze Window

Before cutover:

- Announce freeze timing to developers, CI owners, and release managers.
- Require pushing all local commits to the source.
- Merge or decide clearly on open PRs.
- Halt source CI jobs that might push tags/commits.
- Pause merges/writes on the source.
- Record source commit OIDs, branch list, and tag list.
- Confirm zero pending LFS uploads.
- Take backups/snapshots per source platform policy.

### 12.3. Final Sync

With the mirror workflow:

```bash
# Refresh the mirror from the source after writes have been frozen
git fetch --prune origin

# Push the final branch and tag state
git push --all cloud
git push --tags cloud

# Push any LFS objects added since the seed migration
git lfs fetch --all origin
git lfs push --all cloud
```

This is an example for a mirror with `origin` as source and `cloud` as destination. If branches/tags were deleted at the source between seed and cutover, inspect and handle target refs intentionally; `git push --all` does not automatically delete branches removed at the source. Do not use `--mirror` to delete destination refs without checking impact.

### 12.4. Cutover

1. Confirm destination validation PASS.
2. Shift write/merge permissions to Cloud per plan.
3. Update clone URLs in READMEs, developer docs, and scripts.
4. Update CI checkout URLs, webhook receivers, deploy keys, and service credentials.
5. Update submodule URLs in `.gitmodules`.
6. Update Jira links, status checks, and build integrations.
7. Have developers update remotes:

```bash
git remote set-url origin <bitbucket-cloud-repo-url>
git remote -v
git fetch origin
```

8. Instruct developers to perform a fresh clone if history was rewritten (e.g., LFS migration or purging secrets from history).
9. Keep source read-only during the agreed rollback window.
10. Do not allow both platforms to receive parallel writes without a bidirectional sync strategy.

## 13. Post-Migration Verification

### 13.1. Git Integrity

- [ ] All critical branch names exist.
- [ ] Branch OIDs match source at freeze time.
- [ ] Tags are complete, including key annotated tags.
- [ ] Default branch is correct.
- [ ] Commit history and author metadata are preserved.
- [ ] Fresh clone succeeds.
- [ ] Test fetch/push succeeds.
- [ ] Submodule URLs are reachable.
- [ ] Git LFS files download properly, not just pointer files.
- [ ] Repository size is within limits with headroom.

### 13.2. Collaboration Workflow

- [ ] Workspace members/groups are accurate.
- [ ] Repository visibility is correct.
- [ ] Read/write/admin permissions are accurate.
- [ ] Branch restrictions function properly.
- [ ] Merge checks enforce properly per plan and branch.
- [ ] Default reviewers are accurate.
- [ ] New PR creation, review, comment, and test merge succeed.
- [ ] Required historical PRs are accessible.
- [ ] Jira issue links/commit references work.
- [ ] Webhooks receive expected events and receivers do not mishandle duplicates.

### 13.3. CI/CD and Release

- [ ] Pipeline checks out the right branch.
- [ ] Variables/secrets are provisioned and masked.
- [ ] Runners are online with matching labels.
- [ ] Build/test/lint succeed.
- [ ] Artifacts are stored and downloaded accurately.
- [ ] Deployment environments are accurate.
- [ ] Approvals/restrictions function properly.
- [ ] Build statuses attach to commits/PRs.
- [ ] Release/tag workflows run correctly.
- [ ] Monitoring, notifications, and incident runbooks are updated.

### 13.4. User Acceptance Testing

Select representatives for:

- Repository owner.
- Developer who frequently pushes/branches.
- Pull request reviewer.
- CI/CD engineer.
- Release manager.
- Workspace/project administrator.
- Security/compliance owner.

Each person validates their actual workflow, rather than merely checking whether the repository appears in the UI.

## 14. Rollback and Coexistence Strategy

Rollback must be designed before cutover.

### 14.1. Simplest Rollback

If Cloud has not received writes yet:

- Keep source read-only or merges frozen.
- If smoke tests fail, reopen the source per the change plan.
- Notify developers of the old remote URL.
- Fix issues on Cloud and rerun migration.

### 14.2. When Cloud Has Already Received Writes

If Cloud already has new commits/PRs:

- Do not turn the source writable immediately without reconciling commits.
- Identify which branches changed on each side.
- Choose a source of truth per repository.
- Cherry-pick/rebase or re-mirror according to a controlled plan.
- Avoid force pushes that lose new commits.
- Maintain a log of decisions and approvals.

There is no safe automatic rollback if both platforms receive writes concurrently. Best practice is a short freeze window, a single destination source of truth, and a defined read-only retention period for the old system.

## 15. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Importer cannot access private GitHub/GitLab | Bad PAT scope/expired, wrong clone URL, SSO policy | Generate PAT with proper permissions, verify URL and source authentication |
| Importer cannot access self-hosted Git | Firewall, DNS, TLS, or Git service unreachable from importer | Use migration host with network access and mirror push |
| Push rejected due to repository too large | Git repository exceeds Cloud limit | Analyze objects, remove generated files, move binaries to LFS, or rewrite history |
| Push rejected due to file over 100 MB | Default push file size limit enabled | Move file to LFS or review setting with workspace/repo admin |
| Clone succeeds but LFS download fails | LFS objects not fetched/pushed or wrong auth endpoint | Run `git lfs fetch/push --all`, verify LFS endpoint |
| Missing branches after migration | Pushed only current branch, remote refs out of sync | Compare `show-ref` and `ls-remote`, push missing branches |
| Missing tags | Forgot to push tags | Run `git push --tags cloud` after reconciling |
| Wrong default branch | Branch setting is separate metadata | Change default branch in repository settings |
| Missing PR history | Used generic importer/mirror from GitHub/GitLab/Azure DevOps | Migrate PR metadata with separate tool/process if available; Git mirror does not create PRs |
| BCMA reports email errors | Duplicate or invalid user email | Standardize emails, check duplicates/identities before running |
| Wrong permission mapping | Groups/users not migrated or mismatched identities | Check migration selections, group collisions, and Cloud permissions |
| PR comments display differently | Nested comments/tasks flattened | Check outdated comments and inform reviewers |
| PR from fork lost link | Fork relationship not preserved | Merge necessary PRs before migration; recreate fork workflow on Cloud |
| Submodule checkout fails | `.gitmodules` still points to source URL | Update Cloud URL, commit change, and check access |
| Pipeline fails after cutover | Secrets/variables/runners not recreated | Compare env variables, secret scopes, images, network, and runner labels |
| Webhook receiver misses events | Webhooks not auto-migrated or bad endpoint secret | Recreate webhook, rotate secret, and test event |
| Build status missing on PR | CI integration/status API not connected | Configure integration/commit status reporter and verify commit hash |
| Duplicate repository name/project | Destination already has matching repo/project | Resolve mapping before migration; do not overwrite existing repositories |
| Migration stops mid-run | BCMA run stopped/failed or concurrent migrations running | Inspect migration details, fix blockers, follow retry guidance; inspect created Cloud data |
| Cloud repo size not reduced after LFS rewrite | Cloud has hidden refs keeping PR diffs | Contact Atlassian Support; do not assume local GC freed Cloud storage |
| User cannot push after cutover | Access level/token/key incorrect | Verify repo permissions, branch restrictions, and new credentials |
| Source and Cloud have differing commits | Dual writes during coexistence | Stop writes, pick source of truth, reconcile branches carefully |

## 16. Case Study: Migrating a Checkout Service from GitLab to Bitbucket Cloud

### 16.1. Fictional Context

A team has repository `checkout-api` on GitLab:

- 42 branches, 80 tags.
- 15,000 commits.
- Git repository 1.1 GB.
- Git LFS 2.5 GB.
- 3 submodules.
- 8 open merge requests.
- GitLab CI with 5 pipeline stages.
- 12 CI variables, 4 secrets.
- Protected `main` and release branches.
- 3 webhooks to chat, deployment service, and security scanner.

The team wants to move to workspace `commerce-eng`, project `PAY`, repository `checkout-api`.

### 16.2. Strategy Selection

Use mirror clone/push because the source is GitLab, Git history/branches/tags must be preserved, and the importer is not needed to transfer merge requests. Create separate migration streams for merge requests to archive, CI/CD, secrets, protected branches, webhooks, and LFS.

### 16.3. Execution

1. Inventory branches/tags, submodules, LFS, MRs, variables, and webhooks.
2. Create a private repository in the Cloud workspace.
3. Mirror clone the GitLab repository.
4. Backup the mirror.
5. Fetch all LFS objects.
6. Push branches and tags to Cloud.
7. Push all LFS objects.
8. Update `.gitmodules` to Cloud URLs in a post-cutover change commit.
9. Create branch restrictions for `main` and release branches.
10. Recreate merge checks, reviewers, and webhooks.
11. Convert GitLab CI stages into `bitbucket-pipelines.yml` or decide to keep external CI.
12. Recreate variables/secrets using secured variables or a secret manager.
13. Run test clone, LFS checkout, build, PR, and deployment.

### 16.4. Cutover

- Freeze GitLab pushes and merge requests.
- Fetch final refs from source.
- Push final branches/tags/LFS.
- Compare branch/tag OIDs.
- Update developer remotes and CI checkout URLs.
- Open write permissions on Cloud.
- Keep GitLab read-only during the rollback period.
- Retire the GitLab project only when owners sign off on acceptance.

### 16.5. Acceptance Criteria

| Criterion | Expected Outcome |
| --- | --- |
| Git history | 15,000 commits reachable via refs |
| Branch/tag | 42 branches, 80 tags reconciled |
| LFS | All needed LFS files downloadable |
| Submodules | All 3 URLs accessible from Cloud |
| PR workflow | New PRs creatable/reviewable/mergeable; old MRs archived or moved via separate process |
| CI | 5 stages tested on new pipeline or external CI |
| Secrets | 4 secrets reissued and masked |
| Access | Team has proper rights, external collaborators have no excess access |
| Webhooks | 3 receivers get events without mishandling duplicates |
| Cutover | Source read-only, Cloud is source of truth |

Figures above are learning examples, not guarantees of migration duration or outcomes.

## 17. Hands-On Exercise: Migrating a Small Git Repository to Bitbucket Cloud

### 17.1. Objective

Practice mirror clone/push, verify branches/tags, configure permissions, and run smoke tests on the target repository.

### 17.2. Preparation

- A lab Git repository with at least 3 branches, 2 tags, and multiple commits.
- A Bitbucket Cloud workspace for lab use.
- An empty and private destination repository.
- An SSH key or token granted minimal permissions.
- Git client installed.
- Git LFS client if the repository uses LFS.

Do not use production repositories or data with real secrets in the lab.

### 17.3. Practice Mirror Migration

```bash
# Clone source into a mirror
git clone --mirror <source-url> migration-lab.git

# Enter the bare mirror
cd migration-lab.git

# Record source refs before pushing
git show-ref --heads
git show-ref --tags

# Add Bitbucket Cloud destination
git remote add cloud <bitbucket-cloud-url>

# Push all branches and tags
git push --all cloud
git push --tags cloud

# Compare refs on destination
git ls-remote --heads cloud
git ls-remote --tags cloud
```

If LFS is present, fetch/push all LFS objects with the corresponding commands before acceptance.

### 17.4. Set Up Cloud Workflow

1. Confirm the repository is private.
2. Create developer/reviewer groups.
3. Grant read/write/admin per role.
4. Set the default branch.
5. Add branch restriction for `main`.
6. Configure merge checks suitable for the plan.
7. Create a test PR and review it.
8. Add a minimal pipeline YAML or connect external CI.
9. Create a test webhook endpoint if the lab has a receiver.
10. Check audit/access per workspace requirements.

### 17.5. Deliverables

Submit a migration register for the lab repository including:

- Source URL and destination URL (no credentials).
- Branch/tag list and reconciliation result.
- Commit count and Git object size.
- LFS inventory/verification if applicable.
- Destination permissions.
- Default branch and branch restrictions.
- Pipeline/CI test results.
- Webhook test results.
- Non-migrated metadata and archiving plan.
- Rollback plan and accountable owner.

### 17.6. Rubric

| Criterion | Passing Standard |
| --- | --- |
| Method selection | Distinguishes importer, mirror, and BCMA |
| Git data | Branches/tags/history preserved and reconciled |
| LFS | No pointer files missing objects |
| Destination | Correct workspace/project/repo, private |
| Access | Role-appropriate permissions, no excess tokens |
| Workflow | PR/merge checks/build statuses functional |
| Cutover | Includes freeze, final sync, and source-of-truth |
| Evidence | Includes reports, logs, and checklists |
| Rollback | Plan ready before Cloud receives writes |

## 18. Self-Check Questions

1. When should you use the Bitbucket importer versus mirror clone/push?
2. Why does the GitHub/GitLab importer not automatically transfer pull requests and issues?
3. What Git components does a mirror clone preserve?
4. Do commit author emails automatically become Cloud account identities?
5. Why must branches/tags be inventoried before migration?
6. Why should destinations be created private by default?
7. Under what size is it recommended to keep Cloud repositories?
8. What Cloud repository size limit is stated in the documentation?
9. How are pushes with files larger than 100 MB handled by default settings?
10. Does `.gitignore` delete already committed binaries from history?
11. Why must Git LFS objects be transferred separately?
12. Which command fetches all LFS objects from source?
13. Which command pushes all LFS objects to Cloud?
14. Why must LFS quota be verified before migration?
15. Is Git LFS locking supported by Bitbucket Cloud?
16. Which platforms is BCMA designed to migrate from?
17. Which pull request fields can BCMA transfer?
18. Why might nested PR comments/tasks display differently after migration?
19. Which data is not transferred by BCMA, such as webhooks and Marketplace app data?
20. Why must fork relationships be inspected?
21. In which file must submodule URLs be updated?
22. Why can invalid user emails impact migration?
23. What workspace condition applies to migrating groups/permissions?
24. Why is the pre-migration report more important than a general overview table?
25. Why should multiple BCMA migrations not run simultaneously?
26. Why are `git push --all` and `git push --tags` two separate steps?
27. What is the risk of running `git push --mirror` on a destination that already has data?
28. Is the default branch a Git ref or a repository setting?
29. Why must source writes be frozen before final sync?
30. Why should both source and Cloud not accept writes simultaneously?
31. How do branch restrictions differ from merge checks?
32. Why must default reviewers be checked separately?
33. Should webhook secrets be copied verbatim from source?
34. Why must CI variables/secrets be recreated?
35. Which pipeline type does the Jenkins converter support, and what are its limits?
36. Why must runners be tested after cutover?
37. Why is clone success not enough to conclude migration succeeded?
38. When must Atlassian Support be contacted about repository size after an LFS rewrite?
39. Why do Git LFS pointer files not prove LFS objects exist at the destination?
40. How does rollback become complex if Cloud has already received new commits?
41. Why must `.gitmodules` and URLs be verified?
42. Where should non-migrated metadata be stored?
43. Who needs to participate in user acceptance testing?
44. When can the source platform be retired?
45. What evidence does a migration acceptance record require?

## 19. Official References

### Import and Git Mirror

- [Import or convert code from an existing tool](https://support.atlassian.com/bitbucket-cloud/docs/import-or-convert-code-from-an-existing-tool/): importer, Git hosting sources, and converting SVN to Git.
- [Import a repository from GitHub or GitLab](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository-from-github-or-gitlab/): importer and source Personal Access Token.
- [How to git push an existing repository/project to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/how-to-git-push-an-existing-repository-project-to-bitbucket-cloud/): mirror clone, Cloud remote, and pushing branches/tags.
- [Git documentation — git-clone](https://git-scm.com/docs/git-clone): clone and mirror behavior.
- [Git documentation — git-push](https://git-scm.com/docs/git-push): pushing refs, branches, tags, and mirror risks.

### Bitbucket Server/Data Center to Cloud

- [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/): when to use BCMA and migration limits.
- [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/): migration plan, users, groups, permissions, branch settings, preflight, and execution.
- [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/): Git/PR data, LFS, forks, submodules, and Marketplace app limitations.
- [Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/): preparing source, data, and migration readiness.
- [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/): verifying Cloud site, users, permissions, branch rules, webhooks, merge checks, and Jira integration.

### Git LFS, Repository Limits, and Large Files

- [Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): 2 GB recommended, 4 GB repository limit, 100 MB push setting, and large files.
- [Storage policy for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/): LFS quotas by plan.
- [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/): enabling LFS on existing repos.
- [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/): transfer/fork/archive limitations and LFS locks.
- [Guide to migrating repositories containing LFS from Bitbucket Data Center to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/guide-to-migrating-repositories-containing-lfs-from-bitbucket-server-data-center-to-bitbucket-cloud/): fetching/pushing LFS objects after BCMA.
- [Moving Git Large Files to Git LFS in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/): using `git lfs migrate import` to rewrite history.
- [Use BFG to migrate a repo to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/): BFG workflow and history rewrite/hidden PR refs warnings.

### Access, Branch Policy, and CI/CD

- [Workspace-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-token-permissions/): token scopes and permissions.
- [Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/): per-repository token permissions.
- [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): branch access rules.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): merge checks and successful build requirements.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): workspace/repository/deployment variables and secured secrets.
- [Migrate to Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/migrate-to-bitbucket-pipelines/): CI/CD migration options.
- [How to migrate from Jenkins to Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/how-to-migrate-from-jenkins-to-bitbucket-pipelines/): Jenkins declarative converter, limits, and secret migration.

> **Key Takeaway:** Migrating a Git repository and migrating the entire development workflow are two distinct scopes. With GitHub/GitLab/Azure DevOps, the importer or mirror clone/push transfers Git data; PRs, issues, permissions, webhooks, CI secrets, and pipelines require separate plans. With Bitbucket Server/Data Center, evaluate BCMA and the pre-migration report to know exactly which PR/user/permission data can be transferred. Git LFS objects must always be inspected and transferred separately. Proceed to cutover only once branches, tags, commits, LFS, access, PR workflows, CI/CD, webhooks, and rollback have all been verified.
