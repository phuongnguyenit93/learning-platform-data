# Disk Snapshots and Application Consistency on Alibaba Cloud

> **Chapter:** Block and File Storage
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Learn to build and operate applications on Alibaba Cloud from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration. Learners practice designing secure, scalable, observable, and cost-controlled infrastructure.

An ECS server runs a Spring Boot application writing files to a cloud disk. Operations creates a snapshot before an upgrade; the task completes and the snapshot appears in the console. Yet during recovery, the application fails to start because part of the data stayed in memory or transaction logs sat on another disk. **The existence of a snapshot does not equate to a consistent application recovery point.**

Alibaba Cloud ECS Snapshot captures the data state on a **cloud disk at a point in time**, yet the actual level of protection depends on **what is captured**, **which disks are involved**, **how the application writes data**, **I/O buffering**, and **recovery order**. This lesson explains single-disk snapshots, snapshot-consistent groups, application-consistent snapshots, and how to design verifiable restore tests.

**Important scope:** This material primarily applies to **cloud disks attached to ECS**, including system disks and data disks. **NAS** is file storage with its own snapshot/backup workflows; **RDS** is a managed database service with its own backup/PITR mechanisms; **OSS** is object storage with versioning/lifecycle/replication. Never rely on ECS disk snapshots to claim all other data services are protected.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **snapshots**, backups, images, replicas, and DR copies; identify which cloud disk actually holds which data.
2. Explain **crash-consistent**, **file-system-consistent**, **application-consistent** snapshots, and **multi-disk simultaneous** consistency.
3. Accurately interpret `RPO`, `RTO`, snapshot point-in-time, TTL retention, and upload/instant-access states.
4. Choose between a single-disk snapshot and a **snapshot-consistent group** across multiple ESSDs, understanding same-AZ, disk type, and multi-attach limits.
5. Prepare applications for consistent snapshots: pausing writes/quiescing, flushing data, coordinating databases, WAL, pre/post scripts, or Windows VSS.
6. Create and track manual, automatic, and group snapshots; distinguish **snapshot created/available** from **application restore verified**.
7. Recover safely by creating a **new disk from a snapshot** or rolling back the **source disk** when prerequisites hold, recognizing data-loss risks and UUID conflicts.
8. Design snapshot schedules, retention, cross-region copies, IAM/KMS controls, monitoring, costs, and periodic drills.

## 2. Which Data Is a Snapshot Actually Protecting?

### 2.1. Data layers inside an application

Consider a Spring Boot API:

- `/opt/app/application.jar` resides on the ECS **system disk**.
- `/srv/uploads` stores user files on a **data disk**.
- A video transcoding task uses `/tmp` or local ephemeral storage.
- Transactions live in **ApsaraDB RDS MySQL**.
- Completed uploaded images reside in **OSS**.
- Session/cache state lives in Tair/Redis or application memory.

Snapshotting the `/srv/uploads` data disk **does not** capture all components above. It only captures the blocks belonging to that disk. If an application transaction writes to MySQL, writes a file, and emits an event, a single disk snapshot cannot guarantee all systems align to the same business milestone.

| Data / Resource | Appropriate Protection Mechanism | Why Not Rely Solely on ECS Disk Snapshots? |
|---|---|---|
| Linux OS, config, binaries on ECS system disk | System disk snapshot; image/Infrastructure-as-Code; config backup | Snapshotting the system disk does not capture data disks |
| File data on ECS data disk | Cloud disk snapshot, snapshot group if multi-disk | Must account for buffers, metadata, and related disks |
| Data across multiple disks/LVM/RAID | Snapshot-consistent group + application quiesce | Snapshotting disks at different times can be inconsistent |
| RDS MySQL/SQL Server | RDS native backup/PITR, HA, engine logs | RDS is not an ECS disk attached by the user |
| OSS bucket | OSS versioning, replication, backups, and lifecycle | Disk snapshots do not capture objects outside ECS |
| NAS file system | NAS snapshots/backups if supported by filesystem type and Region | NAS is a separate file storage service, not an ECS block disk |
| Ephemeral/local disk/temporary files | Regenerate or store durable data in another service | Not all local/ephemeral disk types are supported by ECS Snapshot |

**First question before scheduling:** "Where does business source-of-truth live, and if one disk is restored to 02:00, what point in time are all other components at?"

### 2.2. Snapshot, backup, replica, and image

| Concept | Function | Key Limitations |
|---|---|---|
| **Disk snapshot** | Block state of one cloud disk at a point in time | Consistency depends on capture method; excludes data outside the disk |
| **Snapshot-consistent group** | Captures a time-aligned snapshot across multiple ESSDs | Crash-consistent by default; does not understand DB transactions |
| **Application-consistent snapshot** | Coordinates app/OS to flush and pause writes before capture | Relies on scripts/VSS and real coordination; must restore-test |
| **Application/database backup** | Business-logic-aware recovery copy, e.g., full + logs/PITR | Requires job orchestration, catalogs, retention, and validation |
| **Replication** | Near-real-time copy to another location | Accidental deletions or bad writes can replicate; does not replace point-in-time history |
| **Custom image** | Template to launch new ECS instances from supported system disk/config | Does not automatically back up data disks or external systems |
| **Disaster recovery plan** | Full-system recovery procedure matching RPO/RTO | Requires networking, accounts, keys, endpoints, DNS, data, and drills |

Snapshots operate on blocks and are typically **incremental** to save space: the initial snapshot is a full reference, and subsequent ones store changed/new blocks. Every snapshot can still restore the complete state it represents; **do not manually try to avoid deleting an "initial snapshot" at the storage layer**. Block-chain management is handled by the service.

Alibaba Cloud stores ECS snapshot data in service-managed OSS infrastructure **without exposing a bucket to the user**; you cannot swap in a custom OSS bucket or download a snapshot directly like a ZIP file.

## 3. Three Consistency Levels: Crash, File System, and Application

### 3.1. Crash-consistent: equivalent to power loss at snapshot time

A **crash-consistent snapshot** captures blocks actually written down to storage at capture time, excluding data remaining only in application/OS memory. Alibaba Cloud ECS **manual single-disk snapshots are crash-consistent by default**.

Suppose a program does the following:

1. Receives a file upload request.
2. Writes part of the file into the Linux page cache.
3. Writes metadata "upload complete" to the database.
4. A disk snapshot is triggered before buffered bytes hit disk.
5. ECS fails; restore reveals metadata exists while the file is incomplete.

Crash consistency is **not** equivalent to a "cleanly committed logical backup" for every application. Journaling filesystems like ext4/XFS can replay journals to repair metadata after a crash, yet journaling does not make multi-file or multi-disk application transactions consistent.

**When suitable:** stateless machines rebuildable from images, rarely updated files, or systems engineered for crash recovery and verified via testing.

### 3.2. File-system-consistent: stabilizing file system structure

File-system consistency aims to ensure filesystem structures reflect a valid write point, e.g., using OS flush/quiesce mechanisms at snapshot capture time. Linux uses `sync`/`fsfreeze`; Windows uses VSS. However:

- File-system consistency **does not** ensure a database committed transactions synchronously, checkpointed, or flushed WAL in business order.
- A process holding private buffers has not necessarily flushed all required state to the filesystem just because `sync` was called.
- Across multiple filesystems/disks, timestamps must align simultaneously—do not issue two separate snapshot commands and call it a global transaction.

**Never run `fsfreeze -f` directly on a production filesystem and leave it frozen until snapshot upload finishes.** Freezing I/O can hang applications and even the instance itself; rely only on runbooks with strict timeouts/failsafes, or use product-supported application-consistent snapshot features.

### 3.3. Application-consistent: respecting transaction boundaries

An application-consistent snapshot requires the application to prepare its state:

- Pause incoming writes or switch briefly to read-only.
- Finish or roll back open transactions.
- Flush WAL, redo/binlogs, metadata, and buffers per engine requirements.
- Preserve ordering across disks holding data files and logs.
- Capture the snapshot point **after quiescing**, then resume writes in a **post-hook**.
- Test restoration using the real application/engine, not just mounting the filesystem.

For **MySQL**, proper backup/lock/checkpoint mechanisms and connection management are needed according to engine type, GTID/binlog, and replication topology. Copying an arbitrary `sync` or `FLUSH TABLES WITH READ LOCK` command without managing sessions/transactions **cannot be considered a safe production workflow**. Follow Alibaba Cloud's MySQL guides and engine docs, and test in staging first.

For **Windows**, Alibaba Cloud uses **Volume Shadow Copy Service (VSS)** and VSS writers when application-consistent mode is properly enabled; if writers are excluded or unhealthy, you may only obtain a file-system-consistent snapshot.

### 3.4. Quick comparison table

| Criterion | Crash-consistent | File-system-consistent | Application-consistent |
|---|---|---|---|
| Blocks already on disk | Yes | Yes | Yes, after app preparation steps |
| Data still in app RAM | Not guaranteed | Not guaranteed | Requires app-specific flush/quiesce |
| Filesystem metadata | May need journal recovery | Targets a clean state | Targets a clean state |
| DB/WAL transactions | Relies on DB crash recovery | Not guaranteed | Prepared per engine if scripts/writers work |
| Multi-disk same timestamp | Only via suitable group mechanism | Needs simultaneous mechanism | Needs group + whole-workload quiesce |
| Operational cost/complexity | Low | Medium | High; needs permissions, hooks, timeouts, testing |
| Proof of success | Snapshot status + restore test | Tags/status + mount/FS check | `AppConsistent` tag **and** business restore test |

**Never reason backwards:** a snapshot tagged application-consistent **does not replace real business-data validation**, especially when the app also depends on RDS/OSS, event buses, or external services.

## 4. Snapshot Point-in-Time and Multi-Disk Transactions

An ECS instance has:

- `/dev/vdb`: data files for a self-managed database.
- `/dev/vdc`: WAL/redo logs.
- `/dev/vda`: system disk and config scripts.

If the data disk is snapshotted at 10:00:00 and the WAL disk at 10:00:12, the two snapshots capture **two different states**. Booting a database from these disks may fail recovery even though each snapshot individually succeeded.

```mermaid
sequenceDiagram
    participant App as Application / DB
    participant Data as ESSD Data
    participant Log as ESSD WAL / Log
    participant Snap as Snapshot Service
    App->>Data: Write transaction T blocks
    App->>Log: Write WAL / metadata
    Note over Data,Log: Both disks must capture same timestamp
    Snap->>Data: Separate snapshot at t1
    App->>Data: Write additional transaction T+1
    Snap->>Log: Separate snapshot at t2
    Note over Data,Log: t1 != t2 → skew risk
    App-->>Snap: Quiesce/flush via app hook
    Snap->>Data: Group snapshot at T0
    Snap->>Log: Group snapshot at T0
    Snap-->>App: Resume writes after capture
```

**Snapshot-consistent groups** eliminate *cross-disk timestamp skew* by capturing a set of cloud disks simultaneously; by default they ensure **crash consistency across the group**, without automatically running application logic to lock transactions. When app consistency is needed, combine groups with **application-consistent snapshots** within ECS limits.

### 4.1. Logical consistency across multiple systems

If Spring Boot writes files to an ECS disk, metadata to managed RDS, and emits events via EventBridge, an ECS snapshot group **does not** capture RDS/OSS/EventBridge in a distributed transaction. To recover accurately, design the application properly:

- Prefer **externalizing state**: durable files in OSS, databases in RDS, queues with retry/idempotency.
- Use transactions/outbox or reconciliation mechanisms when metadata and files must stay synchronized.
- Maintain separate restore plans for RDS (backup/PITR), OSS (versioning/replication), and ECS files.
- Log release milestones (image/config/schema versions) and snapshot timestamps in the same logging system.
- Define business consistency invariants upon restore, e.g., "file exists whenever record `upload_status=COMPLETED`."

Snapshotting "all ECS disks" cannot act as a transaction coordinator for data stored outside ECS.

## 5. Alibaba Cloud Snapshots: Scope, Storage, and Constraints

### 5.1. Single cloud disk snapshot

In the ECS console, you can manually snapshot a **system disk** or **data disk**. Basic prerequisites:

- ECS Snapshot service is activated for the account.
- Disk is a snapshot-supported cloud disk, attached to ECS or previously attached per service conditions.
- If the disk is `In Use`, the associated instance is `Running` or `Stopped`.
- Select the exact Region, disk ID, name, retention period, and any billable options.
- Never assume snapshots capture **application RAM/caches**. On a running ECS, snapshots are crash-consistent by default.

For the **ESSD series**, Alibaba Cloud provides **snapshot instant access**: snapshots become usable within seconds once `Available`, before full upload to OSS completes. However, if the source Zone fails while data still relies on instant access, disk creation or rollback may be unavailable. Do not equate "`Available` = fully offloaded to OSS" when planning DR.

### 5.2. Snapshot-consistent groups

In ECS **Storage & Snapshots → Snapshot-consistent Groups**, you can select an instance and multiple disks, or select disks across multiple instances in the **same AZ** when creating a crash-consistent group per supported features/APIs.

Key limits from 2026 ECS documentation:

| Constraint | Rule |
|---|---|
| Disk type | Only **ESSD series** supported by type/Region: ESSD, ESSD AutoPL, ESSD Entry, and Regional ESSD per rules |
| Multi-attach | Disks with **multi-attach** enabled cannot join a snapshot-consistent group |
| Availability Zone | **All disks in the group must be in the same AZ** |
| Single group limit | Maximum **128 disks**, total capacity **256 TiB** |
| Multiple ECS in one group | Supported at **crash-consistency** level when in the same AZ and allowed by API/config |
| Application-consistent via ECS console | Only for cloud disks belonging to **the same single ECS instance**; not supported across multiple instances |
| Retention | Snapshot-consistent groups are **retained permanently** by default, with no custom retention setting |
| Concurrency | Active snapshot tasks per disk are capped; for ESSD series, e.g., quota is **10 concurrent tasks/disk** |

**Regional ESSD** is supported per recent feature documentation, yet a group containing Regional ESSDs must contain only Regional ESSDs—never mix them with standard zonal ESSDs. Check conditions for specific disk categories, Regions, and current console/API docs.

Snapshot groups are **not** a mechanism to capture disks in **two different AZs** simultaneously. For multi-AZ distributed databases, use application backup/replication tools and native service features.

### 5.3. Identifying consistency level via tags

When **application-consistent snapshots** are enabled on a group, Alibaba Cloud applies tags:

- `AppConsistent:True` — application/VSS workflow completed per plugin checks.
- `FsConsistent:True` — file-system consistency achieved, yet **application consistency was not confirmed**.

On **Linux**, if pre/post scripts are missing, paths/permissions are wrong, or a script errors out, the system may fall back to a **file-system-consistent** snapshot instead of application-consistent. Thus **never stop at checking group status = `Completed`**; inspect tags, Cloud Assistant command results, and **restore tests**.

On **Windows**, achieving application consistency requires enabling VSS writers (**Contain Writers by Default** or equivalent) and ensuring writers are healthy; unchecking it may produce only a filesystem-consistent snapshot.

## 6. Designing RPO, RTO, and Retention Windows

### 6.1. How RPO differs from RTO

- **Recovery Point Objective (RPO):** maximum acceptable data loss **measured in time**, e.g., 60 minutes.
- **Recovery Time Objective (RTO):** maximum allowed time to restore service after an outage, e.g., 30 minutes.
- **Effective Recovery Point:** timestamp of the last **successful and verified snapshot/backup**, not the scheduled job time.
- **Effective Recovery Time:** elapsed time from incident detection until the app passes verification, including disk creation/rollback, boot, mount, DB replay, DNS/SG fixes, and smoke tests.

For example, scheduling snapshots every 6 hours (00:00, 06:00, 12:00, 18:00), where 06:00 succeeds and 12:00 fails: if an outage hits at 17:50, the latest good snapshot is from 06:00—nearly **11 hours 50 minutes** of potential loss, breaching the 6-hour RPO. Thus "schedule interval" cannot substitute for "effective RPO" when jobs can fail.

### 6.2. Needs table by workload type

| Workload | Example RPO/RTO | Strategy |
|---|---|---|
| Stateless ECS holding images and configs | Near-0 RPO for versioned configs; RTO equals rebuild time | IaC + versioned images, snapshot before major changes |
| Rarely changed uploaded files on ECS data disk | Hours RPO, hours RTO per SLO | Periodic snapshots + checksums + restore drills |
| Self-managed MySQL across multiple ESSDs | Minutes/hours RPO per business | Application-consistent group + separate DB backup/binlog/PITR, recovery tests |
| Managed RDS database | RPO per service/engine/SLA | Native RDS backup + PITR/HA, not ECS snapshots |
| Large videos stored in OSS | RPO/retention per object policy | OSS versioning/replication, not ECS snapshots |
| Ransomware-sensitive data | RPO/RTO per risk assessment | Snapshot lock/retention, cross-region copy, isolated IAM, integrity checks |

RPO/RTO values in this table are illustrative only, not Alibaba Cloud SLAs. Organizations must define targets from business impact analyses and live drills.

## 7. Preparing Before Consistent Snapshots

### 7.1. Inventory all write paths

Before designing hooks, map everything:

```text
Spring Boot Application
  ├─ System disk /            : OS + binaries + config
  ├─ Data disk   /srv/uploads : uploaded files + temp metadata
  ├─ Data disk   /srv/index   : index/manifest if present
  ├─ RDS MySQL                : transaction records (separate backup)
  └─ OSS                      : object storage (separate versioning/backup)
```

Practical questions:

1. Which services write to each mountpoint?
2. When are transactions committed? Are `fsync`/`rename` used to ensure atomic writes?
3. What does each disk hold—data, logs, binaries, journals, or swap? Do filesystems/LVM/RAID span disks?
4. During stop/quiesce, does the app return errors, queue requests, or drop them?
5. If a snapshot fails, **who** and **how** restores write traffic?
6. Upon restore, must schema versions, app configs, event offsets, OSS object versions, and DB timestamps match?

**Data markers:** in labs, maintain a marker/manifest file recording release ID, timestamp, checksum, and transaction ID to verify point-in-time recovery. However, a marker on one disk **does not** prove external data shares the same timestamp.

### 7.2. Preparing the OS and Cloud Assistant

For Linux ECS:

- ECS is `Running`, Cloud Assistant Agent is `Normal`, OS version is supported by the service.
- Snapshot service is enabled and the RAM **instance role** has policies allowing the plugin to create/read snapshot groups via related APIs.
- Disks are eligible ESSDs with **multi-attach disabled**, and all target disks belong to **the same ECS instance** when using console application-consistent mode.
- Create `/tmp/prescript.sh` and `/tmp/postscript.sh` with exact paths/names required by plugin docs; owner `root`, permissions `700`.
- Design quiesce timeouts and recovery if hooks fail; never leave a DB write-locked indefinitely.
- Never embed database passwords directly in scripts or Cloud Assistant logs; use a secret manager or secure credential provider.

For Windows ECS:

- Supported Windows Server version (per current guides, **Windows Server 2012 R2** or later).
- Application VSS writers (e.g., SQL Server writer) are operational.
- Enable **Application-consistent Snapshot** and check **Contain Writers by Default**.
- Inspect Cloud Assistant results and tags post-snapshot.

For Linux, docs list minimum supported OS versions such as **CentOS 7.6+, Ubuntu 18.04+, Alibaba Cloud Linux 2**, though current OS/lifecycle support must be verified; never run end-of-life OSes merely because they clear a minimum version floor.

## 8. Pre/Post Scripts: Proper Quiescing and Recovery

### 8.1. Lifecycle model of an application-consistent snapshot

```mermaid
flowchart TD
    A["Check instance, ESSD, Cloud Assistant, RAM"] --> B["Pre-script: stop/lock app writes"]
    B --> C{"Pre-script succeeded?\nNo unexpected writers?"}
    C -->|"No"| X["Resume writes, alert, do not mark app-consistent"]
    C -->|"Yes"| D["Quiesce/flush, capture disks together"]
    D --> E["Post-script: resume writes, verify service"]
    E --> F{"Plugin and tags valid?"}
    F -->|"AppConsistent:True"| G["Inspect snapshot group + restore drill"]
    F -->|"FsConsistent:True or error"| H["Accept lower level only,\ninvestigate scripts/VSS/timeout"]
    G --> I{"App recovers and data valid?"}
    I -->|"Yes"| J["Mark backup VERIFIED"]
    I -->|"No"| K["Incident: fix backup/restore workflow"]
```

Never treat `AppConsistent:True` as proof that data has been restored and tested. **Validation is a separate step.**

### 8.2. Example scripts for a single file-writing service in a LAB

Suppose in a lab **only a single service** named `demo-writer.service` writes files to one ESSD. We deliberately stop the entire service to prevent new writes while the snapshot point is captured. This **is not a script for MySQL/Redis/RDS or multi-service production**.

Example `/tmp/prescript.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# LAB ONLY: stops file-writing service; understand downtime before running
systemctl stop demo-writer.service

# Never return success if service is still active
if systemctl is-active --quiet demo-writer.service; then
  echo "demo-writer is still running; cannot consider quiesced" >&2
  exit 1
fi

# Flush OS-buffered filesystem data to storage
sync
echo "demo-writer stopped; filesystem sync requested"
```

Example `/tmp/postscript.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# LAB ONLY: resume writer after snapshot capture
systemctl start demo-writer.service

# Failed post-script must signal monitoring
systemctl is-active --quiet demo-writer.service
echo "demo-writer resumed"
```

Set owner/mode per plugin instructions:

```bash
sudo chown root:root /tmp/prescript.sh /tmp/postscript.sh
sudo chmod 700 /tmp/prescript.sh /tmp/postscript.sh
sudo ls -l /tmp/prescript.sh /tmp/postscript.sh
```

**Safety warning:** if the pre-script stopped the service and the snapshot/plugin fails, the post-script might not run successfully. Your runbook must include a **watchdog/timeout/fallback admin path** to restart the service, inspect logs, and drain backlogs. Never use this toy script on a production DB; multi-filesystem, multi-process, or transactional systems need quiesce protocols with preconditions, rollbacks, and time bounds.

For MySQL on ECS, use scripts tailored to MySQL best practices and your exact MySQL version's backup/recovery design. Never assume `systemctl stop mysqld` is always production-safe, as it causes downtime, can prolong shutdowns, and can disrupt replication/clusters.

### 8.3. Enabling application consistency in the ECS console

1. Open ECS console → **Storage & Snapshots → Snapshot-consistent Groups**.
2. Select the Region and running Linux ECS, then choose the ESSDs to capture (same instance).
3. Under **Advanced Settings**, enable **Application-consistent Snapshot**.
4. Verify Cloud Assistant Agent and RAM role; on Linux confirm scripts at `/tmp/prescript.sh` and `/tmp/postscript.sh` with mode `700` and app-appropriate logic.
5. Submit the request, note task/command IDs, and monitor Cloud Assistant output.
6. Upon completion, open the group to verify snapshot statuses and **`AppConsistent:True` / `FsConsistent:True` tags**.
7. Confirm the application service has **resumed**, writes are unblocked, and health checks are normal.
8. Schedule a restore drill and validate snapshot data in an isolated environment.

If the plugin falls back to file-system consistency, **do not mark the application as strictly protected**. Log the root cause: missing/broken script, RAM permissions, timeout, unsupported OS, VSS writer failure, or pre/post exit failure.

## 9. Lab 1 — Safe Manual Snapshot of a Single Cloud Disk

### 9.1. Preparing lab resources

- One lab Linux ECS instance and one supported cloud **data disk**; no real business data.
- Cloud disk partitioned/formatted/mounted per ECS guidelines beforehand. **Never reformat a disk containing data.**
- Example directory `/srv/snapshot-lab` resides on the exact disk to snapshot. Before creating content, check the data disk's mountpoint with `findmnt` to avoid writing to the system disk by mistake.
- RAM permissions to create/list snapshots in the target Region and lab disk.
- Budget estimate for snapshot storage and a cleanup plan at lab end.
- Valid management channel (Workbench or Session Manager); do not expose public SSH solely for snapshot exercises.

**Verify actual disks—never guess `/dev/vdb`:**

```bash
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS
# Check which filesystem backs /srv; confirm exact data disk from lsblk output
findmnt -T /srv
df -hT
```

The mounted path could be `/dev/vdb1`, `/dev/nvme1n1p1`, or another name. With XFS/LVM/RAID, logical paths may also differ from Alibaba Cloud disk IDs. Correlate ECS console disk ID ↔ block device via serial/sysfs/`lsblk` per documentation before proceeding.

### 9.2. Creating verifiable test data

On the authorized **lab data disk**:

```bash
sudo mkdir -p /srv/snapshot-lab

# Create small content sufficient to compare after restore
printf 'release=before-snapshot\nrecord=1001\n' \
  | sudo tee /srv/snapshot-lab/manifest.txt >/dev/null

# Print checksum for lab log outside the disk
sha256sum /srv/snapshot-lab/manifest.txt

# Request OS-level flush; does not mean application consistency
sync
```

Record the checksum in lab notes **outside the disk being restored**. If the milestone/notes live on that disk itself, rolling back will revert the notes as well.

### 9.3. Creating the snapshot in the console

1. Open **ECS console → Storage & Snapshots → Disks**, select the **Region** and verified lab disk ID.
2. Select **Create Snapshot** (also accessible from the **Snapshots** tab depending on UI).
3. Name it `lab-before-upgrade-20261129`, describe the milestone, and set test retention.
4. Submit; record **Snapshot ID**, **Disk ID**, request time, and `Creating`/`Available`/`Accomplished` status per UI/API.
5. Wait until usable and/or upload complete per runbook requirements. For ESSD instant access, note upload progress if shown.
6. Recognize this as a **single-disk crash-consistent snapshot**; the prior `sync` helps reduce pending OS buffers without turning it into an application-consistent snapshot.

**Confirm snapshot success before testing file deletion.** If it fails, stop the lab and do not perform destructive actions.

### 9.4. Modifying data for a clear recovery point

Once the snapshot is effective:

```bash
printf 'release=after-snapshot\nrecord=2002\n' \
  | sudo tee /srv/snapshot-lab/manifest.txt >/dev/null
sha256sum /srv/snapshot-lab/manifest.txt
```

Now the live disk holds `record=2002`, while the earlier snapshot holds `record=1001`. This validates **point-in-time** behavior without testing complex transactions.

### 9.5. Do not roll back the source disk just to inspect a file

For labs, prefer **Create Disk from Snapshot** to restore data onto a **new** disk and inspect it on an isolated recovery ECS. Rolling back the source disk requires stopping the instance if attached, overwrites newer data, and can disrupt all services using that disk.

**Results to record:** snapshot ID, source disk, creation timestamp, status, before/after sha256, restore duration, `record=1001` on the restored disk, and confirmation that `record=2002` on the original disk remained undisturbed.

## 10. Lab 2 — Snapshot-Consistent Group Across Two ESSDs

### 10.1. Objective

On **one Linux ECS** with two ESSDs, assume:

- `/srv/data` holds data files for a lab application.
- `/srv/log` holds journals/manifests for the same lab application.
- Both disks are in the **same AZ**, belong to supported ESSD categories, and have **multi-attach disabled**.

Create a **snapshot-consistent group** to capture both disks at the exact same instant rather than triggering two sequential single-disk snapshots.

### 10.2. Steps

1. Go to ECS console → **Snapshot-consistent Groups → Create Snapshot-consistent Group**.
2. Choose **Instance**, select the lab ECS and both ESSDs. Confirm **disk IDs** match `/srv/data` and `/srv/log` from `lsblk`/`findmnt`.
3. Name it `lab-app-data-log-consistent-001`. Do not include disks owned by others.
4. For the baseline exercise, **leave application-consistent mode disabled** to observe **group crash consistency**. Ensure the lab app is not writing critical data.
5. Submit and record `SnapshotGroupId`, timestamp, and each child `SnapshotId`.
6. Confirm the group and all child snapshots reach usable status without errors.
7. Restore **both disks** onto a separate recovery lab ECS; never pair a data disk from snapshot T0 with a live log disk at T1.
8. Inspect manifests/checksums/write markers on each filesystem and run the demo app or matching validator.
9. Record results: aligned capture timestamp, matched disk pairing, and app status (with crash consistency, plan for journal recovery).

**Never simulate data loss on a production database** solely to prove consistency. Design simulated workloads and isolated app-specific tests to verify transaction integrity.

### 10.3. Upgrading the exercise to application consistency

- Author dedicated pre/post scripts for the lab workload with mode `700`.
- Enable application-consistent mode in Advanced Settings subject to Cloud Assistant + RAM role requirements.
- Inspect Cloud Assistant results, tags, and detect any `FsConsistent:True` fallback.
- Compare restore verification between the crash-consistent group and application-consistent group.
- Confirm the app resumed writes after the post-hook with no indefinitely stalled requests.

**Key takeaway:** Cloud Assistant returning ExitCode 0 and `AppConsistent:True` confirms plugin execution succeeded; it **does not** replace restoring and validating business data.

## 11. API and Alibaba Cloud CLI: Intentional Snapshot Tracking

In multi-ECS environments, Alibaba Cloud CLI/SDKs enable automation. Commands below **illustrate ECS API syntax** and are not executed here; replace Regions/disk IDs/profiles and check CLI/version docs before use.

### 11.1. Creating a single-disk snapshot

```bash
aliyun ecs CreateSnapshot \
  --RegionId ap-southeast-1 \
  --DiskId d-REPLACE_WITH_LAB_DISK_ID \
  --SnapshotName lab-before-change \
  --profile lab-snapshot
```

A successful response returns `SnapshotId` and `RequestId`:

```json
{
  "SnapshotId": "s-examplelab001",
  "RequestId": "42A0C8FA-FAKE-4A10-B2DD-EXAMPLE12345"
}
```

**A successful API response only means the request was accepted**, not that application data is recoverable. Poll status via `DescribeSnapshots`, run restore drills, and validate.

### 11.2. Viewing snapshots of a disk

```bash
aliyun ecs DescribeSnapshots \
  --RegionId ap-southeast-1 \
  --DiskId d-REPLACE_WITH_LAB_DISK_ID \
  --profile lab-snapshot
```

Depending on snapshot/API type, fields such as `Status=accomplished`, `Progress=100%`, or `Available=true` carry different meanings. With ESSD instant access, usability can arrive **before full upload to OSS completes**, so DR runbooks must distinguish "usable now" from "fully protected off-disk."

### 11.3. Creating a snapshot-consistent group

Example **illustrative request shape** for operators comparing against `CreateSnapshotGroup` in SDKs:

```json
{
  "RegionId": "ap-southeast-1",
  "InstanceId": "i-REPLACE_WITH_LAB_ECS_ID",
  "Name": "lab-consistent-data-and-log",
  "DiskId": [
    "d-REPLACE_WITH_DATA_DISK_ID",
    "d-REPLACE_WITH_LOG_DISK_ID"
  ]
}
```

Do not assume every CLI accepts that exact JSON payload verbatim: `DiskId.N` uses flattened/array forms depending on SDK and CLI parser. `CreateSnapshotGroup` supports specifying an instance or a list of disk IDs, yet if `InstanceId` is provided, every `DiskId.N` must belong to **that exact instance**; never combine `DiskId.N` with `ExcludeDiskId.N`. For multi-ECS same-AZ groups, use supported API disk selection and **do not enable console application-consistent mode** beyond single-ECS scope.

Monitor via `DescribeSnapshotGroups`, `DescribeSnapshots`, and Cloud Assistant logs if app-consistent mode is enabled. Never treat a `Completed` snapshot group as DB-consistent if tags only say `FsConsistent:True` or the app lacks a quiesce protocol.

### 11.4. Automation needs idempotency and post-condition checks

- Log backup job ID, disk IDs, group ID, timestamp, and app version before submitting.
- Restrict snapshot creation to an approved allowlist/project set of disks.
- Use `ClientToken` on supported APIs to prevent duplicates on network retries.
- Implement backoff and quota checks; single disks have concurrent snapshot limits.
- Wait for final status, verify plugin tags/output, and alert on consistency fallback.
- Test disk creation and data reads outside production paths.
- Record status in backup inventory: **CREATED / SNAPSHOT_AVAILABLE / APP_CONSISTENCY_VERIFIED / RESTORE_VERIFIED** are distinct milestones.

## 12. Recovery: A New Disk Is Safer Than Destructive Rollback

### 12.1. Option A — Create Disk from Snapshot

**Recommended for validation, file extraction, and forensics:** create a **new** disk from the snapshot and attach it to a recovery ECS.

1. Select a snapshot in the right Region/timestamp and valid state.
2. In ECS console select **Create Disk from Snapshot**; pick an eligible disk category/size and the recovery ECS's AZ per service limits.
3. Attach the new disk to an **isolated recovery machine** with minimal RAM/SG; never connect production apps to unverified disks.
4. In Linux run `lsblk -f`, `blkid`, `findmnt` to check filesystem type before mounting.
5. Mount appropriately, preferring **read-only** to avoid altering evidence during analysis.
6. Verify checksums, files, database recovery/read-only queries, schema/app versions, and permissions.
7. Once data is verified, copy needed files or swap services per plan.
8. Detach/delete test disks/snapshots once reports are signed and retention policies permit, avoiding lingering new-disk fees.

**UUID warning:** a new disk created from a snapshot typically shares the **exact same filesystem UUID as the source disk**. Attaching both source and clone to the same Linux ECS can trigger conflicts or mount the wrong volume, especially with XFS. Using a separate recovery ECS is cleaner. If attaching to the same host is unavoidable, consult Alibaba Cloud's **UUID conflict** guide before changing UUIDs or passing special mount options; never blindly run `mkfs` or `xfs_admin -U generate` on an unverified disk.

### 12.2. Non-destructive observation commands

On the Linux recovery ECS:

```bash
# READ-ONLY information check; never format or mount read-write
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS
sudo blkid
findmnt -a
sudo fdisk -l
```

After identifying the exact disk/partition/RAID/LVM and filesystem type, choose appropriate read-only mount options; for example, **XFS** may need `ro,nouuid` when mounting a clone alongside a colliding UUID, while **ext4** may need `ro,noload` in forensic scenarios to avoid replaying the journal onto the volume. Options are not interchangeable across filesystems; verify OS docs and forensics plans before mounting.

### 12.3. Option B — Roll back the original disk

**Rollback destroys newer data.** ECS `Roll Back Disk` reverts the **original** cloud disk back to a snapshot of that exact disk:

- The snapshot must belong to the **original disk**, be eligible for rollback, and have no conflicting active snapshot tasks.
- If the disk is attached to ECS, the instance must be **Stopped** before rollback.
- For dynamic volumes, LVM/RAID, or multi-disk apps, stop all writers and use synchronized timestamps; never roll back one disk independently while sibling disks remain at newer states.
- Changes made **after the snapshot timestamp** are permanently lost on the rolled-back disk; take a snapshot of the current state before deciding.
- Copied or shared snapshots **cannot directly roll back the source disk** per API limits; you can create a new disk from a snapshot copy.
- After **replacing a system disk/OS image**, snapshots of the old system disk cannot roll back the new system disk; use disk/image creation and data extraction workflows instead.

**Risk example:** snapshotted at 02:00, rolled back at 15:00 loses all local changes from 02:00 to 15:00. If RDS still holds records up to 15:00, app files and DB diverge; plan replay/reconciliation or align services to an acceptable logical milestone.

### 12.4. Required rollback runbook

| Step | Prerequisite | Mandatory Evidence |
|---|---|---|
| Approval | RPO/RTO and loss of post-snapshot data accepted | Ticket/change/incident ID |
| Quiesce | No writers or requests hitting the disk | Service stop logs, health/queue draining |
| Preserve current state | Snapshot of current state or alternative backup if feasible | New snapshot ID, usable status |
| Select milestone | Snapshot matches exact disk and required consistency | Disk ID, timestamp, tags, group mapping |
| Stop ECS | Instance holding attached disk is `Stopped` | ECS status |
| Rollback | Exact disk, exact snapshot; approved | `RequestId`, snapshot ID, operation log |
| Startup | OS/filesystem mounts cleanly, matching app version | Boot logs, `fsck`/DB logs if needed |
| Verify app | Queries/file checksums/health and data reconciliation | Business test suite and metrics |
| Close | SLOs stable, alerts cleared, postmortem notes | Actual measured RTO/RPO record |

**Never practice rollbacks on production** just because the console button is available. Safe labs should use create-disk-from-snapshot while preserving the original disk.

## 13. Scheduled Automatic Snapshots and Retention

ECS **does not automatically back up cloud disks upon instance creation**. Configure an **Automatic Snapshot Policy** and bind it to the right disks or instances/tags per service rules.

### 13.1. Designing a policy

Example for a lab application:

| Component | Example | What to Verify |
|---|---|---|
| Scope | Data disk ID or instance tag `backup=daily` | Bound to right resources; no new disks missed |
| Schedule | Daily at 02:00 in policy timezone | Job actually runs; avoids peak I/O windows |
| Retention | 14 days | Sufficient error history; fits budget/compliance |
| Snapshot category | Standard/Archive where supported | Usability/restore time meets RTO |
| Cross-region copy | Enabled if DR in another Region is required | Bandwidth, storage, KMS, data residency |
| Reporting | Snapshot success/fail counts, latency, size | Alerting on missed runs |

Frequency, schedule, and retention must derive from business RPO/RTO. Scheduled snapshots are **block-level recovery points** and do not guarantee transaction-level consistency on heavily written DBs. For strict workloads, pair with app-consistent pre/post hooks or engine-native backups, and **verify actual tags**.

### 13.2. Instance-level snapshots and groups in 2026

Per 2026 ECS Automatic Snapshot Policy updates, when binding a policy at the **instance level** and all disks on the instance belong to the **ESSD family**, the system can create a **snapshot-consistent group** ensuring cross-disk crash consistency and time alignment. However:

- Never infer all automatic snapshot schedules are **application-consistent**; default is crash consistency / group alignment only.
- When disks do not qualify for groups, execution mechanics may differ; inspect snapshot listings and activity logs.
- Tag-bound policies can automatically pick up new disks per product rules, yet verify after attaching disks.
- Snapshot groups default to **permanent** retention with separate limits; monitor cost and cleanup. Do not assume a single-disk policy's 14-day retention automatically governs created groups unless supported.
- Changing an automatic snapshot policy's retention **usually does not retroactively alter older snapshots**; changes apply to snapshots created afterward.

### 13.3. Creating cross-region copies for DR

Copying snapshots to another Region supports recovery during source-Region outages. Watch for:

1. Select a **snapshot in a copy-eligible state**; do not assume copying a brand-new instant-access snapshot still uploading is always safe.
2. Cross-region copies incur **data transfer** and **target-Region storage** fees, plus potential KMS charges for encrypted copies.
3. The copy receives a **different snapshot ID** and cannot directly roll back the source disk in the original Region.
4. Copies generally do not inherit retention/tags unless configured via API/console workflows; manage lifecycles separately.
5. Verify **KMS key** availability and permissions to create disks/instances in the target Region during restore drills.
6. Having a copy in another Region does not automatically recreate VPC, DNS, SG, RAM, ECS images, RDS, or OSS—a full-system DR runbook is required.

## 14. Recovering Transactional Data: How to Verify Properly

### 14.1. Do not check mounts alone

A complete restore verification spans multiple layers:

| Layer | Question | Verification |
|---|---|---|
| Block/disk | Was the new disk created from the exact snapshot ID? | Disk status, size, AZ, snapshot source |
| Filesystem | Are mounts/FS checks safe? | File tree, filesystem logs, journal recovery |
| Files | Does content match expected version? | Checksums/manifests, file counts, metadata |
| DB | Did WAL/redo/transactions recover cleanly? | Engine startup/recovery logs, consistency checks |
| Application | Does Spring Boot start and read data error-free? | Readiness, API smoke tests, integration tests |
| Business logic | Do records/files/transactions reconcile? | Invariants, sums/counts, reconciliations |
| Security | Are secrets/keys/permissions valid? | RAM/OS permissions, TLS, key access |
| Operations | Were RPO/RTO met? | Incident timeline vs. time to service ready |

A self-managed MySQL instance that boots after crash recovery may still require checking **foreign keys, application invariants, replication offsets, and event/outbox completeness**. Never rely on `mysqlcheck` alone to declare all business data sound.

### 14.2. Lab file verification example

Before the snapshot, `/srv/snapshot-lab/manifest.txt` contains:

```text
release=before-snapshot
record=1001
```

After the snapshot, the source file changes to:

```text
release=after-snapshot
record=2002
```

After creating a **new disk from the earlier snapshot** and mounting it safely on a recovery ECS, the file on the recovery disk must read **`record=1001`**. If it still shows `record=2002`, verify you picked the right snapshot/disk, aren't reading the source mountpoint by mistake, haven't overwritten the clone post-restore, and didn't select a post-change snapshot.

A single-file test verifies **lab point-in-time restorability**, not ACID multi-disk database or distributed-system recovery.

## 15. Snapshot Security: RAM, Encryption, Lock, and Retention

### 15.1. Separating RAM permissions by duty

Snapshots can hold **credentials, PII, SSH keys, tokens, database files, and configs** from the disk. Anyone permitted to **Create Disk from Snapshot** or copy/share snapshots can access sensitive data if permissions and encryption are lax.

- Separate **backup operator** (create/list snapshots) from **restore operator** (create disk/mount/rollback) and **snapshot admin** (delete/share/copy).
- Scope RAM resources by disk/instance/snapshot IDs or tags where supported by APIs; consult each API's authorization table.
- Restrict `ecs:DeleteSnapshot`, `ecs:DeleteSnapshotGroup`, `ecs:RollbackDisk`, `ecs:CopySnapshot`, and disk attach rights strictly to those who need them.
- Require MFA/approval for rollbacks and backup deletion, audited via ActionTrail.
- Never embed long-lived AccessKeys in snapshot shell scripts; use RAM roles/STS temporary credentials.
- Regularly audit who has permission to **share snapshots** to external accounts.

Illustrative role permission outline (not a ready-to-use RAM policy):

```text
Backup role:
  ecs:CreateSnapshot
  ecs:CreateSnapshotGroup
  ecs:DescribeSnapshots
  ecs:DescribeSnapshotGroups

Restore role (requires separate approval):
  ecs:CreateDisk
  ecs:AttachDisk
  ecs:RollbackDisk

Admin/delete role (strictly restricted):
  ecs:DeleteSnapshot
  ecs:DeleteSnapshotGroup
  ecs:CopySnapshot
```

Action lists must be checked against **Resource types and dependent actions** in ECS RAM Authorization docs. For the app-consistent snapshot plugin, the ECS **instance RAM role** requires specific Cloud Assistant/snapshot API permissions per documentation; never grant account-wide admin just to silence plugin errors.

### 15.2. Encryption and KMS

For encrypted cloud disks/snapshots:

- Check KMS requirements when copying, creating disks from snapshots, or restoring to another Region.
- Key access and KMS lifecycle directly govern recoverability; losing the key can make encrypted copies **unreadable**.
- Practice restoring using the real target roles/keys in an isolated environment to confirm DR viability.
- Account for KMS fees, key rotation rules, cross-account grants, and data residency rules.

Never dump sensitive data into unencrypted snapshots and share them widely just to speed up testing.

### 15.3. Snapshot lock, deletion, and ransomware risks

Alibaba Cloud supports **Snapshot Lock** to reduce deletion risk during attacks or human error, per available product modes/capabilities. Still:

- Locks, backup account isolation, and cross-region copies serve different goals and should work together.
- Deleting a snapshot group can **delete all snapshots inside the group**, unrecoverably after deletion. Never treat delete as casual cleanup without checking inventory first.
- When auto-deleting snapshots on disk release is enabled, understand the impact during ECS release or system disk replacement.
- Maintain at least one backup/replica under separated administrative control when high tamper resistance is required.
- Run periodic restore drills to confirm keys and data remain usable.

## 16. Snapshot Monitoring and Cost Control

### 16.1. Minimum metrics

| Metric / Event | Meaning | Alert |
|---|---|---|
| Snapshot task failed | Failed to capture a new recovery point | Alert immediately if nearing RPO breach |
| Snapshot too old | No recent usable recovery point | Alert by RPO minus buffer |
| App-consistent failed/fallback | Fell back to filesystem-consistent | Raise severity for ACID workloads |
| Cloud Assistant pre/post non-zero exit | App may still be paused/frozen | Immediate alert + recovery runbook |
| Snapshot group missing disks | Data and WAL not aligned | Reject backup group |
| Prolonged snapshot upload | Off-disk DR protection incomplete | Track until fully uploaded |
| Restore drill failed | Backup exists yet cannot recover | Do not mark VERIFIED; investigate |
| Abnormal snapshot size growth | Heavy block churn, changed retention, uncleaned snapshots | Audit cost and write amplification |
| Policy/delete/share modifications | Config or security risk | ActionTrail, IAM review |
| Retention/lock nearing expiry | Risk of losing recovery points | Review against policy |

A dashboard should display: disk ID, instance ID, AZ, snapshot type, consistency level, snapshot timestamp, available/upload state, last restore-tested date, owner, retention, encryption, RPO, and alerts.

### 16.2. How are snapshots billed?

Snapshot storage is typically billed by **actual stored snapshot data size** and **retention duration**, varying by Region and standard/archive tier. Incremental snapshots save space over full captures every run, yet:

- High block churn still grows the snapshot chain.
- Long retention holds many block versions; fees continue even if ECS is stopped or disks undergo other lifecycle changes.
- **Snapshot-consistent groups** carry no extra group fee, yet **individual snapshots inside still incur storage charges**; permanent-retention groups need controlled cleanup.
- **Cross-region copies** incur target-Region storage and data transfer fees, plus potential KMS fees.
- **Restore tests** spin up new disks and sometimes recovery ECS instances, incurring disk/compute charges until released.
- Never assume "snapshot of a 100 GiB disk" always bills for 100 GiB: cost depends on changed blocks/snapshot chains and service billing deductions.

### 16.3. Estimation example with clear assumptions

Suppose **for calculation practice**, average actual snapshot data stored over a month is **150 GiB** at a hypothetical rate of **0.08 USD/GiB-month**. Simple estimated storage fee:

```text
150 GiB × 0.08 USD/GiB-month = 12 USD/month
```

**This is not an Alibaba Cloud unit price for any Region.** Obtain real standard/archive snapshot pricing, billing methods, dates, and actual sizes from the billing console before budgeting. Do not add "128 disks/256 TiB" as usage—those are **maximum quotas**, not prices or guaranteed allocations.

Before shortening retention from 30 days to 7 days, review RPO/RTO and compliance rules; minor savings are pointless if the business loses required recovery points.

## 17. Troubleshooting: Snapshot Created Yet Restore Fails

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Single-disk snapshot completes yet app fails | Unflushed RAM data, torn transaction, logs on another disk | Check consistency level and disk map; use app-consistent group/DB backup |
| Data and WAL out of sync | Disks snapshotted at different timestamps | Same-AZ snapshot-consistent group + workload quiesce |
| Cloud Assistant plugin errors | Agent not `Normal`, RAM role missing perms, unsupported OS/disk | Inspect task ExitCode and ECS logs; don't just click retry |
| Snapshot tagged `FsConsistent:True` | Missing/broken Linux scripts, Windows VSS writers disabled/failing | Check plugin logs, `700` permissions, VSS writers, and config |
| App remains stopped after pre-hook | Post-hook failed, timed out, or service failed to start | Recovery runbook, service logs, controlled restart |
| Group cannot include a disk | Different AZ, multi-attach enabled, unsupported cloud disk type | Verify ESSD category/AZ/attach/limits |
| Snapshot group succeeds yet DB restore fails | Crash consistency is not application consistency | Check engine backup/checkpoint/WAL; re-test with quiesce |
| Cloned disk fails to mount on original ECS | Duplicate filesystem UUID | Use isolated recovery ECS or follow UUID change/mount docs |
| Rollback rejected | ECS not `Stopped`, snapshot from different disk, busy snapshot | Check prerequisites and disk lineage |
| New files lost after rollback | Expected behavior of rolling back to past state | Trigger restore plan / recover newer data from other backups |
| Cloned from snapshot copy yet cannot roll back source disk | Copy has new ID/different source lineage | Create Disk from Snapshot instead of rolling back source |
| Cross-Region DR unreadable | Snapshot not copied, missing KMS key/role, or upload incomplete | Check copy status, IAM/KMS, Region/zone |
| Automatic snapshots not running | Policy not bound to right disk/instance, quota, resource state | Audit policy bindings, task history, alerts |
| Snapshot cost spikes | Permanent retention, uncleaned groups, high block churn | Track Snapshot Size/Cost Center; apply lifecycle rules |
| Snapshot deleted or shared to wrong account | Overly broad RAM delete/share rights, no lock/audit | Check ActionTrail, privilege separation, policies, snapshot lock |

**Investigation order:** verify disk/instance/Region → snapshot/group status → **consistency level + tags + pre/post logs** → restore test to a new disk → filesystem/DB/app/transaction validation → monitor cost/retention. Never attempt to fix production by rolling back before knowing the backup timestamp and how much recent data will be lost.

## 18. Comprehensive Lab: Restoring an Application From Disk Snapshots

**Scenario:** a team deploys an internal document management Spring Boot app on Linux ECS. The machine has two ESSDs: `/srv/uploads` (files) and `/srv/index` (metadata/index), while user accounts reside in RDS and published documents have OSS copies. Operations needs to back up before an upgrade and prove recoverability.

### Tasks

1. **Inventory:** tabulate all data sources and identify which disks, RDS, and OSS require independent backups.
2. **SLO:** propose suitable RPO and RTO; illustrate the risk when a scheduled automatic snapshot job misses a run.
3. **Consistency:** explain why two sequential single-disk snapshots are insufficient for data spanning two ESSDs.
4. **Lab:** create a snapshot-consistent group for two same-AZ ESSDs; verify ESSD eligibility, multi-attach off, and Cloud Assistant if using app-consistent mode.
5. **Application hooks:** build dedicated pre/post scripts for the demo workload, recording quiesce state, timeouts, and post-hook failure recovery.
6. **Log evidence:** record group ID, each snapshot ID, timestamps, `AppConsistent`/`FsConsistent` tags, and Cloud Assistant exit status.
7. **Mutate data:** update manifest/checksums on lab disks post-snapshot to establish clear before/after milestones.
8. **Restore:** create **two new disks** from the same group's snapshots and attach them to a recovery ECS; never roll back production disks.
9. **Validate:** verify filesystems, file checksums, index mapping, Spring Boot readiness, and version reconciliation with RDS/OSS.
10. **Skew awareness:** simulate what happens conceptually if uploads restore to T0 while index stays at T1, describing the violated invariant (do not run on live data).
11. **Security:** design RAM roles separating snapshot creation, restore, and delete/share; verify encryption/KMS and ActionTrail.
12. **DR:** propose cross-region copy if RPO/RTO/geography demands it, listing which data and configs ECS snapshots still do not cover.
13. **Cost:** choose retention, calculate storage and recovery ECS/disk cost with cited assumptions; clean up group/clones under approval.
14. **Handover:** write a recovery runbook specifying approval gates, instance stops, restore type, and completion criteria.

### 18.1. Test matrix

| Test | Condition | Expected |
|---|---|---|
| T1 | Single disk snapshot on running ECS | Created if disk valid; **crash-consistent** by default |
| T2 | Two single snapshots at different times | Must not be called a consistent group |
| T3 | Two same-AZ ESSDs, multi-attach off | Eligible for snapshot-consistent group |
| T4 | Two disks in different AZs | **Cannot** join the same snapshot-consistent group |
| T5 | Unsupported local/elastic ephemeral disk | Cannot create ECS cloud disk snapshot |
| T6 | Linux application-consistent, valid scripts | Plugin can produce **`AppConsistent:True`** per prerequisites |
| T7 | Linux missing script / wrong permissions | May fall back to **`FsConsistent:True`**; requires alert |
| T8 | Windows with VSS writers disabled | Must not assume application-consistent |
| T9 | Disk snapshotted at T0, file edited after T0 | Clone from snapshot reflects T0 content |
| T10 | XFS clone and source share UUID | Mount conflict possible; must handle properly |
| T11 | Roll back source disk while ECS is Running | Ineligible; must stop ECS first |
| T12 | RDS/OSS change after ECS snapshot | Not automatically rolled back to ECS disk milestone |
| T13 | Group tagged app-consistent yet app fails smoke test | Backup **not VERIFIED**; investigate |
| T14 | New snapshot exists yet upload incomplete | Note instant access and real DR limits |
| T15 | 6h automatic snapshot misses one run | Effective RPO can exceed 6h |
| T16 | Cross-region snapshot copy missing KMS permissions | Restore blocked even though copy exists |
| T17 | Deleting a snapshot group containing key snapshots | Risk of deleting all snapshots inside the group |
| T18 | Successful restore test on recovery ECS | Documented checksums, app health, and RTO timeline |

### 18.2. Report template

```text
Region/AZ: [Lab Region/AZ]
Source ECS: [Lab instance ID]
Disk mapping:
  data  -> [disk ID] /srv/uploads [filesystem]
  index -> [disk ID] /srv/index   [filesystem]

Snapshot group: [group ID]
Child snapshots: [data snapshot ID], [index snapshot ID]
Requested at / available at / upload finished at: [timestamps]
Expected consistency: crash / file-system / application
Observed tags: AppConsistent/FsConsistent (if plugin used)
Cloud Assistant pre/post exit: [status]
Application resumed after capture: PASS/FAIL
Restore method: new disks on isolated recovery ECS
Checksums and app readiness: PASS/FAIL
RDS and OSS restore plan: [separate native mechanisms]
RPO measured: [time since latest verified backup]
RTO measured: [incident start -> application ready]
Retention/copy/KMS/access: [policy]
Cost estimate/cleanup owner: [team or role]
```

**Never store** passwords, private keys, RAM AccessKeys, tokens, customer data, or sensitive file copies in reports. In real labs, use dummy data in an approved Region.

### 18.3. Self-check questions

1. **Is a single-disk snapshot taken while ECS is Running application-consistent by default?** No, it is crash-consistent by default.
2. **What does a snapshot group solve?** Capturing multiple eligible disks at the exact same timestamp; it does not understand application transactions.
3. **Why is `sync` insufficient to guarantee MySQL transaction consistency?** Apps/DBs still have buffers, WAL, transactions, locks, and engine-specific multi-disk state.
4. **Can you create an application-consistent group spanning multiple ECS instances across two AZs?** Not in current ECS console mode; groups also require all disks in the same AZ.
5. **What does Linux application-consistent mode use?** Cloud Assistant + instance RAM role + pre/post scripts at proper paths/permissions and suitable quiescing.
6. **What does Windows application-consistent mode use?** VSS and writers, subject to supported OS/Cloud Assistant/disk prerequisites.
7. **Does `FsConsistent:True` mean an app database is consistent?** No.
8. **What error can happen when cloning a disk from a snapshot and attaching it to the same host?** Duplicate filesystem UUID or misidentifying/mounting the wrong disk.
9. **Does rolling back the original disk preserve changes made after the snapshot?** No. Newer data after the timestamp is lost on the rolled-back disk.
10. **Do ECS snapshots protect RDS and OSS?** No; use each service's native mechanisms.
11. **Does a 6-hour schedule guarantee RPO is always 6 hours?** No; requires snapshots to succeed/be usable and failed jobs to alert.
12. **How long is a snapshot-consistent group retained by default?** Permanently per current docs, requiring cost tracking and controlled deletion.
13. **Can a snapshot copied to another Region directly roll back the original disk?** No; create a disk from the copy or follow the appropriate recovery workflow.
14. **Why does "Available" not always mean full data upload has finished?** ESSD instant access allows early use while background upload continues.
15. **When is a backup considered trustworthy?** When data scope, consistency level, snapshot state, and an **actual restore test** all pass.

## 19. Official Alibaba Cloud Documentation

The sources below verify operations, API conditions, and product behavior by Region/version. Alibaba Cloud updated ECS Snapshot limits in 2026; before production deployment, check latest documentation, IAM policies, and current pricing:

1. [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview): snapshots, backups, data scope, snapshot lifecycle.
2. [ECS — How snapshots work](https://www.alibabacloud.com/help/en/ecs/user-guide/how-do-snapshots-work): incremental block snapshots, OSS-managed storage, and snapshot chains.
3. [ECS — Manually create a single snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot): creating system/data disk snapshots; crash-consistent default.
4. [ECS — Create a snapshot consistency group](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot-consistent-group): same-AZ, ESSD, 128 disks/256 TiB, multi-attach, and retention.
5. [ECS — Snapshot-consistent group overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-consistency-group-overview/): consistency levels, limits, and group operations.
6. [ECS — Create application-consistent snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-application-consistent-snapshots-in-the-ecs-console): Linux pre/post scripts, Windows VSS writers, Cloud Assistant, RAM role, tags.
7. [ECS — MySQL application-consistent snapshots best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/best-practices-for-creating-application-consistent-snapshots-for-a-linux-instance-on-which-mysql-is-deployed): quiesce examples for self-managed MySQL on ECS.
8. [ECS — Automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/automatically-create-snapshots/): schedules, retention, continuous protection.
9. [ECS — Set automatic snapshot policy for an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/apply-an-automatic-snapshot-policy-to-the-instance): tag/instance binding and automatic snapshot groups with ESSDs.
10. [ECS — Roll back a disk](https://www.alibabacloud.com/help/en/ecs/user-guide/roll-back-a-disk-by-using-a-snapshot): ECS stop prerequisite, snapshot/disk lineage, and data-loss risks.
11. [ECS — Change disk UUID](https://www.alibabacloud.com/help/en/ecs/user-guide/modify-the-uuid-of-a-disk): UUID conflicts when mounting cloned disks.
12. [ECS — Snapshot instant access](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-or-disable-the-instant-access-feature): early snapshot usage and limits during source Zone outages.
13. [ECS — Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot): cross-region copy, encryption, KMS, and fees.
14. [ECS — Optimize snapshot costs](https://www.alibabacloud.com/help/en/ecs/user-guide/reduce-snapshot-fees): incremental storage, retention, archives, snapshot costs.
15. [ECS API — CreateSnapshot](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsnapshot): `DiskId`, `SnapshotName` parameters and `SnapshotId` response.
16. [ECS API — CreateSnapshotGroup](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsnapshotgroup): `InstanceId`, `DiskId.N`, same-AZ, and disk category rules.
17. [ECS API — DescribeSnapshotGroups](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describesnapshotgroups): monitoring snapshot group status.
18. [ECS API — DescribeSnapshots](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describesnapshots): status, progress, snapshot size, and retention.

**Conclusion:** ECS snapshots are a powerful block storage recovery tool when properly configured, yet **application consistency must be explicitly designed and proven**. Select the exact disk/set of disks, quiesce per application when needed, record statuses/tags, set retention and standby copies, and **practice restores in an isolated environment**. The ultimate goal is not the number of snapshots created, but the ability to return the **application and business data** to a sound state within committed RPO/RTO.
