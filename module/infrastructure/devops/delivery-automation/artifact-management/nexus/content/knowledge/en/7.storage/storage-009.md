# Never Edit or Delete Blob Files Directly to Manage Artifacts

## Lesson Objectives

Sonatype Nexus Repository manages and distributes artifacts across build, test, and release pipelines. When operating Maven, npm, Docker/OCI, or hosted/proxy/group repositories, administrators routinely handle growing storage usage, stale artifacts, mispublished builds, or storage errors. **Never manually edit, rename, move, or delete files inside a blob store to manage artifacts**: Nexus simultaneously manages binary data, metadata, and the relationships between them.

After completing this lesson, you will be able to:

- Distinguish **component**, **asset**, **blob**, **blob store**, database metadata, and repository caches.
- Explain why deleting a physical file is not equivalent to deleting a valid artifact inside Nexus.
- Choose the right tools: UI, REST API, cleanup policies, scheduled tasks, compact blob store, and backup/restore workflows.
- Recognize special behaviors in Maven, npm, and Docker, especially shared manifests/layers and dependency proxy caches.
- Respond to incidents if someone has tampered directly with a blob store, preventing cascading data loss.
- Write a safe verification checklist for cleanup and capacity management serving CI/CD.

> **Scope:** Nexus Repository 3.x, particularly self-hosted deployments with file blob stores or object storage. Task names and UI details vary by version. Sonatype's official documentation explicitly warns against modifying blob files outside Nexus: [Storage Guide](https://help.sonatype.com/en/storage-guide.html). This lesson covers operational rules and permitted administrative actions; it does not instruct manual edits to internal databases or blob stores.

## 1. What Does a Blob Store Store?

### 1.1. From Logical Package to Physical Content

Developers see an artifact under a human-readable identifier, such as:

- Maven: `com.acme:billing-sdk:2.4.0`, along with JAR, POM, and checksum/metadata files.
- npm: `@acme/ui-kit@1.8.1`, with its tarball and registry metadata.
- Docker: `registry.example.org/payments/api:2.4.0`, tied to manifests, configs, and layers.

Inside Nexus, layers of information are managed separately:

| Concept | Meaning | Example |
|---|---|---|
| **Repository** | Logical repository by format and hosted/proxy/group type | `maven-releases`, `npm-proxy`, `docker-hosted` |
| **Component** | Package or version modeled by Nexus for a format | Maven `billing-sdk:2.4.0` |
| **Asset** | Content or metadata object belonging to a repository/component | `.jar`, `.pom`, npm tarball, Docker manifest/layer |
| **Blob** | Physical data in a blob store managed by Nexus | Binary content and accompanying auxiliary data |
| **Blob store** | Backend holding blobs; filesystem, object storage, or another supported config | `default`, S3 bucket attached to Nexus |
| **Database metadata** | Records describing components/assets, repositories, paths, and blob references | Mapping between assets and real blobs |

In **file blob store** deployments, data normally resides under Nexus's data directory (e.g., `$data-dir/blobs`). With cloud object storage, blobs are objects inside a Nexus-managed bucket/container. **Do not assume artifacts have physical paths matching download URLs**; Nexus organizes content using internal identifiers and layouts that can change across versions.

Sonatype documents obfuscating/renaming stored content to avoid collisions and filesystem limits; blob stores contain both content files and auxiliary metadata. Starting in Nexus 3.83, new blobs may use a date-based layout while older blobs remain in the `vol/chap` layout. Relying on physical names/paths for deletion scripts is therefore even more error-prone. See [Storage Guide](https://help.sonatype.com/en/storage-guide.html) and [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html).

### 1.2. Relationship Between Layers

~~~mermaid
flowchart TD
    Client["Maven / npm / Docker / CI"] --> API["Nexus Repository: REST and registry APIs"]
    API --> Repo["Hosted / Proxy / Group"]
    Repo --> DB["Database: repository, component, asset, references"]
    Repo --> Store["Blob store: binary and blob metadata"]
    DB <-->|Nexus maintains consistency| Store
    Store --> FS["Filesystem or object storage"]
    Admin["Administrator"] -->|UI / API / valid tasks| API
~~~

Conceptually, Nexus maintains consistency between metadata and blobs. Any API-driven publish or delete passes through repository logic; scripts operating directly on directories or blob buckets **bypass that logic layer**.

**One blob store can serve multiple repositories.** Deleting "part of a folder because only repository A needs cleanup" can break repository B. Group repositories also merge multiple read sources; seeing a package through a group does not reveal which blob store holds it.

## 2. Why Must You Never Edit or Delete Blobs by Hand?

### 2.1. Deleting a Physical File Does Not Delete the Nexus Record

Suppose Nexus manages `billing-sdk-2.4.0.jar`:

~~~text
Component: com.acme:billing-sdk:2.4.0
  |
  +-- Asset: billing-sdk-2.4.0.jar
         |
         +-- DB records blob ID and asset info
         |
         +-- Blob store holds actual data
~~~

If an operator deletes the binary directly from the filesystem or bucket:

- Metadata may still display the component/asset in **Browse** or **Search**.
- `mvn dependency:get` or another pipeline's `mvn deploy` may encounter read/download errors; exact HTTP status and logs depend on error, format, proxy settings, and version.
- Capacity stats, blob counts, or data used by repair/cleanup tasks may no longer reflect real relationships immediately.
- Earlier builds passing via Maven/npm/Docker local caches do not prove Nexus still holds the data.
- An internal release can be lost permanently if no backup or source artifact remains for recovery.

**Deleting on the filesystem does not inform the database that a component was removed through proper workflow.** Editing sidecar metadata files next to blobs or "renaming to match" only deepens the inconsistency.

### 2.2. Swapping Binaries Under the Same Name Threatens Integrity and Security

If a script overwrites blob data:

- Actual contents may no longer match checksums, digests, or metadata known to Nexus and clients.
- Maven may report checksum mismatches, npm may fail `integrity` checks, and Docker may reject layers/manifests by digest.
- A tested and approved release silently changes its contents, breaking traceability and rollback.
- SBOM evidence, signatures, and provenance (if present) may become invalid.

Therefore, **never "patch" a JAR, tarball, Docker layer, or `.properties` file inside a blob store**. To ship a fix, build a new version/digest through your pipeline and publish to the proper repository endpoint per organizational overwrite/retention policies.

### 2.3. Consequences by Format

| Format/Data Type | Possible Impact of Manual Blob Deletion | What to Remember |
|---|---|---|
| **Maven hosted** | Missing JAR/POM/checksums; consumers still see metadata but cannot download completely | Keep components/assets synchronized; release by version |
| **Maven proxy** | Inconsistent cache/metadata; re-downloading may not restore all links cleanly | Manage caches and proxies through Nexus |
| **npm hosted/proxy** | Missing tarballs or metadata; `npm ci` fails with integrity/404/5xx errors | Never delete tarballs to "remove a package from UI" |
| **Docker/OCI** | Losing one layer or manifest breaks pulls across multiple tags/digests | Layers and manifests may be shared by many images |
| **Group repository** | Group still routes to a member holding invalid assets | A group is a read endpoint, not a separate blob directory |
| **Cloud blob store** | External object deletion or lifecycle changes drop binaries | Bucket lifecycle/retention must align with Nexus operations |

Never judge whether a blob is "unused" by filename or size. Especially in Docker, manually deleting a layer can break **many images** even when aiming to remove one tag.

### 2.4. Blast Radius

Nexus may run multiple nodes, and multiple repositories can share one blob store. An automated cron deleting inside `blobs`, a prefix-based bucket purge, or an overly short object-storage lifecycle rule can trigger cluster-wide outages. Even backups and HA will not save you if deletions propagate or valid backups have already expired.

## 3. Separate Management Goals from Physical Storage Actions

The right question is **"What outcome do I want?"**, followed by picking the Nexus-supported capability.

| Goal | Proper Handling Through Nexus | Strictly Avoid |
|---|---|---|
| Delete **one mispublished component** | UI Browse/Components or REST API DELETE component with proper permissions | Deleting `.bytes`/`.properties` found on disk |
| Delete many old versions by age/last download | Cleanup policy attached to repository plus cleanup task | Running cron `find` deleting blob files by `mtime` |
| Reclaim space after soft delete | `Admin - Compact blob store` per storage type/version | Deleting `content` folders or objects marked deleted |
| Manage proxy artifacts | Cache/maintenance/invalidate features per Nexus support; check upstream | Deleting cached blobs behind Nexus's back |
| Move a repository to another blob store | Supported Change repository blob store / migration task | Copying/moving selected blobs manually and editing paths |
| Fix inconsistent data | Appropriate backup/restore; supported repair plan with version checks and Sonatype Support as needed | Manually editing DB records or metadata files |
| Manage quotas/capacity | Cleanup, retention, storage planning, expanding backend | Deleting the largest files with filesystem utilities |

**Nothing in this table is an invitation to delete recklessly in production.** Even UI/API deletion removes rollback artifacts if critical versions are deleted by mistake. Align permissions, retention, approvals, and backups before making broad changes.

## 4. Proper Procedure to Delete an Artifact

### 4.1. Identify the Exact Object

To delete a mispublished version, record:

1. **Repository name and format**, e.g., `maven-snapshots`, not merely the read group URL.
2. **Component and version**, e.g., `com.acme:billing-sdk:2.4.0-SNAPSHOT`.
3. **Associated assets**, checksums/digests, and publish timestamp.
4. **Active consumers**, CI/CD jobs, and staging/production environments that may pin the version or digest.
5. **Delete permissions**, approver, and recoverability from backup or source build.

In the UI, navigate to **Browse** or the **Components/Assets** view (layout varies by version), locate the exact component in the hosted repository, and inspect carefully before choosing **Delete**. Deleting a component differs from deleting an entire repository; double-check the selected scope.

### 4.2. Search via API First, Then Delete Under Control

The Nexus REST API provides endpoints to search for components and delete a component by ID. **Read-only search** example:

~~~bash
NEXUS_URL="https://nexus.example.org"
REPOSITORY="maven-snapshots"

# Search component; example omits authentication credentials.
# Supply credentials via your secret management mechanism per system policy.
curl -fsS -G "$NEXUS_URL/service/rest/v1/search" \
  --data-urlencode "repository=$REPOSITORY" \
  --data-urlencode "group=com.acme" \
  --data-urlencode "name=billing-sdk" \
  --data-urlencode "version=2.4.0-SNAPSHOT"
~~~

Inspect the returned **repository, component ID, name, version, format, and asset list**. The Search API paginates via `continuationToken`; if automating over large result sets, drain all pages and verify the complete target list.

Per [Keeping Disk Usage Low](https://help.sonatype.com/en/keeping-disk-usage-low.html), when deleting by criteria not supported by cleanup policies, admins can invoke the REST API:

~~~http
DELETE /service/rest/v1/components/{componentId}
~~~

This is an **endpoint description**, not a pre-armed DELETE command. Before wiring it into real scripts, review the ID list, verify repository privileges, back up, and log every action. Never take a component ID from staging to delete in production; IDs are instance-specific.

Some formats link components/assets, tags/digests, indexes/metadata, and permissions in specialized ways; use the appropriate API/delete operation rather than assuming deleting a single asset always deletes the whole package.

### 4.3. Post-Deletion Checks

After an authorized deletion:

- Verify the component/version is gone from the read path per policy.
- Verify other artifacts—especially releases pinned for CD—still download cleanly.
- Monitor audit/task logs, component/asset count metrics, and repository status.
- Remember that **physical space may not drop right away**: that is the soft-delete phase.
- Run compaction only after checking recoverability and maintenance schedules; compaction can make deleted content unrecoverable directly.

## 5. Planned Data Hygiene with Cleanup Policies

### 5.1. Cleanup by Criteria and Repository

Cleanup policies select components/assets matching Nexus-supported conditions (such as age or time since last download, asset matchers, or format/release type depending on version). Typically configured under **Administration/Settings → Repository → Cleanup Policies**, then **assigned to target repositories**.

Examples:

| Repository | Business Need | Suggested Policy |
|---|---|---|
| `maven-snapshots` | Snapshots need not stay long, though teams may need debugging history | Age-based cleanup, e.g., 21 days, with approval |
| `npm-ci-cache` (if a suitable temp repo) | Rarely used items can be re-fetched upstream | Usage/age policy protecting critical packages |
| `maven-releases` | Production releases needed for rollback | Retention tied to app lifecycle; avoid broad age sweeps |
| `docker-hosted-dev` | Test images spawn many tags | Tag cleanup by policy, followed by orphan manifest/layer cleanup |
| `docker-hosted-prod` | Approved images pinned by digest and audited | Long retention protecting images still consumed at runtime |

Figures such as 21 days are **illustrative organizational policies**, not Nexus defaults. Before attaching policies, review rollback horizons and packages shared across pipelines.

### 5.2. Preview and Scope

Safe rollout workflow:

1. Inventory repositories, component/asset counts, sizes, owners, and rollback horizons.
2. Author narrow cleanup criteria and explain why eligible artifacts can be removed.
3. Use **Preview** (if supported by your version) to inspect candidates; note preview may cap results and data can shift before task execution.
4. Test the policy on a test repository or safe subset; verify Maven/npm/Docker clients.
5. Attach the policy to the exact repository, schedule the task, and monitor logs/metrics.
6. Compact only after agreeing on recovery windows and storage impact.

Never apply one blanket policy across snapshots, releases, production images, and upstream caches when retention needs differ.

### 5.3. Soft Delete Does Not Reclaim Space Immediately

Sonatype documents that cleanup policies **mark items soft-deleted** in metadata. Components may disappear from the UI while blobs still occupy storage. The `Admin - Compact blob store` task physically reclaims eligible blobs. <https://help.sonatype.com/en/cleanup-policies.html>

~~~mermaid
flowchart LR
    Policy["Cleanup policy and repo association"] --> Cleanup["Cleanup task"]
    Cleanup --> Soft["Soft delete: hidden from access, blob still stored"]
    Soft --> Hold{"Passed hold period and safe to compact?"}
    Hold -->|No| Keep["Retain for potential system recovery"]
    Hold -->|Yes| Compact["Admin - Compact blob store"]
    Compact --> Reclaim["Reclaim space per backend"]
~~~

Starting in **Nexus 3.80.0**, the compact task includes a `Blobs Older Than` option to defer hard-deleting soft-deleted blobs by a number of days. Sonatype notes the default is **0 days**; design a hold window fitting your recovery workflow. For Nexus Cloud, Sonatype manages compact schedules directly and underlying object storage may reclaim space on a different timeline.

**Difference between the two steps:**

- **Cleanup:** selects no-longer-needed objects per repository rules and updates Nexus state.
- **Compact:** reclaims blob bytes eligible for deletion, reducing direct recoverability and mutating backend storage.

When object storage uses versioning or lifecycle policies, billed capacity may not drop immediately after compaction; inspect both Nexus metrics **and** actual backend metrics.

## 6. Docker/OCI Requires Ordered Cleanup of Tags, Manifests, and Layers

Docker is not like a standalone JAR. An image has nested layers:

~~~text
Tag: payments/api:2.4.0
    └── Manifest (identified by digest)
          ├── Config
          ├── Layer A
          ├── Layer B
          └── Layer C

Tag: payments/api:2.4.1
    └── Different manifest
          ├── Different config
          ├── Layer A (possibly shared)
          ├── Layer B (possibly shared)
          └── Layer D
~~~

Deleting **Layer A** manually can break both images. Deleting a tag in Nexus can leave layers or manifests still referenced by other images or waiting to be pruned. Docker cleanup must therefore use Nexus-supported tasks and policies.

Per [Cleanup Policies – Docker Cleanup Strategies](https://help.sonatype.com/en/cleanup-policies.html), an operational sequence can include:

1. Clean incomplete uploads with the dedicated Docker task if needed.
2. Run a cleanup policy to soft-delete unwanted **tags/components**.
3. Run **Docker - Delete unused manifests and images** to handle orphaned manifests/layers based on reference links.
4. Run compact blob store per backend and version to reclaim physical space.
5. Verify **retained tags/digests** still pull cleanly and check disk/bucket usage.

**Important note:** Sonatype warns that Docker pulls by **digest** do not carry tag references the way cleanup tasks track active usage. An image deployed solely by digest without a protected tag could be deemed unused by the manifest cleanup task. Inventory running digests, enforce protective tags/retention or supported safeguards, and test in a safe environment before enabling production cleanup.

## 7. Proxy Caches: Do Not Assume "Once Downloaded, Anything Can Be Deleted Safely"

Maven/npm/Docker proxies store upstream artifacts to accelerate builds and reduce Internet dependency. However:

- A cache hit does not prove upstream still hosts the package.
- External registries can delete/alter metadata or impose rate limits.
- If a proxy blob is deleted manually, Nexus can retain records pointing to missing content; subsequent requests are not guaranteed to self-heal completely.
- If your organization enforces supply-chain policies, cached packages remain subject to policy; never treat a cache as automatically "approved."
- One cached package can serve multiple teams via **groups**, so there is no safe "delete per team" filesystem script when repositories share a blob store.

To alter cache behavior, use **invalidate cache**, TTL tuning, cleanup, or format/version maintenance tasks; test with real clients in an appropriate environment. If dependencies must be preserved for offline builds, establish a verified caching and backup strategy; a proxy cache is not inherently an immutable long-term archive.

## 8. When You Need to Free Space Urgently

When storage approaches capacity, operational pressure often tempts teams to "delete a few big files under `blobs`." This is precisely when order must be kept.

### Cause Classification

| Signal | What to Inspect | Appropriate Action |
|---|---|---|
| Many old snapshots | Retention policies, debug/rollback needs | Cleanup by repository and valid age |
| Many dev Docker images | Referenced tags, manifests/layers, incomplete uploads | Docker cleanup chain then compact |
| Many soft-deleted blobs | Compact schedule, `Blobs Older Than` setting | Compact in proper window, verify results |
| Bloated proxy cache | Upstream repos, cache policy, rebuild needs | Appropriate cleanup/invalidation and capacity review |
| Disk reports full while UI usage looks low | Filesystem, inodes, logs, DB, snapshots, or bucket versioning | Compare OS/backend metrics and task logs |
| Multiple blob stores sharing a volume | Repo→store map, quotas, growth | Expand storage or adjust layout via supported tools |
| Nearly filled by backups/snapshots | Backup mechanism, storage snapshots, retention | Trim backups per backup policy; never touch live data |

### Safe Remediation Runbook

1. **Capture state:** capacity, inodes, alerts, which repository/blob store is growing, Nexus version, active tasks.
2. **Throttle growth carefully:** consider pausing non-urgent publish/write CI jobs; notify dependent teams.
3. **Locate consumers:** via Blob Stores UI, backend metrics, and logs; distinguish live blobs, soft-deleted blobs, DB, logs, backups, and caches.
4. **Prioritize business needs:** protect production releases, rollback artifacts, and irreproducible packages.
5. **Use supported policies/tasks:** narrow cleanup, preview, and compact schedule; check version and known issues before running repair/maintenance tasks.
6. **Monitor impact:** save task logs, disk metrics, publish/download errors, and Maven/npm/Docker smoke tests.
7. **Fix root cause long-term:** add capacity, tune retention, split blob stores where justified and supported, and add earlier alerts.

If the repository runs so full that Nexus stops functioning, follow Sonatype's dedicated documentation and vendor support for your exact error. Never try freeing space by deleting random files, editing the database, or moving blob directories while the service runs.

## 9. If Blobs Were Already Edited or Deleted Directly: Incident Response

Suppose after a filesystem maintenance action, CI begins hitting `blob missing`, `checksum mismatch`, or asset download failures. Initial priority is **halting further damage and preserving evidence**, not running repairs or compaction right away.

### 9.1. Halt Impact and Preserve Evidence

1. **Stop the script/lifecycle rule** touching files or objects immediately, revoking its permissions if warranted.
2. If data loss is suspected, **pause uploads/cleanup/compact or sensitive CI jobs** per incident process; prevent churn while assessing. Consider proper read-only/maintenance mode if needed.
3. Record **timestamps**, blob store/bucket, repository, artifact/version/digest, operation type, logs, and blast radius.
4. Preserve existing snapshots/backups and take a consistent approved copy **before** trying repair tools.
5. Notify Platform/SRE, release owners, and Sonatype Support per severity; list affected production/CI consumers.

Never improvise recovery by copying random files into blob paths. If a binary is genuinely gone, "rebuilding indexes" cannot regenerate the original bytes.

### 9.2. Distinguish Three Inconsistency States

| State | Symptom | Recoverability |
|---|---|---|
| **DB has row, binary is lost** | Browse/Search shows asset, yet download fails | Must restore binary from backup or trusted original source; repair may **flag missing binary**, cannot recreate it |
| **Blob exists, DB lacks row** | File/object exists in storage, yet Nexus does not index component | Reconcile/data repair tasks **may** restore metadata if conditions and format allow |
| **Binary exists, blob metadata missing/corrupt** | Metadata sync errors, abnormal display/downloads | Repair **may** recover partial metadata depending on state; inspect plan and reports |

Some soft-deleted cases retain enough data to recover before compaction. After hard deletion, recovery depends on backups, supported object versioning, or original source artifacts. Never treat soft delete as a backup strategy.

### 9.3. Choosing Between Restore and Repair

**Restore:** use a **database and blob store backup from the same point in time**. Sonatype recommends aligning backup schedules on both sides to minimize state drift on recovery. For PostgreSQL, use PostgreSQL-appropriate backup/restore; for H2, use synchronized H2 and blob backups. Rehearse restore in an isolated environment before applying to production wherever possible. See [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) and [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html).

**Repair/reconcile:** Nexus provides tasks to plan checks and detect missing metadata or missing blobs. Starting in **3.84.0**, UI task names changed to:

- `Repair - Data Repair Plan` (formerly `Verify and Repair Data Consistency`).
- `Repair - Execute Data Repair Plan` (formerly `Execute Plan Data Repair`).

These tasks are for **recovery** when database and blob store diverge—**not routine maintenance cron jobs**. With the legacy `vol/chap` layout, recovering blobs also depends on reconciliation logs per Sonatype docs; merely sitting on disk does not guarantee repair will recognize a file.

> **Sonatype-confirmed version warning:** Nexus Repository **3.83.0–3.89.1** contains a bug where certain Verify and Repair / Data Repair Plan operations can mistakenly delete valid assets. Sonatype announced a fix in **3.90.0** and requires upgrading to 3.90.0+ before running those tasks. Verify your exact version, release notes, and Support guidance beforehand. [Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html)

**Safe repair sequence:**

1. Confirm Nexus version and known issues; ensure roll-backable backups/snapshots are complete.
2. Scope to the affected blob store, repository, and time window; avoid running full-instance plans if only one subset was impacted.
3. Generate a **repair plan/dry run** where supported, reviewing proposed actions and missing binary lists.
4. Obtain sign-off from authorized owners or Sonatype Support; execute only in the right environment/scope.
5. Post-repair, run format-appropriate browse/search/metadata rebuild tasks **if documentation requires**.
6. Smoke-test reads/publishes and verify checksums/digests on critical artifacts.
7. Document exactly what was recovered and which binaries remain missing; plan re-publishing/restoration from trusted sources for lost items.

**Never expect index repair to resurrect physically deleted JARs or Docker layers.**

## 10. Backups, Storage Moves, and Infrastructure Access Governance

### 10.1. Backups Must Cover Both Sides

A backup containing only `blobs` may lack repository metadata/configuration. Conversely, backing up only the database restores component catalogs without binaries to serve CI/CD.

~~~mermaid
flowchart TD
    Nexus["Nexus Repository"] --> DB["Database: repository/component/asset metadata"]
    Nexus --> Blobs["Blob store: binary and blob metadata"]
    DB --> Snapshot["Point-in-time consistent backup"]
    Blobs --> Snapshot
    Snapshot --> Restore["Rehearse restore in an isolated environment"]
    Restore --> Check["Verify search, download, upload, checksums, CI"]
~~~

Proper procedures depend on backend and version; never copy a live database under writes with a plain file copy. After backing up, verify **restorability**, not just gigabytes copied.

### 10.2. Blob Store Moves Must Use Nexus Mechanisms

To move from filesystem to object storage or move a repository to another blob store, use **Change Repository Blob Store** or another Sonatype-supported migration path for your edition/backend. Review guidance on task conflicts, downtime/latency, and rollback options.

Tasks such as compact, reconcile, or removing a blob store group member can conflict with moves. Never copy part of a folder to a new backend and manually edit config: Nexus tracks references internally and may keep hitting the old location.

See [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html).

### 10.3. Limiting Admin and Automation Privileges

- Grant only the Nexus service account necessary read/write access to the blob store; CI and developers must **not** have direct filesystem/S3 bucket access.
- Run cleanup automation through Nexus using dedicated roles/privileges with logging; separate admin accounts from publish accounts.
- For object storage, audit bucket lifecycle expiration, versioning, retention, replication, and policies so nothing deletes content before Nexus allows.
- Watch for configuration drift: cron jobs, OS cleanup agents, backup tools, security scanners, or bucket lifecycles can mutate files unexpectedly.
- Audit changes to policies, tasks, blob stores, and component deletions; periodically review `delete`, `edit`, and `admin` repository privileges.

**Never configure "auto-clean old files" based solely on `mtime`**: an old blob file can easily be an active release running in production.

## 11. Real-World Scenarios

### Scenario A — Storage Grows, Admin Considers Direct Deletion

**Context:** Nexus holds Maven hosted releases/snapshots and Docker hosted. Disk is at 8% free. A colleague proposes deleting every file under the blob store modified more than 90 days ago.

**Analysis:** File age says nothing about last download time or rollback needs. One blob store may serve multiple repositories, and direct deletion desynchronizes the database. An old Docker image may still be running in a customer deployment.

**Response:** Measure usage by blob store/repository and agree on retention; clean snapshots and dev Docker tags via policy and compact in order; protect releases, monitor capacity, and expand storage as needed.

### Scenario B — Deleting a Maven Blob to "Force a Re-Download"

**Context:** `maven-public` is a group containing Maven proxy and hosted. A proxied dependency is suspected corrupt; an admin hunts down the binary under `blobs` and deletes it to force an upstream re-fetch.

**Analysis:** Groups do not own simple blob paths; Nexus keeps separate metadata/cache state. Deleting the binary can leave an asset referencing missing content.

**Response:** Check package checksum, upstream source, cache/metadata, and proxy policies; use supported cache invalidation or maintenance, then test with a Maven client using a clean local cache. If already deleted by mistake, follow the incident/restore runbook.

### Scenario C — Docker Pull Fails After Out-of-Band Cleanup

**Context:** A system job purged "unused" objects by prefix/age in a Docker blob store bucket. An old tag still appears, yet `docker pull` fails reporting missing layers.

**Analysis:** Multiple manifests can share layers; direct deletion is blind to Nexus reference links.

**Response:** Halt the lifecycle rule, inventory affected images/digests, restore objects with evidence from backups/versioning, reconcile database and blob store, and run supported repair workflows if needed. Post-recovery, re-pull production images by digest and verify checksums.

### Scenario D — Running Repair on an Affected Version

**Context:** Nexus 3.88 is running; an operator spots metadata inconsistency and plans to run Data Repair Plan in production.

**Analysis:** The 3.83.0–3.89.1 release range carries a known data-loss bug in those tasks.

**Response:** Preserve backups, review the upgrade path, coordinate with Sonatype Support, upgrade to a fixed release (3.90.0+), test the repair plan in a safe environment, and only then consider production. Never rush a "quick one-time repair" on a known-affected build.

## 12. Operations and Acceptance Checklist

| Verification Question | Required Result |
|---|---|
| Which blob stores hold critical repositories? | Repository→blob store map, backend type, owner, and capacity |
| Does any automation touch blob data directly? | Zero cron jobs/scripts/lifecycle rules mutating blobs outside supported paths |
| What permissions do CI and developers have? | Nexus URLs and repo privileges only; zero direct file/bucket delete access |
| Are cleanup policies approved? | Criteria, scope, schedule, preview/tests, and retention verified |
| Is the compact task scheduled properly? | Matches backend/version, keeps appropriate soft-delete window, logged |
| Does Docker cleanup protect rollback tags/digests? | Manifest/layer inventory and post-cleanup pull tests |
| Are database and blob store backed up in sync? | Schedule, evidence, and passing restore drill |
| Were known issues checked before repair? | Version, release notes, backups, and approval verified |
| Were real client checks run post-cleanup? | Maven/npm resolution, Docker pulls, and hosted publish tests pass |
| Who responds to missing blobs? | Clear incident runbook, owner, and Support escalation path |

### Completion Criteria for a Storage Cleanup Cycle

Never declare cleanup successful solely because gigabytes dropped. Confirm:

1. No assets consumed by CI/CD or production were deleted; rollback builds remain downloadable.
2. Cleanup/compact tasks completed normally with verified logs.
3. Space measured in **both Nexus and backend storage**; soft deletes not confused with hard deletes.
4. Read and write paths verified using real accounts.
5. Zero missing-blob errors, checksum/digest mismatches, or HTTP `404/5xx` spikes.
6. Backups continue running and restore meets committed RPO/RTO targets.

## 13. Practical Exercises

### Exercise 1 — Choosing Safe Actions

A Nexus instance hosts `maven-releases`, `maven-snapshots`, `npm-proxy`, `docker-dev`, and `docker-prod`. Disk is at 12% free. CI runs hourly, and production may roll back to Docker builds from three months ago.

Propose:

1. How to gather data showing where storage is consumed most.
2. Which repositories to prioritize for cleanup review vs. protect.
3. The difference between cleanup and compact.
4. Why blob file `mtime` must never drive direct deletion.
5. At least three post-cleanup smoke tests capable of catching repository corruption.

**Hint:** Prioritize snapshots/dev with approved retention; avoid simple age rules on releases and running images; pair cleanup policies with compact; re-measure space and test read/publish/pull.

### Exercise 2 — Investigating a Missing Blob

CI fails downloading `com.acme:billing-sdk:2.4.0` from hosted, though the UI still lists the component. Yesterday a script deleted several files in the blob directory.

Write a runbook answering:

- Why does the UI still display the component while downloads fail?
- Can `Repair - Rebuild repository search` recreate the JAR? Why or why not?
- Which sources can restore the actual binary bytes?
- Which steps must happen before running repair/reconcile or compact?
- If Nexus runs version 3.88, what version warning must be checked?

**Guiding answer:** Metadata remains in the database while the binary is lost. Rebuilding search cannot recreate binaries; synchronized backups or trusted original artifacts are required. Halt harmful actions, preserve data, check version/known issues, plan restoration, and engage Support. Version 3.88 falls inside the known-issue range for Data Repair Plan tasks and must follow Sonatype guidance.

### Exercise 3 — Designing a Docker Cleanup Policy

A team has 300 image tags in Docker hosted dev and 20 image tags in production. Some production deployments pin by **digest** instead of tag.

Diagram the flow from tag cleanup through manifest/layer handling and compaction, and write protective conditions for digests still deployed. Describe how to validate results via `docker pull` for retained tags and digests, storage backend checks, and release inventory cross-checks.

## Official References

- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob stores, repository relationships, and warnings against modifying blob files outside Nexus.
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html): status, capacity, soft quotas, and blob store configuration.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): soft delete, compact, retaining soft-deleted blobs, and Docker strategies.
- [Sonatype — Keeping Disk Usage Low](https://help.sonatype.com/en/keeping-disk-usage-low.html): cleanup and REST API deletion for custom criteria.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): list of maintenance/repair tasks and usage scope.
- [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): metadata/DB/blob mismatches, repair plans, and recovery limits.
- [Sonatype — 3.87.0–3.87.4 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html): known issue in 3.83.0–3.89.1 with Verify and Repair / Data Repair Plan.
- [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): protecting databases, blob stores, and recovery workflows.
- [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): coordinating database and blob snapshots/backups.
- [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html): migrating data via supported task.
