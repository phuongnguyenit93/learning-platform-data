# Scheduling Compaction or Garbage Collection by Blob Store Type

## 1. Why Must Cleanup and Compaction Be Separated?

Sonatype Nexus Repository stores artifacts in blob stores. Repositories hold components and assets; blob stores hold binary content along with internal metadata needed for Nexus to manage and retrieve them. A single blob store can be used by multiple repositories, so garbage collection schedules must account for the impact across all repositories sharing that storage.

When a cleanup policy determines a component is no longer needed, Nexus typically marks the component as **soft-deleted**. This updates state/metadata so the component no longer appears as active content, yet the blob may continue occupying physical storage. The **Admin - Compact blob store** task handles the hard-delete stage on backends where that task applies. For object storage, final deletion also depends on the provider's lifecycle management mechanisms.

Therefore, two operational questions must be answered separately:

1. **When does Nexus identify and mark artifacts as no longer retained?** This is the cleanup policy and format-specific task schedule.
2. **When is physical storage reclaimed?** This is the Compact or backend garbage collection schedule.

Running only the cleanup policy may remove components from the UI without reducing blob store usage. Running only compaction will not decide which valid artifacts to delete; it processes blobs already marked appropriately.

This lesson belongs to the **Retention Policies** chapter in the module on operating Nexus Repository to manage, distribute, and control artifacts across build and release pipelines. Content focuses on scheduling compaction/garbage collection by blob store type, task ordering, maintenance windows, observing outcomes, and avoiding deleting data still in use.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish cleanup policy, soft delete, compact, and hard delete.
2. Identify appropriate tasks for File, AWS S3, Azure, and Docker.
3. Choose run schedules based on backend, capacity, load, and retention periods.
4. Understand the impact of the Blobs Older Than property and S3 changes since Nexus 3.80.
5. Read task logs, blob counts, used size, available space, and soft quotas.
6. Coordinate cleanup, compaction, Docker garbage collection, and other maintenance tasks.
7. Schedule with previews, backups, advisory checks, and rollback plans before production runs.

> **Scope:** Uses Nexus Repository 3 self-hosted as an example. Tasks, UI, and hard-delete behavior depend on version, edition, and backend. Cross-reference documentation for your exact release. Compaction and cleanup can delete data irrecoverably from Nexus; backups and scope verification must be completed before scheduling.

## 2. The Cycle from Cleanup to Reclaiming Storage

~~~mermaid
flowchart TD
    A["Cleanup policy / retention criteria"] --> B["Cleanup service evaluates repository"]
    B --> C["Component is soft-deleted"]
    C --> D["Cleanup unused asset blobs"]
    D --> E{"Blob store backend"}
    E -->|"File-based"| F["Admin - Compact blob store"]
    E -->|"S3"| G["Compact task marks eligible objects; S3 deletion lifecycle"]
    E -->|"Azure"| H["Compact task marks blobs; Azure garbage collection"]
    F --> I["Physical space becomes reusable"]
    G --> I
    H --> I
    J["Docker-specific cleanup"] --> K["Delete incomplete uploads"]
    K --> L["Repository cleanup removes old tags/components"]
    L --> M["Delete unused manifests and images"]
    M --> F
~~~

General flow:

- Cleanup policy selects components matching criteria and soft-deletes them.
- Cleanup unused asset blobs handles orphaned assets no longer needed after components are deleted.
- Compaction or object-store garbage collection performs the final reclamation step.
- Docker has dedicated tasks for temporary uploads, tags, manifests, and layers; they must run in the proper sequence.

Do not use "cleanup finished" to conclude filesystem/bucket capacity has been reclaimed. Check backend metrics and task logs after each stage.

### 2.1. Distinguishing Four Concepts

| Term | What Happens? | Guarantees Immediate Physical Reduction? |
|---|---|---|
| Cleanup policy | Identifies components matching keep/delete criteria | No |
| Soft delete | Marks components/assets inactive; recoverable depending on state and supported process | No |
| Compact | Permanently deletes eligible soft-deleted blobs on applicable backends | Possibly, depending on backend and timing |
| Provider garbage collection/lifecycle | Object storage provider completes deletion or cleans objects/versions/delete markers per policy | Not necessarily immediate |

Soft-deleted artifacts can still occupy storage. Compaction can make deletion irreversible via standard administrative actions. Do not run Compact as an experiment on production data.

## 3. Which Tasks Participate in the Collection Schedule?

Display task names may vary slightly across Nexus UI/API releases, but the main tasks in Sonatype documentation include:

| Task | Role | Operational Characteristics |
|---|---|---|
| Admin - Cleanup repositories using their associated policies | Marks components per cleanup policies | System task auto-created by Nexus; can be rescheduled or run manually |
| Admin - Cleanup unused asset blobs | Marks orphaned assets no longer needed | Nexus creates tasks per format; typically runs periodically around every 30 minutes by default |
| Admin - Compact blob store | Permanently deletes eligible soft-deleted blobs | Create task per blob store to process; schedule depends on backend |
| Docker - Delete incomplete uploads | Cleans incomplete temporary Docker uploads | Docker-specific task |
| Docker - Delete unused manifests and images | Cleans orphaned manifests/images/layers per Docker mechanism | Runs after appropriate cleanup steps |
| Admin - Remove a member from a blob store group | Moves blobs out of a member before removing store from group | Migration task; conflicts with certain maintenance tasks |
| Admin - Change repository blob store | Moves repository to another blob store | Do not run concurrently with related Compact/repair tasks |

Sonatype's Tasks documentation notes the cleanup service is automatically recreated on Nexus startup if deleted and runs on a system schedule by default. Cleanup unused asset blobs is also created when a new repository format is added. Therefore, if pausing for maintenance, disable the task per runbook and verify its state; do not merely delete the task and assume it will stay gone.

## 4. Scheduling by Blob Store Type

Do not set one identical fixed schedule for every backend. Pick timing based on store size, component count, upload/download rates, I/O capacity, object storage request costs, and client impact.

| Backend | Reclamation Stage | Key Tasks | Scheduling Considerations |
|---|---|---|---|
| File-based | Compact hard-deletes soft-deleted blobs | Admin - Compact blob store | Usually run off-peak; monitor I/O, disk latency, and capacity |
| AWS S3 | Compact marks/processes eligible blobs; S3 executes deletion per configured mechanism | Admin - Compact blob store + S3 behavior | From 3.80 uses Blobs Older Than; monitor object count, delete markers/versioning, and costs |
| Azure Blob | Compact requests deletion marking; Azure GC handles hard delete | Admin - Compact blob store + Azure lifecycle/soft-delete behavior | Check Azure soft delete/retention and Azure-side GC lag |
| Docker across backends | Clean temporary uploads, tags/components, manifests/layers; then compact if applicable | Docker cleanup tasks + Admin - Compact blob store | Order matters; protect images referenced by digest |

### 4.1. File-Based Blob Store

With file blob stores, Nexus stores blobs on a filesystem. After components and assets are soft-deleted and the orphaned-blob task completes, Admin - Compact blob store performs hard deletion to return capacity to the filesystem.

Appropriate schedule:
- Run cleanup policies in a dedicated window.
- Wait for cleanup unused asset blobs to process orphaned assets.
- Run Compact during off-peak hours, especially for large stores.
- Monitor disk IOPS, latency, queues, and logs.
- If multiple blob stores exist, consider running per store or in small batches to control I/O.

Compaction can perform heavy filesystem operations; on slow volumes or network filesystems, I/O load can persist. Do not run all large stores simultaneously during peak hours without benchmark data.

### 4.2. AWS S3 Blob Store

Starting with Nexus Repository 3.80.0, S3 cleanup mechanics changed:
- The Admin - Compact blob store task processes eligible blobs.
- The Blobs Older Than property defines how many days to retain soft-deleted blobs before hard deletion is requested.
- The legacy Expiration Days field in S3 blob store configuration was removed; do not use older instructions relying on this field for Nexus 3.80+.

The default Blobs Older Than value in documentation is 0 days. You can set a higher number of days to keep soft-deleted artifacts during a recovery window before physical deletion. Actual values must follow retention/audit policies rather than arbitrarily picking 0 just to see storage drop quickly.

Bucket considerations:
- If S3 Versioning is enabled, delete markers/old versions may continue occupying storage until AWS-side lifecycle/version cleanup processes them.
- Verify bucket lifecycle rules do not conflict with how Nexus manages blobs.
- Do not create custom lifecycle rules deleting Nexus blob prefixes without Sonatype confirmation; external modifications can corrupt metadata references.
- Monitor request costs, object counts, stored bytes, and deletion timing.
- Verify IAM permissions so Nexus can read/write/delete per version requirements.

**Version Difference:** Sonatype notes that before 3.80, the Compact task did not delete components from AWS S3 blob stores in the current manner. Since 3.80.0, S3 uses Blobs Older Than on the Compact task; the legacy Expiration Days field is no longer a replacement mechanism. Upon upgrading, verify Compact tasks were created for existing S3 blob stores and confirm post-upgrade schedules/retention.

### 4.3. Azure Blob Store

With Azure, the Compact task requests the blob store to mark eligible blobs for deletion. Hard deletion is then carried out by Azure-side garbage collection. Timing and recoverability depend on Azure Blob soft delete/versioning and storage account lifecycle configurations.

Before scheduling:
- Check whether Azure soft delete/versioning is enabled or disabled.
- Check Azure retention days.
- Confirm Azure GC/lifecycles do not purge objects earlier than internal recovery windows.
- Monitor marked blob counts and storage account metrics.
- Do not rely on the Nexus UI to demand immediate usage reduction after Compact.

When Nexus issues delete requests while Azure retains soft-deleted copies, storage metrics may drop later. Cross-reference Azure Storage metrics.

### 4.4. Docker Cleanup and Blob Stores

Docker maintains multiple relationships across tags, manifests, and layers. A cleanup policy deleting a tag/component does not mean layers are freed; layers may still be referenced by other tags or manifests.

Sonatype describes the Docker cleanup process in steps:
1. Docker - Delete incomplete uploads: cleans incomplete temporary uploads.
2. Admin - Cleanup repositories using their associated policies: soft-deletes old components/tags per policy.
3. Docker - Delete unused manifests and images: handles unreferenced manifests/images/layers.
4. Admin - Compact blob store or corresponding backend garbage collection to hard-delete eligible blobs.

**Warning:** Docker manifest requests by digest do not contain tag references. The Docker - Delete unused manifests and images task may delete manifests/layers accessed directly by consumers via digest if no tags reference them. If systems deploy by image digest, thoroughly check policies and consumer inventories before running this task.

Do not assume all layers are orphaned simply because one tag was deleted. The same layer may be referenced by many images/manifests.

## 5. Run Windows and Schedule Ordering

A schedule can be split into windows as follows. This is a design example, not a Nexus default schedule:

| Order | Example Time | Task | Purpose |
|---|---:|---|---|
| 1 | 00:30 | Cleanup repositories using their associated policies | Mark expired components |
| 2 | 01:15 | Cleanup unused asset blobs | Mark orphaned assets |
| 3 | 02:00 | Docker-specific cleanup if applicable | Clean uploads/tags/manifests in order |
| 4 | 03:00 | Admin - Compact blob store for File store | Reclaim filesystem space |
| 5 | Afterward | Monitor provider GC for S3/Azure | Confirm physical deletion per backend |

Do not copy the example schedule if:
- The cleanup task is still running when Compact starts.
- The store is large and the preceding task has not completed.
- Active release uploads/deployments are in progress.
- Change repository blob store or Remove member from blob store group tasks are active.
- Backups, repairs, or database maintenance are running.
- The system has an active blob/database consistency incident.

Schedule by dependency relationships, verify task states before the next step, and leave enough buffer for long-running jobs. If a task has not finished, do not launch the second one just to adhere to wall-clock time.

### 5.1. Estimating Initial Duration

Measure actual runtimes in staging or a maintenance window of comparable scale. Record:
- Total blob count and capacity.
- Expected cleanup component/asset count.
- Soft-deleted blob count.
- Processing speed per task.
- CPU, I/O, network, and request throttling.
- Provider GC duration.
- Impact on user requests.

After several cycles, use actual data to forecast maintenance windows. Do not assume "Compact always takes 15 minutes" for every store.

### 5.2. Avoiding Conflicting Tasks

Operations that may contend for the same data or storage:
- Admin - Compact blob store.
- Admin - Change repository blob store.
- Admin - Remove a member from a blob store group.
- Repair - Reconcile component database from blob store.
- Docker garbage collection tasks.
- Backup/restore and storage migrations.

Change Repository Blob Store documentation recommends against running Compact concurrently with certain migration/repair tasks because it can cause other tasks to fail or block. Schedule migrations/repairs separately; do not treat the compact maintenance window as a catch-all window for every job.

As of Nexus 3.88, release notes state Compact Blob Store tasks can run concurrently across different blob stores. This does not mean unlimited concurrency is wise: check your exact version/build, resource limits, I/O constraints, and other active tasks before leveraging concurrency.

## 6. Blobs Older Than and Retention of Soft-Deleted Data

The Blobs Older Than property of the Compact task was introduced in Nexus 3.80.0. It retains soft-deleted blobs for a specified number of extra days before the task hard-deletes them.

Examples:
- Value 0: no extra days retained after soft delete via this property.
- Value 7: wait until blobs have been soft-deleted for 7 days before qualifying for hard delete.
- Value 30: retain longer for recovery/audits prior to final deletion requests.

This is a delay before hard deletion of already-marked blobs, not a retention policy selecting active components. Cleanup policies still govern which components get soft-deleted.

### 6.1. Choosing Values by Requirement

| Requirement | Selection Approach |
|---|---|
| Rapid space reclamation, short recovery window | Can use a short interval after backups and testing |
| Time needed to recover accidental deletions | Set enough days to detect and act |
| Artifacts subject to audit/legal hold | Exclude from cleanup scope; do not rely solely on Blobs Older Than |
| S3/Azure with separate soft delete/versioning | Align Nexus timing with provider retention |
| Rebuildable lab environment | Shorter values only when no data needs saving |

Do not use Blobs Older Than as a backup substitute. Soft-delete retention does not guarantee recovery if the database is lost, buckets are lost, credentials are compromised, or storage fails.

## 7. Previewing and Confirming Scope Before Scheduling

Cleanup Preview is an important step before applying policies to production. Sonatype documentation describes preview as generating the list of components that would be marked for cleanup given the selected criteria and repository.

Procedure:
1. Select the exact cleanup policy.
2. Select the exact repository.
3. Run Preview Cleanup Policy Results.
4. Export CSV or save preview results if supported by UI.
5. Check namespace, component, version, and path.
6. Cross-reference release holds, legal holds, active versions, and served dependencies.
7. Obtain owner/reviewer confirmation before enabling the cleanup schedule.
8. After the first run, inspect task logs and compare against actual outcomes.

Preview is a **point-in-time snapshot**, not a complete audit or absolute guarantee of the exact deletion list. New publishes, downloads, or metadata changes before execution can make actual outcomes differ from preview. Preview also has a timeout to limit performance impact.

### 7.1. Filters and Conditions

A cleanup policy can combine multiple criteria. Sonatype documentation notes criteria combine to select only components satisfying all configured conditions. Multiple policies can be assigned to the same repository and criteria across policies can overlap.

Therefore:
- Check all policies applied to the repository.
- Evaluate the intersection of conditions within a policy and the union across multiple policies.
- Do not rely solely on policy names; inspect actual criteria.
- Pay attention to release type, component age, component usage, and format-specific asset name matching.
- Use preview to understand scope before running.

Do not assume identically named criteria behave identically across formats. Each format may have distinct cleanup criteria.

### 7.2. Preview Does Not Replace Backups

Preview only answers "which components might the policy mark right now?". It does not protect against:
- Mistakes in policy/task logic.
- Bugs in a Nexus release.
- Object deletions from lifecycle rules outside Nexus.
- Database/blob store desynchronization.
- Wrong bucket/prefix or filesystem path operations.

Before production cleanup, ensure verified backups exist per organizational runbooks.

## 8. Checking Blob Store Capacity and Health

In Settings → Blob Stores, displayed fields typically include:
- Name and type.
- Path (for file stores).
- State.
- Blob Count.
- Used Size.
- Available Space.
- Soft Quota.

Meaning:
- Started: blob store initialized and operating per UI state.
- Failed: may indicate configuration/connectivity issues or inability to retrieve metrics.
- Object storage Used Size may exclude blobs marked for expiration that are not yet physically deleted.
- A blob store group may be marked unhealthy if a member is unreachable.

UI status/metrics do not always update immediately if the backend disconnects after startup. Combine UI with logs, filesystem/object-store metrics, and controlled read/write tests.

### 8.1. Soft Quota

Soft quotas alert when capacity exceeds a threshold or remaining space drops below a threshold. They are alerts and **do not block reads/writes**. If a blob store fills up completely, uploads may fail or blobs may corrupt mid-write.

Set quotas based on:
- Physical capacity.
- Average and peak growth rates.
- Space needed for backups/maintenance.
- Lead time to expand volumes/buckets.
- Tiered alerts ahead of critical thresholds.

Do not treat quotas as hard capacity limits or automated cleanup triggers.

### 8.2. Post-Compaction Evaluation

After the task finishes:
1. Check Completed/Failed status and execution duration.
2. Read task logs for processed blob counts and errors.
3. Check Blob Count/Used Size.
4. Cross-reference filesystem `df`/`du` or cloud provider metrics.
5. Check Azure/S3 GC if using object storage.
6. Run download tests on artifacts that must remain.
7. Watch Nexus logs for missing blobs or consistency warnings.

If Blob Count dropped while Used Size stayed flat, examine backend behavior, object versioning/soft delete, filesystem allocation, and provider GC timing. Do not repeatedly run Compact without understanding the cause.

## 9. Docker: Specialized Garbage Collection Schedule

Docker registries track reference relationships:
- Tags point to manifests.
- Manifests reference layer/config blobs.
- A single layer can be shared across multiple manifests.
- Consumers can pull by tag or by digest.

Tag cleanup and layer cleanup are two distinct tasks. Check consumers, retention, and deployment methods before running Docker garbage collection.

### 9.1. Docker Task Chain

| Order | Task | Action |
|---|---|---|
| 1 | Docker - Delete incomplete uploads | Delete incomplete temporary uploads |
| 2 | Admin - Cleanup repositories using their associated policies | Soft-delete components/tags matching policy |
| 3 | Docker - Delete unused manifests and images | Soft-delete unreferenced manifests/images |
| 4 | Admin - Compact blob store/backend GC | Hard-delete eligible blobs |

Format-specific tasks may be auto-created per repository; inspect the Tasks UI on your instance before scheduling.

### 9.2. Images by Digest

Docker manifest requests by digest carry no tag reference. If the task deleting unused manifests/images evaluates manifests without tags, images deployed by digest may be deleted even while consumers actively use those digests.

Before running:
- Inventory deployed image digests.
- Collect Kubernetes/VM deployment manifests or runtime catalogs.
- Keep tags for supported digests if policies rely on tags.
- Define explicit retention for release and rollback images.
- Test in a lab repository and verify digest pulls after cleanup.

Do not treat the tag list in the UI as the entirety of consumer requirements.

## 10. Sample Schedules by Backend

Below is a starting design template. Adjust for actual load and timing; do not copy times verbatim if timezones, server clocks, or user windows differ.

### 10.1. File Blob Store

| Window | Activity |
|---|---|
| Pre-maintenance | Preview, verify backup, notify |
| 00:30 | Cleanup service marks components |
| 01:15 | Cleanup unused asset blobs |
| 02:00 | Compact one blob store or small batch |
| 03:00 | Check task logs, filesystem, and sample downloads |

If you have multiple large blob stores, split across days or batches by priority; avoid piling all stores into one slot.

### 10.2. S3 Blob Store (Nexus 3.80+)

| Window | Activity |
|---|---|
| Pre-maintenance | Check bucket, IAM, versioning/lifecycle, and backup |
| 00:30 | Cleanup service |
| 01:15 | Cleanup unused asset blobs |
| 02:00 | Compact with approved Blobs Older Than retention |
| Afterward | Monitor AWS-side object deletion/version/lifecycle metrics |

Do not re-enable legacy S3 lifecycle rules based on Expiration Days for 3.80+ setups without Sonatype/AWS-confirmed guidance.

### 10.3. Azure Blob Store

| Window | Activity |
|---|---|
| Pre-maintenance | Check Azure soft delete, versioning, and retention |
| 00:30 | Cleanup service |
| 01:15 | Cleanup unused asset blobs |
| 02:00 | Compact requests Azure to mark blobs for deletion |
| Afterward | Monitor Azure GC and actual capacity |

Storage reduction timing may lag behind Nexus task completion.

### 10.4. Docker

| Window | Activity |
|---|---|
| 00:30 | Delete incomplete uploads |
| 01:00 | Cleanup policy on appropriate Docker hosted/proxy repos |
| 01:45 | Delete unused manifests and images |
| 02:30 | Compact/backend GC |
| Afterward | Test pulls by retained tags and digests |

Do not run Docker manifest cleanup before inventorying images referenced by digest.

## 11. Task Logs and Post-Run Observation

Nexus stores dedicated logs for each task run in the task logs directory under the data directory, typically:

~~~text
$data-dir/log/tasks
~~~

Per Tasks documentation, task logs are configured to be retained for approximately 30 days. Output may also be written to `nexus.log`; long-running tasks may log periodic progress in `nexus.log`.

When inspecting:
- Record task name, task ID, blob store, and start/end times.
- Check status and processed blob/asset counts if logged.
- Look for WARN/ERROR and provider permission/network errors.
- Compare before/after metrics.
- Check if any tasks were blocked due to conflicts.
- Ship critical logs to an observability system before expiration.

Do not look solely at Completed status. Per-object errors may require inspecting logs or provider metrics to verify deletion completed cleanly.

## 12. Version Warnings and Pre-Schedule Safety

### 12.1. Nexus 3.80 and S3

Nexus 3.80.0 changed how S3 blobs are hard-deleted. The old Expiration Days field was removed, and the Compact task received the Blobs Older Than property. Inspect tasks after upgrading and retire outdated procedures. Do not apply instructions meant for 3.79 or earlier to 3.80+.

### 12.2. Nexus 3.88 and Concurrent Compaction

Release notes for 3.88.x state Compact Blob Store tasks can run concurrently on different blob stores. This capability does not remove resource limits, conflicts with migrations/repairs, or risks of heavy I/O load. Increase concurrency only after benchmarking and confirming no conflicting tasks run.

### 12.3. Critical Cleanup Policy Bug Advisory

Sonatype issued an advisory regarding a critical cleanup bug affecting Nexus Repository 3.31.0 through 3.41.0 when simultaneously:
- Using H2 or PostgreSQL.
- A cleanup policy is applied to repositories.
- The policy uses Component Age or Component Usage criteria.

Sonatype states the bug was fixed in 3.41.1. The advisory also provides preventive guidance for H2/PostgreSQL deployments; because cleanup could delete unintended binaries, operators must check versions/databases and current Sonatype guidance before enabling tasks on systems with upgrade histories or legacy cleanup configs. Do not assume simply upgrading is enough for every legacy system to re-enable tasks without review.

If an instance falls within the advisory scope or database/version/cleanup state is unclear:
1. Do not enable or alter cleanup/compact schedules per lab instructions.
2. Cross-reference the Critical Cleanup Policy Bug Advisory and current guidance.
3. Preserve existing backup media.
4. Verify with Sonatype Support if instance status is uncertain.
5. Re-enable only under specific recommendations for your version/database.

### 12.4. Migration and Repair Tasks

Do not run Compact concurrently with:
- Admin - Change repository blob store.
- Admin - Remove a member from a blob store group.
- Repair - Reconcile component database from blob store.
- Restore/migration or other tasks operating on the same blob store.

Sonatype recommends running repair tasks only for specific situations under support guidance. Do not schedule repair tasks as routine maintenance.

## 13. Production Compaction Scheduling Runbook

### Step 1 — Inventory

Record:
- Nexus version/edition and database backend.
- Each blob store, backend type, location/bucket/container.
- Repositories using each blob store.
- Blob count, used size, available space, soft quota.
- Cleanup policies assigned to each repository.
- Enabled tasks, schedules, and error history.
- Provider lifecycle/versioning/soft-delete configurations.

### Step 2 — Compatibility and Advisory Check

- Cross-reference version and backend against release documentation.
- Check critical cleanup advisories.
- Confirm Compact supports the backend.
- For S3, check the Blobs Older Than property and migration from legacy settings.
- For Azure, check soft delete and GC.
- For Docker, verify retention by tag/digest.

### Step 3 — Retention Design

- Determine which components are kept vs. soft-deleted.
- Determine soft-deleted blob retention duration.
- Determine cloud-side lifecycles if applicable.
- Define release/rollback/legal-hold exclusions.
- Define off-peak windows and task order.
- Define stop conditions if capacity or error thresholds are breached.

### Step 4 — Preview and Backup

- Run preview for each cleanup policy/repository.
- Save CSV/reports and reviewer approvals.
- Back up database and blob store per Nexus consistent-backup guidelines.
- Confirm backups are restorable and retain isolated copies.
- Do not rely on preview as proof of backup.

### Step 5 — Controlled Scheduling

- Configure the cleanup service.
- Configure cleanup unused asset blobs.
- Configure Docker-specific tasks if repositories hold Docker.
- Configure Compact for each blob store needing hard deletion.
- Set appropriate Blobs Older Than.
- Avoid overlapping migration/repair/backup schedules.
- Start with one store or a small group.

### Step 6 — Monitoring

- Monitor task status/logs.
- Watch `nexus.log` and task-specific logs.
- Watch filesystem/object storage metrics.
- Verify space decreases as expected for the backend.
- Run download tests on artifacts that must remain.
- Halt automated schedules immediately if missing blobs, unexpected deletions, or provider errors appear.

### Step 7 — Record and Review

Save:
- Timestamps, tasks, stores, and versions.
- Approved policies/previews.
- Soft-delete counts and compact counts if available.
- Before/after capacity.
- Errors/warnings.
- Download smoke test results.
- Operators and reviewers.
- Follow-up actions or incidents.

## 14. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cleanup finishes but disk usage does not drop | Components only soft-deleted | Run/wait for scheduled Compact and check asset blob task |
| Compact completes but S3 usage unchanged | Object versions/delete markers/lifecycle lag | Check S3 versioning, lifecycles, and bucket metrics |
| Azure storage unchanged after Compact | Blobs only marked for deletion; Azure GC has not hard-deleted | Check Azure soft delete/versioning and garbage collection |
| Compact processes zero blobs | No soft-deleted blobs old enough or wrong store | Check cleanup logs, Blobs Older Than, and task target |
| File store Compact is slow | I/O, filesystem/NFS, or very large store | Check latency/throughput and stagger schedules by blob store |
| Task blocked | Compact conflicts with migration/repair tasks | Stop/reschedule per guidance; do not re-run repeatedly |
| Blob store UI green yet uploads fail | Status/metrics may not update reactively | Check backend directly, `nexus.log`, and write permissions |
| Soft quota exceeded yet uploads succeed | Soft quota only alerts, does not block I/O | Expand space or handle capacity before running out |
| Docker image fails pull by digest | Manifest deleted when tag references vanished | Check Docker GC tasks, digest inventory, and retention |
| Docker layers still occupy space | Layers still referenced by other manifests/tags | Check unused manifests/images task and references |
| Some objects report delete errors | IAM/permissions, network, or transient provider errors | Check task logs/provider audits and retry per runbook |
| Blobs missing after cleanup | Wrong policy scope, bug, or external lifecycle rules | Halt cleanup/compact, preserve backups, investigate consistency |
| S3 task uses legacy property | Pre-3.80 Expiration Days instructions | Switch to Blobs Older Than per version docs |
| Task logs missing | Log retention expired or rotated | Export logs to observability each maintenance cycle |

Never manually edit/delete blob files in directories or buckets to resolve errors. Blob stores manage internal names/paths governed by Nexus; external edits can desynchronize the database and content.

## 15. Pre- and Post-Compaction Checklist

### Before Scheduling

- [ ] Nexus version/database/backend identified.
- [ ] Sonatype cleanup advisories checked.
- [ ] Cleanup policies previewed per repository.
- [ ] Owners/reviewers confirmed components planned for deletion.
- [ ] Database and blob storage backups verified.
- [ ] S3/Azure lifecycles, versioning, and soft delete cross-checked.
- [ ] Blobs Older Than chosen per recovery window.
- [ ] Docker digest/tag consumers inventoried.
- [ ] No conflicting migration/repair/backup tasks scheduled.
- [ ] Maintenance windows and stop conditions clearly defined.

### After Running

- [ ] Cleanup task completed and logs archived.
- [ ] Cleanup unused asset blobs processed.
- [ ] Compact/GC executed per backend.
- [ ] Blob count, used size, and available space compared.
- [ ] Provider-side GC/versioning verified.
- [ ] Critical artifacts download successfully.
- [ ] Retained Docker images/tags/digests remain pullable.
- [ ] No missing blobs or consistency errors occurred.
- [ ] Next schedule adjusted based on actual metrics.

## 16. Lab: Scheduling Across Three Backends

### Prerequisites

- Authorized staging Nexus or lab environment.
- File-based blob store and test hosted repository.
- If possible, S3/Azure lab blob stores; never use production buckets.
- Permissions to view Tasks, Blob Stores, Cleanup Policies, and task logs.
- Test artifacts to mark for deletion and test artifacts to retain.

### Step 1 — Inventory

Record version, database backend, store type, repository mapping, blob count, used size, and current task schedules. Check advisories and release documentation.

### Step 2 — Create Lab Policy

Create a narrow cleanup policy, e.g., targeting only old test components in the lab repository. Preview CSV, verify selected components, and retain newer test artifacts.

### Step 3 — Run Cleanup Service

Run cleanup on the lab repository. Verify components no longer appear and logs show soft deletion. Observe that space may not drop yet.

### Step 4 — Run Cleanup Unused Asset Blobs

Wait for the format-specific task or run on your chosen schedule. Record processed asset counts and logs.

### Step 5 — Run Compact

For file stores, run Admin - Compact blob store for the exact lab store. Record Blobs Older Than if supported by version. Compare filesystem before/after.

For S3 labs on Nexus 3.80+, verify the task uses Blobs Older Than and observe bucket behavior. For Azure labs, track blob deletion states and Azure-side GC rather than expecting immediate capacity drops.

### Step 6 — Test Docker If Available

Create test images with multiple tags/shared layers; remove one tag, keep another tag, and keep a digest consumer. Run tasks in lab and verify still-referenced images remain pullable by tag/digest.

### Step 7 — Record Results

| Field | File | S3 | Azure | Docker |
|---|---|---|---|---|
| Nexus version | | | | |
| Blob store ID | | | | |
| Cleanup policy | | | | |
| Soft-delete count | | | | |
| Blobs Older Than | | | | |
| Compact task result | | | | |
| Provider GC result | N/A | | | |
| Used size before/after | | | | |
| Kept artifact test | | | | |
| Deleted artifact test | | | | |
| Errors/warnings | | | | |

## 17. Self-Check Questions

**Question 1.** Why does disk space remain unavailable right after a Cleanup Policy finishes?

*Hint:* Cleanup primarily marks components soft-deleted. Compact or provider GC handles hard deletion.

**Question 2.** What role does the Compact task play for file-based blob stores?

*Hint:* Hard-deletes eligible soft-deleted blobs to return space to the filesystem.

**Question 3.** Starting in Nexus 3.80, which property does S3 use instead of the legacy Expiration Days?

*Hint:* Blobs Older Than on the Admin - Compact blob store task.

**Question 4.** Why can Azure storage drop later than when Compact completes?

*Hint:* Compact instructs Azure to mark deletions; Azure-side garbage collection and soft-delete retention determine when hard deletion occurs.

**Question 5.** Why must Docker garbage collection check digests in addition to tags?

*Hint:* Manifest requests by digest carry no tag reference; untagged manifests can be cleaned up even when consumers still pull by digest.

**Question 6.** Is Cleanup Preview a complete audit?

*Hint:* No. It is a point-in-time snapshot; component changes before the task runs can alter results.

**Question 7.** Can Compact run concurrently with the Change repository blob store task?

*Hint:* No. Both affect the blob store; Sonatype warns conflicts can cause tasks to fail or block.

**Question 8.** Does a soft quota block uploads when exceeded?

*Hint:* No. It warns on capacity; operators must still expand or manage storage capacity.

### Key Takeaways

Schedule according to the exact **lifecycle and backend**: cleanup policies mark data; cleanup unused asset blobs processes orphaned assets; Compact or provider garbage collection reclaims physical space. File stores require Compact for hard deletion; S3 in Nexus 3.80+ uses Blobs Older Than on the Compact task; Azure requires accounting for Azure-side GC; Docker requires cleaning uploads, tags, manifests, and layers in proper order. Preview, back up, check advisories, avoid conflicting tasks, read task logs, and verify downloads after every run. Never delete blob files manually and never treat Completed status as sole proof that storage was safely reclaimed.

## 18. References

1. [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): soft delete, Compact, Blobs Older Than, S3 and Azure behaviors, Docker cleanup.
2. [Sonatype – Tasks](https://help.sonatype.com/en/tasks.html): task types, schedules, cleanup service, unused asset blobs, compact, and task logs.
3. [Sonatype – Blob Stores](https://help.sonatype.com/en/blob-stores.html): blob store types/status, soft quotas, file stores, S3/Azure, and storage management.
4. [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): repository/blob store relationships, binary storage, and warnings against modifying blob content outside Nexus.
5. [Sonatype – Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html): migration task and conflicts with Compact/repair.
6. [Sonatype – Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html): legacy cleanup bug scope, databases, and preventive measures.
7. [Sonatype – Nexus Repository 3.80.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-80-0-release-notes.html): S3 cleanup changes and Blobs Older Than.
8. [Sonatype – Nexus Repository 3.88.0–3.88.2 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-88-0-release-notes.html): Compact tasks running concurrently on different blob stores.
9. [Sonatype – AWS Simple Storage Service (S3)](https://help.sonatype.com/en/aws-simple-storage-service--s3-.html): S3 blob store configuration and Expiration Days changes.
