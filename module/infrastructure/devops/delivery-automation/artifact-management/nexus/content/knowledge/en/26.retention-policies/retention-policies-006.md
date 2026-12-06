# Understanding Soft Delete and Why Storage Is Not Reclaimed Immediately

## 1. Problem: Why Does Storage Not Shrink After Deleting Artifacts?

A Nexus Repository instance stores many years of Maven packages, npm tarballs, Docker images, and Raw files. The operations team applies a Cleanup Policy to remove old components. After the task finishes successfully, the components disappear from Browse and the package count drops. However, blob store usage on disk or object storage barely changes.

The team needs to answer: have components been removed from the repository; are binary files immediately deleted from the blob store; how does soft delete differ from hard delete; which task actually reclaims storage; is Trash the same as Cleanup Policy; is the retention period for soft-deleted blobs configurable; do file-based, S3, Azure, and Nexus Cloud behave the same; and for Docker, why does deleting a tag not immediately free layers?

The core point: **Nexus separates deleting a component from metadata from deleting physical blobs**. Cleanup Policies and certain delete operations mark metadata/blobs as soft deleted. Items may no longer appear in repository views, yet binaries still occupy space until compaction/garbage collection or corresponding storage lifecycle rules process them.

This lesson belongs to the **Retention Policies** chapter in the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts in build/release pipelines. The direct topic is **understanding soft delete and why storage is not reclaimed immediately**.

After this lesson, you will be able to:
1. Distinguish component metadata, assets, blobs, and blob stores.
2. Explain soft delete and hard delete.
3. Understand why cleanup policies do not immediately reduce storage usage.
4. Distinguish Cleanup Policy from Trash and Purge.
5. Schedule Admin - Compact blob store per blob store.
6. Configure the soft-deleted blob retention period using Blobs Older Than when supported by your version.
7. Recognize differences across file-based, S3, Azure, and Cloud.
8. Design Docker cleanup across tags, manifests, and layers.
9. Monitor storage and verify after cleanup.
10. Avoid data loss or outages when running purge/compaction concurrently with other tasks.

> This lesson is based on current Sonatype documentation verified on November 30, 2026. Task names, default schedules, UI, and configuration options vary by Nexus version, edition, and blob store type. For production, verify documentation for your exact version/deployment before running cleanup or compaction. Do not directly manipulate blob files managed by Nexus.

## 2. Storage Model: Repository, Component, Asset, and Blob

### 2.1. Repository Is the Logical Layer

A repository is a format-specific endpoint where clients publish or download. Repositories can be hosted, proxy, or group. A repository does not necessarily have its own physical region; multiple repositories can share a single blob store.

### 2.2. Component and Asset Are Content Metadata

A component describes a package/version per format, e.g., Maven groupId/artifactId/version or npm name/version. A component can have multiple assets:

~~~text
com.acme:payment-core:4.2.0
  payment-core-4.2.0.pom
  payment-core-4.2.0.jar
  payment-core-4.2.0-sources.jar
  payment-core-4.2.0.jar.sha256
~~~

An asset is a file served via a repository path. Component/asset metadata enables Nexus search, browsing, authorization, and linking to stored content.

### 2.3. Blob Is the Physical Content in a Blob Store

A blob store is the mechanism that stores binary objects of components/assets along with associated metadata and data. Nexus can store blobs on a filesystem, network storage, or cloud object storage.

An asset is linked to a blob record. When content is deleted from a logical repository, Nexus updates metadata and marks the corresponding blob. Therefore, metadata state and physical storage usage can diverge for a period of time.

### 2.4. High-Level Relationships

~~~mermaid
flowchart TD
  R["Repository"] --> C["Component metadata"]
  C --> A["Asset metadata"]
  A --> B["Blob record"]
  B --> S["Blob store: filesystem / object storage"]
  X["Cleanup Policy"] --> M["Mark component for deletion"]
  M --> A
  M --> B
  B -->|"Compact / storage GC"| D["Blob bytes permanently removed"]
~~~

Nexus manages content and metadata. Files inside a blob store may have renamed/obfuscated names and internal layouts. **Never delete, rename, or move blob files using filesystem commands/scripts outside Nexus**, as this can cause the database and blob store to drift out of sync.

Sources: [Sonatype Storage Guide](https://help.sonatype.com/en/storage-guide.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html).

## 3. What Is Soft Delete?

### 3.1. Definition

Soft delete is the operation of marking content selected for deletion. In Nexus cleanup, metadata is updated with a marker indicating the component/blob is soft-deleted. Content no longer appears as an active component in standard UI/repository views, but blobs remain in the blob store and continue occupying storage.

Purpose:
- Reduce immediate processing overhead during the cleanup task.
- Allow Nexus to defer physical deletion.
- Provide a recovery opportunity in workflows that support restore.
- Decouple metadata cleanup from heavy storage compaction.
- Prevent periodic cleanup from generating heavy I/O during peak hours.

### 3.2. What Changes After Soft Delete?

| Item | State After Soft Delete |
| --- | --- |
| Component in Browse | No longer displayed as an active component |
| Asset metadata | Marked/processed per cleanup flow |
| Blob record | Marked for later deletion |
| Blob bytes | May still exist in the blob store |
| Disk/object storage usage | Not necessarily reduced |
| Recoverability | Depends on deletion flow and compaction/purge timing |
| Repository consumers | Should no longer resolve cleaned-up components via logical views |

A successful cleanup run therefore does not mean the filesystem has returned space.

### 3.3. What Is Hard Delete?

Hard delete is the phase that removes soft-deleted blobs from the blob store to free storage. For file-based blob stores, the Admin - Compact blob store task processes blobs marked for deletion.

~~~text
Active
  |
  | Cleanup Policy / delete operation
  v
Soft deleted
  |
  | Compact blob store
  v
Hard deleted
  |
  v
Storage bytes can be reclaimed
~~~

Hard delete generally cannot be recovered using Restore in Nexus. Therefore, compaction is an impactful maintenance step requiring appropriate scheduling, retention windows, and backup/recovery plans.

### 3.4. Why Not Hard Delete Immediately?

Nexus may need to process large numbers of assets and blobs. If every cleanup immediately performed physical deletion:
- Cleanup jobs would generate heavy I/O and run much longer.
- An accidental action would leave no recovery window.
- Storage backends may require separate garbage collection.
- Cloud/object storage may perform physical deletion asynchronously.
- Other tasks may be reading or moving data.

Soft delete creates an intermediate stage to control timing and decouple operations.

## 4. Cleanup Policies and Cleanup Tasks

### 4.1. What Content Does a Cleanup Policy Select?

A Cleanup Policy identifies components/assets eligible for cleanup, such as:
- Components not downloaded for a period of time.
- Components created before a certain date.
- Old snapshots or versions.
- Duplicate or unneeded assets matching format conditions.
- Packages matching policy-supported name/path patterns.

Specific conditions depend on format and version. Preview the policy before assigning it to a repository to confirm the matching scope.

### 4.2. Assigning Policies to Repositories

A cleanup policy is assigned to appropriate repositories. Nexus creates a system task to apply associated policies. Per current documentation, the Admin - Cleanup repositories using their associated policies task is automatically recreated on service startup if deleted; the default schedule is documented on the Cleanup Policies/Tasks pages and can be rescheduled per your needs/version.

Basic flow:
1. Create a Cleanup Policy.
2. Preview results.
3. Assign the policy to repositories.
4. Wait for the scheduled task or run the task per change control.
5. Verify components are soft-deleted.
6. Schedule compact blob store separately.

Sources: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Tasks](https://help.sonatype.com/en/tasks.html).

### 4.3. Cleanup Unused Asset Blobs

Nexus also has an Admin - Cleanup unused asset blobs task. This task handles asset blobs that are no longer referenced or no longer needed after components are removed. Documentation notes tasks are created per matching format/repository and run periodically; a delay can be configured to avoid soft-deleting files still being uploaded.

This is still a soft delete. The task does not mean blob bytes have been hard-deleted from storage.

### 4.4. Cleanup Policies Do Not Use Trash

Important distinction:
- Cleanup Policies and system-driven cleanup mark content for cleanup; they do not move cleaned entities into Trash.
- Trash is the workflow for manually deleted entities/supported actions, allowing administrators to restore within a retention window.
- After Purge or when Trash retention expires, database records are removed and blobs are marked for deletion; compaction continues processing the blobs.

Do not look in Trash for components processed by a cleanup policy and conclude the task skipped them.

## 5. Admin - Compact Blob Store

### 5.1. What Does the Task Do?

Admin - Compact blob store finds soft-deleted blobs and removes them from the blob store using the mechanism supported for the backend. For file-based blob stores, this is the necessary step for Nexus to reclaim space marked for deletion.

Cleanup Policies identify and mark data. The compact task handles the hard-delete phase.

### 5.2. Running per Blob Store

Repositories can share a blob store; multiple blob stores can exist in the same instance. Identify the exact blob store used by repositories undergoing cleanup.

Procedure:
1. Open Settings → Blob Stores to check blob stores and health.
2. Identify which repositories use each blob store.
3. Open Settings → Tasks.
4. Create or inspect the Admin - Compact blob store task for the target blob store.
5. Choose the soft-deleted blob retention period if supported by your version.
6. Schedule outside peak hours.
7. Monitor task state and task logs.
8. Check used size after the task finishes.

Do not assume creating a task for blob store A compacts blob store B. Documentation instructs creating/scheduling a task for each blob store needing cleanup.

### 5.3. Blobs Older Than Parameter

Since Nexus Repository **3.80.0**, the Admin - Compact blob store task includes a Blobs Older Than property to retain soft-deleted blobs for a number of days before hard deletion. The default is documented as 0 days.

Examples:
- 0 days: no extra retention period added via this property; eligible blobs can be hard-deleted in the compaction run.
- 3 days: retain soft-deleted blobs for at least 3 days before compacting.
- 14 days: provide a longer recovery/reconciliation window prior to hard delete.

This is a minimum day count configured on the task, not a guarantee that bytes will be deleted on exact day N. Task schedules, backends, and storage-provider garbage collection timing still affect when capacity actually drops.

### 5.4. How to Choose a Retention Period

Balance:
- Ability to recover after accidental cleanup.
- Storage capacity and growth rate.
- Internal RPO/RTO targets and retention policies.
- Object storage costs.
- Backup schedules and backup verification levels.
- Cleanup and compaction frequency.
- Criticality of release artifacts.

Do not choose 0 days simply to make disk usage drop quickly. For production artifacts, maintain sufficient retention/backups to satisfy rollbacks and audits.

### 5.5. Task Logs and Results

Monitor task start/end, processed blobs, backend errors, blob store state, reclaimed counts/sizes if logged by your version, retries/backoff, and conflicts with other tasks.

Do not evaluate solely on a task success status. Compare used size, blob count, and logs. A blob may be marked in metadata while object storage retains the physical copy longer.

## 6. Trash and Purge: A Separate Flow from Cleanup Policy

### 6.1. What Is Trash?

Trash manages entities deleted via Nexus-supported workflows. Entities can include hosted repositories, components with assets, or individual assets.

When an eligible entity is deleted:
1. Nexus moves the entity into Trash.
2. The entity no longer appears in active views.
3. The entity remains recoverable during the retention period.
4. Administrators can restore it during that window.
5. When retention expires, the Purge task removes database records and marks blob records for deletion.
6. Blob bytes are processed afterward by compaction.

### 6.2. Purge Does Not Mean Immediate Storage Reclamation

After Purge, database records may be removed from Trash, while blobs remain in the blob store in a soft-deleted state. Compact blob store is the subsequent step that removes physical blobs per backend.

Two separate milestones:
- Purge: removes entity records and marks blobs.
- Compact: hard-deletes blobs and frees storage per backend mechanism.

### 6.3. Restore and Purge

| Action | Purpose | Recoverability |
| --- | --- | --- |
| Delete entity to Trash | Temporarily remove entity from active repository | Yes, within retention window |
| Restore | Bring entity back from Trash | Possible if entity has not been Purged/compacted |
| Purge | Permanently remove entity record from Trash | Cannot Restore via Trash |
| Compact blob store | Hard-delete soft-deleted blobs | Cannot recover via standard Restore |

Do not purge without confirming owner, retention, and audit requirements. For bulk purges, check entity count limits and confirm scope.

Source: [Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html).

### 6.4. Duplicate Repository Names

A repository still sitting in Trash can prevent creating a new repository with the same name until it is restored or purged according to rules. When recreating a repository, check Trash before assuming the name is free.

### 6.5. System Cleanup Does Not Add Content to Trash

Cleanup Policies and system-driven cleanup do not use Trash as a staging area. If you need a restore process for specific content, verify whether the deletion path goes through Trash or solely via cleanup soft delete.

## 7. Differences by Blob Store Backend

### 7.1. File-Based Blob Store

For file-based blob stores:
- Cleanup Policy marks components/blobs.
- Compact task removes soft-deleted blobs.
- Filesystem may report reduced usage after files are unlinked, though snapshots, filesystem reserves, or quotas may cause displayed numbers to differ immediately.
- Run compaction off-peak and monitor disk I/O.

Never run `rm` directly on blob store directories. Nexus manages indexes, metadata, and internal paths.

### 7.2. AWS S3 Blob Store

Nexus Repository 3.80.0 changed the hard-delete workflow for S3:
- Prior to 3.80.0, Admin - Compact blob store did not delete components from AWS S3 blob stores under the new mechanism.
- Since 3.80.0, S3 blob stores use Blobs Older Than in the Compact task to manage files in the bucket.
- The legacy Expiration Days field in S3 blob store configuration is no longer used for Nexus lifecycle policies per 3.80.0+ guidance.
- For legacy configurations, upgrading may automatically create compact tasks for existing S3 blob stores.

Do not copy pre-3.80.0 S3 runbooks to newer versions. Check release notes, task settings, and bucket lifecycle policies. Avoid having two incompatible lifecycle mechanisms delete data simultaneously.

Source: [Nexus Repository 3.80.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-80-0-release-notes.html).

### 7.3. Azure Blob Store

The compact task may instruct the Azure blob store to mark blobs for deletion. Subsequent hard deletion at the Azure layer depends on Azure soft delete/versioning settings and Azure garbage collection/lifecycle rules.

A completed Nexus task does not necessarily mean all physical copies have vanished from the Azure storage account immediately. Check Azure storage retention settings and actual billing.

### 7.4. Nexus Repository Cloud

Sonatype Nexus Repository Cloud manages compact tasks and scheduling automatically. Current documentation notes the task runs daily and deletes blobs soft-deleted for at least 3 days; after blobs are deleted at the Nexus step, underlying storage may retain them for up to 45 days before permanent removal.

This is managed Cloud behavior; do not apply those numbers to self-hosted file-based or S3 deployments. Cloud customers should check usage/billing dashboards and corresponding support documentation.

## 8. Docker Cleanup Has Dedicated Steps

### 8.1. A Docker Image Is Not Simply One File

An image typically consists of tags, a manifest or manifest list, layers, and related metadata/assets.

Multiple tags can reference the same manifest/layers. A layer can be shared across multiple images. Therefore, deleting a tag does not mean deleting all layers of the image; a layer can only be removed once no valid references remain.

### 8.2. Docker Tasks

Cleanup Policies documentation describes the task groups:
1. Docker - Delete incomplete uploads: soft-deletes incomplete temporary uploads.
2. Admin - Cleanup repositories using their associated policies: soft-deletes old published or downloaded Docker components, e.g., tags; does not immediately delete layers/manifests.
3. Docker - Delete unused manifests and images: soft-deletes orphaned manifests/layers no longer referenced by tags, which may become orphaned after cleanup policies.

After these steps, compaction/backend garbage collection tasks handle the blobs.

### 8.3. Pull by Digest Requires Special Caution

Docker manifest requests by digest do not carry tag references. Therefore, tasks deleting unreferenced manifests/images can clean up content even if consumers use direct digest references.

Client pull example:

~~~bash
docker pull registry.example.internal/team/app@sha256:REPLACE_WITH_DIGEST
~~~

If production pins images by digest instead of tag, factor that dependency into retention design. Do not assume tasks looking at tag references will preserve every manifest pulled by digest.

### 8.4. Docker Cleanup Order

A reference flow:
1. Identify tags/versions eligible for cleanup.
2. Cleanup Policy soft-deletes old tags/components.
3. Docker task finds manifests/layers no longer referenced.
4. Compact blob store processes soft-deleted blobs per backend.
5. Verify digests, image pulls, and used size.

Task order, dependencies, and format support may differ by version. Test in lab and read task documentation before scheduling in production.

Sources: [Cleanup Policies - Docker Cleanup Strategies](https://help.sonatype.com/en/cleanup-policies.html), [Tasks](https://help.sonatype.com/en/tasks.html).

## 9. Why Has Storage Still Not Decreased?

### 9.1. Only the Cleanup Policy Ran

This is a common cause: components disappear from Browse, but no compact task has run. Check Admin - Compact blob store on the target blob store.

### 9.2. Compact Task Not Yet Scheduled or Still Running

The task may be scheduled outside peak hours. Check run status, next run, task logs, blob store health, last run errors, and whether the task was disabled/rescheduled.

### 9.3. Blobs Older Than Threshold Not Yet Met

If the task sets Blobs Older Than to 14 days, blobs soft-deleted 2 days ago do not yet qualify for hard deletion. Space will decrease after subsequent compaction cycles where they qualify.

### 9.4. Object Storage Has Separate Retention

S3/Azure and Cloud have their own lifecycles/versioning/soft delete. Nexus may have deleted the logical blob while the backend retains physical versions for a configured duration. Check billing/usage with storage provider tools and retention rules.

### 9.5. Blobs Are Shared or Not Yet Orphaned

A layer or blob may still be referenced by other assets/components. Cleaning up one component does not mean every associated blob is deleted. With Docker, the same layer can be used by multiple images.

### 9.6. Different Metrics Being Measured

Distinguish:
- Repository component count.
- Asset count.
- Blob count/used size in Nexus.
- Filesystem free space.
- Object storage billable bytes.
- Snapshot/versioned bytes in cloud storage.

Metrics do not necessarily update simultaneously. Compare using matching timestamps and storage scopes before drawing conclusions.

## 10. Safe Operational Workflow

### 10.1. Before Cleanup

1. Identify repository and blob store owners.
2. Review Cleanup Policy criteria.
3. Preview matching components.
4. Check whether the repository contains candidates/releases to keep.
5. Confirm backups and restore capability.
6. Determine Trash retention or Blobs Older Than.
7. Check task schedules and system load.
8. Notify consumers if impacted.

### 10.2. Running Cleanup Policy

1. Pick an appropriate window.
2. Run the cleanup task tied to repositories.
3. Monitor logs/status.
4. Verify components no longer appear in active Browse.
5. Confirm match count and soft-delete count.
6. Do not expect disk usage to drop immediately.
7. Archive task log/audit references.

### 10.3. Running Compaction

1. Verify the exact blob store.
2. Confirm Blobs Older Than.
3. Check that no conflicting tasks are running.
4. Schedule off-peak.
5. Monitor task logs and backend state.
6. Wait for compaction to complete.
7. Re-measure blob count/used size and backend usage.
8. Compare against expectations and save results.

### 10.4. After Cleanup

- Confirm active artifacts still resolve.
- Confirm eligible artifacts disappeared from active repositories.
- Check group/proxy consumers.
- Check blob store health.
- Verify capacity per backend.
- Record the cleanup change and operator.
- If large discrepancies appear, investigate references, retention, and task failures before running again.

## 11. Backup, Restore, and Compaction Risks

### 11.1. Backing Up Before Hard Delete

Soft delete can provide a recovery opportunity in some workflows. Hard delete removes blob copies from Nexus storage and cannot be restored via standard Trash/soft-delete features.

Before high-impact compaction:
- Check database backups.
- Check blob store backups/snapshots.
- Ensure consistent backups per Sonatype procedures.
- Test restoring in an isolated environment.
- Confirm backup retention and access permissions.
- Store required release evidence in an appropriate location.

Do not treat unverified snapshots as recoverable backups.

### 11.2. Never Edit the Blob Store Manually

Do not delete files in blob directories via shell, edit blob properties, manually move blobs between folders/buckets, use external lifecycle rules to delete objects Nexus still references, or partially restore objects from backup without syncing metadata/database.

These actions can cause missing blobs, checksum mismatches, or database/blobstore inconsistencies.

### 11.3. Conflicting Tasks

Some tasks such as compact, reconcile database from blob store, change repository blob store, or remove blob store group member may be incompatible when run concurrently. Change blob store documentation warns about conflicting tasks and recommends compacting before moving content in certain cases.

Do not run compaction simultaneously with maintenance tasks that may modify the same blob store. Schedule appropriately and verify task states before starting.

Source: [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html).

## 12. Troubleshooting Soft Delete and Storage

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Components disappeared but disk did not shrink | Only soft-deleted | Run/check Compact blob store |
| Compact task does not exist | Not created for that blob store | Create task for target blob store per version |
| Task succeeded but usage unchanged | No eligible blobs or metrics stale | Check task logs, soft-delete age, and backend metrics |
| Blobs Older Than prevents deletion | Blobs have not reached day threshold | Wait for retention or adjust per policy |
| S3 bucket still has objects | Lifecycle/compaction version or object versioning | Check Nexus 3.80+ and bucket settings |
| Azure usage drops slowly | Azure soft delete/version retention | Check Azure lifecycle/retention |
| Cloud usage has not dropped | Managed compaction/storage retention | Check daily schedule, 3-day eligibility, and up to 45-day backend retention |
| Trash purged but blobs remain | Purge only soft-deletes blobs | Compact blob store and check backend |
| Cleanup did not move items to Trash | Expected system cleanup behavior | Use audit/task results; do not check Trash |
| Docker tags gone but storage still high | Layers/manifests still referenced or not GC'd | Run Docker unused manifest/image task per process |
| Docker digest pull broken after cleanup | Manifest digest lacked tag reference and was cleaned up | Restore from backup or republish; fix retention |
| Blob store health failed | Backend/storage permissions/capacity/network | Check blob store logs and backend |
| Compaction runs slowly | Large blob store, low I/O, or object API throttling | Monitor tasks/metrics; run off-peak |
| Database and blob store out of sync | Manual file/blob edits outside Nexus or failed tasks | Stop manual edits; use supported repair procedures |
| Cleanup deleted wrong release | Policy criteria too broad or wrong retention | Stop further cleanup, restore if possible, recover backup if hard-deleted |

### 12.1. Quick Investigation Runbook

1. Identify whether the action was Cleanup Policy, component delete, Trash Purge, or Docker cleanup.
2. Check if components remain in Browse or Trash.
3. Identify the blob store hosting the repository.
4. Check soft-delete state and timestamp.
5. Check Blobs Older Than if supported by your version.
6. Check the compact task for the exact blob store and its schedule.
7. Inspect task logs/errors.
8. Check backend file/S3/Azure/Cloud lifecycles.
9. Compare blob count, used size, and physical usage.
10. Check if other tasks are operating on the same blob store.
11. Never manually delete objects/files.
12. Record findings and change/incident references.

## 13. Hands-On Exercise: Controlled Cleanup and Capacity Verification

### 13.1. Lab Context

A lab Nexus instance has a Maven hosted repository containing old releases and test candidates, a Raw hosted repository containing test files, a dedicated file-based blob store for observing usage, and if possible an S3/Azure lab store to compare backends.

Create test components not used in production. Record used size, blob count, and component count before running.

### 13.2. Part A — Create Policy

1. Create a Cleanup Policy targeting old test components.
2. Preview match conditions.
3. Confirm releases needing retention do not match.
4. Assign the policy to the lab repository.
5. Run the cleanup task.
6. Verify components disappear from Browse/active search.
7. Verify used size does not necessarily drop.

### 13.3. Part B — Observe Soft Delete

1. Record task logs and timestamp when components were cleaned up.
2. Confirm blobs are not yet hard-deleted if appropriate tools/metrics exist.
3. Attempt downloading components via the active repository and confirm they are no longer served.
4. Record component, asset, and storage states.
5. If recovery is needed, stop before compaction and check appropriate restore/backup mechanisms.

Do not use filesystem operations to verify by editing/deleting blob files.

### 13.4. Part C — Compaction

1. Create Admin - Compact blob store for the lab blob store.
2. Set Blobs Older Than per lab policy if supported by your Nexus version.
3. Schedule off-peak or run manually in lab.
4. Wait for the task to complete.
5. Record task logs.
6. Re-measure used size/blob count.
7. Compare against pre-cleanup and post-soft-delete states.

If blobs have not reached the age threshold, seeing no immediate reduction is expected.

### 13.5. Part D — Trash and Purge

1. Create a separate test asset.
2. Delete the asset via supported UI/API to move it into Trash.
3. Restore the asset within the retention period.
4. Recreate another test asset, delete it, and intentionally Purge.
5. Observe the blob marked soft-deleted.
6. Run the compact task in lab.
7. Document the differences between Cleanup Policy and Trash/Purge.

### 13.6. Part E — Docker (If Entitlement/Repository Available)

1. Push a lab image with multiple tags and layers.
2. Record image digests and layer usage.
3. Delete test tags via policy.
4. Run the Docker unused manifest/image task in lab.
5. Test digest-only pull and tag-based pull.
6. Run compact blob store.
7. Record layers still referenced by other images.

Do not perform on production images or digests actively used by workloads.

### 13.7. Evidence Sheet

~~~text
Nexus version/edition/deployment:
Repository:
Blob store name/type:
Cleanup policy:
Policy preview count:
Cleanup task start/end:
Components soft-deleted:
Trash entities:
Purge action/time:
Compact task name:
Blobs Older Than:
Compact task status/log:
Component count before/after:
Asset count before/after:
Blob count before/after:
Used size before:
Used size after soft delete:
Used size after compaction:
Backend storage usage:
S3/Azure/Cloud lifecycle:
Docker tag/manifest/layer results:
Backup reference:
Known limitations:
Reviewer/owner:
~~~

### 13.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Storage model | Distinguish repository/component/asset/blob/blob store |
| Soft delete | Components disappear from active view while blobs remain |
| Hard delete | Compact task processes soft-deleted blobs |
| Cleanup Policy | Preview and repository scope confirmed |
| Trash vs. Cleanup | System cleanup does not enter Trash |
| Purge vs. Compact | Purge marks blobs; compaction reclaims bytes |
| Blobs Older Than | Configured appropriately for Nexus version |
| Backends | File/S3/Azure/Cloud behaviors distinguished |
| Docker | Tags/manifests/layers/incomplete uploads handled properly |
| Disk usage | Measured before/after using the same metric/scope |
| Backup/recovery | Backup reference and restore plan exist |
| Task safety | No conflicting tasks run concurrently |
| Audit | Policy, task logs, timestamps, and owner recorded |

## 14. Self-Assessment Questions

1. How do soft delete and hard delete differ?
2. Why does disk usage not drop right after a Cleanup Policy finishes running?
3. How do components, assets, and blobs relate?
4. Which task handles hard deletion of soft-deleted blobs?
5. Why must a compact task be created for each relevant blob store?
6. Which Nexus Repository version introduced Blobs Older Than?
7. What does a value of 0 days mean in task configuration?
8. How does Cleanup Policy differ from Trash?
9. Does Purge immediately delete blob bytes?
10. Why does S3 cleanup in Nexus 3.80.0+ differ from earlier versions?
11. Why may Azure/Cloud retain physical objects after the Nexus task completes?
12. How do Docker tags, manifests, and layers differ?
13. Why can digest-only pulls be affected by Docker cleanup?
14. Which metrics must be compared to conclude space has been reclaimed?
15. Why must you never delete files directly inside a blob store?

**Completion Criteria:** learners can explain soft delete/hard delete, distinguish Cleanup Policy from Trash/Purge, identify proper compact tasks and backend behaviors, configure appropriate retention windows, handle Docker cleanup cautiously, and prove storage reclamation via task logs and storage metrics without desynchronizing the database/blob store.
