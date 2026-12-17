# Distinguishing Git Mirrors, Backups, and Recovery Systems in Bitbucket Cloud

> **Chapter:** Data and Performance  
> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; applying merge checks, Bitbucket Pipelines, webhooks, runners, and security to govern team code changes and releases.  
> **Scope:** Bitbucket Cloud; Git mirror clones, Git/LFS copies, Bitbucket Smart Mirroring, metadata backups, and disaster recovery (DR) planning. Content cross-checked against Atlassian and Git documentation as of **15/12/2026**. Workspaces/repositories, SHAs, URLs, and backup schedules in examples are hypothetical. Restore/push commands can overwrite data; execute only against sandbox target repositories or under approved runbooks.

A DevOps team has a repository `commerce-team/payment-api` containing source code, release tags, Git LFS files, Pipelines YAML, pull requests, branch restrictions, and deployment configuration. The team keeps an internal mirror for fast cloning. One day, a member accidentally deletes the `release/2.4` branch; a few hours later, a repository admin accidentally deletes the entire repository. The team discovers the mirror is still continuously syncing with Bitbucket Cloud, while the last backup was taken before the incident.

The question is not merely "do we have a Git copy?" You must know **what that copy contains, how it is updated, whether it preserves pre-incident versions, whether it includes Git LFS and metadata, and who can restore the service and in how long**.

Three concepts must be distinguished:

- **Git mirror:** a bare Git copy that syncs refs/objects or serves clones/pulls from a primary source.
- **Backup:** one or more versioned snapshots stored independently that can restore to a pre-incident point in time.
- **Recovery/DR:** the processes and infrastructure to restore data, access permissions, integrations, and business operations within defined RPO/RTO targets.

**A mirror can serve as a source for creating backups, yet a continuously syncing mirror is not automatically an independent backup. A backup holding data without ever being restore-tested still does not prove the system can recover.**

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish a regular Git clone, bare clone, `git clone --mirror`, continuously synced mirror, Bitbucket Smart Mirroring, and versioned backup.
2. Explain Git objects, refs, branches, tags, and extended refs stored in a mirror clone.
3. Create a Git mirror from Bitbucket Cloud via SSH or current HTTPS/API tokens.
4. Refresh a mirror periodically and understand the impact of pruning refs deleted at the source.
5. Explain why `git push --mirror` can force-update and delete refs in a destination repository.
6. Identify what `git clone --mirror` omits: Git LFS objects, PR metadata, permissions, webhooks, Pipelines settings, deployment settings, and non-Git data.
7. Back up Git LFS objects, submodule repositories, and dependent assets completely.
8. Distinguish **Smart Mirroring for Bitbucket Cloud** from self-managed Git backups.
9. Understand Atlassian-managed backup/DR policies and the 7-day restore support window limits.
10. Design backup schedules with retention, encryption, offsite copies, and immutable snapshots.
11. Set RPO/RTO targets based on repository criticality and release workflows.
12. Restore a deleted branch, tag, or repository from a verified mirror.
13. Inventory and export non-Git metadata/settings.
14. Verify integrity with `git fsck`, compare refs/SHAs, and test checking out required versions.
15. Execute restore drills, measure recovery duration, and document coverage gaps.
16. Build runbooks for accidental deletions, bad force-pushes, Git object corruption, lost LFS data, or Bitbucket Cloud outages.

## 2. Four Concepts Often Lumped Together as "Mirror/Backup"

| Concept | Goal | Primary Data | Retains Old Versions After Source Deletion/Edit? |
| --- | --- | --- | --- |
| **Git mirror clone** | Copy Git repository and refs | Git objects and source-advertised refs | Yes if the clone is kept unupdated; not guaranteed if overwritten by a fresh sync |
| **Continuously synced mirror** | Maintain a replica close to source state | Refs/objects and possibly LFS depending on mechanism | Typically lacks independent point-in-time history |
| **Bitbucket Smart Mirroring** | Reduce clone/pull latency for distributed teams | Repository data synced with Cloud primary | Not a versioned backup for recovering user mistakes |
| **Versioned backup** | Restore state at a pre-incident point in time | Git, LFS, metadata, and configs within defined scope | Yes, within retention if independent and intact |
| **Disaster recovery (DR)** | Restore operational service capability | Data + infrastructure + identity + processes + owners | Depends on design and actual drills |

### 2.1. A Mirror Clone Can Serve as One Backup Snapshot

Running `git clone --mirror` creates a bare repository containing history and refs advertised by Bitbucket at clone time. If saved as an independent snapshot, integrity-checked, and kept immutable, it can form **one component of a backup**.

However, if a scheduled job continuously syncs the mirror to the source and prunes deleted refs, the copy quickly mirrors accidental deletions or force-pushes. Rolling back to an earlier state requires **multiple generations/snapshots** or versioned object storage.

### 2.2. "Having a Copy" Does Not Equal "Recoverable"

A backup is useful only if:

- Data actually exists inside the copy.
- The copy is uncorrupted and not encrypted/deleted alongside the source.
- Credentials and permissions exist to create the destination repository.
- Procedures exist to reload Git LFS and metadata.
- Someone knows how to restore and verify.
- Recovery finishes within the committed RTO.

## 3. What Does Git Store in a Repository?

Git is a distributed version control system. Repository contents primarily comprise:

| Component | Meaning | Role in Backup |
| --- | --- | --- |
| **Blob objects** | File contents | Stores committed file data |
| **Tree objects** | Directory structure and blob links | Reconstructs directory trees |
| **Commit objects** | Snapshots, parent commits, author/committer, messages | Stores history |
| **Annotated tags** | Tag objects with metadata/signatures | Preserves release tags and signing info |
| **Lightweight tags** | Refs pointing directly to objects | Retains tag names and targets |
| **Branches** | Refs pointing to commits | Continues development |
| **Other refs** | Notes or server-advertised refs | Can matter for specialized workflows |
| **Git config** | Remotes/refspecs and local config | Helps mirrors refresh; inspect for secrets/URLs |

A Git repository **does not contain everything visible in the Bitbucket UI**. PR comments, reviewer approvals, repository permissions, webhook settings, Pipelines variables, and deployment permissions are not Git objects.

### 3.1. Commit SHAs and Refs

A commit is an immutable object identified by a hash. A branch is normally a movable ref pointing to a new commit:

```text
refs/heads/main           -> commit A
refs/heads/release/2.4    -> commit B
refs/tags/v2.4.0          -> commit/tag C
```

If someone deletes `release/2.4`, commit B may still exist in the object database or another clone, yet **the branch ref name is lost**. A backup holding refs from before the incident restores both the branch name and its commit pointer.

### 3.2. Git History Does Not Guarantee Saving Uncommitted Work

A Git mirror does not include:

- Modified uncommitted files on developer machines.
- Uncommitted staged changes.
- Untracked files.
- Unpushed local-only branches/refs.
- Reflogs from individual workstations.
- Toolchain configs and environments outside Git.

Encourage committing/pushing valuable work and separately backing up non-Git development assets where workflows demand.

## 4. How Does `git clone --mirror` Work?

Command:

```bash
git clone --mirror git@ssh.bitbucket.org:commerce-team/payment-api.git payment-api.git
```

`--mirror` implies `--bare`, so the target directory has no working tree. Unlike a regular clone, a mirror clone maps **server-advertised refs** directly into the destination repository and configures refspecs to update those refs.

Per Git documentation:

- `--mirror` creates a bare repository.
- Maps all fetched refs from source, including branches, remote-tracking refs, notes, and other advertised refs.
- Configures remote/refspec so `git remote update` refreshes these refs.
- Does not check out a branch into a working directory.

Atlassian describes a mirror clone as a full clone of the Git repository holding commit history and extended refs from the source repository.

### 4.1. Comparing Regular, Bare, and Mirror Clones

| Command | Working Tree? | Branches/Tags | Refs Beyond Branches/Tags | Purpose |
| --- | --- | --- | --- | --- |
| `git clone URL` | Yes | Remote-tracking branches and tags per config | Not a full mirror | Developer daily work |
| `git clone --bare URL` | No | Branch heads directly in bare repo | Does not auto-mirror all refs like `--mirror` | Git server/bare repository |
| `git clone --mirror URL` | No | Mapped directly | Yes, within source-advertised scope | Git mirror/backup |

**Never use `--depth` or shallow clones when backing up full history.** Shallow clones intentionally truncate history at a commit boundary.

### 4.2. Authenticating with Bitbucket Cloud

Before cloning:

- Use an SSH key with Read access to the repository; or
- Use HTTPS with an API token/Git Credential Manager per current docs.

Copy the clone URL directly from the repository's **Clone** button. Never embed tokens into URLs or save them in shell history.

**Note:** Some older Atlassian backup KBs still show HTTPS examples using app passwords. Bitbucket Cloud app passwords were disabled in 2026; do not follow legacy app-password instructions. Use current authentication methods.

## 5. Creating a Git Mirror Snapshot from Bitbucket Cloud

Example with a sandbox repository:

```bash
# Copy the SSH URL from the Clone button in Bitbucket.
git clone --mirror \
  git@ssh.bitbucket.org:commerce-team/payment-api.git \
  payment-api.git

cd payment-api.git

# Inspect copied refs.
git show-ref

# Verify Git object integrity.
git fsck --full --strict

# Inspect remote and mirror configuration.
git remote -v
git config --get remote.origin.mirror
git config --get-all remote.origin.fetch
```

### 5.1. What Is Verified?

- `git show-ref`: lists refs present in the mirror.
- `git fsck --full --strict`: checks linkage and integrity of Git objects.
- `git remote -v`: confirms the mirror pulls from the right repository.
- `remote.origin.mirror`: confirms mirror configuration if set.

**These commands inspect only the Git repository**; they do not prove Git LFS objects, metadata, or Bitbucket settings were backed up.

### 5.2. Saving an Independent Snapshot

After cloning:

1. Record source workspace/repo, UTC timestamp, and commit/ref inventory.
2. Package or snapshot the `.git`/bare repo folder using an approved storage mechanism.
3. Encrypt data in transit and at rest.
4. Compute checksums for backup files.
5. Upload to storage separated from the Bitbucket workspace.
6. Retain at least one generation that standard Bitbucket accounts cannot delete.
7. Test restoring into a sandbox environment.

Do not leave a single `payment-api.git` folder sitting on an admin's machine. If that host fails, gets hit by ransomware, or an account is compromised, both source and backup can be lost together.

## 6. Periodic Mirror Refreshes and the Risk of Syncing Accidental Deletions

An active mirror needs to pull new refs from upstream. Example:

```bash
cd payment-api.git

# Update refs per mirror remote.
git remote update --prune

# Re-check refs and object integrity.
git show-ref
git fsck --full --strict
```

### 6.1. Why Must `--prune` Be Understood Clearly?

`--prune` removes local refs corresponding to refs deleted upstream per the refspec. That makes sense when the goal is **mirroring exact current state**.

However, if a branch is accidentally deleted on Bitbucket, the next sync can erase that branch from the current mirror too. Without an earlier snapshot, you synchronize the mistake into the copy.

### 6.2. Two-Tier Model

```text
Bitbucket Cloud primary
          │
          ▼
Current Git mirror (frequently refreshed)
          │
          ├── Used for fast restore / staging
          │
          ▼
Versioned backup snapshots
  ├── 2026-12-10
  ├── 2026-12-11
  ├── 2026-12-12
  └── 2026-12-13
          │
          ▼
Immutable/offsite storage
```

- **Current mirror:** reflects the latest state, handy for migrations/restores.
- **Versioned snapshots:** retain historical timestamps to roll back prior to deletion/overwrites.
- **Immutable/offsite storage:** lowers the risk of a single compromised account or source outage wiping copies too.

Never rely solely on a continuously updated mirror to meet point-in-time recovery requirements.

## 7. `git push --mirror`: Powerful and Potentially Destructive to Targets

`git push --mirror` synchronizes every ref in a local repository to a remote:

- Creates missing refs at the destination.
- Force-updates changed refs.
- Deletes destination refs absent from the source.

This is official Git semantics, not merely a "copy branches" command.

### 7.1. Risk Example

```text
Backup mirror:
  main -> commit A
  release/2.4 -> commit B

Destination:
  main -> commit C
  release/2.4 -> commit B
  hotfix/customer -> commit D

Run git push --mirror:
  main may be force-updated from C to A
  release/2.4 remains
  hotfix/customer may be deleted
```

If `hotfix/customer` is an active branch absent from the backup mirror, mirror pushing can delete it.

### 7.2. Safety Rules

- Never run `git push --mirror` against an active production repository.
- Run `--dry-run` first to preview planned changes.
- Consider exact mirror pushes only into a **new, empty destination repository**, or within an approved maintenance window.
- Inspect all refs being pushed, especially `refs/remotes/*`, notes, or custom refs.
- If restoring only branches/tags, prefer scoped commands `git push --all` and `git push --tags`.
- Never use this as a backup cron pushing backward to primary.

Preview example:

```bash
git push --mirror --dry-run restore
```

Only after verifying source, destination, refs, and approval should you consider executing:

```bash
git push --mirror restore
```

**The `restore` target in the example must be a confirmed sandbox/new repository remote.** Never mechanically substitute `origin`.

## 8. Git LFS: Data That Mirror Clones Do Not Automatically Include

Git LFS replaces large files with **pointer files** stored in Git objects; actual binaries live in separate LFS storage.

A `git clone --mirror` copies Git history and LFS pointer files, yet does not guarantee all LFS binaries were downloaded. Atlassian instructs backing up/migrating LFS with dedicated commands.

### 8.1. Backing Up LFS Objects

Inside the mirror repository:

```bash
cd payment-api.git

git lfs install --local
git lfs fetch --all origin
```

`git lfs fetch --all origin` retrieves LFS objects referenced across all refs accessible to the source and LFS config.

### 8.2. Why Downloading an Archive from Bitbucket Is Insufficient?

Atlassian notes repository archive downloads exclude Git LFS binary files; archives contain pointer references only. Therefore, branch/tag archive downloads **are not full LFS backups**.

### 8.3. Restoring LFS Objects

Once the destination repository is created and LFS configured:

```bash
git lfs push --all restore
```

Then clone/check out needed branches in a working copy and confirm LFS files actually download.

### 8.4. Forks and Repository Transfers Have LFS Limits

Current Bitbucket Cloud documentation lists several restrictions:

- Git LFS files are not fully copied when forking a repository.
- Repositories containing LFS may face transfer restrictions.
- Pointer files may still reference the old LFS store.
- Cross-fork PRs may hit LFS access errors.
- During migrations/restores, Git LFS objects must be handled separately.

Never conclude `git clone` or `git push --all` restored LFS binaries simply because pointer files appear in commits.

## 9. Submodules, Wikis, and Related Repositories

### 9.1. Git Submodules

A superproject stores only commit references to child repositories plus `.gitmodules`. It does not contain full submodule history/objects.

If a project has:

```text
payment-api
  ├── shared-contracts (submodule)
  └── infra-modules (submodule)
```

Back up separately:

- `payment-api`.
- `shared-contracts`.
- `infra-modules`.
- Git LFS objects for each repository if present.

Post-restore, verify URLs in `.gitmodules`, access permissions, and submodule commit SHAs.

### 9.2. Wiki

If a repository/workspace used a wiki, identify its storage mechanism and clone URL per Bitbucket Cloud setup. Never assume wiki content resided inside the main source repository's Git mirror.

### 9.3. Non-Git Resources

Downloads, packages, artifacts, snippets, issue data, and linked resources must be inventoried individually based on how the product stores them and supported APIs/exports.

## 10. Bitbucket Smart Mirroring Differs from `git clone --mirror`

Bitbucket Cloud offered **Smart Mirroring for Bitbucket Cloud** using a **customer-hosted Bitbucket Data Center instance** to mirror repositories hosted on Bitbucket Cloud.

Per Atlassian:

- Bitbucket Cloud remains the **primary**.
- Remote teams can clone/pull from a closer mirror.
- Mirror and primary stay synchronized automatically.
- Authentication delegates back to primary.
- Primary users/groups/permissions are reflected on the mirror.
- Web operations like repository browsing and pull requests continue serving from Bitbucket Cloud.
- Users can push via the mirror; changes reflect back to primary.

### 10.1. Purpose of Smart Mirroring

Smart Mirroring serves **Git data performance and distribution** for remote teams or high-latency networks. It speeds up clones/pulls when mirrors sit close to users.

### 10.2. Why Is Smart Mirroring Not a Backup?

A mirror automatically synced with primary mirrors primary state. If a branch is deleted or altered on primary, the mirror syncs per that model; it does not provide independent snapshot generations to revert prior to an incident.

| Criterion | Smart Mirroring | Versioned Backup |
| --- | --- | --- |
| Goal | Clone/pull performance | Recovery |
| Authoritative source | Bitbucket Cloud primary | Separately managed snapshots |
| Sync | Auto-synced continuously | Scheduled/retention-based |
| Delete/edit on primary | Can reflect onto mirror | Retains old versions per retention |
| Point-in-time history | Not a core function | Yes |
| Bitbucket metadata | Web/PR stay on Cloud | Must back up separately per scope |
| Restore after accidental deletion | Not guaranteed | Possible if snapshot persists |
| Operational scope | Bitbucket Data Center mirror and Cloud | Backup storage/restore identities |

**Never confuse the three terms:** `git clone --mirror`, Bitbucket Smart Mirroring, and backup snapshots are different mechanisms despite sharing the word "mirror."

## 11. Atlassian-Managed Backups: What Exists and What Are the Limits?

Atlassian publishes platform-managed resilience and backup layers for Bitbucket Cloud:

- Repository storage runs on fault-tolerant infrastructure with in-region redundancy.
- Repository data is replicated to another geographic region.
- Databases holding accounts/issues/comments are also replicated.
- Snapshot backups run **hourly** and are retained for **7 days**.
- Snapshots are encrypted at rest and periodically integrity-checked.
- Atlassian conducts periodic disaster recovery exercises.
- For qualifying incidents, Support can assist recovering **core repository content** within the 7-day window.

### 11.1. This Does Not Replace Customer Backups

Per Atlassian documentation, Support can recover only core repository content when deletion/corruption falls within the 7-day window. Atlassian also states it cannot recover metadata or content deleted more than 7 days ago via this mechanism.

Consequently:

- Never assume users have a self-service button to restore hourly snapshots.
- Never assume PR metadata, comments, permissions, webhooks, variables, or settings will return alongside Git objects.
- Never wait until day 6 to contact Support if a repository was deleted.
- Never treat hourly vendor snapshots as an organization-controlled RPO/RTO SLA.
- Never substitute it for independent backups required by compliance or long-term retention.

### 11.2. Vendor Recovery Capabilities vs. Customer-Owned Backups

| Responsibility | Atlassian-Managed Resilience/Backup | Customer-Owned Backup |
| --- | --- | --- |
| Hardware/region redundancy | Operated by Atlassian | No need to self-build |
| Platform failover | Atlassian DR | Organization prepares continuity workflows |
| Restore core repository within 7 days | Support may assist per policy | Organization holds its own Git copy |
| Recover lost metadata/settings | Not guaranteed per KB | Organization must back up/export appropriately |
| Restore past retention window | Not guaranteed | Depends on own retention |
| Restore LFS/binaries and secondary assets | Must verify scope | Back up separately and test |
| Business recovery time | Per service/vendor | Per organization's RTO |

### 11.3. Uptime SLA Is Not a Backup Guarantee

Bitbucket Cloud Premium may include an uptime SLA per plan. Availability SLAs do not mean the provider guarantees restoring arbitrary repository metadata or customer-initiated deletions. Read **SLAs, backup policies, support recovery policies, and customer backup requirements** separately.

## 12. Backups Must Cover Both Git and Non-Git Data

A Bitbucket Cloud repository spans many data types:

| Data Group | In Git Mirror? | Backup Strategy |
| --- | --- | --- |
| Commits, blobs, trees | Yes | Git mirror snapshot |
| Branches/tags and advertised refs | Yes | Git mirror + ref inventory |
| Advertised Git notes/custom refs | Yes | Check `show-ref` |
| Git LFS binaries | Not guaranteed automatically | `git lfs fetch --all` |
| Submodule repositories | No | Mirror each repo |
| Pull requests, comments, approvals | No | API/export or suitable archival process |
| Repository/workspace permissions | No | Settings inventory/export and access reviews |
| Branch restrictions/merge checks | No | Settings inventory/API |
| Webhooks and destinations | No | Inventory URL/event config without plaintext secrets |
| Pipelines build history/logs | No | Export/retention per CI system |
| Pipeline variables/secrets | No | Secret manager backup; never store secrets in Git |
| Deployment environments/permissions | No | Settings inventory + IAM/secret references |
| Packages/containers | No | Registry-specific retention/replication |
| Repository Downloads | No | Separate backup if used |
| Workspace/project configuration | No | Admin inventory/export |
| Accounts/SSO/groups | No | Atlassian org/IdP governance records |
| External Jenkins/Bamboo | No | Back up configs, logs, credentials, and agents per system |

### 12.1. Separating Metadata from Secrets

Metadata backups may need to record:

- Variable name and scope.
- Secret owner.
- Environment/target.
- Expiry/rotation date.
- Service identity.
- How to regenerate the credential.

Plaintext secrets need not be exported. Actual credentials belong in a **secret manager** with encryption, access policies, auditing, and dedicated backups.

### 12.2. PR Metadata and Issue Data

If restoring PRs, comments, approvals, or issues is required, identify appropriate APIs/exports and current limits. Git mirrors exclude these objects.

A repository duplicated from a Git mirror transfers Git data only; Atlassian states settings, pull requests, Pipelines builds, and other metadata do not transfer under a Git-only duplication flow.

## 13. Designing an Independent Backup Architecture

Reference architecture:

```text
Bitbucket Cloud workspace
       │
       ├── Git repositories
       │       │
       │       ▼
       │   Read-only backup identity
       │       │
       │       ▼
       │   Git mirror + LFS fetch
       │       │
       │       ▼
       │   Integrity checks + manifest
       │       │
       │       ▼
       │   Versioned snapshots
       │
       ├── Metadata/settings
       │       │
       │       ▼
       │   API/export collector
       │
       ├── Packages/downloads
       │       │
       │       ▼
       │   Registry-specific backup
       │
       └── CI/Secrets/Identity
               │
               ▼
         Separate configuration/secret backup
                       │
                       ▼
             Encrypted offsite storage
                       │
                       ▼
               Immutable retention
                       │
                       ▼
                 Restore test
```

### 13.1. Design Principles

- **Separate accounts:** backup identities have source read-only access; restore identities hold write permissions and are excluded from routine daily backup jobs.
- **Separate storage zones:** never store all backups inside the same workspace or cloud account as the source.
- **Immutable:** prevent normal operational accounts from altering/deleting sealed backups.
- **Encrypted:** in transit and at rest; manage encryption keys separately.
- **Versioned:** retain multiple points in time.
- **Integrity:** checksums, Git object verification, and LFS validation.
- **Observability:** alert on failed jobs, skipped repos, and abnormal size spikes.
- **Restore tested:** documented test records and measured recovery times.

### 13.2. The 3-2-1-1-0 Model

One way to validate backup architecture:

- **3** copies of data (production + at least 2 copies).
- **2** different media/storage types where appropriate.
- **1** copy in an independent geographic/account location.
- **1** offline or immutable copy.
- **0** unresolved errors after restore/integrity checks.

This is a reference design principle, not an automatic Bitbucket feature.

## 14. Defining RPO and RTO

**RPO (Recovery Point Objective):** maximum data loss an organization accepts, measured as time since the last successful backup.

**RTO (Recovery Time Objective):** target duration to restore service or operational capability.

Example:

| Repository | Criticality | Target RPO | Target RTO | Example Backup Policy |
| --- | --- | --- | --- | --- |
| `payment-api` | Very high | 1 hour | 4 hours | Hourly mirror refresh + independent snapshots |
| `shared-utils` | High | 4 hours | 8 hours | 4-hour mirror refresh + daily snapshot |
| `internal-tools` | Medium | 24 hours | 2 business days | Daily mirror + weekly snapshot |
| `sandbox-labs` | Low | 7 days | 5 business days | Weekly snapshot under short retention |

**Numbers are illustrative for team sign-off, not Atlassian SLAs.**

### 14.1. Do Not Confuse RPO with Retention

- Hourly backups do not mean retention is one hour.
- 90-day retention does not mean RPO is 90 days.
- A continuously updated mirror does not create 90 recovery points.
- Vendor 7-day snapshots do not mean the organization can self-restore any arbitrary moment within 7 days.

### 14.2. Full-Service RTO Exceeds Git Push Time

Once source code is back, the organization still must:

- Create workspace/repositories.
- Re-grant permissions/groups.
- Configure branch restrictions and merge checks.
- Restore webhooks and CI integrations.
- Restore secrets/variables/deployment environments.
- Restore Packages/LFS/downloads.
- Verify builds and deployments.
- Notify developers to update remotes/URLs.

Therefore, RTO must measure **from incident declaration until the team genuinely resumes work**, not merely `git push` duration.

## 15. Sample Backup Schedule and Snapshot Management

Sample policy for `payment-api`:

| Task | Example Schedule | Purpose |
| --- | --- | --- |
| Mirror refresh | Hourly | Reduce Git data lag |
| Git LFS fetch | Hourly or on change | Sync binary objects |
| Immutable snapshot | Daily | Point-in-time recovery |
| Weekly snapshot | Weekly | Longer-term horizon |
| Monthly archive | Monthly | Retention/compliance |
| Metadata export | Daily and post-major change | Restore settings/PR context |
| Restore drill | Quarterly | Prove recoverability |
| Access/retention review | Quarterly | Audit permissions and costs |

### 15.1. Snapshot Manifest

Each backup should record:

```json
{
  "workspace": "commerce-team",
  "repository": "payment-api",
  "backup_type": "git-mirror-plus-lfs",
  "captured_at_utc": "2026-12-15T02:00:00Z",
  "source_url": "git@ssh.bitbucket.org:commerce-team/payment-api.git",
  "refs_manifest": "refs.txt",
  "git_object_check": "passed",
  "lfs_capture": "completed",
  "snapshot_id": "payment-api-2026-12-15T0200Z",
  "sha256": "REPLACE_WITH_REAL_HASH",
  "retention_class": "daily-90d"
}
```

This is an **illustrative organization-proposed schema**, not a Bitbucket API response. Never write access tokens, SSH private keys, or secret values into manifests.

### 15.2. Recording Results and Failures

A backup job must log:

- Which repositories were backed up.
- Which repositories were skipped or lacked permissions.
- Whether LFS fetch succeeded.
- Ref counts and object checks.
- Whether snapshots uploaded/committed cleanly to storage.
- Whether checksums matched.
- Start time and completion time.
- Timestamp of the last verified backup.

Never mark a workspace "backup successful" merely because a script exited `0` when some repositories were skipped.

## 16. Bulk Backups for Multi-Repository Workspaces

Atlassian has a KB showing how to back up multiple Git repositories via script, yet notes bulk scripts are **third-party/unofficial and not officially supported**. Parts of older guides still mention app passwords, so review authentication before use.

### 16.1. General Workflow

1. List repositories in the workspace via paginated API.
2. Save inventory: workspace, project, repo slug, privacy, LFS usage if known.
3. For each repo, create/refresh a Git mirror.
4. Fetch LFS objects separately.
5. Check refs/object integrity.
6. Create versioned snapshots.
7. Store manifests/checksums.
8. Upload to immutable/offsite storage.
9. Record per-repo status and aggregate report.
10. Reconcile inventory against backed-up copies to catch skipped repos.

### 16.2. Backup Identity Permissions

Backup identities should:

- Have read-only access to repository content.
- Have permission to list repositories requiring backup.
- Lack rights to delete repos, alter branch restrictions, or modify settings.
- Lack rights to deploy/publish packages unless needed.
- Use SSH keys or current API tokens.
- Have explicit expiry/rotation and an assigned owner.

Restore identities should be separate and invoked only under change approvals.

### 16.3. Never Run Unaudited Bulk Scripts

Before running external scripts:

- Review source code.
- Check API pagination handling.
- Check rate limits and retry behavior.
- Test repo/slug names with special characters.
- Verify credentials are never logged.
- Pilot on a small workspace.
- Ensure partial failures never report overall success.
- Check whether the script handles Git LFS or Git refs only.

## 17. Verifying Backup Integrity

### 17.1. Git Object Integrity

Inside the bare mirror:

```bash
git fsck --full --strict
git show-ref
git count-objects -vH
```

- `fsck`: verifies object graph and structural errors.
- `show-ref`: inspects branch/tag/other refs.
- `count-objects`: views object counts, packed objects, and storage size.

### 17.2. Comparing Refs Between Source and Backup

Save the refs/SHA list at backup time:

```bash
git show-ref --head | sort > refs.txt
```

Reconcile against the restored snapshot afterward. When comparing, understand which refs Bitbucket advertises and which refs may be pushed to a new repository.

### 17.3. Verifying LFS

- Confirm `git lfs fetch --all` completed.
- Record object counts/sizes via tools and storage metadata.
- Test creating a working clone from backup.
- Check out commits holding critical LFS files.
- Confirm real binaries download and content checksums match.
- Do not check solely for pointer file existence.

### 17.4. Verifying Snapshot Checksums

Checksums protect backup archive integrity after packaging/transfer. Example:

```bash
sha256sum payment-api-backup.tar.zst
```

On Windows, use `Get-FileHash` with SHA256. Store hashes in a separately protected manifest or evidence store.

**Matching checksums only prove files did not change relative to the manifest; they do not prove source data was complete.** Restore tests are required to validate semantics.

## 18. Restoring a Deleted Branch or Tag

If a branch was deleted yet commits remain in a clone/mirror:

1. Identify the branch's last SHA from backup or another clone.
2. Confirm the commit belongs to the right repository.
3. Check the branch name and current branch restrictions.
4. Recreate the branch in a sandbox or per change approval.
5. Push the new ref to Bitbucket.
6. Verify the commit SHA in the UI and Git.

Example from a working clone:

```bash
# Create branch from verified commit.
git branch release/2.4 <verified-commit-sha>

# Push only the branch needing restoration.
git push origin refs/heads/release/2.4:refs/heads/release/2.4
```

### 18.1. Do Not Restore One Branch by Pushing the Whole Mirror

If only one branch is missing, never run `git push --mirror`. The narrower the fix scope, the lower the risk of overwriting unrelated refs.

### 18.2. Checking Branch Protections Post-Restore

A recreated branch does not necessarily regain every prior policy automatically. Verify:

- Branch restrictions.
- Merge checks.
- Required reviewers.
- Default reviewers.
- Deployment restrictions.
- Branch naming/permissions.
- CI status checks.

Git branch refs and Bitbucket branch policies are two distinct classes of data.

## 19. Restoring a Deleted Repository from a Mirror

Atlassian Support provides guidance on reinstating deleted repositories from a local copy. Prerequisites:

- A local repository holding most or all branches.
- Permission to create a new repository in the target workspace.
- SSH key or API token with appropriate repository write permissions.

### 19.1. Git Data Recovery Workflow

1. Locate the latest good mirror/backup before deletion.
2. Verify source remote and branch inventory.
3. Run `git fsck --full --strict`.
4. Verify tags and required refs.
5. Create a new repository in the appropriate workspace.
6. Copy the SSH/HTTPS clone URL from the new repository.
7. Add remote `restore` to the bare mirror.
8. Push branches and tags.
9. If using LFS, push all LFS objects separately.
10. Clone the new repository into a working directory and verify checkout.

Example:

```bash
cd payment-api.git

# Add new, empty target repository.
git remote add restore \
  git@ssh.bitbucket.org:commerce-team/payment-api-recovered.git

# Push branches and tags.
git push restore --all
git push restore --tags

# If mirror already holds LFS objects:
git lfs push --all restore
```

This is an illustrative example. Check branch policies, refs, and LFS remote URLs before running on real repositories.

### 19.2. Why Is PR Metadata Not Automatically Restored?

Atlassian states that duplicating/recreating from Git data transfers Git content only; repository settings, pull requests, Pipelines builds, and other metadata **do not transfer** automatically.

After restoring Git, you must:

- Reconfigure repository privacy/description/project.
- Re-grant user/group permissions.
- Recreate branch restrictions/merge checks.
- Recreate webhooks and integration settings.
- Restore Pipelines variables/Deployment environments from secret/config backups.
- Restore Packages/Downloads/LFS if absent from the backup.
- Announce the new URL if slug/workspace changed.
- Reconcile PR references and Jira links.

### 19.3. Restoring Within the Atlassian Support Window

If repository deletion or corruption just occurred, contact Atlassian Support promptly per current policy. Docs note Support can restore **core repository content** within 7 days; never assume all metadata will return.

If self-recovering into a new repository, record the new repository ID/slug and update all dependent systems.

## 20. Recovering After a Bad Force-Push or Git Corruption

### 20.1. Force-Push Overwriting a Branch

If a branch was wrongly force-pushed:

- Halt further pushes to the branch.
- Identify the right SHA from backups/local clones/release evidence.
- Inspect current branch HEAD and commit graph.
- Create a recovery branch to preserve evidence.
- Execute an approved push, preferring non-force if suitable.
- Force-update only once the target is verified and permitted.
- Check open PRs and teammates' clones.

### 20.2. Git Object Corruption

If clones/CI report missing blobs/trees/commits:

1. Stop GC or cleanup operations that could discard salvageable objects.
2. Run `git fsck --full --strict` on clones/backups to pinpoint missing objects.
3. Check other clones for missing objects.
4. Back up the broken state before repairing.
5. If a healthy clone exists, follow Atlassian Support recovery procedures or build a clean recovery repository.
6. Compare commits/refs post-repair.
7. Reconcile Git LFS separately.

Never run `git gc --prune=now` on the sole copy under investigation.

## 21. Disaster Recovery: From Data to an Operational Service

**DR is not a single Git command.** It is a plan to restore complete development and release capability.

### 21.1. What Must Be Recovered

```text
1. Source data
   ├── Git objects/refs
   ├── LFS objects
   └── submodules

2. Bitbucket configuration
   ├── workspace/project/repository settings
   ├── users/groups/permissions
   ├── branch restrictions/merge checks
   └── webhooks/integrations

3. Delivery capability
   ├── Pipelines configuration and variables
   ├── runners
   ├── packages/artifacts
   └── deployment environments/permissions

4. Identity and security
   ├── SSO/managed accounts
   ├── API tokens/SSH keys
   ├── secret manager
   └── audit/investigation evidence

5. Business operations
   ├── developer remotes/URLs
   ├── PR/review process
   ├── release approvals
   └── stakeholder communication
```

### 21.2. DR Scenarios

| Scenario | First Priority | Recovery Source |
| --- | --- | --- |
| Branch deleted | Restore exact ref | Git mirror/local clone |
| Repository deleted | Restore core Git data, recreate repo if needed | Support window + private backup |
| Bad force-push | Revert to right SHA | Immutable Git snapshot |
| LFS objects lost | Restore binary objects | LFS backup |
| Workspace account compromise | Isolate identities, revoke keys, restore config/data | Identity/secret/audit logs + Git backup |
| Bitbucket Cloud outage | Keep code accessible and coordinate work | Local Git copies/mirrors, Atlassian Statuspage |
| Region/service disruption | Restore operations via vendor DR and continuity plans | Atlassian failover + local recovery plan |
| Entire workspace deleted | Recreate workspace/repositories, restore Git and configs | Independent backups + inventories |

### 21.3. Avoiding Split-Brain

If Bitbucket Cloud primary remains partially operational during recovery, never let two locations accept writes without rules.

- Designate one **authoritative primary** during recovery.
- Pause pushes/deployments if needed.
- Record the last known good SHA.
- Reconcile legitimate commits created during the incident.
- Reopen writes only after refs and ownership are verified.

Two repositories both having a `main` branch does not mean they merge cleanly automatically.

## 22. Backups and Migrations Are Not the Same

Migrations move data to a new platform/target; backups keep copies for recovery. Pushing a mirror to a new repository helps migrate Git, yet may omit PR metadata, LFS objects, or settings.

Atlassian migration docs also note limitations around LFS, PR attachments/activity, repository settings, and items not transferred automatically depending on migration path.

### 22.1. Comparison Matrix

| Need | Mirror Clone | Backup Snapshot | Migration |
| --- | --- | --- | --- |
| Holds copy of Git objects/refs | Yes | Yes if Git included | Possibly |
| Keeps historical restore points | Only if multiple snapshots kept | Yes | Not the goal |
| Moves to a new workspace | Needs controlled push/transfer | Needs restore | Yes |
| Transfers PRs/settings | No | Only if metadata backed up | Depends on migration tool |
| Preserves LFS | Needs separate commands | Needs LFS backup | Must verify path |
| Restore testing | Needed | Mandatory | Possibly |
| Protects against accidental deletion | Only when snapshot is independent | Yes per retention | Does not auto-protect |

### 22.2. Pre-Migration Planning

- Inventory repositories, LFS, submodules, and wikis.
- Identify PRs/metadata to preserve.
- Back up the source before migrating.
- Pilot migration on a sandbox repository.
- Compare refs, tags, and LFS contents.
- Check permissions and integrations.
- Keep source snapshots immutable until sign-off.
- Close the old source only after validating the destination.

## 23. Securing Backups

Backups typically contain full source history, including previously committed secrets and sensitive data already deleted from current branches. **Deleting a secret from HEAD does not scrub it from Git history or old backups.**

### 23.1. Access Controls

- Backup storage uses separate RBAC, never Bitbucket admin credentials.
- Backup jobs have source read-only access.
- Restore permissions are granted temporarily when needed.
- Regular developers cannot delete immutable snapshots.
- Audit all backup reads/downloads/deletions.
- Separate encryption keys from backup data.
- Enforce MFA and approvals for backup store admin rights.

### 23.2. Ransomware and Account Compromise

If an attacker can delete both the Bitbucket repo and backup storage simultaneously, backups are not independent. Therefore:

- Isolate cloud accounts/subscriptions or storage tenants.
- Enforce immutable/object-lock retention.
- Maintain offline/air-gapped copies if risk warrants.
- Use separate credentials for source reading vs. backup deletion.
- Alert on bulk deletions and backup retention changes.
- Retain snapshots predating compromise.

### 23.3. Secrets in Git History

If a secret is found in history:

- Revoke/rotate the secret immediately at the credential issuer.
- Identify repositories/forks/clones/backups holding old copies.
- Never treat backups as safe for broad sharing.
- Keep backup access tightly restricted.
- Handle history per security procedures; rewriting Git history never replaces revoking secrets.

## 24. Storage, Retention, and Cost

Multi-generation backups grow storage usage. Git packs/deduplicates objects within one repository, whereas independent snapshot archives duplicate data; LFS often dominates storage size.

### 24.1. Sample Retention Policy

| Snapshot Type | Example Retention | Goal |
| --- | --- | --- |
| Hourly recovery points | 48 hours | Recover recent mistakes |
| Daily | 30–90 days | Recover deletions/force-pushes |
| Weekly | 3–6 months | Late-discovered issues |
| Monthly | 1–3 years per policy | Audit/long-term |
| Legal hold | Per legal requirement | Preserve evidence |

Durations above are **illustrative policies** and must align with laws, data classification, contracts, and budget.

### 24.2. What to Measure

- Total Git object storage.
- Git LFS storage.
- Repository and ref counts.
- Size per generation.
- Backup and restore durations.
- Job success rate.
- Count of passing restore tests.
- Repositories lacking backups.
- Metadata coverage.
- Storage/egress and encryption/replication costs.

### 24.3. Do Not Shrink Storage by Deleting History Prematurely

Old Git history may be needed for audits, bisecting, or reproducing releases. Apply approved retention rules; never arbitrarily rewrite/prune history just to cut backup costs.

## 25. Restore Drills: Proving Recoverability

A restore drill is a controlled recovery exercise making zero changes to production.

### 25.1. Periodic Procedure

1. Pick a representative repository with branches/tags/LFS/submodules if applicable.
2. Select a snapshot from a recorded timestamp.
3. Verify checksums and manifest.
4. Restore into sandbox storage.
5. Run `git fsck --full --strict`.
6. Compare refs and SHAs against the manifest.
7. Create a private target Bitbucket repository or local clone.
8. Push branches/tags per plan.
9. Restore LFS objects.
10. Check out selected commits/tags and verify file contents.
11. Restore metadata/settings per inventory.
12. Test cloning using a test developer account.
13. Measure total time and record actual RTO.
14. Record actual RPO variance against target.
15. Clean up sandbox per procedure once evidence is archived.

### 25.2. What Must Be Recorded in Drill Reports

- Backup snapshot ID and timestamp.
- Source repository and target.
- Operator/approver.
- Git ref counts and checksums.
- LFS coverage.
- Metadata coverage.
- Test clone/build/deploy results if applicable.
- Measured RTO.
- Measured RPO.
- Failures and remediation items.
- Owner assigned to close findings.

### 25.3. "Green Backup Job" Does Not Replace Restore Drills

A job can finish cleanly while missing LFS, skipping private repos, failing pagination, or saving snapshots in the same account. Only restore drills prove components can actually be read and used at the destination.

## 26. Real-World Scenario: `payment-api` Accidentally Deleted

### 26.1. Hypothetical Status

```text
Workspace: commerce-team
Repository: payment-api
Last good backup: 2026-12-14T02:00Z
Git mirror: payment-api.git
LFS backup: fetched
Metadata inventory: 2026-12-13
Deleted: 2026-12-15T08:15Z
```

### 26.2. Response

1. Confirm the exact deleted repository and timestamp.
2. Do not rush recreating a repository with the same slug if Support is investigating.
3. Contact Atlassian Support promptly if vendor restore within 7 days is desired.
4. Isolate the suspected account/token behind the deletion.
5. Preserve audit/approval evidence.
6. Verify mirror and snapshot existence and passing integrity checks.
7. Choose restore path: Support core content or creating a new repository from backup.
8. If creating new, restore Git branches/tags and LFS.
9. Restore permissions, branch rules, webhooks, variables, and integrations.
10. Verify Pipelines and deployment environments.
11. Run CI in sandbox; verify artifacts and source SHAs.
12. Update developer remotes/URLs and notify owners.
13. Track unrecoverable PR/issue links or metadata.
14. Close the incident once the team can clone, review, build, and release per policy.

### 26.3. Expected Outcomes

- Required Git history/branches/tags restored.
- LFS binary files download cleanly.
- Permissions/branch protections verified.
- CI secrets safely re-provisioned.
- PR metadata gaps documented.
- Team resumes development without split-brain primaries.

## 27. Troubleshooting

| Symptom | Possible Cause | Check | Resolution |
| --- | --- | --- | --- |
| Mirror clone has only one branch | Shallow/single-branch clone or wrong URL | `git show-ref`, command history | Recreate full `--mirror` |
| Missing tags | Fetch config/tag flags or unadvertised refs | `git show-ref --tags` | Inspect source/clone |
| Mirror stops updating new branches | Failed refresh job/auth/wrong remote | `git remote -v`, logs | Fix credentials and refresh |
| Deleted branch vanished from mirror too | `--prune` synced deletion | Snapshot generations | Restore from prior snapshot |
| `git push --mirror` rejected | Branch restrictions/hidden refs/permissions | Dry-run, push output | Restore specific refs |
| Branch absent after restore | Forgot to push branch or absent in backup | `git show-ref`, `git branch -a` | Check other clones/snapshots |
| Tags not restored | Used `git push --all` only | `git show-ref --tags` | `git push --tags` |
| LFS file shows pointer only | LFS objects unfetched/unpushed | LFS fetch/push logs | `git lfs fetch --all`, `git lfs push --all` |
| Archive download lacks binaries | Archives hold LFS pointers only | `.gitattributes`, pointer file | Back up LFS separately |
| Submodule fails to clone | Submodule repo unbacked up or old URL | `.gitmodules` | Back up/restore each submodule |
| New repo lacks PRs | Git-only duplicate excludes metadata | PR history/inventory | Export/restore metadata separately if supported |
| Settings absent post-restore | Git mirror excludes Bitbucket settings | Metadata inventory | Reconfigure |
| Support did not restore metadata | Vendor recovery covers core repo content only | Support policy | Use customer metadata backup |
| Support window past 7 days | Exceeded documented recovery retention | Deletion timestamp | Use private backups |
| Cannot find old snapshot | Only a single synced mirror existed | Storage versions/immutability | Implement versioned backups |
| Backup deleted alongside workspace | Shared permissions/account/storage | IAM and storage audit | Isolate backup account |
| `git fsck` reports errors | Object corruption/incomplete backup | Full output and other clones | Isolate bad copy, recover from healthy source |
| LFS fetch 401/403 | Credential lacks LFS permission | LFS URL/token permissions | Grant appropriate permissions |
| Backup script skipped repos | API pagination/permission/error handling | Inventory vs. manifest | Fix collector, rerun |
| Bulk job reports success despite failures | Script fails to propagate job errors | Per-repo result report | Enforce strict status aggregation |
| Restore push blocked by branch policy | Branch restrictions/permissions | Destination settings | Approved restore workflow |
| Mirror contains unexpected refs | Extended/remote-tracking refs | `git show-ref` | Select specific refs to push |
| Smart Mirror has data yet lacks PRs | Smart Mirror mirrors Git data only | Cloud UI/API | Use primary or metadata backup |
| RTO exceeded target | Slow export/restore, huge LFS, unprepared runners/perms | Drill timings | Automate inventory/restore |
| Hash mismatch post-upload | Modified file/transfer corruption | Source/destination checksums | Re-upload from healthy snapshot |
| Unsure if backup includes LFS | Manifest lacks coverage | Snapshot manifest | Treat backup as incomplete, supplement |
| Git backup contains old secret | Secret previously committed | Secret scanning/history | Revoke/rotate, restrict backup access |

## 28. Hands-On Exercises

### Exercise A — Distinguishing Mirror/Backup Types

Explain with examples:

1. `git clone --mirror`.
2. Mirror refreshed hourly pruning old refs.
3. Bitbucket Smart Mirroring for Cloud.
4. Daily snapshot stored immutably for 90 days.
5. DR plan with 1-hour RPO and 4-hour RTO.

For each case, state whether it addresses performance, backup, or recovery.

### Exercise B — Creating a Mirror Clone in Sandbox

1. Create a sandbox repository in a test workspace.
2. Create at least two branches and one tag.
3. Run `git clone --mirror`.
4. Check `git show-ref`.
5. Run `git fsck --full --strict`.
6. Save snapshot and manifest.
7. Create a new branch at the source.
8. Run `git remote update --prune`.
9. Verify the new branch appears.
10. Delete a test branch at source and observe pruning behavior.
11. Never execute against production repos.

### Exercise C — Verifying Git LFS

1. Create a dummy LFS file in sandbox.
2. Commit/push to repository.
3. Mirror clone the repo.
4. Run `git lfs fetch --all origin`.
5. Create a restore target.
6. Push Git branches/tags and LFS objects separately.
7. Clone target and verify the binary downloads.
8. Compare against an archive download containing only pointers.

### Exercise D — Restoring a Deleted Branch

A developer deleted `release/2.4`, yet the backup mirror still holds it.

- Find the last SHA.
- Create the branch from that SHA.
- Push only the ref needing restoration.
- Verify branch restrictions/merge checks.
- Record evidence.
- Explain why `git push --mirror` is unnecessary.

### Exercise E — Restoring a Deleted Repository

Suppose `payment-api` was deleted:

1. Locate the backup preceding deletion.
2. Verify Git/LFS integrity.
3. Create a new repo in sandbox.
4. Push branches/tags.
5. Restore LFS.
6. Reapply permissions/branch restrictions.
7. Restore webhook/Pipelines configs from inventory.
8. Verify clone/build.
9. Document unrecovered metadata.
10. Calculate actual RTO.

### Exercise F — Calculating RPO/RTO

Organizational requirements:

```text
payment-api:
  RPO <= 1 hour
  RTO <= 4 hours

shared-utils:
  RPO <= 4 hours
  RTO <= 8 hours
```

Design:

- Mirror refresh frequency.
- Snapshot frequency.
- LFS backup schedule.
- Metadata export schedule.
- Retention.
- Immutable storage.
- Restore test frequency.
- Owner/approvals.

### Exercise G — Backup Threat Model

An admin account is compromised and deletes the workspace, mirror, and backup storage all residing under the same account.

Propose:

- Independent backup account.
- Read-only source identity.
- Immutable retention.
- Offline copies if required.
- Encryption key separation.
- Separate restore credentials.
- Alerts on bulk deletions.
- Recovery drills.

### Exercise H — Analyzing `git push --mirror`

The destination holds branch `hotfix/customer` absent from backup. Describe potential consequences of `git push --mirror`, how to use `--dry-run`, when to push only `--all`/`--tags`, and why mirror pushes belong strictly on new/empty or approved targets.

## 29. Self-Assessment Questions

1. How does a Git mirror clone differ from a normal clone?
2. Which flag does `--mirror` imply?
3. What ref types does a Git mirror clone contain?
4. Why are shallow clones unsuitable for backing up full history?
5. What roles do Git objects and refs play?
6. What does `git remote update --prune` do?
7. Why can a continuously updated mirror lose a deleted branch?
8. Why are multiple snapshot generations necessary?
9. How can `git push --mirror` force-update and delete refs?
10. When should `git push --all` and `git push --tags` be used?
11. Why should `git push --mirror` never run casually against an active production primary?
12. How does a Git LFS pointer differ from binary content?
13. Which command fetches LFS objects for all refs?
14. Why is an archive download not a full LFS backup?
15. How must Git submodules be backed up?
16. Is PR metadata inside a Git mirror?
17. Are workspace/repository permissions inside Git objects?
18. Does Bitbucket Smart Mirroring use Bitbucket Data Center or a bare Git repository?
19. What goal does Smart Mirroring serve?
20. Why does Smart Mirroring not replace immutable backups?
21. How frequently are Atlassian snapshot backups taken per KB?
22. How long is Atlassian snapshot retention described as?
23. Within what window can Support help restore core repository content?
24. Is metadata guaranteed to be restored alongside core Git data?
25. Why does an uptime SLA differ from backup/restore policies?
26. What is RPO?
27. What is RTO?
28. Why does a 1-hour RPO not automatically follow from vendor hourly snapshots?
29. Why does backup job success not prove restore success?
30. Which fields should a manifest record?
31. What does `git fsck --full --strict` check?
32. Why do checksums not prove source data is complete?
33. When restoring to a new repository, which Bitbucket settings must be recreated?
34. What permissions should a backup API token hold?
35. Why separate backup identities from restore identities?
36. How do immutable backups mitigate ransomware risk?
37. How do you avoid split-brain when primary remains partially operational?
38. When should you contact Atlassian Support rather than solely self-restoring?
39. Why document LFS/PR metadata coverage gaps?
40. What should a proper restore drill measure?

**Passing criteria:** Learners create complete mirror clones, verify Git ref/object integrity, identify LFS and metadata gaps, explain why Smart Mirroring is not a backup, design versioned/offsite backups, and successfully restore a sandbox branch or repository with measured RPO/RTO.

## 30. Implementation Checklist

### Git Mirror and Repository Content

- [ ] Cloned using `--mirror`, never shallow clones.
- [ ] Verified workspace/repository URL and authentication.
- [ ] `git show-ref` saved inside manifest.
- [ ] `git fsck --full --strict` passed.
- [ ] Branches/tags/extended refs checked.
- [ ] LFS objects fetched separately.
- [ ] Submodules backed up separately.
- [ ] Wikis/downloads/packages inventoried per need.
- [ ] Never run `git push --mirror` casually against primary.

### Backups and Retention

- [ ] Multiple snapshot generations retained.
- [ ] Copies stored outside the Bitbucket account.
- [ ] Immutable/offline copies kept per requirement.
- [ ] Encryption at rest and in transit.
- [ ] Checksums and manifests.
- [ ] Backup schedule matches RPO.
- [ ] Retention fits compliance/cost.
- [ ] Jobs report per repository without swallowing errors.
- [ ] Backup identity holds read-only permissions.
- [ ] Restore identity kept separate.

### Metadata and Integrations

- [ ] Workspace/project/repository permissions.
- [ ] Branch restrictions/merge checks.
- [ ] Pull requests/comments/approvals per requirement.
- [ ] Webhooks and event subscriptions.
- [ ] Pipelines configuration, variables, and runner inventory.
- [ ] Deployment environments/permissions.
- [ ] Packages, Downloads, and external artifacts.
- [ ] Secrets managed separately, never plaintext in Git.
- [ ] Jira/IdP/CI integrations have owners and recovery notes.

### Disaster Recovery

- [ ] RPO/RTO approved by business owners.
- [ ] Runbooks exist for deleted branch/repository/force-push/corruption/outage.
- [ ] Atlassian Support contact path and 7-day window documented.
- [ ] Periodic sandbox restore tests scheduled.
- [ ] Restore timings and completeness measured.
- [ ] Rules defined for selecting authoritative primary.
- [ ] Procedures ready to update developer remotes.
- [ ] Incident communications and post-incident reviews established.
- [ ] Coverage gaps explicitly documented.

## 31. Official References

Sources below apply to **Bitbucket Cloud** and Git. Some Atlassian KBs on authentication still display legacy app-password examples; when implementing, use SSH or current API tokens/Git Credential Manager.

- [Backup Bitbucket Cloud Git repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/)
- [Does Bitbucket Cloud back up my repositories? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/does-bitbucket-cloud-backup-my-repositories/)
- [Reinstating deleted Bitbucket repositories from a local copy — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/reinstating-deleted-bitbucket-repositories-from-a-local-copy/)
- [How to duplicate a Bitbucket Cloud repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-duplicate-a-bitbucket-cloud-repository/)
- [Work with Bitbucket Smart Mirroring — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/work-with-bitbucket-smart-mirroring/)
- [Use Smart Mirroring for Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-mirroring-for-bitbucket-cloud/)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Current limitations for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Moving Git Large Files to Git LFS in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/)
- [Git clone documentation — Git SCM](https://git-scm.com/docs/git-clone)
- [Git push documentation — Git SCM](https://git-scm.com/docs/git-push)
- [Git remote documentation — Git SCM](https://git-scm.com/docs/git-remote)
- [Clone a Git repository — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Set up and use repository access keys — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-repository-access-keys/)
- [Bitbucket Cloud API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Bitbucket Cloud REST API — Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Bitbucket Cloud Migration Assistant — What gets migrated](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)

**Takeaway:** `git clone --mirror` creates a bare Git copy containing advertised history and refs; it **does not automatically back up LFS binaries, PR metadata, permissions, webhooks, Pipelines settings, or deployment secrets**. Bitbucket Smart Mirroring speeds up clones/pulls and syncs with Cloud primary, making it not a point-in-time backup. Atlassian maintains hourly snapshots with 7-day retention and Support can assist recovering core repository content within that window, yet does not guarantee metadata recovery. Safe systems need **versioned, immutable/offsite snapshots, LFS + metadata coverage, clear RPO/RTO, and restore drills**. Notably, `git push --mirror` can force-update and delete destination refs; use it only after careful verification on approved destinations.
