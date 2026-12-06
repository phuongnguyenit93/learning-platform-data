# Monitoring Cleanup, Backup, and Maintenance Tasks

## 1. Operational Observability Goals

Sonatype Nexus Repository is a critical component in the build and release pipeline. When Nexus cannot serve dependencies, publish artifacts, or retrieve metadata, multiple pipelines can fail together. Cleanup, compact, backup, and repair tasks can also consume I/O, temporarily restrict writes, or affect repository availability.

Stable operations require observing three aspects simultaneously:

1. **Service and requests:** Is Nexus reachable, are request latencies or errors increasing, and which consumers are impacted?
2. **Background tasks:** Are cleanup, compact, backup, and repair tasks running on schedule, completing, and avoiding conflicts?
3. **Recoverability:** Are the database, blob store, configuration, and node identity consistently backed up; can backups actually be restored?

Simply seeing the UI load does not prove Nexus is healthy. Likewise, a task showing `Completed` does not prove all data is protected or disk space was reclaimed. You must combine request logs, application logs, task logs, metrics, storage metrics, and restore tests.

This lesson belongs to the **System Observability** chapter in the Nexus Repository operations module for managing, distributing, and controlling artifacts in build and release pipelines. The focus is building dashboards and alerts for cleanup, backup, and maintenance tasks; tracking schedules; verifying backups; and coordinating safe maintenance windows.

### Learning Objectives

After this lesson, learners can:

1. Monitor task status, schedules, outcomes, and execution duration.
2. Distinguish between `nexus.log`, `request.log`, and task-specific logs.
3. Collect Metrics API data and select endpoints per Nexus version.
4. Build dashboards/alerts for cleanup, compact, backup, capacity, and request health.
5. Verify that database, blob store, node ID, and configuration are backed up consistently.
6. Design restore drills with RPO/RTO.
7. Handle failed tasks, overdue tasks, storage pressure, and post-restore inconsistencies.
8. Author maintenance runbooks with pre/post checks and clear escalation paths.

> **Scope:** Nexus Repository 3 self-hosted. Task names, metrics, API paths, UI, and required permissions vary by version/edition. Verify OpenAPI specs, release-specific documentation, and actual configurations. Never run cleanup/compact/repair in production merely to test dashboards.

## 2. Overall Observability Model

~~~mermaid
flowchart TD
    USERS["Maven / npm / Docker / API clients"] --> NEXUS["Nexus Repository"]
    NEXUS --> REQ["request.log"]
    NEXUS --> APP["nexus.log"]
    NEXUS --> MET["Metrics API"]
    TASKS["Cleanup / Compact / Backup / Repair tasks"] --> TASKLOG["Task logs"]
    TASKS --> APP
    TASKS --> DB["Database"]
    TASKS --> BLOBS["Blob stores"]
    REQ --> COLLECT["Log and metrics collector"]
    APP --> COLLECT
    TASKLOG --> COLLECT
    MET --> COLLECT
    DB --> BACKUP["Database backup"]
    BLOBS --> BACKUP
    CONFIG["Configuration + node ID"] --> BACKUP
    COLLECT --> DASH["Dashboards"]
    COLLECT --> ALERT["Alerts / incident routing"]
    BACKUP --> DRILL["Restore verification / DR drill"]
    DASH --> OPS["Operations team"]
    ALERT --> OPS
    DRILL --> OPS
~~~

A minimal observability system should include:
- Application health checks and request checks against repository URLs.
- Request rate, status codes, bytes, latency, and breakdown by client/user-agent if available.
- CPU, heap, garbage collection, thread pools, disk, network, and database health.
- Blob store counts/sizes/quotas and cloud provider metrics.
- Task run status, duration, last success, next run, and logs.
- Backup freshness, backup job results, storage integrity, and restore drill results.

You can separate dashboards for service health, storage, background tasks, and backup/DR; use consistent timestamps and instance/node labels to correlate investigations.

## 3. Monitoring Tasks in Nexus

Nexus provides a Tasks table in the administration area to view and coordinate maintenance tasks. Users with appropriate permissions, including the `nx-tasks` privilege, can access task configuration per current documentation.

Key columns in the Tasks table:

| Field | Meaning | Operational question |
|---|---|---|
| Name | Operator-defined name to identify the task | Which repository/blob store does the task belong to? |
| Type | Task type | Is this cleanup, compact, backup, or repair? |
| Status | Disabled, waiting, running, or current progress | Is the task stuck or running too long? |
| Schedule | Execution schedule | Does it fall inside the maintenance window? |
| Next run | Next scheduled execution time | Is the task behind schedule? |
| Last run | Most recent execution time | Is it running at the expected cadence? |
| Last result | Outcome of the most recent run | Did it error or only partially complete? |

### 3.1. Creating a task inventory

For every task to monitor, record:
- Task name and task type.
- Nexus instance/node.
- Repository/blob store scope.
- Enabled/disabled state.
- Schedule and server timezone.
- Next run.
- Last run/last result.
- Owner and associated runbook.
- Impact severity if the task fails or runs late.

Inventory example:

| Task | Scope | Example cadence | Owner | Post-run check |
|---|---|---|---|---|
| Cleanup repositories using associated policies | Repositories with cleanup policies | Daily or per retention | Repository operations | Soft-deleted component count, logs |
| Cleanup unused asset blobs | Relevant formats/repositories | Per system task schedule | Repository operations | Orphan assets processed |
| Compact blob store | Specific blob store | Per capacity/maintenance window | Storage operations | Used size/count and logs |
| Backup H2 Database | H2 database | Per RPO | Platform operations | Backup file and restore test |
| Database export/backup | Database per deployment | Per RPO | DBA/platform | Backup completion and DB validation |
| Docker cleanup tasks | Docker repositories | Per retention | Container platform | Pull test by tag/digest |

These frequencies are planning examples, not Nexus defaults. Actual frequencies must derive from RPO, artifact creation rates, storage capacity, and retention requirements.

### 3.2. Monitoring schedules

Use schedule, next run, and last run to detect unexpectedly disabled tasks, next runs outside approved windows, tasks failing to trigger on schedule, overlapping or delayed tasks from unfinished prior runs, heavy tasks clustered simultaneously, and unowned tasks.

Task schedules in Nexus use Quartz cron expressions. Examples from the Tasks documentation:
- 10:15 daily: `0 15 10 * * ?`
- 10:15 Monday to Friday: `0 15 10 ? * MON-FRI`
- 00:30 daily: `0 30 0 * * ?`

Verify the host timezone and schedule semantics on your exact instance. Do not assume Quartz cron expressions are identical to five-field Linux cron.

### 3.3. Alerting on overdue and failed tasks

Alerts should include:
- Task expected schedule.
- Last successful run.
- Current status.
- Runtime compared to baseline.
- Last result and log location.
- Repository/blob store scope.
- Recipient and runbook.

Example rules:
- Backup task overdue relative to RPO: high-severity alert.
- Consecutive cleanup/compact failures: alert storage operations.
- Task Running longer than baseline: alert to inspect, do not auto-kill.
- Task Disabled without a change record: configuration alert.
- Repair task started outside an incident/change window: urgent alert.

Set thresholds based on real baselines and task types. Do not apply the same timeout to compacting a 10 GB store and a multi-TB store.

## 4. Task Logs and Application Logs

Task logs provide details specific to each execution; `nexus.log` captures application-wide events and some task progress. `request.log` records inbound HTTP requests.

| Log | Content | When to use |
|---|---|---|
| `nexus.log` | Startup/shutdown, application activity, warnings/errors, some task progress | Check general errors, JVM, database, task lifecycle |
| `request.log` | HTTP requests, client IP, user ID, user-agent, status, bytes, response time | Analyze consumer errors and latency |
| Task-specific logs | Per-run output for each task execution | Inspect scope, item counts, errors, and task progress |
| `audit.log` | Audit events per logger configuration | Trace security-related changes/activities |
| Cloud/storage audit logs | API requests, denied operations, lifecycle/GC per provider | Analyze S3/Azure permissions and storage deletions |

### 4.1. Locations and retention

Sonatype documentation places logs in:

~~~text
$data-dir/log/
$data-dir/log/tasks/
~~~

Task logs are stored separately per run, and current Tasks documentation states retention is around 30 days. Task log filenames include the task type and start timestamp. Task output may also appear in `nexus.log`; long-running tasks may log periodic progress into `nexus.log`.

`request.log` and `nexus.log` are usually rotated/compressed daily. Log collectors should ingest logs before local files rotate or expire. If longer audit retention is required, ship logs to a centralized storage system per policy.

### 4.2. Reading request.log

Valuable fields:
- Timestamp.
- Client IP.
- Authenticated user ID.
- User-Agent.
- Response status.
- Bytes sent.
- Total response time.

This log helps identify 401/403/404/5xx rates, slow requests by repository path, excessive client retries, unusual spikes/drops in download bytes, a user/runner generating high error counts, and increased artifact serving latency after maintenance.

Do not log tokens, Authorization headers, or secrets. When sharing logs with vendors or tickets, redact users/IPs if sensitive under organizational policy.

### 4.3. Logging levels

Nexus uses Logback. Common log levels:
- ERROR: failure preventing a function from working.
- WARN: abnormal condition that may affect operations.
- INFO: normal operational information.
- DEBUG/TRACE: highly detailed, used for targeted investigation.

Do not leave the ROOT logger at DEBUG/TRACE long-term without assessing log volume and data sensitivity. Sonatype notes that audit events are logged at INFO; if the ROOT logger is set higher than INFO (e.g., WARN/ERROR), audit events may fail to write to `audit.log`.

When raising log levels:
1. Specify the exact logger to raise and the issue under investigation.
2. Set an investigation time limit.
3. Monitor log volume and disk space.
4. Collect sufficient evidence.
5. Revert the logger to its normal level.
6. Record the change/incident record.

### 4.4. Log Viewer and HA

In non-HA deployments, Log Viewer under Settings → Logs allows viewing and downloading logs; access is restricted by Sonatype-specified admin privileges. In HA deployments, Log Viewer is unavailable per current documentation; logs reside separately on each node. Collect from all nodes and tag node ID/hostname so single-node errors are never missed.

## 5. Metrics API and Dashboards

Nexus provides a JSON metrics endpoint to observe instance metrics. Sonatype announced an endpoint change in Nexus Repository 3.81.0:

| Version | Metrics endpoint |
|---|---|
| Nexus 3.81.0 and later | `/service/rest/metrics/data` |
| Before Nexus 3.81.0 | `/service/metrics/data` |

The metrics endpoint requires authentication and the `nexus:metrics:read` privilege. Do not grant `nx-admin` solely so scrapers can read metrics. Create a dedicated read-only service identity for monitoring.

Query example (adjust endpoint by version):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_METRICS_USER:$NEXUS_METRICS_TOKEN" \
  "https://nexus.example.com/service/rest/metrics/data"
~~~

For Nexus older than 3.81, substitute the legacy path. Metric names and schemas may change; inspect the JSON returned by your exact instance and the Service Metrics Data API documentation before writing parsers.

### 5.1. Collecting metrics

A collector can:
1. Poll the endpoint on a controlled schedule.
2. Authenticate using an identity with `nexus:metrics:read`.
3. Validate HTTP status and JSON structure.
4. Attach instance/node/version labels.
5. Record the scrape timestamp.
6. Export metrics to Prometheus-compatible monitoring or the organization's observability platform.
7. Alert on repeated scrape failures or missing metrics.

Do not assume every field in telemetry JSON is a suitable time-series metric; some values may be configuration or snapshot fields. Preserve source timestamps and schemas during processing.

### 5.2. Service health dashboard

| Group | Metrics / signals | How used |
|---|---|---|
| Availability | Health/status endpoints, successful probes | Detect Nexus unavailability |
| Requests | Request count, status classes, response times | Track errors and latency |
| Throughput | Bytes in/out, request rate | Understand load and consumer behavior |
| JVM | Heap usage, GC pauses, process memory | Detect memory pressure/issues |
| Threads | Thread pool/worker utilization if exposed | Find request/task bottlenecks |
| Database | Connectivity, latency, connection errors | Detect metadata service bottlenecks |
| Blob store | Blob count, used size, available/quota | Forecast storage capacity |
| Background tasks | Task status, duration, last result | Detect missed maintenance |
| Backup | Last successful backup, age, restore tests | Control RPO and DR readiness |

Not every metric is provided by the Metrics API. Combine Nexus metrics, request/task logs, JVM monitoring, and infrastructure (OS/cloud/database) for a complete dashboard.

### 5.3. Task operations dashboard

Maintain a dedicated table:
- Task name/type.
- Instance/node.
- Scope.
- Enabled state.
- Next run.
- Last run.
- Last result.
- Runtime.
- Last successful run.
- Link to task log.
- Ticket/change window for maintenance tasks.

For each task, display daily/weekly runtime trends. If compact suddenly takes multiples of baseline, inspect blob counts, storage latency, concurrent workloads, and cloud throttling before increasing schedule frequency or concurrency.

### 5.4. Storage dashboard

Monitor Blob Count, Used Size, Available Space, Soft Quota, filesystem percentage/inode usage, S3 object count/bytes/request errors/replication status, Azure capacity/soft-deleted/versioned data/GC progress, and growth rate/projected days until capacity thresholds.

Soft quota in Nexus is a warning and does not necessarily block reads/writes. Quota alerts must pair with a capacity plan and storage expansion actions before reaching full capacity.

## 6. Alert Design: Actionable Alerts

A good alert specifies the metric/log, scope, and first remediation step. Avoid alerts that only state "Nexus unhealthy".

| Alert | Illustrative condition | Priority | First action |
|---|---|---|---|
| Nexus unavailable | Continuous health probe failures | Critical | Check process, ingress, database, and blob store |
| Request error spike | 5xx abnormally high vs. baseline | High | Correlate `nexus.log`, `request.log`, and dependencies |
| Repository access denied spike | Rising 401/403 on a repository | Medium/High | Check credentials, roles, and client config |
| Slow artifact download | p95/p99 above baseline | High | Check request path, blob storage, network, and JVM |
| Blob store low capacity | Free space below operational threshold | High | Expand storage, evaluate safe cleanup/compact |
| Task failure | Last result Failed | High depending on task | Open task log and corresponding runbook |
| Task overdue | No successful run within RPO/maintenance policy | High | Check enabled state/schedule/previous execution |
| Backup overdue | Backup age exceeds RPO | Critical | Check database/blob backup pipeline and notify owner |
| Backup verification failed | Checksum/restore test failed | Critical | Treat backup as unusable; halt risky changes and investigate |
| Database/storage mismatch | Repair warnings or missing blobs | Critical | Halt cleanup/compact; preserve evidence and escalate |
| Log disk pressure | `$data-dir` or log filesystem nearly full | High | Adjust log forwarding/rotation and expand disk |

### 6.1. Do not set arbitrary thresholds

Percentages like 70%, 85%, or 95% can serve as starting points in an organization, but you must consider growth rate, storage procurement/expansion lead time, peak artifact size, backup staging space, cleanup/compact duration, and seasonal/release-train usage.

A 90% threshold may be too late for a fast-growing volume; 70% may cause excessive noise on slow-growing storage with auto-expand. Measure baselines first, then set warning/critical thresholds by lead time.

### 6.2. Preventing alert fatigue

- Group multiple task failures within the same maintenance window into one incident.
- Use inhibition: if Nexus is unavailable, suppress cascading request-scrape alerts.
- Distinguish warnings, pages, and tickets.
- Page after hours only for consumer-impacting incidents or data-loss risks.
- Attach owners/runbooks to alerts.
- Auto-resolve when metrics stabilize while retaining history.

## 7. Monitoring Cleanup, Unused Assets, and Compact

Cleanup and compact are related stages with different outcomes. Cleanup policies mark components as soft-deleted; cleanup unused asset blobs handles orphaned assets; compact/backend garbage collection completes physical space reclamation depending on storage.

### 7.1. Observation sequence

Monitor in order:
1. Cleanup policy task starts and completes.
2. Number of components selected/marked.
3. Cleanup unused asset blobs runs and its outcome.
4. Compact task runs on the right blob store.
5. Filesystem/object storage usage changes.
6. Repositories continue serving retained artifacts.

Do not conclude cleanup failed just because used size does not drop immediately; check the backend and hard-delete mechanics. On S3/Azure, provider-side retention/versioning/GC can delay physical storage reduction.

### 7.2. Task log fields to capture

For each run, capture task name/type and ID, repository/blob store scope, start/end times and duration, status/result, items processed if logged, warnings/errors, before/after bytes/counts, and provider requests/errors for object storage.

Task logs have finite retention. Export critical logs and metrics to a centralized system during the maintenance window; do not wait for an incident to search old logs.

### 7.3. Long-running compact tasks

When compact runs long:
- Compare runtime against history and blob count.
- Inspect disk I/O, latency, CPU, and network.
- Check provider throttling/request errors.
- Confirm no conflicting migrations, repairs, or tasks are running.
- Check `nexus.log` to verify the task is still making progress.
- Do not start an overlapping compact task on the same scope while one is active.
- Do not kill the process or manually delete blobs without a runbook/support guidance.

## 8. Monitoring Backups and Data Consistency

Nexus stores metadata/configuration in the database and binary content in the blob store. The database holds references to blobs; backing up only the database or only the blob store does not create a complete backup.

Sonatype recommends scheduling database and repository data backups close together in time to minimize state divergence during restores. Backup plans should cover the database, blob stores, required application/configuration data, node ID, and external secrets/certificates/configuration per organizational runbook.

### 8.1. Blob store backups

For File blob stores, back up the directory containing blobs. A common location is under `$data-dir/blobs`, though it may be configured elsewhere. If backing up blob stores separately, avoid duplicate backups of the same directory when backing up the data directory.

For object storage:
- Use backup/replication capabilities supported by the cloud provider.
- For S3 replication, Sonatype documentation states both source and destination buckets must have versioning enabled.
- Verify IAM, encryption, retention, and object restore capability.
- Do not delete objects/prefixes with lifecycle policies outside verified guidance.

### 8.2. Database backups

**PostgreSQL-backed deployments**
- Use PostgreSQL native backup tools or the infrastructure provider's backup capabilities.
- Align database snapshot/export timing with blob store snapshots.
- Verify backup exit status and WAL/point-in-time recovery if required by architecture.
- Run restore tests in an isolated environment.

**H2-backed deployments**
- The `Admin - Backup H2 Database` task is available.
- The task exports the database backup to the configured location.
- While the task runs, database write access is temporarily suspended; schedule off-hours.
- Sonatype still recommends periodic offline backups while Nexus is stopped, following proper procedures.
- The H2 backup task does not automatically back up blob stores.

Do not apply H2 tasks to PostgreSQL deployments. Identify the database backend before building backup dashboards.

### 8.3. Node ID and application/data directories

The Node ID must be protected alongside backups. Sonatype documentation places the node ID file at:

~~~text
$data-dir/keystores/node/
~~~

When restoring or migrating servers, restore the exact node ID file to the right path before starting Nexus per documentation. If the node ID is missing, blob storage metrics and certain reports such as Firewall reports may malfunction after a restore/move.

The application directory (`$install-dir`) contains the application, Java libraries, and configuration files; the data directory (`$data-dir`) contains repositories, components, and managed data. Identify the exact data/install paths in your deployment rather than assuming defaults are always used.

### 8.4. Backup matrix

| Component | File store | S3 | Azure | Notes |
|---|---|---|---|---|
| Database | DB backup | DB backup | DB backup | Synchronize timing with storage |
| Blob content | Directory backup | Bucket backup/replication | Provider backup/versioning per design | Verify restorability |
| Node ID | Backup `keystores/node` | Same | Same | Restore to exact location |
| Application/config | Backup as needed | Backup as needed | Backup as needed | Record version and configuration |
| Certificates/secrets | Per secret manager | Per secret manager | Per secret manager | Never write plaintext into tickets |
| Restore validation | File checksum + smoke test | Object restore test | Provider restore test | Periodic drills |

## 9. Backup Freshness, RPO, and RTO

Two objectives must be defined upfront:
- **RPO (Recovery Point Objective):** the maximum acceptable data loss for the organization, expressed as the time gap between the recovery point and the incident.
- **RTO (Recovery Time Objective):** the maximum time allowed to restore the service to business-acceptable levels.

Examples:
- 4-hour RPO: the organization requires consistent backup points no older than 4 hours by design.
- 2-hour RTO: runbooks, compute, database, and blob restores must finish within that target window.

These numbers are examples only. Do not base RPO/RTO on cron schedules; measure actual time to back up, restore the database, restore blobs, start Nexus, verify consistency, and run smoke tests.

### 9.1. Backup dashboard

| Metric | Meaning |
|---|---|
| Last successful DB backup | Latest database backup point |
| Last successful blob backup | Latest repository data backup point |
| Backup timestamp delta | Time difference between DB and blob backups |
| Backup age | Time elapsed since the last successful backup |
| Backup bytes/objects | Volume of protected data |
| Backup job duration | Completion time |
| Checksum/validation result | Whether the backup passed integrity checks |
| Restore drill date/result | Most recent successful restore test |
| RPO compliance | Whether backup age and consistency meet RPO |
| RTO measured | Actual duration of the most recent restore |

A green backup job does not prove data is restorable. Dashboards must include restore drill results and test dates.

## 10. Restore Drills and Consistency Checks

Restore tests should run in an isolated environment following version- and database-specific guidance. Never overwrite production to test a restore.

### 10.1. General sequence

1. Select database and blob store backups from the same point in time or as close as possible per supported consistency strategy.
2. Prepare the compatible Nexus version/JDK and configuration.
3. Restore the database per backend procedure (PostgreSQL/H2).
4. Restore the blob store.
5. Restore configuration and node ID.
6. Start Nexus on an isolated network to avoid accidentally sending requests/notifications to production systems.
7. Verify startup, repository states, and logs.
8. Inspect components/assets and download a representative set of artifacts.
9. Verify metrics/blob counts and consistency.
10. Time each step and compare against RTO.

### 10.2. Data repair after skewed-time restores

If database and blob store backups were taken at different times, metadata may reference non-existent blobs or blobs may exist without matching database rows.

Sonatype documentation notes that starting in Nexus Repository 3.84.0, UI tasks were renamed:
- `Verify and Repair Data Consistency` → `Repair - Data Repair Plan`.
- `Execute Plan Data Repair` → `Repair - Execute Data Repair Plan`.

These two tasks replace the older `Reconcile Component Database From Blob Store` task for documented recovery scenarios. They compare database rows, blob metadata, and binaries to plan and execute repairs.

**Do not run data repair as a routine scheduled task.** It is a data recovery operation. Use it when recovery/restore or confirmed inconsistency occurs, following runbooks and Sonatype Support guidance. Before executing a plan, review scope, back up current state, and understand the impact.

### 10.3. Restore drill results

Record backup IDs/timestamps, database backend and Nexus version, restored node ID, restored blob store, startup results, repository/component counts, sample download checksums, repair plan/results if used, total restore time, actual RPO/RTO, findings, and owner.

If a restore drill fails, backups cannot be considered valid. Open an incident/engineering task to fix the backup pipeline before declaring DR readiness.

## 11. Maintenance Windows and Runbooks

Maintenance windows require scope, owner, approver, schedule, start conditions, and stop conditions. Separate cleanup/compact from backups, migrations, and repairs if they contend on the same storage/database.

### 11.1. Before maintenance

- Identify Nexus version, edition, database, blob store, and nodes.
- Check Running/Waiting/Disabled tasks.
- Confirm no conflicting migration/repair tasks exist.
- Check database, blob store, and log filesystem capacities.
- Verify the latest backup and restore test status.
- Preview cleanup policies if data will be deleted.
- Read version advisories/known issues.
- Notify consumers if read-only/maintenance impact is expected.
- Prepare dashboard/log views and escalation contacts.

### 11.2. During maintenance

- Monitor task status and runtime.
- Monitor `nexus.log`, task logs, and `request.log`.
- Watch CPU, heap, DB connections, I/O, and network.
- Do not start an overlapping task on the same scope while the previous run is still Running.
- Halt downstream tasks if prerequisites fail.
- Log operator timestamps and actions.
- If signs of missing blobs/database inconsistency appear, stop cleanup/compact and preserve evidence.

### 11.3. After maintenance

- Verify task results/logs.
- Verify blob counts/used size/free space.
- Verify repository health and sample artifact downloads.
- Verify request error rates/latency returned to baseline.
- Verify task schedules/next runs remain accurate.
- Confirm a backup if maintenance modified storage/database state.
- Update records and address any remaining alerts.

### 11.4. Go/no-go matrix

| Condition | Go | No-go |
|---|---|---|
| Backup | Suitable, verified backup exists | Backup overdue/unreadable |
| Storage | Adequate free space and healthy backend | Storage nearly full or provider errors |
| Tasks | No conflicting tasks | Migration/repair/backup running on same scope |
| Cleanup scope | Preview approved by owner | Wrong repository or RC/release holds selected |
| Service | Errors/latency within thresholds | Ongoing consumer-impacting incident |
| Restore readiness | Clear runbook/owner/escalation | No recovery plan |
| Advisory | Known issues checked | Instance impacted by unresolved bug |

## 12. Troubleshooting

| Symptom | Possibility | Action |
|---|---|---|
| Task not running on schedule | Disabled, wrong cron, prior run still active, or scheduler issue | Check status, schedule, next run, and `nexus.log` |
| Task Completed but no log | Log rotated/expired or task logs only to `nexus.log` | Check `$data-dir/log/tasks` and `nexus.log` |
| DB backup green yet restore fails | Blob backup out of sync/missing files/missing node ID | Check backup matrix and timestamp alignment |
| H2 backup slows publish pipelines | Database writes temporarily suspended during backup | Schedule off-hours and monitor request latency |
| Metrics API returns 401/403 | Wrong credentials/permissions | Use a service identity with `nexus:metrics:read` |
| Metrics API 404 after upgrade | Using legacy endpoint | Check version; 3.81+ uses `/service/rest/metrics/data` |
| Dashboard missing metrics | JSON schema/collector parser changed or scrape failing | Check raw payload and version-specific API |
| `request.log` shows rising 5xx | Nexus, DB, blob store, or upstream dependency error | Correlate timestamps with `nexus.log` and infra metrics |
| Compact task runs slowly | High blob count, slow I/O, provider throttling, or conflict | Check progress/logs/storage metrics, avoid overlapping runs |
| Large gap between backup and blob size | DB/blob backups taken at different times or incomplete copy | Verify consistency and run restore drill |
| Restore has missing blobs | DB and blob store states out of sync | Stop cleanup, preserve backups, use Repair plan per runbook |
| Log filesystem full | Prolonged debug, collector stalled, misconfigured rotation | Lower log levels, fix retention, expand disk |
| Individual HA node reports errors | Logs uncentralized or single node network/storage issue | Collect per-node logs and compare node metric labels |

### 12.1. Metrics scrape failure

- Confirm endpoint matches version.
- Check DNS/TLS/network.
- Check authentication and privileges.
- Save redacted response status/body.
- Check scrape rate/frequency is not excessive.
- Do not escalate the service identity to admin as a workaround.

### 12.2. Backup looks successful but lacks data

Check whether the database backup, blob store backup, and node ID were captured at aligned times. Database backups do not include blob content. H2 backup tasks do not replace blob backups. If object storage uses replication, verify both bucket versioning and destination policies. Run a restore drill on a copy.

## 13. Lab: Building Dashboards and Maintenance Runbooks

### Prerequisites

- Staging or lab Nexus instance.
- Permissions to view Tasks, Logs, Blob Stores, and Metrics API.
- Least-privilege monitoring service identity.
- Log collector/metrics system or spreadsheet for tracking.
- Dedicated backup target and restore test environment if available.

### Step 1 — Inventory tasks

List cleanup, unused asset blob, compact, backup, and Docker tasks. Record type, scope, enabled state, schedule, next run, last run, last result, and owner.

### Step 2 — Collect logs

Collect a window covering `nexus.log`, `request.log`, task-specific logs, and `audit.log` if change investigation is needed. Mark a specific task run and correlate its timestamps with request latency/errors. Identify log rotation/retention.

### Step 3 — Collect Metrics API

Select the endpoint for your Nexus version. Use the monitoring identity, verify privileges, and save a sanitized sample payload. Record metric names/types/values and schema/version.

### Step 4 — Design dashboards

Create panels for:
- Service availability/request health.
- Request rate/status/latency/bytes.
- Task schedule/status/runtime.
- Blob store capacity and growth.
- Backup freshness/consistency/restore drills.
- Maintenance events and incidents.

### Step 5 — Build alerts

Create one task-overdue alert and one backup-overdue alert in the monitoring/lab environment. Verify alerts include owner, runbook, and scope. Avoid sending test notifications to production channels.

### Step 6 — Backup/restore drill

In an isolated environment, back up DB + blobs + node ID per backend. Restore the copy, verify startup, and download artifacts. Record actual RPO/RTO and discrepancies.

### Step 7 — Maintenance rehearsal

Simulate a maintenance window: preview cleanup, verify backups, run an appropriate lab task, monitor logs/metrics, verify sample downloads, and document results. Never use repair tasks to create synthetic errors in production.

### Report Template

| Field | Value |
|---|---|
| Nexus version/edition | |
| Database backend | |
| Blob store types | |
| Node(s) | |
| Task inventory reviewed | |
| Metrics endpoint | |
| Monitoring identity privilege | |
| Log collection scope | |
| Last successful DB backup | |
| Last successful blob backup | |
| Backup timestamp delta | |
| Node ID backup verified | |
| Restore drill result | |
| Actual RPO/RTO | |
| Alert tests | |
| Maintenance window | |
| Findings / owner | |

Never record credentials/tokens in reports or dashboards.

## 14. Operational Observability Checklist

### Tasks and logs
- [ ] Every critical cleanup/compact/backup task has an owner.
- [ ] Schedule, next run, last run, and last result are monitored.
- [ ] Task runtimes are compared against baselines.
- [ ] Task logs are collected before retention expires.
- [ ] `nexus.log` and `request.log` are centralized.
- [ ] Audit logging remains at the right level to record audit events.
- [ ] HA logs are collected from every node.

### Metrics and storage
- [ ] Metrics endpoint matches the Nexus version.
- [ ] Monitoring identity has `nexus:metrics:read`, not admin.
- [ ] Dashboards include request errors/latency/throughput.
- [ ] Blob count, used size, available space, and quotas are tracked.
- [ ] Filesystem/object storage provider metrics are linked.
- [ ] Alerts include runbooks, owners, and baseline-driven thresholds.

### Backups and maintenance
- [ ] Database and blob store backups are scheduled close together.
- [ ] Node ID and required configurations are protected.
- [ ] H2/PostgreSQL use backend-appropriate backup procedures.
- [ ] Backup freshness meets RPO.
- [ ] Restore drills are executed and RTO is measured.
- [ ] Compact is never run concurrently with conflicting migration/repair tasks.
- [ ] Repair tasks are run only under recovery procedures.
- [ ] Maintenance includes go/no-go checks, change records, and post-checks.

## 15. Self-Check Questions

**Question 1.** Which fields in the Tasks table help detect overdue tasks?

*Hint:* Status, Schedule, Next run, Last run, and Last result.

**Question 2.** How does `request.log` differ from task-specific logs?

*Hint:* `request.log` records inbound HTTP requests, clients, statuses, bytes, and response times; task logs record the execution output of a specific maintenance run.

**Question 3.** Which Metrics API path and privilege do Nexus 3.81 and later use?

*Hint:* `/service/rest/metrics/data` and the `nexus:metrics:read` privilege.

**Question 4.** Why is backing up only the database without backing up the blob store insufficient?

*Hint:* The database contains references to binaries in the blob store; restoring the DB without blobs leaves references pointing to missing content.

**Question 5.** Why should database and blob store backups be taken close to the same time?

*Hint:* To minimize state divergence between metadata and repository content during a restore.

**Question 6.** How can the H2 Backup task impact publishing pipelines?

*Hint:* Database write access is temporarily suspended while the task runs; schedule it outside peak hours.

**Question 7.** Starting in Nexus 3.84, which Repair tasks replace `Reconcile Component Database From Blob Store`?

*Hint:* `Repair - Data Repair Plan` and `Repair - Execute Data Repair Plan`.

**Question 8.** Does a completed backup job guarantee the system is DR-ready?

*Hint:* No. You must run restore tests, verify components/blobs, and measure actual RPO/RTO.

### Final Takeaways

Observing Nexus maintenance requires connecting **task states, task logs, request health, storage metrics, and backup evidence**. Monitor schedules/last results for cleanup, compact, and backups; use `nexus.log`, `request.log`, and task-specific logs to find root causes; scrape the Metrics API per version with least privilege. Protect the database, blob stores, node ID, and configuration close together in time; backups are reliable only once a restore drill succeeds. Maintenance requires previews, go/no-go checks, avoiding conflicting tasks, and verifying retained artifacts upon completion.

## 16. References

1. [Sonatype – Tasks](https://help.sonatype.com/en/tasks.html): Task status, schedule, next run, last result, task logs, retention, and task types.
2. [Sonatype – Logging](https://help.sonatype.com/en/logging.html): `nexus.log`, `request.log`, `audit.log`, Log Viewer, and logging levels.
3. [Sonatype – Nexus Repository Telemetry](https://help.sonatype.com/en/nexus-repository-telemetry.html): Metrics API endpoints by version, `nexus:metrics:read` permission, and metrics payload.
4. [Sonatype – Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): database, blob store, node ID, application/data directories, and backup consistency.
5. [Sonatype – Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): PostgreSQL/H2 backup, restore, and disaster recovery.
6. [Sonatype – Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): H2 backup task, offline backup, and write suspension.
7. [Sonatype – Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): task rename in 3.84 and restoring consistency between database/blobs.
8. [Sonatype – Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failure, recovery, and HA monitoring.
9. [Sonatype – Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): RPO, RTO, same-site recovery, and restore testing.
