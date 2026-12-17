# Backing Up Code, LFS, Wikis, and Inventorying Collaboration Metadata Separately in Bitbucket Cloud

A regular `git clone` brings source code onto your machine, yet **is not a complete backup of all Bitbucket data**. Git history, Git LFS large files, wikis, pull requests (PRs), comments, webhooks, access permissions, Pipelines, and Jira data reside in distinct layers. Saving only the source folder or downloading a UI ZIP risks losing LFS data, review history, integration configs, or release recoverability.

This lesson belongs to the **Data and Performance** chapter of the **COLLABORATION_BITBUCKET** module. While collaborating across workspaces, Git repositories, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security, backups must preserve both **checkoutable code** and **collaboration evidence and operational configs**. Content below focuses on Bitbucket **Cloud** and organizing independent backups per data class.

> **Scope and product milestone:** Atlassian removed **Bitbucket Cloud native Wiki and Issue tracker from the UI and API on 20/08/2026**. Consequently, wiki/issue tracker sections cover preserving copies captured prior to that date and handling data already stored in backups. As of **15/12/2026**, do not assume native Wikis/Issues can be opened or cloned from Bitbucket Cloud as before. Repository names, commits, paths, and figures in examples are hypothetical.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **Git repositories**, **Git LFS objects**, **wiki repositories**, **Pipelines artifacts**, **Packages**, and **collaboration metadata**.
2. Create a full Git copy via `git clone --mirror`, understanding retained refs and history scope.
3. Back up **Git LFS payloads** separately, avoiding mistaking pointer files for actual file contents.
4. Understand why repository ZIPs/archives cannot replace Git + LFS backups.
5. Recognize that Bitbucket Cloud wikis were separate Git repositories requiring separate cloning before sunset.
6. Understand the current post-**20/08/2026** status of native Wiki and Issue trackers.
7. Inventory PRs, comments, review activity, tasks, branch restrictions, webhooks, permissions, deployments, and repository/workspace configs.
8. Use read-only REST APIs, handle pagination, and store structured data.
9. Separate Bitbucket data from Jira/Confluence and external systems.
10. Design backup schedules, retention, encryption, integrity verification, and restore drills.
11. Distinguish Atlassian's internal backup capabilities from organization-managed backups.
12. Build checklists and recovery matrices proving a backup is genuinely usable.

## 2. Four Data Layers Requiring Separate Backups

| Data Layer | Includes | Preservation Method | Not Automatically Included |
| --- | --- | --- | --- |
| **Git source** | Commit objects, branch refs, tags, and Git history. | `git clone --mirror`, verify refs/objects, save bare repository. | LFS payloads, PRs/comments, settings, webhooks, Jira. |
| **Git LFS** | Large binary contents referenced by LFS pointers. | `git lfs fetch --all`, verify objects, store with mirror or separate backup vault. | PR metadata, permissions, and release configs. |
| **Wiki (Bitbucket Cloud history)** | Wiki pages, attachments, and wiki repository history. | Pre-sunset: clone wiki Git repo separately; post-sunset: retain saved clones/archives. | Source Git repository and PR metadata. |
| **Collaboration metadata** | PRs, comments, review activity, tasks, branch rules, webhooks, permissions, deployment records, configs. | REST API, structured exports, inventories, and config snapshots. | Not automatically recreated solely from Git mirrors. |

Other assets also require inventorying: **Pipelines logs/artifacts, Packages, Downloads, snippets, SSH/deploy keys, access tokens, secured variables, Jira issues, and Confluence pages**. Never lump them under a vague "source backup" label and assume everything is protected.

### Diagram of Backup Copies

```mermaid
flowchart TD
    A["Bitbucket Cloud workspace"] --> B["Git repository"]
    A --> C["Git LFS object storage"]
    A --> D["Historical Wiki repository"]
    A --> E["Collaboration metadata"]
    A --> F["Pipelines / Deployments / Packages"]
    A --> G["External Atlassian apps"]

    B --> B1["Mirror clone + Git integrity check"]
    C --> C1["LFS fetch --all + object validation"]
    D --> D1["Wiki mirror created before 20-Aug-2026"]
    E --> E1["REST exports + settings inventory"]
    F --> F1["Artifact/package/deployment inventory"]
    G --> G1["Jira / Confluence backup separately"]

    B1 --> H["Encrypted, versioned, offsite backup"]
    C1 --> H
    D1 --> H
    E1 --> H
    F1 --> H
    G1 --> H
```

## 3. Understanding Limits of Atlassian-Operated Backups

Atlassian maintains redundancy and snapshots for Bitbucket Cloud, yet **vendor resilience does not replace organization-controlled backups**.

Per current Support documentation:

- Source repositories sit on redundant infrastructure replicated to another geographic region.
- Repository data snapshots run **hourly** and are stored in AWS.
- Databases holding accounts, issues, and comments also have replication/snapshots.
- Support can assist restoring **core repository content** within a **7-day** window after data loss.
- Atlassian explicitly states it **cannot recover metadata or content deleted more than 7 days ago**.

This means:

1. Atlassian-side snapshots support service durability and disaster recovery.
2. Users cannot arbitrarily pick any snapshot, download bulk snapshots, or one-click restore all metadata.
3. Restoring core Git repositories does not restore PR comments, webhooks, branch restrictions, credentials, Jira, or removed wikis.
4. Do not wait until an incident to ask Support about multi-year-old copies.
5. Every organization still needs independent backups, suitable retention, and periodic restore drills.

**Principle:** Rely on Atlassian's mechanisms for platform resilience; rely on organization-managed backups for recovery, audits, migrations, and long-term retention.

## 4. Backing Up Git Repositories via Mirror Clones

Atlassian recommends **mirror clones** to back up repositories. `git clone --mirror` creates a **bare repository** with no working directory; it preserves full commit history and extended refs from the remote while configuring corresponding remote tracking.

### 4.1. Creating a Mirror

Take the exact clone URL from the repository's **Clone** button. Example:

```bash
# Replace URL with the actual repository clone URL.
# Use SSH or an organization-approved HTTPS credential manager.
git clone --mirror \
  git@ssh.bitbucket.org:acme-dev/orders-api.git \
  orders-api.git
```

If using HTTPS, rely on a credential manager or valid token mechanism; **never embed passwords/tokens directly on command lines or inside script files**.

### 4.2. Verifying Refs and Objects

```bash
# List refs present in the mirror.
git -C orders-api.git show-ref

# Check Git object consistency.
git -C orders-api.git fsck --full

# Inspect configured mirror remote.
git -C orders-api.git remote -v
```

Verify against:

- Critical branches and release branches.
- Git tags used for versioning/releases.
- Latest commits on preserved refs.
- Clean `git fsck --full` with no missing/corrupted objects.
- Backup timestamp and repository URL/UUID recorded in the manifest.

**Note:** A mirror clone copies the Git repository. It is not a backup of the whole workspace, permissions, PRs, comments, Pipelines, Packages, or LFS payloads.

### 4.3. Archiving the Mirror

You can archive the bare repository folder:

```bash
tar -czf orders-api-git-mirror.tar.gz orders-api.git
sha256sum orders-api-git-mirror.tar.gz
```

On Windows PowerShell, use `Compress-Archive` to compress and `Get-FileHash -Algorithm SHA256` to compute checksums. Save checksums alongside manifests; verify hashes when copying to backup vaults or restoring.

### 4.4. Backing Up Multiple Repositories

Atlassian documents a sample bulk-backup script, explicitly noting it is **third-party/unofficial and not officially supported**. If using bulk tools:

- Read the full script and verify its download source.
- Pilot in a sandbox workspace.
- Restrict token permissions to required Read scopes.
- Never use `chmod 777` or leak tokens in command history.
- Log failed or skipped repositories; never treat exit code 0 alone as sufficient.
- Reconcile total repositories in inventory against actual mirrors created.

## 5. Restoring Git Mirrors and the Risks of `--mirror`

A backup has value only when it can be restored into another repository.

### 5.1. Restoring into a New, Empty Target Repository

```bash
# Use ONLY an approved new, empty target repository.
git -C orders-api.git remote add restore \
  git@ssh.bitbucket.org:acme-dev/orders-api-restore.git

# Preview refs that will be pushed.
git -C orders-api.git push --mirror --dry-run restore

# Execute ONLY after reviewing output.
git -C orders-api.git push --mirror restore
```

`git push --mirror` synchronizes refs from the mirror to the destination. It can **force-update or delete refs on the remote target** to match the mirror. Therefore:

- Never run against an active production remote without a formal plan.
- Never target a repository holding data worth preserving.
- Review `--dry-run` output; confirm target URL and owner.
- Capture target state beforehand if it is not an empty repository.
- Verify branch protections, default branch, and permissions after Git data lands.

### 5.2. Post-Restore Checks

```bash
git ls-remote restore
git clone git@ssh.bitbucket.org:acme-dev/orders-api-restore.git restored-worktree
git -C restored-worktree log --oneline -10
git -C restored-worktree tag --list
```

Compare branches/tags, commit SHAs, and key files against the backup manifest. A successful Git mirror restore does not prove webhooks, PRs, or pipelines have been recreated.

## 6. Git LFS Payloads Require Separate Backups

Git LFS stores large files outside the Git object database. Commits normally hold **pointer files** containing OID/hash and size; actual content downloads from LFS object storage.

```text
In Git commit:
  version https://git-lfs.github.com/spec/v1
  oid sha256:<object-hash>
  size <file-size>

In LFS storage:
  <object-hash> → actual binary content
```

Hence `git clone --mirror` preserves Git history and pointers, yet **must not be assumed to contain all LFS objects** unless fetched explicitly.

### 6.1. Fetching All LFS Objects

In the mirror repository, after installing Git LFS and authenticating properly:

```bash
git -C orders-api.git lfs fetch --all origin
```

`--all` requests downloading LFS objects referenced across all refs accessible to Git LFS. Do not fetch only HEAD files if preserving branch/tag and historical assets is required.

### 6.2. Inventorying and Checking

```bash
# List LFS paths/pointers across refs.
git -C orders-api.git lfs ls-files --all

# Check integrity of LFS objects in local LFS storage.
git -C orders-api.git lfs fsck
```

Reconcile LFS object counts/identifiers against the backup manifest. If using separate object storage tools, store checksums and OID-to-backup-location mappings.

### 6.3. Why Bitbucket ZIPs Are Not Enough?

Atlassian states repository archives downloaded from Bitbucket Cloud **exclude actual Git LFS files**. Archives contain pointer references only. Therefore:

- Branch/tag ZIPs open fine while large files remain pointer text.
- Builds from ZIPs may miss assets, models, videos, or LFS-managed binaries.
- Never use UI archive downloads as proof of a full LFS repository backup.

### 6.4. Pushing LFS Objects to a Recovery Repository

Once Git refs are restored into a new repository, push LFS objects:

```bash
# Remote restore must be configured in the mirror repository.
git -C orders-api.git lfs push --all restore
```

Then clone the target in a test folder and check representative LFS files:

```bash
git clone git@ssh.bitbucket.org:acme-dev/orders-api-restore.git verify-lfs
git -C verify-lfs lfs pull
git -C verify-lfs lfs ls-files
```

Compare file content checksums with pre-backup manifests. **Checking pointer OIDs or clone exit status alone is insufficient** to verify binary recovery.

## 7. Git LFS Limitations to Factor Into Planning

Atlassian lists important Bitbucket Cloud Git LFS limitations:

| Scenario | Impact | Handling |
| --- | --- | --- |
| Repositories with LFS cannot transfer via standard supported transfer flows | New owner may lack rights to fetch LFS objects; repo pointers become unfetchable. | Create a new target repo, clone Git, and fetch/push all LFS per documented migration workflow. |
| Repository archives omit LFS payloads | ZIPs hold pointers only. | Git mirror + `git lfs fetch --all` and archive LFS objects separately. |
| Forking a repository with LFS | Git forks do not guarantee copying all LFS objects. | `git lfs fetch --all` from origin and `git lfs push --all` to fork when permitted. |
| Deleting LFS files in Settings | Deleting LFS objects can break checkout of commits still holding pointers. | Check all branches/tags/releases and consumers before deleting. |
| LFS locking | Bitbucket Cloud does not fully support Git LFS file locking per current docs. | Use alternative binary coordination workflows; do not assume server-side locks. |

**Migration warning:** Rewriting Git history to convert large files to LFS can change commit SHAs across many branches/tags. Before running BFG or `git lfs migrate`, back up Git **and** LFS mirrors, test in a separate repository, freeze member pushes, check PRs/forks, and plan force-pushes carefully. Never run migration tools on production just to test.

## 8. Bitbucket Cloud Wikis: Separate Repositories and Now Sunset

Prior to removal, native Bitbucket Wikis **did not live inside the Git source repository**. A wiki was a separate Git repository storing page content and edit history. Thus a mirror clone of `orders-api.git` never automatically included its wiki.

### 8.1. Current Status

Atlassian announced native **Bitbucket Cloud Wiki and Issue tracker were removed from the app, UI, and API on 20/08/2026**. Atlassian directs users toward solutions like **Confluence** for documentation and **Jira** for work/issues.

Therefore, at the time of writing:

- You cannot rely on a repository's Wiki menu to create/read/clone old wikis.
- You cannot assume wiki clone URLs or wiki APIs still operate.
- You cannot take a new wiki backup from the decommissioned service.
- If local clones or archives exist from before sunset, verify and move them into your dedicated backup vault.
- Without a copy, ask Atlassian Support if case-specific recovery is possible, though **recovery is not guaranteed**. Atlassian backup policy notes metadata is not restored like core repository content.

### 8.2. How Wikis Were Preserved Pre-Sunset (Historical Reference)

While wikis were available, Atlassian recommended using the repository's **Clone wiki** link to get the exact URL and cloning the wiki as a separate Git repository:

```bash
# Historical example — applicable only while Atlassian provided wikis.
# URL came from the Clone wiki button while the service was active.
git clone --mirror "$WIKI_CLONE_URL" orders-api-wiki.git

git -C orders-api-wiki.git fsck --full
git -C orders-api-wiki.git show-ref
```

Wiki paths looked like `/workspace/repository/wiki` or `/workspace/repository.git/wiki` depending on provided clone URLs. Never construct URLs by hand for real repos; use UI-displayed URLs while features existed.

Wikis stored pages as `.wiki` files with Git history. Mirror cloning preserved the wiki's own history without making it part of the source repository.

### 8.3. If You Have a Local Wiki Copy

- Run `git fsck --full`, check refs and latest commits.
- Store the bare mirror/archive with checksums and source repository metadata.
- Preview/convert needed pages before importing to Confluence or a `docs/` directory.
- Preserve images, attachments, relative links, and commit history if audits require them.
- Check old wiki links across READMEs, PR descriptions, source comments, and release docs.
- Record which pages migrated, which are archived only, and which remain unrecovered.

Do not confuse an export of current page text alone with a mirror retaining full edit history.

## 9. Native Bitbucket Issues Were Also Removed: Separating from Jira

Bitbucket Cloud's native Issue tracker was removed alongside Wikis on **20/08/2026**. API endpoints supporting the Issue tracker were also retired. Therefore, never write new backup jobs relying on legacy native Issues endpoints.

### Before Sunset, Teams Were Advised To:

- Export issue data for archival, or migrate to Jira.
- Preserve links between issue keys, commits, branches, and PRs where applicable.
- Save comments, statuses, reporters/assignees, timestamps, and custom audit fields.
- Verify attachments and external links separately, not just issue lists.

### Current Distinctions to Maintain

| Data | Current Management Location | Backup Method |
| --- | --- | --- |
| **Jira issues** | Jira Cloud project | Use Jira backup/export features and APIs per Jira policy. |
| **Bitbucket PRs** | Bitbucket Cloud repository | Pull requests REST API and separate comments/activity/tasks exports. |
| **PR comments / reviews** | Bitbucket PR resources | Export via API preserving PR ID, comment ID, anchors, and timestamps. |
| **Commits/branches/tags** | Git repository | Mirror clone. |
| **Jira links in commits/PRs** | Bitbucket + Jira integration | Save mapping/URLs and back up Jira separately. |

**Jira is not an automatic copy of deleted native Bitbucket Issues.** If the organization migrated pre-sunset, verify projects, issue counts, comments, attachments, links, and workflows in Jira. Without an export/migration, never assume Jira retains old data merely because the two products were linked.

## 10. Remaining Collaboration Metadata: Inventory by Object Type

Git mirrors omit most collaboration metadata. Teams should build inventories per data class:

| Metadata | Examples to Preserve | Source |
| --- | --- | --- |
| **Pull requests** | ID, title, description, source/destination refs, author, state, timestamps, reviewers. | Pullrequests REST API. |
| **PR commits** | Commit list in PR, SHAs, ordering. | PR commits endpoint. |
| **PR comments** | Text, author, parent/reply, inline anchor, file path, line/hash, state. | PR comments endpoint. |
| **PR activity/reviews** | Approvals, changes requested, updates, merge/decline events. | PR activity endpoint and participant/status data. |
| **PR tasks** | Task text, author, state, comment linkage. | PR tasks API. |
| **Commit statuses** | Build status, key, URL, state, description. | Commit statuses API. |
| **Branch restrictions** | Patterns, write/merge permissions, access groups/apps. | Branch restrictions API and settings snapshot. |
| **Default reviewers** | Repo/project reviewer lists. | Default reviewers API/settings. |
| **Webhooks** | URL, selected events, active flag, description, secret reference. | Webhooks API/UI; do not export secret values. |
| **Deployments** | Environment, state, deployment time, pipeline/build links. | Deployments API/history. |
| **Repository settings** | Name, slug, privacy, default branch, project, links. | Repository API/settings snapshot. |
| **Permissions** | User/group access, roles, and scopes. | Repository/project/workspace permission APIs/settings. |
| **Deploy keys / SSH keys** | Public key, label, scope, owner/reference. | Settings/API; private keys managed separately. |
| **Pipelines configuration** | `bitbucket-pipelines.yml`, variables inventory, runner labels. | Git source + settings inventory. |

Not every field can be restored via API into an identical Bitbucket object. For example, exporting comment JSON preserves **audit evidence**, yet does not imply an import endpoint exists to recreate full PR threads with original IDs/anchors.

## 11. Exporting PRs, Comments, Activity, and Tasks via REST API

Bitbucket Cloud REST API 2.0 provides Pull request endpoint groups, including:

```http
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/commits
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/comments
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/activity
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/tasks
```

Use **appropriate read scopes per endpoint** per REST API scopes documentation; never grant write/admin solely for exporting.

### Data Preservation Principles

1. Fetch the PR list and traverse all pagination.
2. For each PR, save raw JSON for details, commits, comments, activity, and tasks.
3. Preserve `pull_request_id`, `comment_id`, parent/reply, file paths, anchor hashes, authors, and timestamps.
4. Save response headers/metadata needed to debug pagination/rate limits.
5. Record `exported_at` UTC, repository slug/UUID, and API version.
6. Keep raw JSON immutable; if generating CSV/reports, save them as separate derivatives.
7. Never log access tokens, unnecessary emails/PII, or sensitive content to unauthorized locations.

### Read-Only Query Example

```bash
# Example using an OAuth access token granted appropriate read scopes.
# Actual auth mechanism varies by token type.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api/pullrequests?pagelen=100" \
  > pullrequests-page-1.json
```

This is only **one page** of results. Bitbucket APIs return a `next` field for paginated collections; consumers must follow `next` URLs until no pages remain. Never assume 100 results represent full history.

### Pagination Pseudocode

```python
# Pseudocode: request_json must use credentials from a secret manager,
# check status/rate limits, and never print tokens or sensitive payloads.
url = first_page_url
while url:
    page = request_json(url)
    save_raw_json(page)
    url = page.get("next")
```

For each PR, call sub-endpoints by ID to fetch comments/activity/tasks/commits. If any endpoint returns 403, inspect scopes/permissions; never silently skip it and report "complete backup."

## 12. Exporting Webhooks, Branch Rules, Permissions, and Settings

These configurations usually reside outside Git history and need separate snapshots.

### Webhooks

Record:

- Repository/workspace scope.
- Receiver URL, selected events, active flag, description.
- Created/updated timestamps if returned by API.
- Secrets **stored solely as references to a secret manager**, never plaintext secrets in routine JSON backups.
- Owner and webhook recreation steps.

Post-restore, create webhooks inactive or point to test/sandbox endpoints first; avoid firing duplicate events into production systems.

### Branch Restrictions and Merge Governance

Record:

- Branch patterns and restriction types.
- Who can push/write and who can merge.
- PR, approval, and merge check requirements.
- Default reviewers, code owners, and project links.
- Temporary exceptions and approvers.

Rules must be **re-verified on the target repository**; never assume mirror clones carry branch restrictions.

### Permissions and Settings

At minimum inventory:

- Workspace/project/repository identities.
- User/group access and roles.
- Default branch, privacy, forking policy.
- Project links, Jira connections, and integrations.
- Deploy keys, SSH keys, access tokens, and status/owner/expiry.
- Pipeline variables by name, scope, and secured/non-secured type.
- Runner scopes, labels, and host inventory.

**Never back up secret values by dumping settings or environments.** When recovering, issue new credentials with least-privilege scopes, store in a secret manager, and revoke old credentials where appropriate.

## 13. Assets Outside Git Mirrors

| Asset | Why Separate Backup Is Needed | Inventory Suggestion |
| --- | --- | --- |
| **Pipelines artifacts** | Separate retention, not in Git history. | Build ID, artifact path, digest, long-term storage location. |
| **Pipelines logs/test reports** | CI/test/release evidence may expire. | Build number, step, timestamps, results, and export if audit requires. |
| **Packages (npm/Maven/NuGet/PyPI/containers)** | Registries store package versions/manifests/blobs separately. | Package name/version, digest/checksum, registry export/copy policy. |
| **Downloads** | Repository-attached release files outside Git refs. | Filename, checksum, release mapping, and external copy. |
| **Snippets** | Separate workspace resource. | Owner, visibility, files, comments if needed. |
| **Deployment records** | Environments/statuses/actors outside Git. | Deployment ID, environment, commit, pipeline, timestamp. |
| **Jira projects/issues** | Data belongs to Jira Cloud. | Jira backup/export, issue links, and attachments. |
| **Confluence pages** | Documentation post-wiki migration. | Confluence backup/export, spaces, page trees, attachments. |
| **Secrets and private keys** | Must not sit inside normal config exports. | Secret manager reference, owner, scope, expiry, rotation plan. |

Never conflate **Pipelines artifacts**, **package registry artifacts**, and **Git LFS objects**. Each has distinct storage, lifecycles, and recovery procedures.

## 14. Building a Manifest to Know What a Backup Contains

Every backup run should produce a machine-readable manifest plus a human-friendly report.

### Example Manifest JSON

```json
{
  "backup_id": "bb-acme-dev-orders-api-2026-12-15T010000Z",
  "source": {
    "workspace": "acme-dev",
    "repository": "orders-api",
    "repository_uuid": "{repository-uuid}"
  },
  "created_at": "2026-12-15T01:00:00Z",
  "components": {
    "git_mirror": {
      "path": "git/orders-api.git",
      "status": "complete",
      "sha256": "<archive-sha256>",
      "refs_count": 42
    },
    "git_lfs": {
      "path": "lfs/orders-api",
      "status": "complete",
      "objects_verified": 128
    },
    "wiki_archive": {
      "path": "wiki/orders-api-wiki.git",
      "status": "not_available_after_sunset"
    },
    "collaboration_metadata": {
      "path": "metadata/orders-api",
      "status": "complete",
      "exported_at": "2026-12-15T01:25:00Z"
    }
  }
}
```

This is an **illustrative organization-designed schema**, not a standard Bitbucket manifest. Never put fake UUIDs/hashes/counts into real audit records; without evidence, mark `unknown`, `not_exported`, or `not_applicable` explicitly.

### Recommended Fields

- Backup ID, source workspace/repository UUID, and UTC timestamp.
- Tool/version, authentication method (zero token values).
- Git refs/commits, LFS object counts, and checksums.
- Exported metadata components and API page counts.
- Whether wiki archive exists, plus reason.
- Where Packages/artifacts/deployments are handled.
- Encryption, storage location, retention, and owner.
- Integrity check results and date of last restore test.

## 15. Backup Schedules, Retention, and Recovery Targets

No single cadence fits all repositories. Schedules must match criticality and rate of change.

| Component | Reference Frequency | Mandatory Checks |
| --- | --- | --- |
| Git mirror | Daily or by change rate; critical repos potentially multiple times/day. | `show-ref`, `fsck`, latest commit SHAs. |
| LFS objects | Same cycle as Git backup or after new LFS pushes. | Object count, `lfs fsck`, sample file download. |
| PRs/comments/activity | Daily or per audit requirements. | Complete pagination, counts, raw JSON, timestamps. |
| Settings/permissions/hooks | On change plus periodic snapshots. | Diff configs, owners, permissions, secret references. |
| Packages/releases | Per release and retention policy. | Digests, manifests, consumers, rollback readiness. |
| Jira/Confluence | Per each product's backup policy. | Separate exports/backups, attachments, permissions. |

### RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss, e.g., 24 hours of Git changes.
- **RTO (Recovery Time Objective):** maximum time to restore service/team operations, e.g., 4 hours for build-critical repos.

Set separate targets for source code, LFS, metadata, and documentation. Git mirrors might run daily while PR metadata exports weekly; in that case, the two layers have different RPOs.

### Retention

- Keep multiple backup versions to guard against accidental deletions or replicated corruption.
- Keep copies outside the primary workspace/cloud account to mitigate account-level incidents.
- Encrypt in transit and at rest; restrict archive read access.
- Apply immutable retention if policies support it.
- Expire old backups via approved processes rather than folder names alone.
- Retain backup job audit logs, errors, and configuration changes.

## 16. Verifying Integrity and Running Restore Drills

**A passing backup job does not equal a passing restore.** Regularly test restoring into a dedicated sandbox repository/workspace.

### Checking Git

```bash
git -C orders-api.git fsck --full
git -C orders-api.git show-ref
git -C orders-api.git log --all --oneline -20
```

### Checking LFS

```bash
git -C orders-api.git lfs ls-files --all
git -C orders-api.git lfs fsck
```

Post-restore, clone the target repository and run `git lfs pull` to download a representative set of files. Compare checksums with originals.

### Checking Metadata

- Are total PR counts by state (open/merged/declined) reasonable?
- Does each PR include all comments/activity/tasks from exported endpoints?
- Was any pagination cut off early?
- Are snapshots present for branch restrictions/default reviewers/webhooks/permissions?
- Does JSON parse cleanly with intact timestamps/IDs/anchors?
- Were any secret values accidentally written into archives/logs?

### Testing the Recovery Procedure

1. Create an empty sandbox target repository.
2. Restore the Git mirror, then LFS objects.
3. Compare refs, commit SHAs, tags, and representative files.
4. Recreate permissions/branch rules per manifest.
5. Create sandbox webhooks; test HMAC and event delivery.
6. Import/copy wiki docs from archive if present, or verify Confluence migration.
7. Reconcile PR metadata via archive/API; never claim comments were re-imported if only JSON remains.
8. Run test pipelines and confirm package/artifact dependencies.
9. Record execution duration, errors, missing data, and achieved RTO/RPO.

## 17. Limitations to State Clearly in Recovery Plans

| Common Misconception | Reality |
| --- | --- |
| `git clone --mirror` backs up all of Bitbucket. | Covers only Git refs/objects of the cloned repository. |
| Git mirror includes all LFS files. | LFS payloads require separate fetching and storage. |
| Repository ZIPs hold full LFS files. | Archives hold pointers, not real LFS content per Atlassian limits. |
| Wikis live inside a folder in the source repo. | Wikis were separate Git repositories requiring separate clones. |
| Wikis/Issues remain accessible via API after 20/08/2026. | Native features were removed from Bitbucket Cloud UI/API. |
| PR comments return automatically after pushing a Git mirror. | Comments, approvals, tasks, and activity are separate metadata. |
| Atlassian snapshots can restore data from years ago. | Support policy cites a 7-day core repository window; metadata is not restored this way. |
| A teammate's fork/clone is a controlled backup. | May lack LFS, permissions, retention/audit, and can be deleted. |
| Jira linked means native Bitbucket Issues migrated completely. | Must verify counts, attachments, comments, statuses, and mappings. |
| A single 200 OK API export grabbed everything. | Must traverse pagination and verify counts/completeness. |
| Including private keys/tokens in backups speeds recovery. | Secrets should be managed and reissued separately; secret-bearing archives pose major risks. |

## 18. Example Backup Workflow for One Repository

The example below shows **key steps** for a Linux/macOS runner or managed backup host. Verify tools and credentials before deploying.

```bash
#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${BITBUCKET_GIT_CLONE_URL:?set repository clone URL}"
BACKUP_ROOT="${BACKUP_ROOT:?set approved backup directory}"
REPO_NAME="orders-api"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="${BACKUP_ROOT}/${REPO_NAME}/${STAMP}"

mkdir -p "$RUN_DIR"

# 1. Mirror all Git refs/history.
git clone --mirror "$REPO_URL" "${RUN_DIR}/${REPO_NAME}.git"

# 2. Fetch LFS payloads for all available refs.
git -C "${RUN_DIR}/${REPO_NAME}.git" lfs fetch --all origin

# 3. Verify Git and LFS data.
git -C "${RUN_DIR}/${REPO_NAME}.git" fsck --full
git -C "${RUN_DIR}/${REPO_NAME}.git" lfs fsck
git -C "${RUN_DIR}/${REPO_NAME}.git" show-ref \
  > "${RUN_DIR}/git-refs.txt"

# 4. Archive and checksum.
tar -czf "${RUN_DIR}/${REPO_NAME}-git-lfs.tar.gz" \
  -C "$RUN_DIR" "${REPO_NAME}.git"
sha256sum "${RUN_DIR}/${REPO_NAME}-git-lfs.tar.gz" \
  > "${RUN_DIR}/SHA256SUMS.txt"

# 5. Metadata export is a separate job using read-only API access.
# Save paginated PR/settings/webhook/deployment exports under metadata/.
```

**Prerequisites before running:**

- `BITBUCKET_GIT_CLONE_URL` must be a valid clone URL and the account must hold Read permissions.
- `BACKUP_ROOT` must sit inside an approved backup store with encryption and retention.
- Git LFS must be installed and authenticated to the LFS endpoint.
- Never place tokens in URLs or variables that could be logged.
- This is a **single-repository sample**, not a complete bulk-backup script.
- If an LFS fetch step fails, the job must report **backup incomplete**, never ignoring errors and marking the manifest complete.

## 19. Scenario: Recovering a Repository After Losing the Build Host

**Hypothetical context:** The primary build machine is lost. The team has yesterday's Git mirror, matching LFS backup, daily PR metadata exports, and a wiki archive taken before 20/08/2026.

| Data | Backup Status | Recovery Action |
| --- | --- | --- |
| Git branches/tags/history | Yesterday's mirror, `fsck` PASS. | Create new repo, `push --mirror`, compare refs. |
| Git LFS | Fetch-all and saved checksums. | `git lfs push --all`, test clone and verify files. |
| Wiki | Pre-sunset wiki mirror. | Keep archive and migrate needed pages to Confluence/docs. |
| PRs/comments | Yesterday's JSON export. | Use for audit/reference; do not assume lossless re-import. |
| Branch restrictions | Settings snapshot. | Recreate on new repository, test permissions. |
| Webhooks | URL/events/active snapshot; secret reference. | Issue new secret, configure sandbox receiver, test before production. |
| Pipelines | YAML in Git; secured variables in secret manager. | Recreate variables/runner links and run test pipeline. |
| Jira issues | Separate Jira Cloud project backup. | Restore per Jira procedures, verify PR/commit links. |

### Priority Order

1. Return Git repository and LFS to a checkoutable/buildable state.
2. Restore permissions and branch restrictions to prevent overly broad write access.
3. Restore secret references, runners, and pipeline variables.
4. Verify packages, deployments, and artifact digests.
5. Recreate webhooks after verifying receivers.
6. Reconcile PR metadata exports and Jira/Confluence.
7. Notify users, confirm builds/releases, and close the incident.

**Scenario conclusion:** The repository can resume operation before all metadata is restored. Reports must specify which layers are restored, which are read-only archives, and which were lost.

## 20. Hands-On Lab

**Sandbox context:** Hypothetical workspace `acme-dev`, repository `orders-api` with branches/tags, LFS assets, PRs, and Pipelines. Native Wiki was removed after 20/08/2026. No production operations needed; without API access, use templates and simulated data.

### Part A — Building a Backup Matrix

Complete the table for an assigned repository:

| Data class | Backup method | Frequency | Last verified | Restore test | Owner |
| --- | --- | --- | --- | --- | --- |
| Git refs/objects | ... | ... | ... | ... | ... |
| LFS payload | ... | ... | ... | ... | ... |
| Historical Wiki | ... | ... | ... | ... | ... |
| PR/comments/activity | ... | ... | ... | ... | ... |
| Branch restrictions/permissions | ... | ... | ... | ... | ... |
| Webhooks | ... | ... | ... | ... | ... |
| Pipelines/deployments | ... | ... | ... | ... | ... |
| Jira/Confluence | ... | ... | ... | ... | ... |

Where data is absent, mark **not configured / not verified** rather than filling `PASS`.

### Part B — Reading Git/LFS Commands

Given the commands:

```bash
git clone --mirror "$GIT_URL" repo.git
git -C repo.git fsck --full
git -C repo.git lfs fetch --all origin
git -C repo.git lfs fsck
git -C repo.git push --mirror restore
git -C repo.git lfs push --all restore
```

Answer:

1. Which command preserves refs and commit history?
2. Why is `git clone --mirror` insufficient when a repository uses LFS?
3. What is the goal of `git lfs fetch --all`?
4. Why confirm `restore` is a new/empty target repository before `push --mirror`?
5. How do you prove real LFS files exist at the destination rather than pointers only?

### Part C — Wikis and Issues Post-Sunset

1. On what date were native Bitbucket Cloud Wiki and Issue tracker removed?
2. Before sunset, did wikis need separate backups or were they inside the source Git mirror?
3. If a local wiki clone exists, what data besides current page text should be kept?
4. Without a pre-cutoff wiki clone, can you assume API calls will retrieve it?
5. How do native Issues differ from Jira Cloud issues?
6. When data is missing post-sunset, what status should be recorded in the manifest?

### Part D — Metadata Export

Design an export process:

- Fetch PR list and traverse pagination.
- For each PR, fetch comments, activity, commits, and tasks.
- Snapshot branch restrictions, default reviewers, webhooks, and permissions.
- Save raw JSON with `exported_at`, repository UUID, and API scopes.
- Put secrets into a secret manager, not JSON.
- Log page counts, object counts, and any 403/404 endpoints.

### Part E — Self-Check Questions

1. How does a mirror clone differ from a regular clone?
2. Do Git archives preserve all refs and LFS payloads?
3. Why is an LFS pointer not file content?
4. How was a wiki historically a separate repository with its own history?
5. What is the current status of native Wikis/Issues after 20/08/2026?
6. Are PR comments stored inside Git objects?
7. Do REST API collections require pagination handling?
8. Why never store tokens inside backup manifests?
9. Why restore webhooks only after receiver testing?
10. Do Atlassian support backups replace customer-managed backups?
11. If JSON metadata remains yet PR comments cannot be re-imported, what value does the archive still hold?
12. What conditions allow marking a backup `complete`?

**Hints:** (1) mirrors are bare and retain extended refs; (2) no; (3) pointers reference OID/size only; (4) separate; (5) removed from UI/API; (6) no; (7) yes; (8) security; (9) avoid duplicate events; (10) no; (11) audit/evidence/lookup; (12) integrity checks, manifest, LFS payloads, and restore tests within committed scope.

## 21. Checklist Before Declaring a Backup Complete

- [ ] Recorded workspace, repository slug/UUID, and UTC backup timestamp.
- [ ] Git mirror holds all refs/branches/tags to preserve.
- [ ] `git fsck --full` passed and results saved.
- [ ] Fetched **all LFS objects** to keep; did not store pointers alone.
- [ ] `git lfs fsck` and sample LFS restore/download succeeded.
- [ ] Did not treat plain ZIPs/archives as full backups for LFS repos.
- [ ] Wiki archive presence explicitly recorded; old Wiki not confused with source repo.
- [ ] Recorded native Wiki/Issues sunset date 20/08/2026 and data status.
- [ ] Jira/Confluence have separate backups/exports if used.
- [ ] PRs, comments, activities, tasks, and commit statuses exported separately if audit requires.
- [ ] Branch restrictions, default reviewers, webhooks, permissions, and repo settings snapshotted.
- [ ] Pipelines artifacts, Packages, Downloads, and Deployments inventoried separately.
- [ ] Secrets/private keys excluded from archives; manifests keep secret references only.
- [ ] API exports traversed full pagination and logged errors/gaps.
- [ ] Backups encrypted, checksummed, retained, and replicated off-source.
- [ ] Assigned owner, RPO/RTO, and restore runbook.
- [ ] Practiced sandbox restore drill.
- [ ] Documented whether metadata is lookup-only or genuinely re-importable.
- [ ] Never marked `complete` if Git/LFS/API exports are incomplete or failed.

## 22. Atlassian References

1. [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — mirror clones, bulk backups, and support scope.
2. [Does Bitbucket Cloud back up my repositories?](https://support.atlassian.com/bitbucket-cloud/kb/does-bitbucket-cloud-backup-my-repositories/) — hourly snapshots, core repository recovery window, and metadata limits.
3. [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — LFS omitted from repository archives, transfers, and workarounds.
4. [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — setup, tracking, and LFS storage.
5. [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/) — LFS history, deleting LFS files, and backing up before repo deletion.
6. [Clone and edit pages (historical Bitbucket Wiki)](https://confluence.atlassian.com/bitbucket/clone-and-edit-pages-317195798.html) — wiki as a separate Git repository and pre-sunset cloning.
7. [Announcing sunset of Bitbucket Issues and Wikis](https://community.atlassian.com/forums/Bitbucket-articles/Announcing-sunset-of-Bitbucket-Issues-and-Wikis/ba-p/3193882) — Atlassian Team announcement and UI/API removal update on 20/08/2026.
8. [Bitbucket Cloud Pullrequests REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — PRs, comments, activity, commits, and tasks.
9. [Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/) — repositories, refs, settings, and API resources.
10. [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/) — required scopes per data group.
11. [Bitbucket Cloud Webhooks REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — webhook configuration and events.

## Summary

To back up Bitbucket Cloud completely, separate **Git source, Git LFS, wikis, collaboration metadata, and operational assets** into dedicated backup streams. Use **mirror clones** for Git, `git lfs fetch --all` for LFS objects, preserve wiki archives cloned before native Wiki removal on **20/08/2026**, and export PRs/comments/activity/settings via paginated REST APIs. Native Issue tracker and Wiki are no longer accessible via UI/API; Jira and Confluence need separate backup policies. Finally, mark a backup complete only with **manifests, checksums, integrity checks, and a restore test**. A single source directory or ZIP file never proves code history, large files, and collaboration data are preserved.
