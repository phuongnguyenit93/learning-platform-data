# Evaluating a Data Repair Plan Only with Valid Cause and Proper Guidance

## 1. Context: When Does Nexus Need Data Repair?

Sonatype Nexus Repository stores artifact contents in blob stores and stores metadata, configuration, and component information in a database. These three parts must align for Nexus to properly browse, search, download, and manage artifacts.

Several incidents can cause them to diverge:

- The database was restored from a backup taken at a different time than the blob store backup.
- Failover to another region occurred after the database and storage were captured at two different timestamps.
- Binaries remain in storage while database metadata was lost.
- The database holds records while metadata files or binaries are missing.
- Artifacts were soft-deleted while recovery needs to restore an earlier state.
- An interrupted restore or migration left behind inconsistent data.

When encountering symptoms such as search missing artifacts, wrong component counts, or files failing to download, repair tasks may immediately come to mind. However, an isolated symptom alone does not prove the database and blob stores are out of sync. Search indexes, repository metadata, permissions, networking, storage backends, and client caches can cause similar symptoms.

The topic of this lesson is **evaluating a data repair plan only with valid cause and proper guidance**. The focus is gathering evidence, classifying incidents, choosing the right version-specific repair workflow, scoping impact, and establishing hold points before altering data.

This lesson belongs to the **Backup and Recovery** chapter in the module on operating Sonatype Nexus Repository to manage, distribute, and control artifacts in build/release pipelines.

After this lesson, you will be able to:

1. Distinguish database rows, component metadata files, and artifact binaries.
2. Identify causes that create database/blob store discrepancies.
3. Distinguish search index errors from lost component metadata.
4. Determine when a Data Repair Plan is needed and when data repair is not needed.
5. Understand the two-step plan and execution data repair workflow starting in Nexus 3.83/3.84.
6. Use Dry Run, time windows, blob stores, and repository scoping to limit impact.
7. Evaluate plan reports before execution.
8. Use Recovery Mode per appropriate procedures.
9. Distinguish the new workflow from legacy reconcile tasks on earlier versions.
10. Prepare backups, restores, evidence, approvals, and post-recovery verification.

> Repair procedures depend on Nexus Repository version, database, blob store, and deployment model. Starting in the Nexus Repository 3.83/3.84 line, legacy reconcile tasks were replaced by Data Repair Plan and Execute Data Repair Plan. Consult version-specific documentation and follow Sonatype Support guidance for incidents risking data loss. Never run repair tasks as routine maintenance.

## 2. Data Model to Understand Before Repairing

### 2.1. Three Sources of Information Related to an Artifact

When an artifact is added to Nexus, three pieces of information must stay synchronized:

1. **Binary:** the artifact content file written to blob storage.
2. **Metadata file:** the metadata file accompanying the binary, describing static properties of the artifact.
3. **Database row:** the database entry used by Nexus to manage components, assets, repositories, and state.

The write process can be interrupted mid-step, or backups/restores may capture the three sources at different timestamps. During recovery, repair tasks compare and reconcile discrepancies.

### 2.2. Example of a Maven Component

A Maven component may contain:

~~~text
com.acme:billing-core:3.4.1
  billing-core-3.4.1.pom
  billing-core-3.4.1.jar
  billing-core-3.4.1-sources.jar
~~~

Each asset ties to a binary in the blob store and metadata/database entries. If database rows vanish while binaries/metadata remain, Nexus may be able to recreate records based on existing information.

If binaries are lost while database rows remain, data repair cannot regenerate artifact bytes on its own. You must restore blobs from backup or republish artifacts from trusted sources.

### 2.3. Conceptual State Matrix

| Database Row | Metadata File | Binary | Assessment |
| --- | --- | --- | --- |
| Present | Present | Present | Complete state, typically no action needed |
| Missing | Present | Present | Records may be recoverable from metadata/binary |
| Present | Missing | Present | Assess metadata regenerability |
| Present | Present | Missing | Database/metadata reference content no longer present |
| Missing | Missing | Present | Binary exists but lacks identifying info; repair is limited |
| Missing | Present | Missing | Metadata lacks binary to recover content |
| Present | Missing | Missing | Record may be a stale reference; requires verification |
| Missing | Missing | Missing | No data to repair; search other backups/sources |

This is a conceptual model for interpreting reports. Specific actions for each case depend on task version, artifact type, and discovered data. Do not infer actions blindly from this table to edit production.

### 2.4. Metadata Repair Differs from Binary Recovery

Data repair can recover metadata when artifact binaries remain in storage with sufficient details to reconstruct records. If binaries are lost, the task cannot recreate contents from database paths or checksums alone. In that case, you must:

- Recover blob stores from an accurate backup/snapshot.
- Restore from a consistent object storage copy/replica.
- Republish artifacts from trusted build outputs if appropriate.
- Verify checksums/signatures before letting consumers use them.

Do not treat a recreated record as proof that artifact bytes were recovered.

## 3. Distinguishing Data Repair from Other Failures

### 3.1. Search Index Errors

Symptoms:
- Components appear in Browse/direct downloads, yet Search API does not return them.
- Stale search results after uploads/deletes.
- Search index out of sync with repository contents.

Remediation may be `Repair - Rebuild repository search` or `Rebuild Index` per version docs. This is index repair; it is not database/blob store data repair.

Search rebuild tasks can take a long time and, if cancelled, may leave the index partially rebuilt. Do not run `Data Repair Plan` merely because the Search API returns fewer results.

### 3.2. Browse Tree Errors

Symptoms:
- Search or direct paths still work, yet the Browse tree is missing/un-updated.

`Repair - Rebuild repository browse` may be needed. This task rebuilds browsing data from the database; it does not recover lost binaries.

### 3.3. Incorrect Blob Store Usage Metrics

If displayed capacity looks wrong while downloads still work, distinguish inaccurate metrics from genuinely missing blobs. The `Repair - Recalculate blob store storage` task is designed to fix inaccurate storage size figures and runs slowly; use it only with evidence of metric inaccuracy, not as a substitute for data repair.

### 3.4. Cleanup/Soft Delete

Cleanup Policies can remove components from active Browse while blobs remain soft-deleted. This is intentional cleanup lifecycle behavior, not inherently an inconsistency. Trash/Purge and Compact blob store also have their own lifecycles.

Before repairing, determine whether an artifact was cleaned up, purged, or hard-deleted by policy. Do not restore an intentionally deleted component without owner/retention policy approval.

### 3.5. Permissions or Repository State

401/403 responses, Offline repositories, group member ordering, proxy auto-block, and upstream errors are not evidence of database/blob inconsistency. Before repairing:
- Check identities and privileges.
- Check repository states and group memberships.
- Check proxy remote states.
- Check direct asset URLs and logs.
- Check client caches.

### 3.6. Initial Decision Table

| Symptom | First Check | Immediate Data Repair Appropriate? |
| --- | --- | --- |
| Missing from Search, direct download works | Search index | No |
| Missing from Browse, present in Search | Browse tree | No |
| 403 on download | RBAC/anonymous/content selectors | No |
| Proxy unavailable | Remote/network/TLS/auto-block | No |
| Wrong blob size metric, downloads fine | Storage metrics task/logs | No |
| Artifact missing after cleanup | Cleanup/Trash/Purge/retention | Not yet; verify intent |
| DB restore and blobstore snapshot skewed in time | Backup timeline, DB/blob evidence | Data repair may be needed |
| Region failover, binaries exist without metadata | Failover timeline, storage/DB evidence | Data repair may be needed |
| DB row references asset with missing binary | Backups, object storage, file evidence | Recover binary or handle reference per plan |

## 4. Causes of Discrepancies

### 4.1. Database and Blob Store Backups at Different Times

Example:
- Database backup at 01:00.
- Blob store snapshot at 01:20.
- Artifact uploaded at 01:10.

Upon restore:
- Database backup lacks rows for the new artifact.
- Blob store snapshot contains the binary and metadata for the artifact.
- Nexus may see binaries lacking database records.

The reverse can also happen: the database backup contains records while an older blob snapshot lacks the binaries.

This is why Sonatype recommends scheduling database and repository data backups close together in time to minimize skew. Discrepancies can still occur during recovery; Data Repair Plan helps analyze and handle them based on available data.

Sources: [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html), [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html).

### 4.2. Cross-Region Failover

Failover may rely on database replicas and blob store replicas with different replication lag. An artifact written to storage before the database finishes replicating—or a database replicated before blobs arrive—creates inconsistency.

Do not immediately run repair right after failover. First determine:
- Source/target regions.
- Database recovery point timestamp.
- Storage replication status.
- Network/replication lag.
- Whether write freeze or fencing was respected.
- Whether any writer remained active in the old region.

If two regions continue writing simultaneously, reconciliation cannot fix the root consistency issue and can complicate recovery.

### 4.3. Incorrect or Partial Backup Restores

Examples:
- Database restored without restoring blob stores.
- Only a subset of database files from a timestamp restored.
- A blob store omitted.
- Required Node ID/configuration not restored.
- Object storage versioning/lifecycle incompatible with backup.

Data repair should run only after confirming required components were restored. Never use repair to cover up missing backups.

### 4.4. Storage Backend Errors

Blob stores may have missing, corrupted, or unreadable objects due to IAM permissions, networking, disk failures, or external lifecycle policies. Before repairing:
- Check backend health.
- Verify object/file existence.
- Verify read/write permissions.
- Check provider versioning/replication/lifecycles.
- Check checksums or corruption evidence.
- Ensure storage stability before generating a data repair plan.

If underlying errors persist, repair plans may reflect transient states and lead to inappropriate actions.

## 5. Data Repair Workflow by Nexus Version

### 5.1. Nexus Repository 3.83.0 and Later

Sonatype introduced the new Data Repair workflow in Nexus Repository 3.83.0 and renamed the tasks in the UI starting in Nexus 3.84.0:

| Old Name | New Name |
| --- | --- |
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |
| Repair - Reconcile Component Database From Blob Store | Replaced for recovery scenarios by Data Repair Plan/Execute |

Legacy `Reconcile Component Database From Blob Store` tasks are automatically removed upon upgrading to Nexus Repository 3.83.0 or later per release notes. Do not recreate legacy tasks by copying old configurations post-upgrade.

Sources: [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html), [Nexus Repository 3.83.0–3.83.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-83-0-release-notes.html).

### 5.2. Two-Phase Workflow

**Phase 1 — Repair - Data Repair Plan**

- Select the blob store to analyze.
- Limit the blob creation timeframe if appropriate for recovery scope.
- Optionally prioritize repositories so critical artifacts process first.
- Run the plan in Dry Run mode when previewing is needed.
- Inspect plan details and the reconciliation report.
- Confirm planned actions before executing.

**Phase 2 — Repair - Execute Data Repair Plan**

- Select the generated and reviewed plan.
- Confirm blob store/repositories/time range.
- Execute per approved plan.
- Monitor task states/logs/reports.
- Verify components/assets post-repair.

Both phases can take considerable time. Sonatype documentation recommends scoping tasks to limit duration and prioritizing critical repositories. Each blob store is analyzed sequentially; selecting multiple blob stores extends runtime.

### 5.3. Why Generate a Plan Before Executing?

Planning enables operators to:
- See how many blobs need analysis.
- Inspect where database rows, metadata, and binaries differ.
- Identify candidate actions.
- Scope repositories/time windows.
- Detect data insufficient for restoration.
- Establish approvals before altering the database/metadata.

Never immediately execute an unreviewed plan. Dry Run and plan details are critical control points to prevent misguided modifications.

### 5.4. Time-Based Scoping

Data Repair Plan can focus on blobs created within a configurable number of days or time range. This narrows analysis scope and prioritizes data from the recent recovery.

However, too narrow a time window may miss earlier skewed artifacts. Determine the window based on:
- Database backup timestamp.
- Blob store snapshot/replication timestamp.
- Failover/restore time.
- At-risk upload window.
- Reconciliation evidence/logs.

Do not pick 1 day just because the task runs faster if the incident spanned 1 week.

### 5.5. Repository Prioritization

All repositories in a blob store are verified by the process; specific repositories can be prioritized so they are handled earlier in large blob stores. Prioritization does not mean other repositories are skipped.

Order priority by:
- Artifacts serving production.
- Repositories with high incident impact.
- Repositories with pipelines needing earliest recovery.
- Dependencies of critical systems.
- Repositories with clearest evidence of discrepancy.

### 5.6. Legacy Blob Layout

Starting in Nexus 3.83.0, Sonatype introduced a date-based blob store layout to speed up recovery. Blobs added post-upgrade use the new layout, while older blobs may remain in the legacy `vol/chap` layout.

For legacy data, Data Repair Plan relies on reconciliation log files to detect mismatches within the timeframe. Per current documentation, logs reside under the `reconciliation` directory inside the blob store. If binaries exist solely on disk without entries in reconciliation logs, the task may not detect them the way it does with the new layout.

Therefore, do not interpret "plan found no old blobs" as proof those blobs no longer exist. For legacy data, follow Sonatype guidance for specific logs/layouts.

## 6. Recovery Mode and Controlling Conflicting Tasks

### 6.1. What Is Recovery Mode?

Recovery Mode is an operational state supporting database and blob storage reconciliation. When enabled, Nexus:
- Sets the Recovery Mode flag.
- Displays a warning to administrators.
- Automatically cancels documented conflicting background tasks, such as Asset Blob Cleanup, Compact Blob Store, Repository Move, and Blob Store Group Member Removal.

The goal is preventing tasks from continuing to alter storage/metadata while repairing consistency.

Source: [Recovery Mode](https://help.sonatype.com/en/recovery-mode.html).

### 6.2. When to Enable It?

Enable only when performing a recovery procedure that calls for Recovery Mode per documentation/support guidance. Do not enable it for routine checks or as a substitute for ordinary maintenance mode.

Before enabling:
1. Notify incident/change owners.
2. Assess consumer impact.
3. Verify backup and storage consistency.
4. Stop or handle tasks outside the auto-cancelled set.
5. Record task states prior to recovery.
6. Ensure admins can manage Nexus throughout recovery.

Recovery Mode does not repair data by itself. It controls conflicting tasks while operators run Data Repair Plan and Execute Data Repair Plan.

### 6.3. Exiting Recovery Mode

Per current guidance:
- Administrators need admin privileges.
- Both reconciliation tasks must have stopped or completed.
- Use the documented Management Page or API to exit.
- After exiting, confirm task states and Nexus health.

Do not exit Recovery Mode while plan/execute tasks are still running or before obtaining a complete reconciliation report.

### 6.4. Conflicting Tasks and Tasks Not Auto-Cancelled

Recovery Mode specifies particular background tasks that get automatically cancelled. You must still inspect the entire task list and maintenance automation to ensure no other job continues mutating data.

If scheduled tasks re-trigger during recovery, pause them per change procedures and re-enable them after recovery completes.

## 7. Older Versions and Legacy Tasks

### 7.1. Prior to Nexus 3.83

Older versions include the `Repair - Reconcile component database from blob store` task. Documentation describes this task for recovering lost component metadata when restoring content from backups and database/blob stores are out of sync.

Legacy task:
- Finds blobs missing linked metadata.
- Restores component metadata using information inside the blob store.
- Must not run during normal operations.
- Can be resource-intensive and lacks the flexible scoping/preview of the new Data Repair Plan.

Use only when your actual version supports this task and version-specific documentation directs it. Do not apply legacy task names to 3.83+.

### 7.2. Nexus 3.83/3.84 and Later

Use the Data Repair Plan and Execute Data Repair Plan workflow. UI task names changed in 3.84.0 per Sonatype documentation. API operations and response schemas should also be retrieved from the Swagger/REST API Reference of your exact instance.

### 7.3. Workflow Selection Table

| Nexus Version | Approach |
| --- | --- |
| Before 3.83.0 | Read version guidance; use legacy reconcile task only with valid recovery cause and approval |
| 3.83.0 | Data Repair Plan/Execute introduced; UI naming may reflect transitional naming |
| 3.84.0 and later | Use new names `Repair - Data Repair Plan` and `Repair - Execute Data Repair Plan` |
| Unknown version | Verify version/build before creating or invoking tasks |

Do not upgrade mid-recovery while repair is running. If an upgrade is needed, finish or halt recovery per support direction first.

## 8. Backups and Preparation Before Repairing Data

### 8.1. Protecting Both Database and Blob Stores

Nexus stores metadata/configuration in the database and binaries in blob stores. Backups must include both along with required data/configuration files.

Sonatype recommends backing up the database and repository data at roughly the same time to reduce discrepancies on restore.

Source: [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html).

### 8.2. H2

For H2:
- Use offline backups while Nexus is stopped.
- Or use the `Admin - Backup H2 Database` task.
- The H2 task temporarily suspends database writes while creating backups.
- Restores must use all database files from the same timestamp, never restoring individual files separately.
- Restore blob stores matching the database backup timestamp.
- When moving to another server, restore the Node ID per procedure.

Source: [Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html).

### 8.3. PostgreSQL

For PostgreSQL-backed deployments:
- Use PostgreSQL-native tools or the infrastructure provider's backup capabilities.
- Coordinate database recovery points with blob store snapshots/replication.
- Verify database integrity post-restore.
- Monitor replication lag and write fencing during failover.
- Restore alongside required config/file system data per deployment guide.

Never copy live database files as a PostgreSQL backup method. Use appropriate database-native workflows.

Source: [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html).

### 8.4. Preserving Backup Evidence

Record:
- Backup ID and timestamp.
- Database type/version.
- Blob store name/backend/snapshot ID.
- Region/account/bucket or filesystem path.
- Encryption/key reference.
- Node ID/configuration backup.
- Expected RPO/RTO.
- Restore test results.
- Backup owner.

Do not record secrets, access keys, or private keys in recovery tickets.

### 8.5. Inconsistent Backups Must Also Be Recognized

If database and blob store backups skew in time, do not mask the problem by restoring only one side and assuming Nexus auto-syncs. Record the skew window and use Data Repair Plan to evaluate supported scenarios. A plan cannot regenerate binaries lost from every backup/replica.

## 9. Decision Tree: Should You Repair Data?

~~~mermaid
flowchart TD
  A["Artifact/search/browse/download symptom present"] --> B["Verify version, logs, repositories, and permissions"]
  B --> C{"Does artifact exist via direct path or storage evidence?"}
  C -->|"Yes, Search only broken"| D["Check/rebuild search index"]
  C -->|"Yes, Browse only broken"| E["Check/rebuild browse data"]
  C -->|"Yes, storage metric wrong"| F["Evaluate recalculating storage metrics"]
  C -->|"Unclear / restore / failover"| G["Cross-check DB, metadata, binary, backup timeline"]
  G --> H{"Evidence of DB/blobstore skew?"}
  H -->|"No"| I["Do not run data repair; continue investigation"]
  H -->|"Yes"| J["Backups, change approval, version-specific guidance"]
  J --> K["Recovery Mode if procedure requires"]
  K --> L["Data Repair Plan / Dry Run"]
  L --> M["Review plan and reconciliation report"]
  M --> N{"Valid action and within scope?"}
  N -->|"No"| O["Stop, collect more evidence/escalate"]
  N -->|"Yes"| P["Execute Data Repair Plan"]
  P --> Q["Verify artifacts, checksums, search, and consumers"]
  Q --> R["Exit Recovery Mode and close incident"]
~~~

The decision tree emphasizes that data repair is an option after determining root cause, not a knee-jerk first reaction when an endpoint fails.

## 10. Evaluating the Plan Before Execution

### 10.1. Checking Scope

Read the plan and verify:
- Which blob stores are selected?
- Which repositories are prioritized?
- Does the time window cover the backup/failover mismatch?
- Are out-of-scope production components matched?
- Are intentionally soft-deleted/purged artifacts included?
- Are there legacy blobs/metadata unrecognized by the task?

If a plan covers an entire large blob store while the incident occurred only within a narrow time window, narrow the scope if the procedure permits.

### 10.2. Reviewing Each Scenario/Action

Inspect DB row, metadata, and binary scenarios:
- No action when all three are intact.
- Restore metadata/DB row when source data is sufficient.
- Notify/report when an action cannot be automatically determined.
- Handle soft-deleted artifacts per actions allowed by task/support guidance.
- Avoid assuming every mismatch is automatically repaired.

Inspect `plan-details` and notify/action reports. If actions are unclear or data is insufficient, stop and consult Sonatype Support.

### 10.3. Dry Run

Use Dry Run to preview changes prior to executing when supported by the task/version. Dry Run is neither a backup nor a substitute for approval. Record:
- Plan ID.
- Start/end.
- Scope.
- Summary actions.
- Report details.
- Operator.
- Review/approval.
- Execute/hold decision.

### 10.4. Do Not Arbitrarily Expand Scope

If one repository has an error, do not select every blob store merely to increase the odds of finding something. Choose scope based on evidence. With multiple blob stores, documentation notes each store is analyzed sequentially, so adding stores increases recovery duration.

## 11. Executing and Verifying Post-Repair

### 11.1. Before Execution

Checklist:
1. Accurate Nexus version and Data Repair task.
2. Required backups protected.
3. Recovery Mode in the exact state required by procedure.
4. Conflicting background tasks handled.
5. Data Repair Plan completed.
6. Plan details reviewed and approved.
7. Maintenance/incident owner monitoring.
8. Consumer impact and communications agreed.

### 11.2. During Execution

Monitor:
- Task ID/plan ID.
- Currently processing blob store.
- Repository priority.
- Progress/elapsed time.
- Errors/warnings.
- Database/storage health.
- Nexus logs.
- Consumer request failures.
- Conflicting tasks.

Do not restart Nexus or cancel the task merely because progress seems slow. Consult task semantics, support guidance, and logs before deciding.

### 11.3. After Execution

Verify:
- Repository browse and search.
- Component/asset counts within scope.
- Direct download URLs.
- Checksums against backups/build outputs.
- No remaining missing blob errors.
- Maven/npm/Docker/Raw consumers working.
- Repository/group permissions remain intact.
- Reconciliation reports archived.
- Recovery Mode exited per procedure.
- Scheduled tasks restored if paused.

### 11.4. Sampling Representative Artifacts

Select artifacts from each repaired repository:
1. Record component/asset identity.
2. Download via repository endpoint.
3. Compute SHA-256 locally.
4. Compare against trusted digests from builds/manifests/backups.
5. Verify client resolution per format.
6. Verify critical release artifacts remained unaltered.

Some checksum metadata can be regenerated from existing files; that does not prove trusted provenance. Compare against an independent digest source.

## 12. Do Not Run Repair Without Cause

### 12.1. Insufficient Signals

Do not run Data Repair merely because:
- Search is slow.
- Browse tree has not updated.
- Component counts changed after cleanup.
- Disk usage looks wrong.
- A client received 404.
- Proxy upstream timed out.
- A repository is offline.
- A user lacks read permissions.
- A cleanup task is running.
- Dashboard metrics lag.

Each symptom has its own investigative path.

### 12.2. Cases Requiring Escalation First

Escalate to Sonatype Support or DBA/storage owners when:
- Signs of database corruption appear.
- Blob stores hold binaries lacking metadata/reconciliation logs.
- Widespread missing blobs or checksum corruption occurs.
- Restoring from mismatched backups causes data loss.
- Recovery Mode fails to behave as documented.
- Data Repair Plan proposes unexpected actions.
- Tasks fail or stall with unexplained errors.
- Nexus HA/failover has active writers across multiple regions.
- Direct database edits or external file/object storage operations are needed.

Never run direct SQL to insert/delete component rows or manually alter blob metadata without explicit Sonatype-supported procedures.

### 12.3. Prohibited Actions in Standard Runbooks

- Editing the database directly to make components appear.
- Deleting files/blob objects based on guessed paths.
- Running legacy reconcile tasks on newer versions.
- Running `Repair - Reconcile Component Database From Blob Store` during normal operations.
- Running data repair on a recurring schedule.
- Executing unreviewed plans.
- Running repair concurrently with compact/cleanup/repository move altering the same data.
- Restoring mismatched database and blob stores without a reconciliation plan.

## 13. Troubleshooting and FAQs

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Data Repair Plan` does not appear | Different Nexus version/edition/task UI | Check version, release notes, and task docs |
| Legacy reconcile task vanished post-upgrade | Replaced starting in 3.83+ | Use Data Repair Plan/Execute |
| Plan fails to find old blobs | Legacy `vol/chap` layout lacks reconciliation logs | Check layout and logs per Sonatype guidance |
| Plan runs very long | Multiple blob stores or wide time window | Narrow scope/prioritize repos where appropriate |
| Plan reports no action | All three data sources already aligned | Do not execute just to test |
| Dry Run action unclear | Missing data or scenario needing review | Stop and ask Support |
| Execution fails | DB/blobstore/network/permission issue or task conflict | Keep logs; do not blindly retry |
| Artifact binary exists but DB row missing | Backup/failover mismatch | Data Repair Plan may recover metadata |
| DB row exists but binary lost | Missing blob backup/replication | Restore blobs from backup/replica or controlled republish |
| Search still misses items post-repair | Search index un-rebuilt or client cache | Separate index checks from data repair |
| Recovery Mode will not exit | Reconciliation task still running or missing admin privilege | Check task state and exit conditions |
| Consumers download wrong artifact | Group order/cache/manifest/checksum issue | Verify direct repository and digests |
| Repair restores soft-deleted artifacts | Unclear cleanup semantics and recovery scope | Review report, retention, and intended delete state |
| Database and blob stores keep diverging | Active writer/replication or unsynced backups | Halt recovery, resolve write fencing/replication |
| H2 restore fails | Missing DB files from same timestamp or matching blob backup | Repeat per H2 restore procedure |

### 13.1. Initial Investigation Runbook

1. Record Nexus version, database type, and blob store backend.
2. Record incident time, restore/failover timeline, and recent changes.
3. Identify exact affected artifacts/repositories.
4. Test direct downloads, Search, Browse, and RBAC separately.
5. Inspect Nexus logs, task logs, and storage provider logs.
6. Check whether cleanup/Trash/Purge are involved.
7. Cross-check database backups, blob snapshots/replication, and Node ID/config.
8. Confirm evidence of DB/metadata/binary mismatch.
9. Look up version-specific repair procedures and prepare a plan.
10. Review the plan/Dry Run before executing.

### 13.2. Controlled Recovery Runbook

1. Notify incident/recovery owner.
2. Protect backups and preserve evidence.
3. Eliminate write/failover ambiguity per recovery architecture.
4. Enable Recovery Mode if required by procedure.
5. Run `Repair - Data Repair Plan`.
6. Review plan details and reconciliation report.
7. Approve scope/actions.
8. Run `Repair - Execute Data Repair Plan`.
9. Monitor tasks and Nexus health.
10. Verify artifacts/checksums/consumers.
11. Exit Recovery Mode once both tasks have stopped/completed.
12. Restore schedulers/traffic and close the incident.

## 14. Practice Lab: Deciding Whether Data Repair Is Necessary

### 14.1. Lab Context

A Nexus lab running Nexus Repository 3.84+ and PostgreSQL, with:
- A Maven hosted repository.
- An npm hosted repository.
- One file blob store.
- One S3 blob store.
- Database backup and blob store snapshot with skewed timestamps.

Do not practice on production. Create dedicated test artifacts and keep independent checksums.

### 14.2. Part A — Classifying Symptoms

Create or simulate these scenarios:
1. Search misses a component, yet direct download works.
2. Browse tree is missing a component.
3. Database backup is older than the blob snapshot; binary/metadata exist without a DB row.
4. DB row exists, yet the test file is absent from the blob store.
5. A component was cleaned up/soft-deleted per policy.

For each scenario, state clearly whether evidence warrants data repair or a different task.

### 14.3. Part B — Creating a Data Repair Plan

In a lab with recoverable backups/snapshots:
1. Record database and storage snapshot timestamps.
2. Select the relevant blob store.
3. Choose an appropriate time range.
4. Prioritize the repository needing recovery.
5. Enable Dry Run.
6. Generate the plan and save the ID/report.

### 14.4. Part C — Reviewing the Plan

Review each action:
- Is the DB row present or missing?
- Is metadata present or missing?
- Is the binary present or missing?
- Is the action restore, notify, or no action?
- Are components outside the time window affected?
- Are soft-deleted assets meant to stay deleted?
- Are there legacy blob layout/logging limitations?

Approve only if actions fall within confirmed recovery scenarios.

### 14.5. Part D — Execute and Verify

1. Use Recovery Mode per lab guidance if required by procedure.
2. Confirm conflicting tasks are handled.
3. Execute the approved plan.
4. Inspect task logs and reconciliation reports.
5. Confirm components/assets appear in the right repository.
6. Download and compare SHA-256 against the original artifact.
7. Test Maven/npm client resolution.
8. Exit Recovery Mode when tasks finish.

### 14.6. Part E — Testing Non-Repair Scenarios

For broken search indexes where direct paths work, plan an index rebuild instead of data repair. For repository 403 errors, fix RBAC in the lab. For intentionally cleaned-up components, check Trash/retention and do not blindly restore them.

The goal is proving the learner knows when to stop and pick the right task—not running repair as often as possible.

### 14.7. Evidence Form

~~~text
Nexus version/build:
Database type/version:
Blob store name/type:
Incident ID:
Affected repository:
Affected component/asset:
Symptom:
Direct download result:
Search/Browse result:
RBAC check:
Cleanup/Trash/Purge check:
Database backup timestamp:
Blob store snapshot timestamp:
Failover/replication timeline:
DB row state:
Metadata file state:
Binary state:
Repair task version/name:
Recovery Mode state:
Plan ID:
Dry Run enabled:
Time range:
Repository priority:
Planned actions:
Review/approval:
Execute result:
Reconciliation report:
Checksum verification:
Consumer verification:
Known gaps:
Owner/support case:
~~~

### 14.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Root cause | Backup/restore/failover timeline established |
| Three data sources | DB row, metadata, and binary distinguished |
| Unrelated errors | Search/Browse/RBAC/proxy/cleanup ruled out |
| Version | Task matches Nexus version |
| New repair plan | Plan ID and Dry Run used where supported |
| Scope | Blob store/time window/repositories reviewed |
| Action | Every scenario evaluated |
| Recovery Mode | Entered/exited per procedure |
| Backups | DB and blob stores restorable |
| Execution | Approval and task logs present |
| Integrity | Digests/checksums and client resolution verified |
| Audit | Reconciliation report, owner, and incident ID saved |
| No unwarranted repair | Non-repair cases handled with the right alternative tasks |

## 15. Self-Assessment Questions

1. Why does Nexus need database rows, metadata files, and binaries synchronized?
2. Which case can data repair recover when binaries exist while DB rows are missing?
3. Why can database backups and blob store snapshots from different timestamps cause mismatches?
4. How do search index errors differ from data inconsistency?
5. When should `Repair - Rebuild repository search` be used instead of `Data Repair Plan`?
6. How did Nexus 3.83/3.84 change the reconciliation workflow?
7. What roles do the two phases `Data Repair Plan` and `Execute Data Repair Plan` serve?
8. How does Dry Run reduce risk?
9. How do time windows and repository prioritization impact recovery?
10. What does Recovery Mode do to conflicting background tasks?
11. Why shouldn't component database reconciliation run during normal operations?
12. What limitation does the legacy `vol/chap` blob layout have in detecting blobs?
13. If a database row exists while the binary is lost, can data repair recreate the bytes?
14. What conditions must be satisfied before exiting Recovery Mode?
15. What evidence confirms repair succeeded and artifacts remain intact?

**Completion Criteria:** learners propose data repair only after proving database/metadata/blob mismatches caused by backup, restore, or failover; select tasks matching the Nexus version; generate and review Data Repair Plan/Dry Run prior to execution; control Recovery Mode and conflicting tasks; verify artifacts via downloads, checksums, and reconciliation reports; and know when to stop/escalate if a plan lacks valid justification.
