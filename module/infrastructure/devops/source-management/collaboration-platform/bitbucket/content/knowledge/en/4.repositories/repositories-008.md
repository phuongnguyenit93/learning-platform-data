# Moving a repository between projects or workspaces

## 1. Lesson objectives

In Bitbucket Cloud, development teams often need to reorganize repositories when a product transitions to a new owning team, when multiple repositories are grouped by product, or when an organization consolidates workspaces. Two operations frequently confused are **changing a repository's project** and **transferring repository ownership to another workspace**. They have very different effects on Git addresses, access permissions, branch controls, and automation.

This lesson belongs to the **Repositories** chapter of the Bitbucket collaboration module. Learners will practice identifying the exact move target and assessing impacts on the Git repository, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and related security components.

After this lesson, you can:

- Distinguish **workspace**, **project**, and **repository** in Bitbucket Cloud.
- Move a repository to another project **within the same workspace** via repository settings.
- Initiate a **Transfer repository** request to another workspace, understand recipient acceptance, and select the target project.
- Anticipate impacts on access permissions, Git remote URLs, project permissions, branch restrictions, reviewers, and Pipelines configuration.
- Update Git remotes locally, verify fetch/push after moving, and coordinate updates to external integrations.
- Plan pre-move and post-move checks to minimize disruption to team collaboration.

> **Scope:** Content applies to **Bitbucket Cloud** at `https://bitbucket.org`. Bitbucket Data Center has a different UI, permissions model, and move procedure. Menu labels in Cloud may be adjusted by Atlassian over time; rely on the corresponding functional names when operating.

## 2. Understanding repository ownership structure

```mermaid
flowchart TD
    W1["Workspace: engineering-team"] --> P1["Project: BACKEND"]
    W1 --> P2["Project: PLATFORM"]
    P1 --> R["Repository: catalog-api"]
    P2 --> R2["Repository: service-utils"]
    W2["Workspace: platform-team"] --> P3["Project: SERVICES"]
    R -. "Change project within same workspace" .-> P2
    R -. "Transfer ownership to another workspace" .-> P3
```

| Component | Role | What to remember when moving |
| --- | --- | --- |
| **Workspace** | Space owning repositories and managing members, groups, and global options. | The Workspace ID is part of the Git URL; changing workspaces changes the repository URL. |
| **Project** | Groups related repositories inside **one workspace**, and may hold project-level permissions and policies. | Changing projects within the same workspace does not transfer repository ownership to another workspace. |
| **Repository** | Specific Git repository with source code, commits, branches, tags, PRs, and related features. | A repository is assigned to a project and has its own permissions/configs alongside inherited settings. |
| **Repository slug** | Repo identifier in paths, e.g., `catalog-api`. | Slugs must be unique per workspace; two projects in the same workspace cannot contain two repos with the same slug. |
| **Git remote** | URL used by team machines to `clone`, `fetch`, `pull`, and `push`. | Changing projects within the same workspace usually keeps the URL unchanged; transferring workspaces changes the URL. |

Example repository URL:

```text
https://bitbucket.org/engineering-team/catalog-api.git
```

If moved from project `BACKEND` to project `PLATFORM` while remaining in workspace `engineering-team`, the Git URL still uses `engineering-team/catalog-api` because **the project is not part of the Git URL**.

If transferred to workspace `platform-team` while keeping slug `catalog-api`, the new URL becomes:

```text
https://bitbucket.org/platform-team/catalog-api.git
```

The workspace and repo names above are examples. In practice, copy the URL from the repository's **Clone** button after moving to avoid mistakes in workspace ID or slug.

### Two paths to take

| Question | If the answer is... | Action |
| --- | --- | --- |
| Will the repository stay in the **current workspace**? | **Yes** | Select another project in **Repository settings → Repository details**. |
| Does the repository need to belong to **another workspace**? | **Yes** | Execute **Transfer repository** and wait for the recipient admin/representative to accept. |
| Do you only want another team to read or contribute while keeping the current owner? | **Yes** | Consider granting appropriate **repository/project permissions** instead of moving the repository. |
| Do you need an independent copy to develop a separate product line? | **Yes** | Evaluate cloning/forking or creating a new repository; a transfer **changes ownership**, it does not create a second copy. |

## 3. General preparation before moving

Moving an active repository can affect teammates pushing code, unmerged PRs, build systems, webhooks, and service account permissions. Choose a coordinated window and clearly announce **which repository, destination, owner, and verification time**.

### 3.1. Gathering baseline information

Record the following in an authorized administrative channel:

- Source Workspace ID, source project, repository name/slug, current Git URL, and **Private/Public** status.
- Target Workspace ID and target project; confirm the project exists and can accept the repository.
- Source repo administrators and target workspace administrators able to accept the transfer.
- Default branch, branch restrictions, merge checks, default reviewers, open PRs, and review rules.
- Members/groups with **Read / Write / Admin**, project-level permissions, and automated accounts (bots/service accounts).
- Whether Bitbucket Pipelines is used; **workspace/repository/deployment** variables, runners, deployment environments, and CI/CD integrations.
- Webhooks, external services, deployment configs, docs, and scripts storing the old URL.
- Repository issue tracker and wiki if enabled, along with their privacy policies.

To cross-check source code before and after transfer, a member with read access can run in an existing clone:

```bash
git remote -v
git branch -a
git log -1 --oneline
git ls-remote --heads origin
git ls-remote --tags origin
```

`git ls-remote` only reads existing refs from the remote. Record **commit hashes of the default branch and key release tags**; never put passwords, API tokens, or secret keys into the record.

### 3.2. Identifying required permissions

- **Changing project:** the operator needs permission to edit repository details and assign the repo to the target project; if lacking permissions, ask an administrator.
- **Transferring workspace:** per Atlassian, **repository admin rights at the source** are required to send the request. The recipient owner or admin must accept; during acceptance, they select a project in the target workspace.
- **Reconfiguring after transfer:** appropriate admins in the target workspace/project/repository are needed to re-grant permissions, set branch policies, and update Pipelines configs.

Do not use shared accounts or over-provision permissions just to complete a move. If your project has an internal approval process, complete it before changing ownership.

### 3.3. Checking privacy compatibility

Projects in Bitbucket Cloud can be public or private. **You cannot move a public repository into a private project** per Atlassian's documentation on adding repositories to a project. When transferring to another workspace, privacy settings of the workspace, project, repository, issue tracker, and wiki can also affect acceptance.

Do not switch a repository from Private to Public just to bypass a UI error: doing so can expose source code. Select a target project and configuration compatible with security policy first, and consult an administrator if the UI reports an error.

## 4. Case A — Moving a repository to another project within the same workspace

**Example:** Repository `catalog-api` currently belongs to project `BACKEND` in workspace `engineering-team`. The team wants to assign it to project `PLATFORM` while keeping workspace `engineering-team`.

### Step 1: Verify the target project

1. Open the current workspace, select **Projects**, and verify that project `PLATFORM` exists.
2. Check whether the target project is public or private, along with member permissions, project-level branch restrictions, merge checks, branching model, and default reviewers.
3. Ensure repository privacy is compatible with the target project. If the project does not exist yet, ask a **workspace admin** to create it per team policy.

### Step 2: Change the repository's project

1. Open repository `catalog-api` on Bitbucket Cloud.
2. Next to the repository name in the sidebar, select **More actions (⋯) → Settings** to open **Repository settings**.
3. Under **Repository details**, locate the **Project** field.
4. Select the target project `PLATFORM` from the list.
5. Select **Save repository details**.

Per Atlassian documentation, the breadcrumb at the top of the page updates to show the new project. Click the project name in the breadcrumb to confirm the repository now sits in the expected location.

### Step 3: Verify after changing projects

1. Open **Projects → PLATFORM** in workspace `engineering-team`; confirm `catalog-api` appears.
2. Confirm the Clone URL still uses the old workspace ID and slug. Normally **no change** to local `git remote` is required.
3. Verify people who need access have the intended Read/Write rights via **project permissions** or **repository permissions**.
4. Open **branch restrictions**, **merge checks**, **default reviewers**, and **merge strategies** to see how the new project's policies affect the repo.
5. If using Pipelines, run an appropriate test and verify service accounts or keys still hold required permissions.

**Watch out:** Permissions and rules configured at the project level can apply to repositories inside that project. Thus, even though the Git URL stays the same, push/merge capabilities or automatic reviewer lists can change after reassigning a repo to a new project.

## 5. Case B — Transferring a repository to another workspace

**Example:** Repository `engineering-team/catalog-api` transfers ownership to workspace `platform-team` and is placed in project `SERVICES`. This is an ownership transfer involving a **sender** and a **recipient**.

```mermaid
sequenceDiagram
    participant S as Source Repo Admin
    participant B as Bitbucket Cloud
    participant D as Target Workspace Admin
    S->>B: Repository settings → Transfer repository
    S->>B: Enter target Workspace ID
    B-->>S: Show transfer pending notice
    B-->>D: Send acceptance invitation via email
    D->>B: Select target project and Accept
    B-->>S: Repository now belongs to new workspace
    B-->>D: Repo URL is updated
```

### Step 1: Coordinate with the recipient

The target workspace owner must confirm:

- The **exact** Workspace ID (distinct from the workspace display name).
- That the target project exists, the recipient can accept transfers, and privacy policies allow accepting the repo.
- A plan to re-grant permissions to development teams, reviewers, bots, and deployment accounts.
- A plan to recreate variables/secrets, runners, and integrations at the destination.

If you plan to mirror the source workspace's project structure, create the matching project in the target workspace before initiating the transfer.

### Step 2: Send the transfer request from the source workspace

1. Open repository `catalog-api` in workspace `engineering-team`.
2. Select **More actions (⋯) → Settings** next to the repository name.
3. Under **Repository details**, select **Manage repository** in the top-right corner.
4. Select **Transfer repository**.
5. Enter the destination **Workspace ID**, e.g., `platform-team` (not the full URL and not a project key).
6. Double-check the target workspace name, then select **Transfer** to submit the request.

Bitbucket displays a notice that the transfer request is pending. Atlassian emails an accept/decline link to the receiving workspace's owners/administrators. Until accepted, the repo **has not completed transfer**; the sender can cancel the pending request from the UI if needed.

### Step 3: Recipient accepts and chooses the project

1. An administrator or authorized user of `platform-team` opens the transfer request email.
2. Click the link to the **Transfer repository ownership** page and log in with the appropriate account if prompted.
3. Review the repository and source/target workspaces on screen.
4. Select project **SERVICES** in the receiving workspace.
5. Click **Accept**.

Once accepted, the repository appears in the target workspace, Bitbucket updates the repository URL on the server, and the repository is assigned to the chosen project. If the recipient clicks **Reject**, the request fails to complete and the sender is notified.

### Step 4: Verify permissions after transfer

This is a **mandatory** operational and security step:

- Per Atlassian, a transferred repository **loses access groups from the old location** and **does not automatically inherit default groups** at the destination. Administrators must re-grant appropriate permissions.
- The previous owner **retains admin permission** on the repository in the new location per Atlassian's transfer guide; inspect **Repository permissions / User and group access** and adjust or revoke it if no longer appropriate.
- Check **project-level** permissions at the destination, as they may grant access to every repo in the project, including the newly transferred repo.
- Verify service accounts, tokens, SSH keys, or access keys used by CI/CD have the right scope and access after the transfer.
- Review project-level branch restrictions, merge checks, default reviewers, and merge strategies; settings previously defined at the source project level must be reconfigured in the new project to maintain equivalent policy.

**A repository does not become public simply by transferring workspaces.** However, check privacy, inherited permissions, and who can effectively access it at the destination to avoid exposing source code or accidentally locking out teammates.

## 6. Updating Git remote URLs after transferring workspaces

After transfer, the Git path changes according to the **target workspace ID**. Atlassian recommends that all members with existing clones update their remote URL or re-clone. **There is no need to delete `.git`, create new commits, or rewrite Git history** to update the remote address.

### 6.1. Inspect current URLs

Inside the local repo directory:

```bash
git remote -v
git branch --show-current
```

Example old remote:

```text
origin  git@bitbucket.org:engineering-team/catalog-api.git (fetch)
origin  git@bitbucket.org:engineering-team/catalog-api.git (push)
```

### 6.2. Copy the new URL from Clone and update

On the transferred repository, click **Clone** and copy the matching **SSH or HTTPS** URL. If the local repo uses remote `origin` with SSH:

```bash
git remote set-url origin git@bitbucket.org:platform-team/catalog-api.git
git remote -v
```

Or if using HTTPS with a credential manager:

```bash
git remote set-url origin https://bitbucket.org/platform-team/catalog-api.git
git remote -v
```

The URLs above are examples. If your actual remote is named `bitbucket` or something else, use that exact name instead of `origin`. If the repository has a custom push URL (`pushurl`), inspect and update it separately per approved config.

**Never put API tokens or passwords into URLs** stored in `.git/config`, team docs, or shell history. Use SSH keys or a credential manager with organization-approved authentication.

### 6.3. Verify connectivity

```bash
git ls-remote --heads origin
git fetch origin
git remote -v
```

The first two commands primarily verify **read access** and the remote URL. If the team needs to verify write access, use a **test branch** in an allowed repository, make a valid commit, and open a PR per workflow. **Never use `git push --force` or push directly to the default branch** just to test after a move.

If fetch fails, check the logged-in account, SSH key/API token, repo permissions in the new workspace, and re-granted groups/permissions. Do not treat an old URL that still opens as proof that external systems have updated properly; update every hard-coded reference to the old URL.

### 6.4. Other places requiring path updates

Beyond developer Git clones, find and update references tied to workspace/slug:

- Documentation and READMEs, wiki links, and links in Jira/issue trackers or external work management tools.
- `git clone` commands in external CI/CD, build jobs, deployment scripts, shell scripts, and source management config files.
- Repository URLs in IDEs, credential managers, mirror/backup systems, and automation bots.
- Webhooks or event-receiving apps if they filter by workspace ID, repo URL, or specific identifiers.
- Links to PRs, commits, branches, or docs shared outside Bitbucket.

Bitbucket updates server-side URLs upon transfer, **but you should not rely entirely on old URLs** or assume every integration tracks the move automatically. Re-test every critical link and integration.

## 7. Impact assessment across team components

| Component | Change project within same workspace | Transfer to another workspace |
| --- | --- | --- |
| **Git commits / branches / tags** | Repository remains the same codebase; verify history afterward. | Commit history moves with the repo per Atlassian guide; cross-check key branches/tags after transfer. |
| **Git URL** | Unchanged if workspace ID and slug are unchanged. | Changes to target workspace ID; update local remotes and scripts. |
| **Issue tracker / wiki** | Remains with repository; check permissions and visibility. | Atlassian states issue tracker and wiki move with the repository; check privacy and links. |
| **Project permissions** | New project-level permissions may apply to the repository. | Inspect target project permissions and reconfigure member/group access properly. |
| **Access groups** | Check project/repo permission relationships. | Old repo access groups are dropped and target defaults are not auto-inherited; re-grant permissions. |
| **Branch restrictions / merge checks** | Check rules from the new project and repo-level settings. | Settings from the old project do not automatically appear in the new project; reconfigure if needed. |
| **Default reviewers / merge strategy** | New project-level lists/policies may affect PRs. | Check and recreate target project settings per team policy. |
| **Open PRs, reviews, and links** | Verify status, reviewer permissions, and merge conditions. | Check open PRs, reviewers, links, and permissions after ownership changes; do not assume all integrations keep working. |
| **Bitbucket Pipelines** | Verify builds under new project permissions and policies. | Verify build execution and environments; **Deployment variables are not transferred** per Atlassian docs. |
| **Workspace variables / runners** | Remain in current workspace, but verify access/usability. | Depend on target workspace; audit and configure needed variables/runners at destination. |
| **Webhooks / external integrations** | Verify event conditions and permissions if project changed. | Re-test endpoints, subscriptions, tokens, and systems using old URLs. |

### 7.1. Pipelines and deployment secrets

A risk explicitly noted by Atlassian: **Deployment variables configured for Bitbucket Pipelines do not transfer with the repository** during a workspace transfer. Before sending a transfer request, authorized staff must inventory **names, environment scopes, purposes, and storage locations** of these variables. Back up secret values only inside an **organization-approved secret vault**; never place them into Markdown, public tickets, PR comments, or logs.

After transfer:

1. Go to **Repository settings → Pipelines → Deployments** and recreate the required deployment variables.
2. Audit **Repository variables** and **Workspace variables**, as workspace-level variables belong to the owning workspace and you should not assume the new environment shares the same setup.
3. Verify runners (if using self-hosted runners), access to build resources, artifacts, and deployment environments.
4. Run a safe test pipeline, then separately verify the deployment workflow per team policy; do not trigger production deployments just to test connectivity.

**Example:** A staging deploy pipeline uses `DEPLOY_HOST` and `DEPLOY_TOKEN` in deployment variables. After transfer, `bitbucket-pipelines.yml` remains stored in Git, but the pipeline can fail if deployment variables are not recreated in the target workspace/repository.

### 7.2. Webhooks, runners, and external systems

Webhooks typically send push, PR, or build events to external services. Even though the configured endpoint URL may remain intact, **receiving applications** sometimes validate repository workspace/slug, signatures, or tokens; therefore, trigger a controlled test event and inspect receiver logs. For runners, confirm runner online status, matching runner type, and policies allowing the new repo to use that runner.

These items serve as a **post-move verification checklist**; they do not imply Bitbucket automatically deletes every webhook, runner, or repository variable. Actual impact depends on how each integration was configured.

## 8. Pre-move and post-move verification workflow

### Before moving

| Item to confirm | Suggested owner | Evidence |
| --- | --- | --- |
| Source/target workspace & project, Private/Public level | Repo owner and target admin | Names, IDs, projects, and visibility confirmed. |
| Source admin rights and target acceptor | Administrators | Accounts able to access the respective screens. |
| Status of open PRs, branches, commits, and key tags | Tech lead / maintainer | List of branches, commit hashes, and open PRs. |
| User, group, and service account permissions | Administrators | Permission table to recreate, containing no secrets. |
| Policies: branch restrictions, merge checks, reviewers | Repo owner / lead | Checklist of target policies. |
| Pipelines, Deployment variables, workspace variables, runners | DevOps | Config inventory and safe secret restoration plan. |
| Webhooks, external CI/CD, and hard-coded links | DevOps / operator | List of systems needing URL/event checks. |
| Move schedule communicated to members | Coordinator | Members know the timing and support contacts. |

### After moving

| Check | Expected outcome |
| --- | --- |
| Repo appears in right target workspace/project | Source page and breadcrumb show the intended destination. |
| Commits, branches, tags, and key docs | Git data matches the recorded inventory. |
| Repo Private/Public and group permissions | Only authorized people hold Read, Write, or Admin rights. |
| SSH/HTTPS clone URL | Test clone can run `git fetch` via the new URL. |
| Push/PR per team workflow | Authorized users can create branches and open PRs; branch restrictions behave properly. |
| Reviewers, merge checks, branch restrictions | Change-control policies match agreed targets. |
| Pipelines and deployment variables | Build/test pass; deployment variables are securely recreated at destination. |
| Runners/webhooks and integrations | Controlled test event processed cleanly without using old URLs. |
| Open PRs, wiki, issue tracker, and links | Accessible with accurate permissions after move. |
| Members notified of new URL | Local machines, CI scripts, and docs updated. |

## 9. Troubleshooting common issues

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Target project not listed | Project not in current workspace, not yet created, or user lacks permission. | Confirm workspace, target project, and action rights; if moving to another workspace, use **Transfer repository**. |
| Error moving public repo into private project | Incompatible privacy configuration. | Verify repository/project policy; do not switch public/private casually. |
| Transfer blocked by privacy, wiki/issue tracker | Incompatible workspace, project, repo, or feature privacy settings. | Audit privacy layers and ask an admin before altering settings. |
| **Transfer repository** option missing | Operator lacks admin rights or UI places menu elsewhere. | Verify source repo rights; check **Manage repository → Transfer repository**. |
| Transfer sent but repo not yet in new workspace | Request still pending acceptance or was declined. | Check pending banner, recipient email, and Accept/Reject outcome. |
| `git fetch`/`git pull` reports repository not found | Remote URL still points to old workspace, account lacks permission, or SSH/HTTPS mismatch. | Copy new URL from **Clone**, run `git remote set-url`, verify permissions and auth. |
| Teammates lose read/write access after transfer | Source access groups do not transfer and target groups are not auto-inherited. | Target admin re-grants appropriate repo/project permissions. |
| PR merge blocked after changing projects | New project-level rules differ or reviewers lack permissions. | Check merge checks, branch restrictions, and default reviewers. |
| Pipelines reports missing deployment variables | Deployment variables do not transfer. | Recreate variables under Pipelines → Deployments from an approved secret vault. |
| Runner unused or webhook receives no events | Runner belongs to another workspace, or integration uses old URL/identifier. | Check runner permissions/config and webhook URL/filters/secrets. |
| Target workspace already has a repo with same slug | Repository slugs must be unique within target workspace. | Coordinate with admins to set a valid name/slug on one side before moving. |

### If incorrect access permissions are discovered

Prioritize clarifying who currently has read access before continuing development. Administrators should adjust workspace/project/repository permissions per security policy and record the change. Never make a repo public or share tokens to work around access errors.

### If errors occur after transfer

Do not attempt to fix issues by deleting the source/target repo, erasing history, running `git push --force`, or copying `.git` across projects. A transfer is a Bitbucket Cloud server operation; inspect **request status, recipient permissions, new URL, and configs** first. If recovery is needed, coordinate with administrators and Atlassian Support based on actual state rather than assuming a single-click undo exists.

## 10. Illustrative scenarios

### Scenario 1: Reclassifying a service only

A team has workspace `engineering-team` with projects `BACKEND` and `PLATFORM`. Repository `catalog-api` will be managed by the platform team, but the organization wants to keep it in the same workspace.

**Approach:** Verify `PLATFORM` project permissions, change the **Project** field in Repository details, click Save, and confirm the repository appears in the new project. Already-cloned machines continue using `engineering-team/catalog-api.git`. Re-verify project permissions and merge checks applied to the repository.

### Scenario 2: Handing off a service to another team's workspace

Repository `catalog-api` needs to belong to workspace `platform-team`, project `SERVICES`. The team uses Bitbucket Pipelines to test and deploy to staging.

**Approach:** Inventory permissions, deployment variables, and integrations; source repo admin sends transfer to `platform-team`; target admin selects `SERVICES` and clicks Accept; re-grant permissions, restore Deployment variables from the secret vault, and test runners and webhooks. Developers update remotes to `platform-team/catalog-api.git` and verify fetch/PR.

### Scenario 3: Another team only needs to review code

The QA team needs permission to read code and comment on PRs, while repository ownership remains with the original development team.

**Approach:** Consider granting Read or appropriate permissions at the project/repository level and inviting reviewers per policy. There is no need to move projects or workspaces just to let another team read code; avoid creating unnecessary URL and permission update work.

## 11. Self-verifiable hands-on lab

**Context:** In an authorized learning environment where you hold admin rights, you have workspace `training-dev` with projects `APP` and `SHARED`, plus workspace `training-platform` with project `SERVICES`. A test repository `hello-service` has a `main` branch, a few commits, and a sample pipeline. Learners must distinguish changing projects from transferring workspaces.

**Part A — Changing project within the same workspace:**

1. Record workspace ID, repository slug, project, Git URL, and latest commit hash before moving.
2. Verify project `SHARED` exists and its privacy and branch restrictions are appropriate.
3. With an authorized account, select **Repository settings → Repository details → Project: SHARED → Save repository details**.
4. Verify the breadcrumb, repository list in `SHARED`, Clone URL, and project-level policies.
5. Answer: Is it necessary to run `git remote set-url`? Why or why not?

**Part B — Planning and testing workspace transfer:**

1. Identify the source repo admin and the `training-platform` admin.
2. List group permissions, unmerged PRs, Deployment variables, runners, and webhooks to verify; **do not copy secret values**.
3. On a test repository permitted for transfer, send **Transfer repository** to workspace ID `training-platform`.
4. Have the recipient accept, select project `SERVICES`, and confirm the repo appears in the new workspace.
5. Copy the new URL from the Clone button; update the remote in a test clone and run `git ls-remote --heads origin` along with `git fetch origin`.
6. Inspect and re-establish permissions, Deployment variables, CI/CD, runners, webhooks, and merge checks per target config.
7. Record passing/failing items and notify an administrator for any unresolved items. If you lack admin rights, complete only a read-only assessment/plan and describe what an authorized operator must execute.

**Lab report template (contains no secrets):**

```text
Repository: ...
Source workspace/project: ...
Target workspace/project: ...
Operation type: Change project / Transfer workspace
Git URL before move: ...
Git URL after move: ...
Default branch commit hash before/after: ...
PR/branch/tag status: ...
User and group permissions verified: Yes/No
Merge checks/reviewers verified: Yes/No
Deployment variables and Pipelines verified: Yes/No/N/A
Runners/webhooks verified: Yes/No/N/A
git fetch result using new URL: ...
Remaining items to address: ...
```

### Completion criteria

| Criterion | Passed when |
| --- | --- |
| Operation choice | Accurately distinguishes changing project inside a workspace from transferring to another workspace. |
| Permissions | Identifies source admin, recipient, and user/group permissions to recreate. |
| Integrity | Confirms branches, commits, tags, and repository at destination. |
| Git connectivity | Knows when to update remote URL and tests fetch via the right URL. |
| Team policies | Verifies project permissions, branch restrictions, merge checks, and default reviewers. |
| Operations | Recognizes Deployment variables do not transfer and appropriately tests Pipelines/webhooks/runners. |
| Security | Does not make repositories public, expose secrets, or bypass permissions to fix errors. |

## 12. Key takeaways

- **Changing project** regroups a repository within the **same workspace**; the Git URL uses workspace ID + repository slug so it normally stays unchanged.
- **Transferring a repository** moves ownership to **another workspace**; the sender needs admin rights, and the recipient must accept and select the target project.
- After transfer, **update Git remote URLs**, **re-grant group access permissions**, and **audit remaining admin permissions**.
- **Pipelines Deployment variables do not transfer**; inventory and recreate them via secure secret management procedures.
- Project-level permissions, branch restrictions, merge checks, default reviewers, and automation can immediately affect collaboration after a move.
- A move is complete only after verifying **source code, permissions, Git URL, pipelines, and integrations** at the destination and notifying all affected members.

## Official references

- [Atlassian — Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/)
- [Atlassian — Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/)
- [Atlassian — Transfer repositories and groups to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repositories-and-groups-to-a-workspace/)
- [Atlassian — Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/)
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
