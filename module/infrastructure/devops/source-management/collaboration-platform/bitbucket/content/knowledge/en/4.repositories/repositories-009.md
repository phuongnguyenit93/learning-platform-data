# Inventorying data and dependencies before deleting a repository in Bitbucket Cloud

> **Chapter:** Repositories  
> **Module:** `COLLABORATION_BITBUCKET` — collaborative development on Bitbucket with workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security.  
> **Scope:** Inventorying, verifying, and making a decision **before deleting a Bitbucket Cloud repository**. This lesson does not require performing a deletion on a live repository.

Deleting a repository affects far more than a directory tree of source files. Beyond commits, branches, and tags, a repository can be tied to pull requests (PRs), review history, Git LFS files, Pipelines, webhooks, secrets, documentation, deployment systems, and other repositories. A repository that no longer receives new commits **is not necessarily unused**: another service's pipeline might still clone it, or an audit team may still need proof of who approved a PR.

Therefore, the question before deleting is not merely "has the code been moved?" but "**is there unrecoverable data, who still depends on it, how long must it be retained, and what evidence confirms deletion is safe?**"

## 1. Learning objectives

After completing this lesson, you can:

1. Classify assets stored in Git, data hosted by Bitbucket Cloud, and external dependencies outside the repository.
2. Inventory branches, tags, commits, Git LFS, submodules, and documentation prior to deletion.
3. Locate PRs, review comments, unresolved tasks, pipelines, webhooks, runners, deployments, and security configs that must be archived or migrated separately.
4. Build a **dependency register** documenting which people or systems still use the repository and how dependency removal is verified.
5. Create Git backups, cross-check data, and rehearse recovery without touching production repositories.
6. Make an evidence-based **GO / NO-GO** decision aligned with owners and organizational retention policies.

**Practice prerequisites:** Read access to a test Bitbucket Cloud repository; Git installed locally if running command examples. Settings/metadata pages may require Admin or equivalent permissions. Deletion permission is not required to study this lesson.

## 2. Understanding the scope and risks of deletion

In Bitbucket Cloud, a repository is a Git repository belonging to a **project** inside a **workspace**. Confirm exact identifiers before deleting:

```text
Workspace:   commerce-team
Project:     PAYMENTS
Repository:  payment-api
Git URL:     git@bitbucket.org:commerce-team/payment-api.git
Web URL:     https://bitbucket.org/commerce-team/payment-api
Default:     main
```

This is a **hypothetical example**. The project key is not required in the clone URL; copy the URL directly from the target repository.

Treat repository deletion as an action carrying **risk of unrecoverable data loss**. Do not rely on assuming a "recycle bin", Undo button, or unconditional recovery support exists. Recoverability, retention windows, and vendor support must be verified against current policies and terms. Without a verified backup or while dependencies remain, **deletion prerequisites are not met**.

### 2.1. Three asset categories to evaluate separately

| Category | Examples | Why easily overlooked |
| --- | --- | --- |
| **Git data** | Files, commits, branches, tags, refs | Can be backed up via Git, but backups omit hosting metadata |
| **Bitbucket data** | PRs, reviewers, approvals, comments, Pipelines logs, deployments, repository variables, webhooks, permissions | Mostly stored outside Git objects; `git clone` does not capture them |
| **External dependencies** | External CI, deployment apps, Git modules, docs, dashboards, secrets managers, webhook receivers, users | Live in other systems and are invisible when simply browsing Source |

A `git clone --mirror` command captures Git refs the server permits fetching, **but does not** preserve PR comments, issue trackers, tokens, build artifacts, webhooks, Git LFS object payloads, or repository policies. Inventorying must look beyond Git.

## 3. Ownership, identifiers, and decision scope

Before collecting technical artifacts, establish **who is accountable** and what scope the repository serves.

| Inventory field | Example | How to verify |
| --- | --- | --- |
| Workspace ID | `commerce-team` | URL and selected workspace |
| Project name/key | `Payment Services` / `PAYMENTS` | Project in Bitbucket |
| Repo name/slug | `payment-api` | Repository page and Clone URL |
| Visibility status | `Private` | Repository settings |
| Default branch | `main` | Repository settings or `git ls-remote --symref` |
| Application owner | Payment team | Team directory / service catalog |
| Repo administrators | Maintainers group | Repository/project permissions |
| Services currently using it | Payment API production, QA | Service catalog, CI, runtime environments |
| Proposed deletion reason | Service replaced | Documented replacement/migration decision |
| Data retention policy | Per internal retention window | Data owner, legal/security where applicable |
| Target date | Post-transition window | Approved change plan |

**Key distinction:** repository Admin permission allows performing administrative actions, **but does not replace** the system owner's decision regarding retention, compliance, or dependent services. An inventory requires both the business/technical owner and an authorized operator.

If the owner or purpose of the repository cannot be identified, mark it **NO-GO** and locate an accountable owner first.

## 4. Inventorying Git data: code, commits, branches, and tags

### 4.1. Inspecting via the Bitbucket UI

On the repository being inventoried, open in turn:

1. **Source:** verify the active branch, directory tree, and files such as `README.md`, `.gitmodules`, `.gitattributes`, and `bitbucket-pipelines.yml`.
2. **Branches:** locate `main`, `develop`, `release/*`, `hotfix/*`, and unmerged feature branches.
3. **Commits:** check the latest commits on key branches, commit messages, and SHAs.
4. **Tags:** locate release tags or tags still referenced by deployment systems.
5. **Pull requests:** cross-check branches tied to open PRs; an existing branch does not mean its PR is done.

**Do not merely count branches.** A `v1.2.3` tag might be a production rollback marker; a `release/1.2` branch might still be needed for maintenance; a commit reachable only via a special ref might be required for audit retention.

### 4.2. Reading remote Git refs

Assume the repository URL:

```bash
# Example URL: substitute the Clone URL of the repository being inventoried.
git ls-remote --symref git@bitbucket.org:commerce-team/payment-api.git HEAD

# List branches and the commits they point to.
git ls-remote --heads git@bitbucket.org:commerce-team/payment-api.git

# List tags.
git ls-remote --tags git@bitbucket.org:commerce-team/payment-api.git
```

These commands are **read-only**. They retrieve ref names and hashes while you still have access. For annotated tags, `--tags` output may include extra `^{}` lines showing the target commit; do not count each line as a separate tag.

To make the inventory verifiable, record at minimum:

| Ref | Recorded SHA | Meaning | Safe to drop? |
| --- | --- | --- | --- |
| `refs/heads/main` | `<SHA_MAIN>` | Default branch | Not yet, needs backup |
| `refs/heads/release/1.8` | `<SHA_RELEASE>` | Maintenance branch | Pending owner confirmation |
| `refs/tags/v1.8.0` | `<SHA_TAG>` | Release milestone | Must retain for traceability |
| `refs/heads/feature/new-tax` | `<SHA_FEATURE>` | Branch with open PR | Cannot delete yet |

`<SHA_...>` placeholders must be filled from actual inventory output; never fill in guessed values.

### 4.3. Backing up Git using mirror and Git bundle

Execute on a machine/account with **read** access to the repository. Choose an organization-approved backup location; the example below illustrates creating a copy.

```bash
# Create a local mirror including Git refs the source permits fetching.
git clone --mirror git@bitbucket.org:commerce-team/payment-api.git payment-api.git

# Verify integrity of downloaded Git objects.
git -C payment-api.git fsck --full

# Package Git history/refs into a single bundle file for retention per policy.
git -C payment-api.git bundle create ../payment-api.bundle --all

# Verify the bundle is readable from the mirror repository.
git -C payment-api.git bundle verify ../payment-api.bundle
```

**Limitations and notes:**

- A mirror clone is a **bare** repository, unlike a working clone with a checked-out file tree.
- `--mirror` collects refs advertised/fetchable by the server; it does not promise hidden refs or hosting platform data.
- `git fsck` verifies downloaded objects **but does not confirm** every desired branch/tag was fetched; compare against the ref list from the previous step.
- A Git bundle contains Git objects and refs, **not** Git LFS objects, PR comments, Pipeline logs, or secrets.
- A bundle may contain proprietary code or historical secrets. Protect read permissions, encryption/storage, and retention duration per policy; never push bundles to public storage.
- Never run `git push --mirror` to another repository as a "verification" step, because a mirror push can overwrite or delete refs at the target.

**Recovery verification:** use the backup to clone into a separate test directory, inspect commits/tags, and open key files. A bundle file sitting on disk does not by itself prove recoverability.

## 5. Inventorying data outside standard Git

This category carries the highest risk of loss if you only save a Git mirror.

### 5.1. Git LFS: pointers are not file contents

**Git Large File Storage (LFS)** stores **pointers** in Git and large file payloads in LFS storage. Once a repository is deleted, if the LFS server is no longer accessible, pointers inside a backup cannot reconstruct original files.

Inspect `.gitattributes` and the LFS file list. Using a dedicated working clone:

```bash
git clone git@bitbucket.org:commerce-team/payment-api.git payment-api-lfs-check
cd payment-api-lfs-check

git lfs version
git lfs ls-files --all

# Fetch LFS objects still reachable via source refs.
git lfs fetch --all origin
```

If LFS is used, **back up the LFS object payloads**, not just the Git tree. Confirm recoverability by retrieving actual files in a test clone/destination. Do not convert regular Git files to LFS or rewrite history during inventorying.

Paired Git and LFS backups must have a mechanism confirming they belong to the **same inventory snapshot**.

### 5.2. Submodules and dependent repositories

Open `.gitmodules` if present:

```ini
[submodule "shared-config"]
    path = shared-config
    url = git@bitbucket.org:commerce-team/shared-config.git
```

A submodule holds a **commit reference to another repository**. If `payment-api` is a child repository of another project, deleting it can break `git submodule update --init --recursive` in the parent repo.

Inventory in both directions:

- **What does this repository depend on?** Read `.gitmodules`, package manifests, base images, and scripts calling other services.
- **Who depends on this repository?** Search for its URL in `.gitmodules`, pipelines, deployment scripts, service catalogs, and documentation of other projects.

Do not conclude "no submodules" simply because this repository lacks `.gitmodules`: **other** repositories may be referencing it.

### 5.3. Wiki, issue tracker, downloads, and attachments

Depending on enabled/used features and current permissions, a repository may contain:

- **Wiki:** documentation pages, edit history, or content stored separately. Do not assume standard Git backups include wiki content.
- **Issue tracker:** issues, comments, statuses, links, and attachments, if the repository uses that feature.
- **Downloads / release artifacts:** directly uploaded files, builds, archives, and release assets.
- **Repository description and metadata:** doc links, language, visibility settings, integration links.

For each item, determine **whether it exists**, **who needs the data**, **supported export/archival methods**, and **how completeness is verified**. These features can vary across Bitbucket Cloud versions; if an item is absent from the UI, do not automatically assume the repository never used it.

## 6. Inventorying pull requests, reviews, and decision trails

PRs in Bitbucket contain platform data, not just Git commits:

| PR data | Inventory question | Handling option |
| --- | --- | --- |
| **Open** PRs | Are code reviews or features still in progress? | Merge, decline, or transfer work per owner's decision |
| **Merged** PRs | Must approval history, comments, and approvals be retained? | Export or archive evidence per policy |
| **Declined** PRs | Why were they declined; do they hold key technical decisions? | Retain if required for audit or documentation |
| Review comments and tasks | Are there unresolved tasks or discussions to keep? | Record status and responsible owner |
| PR-related builds/merge checks | Is CI and merge-rule compliance evidence required? | Archive logs/snapshots/exports appropriately |
| Related commits/branches | Are they in the Git backup and reachable refs? | Cross-check hashes, branch names, and tags |

**Recommended workflow:**

1. Open **Pull requests** on the repository; filter **Open**, then inspect **Merged** and **Declined** across the required retention period.
2. Record PR count, open PRs, and PRs with reviewers, tasks, or pending decisions.
3. For critical PRs, save the URL, PR number, title, author, source/destination, status, timestamps, approvals, and key review content.
4. If exporting via the Bitbucket Cloud REST API, handle **pagination**, permissions, and attachments; mark "fully exported" only after reconciling counts.
5. Choose an archival location compliant with personal data and trade secret policies.

Do not assume recreating branches/commits in a new repository restores old PR comments or approvals. When audit trails must be kept, implement a separate metadata archival plan.

## 7. Inventorying Pipelines, runners, deployments, and security configs

A repository may have stopped receiving code changes yet still serve as a **build source** for active automated jobs. Before deleting, inspect both configurations stored in Git and configurations living inside Bitbucket Cloud.

### 7.1. Bitbucket Pipelines

| Object | Typical location to check | What to record |
| --- | --- | --- |
| `bitbucket-pipelines.yml` | **Source** on relevant branches | Steps, triggers, images, scripts, caches, artifacts |
| Pipeline run history | **Pipelines** | Critical builds, statuses, logs needing retention |
| Scheduled or manual pipelines | Pipelines and repo settings | Who triggers them, cadence, still-active jobs |
| Repository variables | Repository settings → Pipelines | **Variable names**, scopes, value management source |
| Deployment variables | Repository settings → Pipelines / Deployments | Environments and environment-specific variables |
| Workspace variables | Workspace settings → Pipelines | Shared variables affecting multiple repositories |
| Runners | Pipelines settings at repo/workspace level | Which runners still process jobs, owners, dependent workflows |
| Deployments / environments | **Deployments** | Environments, release history, deployment permissions |

Example in Git:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Test
        script:
          - npm ci
          - npm test
```

`bitbucket-pipelines.yml` is captured in a Git backup if committed; **run history, logs, secured variables, and runner configurations do not automatically appear in a Git mirror**.

### 7.2. Secrets, keys, tokens, and items to revoke

Check especially:

- **Repository variables** marked as secured and deployment credentials.
- **Repository access tokens**, SSH access/deploy keys, and service account permissions.
- **Webhook secrets** and tokens used by external systems to call the Bitbucket API.
- Credentials in external CI, secrets managers, or runners referencing the old repository URL.

For secured secrets, the system may **hide values after saving**. Therefore, the manifest should record only names, purposes, managing system, owner, and **rotation/revocation** plan—never attempt to "export passwords" or store values in Markdown/CSV files.

Deleting a repository **does not guarantee** every copied token/key in external systems is revoked. After cutover, owners of each external system must deactivate obsolete credentials.

### 7.3. Webhooks and integrations

In **Repository settings → Webhooks** (if permitted), record:

- Name/receiver URL, event types (push, PR, etc.), enabled/disabled state.
- Target system, endpoint owner, environment, and payload dependencies.
- How to verify the webhook receiver still functions after migrating the repository.
- Webhook signing secrets: **record only where managed and the rotation plan**, never the secret itself.

If a webhook triggers release workflows, dropped events can leave a system running without automated updates. Run a live test on the replacement repository rather than merely checking that the endpoint URL responds.

## 8. Inventorying dependencies outside Bitbucket

You cannot uncover all dependencies by searching only inside the repository. Contact owners of related systems and survey both **outbound calls** and **inbound consumers**.

```text
       Systems still using the repository
  ┌──────────────────┬────────────────────────┐
  │ Jenkins / CI     │ Kubernetes/GitOps      │
  │ Submodules       │ IaC / Terraform        │
  │ Package builds   │ Docs / dashboards      │
  │ Deployment jobs  │ Security scanners      │
  └──────────────────┴────────────────────────┘
                  │ URL / SSH / API
                  ▼
       Bitbucket: commerce-team/payment-api
                  │
                  ▼
        Pipelines, webhooks, artifacts
                  │
                  ▼
       Registries, environments, consumers
```

### 8.1. Where to search for traces

- **External CI/CD:** Jenkins, Bamboo, GitHub Actions, GitLab CI, Argo CD, Flux, internal build systems, and scheduled jobs.
- **Dependency manifests:** `.gitmodules`, `go.mod`, `package.json`, lockfiles, Gradle/Maven configs, Terraform module `source`, Helm charts, Docker build contexts.
- **GitOps and infrastructure:** Kubernetes manifests, Terraform plans, container builds, image automation, or jobs cloning the old Git URL.
- **Security and quality:** scanners, code quality tools, dependency bots, SBOMs, vulnerability workflows, and integration accounts.
- **Services and documentation:** READMEs in other repos, wikis, Jira, tickets, dashboards, runbooks, onboarding docs, and badges pointing to Bitbucket.
- **Users:** local clones of developers, support teams, release owners, and automation running under service accounts.

**Search intentionally:** search by workspace slug, repo slug, HTTPS/SSH URLs, package names, and service names. URLs may appear with or without `.git`, in SSH form, or under alternate namespaces; searching a single `https://...` string will miss many references.

### 8.2. Dependency matrix and handling plan

| Consumer | How it depends | Impact | Owner | Plan | Passing evidence |
| --- | --- | --- | --- | --- | --- |
| Jenkins `payment-release` | Git checkout repository | High | CI team | Switch Git remote or retire job | New job runs cleanly |
| `checkout-web` | Git submodule `payment-api` | High | Frontend team | Point submodule to new source | Recursive clone succeeds |
| Argo CD application | Tracks `main` branch | Critical | SRE | Update Git source | Sync and health checks pass |
| Jira project | PR/commit links in tickets | Medium | Product team | Archive audit trail if needed | Replacement link or archive exists |
| Release dashboard | Reads build status API | Medium | Platform team | Update integration | Dashboard updates |
| Onboarding wiki | Clone instruction links | Low | Engineering enablement | Fix links | No broken links remain |

Every row needs an **accountable owner** and **evidence**, not merely a "notified" status. For instance, changing a URL in Jenkins without running a test checkout/build means the dependency is not yet resolved.

### 8.3. Less visible dependencies

Some systems run only on weekly or monthly schedules. Checking logs for a single day and concluding the repo is unused easily misses backup jobs, month-end release jobs, or compliance reports.

Align your observation window with the **longest known usage cycle** and consult owners of critical systems. When evidence is lacking, record **UNKNOWN** rather than marking "no dependencies".

## 9. Backup evidence and recovery plan

A trustworthy backup must simultaneously prove three things:

1. **Correct scope:** includes all asset types identified for retention.
2. **Integrity:** no missing refs, commits, LFS objects, or critical metadata.
3. **Usability:** designated personnel can read/restore the data in a test environment per policy.

### 9.1. Backup classification by content

| Asset | Suggested storage method | Verification check |
| --- | --- | --- |
| Git branches, tags, commits | Mirror clone and bundle in managed backup storage | Match SHAs, `git fsck`, test clone |
| Git LFS files | Back up LFS objects separately via suitable mechanism | Download and open real LFS files |
| PRs and reviews | API/report export or controlled archive | Counts/statuses/key items match |
| Wiki/issues/downloads | Export according to used features | Files, comments, attachments are readable |
| CI configs and logs | Git configs, archive needed logs/artifacts separately | Corresponding docs/logs are retrievable |
| Variables/secrets | List of names/scopes and re-provisioning plan | New target runs using vault-managed secrets |
| Permissions, branch policies, hooks | Manifest, valid export, or config docs | Owner sign-off and permission test |
| External links | Dependency register and test results | No critical system uses old Git URL |

**Do not use screenshots as the sole backup for structured data**, unless retention policy explicitly requires only visual evidence. For example, a PR with hundreds of comments requires a verifiable data export rather than a screenshot of the Overview page.

### 9.2. Defining "verified recoverable"

Minimum Git recovery test:

1. Store the bundle/mirror in a controlled backup area.
2. Create an isolated test directory and clone from the backup; do not push to production repositories.
3. Verify `git log`, tags, branches, and key SHAs against the manifest.
4. If LFS is present, download or restore actual files and open them.
5. Verify successors can access PR evidence, documentation, and assets they are responsible for retaining.
6. Record test timestamp, tester, outcome, limitations, and evidence paths.

Creating a backup without testing restoration satisfies only **part** of archival requirements.

## 10. Pre-deletion decision workflow

Apply the following gated process:

```mermaid
flowchart TD
    A[Repository deletion proposed] --> B[Owner and scope confirmed]
    B --> C[Inventory Git and Bitbucket data]
    C --> D[Inventory external dependencies]
    D --> E{Unresolved dependencies or retained data remain?}
    E -->|Yes or unclear| F[NO-GO: assign remediation and re-check]
    F --> C
    E -->|No| G[Back up and test recovery]
    G --> H{Evidence complete and passing?}
    H -->|No| F
    H -->|Yes| I[Owner review and approval]
    I --> J{Meets policy criteria?}
    J -->|No| F
    J -->|Yes| K[GO: schedule controlled change]
```

### Phase 1 — Initiation and scope freeze

- Confirm repo URL, workspace, project, owner, deletion reason, and data retention period.
- List people able to push commits/merges or alter configurations.
- Establish cutover times to **stop writes to the old repository** before finalizing the backup, preventing new commits, PRs, or artifacts outside the inventory.

### Phase 2 — Inventory and assignment

- Cross-check Git refs, Git LFS, submodules, PRs, and platform metadata.
- Identify related Pipelines, runners, webhooks, deploy environments, and credentials.
- Build a dependency register with owners, impact, due dates, and verification tests.
- Place any item without an identified owner or verification onto the deletion-blocker list.

### Phase 3 — Archival and dependency migration

- Back up Git and non-Git data per retention schedule.
- Migrate Git URLs, CI/deploy, webhooks, docs, and permissions to the replacement target.
- Verify the end-to-end flow from **checkout → build → review → release** if that matches the team's workflow.
- Resolve open PRs; complete or archive decisions per approved plan.

### Phase 4 — Final verification and decision gate

- Freeze changes, capture the **final backup**, and reconcile the final manifest.
- Run the recovery test, collect owner sign-offs, and document passing evidence.
- Confirm no high-impact unresolved dependencies or overlooked retention obligations remain.
- Only then schedule the deletion by an authorized operator under the team's change process.

### Phase 5 — Post-deletion monitoring (once approved)

- Monitor dashboards, CI, deployments, webhook receivers, and error logs for old Git URLs.
- Revoke obsolete tokens/credentials across **all related systems**; do not assume deletion automatically revokes every credential copy.
- Update the service catalog and docs; archive records alongside backup locations for the required retention window.

**Safety rule:** Never delete a real repo just to "see if it can be restored". Rehearse backup and recovery on an isolated test repository.

## 11. Applicable inventory templates

### 11.1. Repository manifest

Below is a **hypothetical** record illustrating the structure. Any item lacking evidence must remain `UNKNOWN` or `PENDING`; never fill in `DONE` by guesswork.

```yaml
repository:
  workspace: commerce-team
  project: PAYMENTS
  slug: payment-api
  git_url: git@bitbucket.org:commerce-team/payment-api.git
  visibility: private
  default_branch: main
  technical_owner: payment-team
  deletion_reason: migrated-to-new-service

git_inventory:
  branches_verified: PENDING
  tags_verified: PENDING
  mirror_backup_verified: PENDING
  lfs_checked: UNKNOWN
  submodules_checked: PENDING

hosting_inventory:
  open_pull_requests: UNKNOWN
  review_history_retention: PENDING
  pipeline_logs_retention: PENDING
  webhooks_checked: PENDING
  tokens_and_secrets_plan: PENDING

external_dependencies:
  ci_and_deploy: PENDING
  git_submodule_consumers: PENDING
  documentation_and_integrations: PENDING

decision:
  owner_signoff: PENDING
  restore_test: PENDING
  go_no_go: NO_GO
```

The YAML above is a **learning template**, not lesson metadata, and must not be used to automate repository deletion.

### 11.2. Pre-approval checklist

- [ ] Confirmed workspace, project, repository slug, visibility, and owner.
- [ ] Documented deletion reason and data retention decision.
- [ ] Reconciled branches, tags, commits, and default branch.
- [ ] Evaluated Git LFS, submodules, wiki, issues, downloads, and attachments (if any).
- [ ] Inventoried open/closed PRs, approvals, comments, and tasks to retain.
- [ ] Recorded Pipelines, deployment logs, runners, webhooks, secrets, and access keys/tokens.
- [ ] Searched external systems still using the repository or old URLs.
- [ ] Every major dependency has an owner and evidence of migration/decommissioning.
- [ ] Git, LFS, and required metadata backups stored per policy.
- [ ] Recovery tested and essential refs/files verified.
- [ ] Any remaining limitations explicitly approved by the owner.
- [ ] **GO** decision recorded before performing deletion.

## 12. Hands-on scenario: repository has stopped receiving commits but cannot be deleted yet

The Payment team plans to delete `commerce-team/payment-api` because code moved to `payment-service-v2`. Initial observations:

```text
Repo: payment-api
Last commit on main: 9 months ago
Open PRs: 0
Release tags: v1.6, v1.7, v1.8
Git LFS: contains experimental model config files
Pipelines: no new runs in 2 months
Jenkins: payment-release still clones the old URL
Terraform module: an infrastructure repo still uses the old Git URL
```

**Analysis:**

1. Zero open PRs and old commits **do not prove** the repo is no longer used.
2. Jenkins is a direct dependency; the Git URL/job must be migrated and test-run.
3. The Terraform module may still be referenced during infrastructure runs; its owner must confirm a replacement source and test plans/applies per workflow.
4. Tags `v1.6`–`v1.8` may be needed for traceability or rollback; back them up and reconcile SHAs.
5. A Git mirror does not store LFS object contents; back up LFS separately and test recovery.
6. Check PR/review history and audit retention obligations before deletion.

**Current decision: `NO-GO`.** Switch to `GO` only once dependencies are resolved and tested, required data is backed up and successfully test-restored, and the owner approves.

### Exercises

**Exercise A — Read-only observation**

On a test repository you have permission to read, create a log recording: repo URL, default branch, three key branches/tags (if present), presence/absence of `.gitattributes` and `.gitmodules`, open PRs, most recent Pipeline, and which Settings menus you have permission to view. Mark any inaccessible item `UNKNOWN`.

**Exercise B — Proposing a dependency resolution plan**

Based on the Payment scenario above, build a dependency register for Jenkins, Terraform, LFS, and release tags. Each row must list owner, deletion risk, migration/archival method, and **how completion is proven**. Do not propose deletion based solely on months of commit inactivity.

**Exercise C — Git backup rehearsal**

Use a **small test repository** you can clone. Run `git ls-remote`, `git clone --mirror`, `git fsck --full`, `git bundle create`, and `git bundle verify`; then clone from the bundle in a test directory. Record the SHA of one branch/tag before and after to prove backup fidelity. Do not delete the repository after the exercise.

### Self-assessment questions

1. Why is `git clone --mirror` insufficient to preserve all Bitbucket data?
2. Can a repo with no commits for a year be deleted immediately? What additional evidence is required?
3. Can real LFS files be preserved simply by backing up pointers in Git?
4. Which type of dependency can be discovered in `.gitmodules`? Which must be searched in other repos?
5. Why check scheduled jobs over a long cycle instead of inspecting just one day of activity?
6. Before switching from `NO-GO` to `GO`, what types of confirmations are needed?
7. Why should secured variables or tokens never be written into an inventory manifest?

**Passing criteria:** You distinguish Git assets from Bitbucket data, build an owner-assigned dependency list, know how to verify Git/LFS backups, and approve deletion only with complete archival, recovery, and sign-off evidence.

## 13. References

- [Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/)
- [Clone a Git repository — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Use Git LFS with Bitbucket — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Variables and secrets — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Manage webhooks — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Bitbucket Cloud REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/)
- [Git clone — Git documentation](https://git-scm.com/docs/git-clone)
- [Git bundle — Git documentation](https://git-scm.com/docs/git-bundle)
- [Git ls-remote — Git documentation](https://git-scm.com/docs/git-ls-remote)

*Product deletion workflows, recoverability, and retention windows may change. For production repositories, consult current Bitbucket Cloud documentation and internal retention policies before proceeding.*
