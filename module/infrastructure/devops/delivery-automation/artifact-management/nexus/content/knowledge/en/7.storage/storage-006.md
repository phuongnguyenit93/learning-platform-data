# Setting Storage Monitoring Thresholds and Alerts

> **Chapter:** Storage  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Context:** Sonatype Nexus Repository stores and distributes Maven, npm, and Docker artifacts across build, release, and deployment pipelines. Capacity thresholds must reflect not only artifact disks, but also databases, temporary data, logs, external blob stores, and growth rates driven by CI/CD schedules.

## 1. Lesson Objectives

After completing this lesson, learners will be able to:

1. Map every storage location Nexus uses and identify the **actual resource units that can fill up**.
2. Distinguish **used space**, **writable available space**, **inodes**, **logical blob store size**, **quotas**, and **storage cost**.
3. Design at least three alerting tiers: **absolute floor**, **percentage threshold**, and **time-to-limit forecast**.
4. Build manual checks and alert examples using monitoring systems such as Prometheus/Alertmanager, Kubernetes, or equivalents.
5. Build a warning/critical alert runbook executing cleanup and compaction in the proper order while preserving release and rollback artifacts.
6. Test alerts, recipients, escalation paths, and recovery without waiting for a real disk-full outage.

> **Principle:** Alert early enough to leave time to act. If alerts only fire at 99% used, there may not be enough time left to run cleanup, take snapshots, expand volumes, or recover the service.

## 2. Why Does Nexus Need Proactive Storage Monitoring?

In a Nexus Repository serving multiple pipelines, storage can grow from very different sources:

- Maven hosted holds `.jar`, `.pom`, and metadata for internal products; older releases may be retained for rollbacks.
- Maven/npm proxies cache dependencies pulled by builds from upstream; caches expand as projects upgrade versions or add tools.
- Docker hosted/proxy holds manifests, layers, and image tags; multiple tags do not equal single isolated files.
- Databases or metadata stores grow with components/assets, tasks, configurations, and operational history.
- Log files, GC logs, JVM heap dumps on crash, incomplete uploads, temporary data, and local backups also consume storage.
- Filesystem snapshots or object storage retention policies can retain bytes even after Nexus marks items deleted.

**Consequences of full storage** include failed uploads/publishes, metadata read/write failures, stalled cleanup tasks, degraded performance, or startup failure. Sonatype's system requirements state that Nexus must have **at least 4 GB of available disk space**; below that level, the database may switch to read-only mode. The 4 GB floor is a **version-dependent minimum to verify**, not a safe operating threshold for an instance holding hundreds of gigabytes or terabytes of artifacts.

### Example CI/CD Impact

Suppose a dev team has permission to push images to `docker-hosted`. Builds and tests succeed, yet during `docker push` Nexus runs out of blob store space. CI fails the upload; releases stall and other pipelines begin failing similarly. Had a warning alert fired days earlier, operations could have expanded storage or enforced retention cleanly inside a maintenance window.

## 3. Know Exactly What Can Fill Up

A threshold on `/` (the root filesystem) of a VM can completely miss `/srv/nexus-blobs` mounted on a separate volume. On Kubernetes, free space on a node does not mean the Nexus PVC has space left. For object storage blob stores, logical capacity, quotas, object counts, or budget caps live outside the pod filesystem altogether.

| Storage Layer | Example Location | Metrics to Monitor | Risk If Ignored |
| --- | --- | --- | --- |
| **Data directory** | `$NEXUS_DATA`, `/nexus-data` | Available bytes, used %, inodes, growth rate, I/O | Database/metadata/logs cannot write |
| **File blob store** | `/nexus-data/blobs` or separate volume | Real filesystem available bytes, inodes, Nexus-reported blob size, store status | Builds cannot publish/download artifacts |
| **Embedded database** | Local data inside data dir depending on version | Free disk, write latency, DB errors, file growth | Metadata writes fail, read-only mode |
| **External database** | Self-managed or managed PostgreSQL | Free storage/quota, DB/WAL growth, IOPS, connection health | Nexus cannot update metadata |
| **External object blob store** | Supported bucket or object storage service | Bytes used, object count, quota/cost, request errors, lifecycle state | Budget overruns or object API errors |
| **Logs/tmp/heap dumps** | `$NEXUS_DATA/log`, JVM temp dir | Free bytes, log growth, dump size, inodes | Logs/dumps fill shared filesystem |
| **Backup/snapshot filesystem** | Dedicated backup volume or bucket | Backup capacity, retention, snapshot age, job success/failure | Insufficient copies or impact on live data |
| **Container/host/Kubernetes** | Docker volume, PVC/PV, node ephemeral storage | PVC usable bytes, volume expansion, node ephemeral storage | Pod eviction, OOM/I/O errors, or read-only mounts |

### 3.1. Distinguish Repository from Blob Store

A **repository** is the logical endpoint where Maven/npm/Docker clients publish or download; a **blob store** holds the binary data and related files at the storage layer. Multiple repositories can share **one blob store**, and multiple blob stores can reside on **one filesystem**.

Therefore:

- Never sum `Available Space` across two blob stores sharing a single disk to estimate total remaining capacity.
- Never alert only by repository name; know the **shared backend** behind hosted/proxy repos and where exhaustion can happen.
- A group repository is an endpoint combining same-format members; it does not imply an extra physical copy of every artifact.
- File blob stores and object blob stores use different metrics/costs; never assume pod `df` shows remaining bucket capacity.

### 3.2. Verify Paths and Permissions

Before setting alerts, confirm the process's exact data directory and configured blob store paths in Nexus. Check **Settings → Repositories → Blob Stores** in the Classic UI, or the equivalent path in your running version. Document which blob store maps to which filesystem/PVC, where the database lives, and whether external backends exist.

Sample inventory diagram:

```mermaid
flowchart TB
    CI["CI/CD: Maven, npm, Docker"] --> NX["Nexus Repository"]
    NX --> HOST["Hosted repositories"]
    NX --> PROXY["Proxy repositories"]
    HOST --> STORE_A["Blob store A: PVC /nexus-data"]
    PROXY --> STORE_A
    NX --> DB["Metadata/database: volume or external DB"]
    NX --> LOG["Logs, tmp, heap dumps"]
    NX --> STORE_B["Blob store B: object storage per edition"]
    MON["Metrics, logs, quotas, alerts"] --> STORE_A
    MON --> DB
    MON --> LOG
    MON --> STORE_B
```

This is an example model, not a claim that every Nexus deployment uses object storage or an external database.

## 4. Choosing the Right Metrics and Units

### 4.1. Usable Free Capacity

For filesystems, common metrics include:

- **Total / size (GiB or bytes):** total filesystem capacity.
- **Available (GiB or bytes):** capacity still writable by unprivileged processes—may be lower than `free` due to reserved blocks or quotas.
- **Used percentage (%):** percentage consumed, calculated consistently by your monitoring system; document the formula.
- **Inodes free (%):** number of new files that can still be created; inodes can exhaust before bytes.
- **Growth rate (GiB/day):** rate of change in usable/used space over time.
- **Days to safety limit (days):** projected days until hitting the action threshold including safety reserve.

An appropriate formula using filesystem exporter metrics:

\[
\text{AvailablePct}=100\times\frac{\text{AvailableBytes}}{\text{SizeBytes}}
\]

\[
\text{UsedOrUnavailablePct}=100-\text{AvailablePct}
\]

The second metric **includes space unavailable to unprivileged processes**, which may differ from `Used%` in some tools. Prefer alerting on **available bytes** when concerned about Nexus losing write capability, since that is the actual resource the process needs.

**Units:** 1 GiB = \(2^{30}\) bytes; 1 GB = \(10^9\) bytes. Sonatype's soft quota input uses MB; check displayed units when converting to avoid misconfigured thresholds.

### 4.2. Inodes and Object Counts

File blob stores can hold huge numbers of small files, metadata, and directory entries. If the filesystem runs out of inodes, uploads can fail even when tens of gigabytes appear free. Alert on `inodes_free / inodes_total` wherever the backend/OS exposes it.

For S3/object storage, there is no direct equivalent to inodes or `df -h`. Track object counts, bytes, error rates, costs, service quotas, and backend health from both the provider and Nexus.

### 4.3. Nexus Soft Quotas Differ from Physical Limits

**Soft quota** in blob store settings can be configured as:

- **Space Used:** warns when used bytes exceed the threshold.
- **Space Remaining:** warns when remaining space falls below the threshold.

Per Sonatype documentation, soft quota violations are logged as warnings, shown in Blob Stores status, and exposed via supported APIs. **Soft quota does not block reads or writes.** Therefore, pair it with host/PVC/provider alerts and an incident intake workflow rather than treating soft quota as a hard cap.

Also, UI status/usage values do not necessarily update in real time: displayed metrics can be approximate or updated on version-specific schedules. If connectivity drops after startup, a green UI icon alone is insufficient; monitor real errors and backend metrics.

## 5. Designing Warning, Critical, and Absolute Thresholds

No single percentage fits every Nexus instance. A 100 GiB volume and a 100 TiB volume should not share the same response solely at `80%`; daily growth and storage provisioning lead times can differ dramatically.

The table below gives a **starting baseline for learning environments or new systems without historical baselines**; tune after observing workloads and checking version docs:

| Monitored Condition | Warning / Planned Action | Critical / Priority Response | Notes |
| --- | --- | --- | --- |
| Filesystem/PVC **writable space left** | ≤ **20%** | ≤ **10%** | Also evaluate **absolute GiB**, not % alone |
| Filesystem/PVC **free inodes** | ≤ **15%** | ≤ **5%** | Apply where inode metrics exist |
| Forecast time to **safety reserve** | ≤ **14 days** | ≤ **7 days** | Requires reliable growth data |
| Absolute free space | Below **operational reserve** set by team | Below version-supported floor or emergency task buffer | Sonatype notes a 4 GB floor; do not use 4 GB as your sole warning |
| Blob store soft quota | Approaching/breaching approved quota | Growing rapidly, or backend write failures | Soft quota itself only warns |
| Disk/volume or backend **unreachable** | Alert immediately on confirmed repeat | Writes/uploads failing or DB read-only | Availability alerts must be independent of % alerts |
| Abnormal growth rate | Exceeds baseline during release windows | Will breach threshold before ops intervention | Catches bulk rebuilds / Docker image bursts |

### 5.1. Combining Two Thresholds: % and GiB

Examples:

- A small volume has 8 GiB left at 12% free: must still alert urgently if the required reserve is 15 GiB.
- A large volume has 500 GiB left at 8% free: percentage is critical, yet 500 GiB may last many days; investigate growth rate and expansion limits.
- Metadata/DB files on a separate disk have 6 GiB free: far riskier than the blob volume's free space even if the repository UI still opens normally.

Set **percentage**, **absolute reserve**, and **write-failure** alerts for each critical resource. For local databases, always verify the minimum disk floor required by Sonatype for your running version.

### 5.2. Accounting for Real Action Lead Time

A warning must fire ahead of total lead time:

\[
T_{\text{action}}=T_{\text{detect}}+T_{\text{analyze}}+T_{\text{approve}}+T_{\text{expand/clean}}+T_{\text{buffer}}
\]

For instance, if production needs 2 days for storage expansion approval, 1 day to provision, and 2 days of incident buffer, a 3-day forecast warning is **too late**; targeting 14 days gives ample runway to kick off the process.

### 5.3. Preventing Alert Flap

Do not alert every second as usage oscillates around 20%:

- Use a sustained condition of **10–15 minutes** for normal warnings.
- Use shorter windows for critical alerts where backend reliability demands it.
- Use hysteresis in policy: after warning at free ≤20%, only clear once free stabilizes, e.g., >23%.
- Deduplicate/inhibit when one filesystem breaches both warning and critical: route the highest severity and group by resource to avoid spam.
- If metrics stop updating, trigger a separate **no data/exporter down** alert; never assume "no metric = storage is fine."

## 6. Capacity Forecasting Instead of Watching Percentages Alone

### 6.1. Time-Remaining Formula

Let:

- \(C\): total usable volume capacity.
- \(U\): current usage.
- \(F=C-U\): remaining writable capacity; if reserved blocks or quotas apply, use measured `AvailableBytes` directly as \(F\).
- \(R\): policy-mandated safety reserve.
- \(G\): daily usage growth rate (GiB/day), computed over noise-filtered data.

If \(G>0\):

\[
T_{\text{to reserve}}=\frac{\max(F-R,0)}{G}
\]

If \(G\le0\), **do not divide** and do not conclude "it will never fill"; watch for release-driven bursts and other quota limits.

### 6.2. Calculation Example

Suppose a blob filesystem has 1,000 GiB usable capacity. At the start of the week, 600 GiB was used; 7 days later, 660 GiB is used, leaving 340 GiB. Operations requires keeping a 150 GiB reserve.

Average growth rate:

\[
G=(660-600)/7\approx8.57\;\text{GiB/day}
\]

Time until hitting the reserve:

\[
T=(340-150)/8.57\approx22.2\;\text{days}
\]

At this rate, the **14-day** warning forecast has not tripped. Yet if the next release week jumps to **30 GiB/day**:

\[
T=(340-150)/30\approx6.3\;\text{days}
\]

Even at only 66% used, a **critical alert at ≤7 days forecast** proves its worth. Relying solely on "used ≥90%" would detect the risk too late.

### 6.3. Choosing Windows Matching Your Workload

- **24-hour window:** sensitive to bursts; great for catching major releases, but prone to false triggers from cleanups or backups.
- **7-day window:** captures weekly cadences and periodic CI jobs.
- **30-day window:** shows long-term trends for procurement and budget planning.

Display at least two windows alongside major deploy or cleanup markers to interpret graphs accurately. If a recent cleanup dropped usage sharply, naive linear extrapolation can look overly optimistic; inspect pre-cleanup ingestion rates and upcoming release calendars.

### 6.4. Accounting for Replicas and Snapshots

If storage enables snapshots/backups on the same volume or object versioning, actual usable space depends on snapshot overhead and provider policies. Removing an artifact from the Nexus UI may not immediately lower backend bytes. Forecast charts should track **available space on the layer that can actually fill**, while separately tracking soft-deleted blobs, backup footprints, and reclamation tasks.

## 7. Observing on Linux/VMs

### 7.1. Quick Path and Capacity Checks

These read-only commands assume a Nexus volume at `/srv/nexus-data`. Substitute your actual paths.

```bash
# Check mount point, total, and available capacity.
df -h /srv/nexus-data

# Check inodes on the same filesystem.
df -i /srv/nexus-data

# Confirm the actual filesystem backing the path.
findmnt -T /srv/nexus-data

# Read-only inspection of data/log paths; do not delete.
ls -ld /srv/nexus-data /srv/nexus-data/log
```

For Docker setups, inspect the real volume path via `docker inspect` before running `df` on the host. If file blob stores reside outside the data directory, measure **every real mount**.

`du -sh` helps estimate folder sizes, yet scanning millions of files creates heavy I/O; never run recursive `du` loops continuously for production metrics. OS/exporter filesystem metrics are normally much more efficient.

### 7.2. Checking from Inside Nexus

In Blob Stores administration:

1. Record every blob store name and which repositories use it.
2. Record **type**, **path**, **used size**, **available space**, and **soft quota** if shown by your UI/version.
3. Confirm whether blob stores share a device or sit on separate devices, blob store groups, or cloud backends.
4. Watch soft quota warnings and I/O errors in logs alongside OS metrics.
5. Record timestamps; do not assume the UI reflects every runtime fault instantaneously.

Nexus may expose different metrics/APIs across versions and editions; check current documentation before writing custom exporters so you don't hardcode nonexistent endpoints.

## 8. Monitoring in Docker and Kubernetes

### 8.1. Docker Named Volumes or Bind Mounts

If the container runs with `--mount source=nexus-data,target=/nexus-data`, data lives in a host Docker volume. To inspect the source:

```bash
# Read actual container mounts without dumping env vars/secrets.
docker inspect nexus \
  --format '{{range .Mounts}}{{println .Source " -> " .Destination}}{{end}}'

# Read capacity and inodes inside the container if df is available in the image.
docker exec nexus sh -c 'df -h /nexus-data; df -i /nexus-data'
```

Also monitor the host filesystem storing Docker volumes. A volume can sit on a dedicated device; inspect volume metadata and mountpoints. Do not assume the container overlay filesystem is where blob data lives.

### 8.2. Kubernetes PVCs

When Nexus runs in a Pod, kubelet metrics (if supported by your CSI driver/kubelet/exporter) expose:

- `kubelet_volume_stats_capacity_bytes`: total PVC capacity.
- `kubelet_volume_stats_available_bytes`: writable space remaining.
- `kubelet_volume_stats_used_bytes`: bytes used.
- `kubelet_volume_stats_inodes_free` / `kubelet_volume_stats_inodes`: inodes if provided by backend.

These metrics are not always present: some CSI drivers or object storage plugins omit them, or kubelet scraping may be disabled. Where missing, use backend exporters, cloud provider metrics, or equivalents. Also track `PersistentVolumeClaim` status, node ephemeral storage, and events like `FailedMount` or `Evicted`.

Basic inspection commands:

```bash
kubectl -n artifacts get pvc
kubectl -n artifacts describe pod nexus-0
kubectl -n artifacts logs nexus-0 --tail=100
```

`artifacts` and `nexus-0` are placeholders. A `Bound` PVC does not guarantee free space; a healthy node does not prove a blob bucket is within quota.

## 9. Alert Examples with Prometheus and Alertmanager

These examples assume **node_exporter** is deployed on Linux and Prometheus scrapes Nexus filesystem metrics. `/srv/nexus-data` is illustrative; with multiple hosts or filesystems, add `instance`/`job`/label filters appropriately.

### 9.1. Available Space Percentage Query

```promql
100 * (
  node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
  /
  node_filesystem_size_bytes{mountpoint="/srv/nexus-data"}
)
```

This returns **% available**; `20` means 20% left, i.e., 80% unavailable to the process. Avoid naming a dashboard panel `used_percent` if the query actually computes available percentage.

### 9.2. Example Recording/Alert Rules

```yaml
groups:
  - name: nexus-storage
    rules:
      - alert: NexusStorageLowWarning
        expr: |
          100 * (
            node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
            /
            node_filesystem_size_bytes{mountpoint="/srv/nexus-data"}
          ) <= 20
        for: 15m
        labels:
          severity: warning
          service: nexus
        annotations:
          summary: "Nexus data volume below 20% available"
          description: "Check free space and growth rate on the Nexus volume."

      - alert: NexusStorageLowCritical
        expr: |
          100 * (
            node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
            /
            node_filesystem_size_bytes{mountpoint="/srv/nexus-data"}
          ) <= 10
        for: 5m
        labels:
          severity: critical
          service: nexus
        annotations:
          summary: "Nexus data volume below 10% available"
          description: "Trigger storage expansion or write-reduction runbook."

      - alert: NexusStorageBelowAbsoluteFloor
        expr: |
          node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
          < 4 * 1024 * 1024 * 1024
        for: 2m
        labels:
          severity: critical
          service: nexus
        annotations:
          summary: "Nexus data volume below 4 GiB available"
          description: "Review version minimum disk requirements and check for read-only DB."

      - alert: NexusStorageInodesLow
        expr: |
          100 * (
            node_filesystem_files_free{mountpoint="/srv/nexus-data"}
            /
            node_filesystem_files{mountpoint="/srv/nexus-data"}
          ) <= 15
        for: 15m
        labels:
          severity: warning
          service: nexus
        annotations:
          summary: "Nexus data volume low on inodes"
          description: "Check remaining inodes and file creation rate."
```

These are **minimal alert templates**; adapt them to real filesystems, data volume, node_exporter versions, metric labels, and organizational alerting workflows. The 4 GiB absolute threshold only illustrates **the system requirements floor**, not a safe operating plan; add a higher practical safety reserve alert.

In Alertmanager, configure severity-based routing, grouping by `instance`/`mountpoint` or resource label, deduplication, and escalation to the right on-call team. The rules above omit routes/receivers; writing rules alone **will not dispatch notifications**.

### 9.3. Near-Full Forecast Alert

Prometheus offers `predict_linear` for linear-regression forecasting of time series. Example forecasting available bytes 7 days ahead from the past 7 days:

```promql
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}[7d],
  7 * 24 * 3600
) < 0
```

This alerts if linear regression predicts available space drops below 0 within 7 days. **It differs from forecasting to the safety reserve** in Section 6. To forecast to a 150 GiB reserve, replace `0` with `150 * 1024 * 1024 * 1024`, calibrated per volume.

Only enable forecasts when Prometheus holds a full 7 days of clean history without counter resets or mount changes. Account for large cleanups, volume expansions, Docker tag churn, and peak hours; treat forecasts as a **decision signal**, not a deterministic prediction.

### 9.4. PVC Alert Rule

Where kubelet publishes PVC metrics and `namespace`/`persistentvolumeclaim` labels match your environment:

```promql
100 * (
  kubelet_volume_stats_available_bytes{
    namespace="artifacts",
    persistentvolumeclaim="nexus-data"
  }
  /
  kubelet_volume_stats_capacity_bytes{
    namespace="artifacts",
    persistentvolumeclaim="nexus-data"
  }
) < 20
```

Add `for` clauses and routing similarly to node-exporter in a `PrometheusRule` (if using Prometheus Operator). After expanding a PVC, the new capacity metric only reflects the change once both storage backend and filesystem resize complete. Do not treat a resized PVC spec as successful until `available` actually rises.

## 10. Coordinating Nexus Alerts with External Monitoring

Reliable monitoring combines **two independent signal sources**:

1. **Nexus-level:** soft quota violations, blob store health, publish/download errors, cleanup/compaction tasks, and read/write or disk warnings in logs.
2. **Storage/backend-level:** free filesystem space, inodes, PVCs, database free space/quotas, cloud object storage errors, volume I/O, and host/container metrics.

Both complement one another. If Nexus freezes due to a full disk, the Nexus API itself may stop responding, blinding API-only alerts. Conversely, a host with plenty of disk will not reveal S3 blob store write rejections caused by permissions/quotas via `df`.

### 10.1. Setting Practical Soft Quotas

Suppose `docker-internal` currently uses 600 GiB on storage provisioned for 900 GiB. Workflow to set a soft quota:

1. Confirm backend, actual usage, and available capacity.
2. Pick a warning threshold matching growth and reserve plans, e.g., **Space Used = 720 GiB** to initiate action.
3. When entering it in the UI, convert carefully to **MB** as required by the form/version; document the unit used.
4. Verify `WARN` logs, status indicators, and alert APIs work, while pairing with filesystem/PVC free-byte alerts.
5. Update quotas whenever expanding storage; avoid stale quotas firing false alarms or creating a false sense of security.

Soft quota only detects crossing the configured number; it is **not a hard cap** and does not ensure it tracks free space on a shared disk.

### 10.2. Alert on Missing Metrics Too

If the Nexus pod or `node_exporter` disconnects, Grafana may simply show blank gaps. Complete monitoring distinguishes:

- **Volume genuinely has plenty of space**.
- **Storage reports full**.
- **Telemetry is missing**.
- **Storage backend is unreachable**.

Use `up == 0` alerts on exporters, missing-series alerts, or direct storage checks where appropriate. Assign clear owners across infrastructure and Nexus teams so alerts are never dropped.

## 11. Cleanup, Compaction, and Space Reclamation

When an alert fires, a safe response depends on distinguishing **logical deletion** from **reclaiming bytes**. In Nexus, cleanup policies typically select eligible components; tasks then mark unused items. Physical disk space may only drop after **`Admin - Compact blob store`** or backend lifecycle/garbage collection runs.

```mermaid
flowchart LR
    POL["Cleanup policy: select components"] --> TASK["Cleanup task"]
    TASK --> SOFT["Mark deleted / soft delete"]
    SOFT --> COMPACT["Compact blob store or supported backend mechanism"]
    COMPACT --> FREE["Reclaim physical space"]
    FREE --> METRIC["Observe actual available bytes"]
```

### 11.1. Prioritize Protecting Releases

| Data | Recommended Strategy | Risk If Cleaned Incorrectly |
| --- | --- | --- |
| Hosted Maven/npm releases | Retain per release, audit, and rollback policy | Loss of actively deployed versions |
| Hosted snapshots | Shorter retention by version count/age | Loss of reproducible dev builds |
| Production Docker images | Protect deployed and rollback digests/manifests/layers | Rollbacks fail even if tags appear present |
| Maven/npm proxy cache | Keep critical dependencies; clean stale cache as needed | Forced upstream re-fetches, outage if upstream fails |
| Docker proxy layers/manifests | Analyze layer/tag/digest links and Docker-specific tasks | Deleting layers/manifests shared by other images |
| Logs and heap dumps | Rotate/retain outside artifact cleanup mechanisms | Loss of diagnostic logs or disk exhaustion |

**Docker specifics:** manifests pulled by **digest** may lack tags. Sonatype specifically warns about Docker unused manifest/image cleanup tasks: take care not to purge content CD still pulls by digest. Before broad cleanup, inventory running images, manifests/digests, and rollback needs.

### 11.2. Never "Quick-Clean" by Deleting Files in the Blob Store

Nexus manages metadata-to-blob mappings and soft-delete state. Deleting files directly under `blobs/` or manually editing the database can leave metadata pointing to missing blobs. Repair/compaction tasks must follow version/edition docs under supported conditions.

If the system is already nearly full:

1. Identify **which resource** is full: root, data, blob store, DB, tmp/logs, PVC, or object backend.
2. Check active policies and scheduled task states; favor expanding storage if feasible.
3. If cleanup is authorized, evaluate impacted artifacts and rollback needs; run only via supported UI/API/tasks.
4. Track soft deletes and when compaction/lifecycle actually frees bytes; never declare success merely because UI components vanished.
5. Verify Maven/npm downloads and Docker pull/push on known artifacts afterward.

Sonatype notes cleanup policies and compaction must be scheduled/configured properly; policy deletion alone does not guarantee immediate disk reclamation. Hard-delete timing also varies across object backends and versions.

## 12. Alert Response Runbooks

### 12.1. Severity: Warning

**Example trigger:** available ≤20% or forecast ≤14 days to safety reserve.

On-call responder:

1. Confirm which **instance/mount/PVC/blob store** triggered, latest metric value, and whether telemetry is fresh.
2. Record used/free GiB, free %, inode %, 1/7/30-day growth rates, and recent changes.
3. Isolate what grew: hosted releases, proxy cache, Docker tags/layers, logs, tmp, database, backups/snapshots.
4. Check CI/CD release calendars, volume expansion plans, and storage procurement lead times.
5. Verify active cleanup/retention policies with artifact owners; schedule remediation before reaching critical.
6. Log findings in the capacity/incident ticket with graphs and next-step owner.

### 12.2. Severity: Critical

**Example trigger:** available ≤10%, forecast ≤7 days, or absolute free space below approved safety reserve.

On-call responder:

1. Verify read/write health of Nexus, database, and blob stores; distinguish capacity alerts from backend reachability failures.
2. Notify Nexus operations, storage/platform, and release teams; communicate CI/CD impact.
3. If the write path is failing, consider **pausing non-essential publish/upload pipelines** via change/incident procedures to relieve pressure while preserving reads/deployments if possible.
4. Prioritize expanding storage or halting clear growth drivers; only run cleanup after verifying retention, rollback artifacts, and backups.
5. Monitor how long compaction/garbage collection takes to free space; avoid stacking heavy I/O tasks simultaneously on overloaded storage.
6. Verify health, Maven/npm/Docker publish/download, and free space afterward; close the incident once alerts recover stably.

### 12.3. If Disk Is Already Full or Nexus Went Read-Only

Never run `rm -rf` on blobs/databases and never edit metadata manually. Focus on identifying the full filesystem/backend, preserving logs/metrics before loss, checking consistent backups, and following Sonatype's emergency out-of-space procedures for the database/blob store in your version. In some cases, capacity must be expanded first before Nexus and recovery tasks can run.

**Note:** Expanding a PVC or disk at the infrastructure layer does not guarantee the inner filesystem has grown; confirm both volume and filesystem resize complete before reopening publish pipelines.

## 13. Symptom-Based Troubleshooting Table

| Symptom | Possible Cause | Priority Check | Safe Action |
| --- | --- | --- | --- |
| Nexus UI works, Maven publish fails | Blob store full, permissions, DB read-only | HTTP/error logs, filesystem, blob state, database | Expand or fix backend, retest publish after verification |
| Large Docker layer push fails | Small blob volume, temp upload growth, reverse proxy size/timeout | Disk + temp, quotas, proxy logs, task status | Separate storage errors from HTTP `413`/`502` before tuning |
| Low disk free yet `Blob Store Used Size` is small | Logs/heap dumps, DB, backups, snapshots, or another mount sharing FS | `df`, permitted dirs, backup/snapshot inventory | Clean per corresponding policy; never delete raw blobs |
| UI blob store shows ample space yet OS is nearly full | Shared disk across stores/components, delayed UI metrics | Backend map, mounts, OS metrics, and timestamps | Alert primarily on physical resource and verify UI |
| `df` shows bytes free yet uploads fail with `No space left` | Exhausted inodes, quotas, or read-only filesystem | `df -i`, quotas, mount status, kernel logs | Resolve inodes/quotas/FS per runbook |
| PVC `Bound` yet uploads fail | PVC full, read-only mount, CSI/backend fault | kubelet stats, pod events, CSI logs | Inspect backend, expand/recover properly |
| Cleanup ran yet free bytes did not rise | Soft-deleted blobs not compacted, object lifecycle retaining data | Task history, backend metrics, storage recovery | Track compact/GC per version |
| External DB short on space | DB/WAL/backup growth, undersized DB plan | DB disk/quotas, transactions/logs, backend events | Expand database with DBA; never delete WAL manually |
| Alert disappears abruptly during Nexus outage | Exporter down, missing metrics, wrong label selector | `up`, scrape errors, pod/host status | Restore observability; never treat silent alerts as healthy |
| Volume expanded yet alert persists | Filesystem not resized, stale metric/label mismatch | `df`, PVC capacity/available, scrape timestamp | Verify resize, update rules/labels and data |
| Object storage cost rises while local disk stays flat | External blobs, versioning, multipart uploads/lifecycle | Provider bytes/object count, billing, lifecycle | Adjust supported backend policies and cost forecast |

## 14. Practical Exercise: Building Alerts

**Lab context:** A self-hosted Nexus running Maven hosted, npm proxy, and Docker hosted sharing a file blob store on `/srv/nexus-data`. Filesystem metrics are exposed via `node_exporter` or an equivalent tool. Never run actions that fill a production disk.

### Part A — Inventory

Fill in a table for your lab environment:

| Resource | Mount/PVC/Backend | Total GiB | Available GiB | Free % | Inode Free % | Owner |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Data/metadata | Fill from actual | ... | ... | ... | ... | ... |
| File blob store | Fill from actual | ... | ... | ... | ... | ... |
| External DB (if any) | Fill from actual | ... | ... | ... | N/A | ... |
| Object blob store (if any) | Fill from provider | ... | ... | ... | N/A | ... |

Note resources **sharing the same filesystem** to avoid double counting and confirm rule labels target the exact resource.

### Part B — Defining Rules

Configure warning free ≤20%, critical free ≤10%, inode warning ≤15%, forecast warning ≤14 days, and critical ≤7 days. Add a **safety reserve GiB** threshold chosen by the responsible team from write-path needs and storage expansion lead time.

Document every rule: metric name, unit, observation window, `for`, recipient group, and expected action. If tooling lacks a metric, record **N/A with an alternate source** rather than assuming 0.

### Part C — Non-Destructive Testing

- **Rule test:** use alert rule unit tests, synthetic data, or temporary threshold overrides in the lab to trigger notifications, then restore real thresholds.
- **Route test:** verify alerts reach the right team on configured channels with dashboard/runbook links and resource IDs.
- **Forecast test:** feed steady growth and abrupt post-cleanup data to check for noisy false positives.
- **No-data test:** simulate losing a metric source in the lab and verify a missing-monitoring alert fires.
- **Recovery test:** once metrics return to safe levels long enough, confirm resolved notifications and ticket updates.

Never test capacity alerts by generating hundreds of gigabytes of dummy artifacts on production. Never delete files directly in the blob store to "test cleanup."

### Part D — Result Report

A complete lab report answers:

1. Which filesystems/PVCs/buckets actually hold Nexus state?
2. Which blob stores share a disk, and is total capacity double-counted anywhere?
3. Did warning and critical alerts reach the right owners and resources, and how quickly?
4. When metrics stop arriving, does a separate alert fire?
5. Under simulated disk exhaustion, which runbook steps take priority to protect release/rollback artifacts?

## 15. Real-World Scenarios

### Scenario 1: 30% Space Left Yet Full in Three Days

Nexus Docker hosted has 30% free space, but CI is rebuilding large images, adding 120 GiB/day. Volume expansion takes 5 days. The percentage warning threshold is 20%.

**Analysis:** Alerting only at 20% is too late. Compute days-to-safety-limit and alert when days ≤ lead time + buffer. On-call prioritizes checking release bursts, image retention, and early storage expansion. Protect production and rollback digests before running cleanup.

### Scenario 2: Two Blob Stores on One Volume

Blob stores `maven-cache` and `docker-images` report 100 GiB and 100 GiB available. The ops team sums them to 200 GiB, sets an alarm at 30 GiB, and assumes a month of runway.

**Analysis:** If both blob stores share one filesystem, 100 GiB is **the free space of the same resource**, not two independent pools. Map underlying backends and alert per filesystem to avoid double counting; add per-blob-store usage metrics for consumption attribution.

### Scenario 3: Cleanup Ran Yet Alert Remains Critical

An admin applies a cleanup policy deleting many old snapshots and Docker tags. Components vanish from the UI, yet `df` rises by only 1 GiB, remaining under 10% free.

**Analysis:** Cleanup may only perform soft deletes. Check task history and blob store compaction/garbage collection per backend, along with remaining referenced Docker manifests/layers and storage provider lifecycle retention. Never delete blob files manually to force free bytes.

### Scenario 4: Metadata Database Switches to Read-Only

The file blob store sits on a 3 TiB volume at 40% used, yet the data directory holding the database sits on a 30 GiB volume with 2 GiB left. Maven builds hit metadata errors, and then Nexus stops accepting writes.

**Analysis:** Dashboards watching only the blob volume missed the database/data filesystem. Maintain dedicated absolute and forecast alerts for every resource, including small volumes. Identify the failing DB, secure backups, expand appropriate storage, and follow Sonatype's out-of-disk runbook.

## 16. Operations Checklist

- [ ] Documented paths for `NEXUS_DATA`, file/object blob stores, internal/external databases, logs/tmp, and backup locations.
- [ ] Every filesystem/PVC/backend has an owner, available-byte monitoring, and timestamped historical metrics.
- [ ] Inode alerts configured for inode-based backends; quota/error alerts configured for object storage and external DBs.
- [ ] Combined **percentage**, **absolute GiB**, and **days-to-reserve** thresholds matched to remediation lead time.
- [ ] No double counting of available space when multiple blob stores share one filesystem.
- [ ] Independent alerts for storage write failures and missing metrics/exporters.
- [ ] Warning/critical alerts routed, deduplicated, and escalated to the right on-call team.
- [ ] Nexus soft quotas configured and verified in logs/APIs, understanding quotas **do not block writes**.
- [ ] Retention policies defined for Maven/npm, snapshots, Docker tags/manifests, and release/rollback builds.
- [ ] Cleanup and compaction/lifecycle run in proper order, verifying **actual reclaimed bytes**.
- [ ] Never directly delete metadata/databases/blobs or run `rm -rf` on data stores when alerted.
- [ ] Tested alerts, routing, resolution, no-data, and runbooks in a lab environment.
- [ ] Have a capacity expansion plan, consistent backups/snapshots, and tested sample artifact restores.

## 17. References

Cross-check official sources for your **actual Nexus Repository version and edition** before changing production settings:

1. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): minimum disk requirements and roles of data/application directories.
2. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html): blob store paths, used/available, status, and soft quotas (Space Used/Space Remaining).
3. [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): file/object blob stores and repository-to-blob-store relationships.
4. [Sonatype — Storage Planning](https://help.sonatype.com/en/storage-planning.html): sizing, per-component overhead, and shared-backend blob stores.
5. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup, soft delete, compaction, and Docker notes.
6. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): cleanup unused blobs, compact, and maintenance tasks.
7. [Sonatype — Keeping Disk Usage Low](https://help.sonatype.com/en/keeping-disk-usage-low.html): handling high storage usage and querying cleanable components.
8. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `predict_linear`; [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
9. [Kubernetes — Metrics for Kubernetes System Components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/): kubelet/PVC metrics depending on driver and monitoring stack.

## 18. Conclusion

Nexus capacity thresholds must be anchored to the **physical resources and backends actually serving data**, not just a single percentage on a repository screen. Monitor filesystems/PVCs, inodes, databases, and object storage individually; combine available %, reserve GiB, and growth forecasts. Route alerts to the right owners with anti-flap hysteresis, backup metric monitoring, and safe runbooks.

In CI/CD pipelines, remaining time to act matters far more than how "percent full" storage looks. Early warnings allow proactive storage expansion, protect approved artifacts, preserve dependency downloads and rollbacks, and prevent emergency incidents driven by uncontrolled deletions.
