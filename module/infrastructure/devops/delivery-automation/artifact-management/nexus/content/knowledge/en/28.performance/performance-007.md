# Avoiding Heavy Maintenance Tasks During Peak Load Windows

## 1. Operational Problem

A Nexus Repository instance serves hundreds of pipelines during business hours. Developers download dependencies, CI publishes packages, proxy repositories fetch from upstreams, and the Docker registry distributes images. At the same time, the operations team needs to run cleanup, blob store compaction, search index rebuilds, database backups, and repair tasks.

If these tasks run concurrently during peak build hours, they can contend for CPU, memory, disk I/O, database connections, network bandwidth, and object storage API quotas. The consequences can include slow dependency resolution, upload timeouts, growing queues, proxy auto-blocking due to upstream timeouts, or maintenance tasks taking longer than expected.

The operations team must determine:
- Which tasks consume significant resources?
- Which tasks only need to run on events or when errors occur?
- Can two compaction tasks run concurrently?
- How should database and blob store backups be coordinated?
- When should a repository search index be rebuilt?
- Why shouldn't reconciling the component database from the blob store be scheduled periodically?
- How do you determine a maintenance window aligned with actual traffic?
- When latency rises or disk queues grow, should a task be deferred, stopped, or allowed to continue?
- How do you verify task success beyond just seeing a Success status?

This lesson focuses on the principle of **scheduling maintenance based on impact level and actual load**. A good schedule separates routine tasks from repair tasks, avoids stacking multiple heavy I/O/database operations, respects concurrency limits per Nexus version/backend, monitors before-during-after maintenance, and prepares stop/rollback criteria.

This lesson belongs to the **Performance** chapter in the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts in build/release pipelines. The direct topic is **avoiding heavy maintenance tasks during peak load windows**.

After this lesson, you will be able to:
1. Identify sources of resource contention when Nexus runs maintenance tasks.
2. Distinguish routine cleanup, compaction, backup, indexing, and repair tasks.
3. Set maintenance windows based on request rates, latency, CPU, memory, disk, and database metrics.
4. Avoid running repair tasks on a schedule without specific recovery conditions.
5. Schedule cleanup and blob store compaction per blob store.
6. Check concurrency constraints by Nexus version and repository format.
7. Coordinate database and blob store backups to minimize restore discrepancies.
8. Handle the H2 backup task that temporarily suspends database writes.
9. Monitor task queues, task logs, and SLOs during maintenance.
10. Design runbooks for safely deferring, stopping, and recovering tasks.

> Endpoints, task names, concurrency behavior, and UI depend on Nexus Repository version, edition, database, and blob store backend. Current Sonatype documentation referenced as of 30/11/2026. Example maintenance windows and alert thresholds in this lesson are templates to adapt to internal SLOs, not Sonatype defaults.

## 2. Why Do Maintenance Tasks Affect Performance?

### 2.1. Multiple Workload Types Share Resources in Nexus

During normal operation, Nexus simultaneously handles:
- Metadata and dependency requests from Maven/npm/NuGet/PyPI.
- Manifest, layer, and image pulls from the Docker registry.
- Artifact uploads from CI.
- Proxy fetches and caching from upstream.
- Search, Browse, and REST APIs.
- Cleanup, compaction, and metadata/index operations.
- Backups and telemetry.

These operations share CPU, heap, garbage collection, thread pools, database, filesystem, network, and blob stores. A task may generate few HTTP requests yet still consume substantial I/O or database resources.

### 2.2. Common Contention Points

| Resource | Tasks Likely to Generate Load | Symptoms |
| --- | --- | --- |
| CPU | Search index rebuilds, checksum/metadata processing, compression | High CPU, rising request latency |
| Heap/memory | Indexing, multiple parallel tasks, request bursts | GC pauses, heap pressure, OOM |
| Disk I/O | Blob store compaction, cleanup, backup, index rebuild | I/O wait, queue depth, storage latency |
| Database | Component/asset metadata operations, backup, reconciliation | Query latency, connection saturation, locks/waits |
| Network | Backups to remote storage, blob access, proxy fetches | Elevated throughput, timeouts, or packet loss |
| Object storage API | S3/Azure compaction, backup, restore | Throttling, 429/5xx, request latency |
| Thread pool | High request load plus maintenance workers | Queuing, rejected/slow requests |

A heavy task does not necessarily drive CPU high. With storage latency, Nexus can become slow even when CPU is low because workers are waiting on disk or object storage.

### 2.3. Impact Extends Beyond Nexus

When Nexus responds slowly, downstream systems can amplify the load:
- Multiple pipelines retry the same dependencies.
- Build jobs take longer and occupy runners longer.
- Upstreams receive repeated requests.
- Proxies auto-block if remotes appear unreachable.
- Developers refresh or retry more frequently.
- CI queues back up because jobs do not finish.

Therefore, maintenance planning must look at Nexus SLOs alongside build queues, upstream rate limits, and release schedules.

## 3. Classifying Tasks Before Scheduling

### 3.1. Routine Maintenance

These tasks can be scheduled once policies and load are understood:
- Cleanup repositories using their associated policies.
- Cleanup unused asset blobs per format/repository.
- Compact blob store.
- Periodic metadata tasks required by specific formats.
- Backups following a tested backup strategy.

Not all need to run daily. Frequency depends on repository growth, retention, I/O capacity, database load, and recovery requirements.

### 3.2. Repair Tasks

Repair tasks fix incidents or inconsistent states. Do not schedule them as routine maintenance merely because they appear in the task list.

Examples:
- `Repair - Rebuild repository search`: rebuilds the search index for a repository; can run for a long time. If canceled, the search index may only be partially rebuilt.
- `Repair - Rebuild repository browse`: regenerates browse tree data from the database.
- `Repair - Recalculate blob store storage`: long-running task to fix inaccurate storage size metrics; Sonatype advises using it with caution.
- `Repair - Reconcile component database from blob store`: recovers lost component metadata from the blob store in recovery scenarios; do not run during normal operations.
- Format-specific metadata rebuilds: use only when the corresponding metadata is corrupted or specific recovery conditions apply.

Source: [Sonatype Tasks](https://help.sonatype.com/en/tasks.html).

### 3.3. Never Schedule Repair Tasks "Preventatively"

For instance, do not:
- Rebuild search indexes nightly when search is working properly.
- Reconcile the component DB weekly.
- Recalculate blob storage size hourly.
- Clear proxy caches on a schedule to keep caches "clean."
- Run multiple repair tasks simultaneously without checking dependencies.

Repair tasks can increase load and complicate the state needing recovery. Use the right task for the right incident, preserve logs, and investigate root causes first.

### 3.4. Reference Classification Matrix

| Task / Task Group | Purpose | Principled Scheduling Recommendation | Key Impact to Watch |
| --- | --- | --- | --- |
| Cleanup policy | Soft-delete eligible components | Per retention and growth rate | Database/metadata |
| Cleanup unused asset blobs | Process asset blobs no longer needed | Per format/task and cleanup workflow | Blob metadata/storage |
| Compact blob store | Hard-delete soft-deleted blobs | After cleanup, per blob store | Disk/object storage I/O |
| H2 database backup task | Back up H2 database | Off-peak hours | Temporarily suspends database writes during export |
| Other DB/blob store backups | Create consistent backup | Per RPO and capacity | I/O, network, storage |
| Rebuild search index | Recover index | Only when repair is needed | Can be long, affects search |
| Rebuild browse tree | Recover browse data | Only when needed | Database/CPU |
| Recalculate blob store storage | Fix storage size metrics | Only when metrics are wrong and need fixing | Slow-running |
| Reconcile component DB from blob store | Recover metadata after restore | Controlled recovery window | Do not run routinely |
| Docker garbage collection | Clean unused manifests/layers | Per cleanup and format | Only one task per repository at a time per current limits |

This is a classification framework, not a universal schedule for every instance.

## 4. Determining the Maintenance Window

### 4.1. Measure Load Before Picking Hours

Collect at least one representative workload cycle:
- Hourly/daily request rates.
- p50/p95/p99 response latency.
- Concurrent uploads/downloads.
- CI job counts and queue durations.
- Proxy outbound requests and upstream latency.
- CPU, heap, GC pauses, and thread usage.
- Disk latency, IOPS, throughput, and queue depth.
- Database connections, query latency, and storage usage.
- Blob store growth and object storage throttling.

Do not rely only on aggregate dashboards. Separately analyze release hours, developer workday starts, nightly batch builds, and sprint-end days.

### 4.2. Pick Hours by Impact, Not Operator Timezone Convenience

A maintenance window should be the lowest repository-load period supported by data. In global organizations, one region's off-peak is another region's peak.

For example:
- Asian build pipelines peak at 08:00–11:00.
- European teams start building as Asia nears end-of-day.
- Nightly integration tests run 23:00–02:00.
- Release deployments happen over weekends.

Select the window based on total workload rather than assuming 02:00 is quiet.

### 4.3. Leave Buffer Margins

Do not stack cleanup, compaction, backup, and index repair back-to-back if an earlier task might overrun. Leave buffers so that:
- Tasks complete and storage queues stabilize.
- Logs/statuses are verified.
- Subsequent scheduled tasks can be halted if SLOs degrade.
- On-call engineers can intervene before another heavy job starts.

### 4.4. Maintain a Maintenance Calendar

The calendar should include:
- Task name and repository/blob store scope.
- Frequency, start time, and timezone.
- Historical estimated duration.
- Resource class.
- Dependencies/ordering.
- Owner/on-call.
- Change windows and blackout windows.
- Deferral criteria and abort criteria.
- Links to runbooks, dashboards, and backup references.

Do not rely solely on display names; record task IDs/configurations and the Nexus version because versions can alter task behavior.

## 5. Scheduling Cleanup and Compaction

### 5.1. Cleanup and Compaction Are Two Distinct Phases

Cleanup Policies mark eligible components/assets as soft-deleted. Compact Blob Store processes soft-deleted blobs to hard-delete them and reclaim disk space. Thus, compaction must be scheduled after cleanup and with enough retention delay per policy.

Source: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).

### 5.2. Per Blob Store

A Nexus instance may have multiple repositories sharing one blob store. Compaction tasks are configured for a specific blob store. Create tasks for each blob store needing cleanup; do not assume one compact task automatically covers every blob store.

Nexus documentation also notes that having many blob stores scatters queries, cleanup, and indexing tasks per blob store, affecting operational performance.

Source: [Storage Guide](https://help.sonatype.com/en/storage-guide.html).

### 5.3. Do Not Overlap Compaction on the Same Resource Without Verifying Support

Compaction consumes disk/object-storage I/O. As an operational default, avoid having two compact tasks contend for the same blob store or storage backend without confirming version concurrency support and measuring load.

Nexus 3.88.0–3.88.2 release notes record that compact blob store tasks can run concurrently across different blob stores. This is a version-specific capability; do not assume every Nexus version allows multiple concurrent compact tasks, nor that two tasks on the same blob store are ever safe.

For Docker, only one Docker garbage collection task can run per repository at a time per current release notes.

Source: [Nexus Repository 3.88.0–3.88.2 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-88-0-release-notes.html).

### 5.4. Designing the Sequence

A controlled sequence:

~~~text
Preview cleanup policy
        |
        v
Cleanup repository components
        |
        v
Wait / verify soft-delete state
        |
        v
Compact blob store (eligible blobs only)
        |
        v
Check task log and storage metrics
        |
        v
Verify consumer downloads and SLO
~~~

If cleanup policies run during the day, compaction can run in a later maintenance window. Do not force both into one window if "Blobs Older Than" or backend retention requires waiting longer.

### 5.5. Measure Before and After

Record:
- Component/asset counts before cleanup.
- Number of components matched and soft-deleted by policy.
- Blob store used size before/after.
- Compact task duration and logs.
- Storage backend bytes/requests.
- Repository request latency during the window.
- Download errors or timeouts.

Object storage capacity metrics may lag behind Nexus tasks; compare matching metrics and timestamps.

## 6. Backups Must Not Desynchronize Database and Blob Store

### 6.1. Database and Repository Data Are Two Halves of a Backup

Nexus stores repository content in blob stores and metadata/configuration in the database. Backups require both. Sonatype recommends performing database and repository/blob store backups at approximately the same time to minimize discrepancies between database and blob storage states upon restore.

Source: [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html).

### 6.2. Backups Can Contend for I/O

Backing up large file-based blob stores or object stores can generate high throughput, heavy file reads, and network traffic. Database exports/backups also use CPU, disk, and lock/snapshot resources. Running alongside compaction or search rebuilds during peak hours can raise total load substantially.

Scheduling:
1. Pick a low-load window.
2. Measure size and duration from prior backups.
3. Align timestamps of database and blob store backups.
4. Avoid overlapping with heavy compaction/index rebuilds unless the backup architecture is proven for it.
5. Verify backup completion and test restores periodically.

### 6.3. H2 Backup Task Can Suspend Writes

For Nexus deployments using H2, the `Admin - Backup H2 Database` task can temporarily suspend database writes while creating the backup. Sonatype recommends scheduling it during off-hours when appropriate. Another option is an offline backup of database files while Nexus is stopped; never copy actively changing database files and treat them as a consistent backup.

Source: [Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html).

### 6.4. Restore Testing Is Part of Backup

Having backup files alone is insufficient. Periodically:
- Restore the database and blob store in an isolated environment.
- Test repository browse/search.
- Download representative components/assets.
- Verify checksums.
- Check configuration, security realms, and certificates per procedure.
- Record actual RPO/RTO.

Sonatype Infrastructure Best Practices recommends testing backup/recovery at least annually, with quarterly as a target to aim for.

Source: [Infrastructure-based Best Practices](https://help.sonatype.com/en/infrastructure-based-best-practices.html).

## 7. Search/Index Tasks: Rebuild Only When Needed

### 7.1. Rebuilding Search Indexes Can Take a Long Time

The `Repair - Rebuild repository search` task inspects actual components and assets in a repository to regenerate the search index. It can take significant time on large repositories. If canceled, the index may be left only partially rebuilt.

Therefore:
- Do not schedule nightly rebuilds when search is healthy.
- Scope precisely to the repository needing repair.
- Execute outside peak hours.
- Do not launch rebuilds across a batch of repositories simultaneously without measuring load.
- Do not cancel solely because it is taking time without assessing impact; if forced to stop, accept that index state must be evaluated and re-run planned.

Source: [Sonatype Tasks](https://help.sonatype.com/en/tasks.html).

### 7.2. Rebuilding Browse Tree Differs from Rebuilding Search Index

`Repair - Rebuild repository browse` regenerates browsing tree data from the database. This is also a repair task; do not use it in place of a search index rebuild or schedule it routinely out of habit.

Match the symptom:
- Browse UI loses structure while search still works: consider the browse task.
- Search fails to return expected results: check search/index condition.
- Artifact fails to resolve via direct path: likely not an index issue.

Do not use repair tasks as a catch-all cure for every repository symptom.

### 7.3. Recalculating Blob Store Storage

`Repair - Recalculate blob store storage` is a slow-running task used to fix inaccurate storage size metrics. Sonatype recommends using it with caution.

Before running:
1. Identify the wrong metric and degree of discrepancy.
2. Verify which blob store the task applies to.
3. Collect support data.
4. Pick a maintenance window.
5. Run with controlled scope.
6. Compare results against the filesystem/object-storage provider.

Do not run this task via cron just to "refresh" numbers.

### 7.4. Reconcile Component Database from Blob Store Is a Recovery Task

`Repair - Reconcile component database from blob store` is used to recover lost component metadata from the blob store when a restore leaves the database and blob store out of sync. Sonatype explicitly states not to run this task during normal operations.

This is not a performance optimization task or routine check. Running it at the wrong time can alter large amounts of metadata and heavily impact the database. Only use it per recovery/vendor runbooks when database metadata recovery is confirmed necessary.

## 8. Setting Task Concurrency and Ordering

### 8.1. Do Not Run Every Task at Once

A common misconfiguration stacks everything at 01:00:
- Cleanup policy.
- Compact blob store.
- Search index rebuild.
- H2 backup.
- Docker garbage collection.
- Blob storage reconciliation.

These tasks may scan metadata or read/write storage simultaneously. Even if each task finishes quickly in isolation, running them concurrently can spike latency and stretch the entire maintenance window.

### 8.2. Grouping Tasks by Resource

| Resource Class | Example Tasks | Notes |
| --- | --- | --- |
| Database/metadata writes | Cleanup, metadata repair, H2 backup | Monitor DB latency and write availability |
| Blob store I/O | Compaction, blob cleanup, backup | Do not overlap on the same backend without verification |
| Search/index CPU + I/O | Rebuild search/browse | Run standalone, off-peak |
| Object storage/API | S3/Azure backup/compaction | Watch throttling and request latency |
| Docker registry maintenance | Docker garbage collection | Respect one-task-per-repository limit |
| Recovery/repair | Reconcile database from blob store | Dedicated change window, never routine |

### 8.3. Initial Concurrency Limits

A safe operational baseline starts with:
- One heavy I/O task per storage backend.
- One repair/index rebuild per instance unless tests prove safe concurrency.
- No database repairs alongside backups.
- No compaction during migrations/restores/repairs on the same blob store.
- Never multiple Docker GC tasks for the same repository.
- Increase concurrency only after staging benchmarks or maintenance rehearsals.

This is a cautious operational baseline, not a hard product restriction. Concurrency capabilities may evolve across releases.

### 8.4. Dependencies Between Tasks

Common ordering:
- Cleanup policy before compaction.
- Component metadata repair before index rebuild if repair changes metadata and vendor runbooks require it.
- Database and blob store backups aligned under one coordinated plan.
- Do not compact before backup/recovery windows requiring soft-deleted blobs have closed.
- Run validation only after the prior task completes and data settles.

For repair tasks, ordering must follow symptoms and Sonatype guidance rather than a fixed sequence for all failures.

## 9. Performance Baseline and Deferral Criteria

### 9.1. Baseline to Capture

Before maintenance, snapshot:
- HTTP request rate and p95/p99 latency.
- 4xx/5xx counts and timeouts.
- CI queues and build durations.
- CPU/memory/heap/GC pauses.
- Thread pools/connection pools.
- Database latency/connections.
- Disk IOPS, throughput, latency, and queues.
- Blob store used size.
- Object storage requests/throttling.
- Proxy outbound requests and remote latency.

### 9.2. Conditions Not to Start Heavy Tasks

Defer maintenance when:
- Nexus is experiencing an active incident or degradation.
- CI backlogs are abnormally high.
- Critical upstreams are failing.
- Disk space is too close to capacity or I/O latency is already elevated.
- Database connection pools are near saturation.
- A blob store is unhealthy.
- The most recent backup has not been verified.
- Another migration, upgrade, restore, or repair is running.
- No on-call/owner is assigned for the change.

### 9.3. Pause or Rollback Criteria

During execution, evaluate:
- p95/p99 breaching SLO across multiple consecutive windows.
- 5xx/timeouts exceeding error budgets.
- Disk latency/queues rising enough to impact requests.
- Heap/GC or thread saturation.
- Prolonged database locks/waits.
- Object storage throttling.
- Task logs showing repeated errors or stalled progress.

Do not invent arbitrary numeric thresholds. Use your instance's SLOs, baselines, and capacity plan. For tasks that cannot cancel cleanly or where cancellation leaves partial indexes, consult task semantics before stopping.

## 10. Sample Schedules

### 10.1. Workload-Based Model

| Workload Group | Suggested Window | Rationale |
| --- | --- | --- |
| Cleanup policy | Low-load window, per retention | Reduces metadata load when builds are light |
| Compact blob store | After cleanup and once blobs age sufficiently | Limits I/O contention |
| DB/blob store backup | Dedicated maintenance window, closely coordinated | Ensures consistency and reduces contention |
| Search/browse repair | On symptom, dedicated window | Repair tasks can run long |
| Recalculate storage metrics | When inaccurate metrics detected | Slow-running |
| Reconcile component DB | Approved recovery window | Only when DB/blob metadata diverge |
| Docker garbage collection | After cleanup policy, low Docker pulls | Avoids registry contention |

### 10.2. Illustrative Weekly Schedule

Assuming low traffic around 01:00–05:00 UTC and a release freeze starting Thursday:
- Daily: collect metrics/logs; light cleanup tasks if retention policies and growth require.
- One or two windows per week: compact blob stores per backend and age criteria.
- Weekends: backups per RPO/RTO, synchronizing DB/blob store.
- On incident: repair tasks under separate change records, never in routine schedules.
- Before release peaks: freeze heavy maintenance and verify storage capacity.

These times are illustrative only. Pick times using actual telemetry, all consumer timezones, and retention periods.

### 10.3. Avoiding Backup and Compaction Overlap

Backups read the blob store while compaction can delete eligible blobs. If backup and compaction run concurrently, outcomes depend on backup architecture, snapshot consistency, and backend.

Schedule sequentially so that:
1. Cleanup/retention state is settled.
2. Backups complete per a consistent strategy.
3. Compaction runs according to designed policies and backup windows.
4. Restore assumptions are validated.

If your backup architecture uses supported coordinated snapshots/quiescing, document it clearly and test beforehand.

## 11. Sizing and Architecture Supporting Performance

### 11.1. Storage Latency Matters

Sonatype recommends fast, high-performance storage for the `sonatype-work` directory; blob stores may reside on slower network or object storage depending on workload. Blob store placement should offer the lowest practical latency for instance needs.

Do not treat free capacity as the sole storage metric. A volume with ample free space yet high latency can slow down cleanup/indexing/uploads.

Sources: [Infrastructure-based Best Practices](https://help.sonatype.com/en/infrastructure-based-best-practices.html), [Storage Guide](https://help.sonatype.com/en/storage-guide.html).

### 11.2. Do Not Create Excessive Blob Stores Arbitrarily

The Storage Guide notes that a large number of blob stores impacts performance because queries, cleanup, and indexing tasks are scoped per blob store. Blob store design should balance:
- Separation by retention/security.
- Backend performance/cost.
- Repository counts.
- Task scheduling.
- Backup/restore complexity.
- Growth and quotas.

Do not create a new blob store for every small repository without a clear operational reason.

### 11.3. Scaling Read Traffic with Proxy Nodes

If read load is heavy, a proxy-node architecture can offload read requests from the primary. A load balancer distributes traffic to proxy nodes; corresponding repository structures must be maintained.

New proxy nodes start with empty caches, raising cache misses during warm-up. Adding a node does not immediately drop latency. Warm proxy nodes can be cloned via backup/restore or VM/storage snapshots, though cloud blob stores require separate buckets and appropriate override settings so two instances do not unintentionally share one bucket outside design specs.

Source: [Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html).

### 11.4. Separating Workloads by Role

Depending on architecture, consider:
- Primary handling hosted writes/administration.
- Proxy nodes serving read-heavy traffic.
- Reverse proxy/load balancer handling TLS termination and request routing.
- Blob stores on backends with suitable latency.
- Prometheus/log platforms collecting metrics outside maintenance bottlenecks.

Do not adopt distributed architectures without verified backup/restore, repository consistency, and failover designs.

## 12. Troubleshooting When Maintenance Impacts Performance

| Symptom | Likely Cause | Verification and Remediation |
| --- | --- | --- |
| Builds slow down right at cleanup hour | Cleanup generating database/metadata load | Correlate task start, repository latency, and DB metrics |
| Downloads slow during compaction | Blob store I/O contention | Check disk/object latency, reduce concurrent tasks |
| Search slow after canceling rebuild | Index may be only partially rebuilt | Check search/browse and plan a complete rebuild |
| H2 backup pauses uploads | Database writes temporarily suspended | Move task to off-hours, inspect H2 task log |
| Compaction runs very long | Large blob store or backend throttling | Check task logs, IOPS, object storage APIs |
| Search index rebuild runs endlessly | Large dataset or slow storage/CPU | Check progress/logs; do not start another rebuild on the same repo |
| Component database missing metadata | Inconsistent restore or data issue | Use recovery runbook; do not schedule routine reconcile |
| Storage size metrics inaccurate | Stale/inaccurate blob store metrics | Consider controlled recalculate task |
| Docker GC fails to start | Another task already running on repository | Confirm only one GC task/repository |
| Two compact tasks cause queuing | Version/backend lacks concurrency support | Reduce concurrency, check release notes |
| Nexus remains slow after task Success | Disk queues, GC, or request backlog not yet drained | Monitor post-task metrics; do not conclude from task state alone |
| Disk usage does not drop | Soft deletes not yet compacted or backend retention | Check cleanup state, Blobs Older Than, storage provider |
| Proxy auto-blocks during maintenance | Upstream/network or worker contention | Separate remote failures from Nexus resource pressure |
| Task canceled to relieve load causes side effects | Task lacks clean cancel; partial index | Read task semantics and run guided repair |

### 12.1. Runbook for Tasks Causing Degradation

1. Identify task ID, type, repository/blob store scope, start time, and owner.
2. Compare latency/throughput before and after the task started.
3. Inspect CPU, heap/GC, database, disk, and object storage.
4. Check `request.log`, `nexus.log`, and task logs.
5. Determine whether the task can be safely canceled per task documentation.
6. If unnecessary and deferrable, stop/defer per change procedure.
7. Do not launch extra repair/compact tasks to "fix" a slow-running task.
8. Verify Nexus SLOs and CI queues recover.
9. Record incident timeline, task state, and affected data.
10. Revise the maintenance calendar/concurrency after postmortem.

### 12.2. After a Failed or Canceled Task

- Canceled search index rebuilds may leave partial indexes; verify search behavior.
- Failed backups must be marked unusable until files are verified and restores tested.
- Failed compactions require checking task logs and blob store health before retrying.
- Do not blindly re-run repair/reconcile tasks; save outputs and request support if data is inconsistent.
- If database/blob store show signs of divergence, pause other maintenance tasks until a recovery plan exists.

## 13. Hands-On Lab: Building a Maintenance Calendar and Running a Rehearsal

### 13.1. Lab Context

A Nexus lab with:
- Maven hosted/proxy/group.
- npm proxy.
- Docker hosted/proxy.
- Two blob stores on different backends.
- Prometheus/Grafana and access to task logs.
- Database matching the deployment.

Includes simulated build schedules and an off-peak maintenance window.

### 13.2. Part A — Build a Baseline

1. Collect request rates and p95/p99 latency across one workload cycle.
2. Record CPU, memory, GC, and database latency/connections.
3. Record disk latency/IOPS and blob store sizes.
4. Record CI queues and upstream traffic.
5. Identify peak and off-peak intervals.
6. Set SLOs and maintenance deferral thresholds.

### 13.3. Part B — Classify Tasks

Build a task inventory:
- Cleanup policy.
- Cleanup unused asset blobs.
- Compact blob store.
- Backup database/blob store.
- Rebuild search/browse index.
- Recalculate blob store storage.
- Reconcile component DB.
- Docker garbage collection.

Assign each task to routine, conditional repair, or recovery-only. Document impact, owner, scope, dependencies, and concurrency rules.

### 13.4. Part C — Cleanup/Compact Rehearsal

1. Create lab artifacts meeting age and policy match criteria.
2. Preview before running cleanup.
3. Run cleanup in a simulated off-peak window.
4. Verify soft-deletes.
5. Wait for "Blobs Older Than" if configured.
6. Run the appropriate compact blob store task.
7. Monitor disk I/O, task duration, and consumer latency.
8. Compare capacity before/after.

### 13.5. Part D — Backup Window

1. Identify the database type.
2. For H2, review write-suspension impact and pick a dedicated window.
3. Coordinate database backup and blob store backup close in time per the backup plan.
4. Do not overlap compaction during initial rehearsals.
5. Inspect backup artifacts and metadata.
6. Restore into an isolated environment.
7. Download components and verify checksums.

### 13.6. Part E — Repair Task Tabletop

Do not intentionally corrupt production indexes/databases. In a lab or tabletop:
- Analyze when rebuilding the search index is permitted.
- Simulate task cancellation and plan partial-index verification.
- Define the sole condition allowing component database reconciliation.
- Document change approval and backup requirements for repairs.
- Call out which tasks must never be put into daily crons.

### 13.7. Part F — Evaluate Concurrency

1. Check Nexus version and release notes.
2. Check compaction concurrency per blob store.
3. Confirm only one Docker GC task/repository.
4. Measure one heavy task in isolation.
5. Test concurrency only in staging/lab.
6. Compare latency, I/O, DB, and task duration.
7. Pick a concurrency level where SLOs remain met.

### 13.8. Evidence Sheet

~~~text
Nexus version/edition/deployment:
Database type:
Blob store names/types:
Repository scope:
Peak traffic window:
Maintenance window/timezone:
Baseline request rate:
Baseline p95/p99:
CPU/heap/GC:
DB latency/connections:
Disk latency/IOPS:
Object storage metrics:
Task inventory:
Routine tasks:
Conditional repair tasks:
Recovery-only tasks:
Concurrency limits:
Cleanup policy result:
Compact task result:
Backup start/end:
Database/blob backup references:
Restore verification:
SLO before/during/after:
Task errors/cancel decisions:
Revised calendar:
Owner/on-call:
Reviewer:
~~~

### 13.9. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Load baseline | Includes requests, latency, CPU, DB, disk, and CI queue |
| Maintenance window | Backed by data and consumer timezones |
| Task classification | Clear routine/repair/recovery-only separation |
| Cleanup/compact | Ordered with explicit blob store scope |
| Concurrency | Version-specific evidence documented |
| Backup | Coordinated database/blob store timing |
| H2 | Write suspension accounted for if using H2 |
| Search repair | Not scheduled routinely when unnecessary |
| Reconcile | Used strictly for recovery |
| Docker GC | One task/repository at a time |
| SLO guardrails | Deferral/stop criteria defined |
| Observability | Task logs, metrics, and dashboards present |
| Restore test | Evidence of artifact downloads and checksums |
| Runbook | Includes owner, stop/abort, and escalation |
| Calendar | Includes schedule, dependencies, and change blackouts |

## 14. Self-Assessment Questions

1. Why can maintenance tasks slow down dependency resolution?
2. Which resources commonly face contention during blob store compaction?
3. How do Cleanup Policy and Compact Blob Store differ in impact?
4. Why must the exact blob store be identified before creating a compact task?
5. Should search index rebuilds run nightly? Why or why not?
6. If a search rebuild is canceled, what state might the index be in?
7. In what situation is `Reconcile component database from blob store` used?
8. Why shouldn't reconcile be scheduled as routine maintenance?
9. How can the H2 backup task affect database writes?
10. How should database and blob store backups be timed together?
11. Why can running two concurrent compact tasks depend on Nexus version?
12. What per-repository concurrency limit applies to Docker garbage collection?
13. Why does a new proxy node cause a temporary spike in cache misses?
14. What data is needed to choose a maintenance window?
15. Under what conditions should on-call defer or pause maintenance?

**Completion criteria:** Learners correctly classify routine/repair/recovery tasks, establish maintenance windows using telemetry and SLOs, sequence cleanup–compaction–backup by dependencies, respect version/backend concurrency rules, avoid scheduling repair tasks routinely, and prove the system remains healthy during a maintenance rehearsal using metrics, logs, task outputs, and restore evidence.
