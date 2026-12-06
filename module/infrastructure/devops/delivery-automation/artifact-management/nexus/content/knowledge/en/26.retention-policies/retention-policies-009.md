# Monitoring Task Results and Storage Growth Rates

## 1. Why Must You Monitor Both Tasks and Capacity?

Nexus Repository runs many background tasks: policy-based component cleanup, cleaning unreferenced blobs, compacting blob stores, database backups, index rebuilds, and repository maintenance. A task showing it ran does not mean storage dropped; a task reporting success does not prove policies are selecting the right artifacts to keep/delete.

For example, a Cleanup Policy marks old components for soft deletion. Components disappear from Browse/Search, yet blobs remain on storage. The compact blob store task is what frees physical data per the storage mechanism. If operations monitor only the first cleanup task, they may mistakenly conclude storage has been reclaimed.

This lesson belongs to the **Retention Policies** chapter of the Sonatype Nexus Repository operations module. The objective is to establish a workflow for observing tasks, evaluating cleanup, tracking storage trends, and detecting storage exhaustion risks early.

After this lesson, you will be able to:

1. Read task status, schedule, last run, and last result.
2. Distinguish cleanup policy, soft delete, unused-asset cleanup, and compact blob store.
3. Compare component/blob counts against Used Size and Available Space.
4. Calculate storage growth rates, forecast time remaining, and identify repositories driving growth.
5. Detect overlapping tasks, recurring failures, or runs producing unexpected outcomes.
6. Verify policy previews before enabling production cleanup.
7. Design dashboards, alerts, reports, and runbooks per blob store.
8. Determine when to expand capacity, adjust retention, or move repositories to other storage.

> **Principle:** Monitor the entire chain from policy → component soft delete → unused asset cleanup → blob compaction → storage metrics. Do not treat "components vanished from the UI" as proof that physical space was reclaimed.

## 2. Cleanup and Storage Lifecycle Model

Nexus stores artifact files in blob stores. Repositories and component metadata reference blobs. Cleanup policies decide which components match removal criteria; cleanup tasks mark soft deletion so Nexus stops serving components in the repository. Subsequent tasks handle unused assets/blobs and compact the blob store to reclaim storage.

~~~mermaid
flowchart TD
  A["Component / asset published or cached"] --> B["Cleanup Policy criteria"]
  B --> C["Admin - Cleanup repositories"]
  C --> D["Soft-deleted components"]
  D --> E["Admin - Cleanup unused asset blobs"]
  E --> F["Orphaned / unused blobs"]
  F --> G["Admin - Compact blob store"]
  G --> H["Blob bytes hard-deleted / reclaimed"]
  H --> I["Re-measure Used Size / Available Space"]
  I --> J["Dashboard and capacity forecast"]
~~~

| Stage | Metadata Impact | Storage Impact |
|---|---|---|
| Cleanup Policy preview | Only estimates components matching criteria | No storage change |
| Cleanup repositories | Marks components soft-deleted | Typically does not reduce blob bytes yet |
| Cleanup unused asset blobs | Marks unneeded assets/blobs | May not free physical space immediately |
| Compact blob store | Permanently removes eligible blobs | Reclaims storage per backend |
| Storage backend garbage collection | Handles remaining items per object-store policy | May lag further behind Nexus task |

Nexus permits restoring certain components during the soft-delete phase prior to compaction. Once compact hard deletion occurs, do not assume the UI can recover them; rely on backups/restores or another upstream source.

## 3. Reading Task Monitor Properly

Under Settings → System → Tasks, the task table displays critical operational fields:

| Field | Meaning | How to Use |
|---|---|---|
| Name | Task name shown in UI/logs | Cross-reference runbook and owner |
| Type | Task type | Group by cleanup, backup, index, maintenance |
| Status | Disabled, waiting, running, or current progress | Detect unrun tasks or tasks running too long |
| Schedule | Configured schedule | Verify actual frequency/CRON |
| Next run | Next scheduled execution time | Check if schedules are being missed |
| Last run | Most recent execution time | Track freshness |
| Last result | Outcome of the most recent run | Detect failures and error trends |

Nexus also allows configuring email notifications for tasks, triggered on failure or both success/failure. Depending on task type, schedules can be Manual, Once, Hourly, Daily, Weekly, Monthly, or Advanced CRON.

### 3.1. Do Not Look Solely at Last Result

A task with Last result = OK does not guarantee operational goals were met:
- Cleanup task succeeded, yet the policy matched zero components.
- Compact task succeeded, yet zero blobs qualified for hard deletion.
- Task processed only one blob store while other blob stores have no task.
- Task completed, yet the storage backend is still awaiting garbage collection.
- Used Size metrics have not updated or exclude space pending expiration.

When evaluating tasks, compare at least four things: status, timing, affected object count, and post-task storage change.

### 3.2. Default Schedules Must Be Verified on the Instance

Current Sonatype documentation describes the default schedule for the cleanup service inconsistently across pages:
- The Cleanup Policies page states the repository cleanup task runs hourly by default.
- The Tasks page states the repository cleanup task is scheduled daily at 1 AM server time.

Therefore, never copy a default schedule into a runbook without checking your instance. Open the specific task, record Schedule, Next run, timezone/server time, and Enabled status; document any changes from the original schedule.

### 3.3. Task Access Privileges

Users need appropriate privileges to view/configure tasks. Sonatype documentation describes task privileges under `nexus-tasks`; updating tasks requires `nx-tasks-update` or `nx-tasks-all` depending on action. Do not grant task-editing privileges to every developer merely so they can view a storage dashboard.

## 4. Key Tasks to Observe in the Cleanup Lifecycle

### 4.1. Admin - Cleanup Repositories Using Their Associated Policies

This task applies Cleanup Policies assigned to repositories to soft-delete components matching all criteria. Per documentation, this is an auto-created system task that can be rescheduled or run manually.

Monitor:
- Whether the task is Enabled.
- Schedule and Next run.
- Last run/Last result.
- Which policies are assigned to which repositories.
- Expected component count from preview.
- Actual component count marked.
- Execution duration and error logs.
- Any repositories skipped or unaddressed by tasks.

### 4.2. Admin - Cleanup Unused Asset Blobs

This task cleans up asset blobs no longer needed after components are removed. Nexus maintains tasks per format; documentation notes they are typically created when adding a new repository format and run periodically every 30 minutes by default.

The task has a delay to avoid marking incomplete uploads or newly created assets. When inspecting, record:
- Format/task instance.
- Schedule and delay.
- Last run/result.
- Number of blobs/assets marked.
- Whether the task ran concurrently with large uploads.
- Logs showing missing blobs or repository inconsistencies.

Do not reduce the delay too low when large uploads or long-running publishers exist; that creates risk for assets still being written.

### 4.3. Admin - Compact Blob Store

Compact blob store hard-deletes eligible soft-deleted components/blobs and reclaims storage. Tasks must be scheduled for each blob store needing compaction on self-hosted deployments.

Monitor per blob store:
- Which task targets which blob store.
- Whether the task overlaps with backups, repairs, migrations, or blob-store moves.
- Bytes/components freed.
- Runtime duration.
- Final result and error count.
- Storage Used Size before/after.
- Whether the backend has a separate garbage collection step.

On Nexus Repository Cloud, the compact task is managed/scheduled automatically. Current documentation describes it running daily, processing blobs soft-deleted for at least 3 days; underlying storage may retain compacted blobs up to 45 days before permanent deletion. Do not apply this Cloud schedule to self-hosted.

### 4.4. Other Tasks Affecting Storage

| Task | Role | Monitoring Notes |
|---|---|---|
| Admin - Cleanup Tags | Cleans tags and associated components per maintenance criteria | Check Pro feature availability; verify tags/builds are no longer referenced |
| Docker - Delete incomplete uploads | Cleans incomplete Docker uploads | Watch upload timeouts and temporary storage |
| Docker - Delete unused manifests and images | Cleans orphaned manifests/layers | Careful with images pulled by digest |
| Repository - Delete unused components | Legacy task replaced by Cleanup Policies | Check if legacy tasks still exist |
| Admin - Backup H2 Database / Export databases | Backs up database | Does not back up blob contents; do not treat DB backup as full storage backup |
| Repair / Reconcile database from blob store | Syncs/recovers metadata | Avoid overlapping with conflicting maintenance tasks |

For Docker, tag cleanup and image/layer cleanup are distinct steps. Pull requests by digest do not reference tags; manifest/image cleanup tasks can clean up images pinned solely by digest. Do not enable Docker cleanup based only on tag counts without inventorying deployment manifests.

## 5. Measuring Capacity at the Blob Store

Settings → Blob Stores displays the fields:

| Metric | Meaning | Limitations |
|---|---|---|
| State | Started/Failed | UI status does not necessarily update in real time |
| Blob Count | Number of stored blobs/files | Not equivalent to component count |
| Used Size | Approximate used space | For object storage, excludes blobs marked for expiration not yet deleted |
| Available Space | Remaining capacity | May be unavailable or represented differently across object backends |
| Path | Filesystem path if file-based | Not every backend has a filesystem path |
| Type | Backend type | Know whether filesystem, network, or cloud object storage |

### 5.1. Do Not Confuse Component Count with Blob Count

One component can contain multiple assets; an asset may reference a dedicated blob or share blobs depending on the storage mechanism. Therefore:
- A drop in component count does not mean blob count drops proportionally.
- A drop in blob count does not mean Used Size drops substantially.
- One Docker image may contain layers shared with many tags/images.
- Metadata, indexes, and checksums also consume storage.
- A blob store group may distribute data across multiple storage members.

Capacity analysis must track both counts and bytes. Looking solely at component counts can hide a repository with a few massive files that poses greater risk than one with millions of tiny files.

### 5.2. Blob Store Status Can Be Stale

Sonatype documentation notes UI status and metrics do not update reactively. When a blob store becomes unreachable after startup, the UI does not necessarily reflect it immediately; status/metrics are updated at startup per current descriptions.

Combine UI with:
- Filesystem/object-store metrics.
- Cloud bucket metrics and lifecycle statuses.
- OS volume free space/inodes.
- Platform storage monitoring.
- Nexus logs and task logs.
- Health checks/network errors.

Do not treat a green UI icon as proof the backend is currently available.

## 6. Calculating Storage Growth Rates

A single snapshot shows the current state, not the growth rate. Record metrics at fixed intervals (e.g., every 15 minutes or hourly) and calculate deltas per blob store/repository.

### 6.1. Basic Formulas

Given two measurements:
- `Used_t0`: capacity used at the start time.
- `Used_t1`: capacity used at the later time.
- `DeltaTime`: elapsed time between the two measurements.

~~~text
GrowthRate = (Used_t1 - Used_t0) / DeltaTime
~~~

If measured in GiB and hours:

~~~text
GrowthGiBPerHour = (UsedGiB_t1 - UsedGiB_t0) / HoursElapsed
GrowthGiBPerDay  = GrowthGiBPerHour * 24
~~~

Forecasting time remaining until an alert threshold:

~~~text
RemainingGiB = CapacityGiB * AlertThreshold - UsedGiB
ETA_hours   = RemainingGiB / GrowthGiBPerHour
~~~

This formula only makes sense if the growth rate is positive and relatively steady. If the rate is negative due to cleanup/compaction, ETA does not apply.

### 6.2. Example

Suppose a file-based blob store has:
- Usable capacity: 1,000 GiB.
- Used Size at 08:00: 620 GiB.
- Used Size at 20:00: 668 GiB.
- Alert threshold: 85%.

Growth rate:

~~~text
(668 - 620) / 12 = 4 GiB/hour
4 * 24 = 96 GiB/day
~~~

Capacity at the 85% threshold:

~~~text
1,000 * 0.85 = 850 GiB
850 - 668 = 182 GiB remaining
182 / 4 = 45.5 hours
~~~

This forecast is a simple linear projection. Production should use 7/14/30-day trends and separate peak hours, release days, cleanup schedules, upload batches, and compaction.

### 6.3. Using Median/Percentiles Instead of a Single Delta

Artifact uploads can spike in batches. One heavy release day should not define the "normal" rate for the entire month. Track 7-day median growth/day, 30-day P90/P95 growth/day, peak usage, growth rate during peak hours, net growth before/after cleanup, and days compaction ran.

Forecasting via P90 can fit conservative capacity planning; state assumptions clearly and do not present ETA as an exact commitment.

## 7. Identifying Which Repository Drives Storage Growth

A Nexus repository uses a blob store or blob store group. Multiple repositories can share storage; thus total Used Size of a blob store does not automatically reveal which repository grew.

Analysis workflow:

1. Snapshot Blob Store metrics over time.
2. Fetch repository list and repository → blob store mappings.
3. Fetch repository size/metrics if supported by the instance and already calculated.
4. Compare component/asset counts by repository.
5. Group by format, hosted/proxy/group, and growth window.
6. Check whether cleanup/compact tasks ran during the measurement interval.
7. Cross-reference access/download/upload logs if needed.
8. Select top contributing repositories for deep analysis.

### 7.1. Sample Contribution Table

| Repository | Format/Type | Used Before | Used After | Net Growth |
|---|---|---:|---:|---:|
| maven-central | Maven proxy | 180 GiB | 205 GiB | +25 GiB |
| maven-releases | Maven hosted | 90 GiB | 96 GiB | +6 GiB |
| npm-group | npm group | 4 GiB | 4 GiB | 0 GiB |
| docker-hosted | Docker hosted | 280 GiB | 312 GiB | +32 GiB |
| raw-releases | Raw hosted | 22 GiB | 25 GiB | +3 GiB |

Numbers are illustrative. Group endpoints do not always store separate bytes; never add a group's size to its members' sizes if they reference shared storage. Use blob store mappings and repository metrics per exact version semantics.

### 7.2. Separating Gross Growth and Net Growth

- Gross growth: total new bytes written during the period.
- Soft-deleted bytes: marked for deletion, not yet hard-deleted.
- Compacted bytes: bytes removed from the blob store.
- Net growth: period-end change in Used Size.

~~~text
NetGrowth = UploadGrowth - ReclaimedBytes + OtherStorageChanges
~~~

If net growth stays positive despite cleanup tasks succeeding, new uploads may exceed compacted volume or storage metrics may not yet reflect backend deletions. Do not conclude a policy is ineffective from a single snapshot.

## 8. Dashboards and Operational Metrics

Design dashboards by blob store first, then drill down into repositories/tasks. Do not collapse all figures into one aggregate chart.

### 8.1. Storage Dashboard

| Metric | Suggested Frequency | Goal |
|---|---|---|
| Used Size / Capacity | 5–15 minutes | Detect storage filling up |
| Available Space | 5–15 minutes | Alert on remaining capacity |
| Blob Count | 15–60 minutes | Detect abnormal file count spikes |
| Growth GiB/day | 1 hour | Assess trends |
| Forecast to threshold | 1 hour/day | Predict date hitting threshold |
| Component/Asset Count | 1–6 hours | Find repositories growing in objects |
| Upload bytes by format/repository | Per logs/telemetry | Identify growth sources |
| Soft-deleted backlog | Per obtainable task/report | Detect uncompacted data |
| Compacted/reclaimed bytes | After each task | Evaluate cleanup effectiveness |
| Blob store state/errors | Continuous if supported by backend monitor | Detect backend failures |

### 8.2. Task Dashboard

| Metric | How to Interpret |
|---|---|
| Task enabled | Are required tasks enabled? |
| Last result | Success/failed/unknown? |
| Last run age | How long since the last run? |
| Next run delay | Is a next run scheduled? |
| Duration | Is runtime growing abnormally? |
| Failure count | Are failures repeating across cycles? |
| Processed count | Is there evidence the task processed items? |
| Reclaimed bytes | Did storage improve after compaction? |
| Task overlap | Is it overlapping with backup/repair/migration? |

### 8.3. Suggested Alerts

Thresholds must fit capacity and growth patterns. Example:

| Level | Illustrative Trigger | Action |
|---|---|---|
| Info | Used exceeds 70% | Review trends and forecasts |
| Warning | Used exceeds 80% or ETA < 14 days | Identify fast-growing repositories |
| Critical | Used exceeds 90% or ETA < 72 hours | Incident/capacity action |
| Task failure | Cleanup/compact failed 2 consecutive cycles | Investigate task/logs/backend |
| Task stale | Last run older than 2 schedule cycles | Check scheduler/disabled state |
| Backlog | Soft deletes growing yet compact not reducing | Check compact task/retention delay |
| Backend unhealthy | Blob store Failed or I/O error | Check storage/network immediately |

The 70/80/90% thresholds are illustrative examples, not Sonatype defaults. Factor in absolute free space, storage provisioning lead time, filesystem reserves, upload bursts, and capacity expansion options.

## 9. Previewing Policies and Verifying Actual Results

Cleanup Policies allow selecting format, release type, and criteria such as Component Age, Component Usage, Asset Name Matcher, or number of versions to retain when supported by format/version.

Conditions within the same policy combine via **AND** logic: components must satisfy every criterion to be selected. Multiple policies can be applied to a repository; policies can overlap.

Before scheduling:
1. Select the exact format.
2. Confirm target repositories.
3. Read age/usage definitions for hosted vs. proxy.
4. Confirm release/snapshot classification for the format.
5. Preview results.
6. Export CSV if provided by UI/version.
7. Check critical components needing retention.
8. Compare against release inventories and deployment references.
9. Review by repository/security owner.
10. Run in lab or controlled window before rollout.

**Preview is a snapshot at creation time**, not an audit or exact guarantee of the component count to be deleted. Newly published or downloaded components before the cleanup run can make actual results differ from preview.

### 9.1. Age/Usage Definitions

- Component Age: proxy typically counts from first download; hosted counts from upload/update.
- Component Usage: counts from last download; never-downloaded components use publish/update date as baseline.
- Release Type: prerelease detection differs by format.
- Retain Select Versions: depends on format, Nexus version, entitlement, and database.

Do not apply a single day count across all repositories. Proxy dependency caches may need longer caching; incoming candidates can be cleaned early; hosted releases must stay per support/rollback periods.

### 9.2. Caution with Number of Versions

Retaining a number of latest versions depends on format, Nexus version, entitlement, and PostgreSQL. Do not assume all formats support the same version comparison algorithm.

Specifically, the Nexus Repository Cloud release notes dated **September 4, 2026** announced temporarily disabling the Number of Versions criterion for Apt, Go, Helm, npm, NuGet, Pub, PyPI, RubyGems, Swift, Terraform, and Yum due to an issue that could mistakenly mark newer versions for deletion while keeping older ones. For policies previously configured on Cloud, Sonatype instructed disabling Admin - Compact blob store to preserve recoverability of blobs that may have been unintentionally marked/deleted.

This notice applies to Nexus Repository Cloud and the specified format list; do not generalize it automatically to all self-hosted deployments. Before enabling this criterion, inspect release notes, known issues, and support advisories for your exact edition/version. If already impacted, stop compaction and contact support/incident owner to assess recoverability.

## 10. Reading Logs and Investigating Failed Tasks

When a task fails or runs unusually long:

1. Record task name/type, task ID if present, and associated blob store/repository.
2. Record Last run, schedule, timezone, and Last result.
3. Open the task log or `nexus.log` around the timestamp.
4. Search for exceptions, timeouts, permissions, unavailable backends, and blob reference errors.
5. Check whether the task overlapped with other tasks.
6. Check disk space, inodes, object-store quotas, and latency.
7. Determine whether the task partially completed.
8. Compare pre- and post-run state/metrics.
9. Re-run only after verifying the root cause is fixed and retrying is safe.
10. Document incident, outcome, and follow-up actions.

Never delete blob files or edit the database to "clean up" task errors. Blob metadata and storage references are managed by Nexus; external edits can cause data loss or inconsistency.

### 10.1. Common Error Patterns

| Symptom | Possible Cause | Check |
|---|---|---|
| Cleanup succeeded, Used Size unchanged | Soft delete not yet compacted | Check cleanup-unused-blobs and compact tasks |
| Compact freed no bytes | No eligible blobs or backend pending deletion | Soft-delete backlog, blob-store backend |
| Task did not run | Disabled, schedule/timezone, or scheduler | Status, Next run, server logs |
| Task runs slowly | Many components, DB/storage latency, complex policy queries | Duration trend, query/task logs |
| Task failed disk full | Filesystem/object quota exhausted | Available space and backend metrics |
| Blob Count dropped, Used Size unchanged | Large blobs remain or shared layers | Size distribution, Docker references |
| Used Size dropped, bucket bill unchanged | Object storage expiration/GC lag | Provider metrics/lifecycles |
| UI shows blob store Started yet requests fail | Stale UI health metrics or post-startup failures | Backend health/logs |
| Repository size missing/empty | Metrics not computed or size copy/task issue | Repository metrics/repair instructions |
| Replicated remote still holds components | Local cleanup does not replicate deletions | Separate policies on each remote instance |

## 11. Task Scheduling and Avoiding Conflicts

Cleanup, compaction, backups, repairs, blob-store migrations, and repository indexing share database/storage resources. Overlapping schedules can increase latency or cause task failures.

Schedule design:
- Cleanup policies run frequently enough to match publish velocity.
- Cleanup unused asset blobs runs after a sufficient delay for long uploads.
- Compaction runs outside peak hours.
- Backups run in backup windows without overlapping conflicting tasks.
- Repair/reconcile and blob-store migrations get dedicated maintenance windows.
- Never run multiple compact tasks concurrently on the same blob store.
- Monitor durations to catch backlogs spilling into the next cycle.

Reference schedule for self-hosted requiring verification on your instance:

~~~text
00:30  Database/config backup per backup plan
02:00  Cleanup repositories
02:30  Cleanup unused asset blobs by format
03:30  Compact blob store per blob store
05:00  Collect storage metrics and reporting
~~~

This is an illustrative schedule; task defaults vary by version/deployment and different Sonatype doc pages may describe variations. Prioritize actual schedules, resource capacities, task conflicts, and measured runtimes.

## 12. Capacity Planning: Knowing When to Scale

Retention helps control growth, though it does not replace capacity planning. If net growth exceeds what can legitimately be cleaned up, add storage or adjust architecture.

### 12.1. Classifying Demand

- Growth from valid cache: new proxies used by many teams; expand capacity or adjust cache policy per need.
- Growth from releases: many versions required for rollback/support; do not delete just to satisfy quotas.
- Growth from duplicate artifacts: repeated builds publishing or poor naming strategies; improve release workflows.
- Growth from Docker layers: many tags, varied base images, dangling manifests; evaluate Docker cleanup by digest/reference.
- Growth from incomplete uploads: check Docker incomplete uploads task and proxy/network stability.
- Growth from orphaned/soft-deleted backlog: check cleanup-unused-asset and compact tasks.
- Growth from blob-store groups: analyze member-level capacity and fill policies.

### 12.2. Scaling Decisions

Consider adding filesystem volume/object-store capacity, splitting large repositories to separate blob stores, migrating repositories via the supported change blob store task, using blob-store groups when appropriate, tuning proxy caches and hosted retention, or upgrading database/storage throughput if task durations climb.

Blob store paths should not be altered directly after creation. Sonatype recommends creating a new blob store and using the supported move/migrate task, with backups and task-conflict controls.

## 13. Periodic Capacity Reporting

Weekly/monthly reports should contain:

~~~yaml
storageReport:
  generatedAt: "2026-11-30T06:00:00+07:00"
  instance: "nexus-prod"
  blobStores:
    - name: "default"
      state: "Started"
      capacityGiB: 1000
      usedGiB: 668
      availableGiB: 332
      usedPercent: 66.8
      growthGiBPerDay7d: 96
      etaTo85PercentHours: 45.5
  cleanup:
    repositoryCleanup:
      lastRun: "2026-11-30T02:00:00+07:00"
      lastResult: "OK"
      softDeletedComponents: 1240
    unusedAssetBlobs:
      lastRun: "2026-11-30T02:30:00+07:00"
      lastResult: "OK"
      softDeletedBlobs: 1312
    compact:
      lastRun: "2026-11-30T03:30:00+07:00"
      lastResult: "OK"
      reclaimedGiB: 41
  findings:
    - "docker-hosted grew faster than 7 days ago"
    - "maven-proxy shows steady cache growth"
~~~

Values are hypothetical data illustrating report structure. If the blob store is object storage, distinguish Nexus Used Size from bucket usage/billing; the two figures can diverge due to blob expiration/garbage collection.

### 13.1. Dashboard Review Meeting

During reviews, answer:

1. Which blob store has the highest Used/Capacity ratio?
2. How are 7-day and 30-day growth rates shifting?
3. What is the ETA to alert thresholds?
4. Which repositories/formats contribute most to growth?
5. Have cleanup policies been running on schedule?
6. Is there a backlog of soft-deleted components/blobs?
7. How many bytes has compaction reclaimed?
8. Does the backend object store still hold bytes pending deletion?
9. Have any tasks failed or overrun their cycles?
10. Do policies risk deleting actively deployed/rollback releases?
11. Should we adjust retention or provision more capacity?
12. Who owns follow-up actions and deadlines?

## 14. Troubleshooting by Symptom

| Symptom | Common Cause | Action |
|---|---|---|
| Stale Last run, empty Next run | Task disabled or scheduler/schedule error | Check Enabled, Schedule, and logs |
| Repeated Failed Last result | Backend/permission/DB/storage error | Inspect task logs and `nexus.log` |
| Cleanup policy selects no components | Criteria mismatch or wrong format/release type | Preview and verify AND conditions |
| Preview differs from actual cleanup | Snapshot shifted from concurrent publishes/downloads | Compare timestamps and query results |
| UI components gone yet disk unchanged | Soft delete not compacted | Check asset cleanup/compaction |
| Compaction does not reduce usage | No eligible blobs or storage GC lag | Check task/backend metrics |
| Used Size grows despite cleanup running | Growth exceeds reclamation or metrics stale | Compute gross/net growth over time |
| Blob store Started yet requests fail | Stale UI metrics or post-startup network/storage failure | Check backend health and logs |
| S3/Azure bill differs from Nexus Used Size | Pending expiration and provider GC | Compare provider metrics/lifecycles |
| Docker image by digest lost | Manifest cleanup may remove untagged images | Check deployment digest inventory |
| Repo size empty | Metrics uncomputed or repair/version issue | Follow version-appropriate support workflow |
| Local cleanup, replicas still hold components | Cleanup does not delete remote replicated copies | Configure policies on each instance |
| Task conflict during compact/migrate | Overlapping maintenance tasks | Halt conflicting schedules per maintenance plan |
| Number of Versions picks wrong versions | Format/version comparator issue or advisory | Stop compaction and check release notes/support |

### 14.1. Sudden Storage Growth Investigation Runbook

1. Snapshot Used Size/Available Space/Blob Count.
2. Compare against 24 hours, 7 days, and 30 days ago.
3. Identify the growing blob store and repositories using it.
4. Break down gross uploads by format/repository if telemetry is available.
5. Inspect release batches, Docker tags/layers, proxy caches, and Raw uploads.
6. Check cleanup policy previews and task results.
7. Check soft-delete backlogs and compact eligibility.
8. Check backend quotas, filesystems/inodes, and storage latency.
9. Calculate ETA to threshold using P50/P90 trends.
10. Decide whether to expand capacity, tune retention, or investigate publish anomalies.
11. Record owner, action, deadline, and post-intervention figures.

## 15. Hands-On Exercises: Monitoring Tasks and Storage Growth

### Exercise A — Task Inventory

1. Open Settings → System → Tasks.
2. List repository cleanup, unused asset blobs, and compact tasks.
3. Record Type, Status, Schedule, Next run, Last run, and Last result.
4. Note which tasks are auto-created vs. administrator-configured.
5. Verify timezone/server time.
6. Create alerts for task failures or staleness.

**Outcome:** an inventory with owners and the instance's actual schedules.

### Exercise B — Monitoring the Cleanup Lifecycle

1. Pick a lab repository containing old test components.
2. Create a Cleanup Policy and assign it to the repository.
3. Preview the component list.
4. Run the repository cleanup task.
5. Confirm components are soft-deleted from Browse/Search.
6. Observe cleanup unused asset blobs.
7. Run compact blob store in a maintenance window.
8. Measure Used Size/Blob Count before and after.

**Outcome:** distinguish component cleanup from physical storage reclamation.

### Exercise C — Calculating Growth Rates

1. Collect Used Size hourly for at least 7 days in lab/monitoring.
2. Calculate delta GiB/hour and GiB/day.
3. Calculate median and P90 growth.
4. Forecast ETA to 80% and 90%.
5. Cross-reference cleanup/compaction timings.
6. Document error margins and assumptions.

**Outcome:** dashboards showing trends rather than just a single current figure.

### Exercise D — Finding Repositories Driving Growth

1. Map repositories to blob stores.
2. Gather repository/component/asset metrics.
3. Identify the fastest-growing format.
4. Compare upload/download and task activity.
5. Identify root cause: proxy cache, release builds, Docker layers, or orphaned blobs.
6. Propose retention/capacity actions and owners.

**Outcome:** pinpoint the largest contributor with evidence.

### Exercise E — Cleanup Policy Safeguards

1. Create a policy with age/usage criteria in a lab repository.
2. Preview selected components.
3. Compare against release inventory.
4. Run cleanup and monitor soft-deleted count.
5. Verify the compact task targets the right blob store.
6. If the format has Number of Versions, verify known issues/entitlements before testing.
7. Build and test a recovery plan in lab.

**Outcome:** verified policy scope, task results, and final storage figures.

### PASS Criteria

| Criterion | PASS When... |
|---|---|
| Task inventory | Includes status, schedule, last run/result, and owner |
| Cleanup workflow | Distinguishes policy, soft delete, unused-asset cleanup, and compaction |
| Preview | Reviewed prior to production |
| Storage metrics | Measures Used, Available, Blob Count per blob store |
| Growth rate | Includes delta, median/P90, and ETA |
| Attribution | Identifies repositories/formats driving growth |
| Alerts | Thresholds set for storage/tasks/backend |
| Recovery | Knows which stages remain recoverable |
| Capacity | Has expansion plan when growth outpaces retention |
| Audit | Has pre/post-task evidence and owner/action |

## 16. Self-Check Questions

1. **How does Last result differ from Status?** Status describes current state/schedule; Last result is the outcome of the most recent run.
2. **Does Cleanup Policy delete blobs immediately?** No; the policy task soft-deletes components first.
3. **Which task handles unused asset blobs?** Admin - Cleanup unused asset blobs.
4. **Which task reclaims physical storage?** Admin - Compact blob store.
5. **Why can cleanup succeed while Used Size does not drop?** Not yet compacted, no eligible blobs, or backend GC has not finished.
6. **Does Blob Count equal component count?** No; components and assets/blobs have one-to-many/shared relationships.
7. **What might object storage Used Size omit?** Blobs marked for expiration that are not yet physically deleted.
8. **Is the Blob Store UI status real-time?** Not necessarily; documentation notes metrics do not update reactively after startup.
9. **How is Component Usage calculated for never-downloaded components?** Uses publish/update date as baseline.
10. **How do criteria within a Cleanup Policy combine?** All conditions must be true.
11. **Is policy preview an audit?** No; it is a snapshot and results may change before the task runs.
12. **Why must you verify task schedules on the instance?** Documentation describes varying default schedules across pages/versions/deployments.
13. **What risk does Docker cleanup pose to digest-only images?** Manifests without tag references may be selected by cleanup tasks.
14. **How is storage growth rate calculated?** Delta Used Size divided by elapsed time between two measurements.
15. **When must a blob store be expanded?** When forecasted growth exceeds capacity sooner than storage can be provisioned, even after valid retention.

## Official References

- [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): criteria, preview, soft-delete tasks, unused asset blobs, compaction, Docker cleanup, and Number of Versions.
- [Sonatype – Tasks](https://help.sonatype.com/en/tasks.html): task status, schedules, Next run, Last run/Last result, notifications, and task catalog.
- [Sonatype – Blob Stores](https://help.sonatype.com/en/blob-stores.html): Blob Count, Used Size, Available Space, state, and backend caveats.
- [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): repository/blob store relationships and storage layout.
- [Sonatype – Cleanup Performance Data](https://help.sonatype.com/en/cleanup-performance-data.html): cleanup performance metrics.
- [Sonatype – Repository Size Calculation Performance Data](https://help.sonatype.com/en/repository-size-calculation-performance-data.html): performance of repository size calculations.
- [Sonatype – Investigating Blob Store and Repository Size and Space Usage](https://support.sonatype.com/hc/en-us/articles/115009857008-Investigating-Blob-Store-and-Repository-Size-and-Space-Usage): investigating storage consumption.
- [Sonatype – Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html): September 4, 2026 notice on Number of Versions cleanup for certain Cloud formats.

*Task schedules, cleanup criteria, entitlements, backend metrics, and compaction behavior depend on Nexus version, edition, database, and blob store type. Figures/thresholds in examples are illustrative. Before enabling production cleanup, preview and review release inventories; monitor soft delete, compaction, and storage backends separately.*
