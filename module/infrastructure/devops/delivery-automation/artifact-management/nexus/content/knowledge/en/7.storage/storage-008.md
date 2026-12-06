# Checking Constraints When Changing or Moving a Blob Store in Nexus Repository

## 1. Why Does Changing a Blob Store Require a Dedicated Procedure?

In **Sonatype Nexus Repository**, a blob store holds artifact binary data and part of the accompanying metadata; repositories reference a blob store to access content. When managing Maven, npm, Docker, or Raw repositories, operators frequently need to add capacity, separate releases from snapshots, swap disks, or move data from filesystems to object storage services.

These changes are not equivalent to editing an ordinary configuration field. Pointing a repository at an empty blob store while old data sits elsewhere can cause artifacts to return HTTP 404 or read errors. Manually copying or deleting files inside blob directories can **desynchronize metadata/database from binary data**. A single blob store can also serve multiple repositories, meaning one mistake can break Maven builds, npm installs, and Docker pulls simultaneously.

**Lesson objectives:**

1. Distinguish **moving one repository to another blob store**, **relocating an entire blob store**, **adjusting a blob store group**, and **migrating an entire Nexus instance**.
2. Verify prerequisites covering **version, edition/license, database, repository type, blob store type, capacity, and infrastructure permissions** before acting.
3. Identify Nexus-supported tasks and tasks that must not run concurrently.
4. Prepare backups/rollbacks, monitor copying progress, and verify artifact integrity after migration.
5. Know when to halt changes to use a specialized workflow or contact support.

**Scope:** This is a planning and prerequisite-verification guide for **Nexus Repository 3**, not an instruction to move live data on a production server without review. Available features depend on release, database type, edition (Community/Pro/Enterprise), self-hosted/Cloud hosting, and organizational policy.

## 2. Understanding the Repository – Blob Store – Database Relationship

```mermaid
flowchart TD
    CI["Maven / npm / Docker client"] --> G["Repository group (read path)"]
    G --> H["Hosted repository"]
    G --> P["Proxy repository"]
    H --> BS1["blob-store-a (file)"]
    P --> BS1
    H -. "metadata / mapping" .-> DB["Nexus database"]
    P -. "metadata / mapping" .-> DB
    BS2["blob-store-b (file / object)"] --- N["Intended migration target"]
    N -. "supported migration task" .-> BS1
```

A repository can use **a specific blob store or a blob store group** where supported by version/edition. Multiple repositories can share one blob store. A blob store group is a storage-management entity: it is not synonymous with a **group repository**, which aggregates hosted/proxy repositories to serve clients.

| Component | Role | Consequence When Migrating |
|---|---|---|
| **Repository** | Defines format, type, URL, permissions, and selected storage | When moving *one repo*, all content referenced by that repo must be preserved |
| **Asset/component** | Logical packages and files seen by clients | Must re-download exact versions and verify checksums/digests |
| **Blob store** | Stores content blobs and related metadata | May be shared across repos; physical files must not be renamed/deleted manually |
| **Database** | Manages configuration and metadata relationships | On restore, must be consistent with the blob data timestamp |
| **Blob store group** | Selects member stores for writes per fill policy | Removing a member requires a migration mechanism, not simply detaching storage |
| **Group repository** | Combines read results across multiple repos | Moving a group repo does not automatically move member data |

When storing artifacts, Nexus generates internal blob names/storage paths that do not match download URLs like `/repository/maven-releases/com/acme/app/1.0/app-1.0.jar`. **Never use `cp`, `mv`, `rsync --delete`, or bucket tools to alter live Nexus blobs** as an ad-hoc "repository move." Those tools only belong inside **Sonatype-documented full blob store relocation workflows**, with consistency guarantees and matching configuration updates.

References: [Storage Guide](https://help.sonatype.com/en/storage-guide.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html).

## 3. Identify Exactly What You Intend to Change

The first question is not "which copy command do I run?"—it is **what unit is being moved**:

| Operational Request | Change Type | Mechanism to Evaluate |
|---|---|---|
| "Move only `maven-releases` off `default`, leaving other repos untouched" | **Move one repository's contents** | `Admin - Change repository blob store` if edition/release/database qualify |
| "Move an entire file blob store from a nearly full disk to a larger disk" | **Relocate an entire blob store** | Blob store group and `Admin - Remove a member from a blob store group`, or supported relocation guidance |
| "A blob store group has three members; need to retire one disk" | **Remove a member from a blob store group** | `Admin - Remove a member from a blob store group` to drain data before detaching |
| "Move Nexus to a new server, preserving all repos and config" | **Migrate the instance** | Procedures covering application, data directory, database, blob stores, and related config |
| "Move terabytes from file volumes to S3/Azure/GCS" | **Change storage backend type** | Edition features/tasks or cloud vendor migration per dedicated guidance |
| "Change warning quota" | **Adjust storage monitoring policy** | Update blob store soft quota per release capabilities |
| "Only send new writes to an empty disk" | **Adjust write placement strategy** | Blob store group and fill policy where supported; existing content stays put |

**Two fundamentally different operations:**

- **Change repository blob store:** moves blobs associated with a single repository from source to target and updates which storage that repository uses.
- **Move/relocate blob store:** moves the full dataset and location configuration of a blob store, potentially serving multiple repositories at once.

Renaming directories, filesystem paths, or buckets outside Nexus without following the proper procedure can break every dependent repository.

## 4. Mandatory Constraint Matrix to Check Before Clicking Run

### 4.1. Edition, Nexus Version, and Database

The **`Admin - Change repository blob store`** task is a **licensed entitlement** capability from Sonatype. Do not assume it exists in every Community Edition release. Per Sonatype feature documentation, notable support milestones include:

| Condition | Constraint or Change Published by Sonatype | Operational Takeaway |
|---|---|---|
| **Edition/license** | Single-repository move task requires a licensed entitlement | Verify license and confirm the task actually appears |
| **Database** | Task supports **H2 and PostgreSQL**; dropped for OrientDB starting NXRM3 3.45.0 | Identify database first; do not follow task instructions on OrientDB |
| **3.45–3.58.0** | Docs note the task was disabled across this range | Do not assume a missing button is a permissions issue |
| **Proxy repository** | Supported in the task starting in **3.61.0** | Older versions need compatible workarounds |
| **Group repository** | Supported starting in **3.65.0**, **requires PostgreSQL** | Task moves only the group's own metadata assets, not member contents |
| **Blob store group as source/target** | Change repository blob store cannot select a repo using a **group blob store**, nor can target be a group blob store | Use blob store group management workflows instead |
| **Releases with known bugs** | Versions **3.96.0–3.96.2** had a bug where the task could delete blobs still referenced by other repositories; fixed in **3.96.3** | Check release notes/advisories; do not run the task on affected builds |

These milestones reflect **historical support**, not a guarantee that future versions behave identically. Read release notes for your exact running build and patch up to a fixed release before touching production data. Current Sonatype guidance also warns that much older releases carried data-loss risks and recommends upgrading before using the task.

Sources: [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html), [Nexus Repository 3.96.0–3.96.6 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html).

### 4.2. Blob Store Type and Infrastructure Constraints

Before creating the target, assess by storage type:

| Check Item | File/Blob Volume | NFS or Shared Storage | Object Storage (S3/Azure/GCS) |
|---|---|---|---|
| Access | Nexus service user has read/write directory rights | Stable mounts on all relevant nodes; supported NFS config | IAM/role, bucket/container, region, endpoint, API permissions |
| Performance | IOPS, throughput, latency, disk space | Latency, network throughput, shared mount availability | Latency, request rate, bandwidth, PUT/GET/transfer costs |
| Consistency | Never edit live blobs outside Nexus | Avoid nodes seeing divergent mounts/permissions | Follow object-store-specific and matching migration procedures |
| Backup/restore | Snapshots or consistent backups | Restorability of both mounts and database | Provider versioning/snapshots/backups paired with database |
| Migrating from another backend | Version-matched task or relocation workflow | High-availability/shared-storage tasks/guides | Consider native cloud vendor tools for large datasets |

Sonatype requires the blob store filesystem path to be accessible by the OS account running Nexus; for NFS, documentation supports **NFS v4 or newer** only. For HA, nodes must access shared storage per supported architecture. Object blob stores are recommended when Nexus runs inside the same cloud environment, as connecting from on-premises over the internet introduces performance and reliability issues.

**Soft quota is not a hard limit.** It warns when thresholds cross, without guaranteeing safe write stops. Before moving data, verify real filesystem capacity or object storage quotas rather than relying solely on UI soft quota numbers. UI blob store health indicators may not reflect newly occurring failures until restart, so pair UI checks with direct infrastructure checks.

Sources: [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Storage Planning](https://help.sonatype.com/en/storage-planning.html).

## 5. Preflight: Gather Evidence Before Making Changes

### 5.1. Build a Current-State Inventory

Before any write action, prepare a minimum record:

| Item | What to Record | Why It Matters |
|---|---|---|
| Nexus | Edition/license, exact release, self-hosted/Cloud, node count | Governs available features and procedures |
| Database | PostgreSQL, H2, or legacy OrientDB | Compatibility with tasks and backups |
| Source blob store | Name, type, path/bucket, size, blob count, health, quota | Identifies exact source and volume to move |
| Destination blob store | Name, type, path/bucket, free resources, write permissions, health | Confirms target is ready and suitable |
| Dependent repositories | Name, format, type, current blob store, group memberships | Reveals indirect client impact |
| Blob store groups | Group name, member list, fill policy | Prevents selecting unsupported targets or removing wrong members |
| Scheduled tasks | Compact, reconcile, cleanup, remove-member, prior move tasks | Prevents conflicting tasks |
| Consumers | Maven/npm/Docker pipelines, endpoints, service accounts, traffic levels | Plans smoke tests and downtime monitoring |
| Backups | Timestamp, location, retention, restore test evidence | Determines recoverability if data breaks |
| Rollback | Owner, acceptable data loss, recovery method | Prevents improvising if a task fails |

Example inventory:

```text
Nexus           : 3.x.y, self-hosted, license = (verified)
DB              : PostgreSQL
Repository      : maven-releases (hosted, maven2)
Source          : default (file, /nexus-data/blobs/default)
Destination     : release-ssd (file, /data/ssd/nexus-blobs)
Other consumers : npm-hosted, docker-hosted remain on default
Expected change : move only maven-releases blob store
Rollback        : via task / tested consistent backup restore
```

### 5.2. Read-Only Checks in UI and API

In the UI, inspect **Blob Stores**, **Repositories**, and **Tasks** per your version's menus. In Nexus One UI, these typically sit under `Settings → Blob Stores` and `Settings → Tasks`; Classic UI layouts differ.

The Nexus 3 REST API provides GET endpoints to inventory blob store and repository names. Read-only examples:

```bash
NEXUS_BASE="https://nexus.example.com"

# Credentials passed via CI secrets/environment variables.
# Example assumes NEXUS_USER and NEXUS_TOKEN are already set.
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_BASE/service/rest/v1/blobstores"

curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

These are **instance API endpoints**, not `/repository/...` content URLs. The generic repositories endpoint may return summary info only and list only repositories the account has browse permission for. To check `storage.blobStoreName`, query the repository endpoint by **format and type** or `/service/rest/v1/repositorySettings` where your release and permissions allow:

```http
GET /service/rest/v1/repositories/maven/hosted/maven-releases
GET /service/rest/v1/repositorySettings
```

Format path segments are API parameters (e.g., Maven 2 is typically `maven` in detail endpoints), so consult your release's Swagger docs before automating. Never assume generic GETs list full settings or all blob stores if permissions are limited. Never place passwords/tokens in example commands, committed scripts, or shared logs.

Sources: [Repositories API](https://help.sonatype.com/en/repositories-api.html), [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).

### 5.3. Estimating Space, Time, and Cost

Moving data does not immediately free source space. During copying, **both source and destination** may need to coexist simultaneously; beyond live artifacts, allow for temporary data, indexes, and soft-deleted blobs.

A simple estimate:

```text
Destination usable free space
  >= expected live bytes to move
   + new growth during execution window
   + reserve for metadata/tasks and real variance

Total temporary footprint
  ≈ data held at source
   + copies appearing at destination
   + room for backups and other tasks
```

Do not treat this formula as a capacity guarantee: blob counts, storage bandwidth, database performance, backlogs, and policies affect outcomes. Measure actual transfer speeds and CI/CD peak windows. Pilot moving a small repository on the same backend types before scheduling large repositories.

In Sonatype's benchmark data, identical dataset sizes showed significant variation across file→file, file→S3, and S3→S3; test figures are **not SLAs** for your environment. [Source: Change Repository Blob Store Task Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html).

### 5.4. Restorable Backups, Not Mere File Copies

**Change acceptance requirement:** possess a backup created using a method supported for your current version/database, and have **tested restoring it** in a test environment.

- Backups must capture **database and blob stores consistent at the same point in time**; if copying blobs while repositories continue receiving writes, use a snapshot/backup method guaranteeing consistency.
- Record repository configs, blob stores, required realms/roles, external infrastructure configs (reverse proxy, DNS, credentials), and application version.
- Verify reading a sample Maven JAR/POM, npm package, Docker manifest/layer, and Raw asset post-restore.
- Do not delete source backups before migration results are confirmed and retention rules are satisfied.
- For multi-node infrastructures, plan cluster-wide consistent backup/restore rather than mechanically applying single-host file copy scripts.

Avoid "stop Nexus, copy individual blobs, and edit arbitrary metadata tables" outside Sonatype-supported procedures. Internal SQL/recovery procedures depend on database and release, and misapplication can destroy recoverability.

## 6. Choosing the Procedure by Scope of Change

```mermaid
flowchart TD
    A["Storage change request"] --> B{"Move one repository<br/>or entire blob store?"}
    B -->|"One repository"| C{"License/task available?<br/>DB and release supported?"}
    C -->|"Yes"| D{"Is source/target a<br/>group blob store?"}
    D -->|"No"| E["Use Admin - Change repository blob store"]
    D -->|"Yes"| F["Use blob store group workflow / alternative"]
    C -->|"No"| F
    B -->|"Entire blob store"| G{"Blob store in a group?"}
    G -->|"Yes"| H["Check Admin - Remove a member<br/>from a blob store group"]
    G -->|"No"| I["Check relocate / promote-to-group<br/>or backend migration docs"]
    B -->|"Entire instance"| J["Migrate app + DB + data dir<br/>+ blob stores consistently"]
    E --> K["Backup, monitor task, verify, rollback"]
    F --> K
    H --> K
    I --> K
    J --> K
```

In the flowchart, every branch must still satisfy specific permission, source/target, capacity, and storage method rules. If a mandatory condition fails, conclude **do not execute via that branch**; select a supported alternative after checking documentation for your release.

### 6.1. Changing Storage for Only One Repository

When separating `maven-releases` from `default` while keeping `npm-hosted` and `docker-hosted` on `default`, the appropriate branch is usually the **`Admin - Change repository blob store`** task.

For this task, specifically verify:

1. Your Nexus license permits running the task.
2. The database is **PostgreSQL/H2**, not OrientDB.
3. Repository format/type is supported by your release (proxy from 3.61.0; group repo from 3.65.0 with PostgreSQL).
4. The repository is **not using a group blob store**, and the target is **not a group blob store**.
5. Both source and target are online, accessible, and have sufficient space.
6. Conflicting tasks are paused or rescheduled out of the way.
7. Your Nexus build does not carry a published severe defect for this task.

Once started, Nexus switches new writes to the target and batch-copies old content; by design, artifacts remain accessible during the move. However, "zero-downtime by design" **never excuses skipping monitoring, testing, or data protection**, especially under continuous CI load.

### 6.2. Moving an Entire Shared Blob Store

If `maven-releases`, `npm-hosted`, and `docker-hosted` all share `default` and the goal is relocating the **entire** blob store, manage it at the blob store level. Per Sonatype documentation, one workflow is:

1. Back up the source blob store and related data consistently.
2. Create a **new blob store** with the desired target path/storage.
3. **Promote the source blob store into a blob store group** if edition and version allow; promotion has no direct undo.
4. Choose the **`Write to First`** fill policy and add the new blob store as a member in the documented order.
5. Run **`Admin - Remove a member from a blob store group`** to migrate data from the old member to remaining members.
6. Only once the task completes and tests pass should you consider reclaiming old storage.

This is a **blob store group-level migration** mechanism, distinct from **Change repository blob store**. These steps do not apply if your version/edition lacks blob store groups or the storage backend is incompatible with the procedure. Because promoting to a group is difficult to reverse structurally, rehearse in staging and record a recovery plan first.

Source: [Blob Stores – Move a Blob Store](https://help.sonatype.com/en/blob-stores.html).

### 6.3. Migrating an Entire Instance or Changing Backend Type

When moving servers, Sonatype distinguishes the **application directory**, **data directory**, **database**, and **blob storage**. File blob stores using relative paths under the data directory may carry over when copying the data directory per procedure; blob stores using **absolute paths** outside the data directory must be inventoried separately along with new permissions. With PostgreSQL, use native backup/restore and update database connection settings for the destination.

**Changing the filesystem path** of an existing blob store does not mean editing a text box and moving directories arbitrarily. General Blob Stores docs state paths cannot be edited directly after creation and point toward new stores/tasks. Specialized guides—such as **Migrating to Shared Blob Storage** for Nexus Pro HA—describe conditional path changes when the destination is empty and the instance is placed in read-only mode. Those procedures carry **specific prerequisites**; use them only when your real architecture and release match the guide.

When moving massive datasets to object storage, Sonatype documents using **native cloud vendor migration tools** plus a final sync while writes are paused. That workflow can require remapping storage configurations post-copy; this step is sensitive, depends on backend/database, and must follow official guidance for your exact Nexus build rather than guesswork SQL edits.

Sources: [Moving a Nexus Repository 3 Instance](https://support.sonatype.com/hc/en-us/articles/360010352014-Moving-a-Nexus-Repository-3-Instance-to-a-New-Location), [Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html), [Blob Stores – Migrate Blobs to Cloud](https://help.sonatype.com/en/blob-stores.html).

## 7. Procedure for Running the Change Repository Blob Store Task

This section applies to **an environment that has passed every check in Sections 4–5**; rehearse on staging first. These are UI operational steps, not automated production scripts.

### 7.1. Preparation Phase

Before creating the task:

- Confirm **exact repository name**, source blob store, target blob store, and that no move task is already mid-flight.
- Check **destination free space/writability** via both infrastructure monitoring and Nexus.
- Capture repository configs, group repository mappings using it, blob store details, and backup/restore readiness.
- Save a **sample artifact suite** to test Maven, npm, Docker, or Raw with known checksums/digests.
- Temporarily suspend conflicting schedules, especially `Admin - Compact blob store`, `Repair - Reconcile component database from blob store`, and `Admin - Remove a member from a blob store group`.
- If you want to reclaim soft-deleted space prior to moving, consider completing a **source compact first** in a separate window with backups and per cleanup policy.

**Do not disable all cleanup/maintenance tasks system-wide indefinitely.** Document schedules, owners, and restoration times for each task so maintenance does not silently remain off after migration.

### 7.2. Creating and Running the Task on the Right Target

In current UIs, typical steps are:

1. Open `Settings → Tasks` (Nexus One UI) or `Settings → System → Tasks` (Classic UI).
2. Select **Create Task → Admin - Change repository blob store**.
3. Give the task a clear name, such as `move-maven-releases-to-release-ssd`.
4. Select the exact **Repository to Move** (e.g., `maven-releases`).
5. Select the exact **Target/Destination Blob Store** (e.g., `release-ssd`). The target must not be a group blob store.
6. Set schedule to **Manual** or **Once**; this is a **one-time** operation, never recurring daily/hourly.
7. Save and run the task within an approved operational change window.

Before clicking Run, have the operator **re-read the repository name and destination blob store** in the form against the change ticket. If a task was created with mistakes, never launch it hoping to fix it mid-run.

### 7.3. Behavior While Running

Sonatype describes the runtime behavior:

```mermaid
sequenceDiagram
    participant C as CI / Client
    participant R as Repository
    participant S as Source blob store
    participant T as Target blob store
    Note over R,T: Task starts, switches repository write target
    C->>R: Publish new component
    R->>T: Write new blob
    Note over S,T: Batch copy old data
    S-->>T: Controlled transfer of old blobs
    C->>R: Download old component
    R-->>C: Return content per active mapping
    Note over R,T: Task finishes, verify integrity
```

- **New** content writes directly to the destination blob store.
- **Existing** content copies over in batches and remains accessible by design.
- After the task starts, the **Destination blob store** field in task settings may display **blank**; this is documented behavior to prevent chaining onto a third target. Do not interpret a blank field as losing the destination.
- Tasks can be stopped and resumed per supported behavior; avoid changing the destination while running.
- While active, **delete/promote** actions on source/destination blob stores are locked to protect data integrity.
- Task logs may emit occasional `WARN` entries during copying; **read context and overall outcome**, rather than judging success solely by presence or absence of WARNs.

In production, monitor client request success rates, artifact read errors, blob counts, and task status concurrently. If bad checksums or waves of new `404` errors appear, treat it as a data incident.

### 7.4. Avoiding Conflicting Tasks

Sonatype lists tasks that conflict with **Change repository blob store**:

| Task | Why Overlapping Schedules Must Be Avoided |
|---|---|
| `Admin - Compact blob store` | Reclaims soft-deleted blobs while the move is touching the same data |
| `Repair - Reconcile component database from blob store` | Scans/reconciles metadata and blobs mid-transfer |
| `Admin - Remove a member from a blob store group` | Simultaneously alters blob placement and group membership |

Running conflicting tasks concurrently can cause at least one task to fail or block. Inventory existing scheduled tasks beforehand, pause overlapping ones within scope, and **restore maintenance schedules once migration is verified**.

Sources: [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html), [Tasks](https://help.sonatype.com/en/tasks.html).

## 8. Monitoring, Acceptance, and Decommissioning the Source

### 8.1. Monitoring During Execution

| Metric Group | What to Monitor | Warning Signs to Investigate |
|---|---|---|
| Task | Status, elapsed time, progress/logs | Task failed, stopped unexpectedly, repeated copy errors |
| Source blob store | Readability, space, storage errors | Source becomes unreadable before copy finishes |
| Destination blob store | Free space, read/write latency, quotas, OS/IAM permissions | Out of space, permission denied, timeouts, or throttling |
| Database | Latency, query errors, saturation | Metadata mapping errors or abnormal slowdowns |
| Nexus application | CPU, heap, thread pools, HTTP status | Spikes in 5xx, 404, or new write failures |
| Consumer CI/CD | Resolve/install/push/pull across dependent repos and groups | Widespread build failures or checksum/digest mismatches |

**Never treat a single metric like "destination space grew" as proof of completion.** Task status, API/UI checks, and sample artifact downloads must all agree. Also watch other repositories sharing the source blob store to catch unintended side effects.

### 8.2. Pre- and Post-Migration Content Verification

Prepare samples including:

- **Maven hosted:** JAR and POM of an older release, snapshots (if any), and version metadata; resolve via repository/group.
- **npm hosted:** internal package at a published version; run `npm view` and `npm pack/install` from the Nexus endpoint.
- **Docker hosted:** known image tag and **digest**; run `docker pull`, compare manifest digest, authenticate, and push a dedicated test image per policy.
- **Raw hosted:** file with known SHA-256 checksum; GET and compare against reference.
- **Proxy repo:** one cached dependency and one uncached upstream dependency to test both cache reads and new cache writes.

Example Raw asset check through the repository URL (using environment-supplied read credentials):

```bash
ASSET_URL="https://nexus.example.com/repository/raw-internal/lab/hello.bin"

curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --output /tmp/hello-after-move.bin \
  --write-out 'http=%{http_code}\n' \
  "$ASSET_URL"

sha256sum /tmp/hello-after-move.bin
```

Record the SHA-256 hash **before moving** for comparison; never fabricate expected hashes. On Linux with source files, use `sha256sum` or `cmp`; for Docker, prefer digests. Add an HTTP upload/publish test of **a new version** into hosted to verify writes at the target, then read it back. If policy forbids redeploy, never reuse old release coordinates.

### 8.3. Change Closure Criteria

Accept the migration only when:

1. Task status/logs show completion with zero unresolved migration errors.
2. The repository now points to the intended destination blob store.
3. Representative artifacts download with matching checksums/digests; CI/CD pipelines via group repos succeed.
4. Fresh hosted uploads succeed and read back cleanly.
5. Sibling repositories sharing the source blob store remain healthy.
6. No conflicting migration/repair tasks remain half-done; maintenance schedules are restored cleanly.
7. Backups and recovery plans remain valid; storage monitoring covers the new source/target paths.

**Do not delete the source blob store merely because it "looks smaller."** Delete or detach it only once zero repositories or blob store groups reference it, all tasks are done, and full readability from target storage is proven. Sonatype blocks deleting a blob store still referenced by a repository or blob store group.

## 9. When the Task Fails: Stop, Assess, and Roll Back

### 9.1. Signals Requiring an Immediate Halt

- Task is marked Failed and logs show unresolved copy/mapping errors.
- Destination runs out of space, bucket becomes unreachable, or writes are denied.
- Previously downloadable artifacts now return 404/5xx, fail checksums, or Docker manifests/layers fail to read.
- Database or source storage disconnects mid-migration.
- You discover the wrong repository or destination was selected while the task is incomplete.

Capture status and logs before making further changes. Never launch a new task to a **third blob store** to "bypass" a failed in-progress task.

### 9.2. Reversing via Task or Restoring Backups

Sonatype documents two controlled ways to return to source for **Change repository blob store**:

1. **Stop the task first**, edit the task configuration so the destination points back to the **original source blob store**, and run the task in reverse.
2. Or create a **new task** pointing content back to the original source, per documented task state/conditions.

**If the task has failed:** documentation stresses the only valid rollback target is the **original source blob store**; never pick a third store. For severe data errors, execute a **consistent database + blob stores backup restore** per runbook, especially if reverse-task rollback fails or checksums are already corrupted.

Rollback never means editing a single `blobStoreName` field in JSON configuration. When content has been partially copied, flipping a reference leaves part of the artifacts unreachable. Recovery must align both metadata mappings and blobs into a compatible state.

### 9.3. Improvisations You Must Never Attempt

- Deleting physical files in source/target to free space before the task finishes.
- Manually renaming blob stores in the database, copying only `content` folders, or editing blob `.properties` files.
- Running Compact/Reconcile/Remove Member concurrently with migration to "hurry" completion.
- Pointing destination to a third store after task failure, which the task mechanism does not support.
- Revoking source storage access as soon as the repository shows the target name.
- Running restores or object-store deletions without locking writes and securing matching backups.

Sources: [Change Repository Blob Store – Rolling Back Changes](https://help.sonatype.com/en/change-repository-blob-store.html), [Storage Guide](https://help.sonatype.com/en/storage-guide.html).

## 10. Scenario Exercises: One Blob Store, Multiple Decisions

### 10.1. Scenario A: Isolating Maven Releases onto SSD

**Current state:** `default` is a file blob store serving three repositories:

```text
default (file, HDD)
├── maven-releases  (hosted)
├── npm-hosted      (hosted)
└── docker-hosted   (hosted)

release-ssd (file, SSD, new, empty)
```

**Requirement:** Only `maven-releases` needs faster reads; other repositories stay on HDD.

**Analysis:**

- The unit of migration is a **repository**, fitting Change repository blob store if license/release/DB qualify.
- Verify capacity, SSD filesystem permissions, and a consistent backup.
- Because the source is shared, save npm and Docker samples to prove the other two repos lose zero artifacts.
- Run the task with the exact repo name and target `release-ssd`, isolating compact/reconcile schedules.
- Afterward, re-download Maven JAR/POMs, deploy a test version, verify SHA-256, and test npm/Docker on source.

If using Nexus Community Edition without the task, **never edit `blobStoreName` and copy files manually**. Evaluate another storage layout supported by your edition/version or a controlled migration plan.

### 10.2. Scenario B: Expanding an Entire File Blob Store

**Current state:** all repositories share one blob store on a nearly full volume.

**Requirement:** Move all blobs onto a larger volume without reconfiguring repositories one by one.

**Analysis:**

- The unit of migration is the **entire blob store**, not a single repo.
- If your edition supports blob store groups, consider creating a new store and using promote-to-group + remove-member tasks per docs. Note that promotion cannot be directly undone.
- If group features are unavailable, follow a release/architecture-appropriate relocation runbook, typically controlling writes, data paths, and backups.
- Do not merely raise soft quota: that threshold only alerts and adds no physical disk.

### 10.3. Scenario C: Moving a Group Repository

**Current state:** `maven-public` is a group repository containing `maven-releases` and `maven-central`.

**Request:** "Move `maven-public` to another blob store to relocate both Maven releases and Maven Central."

**Analysis:** This misstates the target. Per Sonatype, running the task on a **group repository** moves only the **group's direct metadata assets**; it **does not move member repository data**. To move `maven-releases` and `maven-central`, evaluate each repository individually, checking task eligibility and true storage locations. Also remember group repo moves require PostgreSQL; do not confuse with a **group blob store**.

### 10.4. Scenario D: Moving from File to S3 on an On-Premises Instance

**Current state:** Nexus runs in a data center, storing Docker images on local file volumes.

**Request:** "Use S3 because server disks are filling up."

**Analysis:** First check **whether Nexus sits in the same cloud environment as the object store**, plus network latency, backend support, and edition limits. Sonatype warns against using cloud object blob stores for on-premises production Nexus due to performance and reliability issues. Evaluate expanding appropriate file/shared storage first, or migrating the entire workload to the cloud with backups and throughput benchmarks. For terabyte-scale moves, look at native vendor migration tooling rather than assuming per-repository tasks will run quickly.

### 10.5. Scenario E: Task Missing from the List

**Current state:** an admin reads "Admin - Change repository blob store" documentation but cannot find the task.

**Investigation:** Check license, database type, Nexus release, and UI. The task may be absent due to entitlements; older builds disabled it, OrientDB is unsupported, and proxy/group support starts at different milestones than hosted. Never write a Groovy script to mutate the database manually as a substitute for a hidden task.

## 11. Troubleshooting and Constraint Reference Table

| Symptom | Possible Explanation | Appropriate Check |
|---|---|---|
| Change repository blob store task missing | License, version, or DB unsupported | Check entitlements, release notes, DB, and repository type |
| Source/target missing from dropdown | Using a group blob store or failing task prerequisites | Check blob store type and current storage assignment |
| Cannot create/delete blob store | Store still referenced by repo/group or locked by an active task | Check references and task status before acting |
| Destination reports out of space | Estimate ignored parallel copies, metadata, or growth | Check real capacity and storage monitoring |
| Permission errors on file store | Service account cannot read/write or mount is unstable | Check OS permissions/mounts on all relevant nodes |
| 403/timeout with S3 | Wrong IAM/bucket policy/region, network, or throttling | Inspect cloud storage and logs; avoid overly broad permissions |
| Task runs slowly | High blob count, latency/IOPS, DB, or bandwidth limits | Compare against benchmarks and real metrics; avoid rigid time guesses |
| Some assets 404 mid-move | Storage/metadata mapping error, permissions, or task fault | Check checksums, logs, and halt per runbook on data loss |
| Group repo still serves old member storage | Group repo task does not move member repositories | Check each member's storage and plan individual moves |
| Cannot delete source post-task | Still referenced by repo/group, task incomplete, or cleanup pending | Verify all references; never delete physically |
| Source usage does not drop right away | Copying unfinished, soft deletes/retention, and compaction | Check task state, cleanup, and backend lifecycle |
| Need rollback after task failure | Only original source may be selected per task rules | Stop task and follow reverse/consistent restore plan |

**Security note:** blob data can contain proprietary artifacts and internal secrets. When making copies, enforce organizational encryption, access controls, storage placement, and retention policies. Never leave private repository backups/snapshots in a public bucket.

## 12. Acceptance Checklist for Change Requests

Use this checklist for every storage change ticket:

### Pre-Change

- [ ] Defined scope: single repository, entire blob store, group member, or whole instance.
- [ ] Recorded Nexus version, edition/license, database, self-hosted/Cloud, and node count.
- [ ] Checked release notes to exclude known task bugs, especially affected builds 3.96.0–3.96.2.
- [ ] Verified task eligibility: hosted/proxy/group repo, group blob store rules, source/target constraints.
- [ ] Listed all directly and indirectly impacted repositories and consumers.
- [ ] Verified source/target health, OS/IAM permissions, actual free space, quotas, and latency.
- [ ] Secured a consistent database + blob stores backup and tested restoring it.
- [ ] Recorded sample artifacts and checksums/digests before the change.
- [ ] Scheduled around Compact/Reconcile/Remove Member to avoid overlap.
- [ ] Documented rollback plan and assigned owner.

### During Change

- [ ] Execute only the Sonatype-supported task with the exact repository and destination blob store.
- [ ] Monitor task status/logs, storage, and database/Nexus performance.
- [ ] Test downloading an older artifact mid-run; watch critical CI/CD builds.
- [ ] Never redirect target to a third store, and never copy/delete blob files manually.
- [ ] If the task fails or artifacts misbehave, halt per runbook and preserve logs/evidence.

### Post-Change

- [ ] Task completed and repository/blob store config matches the target state.
- [ ] Downloaded both old and new artifacts and verified matching checksums/digests.
- [ ] Passed Maven/npm/Docker or Raw smoke tests for active formats.
- [ ] Sibling repositories on the source store remain accessible.
- [ ] Restored scheduled maintenance tasks per plan.
- [ ] Updated monitoring/backups/retention for the new paths/backends.
- [ ] Consider deleting the source only after full reconciliation, zero references, and a safe retention buffer.

## 13. Self-Check Questions

**1.** One blob store serves 10 repositories. Only one hosted repo needs to move to an SSD volume. Which unit of change should you prioritize?

**Hint:** Choose *repository* and verify Change repository blob store prerequisites; test the remaining sibling repositories on the shared source.

**2.** Nexus Repository runs on PostgreSQL with a Pro-supported edition, yet the target repository currently references a *group blob store*. Can you use Change repository blob store to move it straight to another group blob store?

**Hint:** Not under current task limits; check blob store group operations or other supported alternatives.

**3.** Why can't running Change repository blob store on a group repository be considered a migration of its Maven hosted/proxy members?

**Hint:** The group repository task only processes the group's own metadata assets, without changing storage for member repositories.

**4.** While the task runs, the Destination blob store field suddenly appears blank. Does that prove the task failed?

**Hint:** No; this is documented task behavior. Inspect task status/logs and verify content instead.

**5.** A task failed after copying part of the data. Should you switch the destination to a third blob store and continue?

**Hint:** No; Sonatype guidance permits only the original source blob store when rolling back a failed task, or executing a consistent data restore.

## 14. Key Takeaways

- **Migration scope dictates the method:** repository, blob store, blob store group, and entire instance are four distinct problems.
- **Database, version, entitlement, and backend decide task availability.** Seeing a task in docs does not guarantee it exists on every instance.
- **Change repository blob store** rejects group blob stores as source/target; proxy/group repository support carries specific conditions and version milestones.
- **Never copy, delete, or edit blob files arbitrarily.** Metadata and binaries must stay consistent for Maven, npm, Docker, and CI/CD to keep working.
- **Restorable backups, checksum/digest tests, and conflict-free task schedules** are mandatory prerequisites before changing storage.
- **Keep both source and target healthy during migration; reclaim source only after full acceptance passes.**

### Sonatype References

1. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — blob store structure, repository relationships, and data rules.
2. [Blob Stores](https://help.sonatype.com/en/blob-stores.html) — storage types, soft quotas, groups, and move blob store workflows.
3. [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html) — prerequisites, task behavior, limits, and rollback.
4. [Nexus Repository 3.96.0–3.96.6 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html) — blob migration bug fixed in 3.96.3.
5. [Change Repository Blob Store Task Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html) — conditional benchmarks.
6. [Storage Planning](https://help.sonatype.com/en/storage-planning.html) — choosing blob store layouts for a system.
7. [Tasks](https://help.sonatype.com/en/tasks.html) — administrative tasks and their functions.
8. [Repositories API](https://help.sonatype.com/en/repositories-api.html) and [API Reference](https://help.sonatype.com/en/api-reference.html) — configuration inventory.
9. [Moving a Nexus Repository 3 Instance to a New Location](https://support.sonatype.com/hc/en-us/articles/360010352014-Moving-a-Nexus-Repository-3-Instance-to-a-New-Location) — full-instance migration.
10. [Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html) — dedicated procedure for HA/Pro deployments.
