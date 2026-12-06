# Checking Capacity, Data Backlogs, and Cleanup Tasks

A service can operate normally today while steadily approaching a resource limit. A growing volume, accumulating queue, bloating database table, unretained logs, or a failing cleanup task can gradually degrade a service until it stops accepting requests. When an issue is only noticed once the disk is full or the backlog has grown too large, operations teams often no longer have enough time to handle it safely.

Checking capacity and data backlogs means measuring resource utilization, growth rate, unfinished work, and estimated time before hitting thresholds. Cleanup tasks remove or transition data, files, and resources that have reached end-of-life per approved policy. Both activities must go hand in hand: measurement indicates what needs attention; cleanup executes controlled changes and provides evidence that resources were freed without losing data that is still required.

In production operations, cleanup is not simply deleting old files or deleting expired records. An object may be a log needed for investigation, a backup needed for recovery, data under legal hold, a temporary file still open by a process, or a queue message waiting for a consumer. Therefore, before deleting, you must know the owner, purpose, retention, usage state, dependencies, and how to recover if the operation is wrong.

In an Operational Readiness Review (ORR), the service must demonstrate a resource inventory, capacity baselines and trends, alerts before resource exhaustion, backlogs with owners and age limits, approved cleanup policies, controlled cleanup jobs, and verification evidence. A cron job named cleanup does not prove the procedure is safe or effective.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, checking capacity, data backlogs, and cleanup tasks is a routine operational capability for maintaining headroom, controlling growth, and preventing resource faults from impacting availability, performance, data integrity, or recoverability.

## 1. Distinguishing Capacity, Utilization, Backlog, and Cleanup

These terms often appear together but describe different concerns:

| Concept | Meaning | Examples |
|---|---|---|
| Capacity | Maximum capability or budget of a resource that can be provided | Volume size, connection count, throughput |
| Utilization | Amount of resource currently used relative to capacity | Disk 72%, CPU 65%, pool 80% |
| Headroom | Portion of capacity remaining that can be used safely | 28% volume space remaining |
| Growth rate | Rate at which utilization increases over time | Growing 4 GB/day |
| Backlog | Work or data waiting to be processed | 2 million unconsumed messages |
| Queue age | Age of the oldest incomplete work item | Oldest message waiting 18 minutes |
| Retention | Duration or condition for which data must be kept | Keep audit logs for 365 days |
| Cleanup | Process of removing or transitioning end-of-life data/resources | Delete expired temporary files |
| Compaction | Reorganizing data to reduce redundant storage overhead | Database vacuum/compaction |
| Archiving | Moving infrequently accessed data to an appropriate storage tier | Archive closed logs |
| Purging | Deleting data under approved conditions | Purge records past retention |
| Reclamation | Reclaiming freed resources | Return volume quota or storage blocks |

Capacity and utilization assess current resources. Backlog shows unfinished work that can keep growing even while CPU or disk remains available. Cleanup is a lifecycle management measure, not a substitute for adding capacity or fixing throughput when the system cannot keep up with load.

## 2. Defining Resource Monitoring Scope

Start with an inventory of resources that can run out, grow unchecked, or hold backlogged data.

Typical scope includes:

- Filesystems, block volumes, partitions, mounts, and ephemeral storage.
- Inodes, file descriptors, and file counts.
- Database datafiles, tablespaces, transaction logs, WAL/binlogs, temp space, and connection pools.
- Object storage, object versions, incomplete multipart uploads, and lifecycle backlogs.
- Message brokers, queues, streams, consumer groups, retry queues, and dead-letter queues.
- Log stores, metrics stores, trace stores, and audit repositories.
- Caches, session stores, and distributed key-value stores.
- Temporary directories, upload staging, and export/import workspaces.
- Backup repositories, snapshots, replicas, and archive tiers.
- Container images, registry layers, build artifacts, and package caches.
- Compute capacity, memory, CPU, connections, threads, workers, and file descriptors.
- Cloud quotas, API quotas, IP addresses, load balancers, volume attachments, and resource counts.
- Batch jobs, scheduled jobs, workflows, and job histories.

Each resource needs a service/asset ID, environment, region, owner, criticality, capacity limit, source metric, alert route, and cleanup policy where applicable. Do not treat every similarly named resource as the same scope: staging, production, DR, and backup repositories may have different retention and deletion permissions.

## 3. Identifying Owners and Usage Purpose

Never clean up a resource merely because its name looks old or it has had no recent traffic. First identify who owns it, what purpose it serves, and which systems depend on it.

Information to record:

- Resource ID and resource type.
- Service, workload, or team using it.
- Environment, account, project, cluster, and region.
- Business/data owner.
- Technical owner and operational owner.
- Data classification.
- Criticality and dependencies.
- Retention/expiration policy.
- Backup/restore coverage.
- Last activity and how activity is measured.
- Deletion authority and approval requirements.
- Contact when ownership is disputed.

If an owner cannot be identified, mark it orphaned or unowned and initiate a verification process. Do not delete a resource just because it lacks an owner in inventory; it might be an older resource still needed for audits, recovery, or low-frequency workloads.

## 4. Establishing Baselines and Measurement Sources

A baseline is normal usage under known load conditions. Without a baseline, teams struggle to distinguish organic growth from anomalies.

For each metric, document:
- Metric name and meaning.
- Unit and conversion rules.
- Resource scope.
- Measurement source and resolution.
- Sampling interval.
- Aggregation method: average, maximum, percentile, or last value.
- Baseline window.
- Load, seasonality, and business cycles during measurement.
- Metric owner.
- Measurement limitations or margins of error.

For example, disk utilization can be measured by allocated bytes or by free space reported by the filesystem. Object storage may count logical bytes, billed bytes, or version counts. A database may report allocated file sizes much larger than active data. Define the metric to make valid comparisons.

### Do not mix capacity types

- Provisioned capacity: capacity provisioned.
- Used capacity: actual capacity in use.
- Allocated capacity: capacity allocated to files/tables/objects.
- Logical size: logical size of data.
- Physical size: actual space on the storage backend.
- Reserved capacity: portion reserved for system needs or growth.
- Recoverable capacity: portion reclaimable after compaction/cleanup.

A database file may not shrink physically even after many rows are deleted. Cleaning up data and returning space to the storage backend are two separate operations.

## 5. Monitoring Filesystems and Volumes

Basic metrics:
- Total capacity.
- Used bytes and free bytes.
- Percentage used.
- Inodes used/free.
- File and directory counts.
- Read/write throughput.
- IOPS and latency.
- Queue depth.
- Mount state and read-only state.
- Volume expansion/quota limits.
- Daily/weekly growth rate.
- Peak usage during busy hours.

Disk percentage may be low while inodes are exhausted by millions of small files. Conversely, plenty of inodes may remain while one large log file fills the volume. Monitor both bytes and inodes.

### Distinguishing filesystem capacity from volume capacity

A volume may be expanded in the cloud without the filesystem having been grown. A filesystem may have space left while a user/project quota is exhausted. A container may hit its ephemeral storage limit even though the node still has free space. Identify the effective limit at each layer.

### Directories that commonly grow quickly

- Application logs.
- Audit/security logs.
- Temporary files.
- Crash dumps and heap dumps.
- Upload/download staging.
- Backup staging.
- Container writable layers.
- Package/cache directories.
- Database temp files.
- Export/report artifacts.
- Spool directories.

Do not apply the same cleanup rule to all of them. Crash dumps may need retention for investigation; audit logs may have mandatory retention; temp files may still be held open by running processes.

## 6. Monitoring Database Capacity

Databases have multiple storage areas and allocation behaviors:

- Data files/tablespaces.
- Indexes.
- Transaction logs, WAL, or binlogs.
- Temporary tablespaces.
- Undo/rollback segments.
- Replication slots or retained logs.
- Materialized views.
- Large objects/blobs.
- Backup staging and exports.
- Database snapshots.
- Free space inside allocated files.

Metrics to monitor:
- Allocated bytes and used bytes.
- Free space in tablespaces.
- Table/index growth.
- Row counts and data volume.
- Transaction log/WAL generation rate.
- Log retention and checkpoint progress.
- Replication lag and retained segments.
- Long-running transactions.
- Temp space usage.
- Connection/session counts.
- Lock waits and query durations.
- Vacuum/compaction progress.
- Backup size and duration.

A long-running transaction can retain WAL or undo segments, causing storage growth even when the application writes little. An abandoned replication slot can retain logs indefinitely. Directly deleting logs while the database still needs them for replication or recovery can destroy recoverability.

### Distinguishing row deletion from space reclamation

Deleting rows may mark pages reusable without reducing file size. Some engines require vacuum, optimize, compaction, or rebuild to reclaim space. These operations can consume I/O, locks, or temporary capacity. Assess impact and run per database engine guidance; never assume DELETE immediately increases free disk space.

## 7. Monitoring Object Storage

Object storage typically grows via primary data, versions, replicas, and incomplete uploads.

Monitor:
- Total object count.
- Logical bytes and billed bytes.
- Object version count and noncurrent versions.
- Delete markers.
- Incomplete multipart uploads.
- Lifecycle rule status.
- Replication status/lag.
- Storage class distribution.
- Retrieval/transition requests.
- Object locks, retention, and legal holds.
- Failed delete/transition operations.
- Prefixes or tenants growing unusually fast.

Versioning can cause delete operations to create delete markers without removing older versions. Lifecycle rules can move objects to archive tiers that still incur charges. Incomplete multipart uploads can hold storage without appearing as completed objects.

Do not delete versions or multipart uploads before checking retention, legal holds, backup policies, and active upload processes.

## 8. Monitoring Queues and Message Backlogs

Backlog is work waiting to be processed. Queue depth alone is insufficient; oldest message age and ingress/egress rates usually indicate risk better.

Monitor:
- Queue depth.
- Oldest message age.
- Ingress rate.
- Egress/consume rate.
- Consumer lag or stream offset lag.
- Retry count and retry age.
- Dead-letter queue depth.
- Poison message count.
- Unacked/in-flight messages.
- Partition skew.
- Consumer availability and concurrency.
- Processing latency.
- Message size.
- Retention/TTL and expiration counts.

If the ingress rate exceeds the egress rate for a sustained period, the backlog will grow. Queue depth may still look within limits while oldest age has already breached SLA. For streams, clearly define whether consumer lag is measured by offset or time; offset gaps do not always equal remaining messages if partitions use compaction or retention.

### Backlog accumulation rate

\[
\text{Net backlog growth} = \text{Ingress rate} - \text{Processing rate}
\]

If the ingress rate is 1,200 messages/minute and the processing rate is 900 messages/minute, the backlog grows by 300 messages/minute. With a 90,000-message backlog, the theoretical drain time at 900/minute with zero new ingress is 100 minutes. In practice, new ingress, retries, and throughput fluctuations continue, so use the net rate and verify capacity.

### A dead-letter queue is not a trash bin

DLQs hold messages that failed processing under current policy. They require an owner, root cause, retention, remediation plan, and controlled replay. Purging a DLQ just to lower queue depth can lose customer transactions or requests. Never bulk-replay without checking idempotency, ordering, and side effects.

## 9. Monitoring Logs, Metrics, and Traces

Observability data can grow very rapidly, especially when debug logging stays enabled too long or metric cardinality climbs.

Monitor:
- Ingestion rate by source/service.
- Stored bytes per day.
- Index/shard/partition counts.
- Retention age and deletion lag.
- Hot/warm/cold tier allocation.
- Query latency and storage latency.
- High-cardinality series.
- Trace sampling rate.
- Dropped events and ingestion throttling.
- Compaction/merge backlog.
- Snapshot/backup usage.
- Audit/security log retention.

Do not arbitrarily shorten retention to fix full storage. Logs may serve incident response, audits, compliance, or forensics. Before changing retention, verify retention requirements and get data/security owner approval.

## 10. Monitoring Caches, Sessions, and Temporary Data

Caches and temporary data usually have TTLs yet can still grow unchecked due to non-expiring keys, omitted TTLs, or failed cleanup schedulers.

Monitor:
- Key count and memory usage.
- Eviction rate.
- Expired key count.
- Keys without TTL.
- Largest keys/values.
- Session count and session age.
- Temp file count/size/age.
- Upload staging age.
- Orphaned temporary objects.
- Cache hit/miss ratio.
- Memory fragmentation.
- Eviction pressure.

Do not broadly flush caches or sessions if doing so could spike database load or log users out. TTL cleanup must be rate-limited and impact-checked.

## 11. Monitoring Compute, Connections, and Quotas

Capacity is not just disk. A service can exhaust:
- CPU quotas or compute credits.
- Memory and swap.
- Worker/thread pools.
- Database connections.
- File descriptors.
- Network connections/NAT ports.
- IP addresses.
- Load balancer targets.
- Cloud API request quotas.
- Container ephemeral storage.
- Kubernetes object quotas.
- Queue partitions or consumer capacity.

A cleanup job can free disk while simultaneously consuming CPU, I/O, and connections, slowing down the service. Monitor both the resources used by cleanup and service resources while the job runs.

## 12. Measuring Growth Rate and Remaining Runway

A current snapshot does not tell you when capacity will run out. Trends over time and forecasts are required.

Simple example:

\[
\text{Daily growth} = \frac{\text{Usage}_{t2} - \text{Usage}_{t1}}{\text{Days between } t1 \text{ and } t2}
\]

\[
\text{Estimated runway} = \frac{\text{Usable free capacity}}{\text{Expected daily net growth}}
\]

With 600 GB usable free and 30 GB/day net growth, estimated runway is 20 days. This is a linear projection and ignores seasonality, spikes, capacity reservations, or operational thresholds. Use multi-window trends and worst-case growth to set alerts.

For queues, calculate runway using oldest message age, net growth rate, and TTL/SLA limits. For connection pools, runway may be time before reaching saturation under concurrency growth. Do not apply byte formulas to every resource type.

### Forecasts must show uncertainty

- Use data spanning long enough to cover business cycles.
- Separate normal growth from spikes.
- Track peaks and percentiles, not averages alone.
- Record capacity change events.
- Account for seasonality, campaigns, batches, and billing cycles.
- Forecast both baseline and high-growth scenarios.
- Place buffers before hard limits.
- Display projected threshold breach dates with confidence levels.

## 13. Setting Risk- and Response-Time-Based Thresholds

No single percentage threshold fits every resource. A volume at 80% growing 1 GB/month differs from one at 80% growing 100 GB/hour.

An alert model may include:

| Level | Meaning | Action |
|---|---|---|
| Info | Notable change but ample headroom remains | Record and watch trend |
| Warning | Risk of hitting threshold within expected lead time | Owner investigates and plans |
| High | Low headroom or backlog age exceeding target | Prioritize remediation, potentially shed load |
| Critical | Near hard limit or service/data integrity threatened | Incident response and containment |
| Exhausted | Resource depleted or job cannot continue | Restore capacity per runbook |

Thresholds must consider:
- Hard limits and reserved capacity.
- Growth rate.
- Time required to expand.
- Time required for safe cleanup.
- Blast radius if exhausted.
- Whether the service degrades before failing.
- Alert delivery and on-call response time.

### Alert example

A volume has a 1 TB hard limit, but needs 100 GB headroom reserved for compaction and recovery. The usable limit is only 900 GB. If it grows 25 GB/day and expansion takes 3 days, the warning must trigger early enough to act within 3 days plus a buffer. Waiting until 95% of total volume may already be too late.

## 14. Identifying Cleanup Candidates

An object only becomes a cleanup candidate when sufficient information exists:
- Object type and location.
- Owner or ownership rule.
- Last modified/last accessed or lifecycle state.
- Retention requirement.
- Legal hold/backup/dependency status.
- Current usage and impact if deleted.
- Proposed cleanup rationale.
- Recovery method or regeneration source.
- Scope and expected quantity.
- Required approvals.

Common candidates:
- Expired temporary files.
- Delivered export artifacts past retention.
- Cache keys past TTL.
- Archived logs past retention.
- Confirmed redundant snapshots.
- Container images no longer deployed or needed for rollback.
- Orphaned volumes verified to have no attachments/dependencies.
- Expired multipart uploads with no active upload process.
- Expired queue messages per policy.
- End-of-life database records verified for archiving/holds.
- Regenerable build artifacts and package caches.

Do not infer “unused” solely from last access timestamps; systems may not update access times, object storage may not provide that metric, or the resource may only be used for DR.

## 15. Retention Policies and Data Lifecycles

Retention must originate from business, legal, compliance, security, and data governance requirements. Each data class may have different retention periods.

Policies should define:
- Data class and purpose.
- Retention start event.
- Retention duration.
- Legal/regulatory/contractual requirements.
- Legal holds and investigation holds.
- Archive tier.
- Deletion method.
- Backup retention and backup expiry.
- Data residency or tenant boundaries.
- Approval authority.
- Post-deletion evidence to retain.
- Exception handling procedure.

Retention may begin at record creation, transaction completion, contract end, or account closure. Do not count from the time a file was copied to archive if policy requires counting from the business event.

### Distinguishing archive from delete

Archiving moves data to an appropriate retention store, typically lowering cost or primary system load, while the data still exists. Deleting/purging removes data under defined conditions. Moving to archive does not automatically fulfill data deletion obligations; conversely, deleting primary records does not ensure backups and replicas have reached end-of-life.

## 16. Checking Legal Holds and Preservation Requirements

Before purging, check:
- Legal holds.
- Litigation/investigation holds.
- Security incident evidence preservation.
- Audit requirements.
- Contractual retention.
- Financial/transaction record retention.
- Regulatory retention.
- Backup/DR requirements.
- Data subject requests or deletion restrictions per policy.

If a hold exists, the candidate must be excluded from cleanup scope or routed through an authorized exception workflow. Cleanup jobs must never ignore holds because a TTL expired. Holds need a source of truth, owner, and up-to-date status; do not rely on an unsynchronized boolean column.

## 17. Designing Cleanup Policies

A cleanup policy may include:

| Field | Purpose |
|---|---|
| Policy ID/version | Identification and history |
| Resource/data type | Target object type |
| Scope selector | Environment, account, prefix, table, or tenant |
| Eligibility rule | Conditions qualifying for cleanup |
| Retention rule | Required retention duration/conditions |
| Exclusion/hold rule | Exclusion conditions |
| Action | Archive, expire, compact, purge, or detach |
| Schedule/window | When it is allowed to run |
| Rate/concurrency limit | Load throttling |
| Approval | Who approves |
| Dry-run requirement | Whether preview is required beforehand |
| Owner | Accountable person |
| Verification | How results are verified |
| Failure handling | Retry, stop, quarantine, alert |
| Evidence | Records and logs to store |
| Rollback/recovery | How to recover if wrong |

Policies must be specific enough to explain why one object qualifies and another is excluded. Avoid vague rules like “delete old files” or “clean unused data.”

## 18. Distinguishing Cleanup, Compaction, Archive, and Purge

| Action | Effect | Risks to review |
|---|---|---|
| Cleanup temp | Delete expired temporary data | A process may still be using it |
| TTL expiration | System auto-expires keys/records | TTL may be wrong or clocks skewed |
| Compaction | Consolidate/reorganize data | I/O, locks, temporary space, and latency |
| Archive | Move to another storage tier | Retrieval time, encryption, and retention |
| Purge | Permanently delete per policy | Irrecoverable or violates a hold |
| Detach | Unlink a resource | Dependencies or snapshots may remain |
| Reclaim | Return capacity to pool/backend | May require engine-specific operations |
| Queue drain | Process all pending work | May create load or side effects |
| Queue discard | Drop messages per policy | May lose unfinished business work |

Do not call queue discard routine cleanup. It is a decision to drop work and requires a business owner, retention review, and dedicated evidence.

## 19. Phased Safe Cleanup Workflow

A standard workflow may include:

1. **Discover:** find candidates from inventory and telemetry.
2. **Classify:** identify data/resource type, owner, and criticality.
3. **Check eligibility:** apply retention, legal hold, dependency, and usage rules.
4. **Estimate impact:** count, size, workload, and side effects.
5. **Preview:** generate candidate list and expected outcome.
6. **Review/approve:** owner and approver review per policy.
7. **Prepare:** backup/archive or recovery point if needed.
8. **Execute:** run within scope, rate, and concurrency limits.
9. **Verify:** confirm right targets, capacity, service health, and data integrity.
10. **Record:** save results, errors, counts, and evidence.
11. **Observe:** monitor after cleanup for side effects.
12. **Close:** close ticket and update inventory/policy if needed.

For low-risk automated cleanup, some steps can be delegated by policy. However, eligibility, exclusions, logging, rate limiting, and verification must still execute.

## 20. Dry-Run and Preview

A dry-run must show what the operation will affect without modifying data. A useful preview should include:
- Selected scope.
- Candidate count.
- Candidate IDs or manifest reference.
- Total bytes/rows/messages.
- Age distribution.
- Excluded count and reasons.
- Legal hold count.
- Owner mapping.
- Estimated reclaimed capacity.
- Action type.
- Policy version.
- Timestamp and preview creator.

Review a sample of candidates and totals before approving. For large datasets, store a checksummed manifest or immutable reference rather than pasting the entire list into a ticket.

Dry-runs do not replace race-condition checks. An object may become active again between preview and execution. Jobs must revalidate eligibility right before modifying anything.

## 21. Limiting Scope and Using Allowlists

Cleanup jobs need explicit scope and safe defaults:
- Run only in permitted environments.
- Select only resources with valid tags/owners/policies.
- Affect only defined prefixes/tables/partitions.
- Exclude system namespaces and critical datasets.
- Exclude attached or active resources.
- Exclude legal holds and unexpired backups.
- Block overly broad wildcards.
- Require explicit approval for purges or cross-tenant actions.

Allowlists define objects permitted to be modified; denylists define objects strictly off-limits. For dangerous operations, combine both and validate scope at runtime. Never allow empty environment variables or parameters to default to deleting everything.

## 22. Idempotency, Locking, and Duplicate Run Prevention

Cleanup jobs may be retried, overlap schedules, or run concurrently across workers. Ensure:
- Repeated cleanup requests do not double-delete with side effects.
- Each batch has an operation ID.
- Idempotency keys or completion states exist.
- Locking is scoped by resource or partition.
- Leases/locks have timeouts and recovery mechanisms.
- Workers do not process the same candidate concurrently.
- Retries use backoff and limits.
- Jobs can resume from checkpoints.
- Partial failures are clearly recorded.

If a job deletes an object and times out before recording the result, the next run must check whether the object still exists before proceeding. Never assume a timeout means the action did not happen.

## 23. Controlling Cleanup Timing and Speed

Cleanup can cause bursts of I/O, API requests, database locks, or queue traffic. Throttle:
- Batch size.
- Concurrency.
- Delete rate.
- Query duration.
- IOPS and bandwidth.
- Connection pool usage.
- Retry rate.
- Runtime budget.
- Per-tenant quotas.
- Maintenance windows.

Start with small batches, observe latency and error rates, and scale up within approved limits. Pause if the service breaches SLOs, backlog spikes abnormally, or replication lag crosses thresholds.

Do not run multiple heavy cleanup jobs concurrently on the same database/storage pool if they contend for resources. Schedule around dependencies and business cycles.

## 24. Handling Data Before Deletion

Before purging, you may need to:
- Archive records.
- Export in an auditable format.
- Verify snapshots or backups.
- Generate checksums and manifests.
- Verify restore paths.
- Retain metadata and audit references.
- Verify downstream processing is complete.
- Ensure no open transactions remain.
- Verify events have been published/consumed.
- Verify retention and holds.

A backup does not automatically make every deletion safe. If backups lack restore tests, lack keys, or share the same failure domain, recoverability may be insufficient.

## 25. Safe Database Cleanup

Required steps should include:
1. Identify table/partition and data owner.
2. Check retention, foreign keys, cascades, and dependencies.
3. Identify batch key or time partition.
4. Estimate row counts and lock impact.
5. Run read-only count/preview.
6. Check backups/PITR and archive if needed.
7. Delete in bounded batches.
8. Monitor transaction logs, replication lag, and locks.
9. Verify row counts, integrity, and downstream impact.
10. Run vacuum/compaction/reclaim per engine guidance.
11. Re-measure storage and performance.
12. Store audit records.

Avoid giant DELETE statements that bloat transaction logs, hold long locks, cause replication lag, or trigger long rollbacks. Partition drops may be more efficient but require checking boundaries and retention. Never run VACUUM FULL/rebuilds or similar operations during peak hours without assessing locks, disk headroom, and downtime.

## 26. Safe Object Storage Cleanup

Procedure:
- Identify bucket/container, prefix, and tenant.
- Check versioning, object locks, legal holds, and lifecycle rules.
- Verify incomplete multipart uploads are past expiration.
- Preview object and byte counts by version.
- Save candidate manifest.
- Revalidate object state and retention before each batch.
- Delete/transition per policy.
- Check delete markers and noncurrent versions.
- Verify replication and lifecycle completion.
- Re-measure billed bytes after provider usage updates.
- Store reports and errors.

Object storage usage metrics may lag. Do not conclude cleanup failed solely because a dashboard has not dropped immediately; check API/provider semantics and refresh lag. Likewise, do not assume success just because delete requests returned 2xx if old versions remain.

## 27. Safe Queue and Backlog Cleanup

Before discarding or expiring messages:
- Identify message type and business owner.
- Verify whether messages have passed TTL.
- Check whether consumers are actively processing.
- Check retry policies and DLQs.
- Verify idempotency and side effects.
- Determine whether replay or reconciliation is possible.
- Estimate amount of dropped work.
- Obtain approval for dropping business data.
- Record message count, partition/offset, and reason.
- Verify backlog after the operation.

Usually you must fix slow consumers or poison messages before accelerating discard. If the backlog holds committed transactions, purging the queue can create data inconsistency.

### Controlled backlog draining

If the goal is reducing backlog, raising consumer concurrency can overload the database or downstream systems. Increase gradually per capacity while watching processing rate, latency, retries, and dependencies. Messages may be prioritized by business priority if the ordering contract permits.

## 28. Cleanup of Logs and Observability Data

Log retention requires coordination among:
- Application owners.
- Security operations.
- Audit/compliance.
- Incident response.
- Data governance.
- Platform/observability teams.

Before deleting:
- Identify log class and retention start.
- Check legal/investigation holds.
- Verify logs were archived if required by policy.
- Check index snapshots or cold storage.
- Verify backups/restores.
- Ensure needed correlation or audit trails are not lost.
- Check ingestion/deletion lag.
- Record retention policy version.

Do not shorten log retention to hide growth from debug mode or high cardinality. Fix the root generation cause, sampling, or routing per policy; keep mandatory logs.

## 29. Cleanup of Containers, Images, and Build Artifacts

Candidates may include old image tags, dangling layers, build caches, expired artifacts, and stopped containers. Check:
- Is it currently deployed in any cluster?
- Is it needed for rollback?
- Is it used in DR or incident investigations?
- Are there release pipeline dependencies?
- Is the image signed and retained as evidence?
- What is the release artifact retention period?
- Can it be rebuilt from pinned source and dependencies?
- Has registry replication completed?

Do not delete an image just because a tag is no longer popular. Tags can be mutable; use digests and deployment inventories to identify accurately.

## 30. Cleanup of Backups, Snapshots, and Replicas

This group carries high risk because it directly affects recoverability.

Before deleting:
- Identify the backup chain and incremental dependencies.
- Verify remaining full backups.
- Check retention locks and legal holds.
- Identify which backups are required for PITR.
- Check if replicas serve DR or reporting.
- Verify replacement backups succeeded and passed restore tests.
- Check keys, catalogs, and metadata.
- Obtain backup/data owner approval.
- Store evidence of the decision and deletion.

Never delete an incremental backup when the chain depends on it. Never delete a snapshot just because a newer snapshot exists without checking consistency, retention, and recovery points.

## 31. Temporary Files and Orphaned Resources

Temporary files need rules defining staleness:
- Age exceeds threshold.
- No process/lease holds it open.
- No active job references it.
- Outside upload/download windows.
- No owner exception.
- Can be regenerated or delivery is complete.

Orphaned resources require checking:
- Attachments/associations.
- Tags/owners.
- Last activity.
- Dependency maps.
- Snapshot/backup references.
- Network routes/firewalls/identity bindings.
- Billing account and environment.
- Resource locks or protection flags.

Do not rely only on names or age. Infrequently active resources may still be DR reserves or seasonal workloads.

## 32. Verifying Whether Cleanup Tasks Ran

A scheduled job may report success while cleaning nothing, cleaning the wrong scope, or finishing only partially.

Track:
- Last scheduled run.
- Last successful run.
- Start/end timestamps.
- Duration.
- Candidate count.
- Eligible count.
- Excluded count and reasons.
- Deleted/archived/compacted count.
- Bytes/rows/messages reclaimed.
- Failed count.
- Retry count.
- Partial batch count.
- Job owner and policy version.
- Dry-run/approval reference.
- Verification result.
- Next scheduled run.

Success must mean the job completed the right scope and verification passed. Exit code 0 is insufficient if the job skipped candidates or failed to verify impact.

## 33. Monitoring Post-Cleanup Effectiveness

After cleanup, verify both resources and services:
- Used/free capacity changed as expected.
- Inode or object counts decreased.
- Database space reclaimed and transaction logs stable.
- Queue depth and oldest age decreased.
- Replication lag did not spike abnormally.
- Application latency/error rates did not degrade.
- CPU, I/O, and connection pools retain headroom.
- Backups and monitoring continue working.
- No valid data was lost.
- No new alerts were triggered by cleanup.

A cleanup job may complete without reducing capacity because the engine retains allocated files. In that case, record that logical data decreased while physical capacity was not yet returned; evaluate a separate reclaim step.

## 34. Stopping Jobs When Safe Conditions Are Lost

Cleanup automation needs stop conditions:
- Service error rate crosses threshold.
- Latency or database locks increase.
- Replication lag exceeds budget.
- Backup/restore is in progress.
- Resource health turns critical.
- Scope/owner/retention is undefined.
- Legal hold lookup fails or is unreachable.
- Dry-run manifest changes unexpectedly.
- Delete failure rate exceeds limit.
- Job loses lock or checkpoint becomes inconsistent.
- Open incident exists involving the resource.

If a critical safety check cannot execute, the job should fail closed: halt modifications and notify the owner. Never treat missing hold/ownership data as “no hold/owner.”

## 35. Rollback and Recovery After Faulty Cleanup

Some purge operations cannot be rolled back directly. Predefine:
- Can objects be undeleted/version-restored?
- Are verified snapshots or backups available?
- Can data be replayed from the source of truth?
- Can the resource be regenerated?
- Expected recovery time and data gap?
- Who approves the restore?
- Must consumers or traffic be paused during recovery?
- How is data verified after restore?

For reversible cleanup, prefer quarantine/soft delete or archive before purge. For irreversible operations, require higher approvals, dry-runs, manifests, and complete evidence.

## 36. Scheduling Cleanup and Avoiding Conflicts

Cleanup schedules should account for:
- Business peak/off-peak hours.
- Batch settlements and month-end closes.
- Backups, replication, and maintenance windows.
- Index rebuilds/vacuum/compaction.
- DR exercises.
- Data ingestion and exports.
- Vendor maintenance.
- Other cleanup jobs on the same storage/database.

Avoid running heavy cleanup concurrently with backups or compaction if they contend for I/O. Some operations should run continuously in small batches; others require a maintenance window. Schedules must define time zones, owners, and missed-run handling.

## 37. Automation and Execution Permissions

Automation needs:
- Dedicated service identity, never personal accounts.
- Least privilege scoped to resources.
- Credentials stored in a secret manager.
- Approval gates for high-risk operations.
- Policy versioning and config reviews.
- Default dry-run for sensitive purges.
- Runtime scope validation.
- Rate limits and concurrency limits.
- Locks/idempotency/checkpoints.
- Structured logs and audit trails.
- Alerts on failures or missed runs.
- Stop conditions and manual overrides.
- Retesting when policies change.

Do not grant account-wide admin permissions to a cleanup job just for convenience. Separate list/inspect, archive, delete, and approve permissions if the platform supports it. The executing account should not have permission to edit or delete its own audit logs.

## 38. Protecting Data and Sensitive Information

Cleanup inventories and job logs may contain tenant names, object keys, customer identifiers, or internal paths. Ensure:
- Do not log payloads or secrets.
- Mask/pseudonymize identifiers where sufficient.
- Restrict read permissions on manifests.
- Encrypt evidence.
- Audit exports/downloads.
- Never store access tokens in scripts or command history.
- Handle personal data per policy.
- Store minimum necessary proof of deletion.
- Avoid unintentionally recreating deleted data in dashboards/logs.

Proof of deletion can consist of object IDs, batch IDs, counts, and provider operation references; there is no need to copy purged data contents.

## 39. Sample Capacity Inventory Record

Illustrative YAML example. Values are hypothetical and must be replaced with actual system data.

~~~yaml
resource:
  id: prod-orders-db-data
  service_id: order-platform
  environment: production
  region: primary-region
  type: database-storage
  owner: order-platform
  criticality: high

capacity:
  provisioned_gib: 2000
  used_gib: 1420
  reserved_gib: 150
  usable_limit_gib: 1850
  daily_net_growth_gib: 22
  estimated_runway_days: 19.5
  measured_at: "2026-12-01T09:00:00Z"

signals:
  - name: storage_used_percent
    warning_threshold: 75
    critical_threshold: 88
  - name: transaction_log_retention_age
    warning_threshold_minutes: 20
    critical_threshold_minutes: 45

policy:
  cleanup_policy_id: orders-db-retention-v3
  retention_ref: data-governance-orders
  legal_hold_check_required: true
  cleanup_owner: database-operations
  last_reviewed_at: "2026-11-20T09:00:00Z"

actions:
  warning_runbook: RUNBOOK-CAPACITY-01
  critical_runbook: RUNBOOK-CAPACITY-02
  dashboard_ref: DASHBOARD-ORDERS-CAPACITY
~~~

Thresholds and runway values in the example are not defaults. Base them on actual hard limits, growth, recovery reserves, and expansion times.

## 40. Sample Cleanup Execution Record

~~~yaml
cleanup_run:
  id: CLEANUP-2026-1201-004
  policy_id: temp-artifact-retention-v2
  policy_version: "2"
  service_id: build-platform
  environment: production
  mode: approved_execution
  started_at: "2026-12-01T02:00:00Z"
  completed_at: "2026-12-01T02:08:00Z"

scope:
  resource_type: temporary-artifact
  selector_ref: cleanup-manifest-004
  candidate_count: 1800
  excluded_count: 240
  exclusion_reasons:
    - active_job
    - retention_not_elapsed
    - legal_hold

result:
  archived_count: 120
  deleted_count: 1440
  failed_count: 0
  reclaimed_bytes: 8589934592
  verification: passed

controls:
  dry_run_ref: DRYRUN-004
  approval_ref: CHANGE-2041
  executor_identity: cleanup-service-build
  rate_limit_per_second: 20
  audit_ref: AUDIT-CLEANUP-004

owner:
  service_owner: build-platform
  operator: platform-operations
  reviewer: operations-duty-manager
~~~

Actual records must store measured numbers, never hardcoding success or reclaimed bytes before the job runs. Evidence references must point to systems with appropriate access controls and retention.

## 41. Runbook When Capacity Approaches Thresholds

1. Identify resource, service, environment, and owner.
2. Verify metric source, timestamp, and hard/usable limits.
3. Determine growth rate, runway, and cause of growth.
4. Check backlogs, batches, logs, temp files, databases, and object storage.
5. Determine whether there is an incident, leak, or abnormal workload.
6. Check backups, retention, legal holds, and dependencies before cleanup.
7. Prioritize lower-risk actions: stop abnormal generation, validly archive, expand capacity, or clean approved candidates.
8. Run dry-run and review manifest.
9. Execute by batch, rate, and maintenance window.
10. Monitor service health and stop conditions.
11. Verify capacity was freed at the appropriate layer.
12. Open remediation if the growth source remains unaddressed.
13. Update dashboards, evidence, and owner.

If the hard limit will be hit before cleanup can complete, escalate early to expand capacity or shed load safely. Do not wait for a cleanup job to finish if runway is insufficient.

## 42. Runbook When Queue Backlog Grows

1. Identify queue/stream, consumer group, and service owner.
2. Measure depth, oldest age, ingress, processing rate, and retry rate.
3. Identify partition skew, poison messages, and consumer errors.
4. Check downstream capacity, databases, and provider quotas.
5. Estimate drain time given current ingress and safe capacity.
6. Identify messages nearing TTL or SLA breach.
7. Scale consumers carefully if downstream headroom permits.
8. Isolate poison messages per policy and preserve DLQ evidence.
9. Never discard business messages without approval.
10. Monitor age, depth, duplicates, and side effects.
11. Reconcile after replay or drain.
12. Document root cause and remediation.

Do not raise concurrency indefinitely. If adding consumers pushes database connections or downstream latency past thresholds, stop scaling up and resolve the bottleneck.

## 43. Runbook When a Cleanup Job Fails

1. Identify job ID, policy version, and batch/checkpoint.
2. Determine whether failure occurred before, during, or after modifying operations.
3. Check if actions executed partially.
4. Read structured logs and provider operation references.
5. Check locks, leases, and worker overlaps.
6. Revalidate candidate state before retrying.
7. Determine whether to pause the schedule or disable the policy.
8. If scope/retention/holds are unclear, halt the job and escalate.
9. Resume from checkpoint if idempotency is verified.
10. Verify final outcome and service health.
11. Record failed counts, partial results, and corrective actions.
12. Re-enable the schedule only after owner confirmation.

Never immediately rerun the entire job upon seeing a timeout. The previous run may have already deleted part of the data and only failed while writing the report.

## 44. Runbook When Cleanup Impacts the Service

1. Stop or pause the cleanup job using the approved mechanism.
2. Identify affected resources/data and timeframe.
3. Assess service impact, data integrity, and dependencies.
4. Notify the incident commander and service owner.
5. Preserve audit logs, manifests, and operation IDs.
6. Determine whether restore/undelete/replay is possible.
7. Execute recovery per the appropriate runbook.
8. Verify service and data with the owner.
9. Check whether the cleanup schedule/policy could keep running.
10. Open an incident/post-incident review and remediation.
11. Re-enable the job only after approval and testing.

Never delete cleanup job logs to “clean up” after causing a fault. Audit evidence is required for investigation and recovery.

## 45. Dashboard Monitoring and Reporting

A capacity/backlog/cleanup dashboard may include:
- Used, free, reserved, and usable capacity.
- Growth rate and estimated runway.
- Inodes, file counts, and volume latency.
- Database data/log/temp usage.
- Queue depth, oldest age, ingress/egress, and DLQ.
- Object counts, version counts, and incomplete uploads.
- Log ingestion, retention age, and storage tiers.
- Cleanup job success, duration, and last run.
- Candidate/excluded/deleted/archived counts.
- Bytes/rows/messages reclaimed.
- Cleanup failures and partial batches.
- Unresolved legal hold/owner counts.
- Remediation backlog and overdue actions.

Each chart must show scope, unit, aggregation, and time range. Dashboards can be split by service and criticality. Do not show only system-wide percentages if an individual tenant or partition can exhaust first.

## 46. Operational Quality Metrics

Useful metrics:
- Capacity utilization and headroom.
- Daily/weekly growth.
- Estimated days to exhaustion.
- Forecast error.
- Queue oldest age and backlog growth.
- Backlog drain time.
- Cleanup success rate.
- Cleanup verification pass rate.
- Cleanup bytes/rows reclaimed.
- Failed/partial cleanup count.
- Stale resource count.
- Unowned resource count.
- Retention/hold exception count.
- Number of resources without a lifecycle policy.
- Cleanup-induced incident count.
- Percentage of critical resources with tested cleanup/retention policies.

Do not optimize reclaimed bytes by deleting more than necessary. The objective is keeping resources within safe limits and adhering to lifecycles, not maximizing deleted data volume.

## 47. Drills and Periodic Checks

Testable scenarios include:
- Disk growth and alert notification.
- Inode exhaustion simulation in a test environment.
- Queue backlog growth and drain.
- DLQ review/replay.
- Database retention purge on a test dataset.
- Object lifecycle and version expiration.
- Temporary file cleanup.
- Job overlap and idempotent retry.
- Provider/API throttling.
- Legal hold exclusion.
- Partial failure and checkpoint resume.
- Stop condition when service health degrades.
- Restore/undelete after reversible cleanup.
- Evidence generation and audit access.

Drills must limit scope and never delete production data outside approved plans. Synthetic resources or test tenants can validate policies and workflows.

## 48. Common Mistakes

**Monitoring only disk percentage.** Inodes, quotas, or queue age may breach thresholds first. Monitor byte limits, object counts, and backlog age together.

**Waiting until disks are nearly full to expand.** Provisioning or migration can take hours. Use growth rate and runway for early warning.

**Deleting files based solely on age.** Old files may still be open by processes or needed for audits. Check owners, leases, retention, and dependencies.

**Purging DLQs to reduce queue depth.** Messages may contain unfinished business operations. Classify, preserve evidence, and obtain approval before discarding.

**Shortening retention to save storage.** This can violate legal, audit, or incident response needs. Verify policy and owners before changing.

**Trusting cleanup job exit codes.** Jobs may complete partially or fail to reclaim physical space. Verify candidates, outcomes, and capacity afterward.

**Lacking dry-runs or manifests.** Scope cannot be reviewed before purging. Generate previews and store versioned/checksummed lists.

**Ignoring race conditions.** Resources may become active again between preview and execution. Revalidate right before action and use locks/leases.

**Running cleanup concurrently with backups/compaction.** Jobs contend for I/O and slow the service. Coordinate schedules and cap concurrency.

**Deleting backups or snapshots without checking chains.** Recoverability can be broken. Verify dependencies, retention, and restore tests.

**Not re-measuring after cleanup.** Leaving it unknown whether space was returned or the service suffered. Measure resources and health post-action.

**Leaving orphaned resources unowned.** Teams easily delete DR reserves or seasonal workloads by mistake. Verify ownership and dependencies before deciding.

## 49. Evidence Required in ORR

| Evidence | What must be proven |
|---|---|
| Resource inventory | Resources, services, environments, owners, and criticality |
| Capacity baseline | Metrics, units, scope, sampling, and baseline windows |
| Growth/forecast report | Growth rate, headroom, runway, and uncertainty |
| Threshold/alert policy | Warning/critical thresholds, routes, and runbooks |
| Database capacity report | Data/log/temp, growth, replication, and reclaim |
| Queue/backlog report | Depth, oldest age, ingress/egress, DLQ, and consumers |
| Object/log lifecycle policy | Versions, retention, archiving, expiration, and holds |
| Cleanup policy register | Eligibility, exclusions, owner, approval, and actions |
| Dry-run/manifest | Candidates, excluded items, and impact estimates |
| Execution record | Operation ID, policy version, actor, counts, and results |
| Verification report | Reclaimed capacity, service health, and data integrity |
| Failure/rollback runbook | Stop conditions, recovery, and escalation |
| Access review | Service identities, least privilege, and audits |
| Drill report | Test cases, outcomes, failures, and remediation |
| Dashboard/metrics | Trends, backlogs, cleanup status, and overdue actions |
| Exception register | Unowned resources, retention conflicts, and unresolved gaps |

ORR must review evidence that is current and matches the existing architecture. If volumes, queue engines, retention, or cleanup policies changed after testing, re-evaluate representativeness.

## 50. Readiness Checklist

| Question | Acceptable condition |
|---|---|
| Do resources have inventories and owners? | Resource IDs, service scopes, and owners exist |
| Does capacity have baselines? | Clear metrics/units/sources and measurement windows |
| Are growth and runway tracked? | Forecasts and uncertainty exist |
| Are inode/quota/ephemeral limits tracked? | Metrics exist for applicable hard limits |
| Are database data/log/temp tracked? | Reports and alerts exist |
| Are queue oldest age and throughput tracked? | Depth, ingress/egress, and DLQ are covered |
| Is retention approved? | Data owners and policy versions exist |
| Are legal holds checked? | Source of truth and fail-closed behavior exist |
| Do cleanup candidates have clear eligibility? | Owners, scopes, ages, and dependencies exist |
| Do dry-runs and manifests exist? | Previews can be reviewed before execution |
| Does cleanup have idempotency and locks? | Safe reruns and overlap prevention |
| Do rate limits and stop conditions exist? | Protecting service health and dependencies |
| Do backups/archives exist as needed? | Restore evidence exists when needed |
| Is post-cleanup verification performed? | Capacity, data integrity, and service health |
| Do runbooks exist for disk/backlog/job failures? | Owners, escalation, and recovery steps |
| Do audit trails and least privilege exist? | Actors, approvals, policy versions, and logs |
| Do drills and retests exist? | Reports and action owners exist |
| Does ORR have sufficient evidence? | Inventory, baselines, policies, results, and gaps |

## 51. Completion Criteria for Capacity, Backlog, and Cleanup Checks

The assessment can be considered complete when:

- Critical resources are inventoried by service, environment, region, and owner.
- Baselines define clear metrics, units, measurement sources, and sampling intervals.
- Capacity, utilization, headroom, growth rate, and runway are distinguished.
- Filesystems, inodes, databases, object storage, logs, queues, caches, temp files, and quotas are appropriately monitored.
- Backlogs track depth, oldest age, ingress/egress, consumer health, and DLQ ownership.
- Thresholds reflect hard limits, growth, response times, and recovery reserves.
- Retention policies include data owners, legal holds, and approval authority.
- Cleanup policies define eligibility, exclusions, scope, schedule, and verification.
- Dry-runs/manifests are reviewed prior to risky operations.
- Cleanup jobs enforce least privilege, idempotency, locking, checkpoints, rate limits, and stop conditions.
- Backups/archives and recovery paths are verified when required.
- Post-cleanup checks confirm capacity, service health, and data integrity.
- Partial failures, retries, rollbacks, and escalation have runbooks.
- Dashboards and reports reflect trends, backlogs, cleanup outcomes, and overdue actions.
- ORR stores evidence, owners, policy versions, and remediation gaps.

Only when a team can forecast when resources will exhaust, identify what data is backlogged, prove candidates are eligible for cleanup, execute within safe limits, and verify both capacity and service health afterward can routine operations reliably prevent incidents caused by growth and data backlogs.
