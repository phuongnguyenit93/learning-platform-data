# Capacity Planning for Data, Databases, Logs, and Temporary Files

> **Chapter:** Storage  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learning to operate Sonatype Nexus Repository to manage, distribute, and govern artifacts in the build and release pipeline; from hosted/proxy/group repositories, Maven, npm, and Docker registries to access permissions, retention policies, CI/CD integration, backups, and troubleshooting.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish the four storage-consuming data groups when operating Nexus Repository: **blobs/artifacts**, **databases and metadata**, **logs**, and **temporary files**.
2. Estimate capacity requirements from build traffic, artifact sizes, retention periods, proxy caches, and spare headroom.
3. Design sensible partitions, volumes, or storage classes for each data group on Linux, Docker, and Kubernetes.
4. Inspect filesystems, inodes, write permissions, space utilization, growth rates, and causes of disk exhaustion.
5. Apply cleanup, log rotation, temporary file management, backup/restore, and alerting practices without corrupting repository data.

## 1. Why Must Capacity Planning Be Done for Nexus?

Sonatype Nexus Repository sits between systems that **produce artifacts** and components that **consume artifacts**. A pipeline may publish Maven JARs, npm packages, or Docker images to hosted repositories. Simultaneously, proxy repositories cache dependencies fetched from upstream registries, while group repositories expose a unified read endpoint.

This causes storage usage to shift continuously even when user counts stay flat:

- **Hosted** accumulates CI-published versions; older versions may still be needed for rollbacks or audits.
- **Proxy** caches packages and metadata pulled from external sources; caches grow with usage and retention policies.
- **Database/metadata** changes whenever packages are published, downloaded, deleted, or updated.
- **Logs** are generated when Maven/npm/Docker clients connect, system errors occur, or administrative tasks run.
- **Temporary files** can spike suddenly during uploads, package processing, maintenance tasks, or upgrades.

When any essential storage region fills up, Nexus may fail to accept new artifacts, fail to persist metadata, return download/publish errors, or fail to start. Having free space on **one** disk does not prove **all** related storage areas have space.

**Example:** Docker hosted stores many images, nearly filling the blob store. Meanwhile, the disk hosting the database still has plenty of space. Adding capacity to the database will not fix write failures in the blob store; you must identify the specific filesystem holding the failing data.

## 2. Four Storage Groups to Separate Operationally

| Group | What Does It Contain? | Growth Characteristics | What Happens If Full? |
| --- | --- | --- | --- |
| **Artifact / blob store** | Byte content of JARs, POMs, npm tarballs, Docker image layers, assets | Grows with publishes, proxy downloads, retention policies, and content sharing | Uploads fail; some downloads or repository tasks fail |
| **Database / metadata** | Configuration, components, assets, admin data, and product-specific indexes | Grows with version counts, components, operations, and maintenance | Cannot persist state; repository operations fail or service fails to start |
| **Logs** | Application, access, audit, and container/OS logs depending on configuration | Grows with traffic, log levels, repeated errors, and retention | Logging stops; if sharing a filesystem, can impact Nexus data |
| **Temporary / scratch** | Intermediate data for uploads, JVM, OS, or maintenance tasks | Can spike sharply over short windows | Uploads, package processing, upgrades, or maintenance tasks fail |

**Role distinction:** A group repository aggregates read sources of the same format; having a group does not require a permanent physical copy of every member. Actual capacity depends on hosted/proxy repos, blob stores, content storage layout, and Nexus version.

### 2.1. Artifacts and Blob Stores

In Nexus Repository, a **repository** is a logical configuration by format and type (e.g., `maven2-hosted`, `npm-proxy`, `docker-group`); a **blob store** is a binary storage mechanism. Multiple repositories can share one blob store when configured to do so.

The blob area usually accounts for the largest share, especially with Docker images and large build artifacts. However, you cannot estimate accurately simply by summing Docker tag sizes, because images can share layers. Conversely, frequent publishes or many versions can drive rapid blob growth even across only a few projects.

Different architectures, editions, and versions support different blob storage options, such as local filesystems or object storage services. Verify the actual configured blob store; never assume all blob data lives on the same disk.

### 2.2. Databases and Metadata

Nexus tracks relationships among repositories, components, assets, and binary data. Depending on the **Nexus version and supported installation option**, the database may live inside the local data area or on an external database service (such as PostgreSQL).

Two important consequences:

1. An **external database** has its own disk, quotas, backups, and monitoring. Mounting a volume on a Nexus container does not add space to PostgreSQL.
2. A **local database** typically shares the Nexus data area, yet you must still observe the actual space used by its directories/files.

With external PostgreSQL, you must also budget for **WAL (write-ahead log)**, indexes, tables, maintenance operations, and backup/snapshot staging. Do not measure only primary table sizes and conclude the database has plenty of room; WAL or maintenance tasks can also exhaust storage.

**Never manually delete or edit database, index, or metadata files** to free space. These files are interconnected with one another and with the blob store.

### 2.3. Logs

Logs are essential for investigating `401/403` errors, slow Maven/npm downloads, failed Docker pushes, or failing cleanup tasks. Yet leaving `DEBUG` logging enabled long-term or hitting repeated error loops can consume disk rapidly.

Know exactly where logs go:

- Log files written by the application in the data/work directory or configured log folder.
- `stdout/stderr` logs collected by Docker/Kubernetes/container runtimes.
- Logs forwarded to a centralized logging platform (if configured).

**Application logs and runtime logs may sit on different filesystems.** Configuring application log rotation alone does not necessarily bound the space Docker stores for `stdout/stderr`; conversely, capping container logs does not automatically rotate Nexus's internal log files.

### 2.4. Temporary Files

Temporary files can reside where the application/JVM places them (e.g., `java.io.tmpdir`, a `tmp` directory inside the data directory depending on setup) or in the OS/container temporary area. Exact paths **must be verified via configuration and runtime inspection**, since no single path applies across every Nexus release.

Temporary files are intermediate data, yet that does not permit deleting everything in `/tmp` while the application runs. An open file may belong to an active upload or admin task; deleting it can break the operation, and on Linux deleted open files continue holding disk space until the process closes the handle.

## 3. Identifying Where Data Actually Resides

For the common `sonatype/nexus3` container image, **`/nexus-data`** is the persistent data mount point. For direct Linux/VM installs, check the data/work directory configuration of your running version. If databases or blob stores are placed outside that location, document them separately.

Sample inventory table:

| Item | Example Location | How to Verify |
| --- | --- | --- |
| Nexus data/work directory | `/nexus-data` inside container | Inspect image, mounts, runtime configuration |
| File blob store | Configured blob store path; may sit inside data directory | Blob Stores UI/config and mounted filesystems |
| Embedded/local database | Product database area inside data directory | Version docs, runtime config, filesystem |
| External PostgreSQL | Persistent volume or storage managed by PostgreSQL | Connection config and PostgreSQL admin tooling |
| Application logs | Actual Nexus log directory | Log configuration and runtime file listing |
| Container logs | Docker/container runtime/node storage | Log driver/rotation config on host or cluster |
| Temporary/scratch | `java.io.tmpdir`, app/OS temp dir per config | JVM flags, runtime settings, and filesystem |
| Backups/snapshots | Independent backup target | Backup policy, destination, and restore test results |

**Do not equate directories with filesystems.** `/nexus-data/log` and `/nexus-data/blobs` may be two directories on **the same disk**; if logs fill the disk, blobs are impacted too. Only with separate mounts or distinct backends do they get independent capacity and quotas.

### Logical Relationship Diagram

~~~mermaid
flowchart TD
    CI["CI publish / client download"] --> NX["Nexus Repository"]
    NX --> BS["Blob store: artifact content"]
    NX --> DB["Database / metadata"]
    NX --> LG["Application logs"]
    NX --> TMP["Temporary / scratch"]
    BS --> BSV["Filesystem / object storage"]
    DB --> DBV["Local volume or external DB service"]
    LG --> LGV["File volume or log platform"]
    TMP --> TV["Scratch filesystem / ephemeral storage"]
~~~

This diagram is a planning model, not a mandate that the four areas must sit on four separate physical disks. Each layer has distinct requirements for capacity, performance, durability, and recoverability.

## 4. Principles for Organizing Storage by Workload

### 4.1. Prioritize Durability and Consistency for Blobs and Databases

The blob store and database must be protected under a consistent backup policy. Restoring only blobs without metadata, or only the database without matching blobs, can prevent repositories from serving artifacts properly.

Key characteristics to manage:

- **Durability:** losing a container/Pod must not lose essential data; use appropriate volumes/PVCs or external services.
- **I/O performance:** uploads/downloads drive blob read/write load; the database is sensitive to latency, stability, and write completion.
- **Scalability:** capacity can grow with demand without manually editing or deleting internal data.
- **Backup/recovery:** the solution must match the database type, blob store, and Nexus version.
- **Permissions:** the user running Nexus holds required permissions on the data directory; backup admin accounts hold permissions per separate policy.

Never assume the data directory can sit on arbitrary NFS/shared filesystems: verify support for file locking, permissions, latency, and Nexus version. Also never run multiple independent Nexus instances writing to one data directory without a supported HA architecture.

### 4.2. Contain Logs and Scratch to Protect Primary Data Areas

Separating logs/scratch onto distinct filesystems or quotas can limit blast radius during spikes, but only when **paths and mount arrangements are product-supported**. Mounting over an existing populated subdirectory hides the files underneath unless migrated properly.

Measures worth considering:

- Bound log age/size via application log rotation or the logging stack.
- Forward runtime logs to a centralized platform and enforce retention there.
- Place scratch on dedicated capacity if application/JVM configuration supports it.
- On Kubernetes, monitor node and Pod `ephemeral-storage`; `emptyDir` quotas suit **truly ephemeral data** only, never blobs or databases.
- If keeping all data on one volume for operational simplicity, enforce disk alerts and budget space for peak log/scratch bursts.

### 4.3. Segment by Repository Type and Retention Policy

| Workload | Space Growth Trend | Operational Rule |
| --- | --- | --- |
| Maven hosted release | Stable release versions | Retain per support lifecycle and rollback needs; restrict overwrites |
| Maven hosted snapshot | Development builds published frequently by CI | Apply snapshot-specific retention/cleanup |
| npm hosted | Numerous internal package versions | Track active versions and downstream dependencies |
| Docker hosted | Layers, manifests, and tags/digests | Check shared layers, deployed tags, and rollback digests before cleanup |
| Maven/npm/Docker proxy | Cached upstream content | Monitor cache hit ratio, age, and appropriate cache eviction policies |
| Group repository | Unified read endpoint | Do not add full member hosted/proxy sizes as if the group stored an extra copy |

Snapshot/cache cleanup rules must not be applied indiscriminately to releases serving production. Retention requirements depend on release workflows and organizational compliance.

## 5. Estimating Capacity Before Deployment

Split requirements into the four groups and add headroom. A simple model:

~~~text
Projected Blobs ≈ retained hosted size + retained proxy cache size
Database ≈ existing data + projected metadata/index/WAL growth
Logs ≈ log generation rate × retention days
Temporary ≈ peak scratch demand across concurrent operations

Projected Total Usage ≈ Blobs + Database + Logs + Temporary + other overhead

Capacity to provision for a filesystem
    ≥ Projected usage on that filesystem / Target utilization
~~~

For example, an organization picks an **80% target utilization**, leaving 20% headroom. This is a **planning assumption**, not a universal hard rule; you may need larger buffers to absorb growth, backups, maintenance operations, or uneven backend allocation.

### 5.1. Quick Calculation Example

Assume:

- CI runs **25 builds/day**, each producing ~**200 MiB** of retained artifacts.
- These artifacts are retained for **14 days** (excluding long-lived releases).
- Peak proxy cache is about **15 GiB**.
- Database and indexes take about **10 GiB**; logs per retention take about **5 GiB**.
- Peak concurrent operations require **8 GiB** of scratch space.

Hosted estimate:

~~~text
25 × 200 MiB × 14 = 70,000 MiB ≈ 68.4 GiB
~~~

If all four groups **share one filesystem**, total usage may reach:

~~~text
68.4 GiB + 15 GiB + 10 GiB + 5 GiB + 8 GiB ≈ 106.4 GiB
Capacity to keep utilization at or below 80%:
106.4 GiB / 0.80 ≈ 133 GiB
~~~

This is an illustrative model only; it excludes long-term releases, temporary backup snapshots, image size shifts, filesystem overhead, real cache variance, and future growth. For production, use observed workload telemetry, add safety margins, and verify performance requirements.

**If database, blobs, logs, or temp sit on separate volumes**, calculate and provision headroom **per filesystem**. You cannot take the 133 GiB total and split it arbitrarily while ignoring peak scratch or WAL bursts.

### 5.2. Periodic Growth Tracking

A weekly capacity log helps predict when thresholds will be hit:

| Group | Current Usage | Growth/Week | Retention | Forecast / Action Trigger |
| --- | --- | --- | --- | --- |
| Hosted releases | Measured | New releases × average size | Per release policy | Expand capacity or adjust release policy |
| Hosted snapshots | Measured | Builds × artifact size | Snapshot lifecycle | Tune cleanup after verifying usage |
| Proxy cache | Measured | New dependency demand | Per cache policy | Review upstream/cache and backlog limits |
| Database | Measured | Indexes, metadata, WAL | Tied to data lifecycle | Monitor capacity and maintenance |
| Logs | Measured | Daily log volume | Approved retention | Rotation and centralized log shipping |
| Temp | Measured peak | Concurrency-driven bursts | Duration of job only | Provision for peak; avoid sudden exhaustion |

Ask operationally: "At the observed growth rate, how soon will this filesystem hit its warning threshold?" This forecast is usually far more actionable than a single point-in-time utilization percentage.

## 6. Applying on Linux, Docker, and Kubernetes

### 6.1. Linux or VM

For direct installs, locate the **data/work directory of the running Nexus version** in service configuration. Identify its filesystem and verify it mounts automatically on boot. Never confuse the application install directory with the data directory.

Example read-only inspection commands using an **illustrative path**:

~~~bash
# Replace /srv/nexus/data with your actual data directory path.
df -h /srv/nexus/data
df -i /srv/nexus/data
findmnt -T /srv/nexus/data
du -sh /srv/nexus/data
~~~

- `df -h` checks block capacity.
- `df -i` checks inodes: inodes can run out even while byte capacity remains.
- `findmnt -T` shows which filesystem backs the path.
- `du -sh` totals traversed file sizes; across millions of assets this incurs heavy I/O and time, so run selectively off-peak.

Ensure data mounts come up before Nexus starts so a failed mount does not cause Nexus to write into an empty directory on the root filesystem.

### 6.2. Docker

The standard Nexus Repository 3 image uses `/nexus-data` for persistent data. Example with a Docker named volume:

~~~bash
NEXUS_IMAGE='sonatype/nexus3:<verified-tag>'
docker volume create nexus-data
docker run -d \
  --name nexus \
  --restart unless-stopped \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  -p 8081:8081 \
  "$NEXUS_IMAGE"
~~~

Replace `<verified-tag>` with an approved tag; this example illustrates mounting only. Once running, inspect:

~~~bash
docker inspect nexus --format '{{json .Mounts}}'
docker exec nexus sh -c 'df -h /nexus-data; df -i /nexus-data'
docker exec nexus sh -c 'id; ls -ldn /nexus-data'
docker logs --tail 100 nexus
~~~

When using a **bind mount**, the host directory must match the image's real UID/GID (which may be affected by rootless Docker, user namespaces, and SELinux). Never apply `chmod 777` as a quick fix for write errors.

**Docker log note:** Log files managed by the Docker log driver normally do **not** live inside `/nexus-data`. Set rotation/size limits in Docker's log driver configuration, and also check log files created by Nexus inside the data directory.

### 6.3. Kubernetes

On Kubernetes, storage layers are commonly split as follows:

| Component | Option to Consider |
| --- | --- |
| Nexus `/nexus-data` | Persistent PVC/PV or product-supported storage architecture |
| External database | Separate PVC or managed database with independent backups/monitoring |
| `stdout/stderr` logs | Node logging daemon and/or centralized log platform |
| True scratch | Bounded ephemeral storage, **only when** the app is configured with the exact path |
| Backups | Storage independent of active data volumes |

Basic observation commands:

~~~bash
kubectl get pvc
kubectl describe pvc nexus-data
kubectl get pods -l app=nexus
kubectl describe pod <nexus-pod-name>
kubectl exec <nexus-pod-name> -- df -h /nexus-data
~~~

Here `nexus-data` and pod names are placeholders; substitute real names. Watch for **`DiskPressure`** warnings, Pod evictions caused by `ephemeral-storage`, and CSI/PVC events when storage errors occur.

A PVC persists data across Pod lifecycles per storage policy; `emptyDir` cannot replace a PVC for blobs or databases. Even with `ReadWriteOnce`, prevent multiple independent instances from writing to the same data directory. HA deployments must follow Sonatype-supported architectures rather than assuming storage can simply be mounted in multiple places.

## 7. Cleanup and Retention: Reclaiming Space Properly

### 7.1. Cleaning Up by Repository Policy

Key distinctions:

- **Maven snapshots:** typically short-lived and suited to automated cleanup policies.
- **Maven releases:** typically kept long-term for rollbacks; do not delete solely because they haven't been downloaded recently.
- **npm packages:** verify which versions applications depend on; cleanup must respect release policies.
- **Docker images:** tags point to digests; protect currently deployed and rollback digests, and do not equate tag count directly with reclaimable bytes.
- **Proxy cache:** less-used caches can be purged per policy to cap backlog, accepting that the next download may hit upstream.

A group repository merges read endpoints; do not add a "group size" as if it held a fourth copy of the data.

### 7.2. Logical Deletion vs. Physical Reclamation

In many Nexus setups, **deleting components/assets or running cleanup does not immediately shrink filesystem usage**. Reclaiming unreferenced blobs and running compaction/maintenance may depend on separate tasks, Nexus version, and blob store type.

Recommended workflow:

1. Preview/evaluate the policy against business requirements, especially actively deployed artifacts.
2. Execute cleanup using Nexus-supported administrative mechanisms.
3. Monitor task logs and affected component/asset counts.
4. If required by the blob store type/version, run the corresponding maintenance/compaction task **per version-specific docs**.
5. Re-measure actual free space; maintain sufficient headroom for maintenance tasks rather than running them on a 100%-full filesystem.

**Never run `rm -rf` directly inside the `blobs` directory to free space.** Deleting files at the filesystem level can leave metadata pointing to missing content and corrupt the repository.

### 7.3. Managing Logs and Temporary Files

- Retain logs long enough for incident investigation and auditing; use rotation, compression, or log shipping per policy.
- Avoid leaving `DEBUG` enabled long-term once troubleshooting ends. Overly verbose logs waste disk and can expose sensitive data.
- Before clearing temporary files, verify **exact paths, owning processes, and file lifecycles**; clean only per runbooks or when the service is safely stopped if required.
- Monitor backup/snapshot locations; storing backups on the same filesystem as Nexus risks filling the disk and losing both copies together.
- Quotas/limits may be placed on log/scratch areas when compatible with the software and storage backend.

## 8. Storage Monitoring: What to Measure and When to Alert

Do not rely on a single `disk used > 90%` alert. A minimum monitoring set should track:

| Metric | Why It Matters | Action When Degrading |
| --- | --- | --- |
| Used % and **free bytes** per filesystem | Small volumes fill faster even at the same % as large ones | Expand capacity or clean eligible data per policy |
| **Free inodes** (where applicable) | File creation fails even with free bytes left | Review small-file volume and storage solution |
| **Growth rate** GiB/day, projected days to full | Spots problems before an outage hits | Adjust retention or provision capacity |
| **Blob store** usage by repository/workload | Pinpoints whether growth comes from hosted or proxy | Review release, snapshot, and cache policies |
| **Database/WAL** size | Sudden spikes can stall the database | Check DB status, retention, maintenance, backups |
| **Application/container logs** size | Error loops rapidly inflate logs | Fix root errors and verify rotation |
| Peak **temporary/scratch** usage | Bursts can hide between average polling intervals | Increase headroom / reduce concurrent jobs |
| I/O errors, read-only FS, disk latency | Writes can fail before reaching 100% full | Inspect storage backend and system health |
| Cleanup, backup, and restore drill success | Both space and recoverability matter | Investigate failing tasks and verify backups |

**Initial reference thresholds**, to be tuned by growth rate and provisioning lead time:

- Early warning around **70–75%** used, especially on fast-growing volumes.
- Critical alert around **85–90%**, or when forecast shows exhaustion before operations can intervene.
- Dedicated alerts when free bytes or free inodes fall below absolute minimums, even before percentage thresholds trigger.
- For scratch, track **peaks** because usage can spike and drop between polling samples.

Monitoring **time to exhaustion** is more reliable than a standalone percentage when growth is steady. When a broken pipeline causes an abrupt spike, alert on growth velocity even if current utilization still looks low.

## 9. Troubleshooting Space Growth or Disk Exhaustion

### 9.1. Common Symptoms

| Symptom | First Hypothesis | Checks |
| --- | --- | --- |
| Maven `deploy` or npm `publish` reports write errors | Blob volume nearly full, permissions, or I/O error | Nexus logs, capacity/inodes, blob store status |
| Docker `push` fails with registry error response | Upload/metadata needs space, timeout, or permission error | Registry request logs, data volume, endpoints |
| Nexus UI loads, but cannot create repository/component | Database or blob store write failure | Logs, DB health, volume/quotas |
| Logs grow very quickly | Debug logging or continuous error loop | Log level, failing requests, and log rotation |
| `df` shows full while `du` is low | Deleted files still held open, filesystem snapshots/metadata, other mounts | Carefully inspect open file descriptors and storage layers |
| Packages cleaned up yet `df` barely changes | Logical deletes haven't reclaimed physical blobs | Cleanup/compaction status for your version |
| Pod evicted even though PVC has free space | Node/Pod `ephemeral-storage` exhausted | Pod events, node DiskPressure, container logs/scratch |
| PostgreSQL reports out of space | DB data/WAL and backups live outside the Nexus volume | Check DB filesystem and WAL/retention state |

Never assume every HTTP `500`, `507`, or timeout is caused by a full disk. Cross-check logs and metrics to confirm root cause.

### 9.2. Safe Investigation Procedure

**Step 1 — Identify the failing filesystem.** Record timestamps, requests, and exact errors. Run `df -h` and `df -i` on every relevant data/DB/log/tmp mount, not just the root filesystem.

**Step 2 — Identify which group grew.** Compare blob, database/WAL, log, and temp graphs. On Linux, `du` can inspect confirmed paths, keeping I/O impact in mind for huge directory trees.

**Step 3 — Mitigate impact safely.** If close to full, throttle non-essential publish jobs, check backups, and take controlled action: expand the volume, fix log rotation, run Nexus cleanup, or relocate logs/backups per procedure. Never randomly stop or delete active storage components.

**Step 4 — Verify and recover.** Once space returns, inspect logs, DB status, and blob store health; run lab Maven/npm/Docker publish/download tests; if integrity errors appear, follow product recovery procedures.

**Step 5 — Prevent recurrence.** Document root cause, growth rate, alert thresholds, retention rules, restore test schedule, and monitoring owner.

### 9.3. A Practical Example

A dev team runs CI generating Docker images on every commit, adding many tags daily. After a month, the Nexus blob volume is nearly full, yet the team believes they cleaned enough because the UI no longer shows many old tags.

Investigation steps:

1. Identify the exact Docker hosted repository and its assigned blob store.
2. Inspect blob usage metrics, remaining referenced versions/tags, and cleanup task history.
3. Verify images currently running in staging/production and digests required for rollback.
4. Check how physical blob reclamation works in the running Nexus version—never delete blob files manually.
5. Re-check `df` after maintenance and adjust retention to free sufficient space in subsequent cycles.

Never assume deleting a single tag frees the full image size: layers may be shared across multiple manifests.

## 10. How Do Backups, Restores, and Upgrades Affect Capacity Planning?

Nexus data typically ties **database/metadata** to **blob stores**. Backups must be consistent per guidance for your exact version and storage architecture.

Before backing up or upgrading, account for:

- Backup storage isolated from production disks; multi-copy retention periods and data transfer costs.
- Free space for snapshots, temporary staging, migration runs, or metadata/index rebuilds per supported procedures.
- Log growth during upgrades or repeated errors mid-migration.
- Database or WAL expansion during unusual operational bursts.
- Restore reliability: you must test restoring and downloading artifacts, not just verifying extraction/copy success.
- Rollback strategy if an upgrade changes data formats; never assume an older Nexus version can read data upgraded by a newer release.

**Especially important:** Using a persistent volume does not replace backups. Snapshots are only valid when cross-component consistency is preserved per product guidance; naively copying live database files or omitting a blob store can yield an unrecoverable backup.

## 11. Lab Exercise: Capacity Planning for an Artifact Server

**Scenario:** A company runs three workloads:

- Jenkins/GitLab CI continuously publishes internal Maven JARs, including releases and snapshots.
- npm proxy caches dependencies for frontend builds.
- Docker hosted retains images for staging/production plus several rollback builds.

Operations wants to prevent pipeline outages from full disks and needs per-group capacity reporting.

### Task A — Inventory

Record for each component: real path, filesystem/volume, current usage, units, operational owner, and cleanup jobs.

| Component | Information to Record |
| --- | --- |
| Nexus data directory | Path, filesystem, capacity, inodes |
| Blob stores for Maven/npm/Docker | Blob store name, mapped repositories, location, capacity |
| Database | DB type per version, local/external, WAL/indexes if applicable |
| Application logs and container logs | Log source, location, rotation/retention |
| Temporary/scratch | Verified path, peak usage, data eligible for cleanup |
| Backups | Independent location, schedule, copy count, last restore test |

### Task B — Forecast

Using measurements from the past 7 or 14 days, estimate:

1. Hosted growth by builds/day and retention.
2. Proxy cache growth and whether it stabilizes after cleanup.
3. Whether database/logs/tmp share a filesystem with blobs or sit on dedicated volumes.
4. Projected utilization of each filesystem in 30 days.
5. Action trigger date if growth will fill storage before storage expansion can complete.

### Task C — Lab Experimentation

1. Run `df -h`, `df -i`, `findmnt`, or equivalents on the Nexus volume.
2. Publish a test Maven artifact, push a small lab Docker image, and measure capacity after each step.
3. Pull an uncached dependency through a proxy; compare blob/cache before and after.
4. Run cleanup via supported admin tooling on **disposable test data**, noting the gap between deleted components and physically reclaimed space.
5. Verify log rotation, scratch limits, and alerts as usage approaches a test threshold.
6. Test backup/restore per product documentation in an isolated environment, verifying artifact downloads afterward.

### Self-Assessment Questions

1. If `/nexus-data` has plenty of free space yet PostgreSQL returns out-of-space errors, where do you inspect?
2. Why doesn't summing Docker image tag sizes necessarily equal physical blob bytes?
3. After deleting snapshots in the UI, why might `df -h` remain unchanged?
4. Why can't `emptyDir` be used for long-term database and blob store storage?
5. Why might logs and scratch require different sizing buffers even though neither holds release artifacts?
6. If Docker logs sit outside `/nexus-data`, does Nexus's internal log rotation prevent the host root filesystem from filling up?
7. What errors can occur after restore if blob files are backed up without metadata/database?

## 12. Key Takeaways

- **Nexus data spans multiple capacity groups:** blobs/artifacts, database/metadata, logs, and temporary/scratch. Each has distinct growth rates, I/O demands, and lifecycles.
- **Know real paths and filesystems before provisioning.** Distinct directory names can still share a single disk. External databases and object blob stores must be monitored separately.
- **Plan around retention, build traffic, caches, scratch peaks, and headroom** per filesystem; use growth metrics to forecast exhaustion dates.
- **Cleanup must go through Nexus-supported mechanisms.** Logical deletion may not immediately free physical blob space; never manually delete internal Nexus files.
- **Log rotation and scratch limits** protect disks; container logs may reside outside the Nexus volume.
- **Take consistent backups of both metadata/database and blobs**, and rehearse restores before facing a production incident.
