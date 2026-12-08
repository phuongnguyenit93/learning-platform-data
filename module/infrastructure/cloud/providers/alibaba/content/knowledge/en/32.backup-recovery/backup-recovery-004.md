# Backing Up ECS, NAS, and Application Data

> **Chapter:** Backup and Recovery  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — operating applications on Alibaba Cloud, from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integrations; ensuring security, scalability, observability, and cost control.  
> **Scope:** Designing and practicing data protection on **Elastic Compute Service (ECS)**, **File Storage NAS**, and Java/Spring Boot application data using **Cloud Backup**, snapshots, retention policies, and recovery drills. Paths, durations, identifiers, and thresholds in examples are illustrative; verify actual regions, disk types, editions, and account permissions.

Backup is more than creating a file or turning on a snapshot schedule. When an ECS instance fails, a NAS directory is deleted, a user overwrites data, or ransomware encrypts files, operations teams must know **what to restore, to which point in time, how much data can be lost at most, and how long it takes for the application to work again**. More importantly, not all data resides on ECS disks: an application may store files in NAS, orders in ApsaraDB RDS, documents in OSS, and job state in queues.

A sound strategy clearly defines **data sources**, **consistency boundaries**, **recovery point creation**, **storage repositories**, **access controls**, and **proof of recoverability**. A backup job reporting `Completed` does not prove the application recovers with accurate business state.

## 1. Learning Objectives and Running Scenario

After this lesson, learners will be able to:

1. Distinguish **ECS disk snapshots**, **snapshot consistency groups**, **Cloud Backup ECS Instance Backup**, **ECS File Backup**, and **NAS Backup**.
2. Define RPO, RTO, retention, and consistency levels (crash-consistent, file-system-consistent, application-consistent) per business need.
3. Create protection policies for ECS instances/disks or directories with schedules, status checks, recovery points, and standby replication.
4. Configure Cloud Backup for **General-purpose NAS** and understand its limits: backups preserve files, without automatically rebuilding all file system/mount target settings.
5. Coordinate snapshot/file backups with dedicated mechanisms for RDS/DBs, object storage, transaction logs, queues, and Java apps.
6. Perform restores into isolated environments and verify integrity, access permissions, database/schema, file links, and business flows.
7. Design RAM privilege separation, KMS encryption, backup immutability where supported, alerting, and cost estimation.

**Scenario:** A Java/Spring Boot application `orders-api` runs on two ECS instances behind an ALB. Hosts store the JAR, runtime config, and a `/var/lib/orders/cache` directory on a data disk. Invoices and user files reside on General-purpose NAS mounted at `/mnt/orders-share`; orders live in ApsaraDB RDS MySQL. The team must recover after: (a) accidental deletion of invoice files, (b) ECS disk failure, (c) a bad app deployment corrupting data, or (d) a full region disruption.

**First rule:** Never rely on a single ECS backup to implicitly protect external NAS/RDS/OSS. Each storage type has its own backup plan and restore contract.

## 2. Defining RPO, RTO, and Protected Data Correctly

### 2.1. Terms You Must Not Confuse

| Term | Meaning | Example |
| --- | --- | --- |
| **RPO — Recovery Point Objective** | Maximum permissible data loss measured backward from incident time to recovery point | A 1-hour RPO means accepting at most roughly 1 hour of lost changes |
| **RTO — Recovery Time Objective** | Maximum permissible time to restore functionality to an acceptable level | Order API must function again within 2 hours |
| **Backup window** | Time window/slot during which backup jobs run | Runs at 02:00 and expected to finish before 04:00 |
| **Retention** | How long recovery points are retained | 7 days, 30 days, or months depending on data type |
| **Recovery point** | Data state selectable for restoration | Backup record from 01:00 on Nov 29 |
| **Consistency** | Whether data within a recovery point reflects a mutually valid state | DB transactions/WAL and attached files align |
| **Backup success** | Tool finished creating the backup point | Does not automatically mean files are readable or app boots |
| **Restore verification** | Proof that data and services were restored accurately | Checksums, file counts, DB checks, API smoke tests |

RPO is a **business objective**, not a guarantee achieved simply by setting a schedule. With 4-hourly backups, actual RPO can be worse than 4 hours if jobs run long, fail, or replicate slowly. RTO must include **detection + decision + provisioning + restore + verification + traffic cutover**, not just file download duration.

### 2.2. Building a Data Matrix Before Configuring

| Data / Object | Location | Change Rate | Illustrative RPO | Illustrative RTO | Protection Approach |
| --- | --- | --- | --- | --- | --- |
| OS and ECS config | ECS system disk | Few times a week | 24 hours | 2 hours | ECS instance backup/image and IaC |
| Local business files | ECS data disk | Per task | 1 hour | 2 hours | ECS disk/instance backup or ECS file backup; pick one clear plan |
| Invoices and uploads | General-purpose NAS | Continuous | 1 hour | 4 hours | Cloud Backup NAS + app-maintained index/manifest |
| Order data | RDS MySQL | Continuous transactions | 5 minutes | 1 hour | Appropriate RDS backup/PITR, **independent** of ECS backup |
| Application logs | SLS | Continuous | Per audit requirements | Per lookup needs | SLS retention/export per policy |
| Release image/JAR | ACR/Artifact repo | Per release | Per release | Tens of minutes | Registry/artifact retention + Git manifests |
| Events on queue | Message service | By load | Per business contract | Per backlog SLA | Durability, retry/DLQ, replay/idempotency; do not assume file backup |

Matrix values are hypothetical for practice. A 5-minute DB RPO typically requires log-based PITR or RDS-specific features and **cannot be promised via periodic ECS snapshots**. A system spanning multiple related stores must evaluate **overall RPO**: restoring DB and NAS to incompatible timestamps causes business inconsistency even when each individual backup succeeded.

### 2.3. Drawing Data Consistency Boundaries

~~~mermaid
flowchart LR
    U["User"] --> ALB["ALB"]
    ALB --> A["ECS: orders-api Java"]
    A --> D["ECS system/data cloud disks"]
    A --> N["General-purpose NAS: invoices"]
    A --> R["RDS: orders database"]
    A --> Q["Message service: order events"]
    D --> BD["Cloud Backup ECS / disk snapshots"]
    N --> BN["Cloud Backup NAS"]
    R --> BR["RDS managed backup / PITR"]
    Q --> BQ["Queue retention / DLQ / replay plan"]
    A -. "Git, image, IaC" .-> CD["Release/configuration recovery"]
    BD --> DR["Recovery runbook"]
    BN --> DR
    BR --> DR
    BQ --> DR
    CD --> DR
~~~

This is a **logical architecture**: no single button in Cloud Backup captures an atomic transaction across ECS, NAS, RDS, and message queues simultaneously. Restoring accurate business state requires transaction IDs, manifests, logs, or purpose-built quiesce/drain/maintenance procedures.

## 3. Selecting the Right Backup Tools on Alibaba Cloud

### 3.1. Distinct Protection Mechanisms

| Option | Protection Scope | Mechanism | Typical Recovery | Important Caveats |
| --- | --- | --- | --- | --- |
| **ECS disk snapshot** | One cloud disk | Block-level snapshot, crash-consistent as supported | Create disk from snapshot or roll back disk | Does not capture other disks/NAS/RDS automatically |
| **Snapshot consistency group** | Multiple eligible cloud disks | Coordinated point-in-time snapshots, crash-consistent group | Restore corresponding disks | Disk type/zone limits; application consistency conditional |
| **Cloud Backup ECS Instance Backup** | ECS instance and selected disks | Agentless snapshot orchestration, policy/recovery-point management | Restore instance, clone instance/disk | Consistency mechanism depends on disk type |
| **Cloud Backup ECS File Backup** | Selected directories/files on ECS | Backup client + vault, file- and policy-based | Restore files/folders to original/new ECS | Does not create bootable images; must protect actively written data |
| **Cloud Backup NAS Backup** | Supported NAS directories and files | File-level scanning and backup | Restore to original or new NAS | Does not recreate mount targets or file system settings |
| **ECS custom image** | OS/config template and supported disks | Creates image and associated snapshots | Launch new instance from image | Useful for environment recovery; does not replace frequent DB/file backups |
| **RDS managed backup/PITR** | Databases on RDS | Backups and logs per supported engine/tier | Point-in-time RDS/database restore | Not captured by ECS snapshots |
| **OSS versioning/backup** | Objects and object versions | Object versioning / dedicated backup | Restore object/version | Separate from NAS and ECS; configured independently |

**Avoid running Cloud Backup ECS Instance Backup and ECS Disk Snapshot Service simultaneously on the same disk under two conflicting schedules**: Cloud Backup documentation warns against concurrent use of both methods on the same cloud disk. Designate one primary schedule owner, or coordinate explicitly after reviewing product guidance.

### 3.2. Crash-Consistent, File-System-Consistent, and Application-Consistent

- **Crash-consistent:** Equivalent to sudden power loss at the snapshot instant. Data written to disk is captured; apps/DBs may need to replay journals/transaction logs on startup.
- **File-system-consistent:** Filesystem flush/quiesce leaves metadata and filesystem structures cleaner, but **does not** guarantee DB transactions or multi-service state align logically.
- **Application-consistent:** Applications/databases coordinate to flush or freeze writes cleanly; requires supported tools/hooks, snapshot timing, and reliable resume logic.

For example, if a Java process writes a JSON file in multiple steps while a snapshot executes, a crash-consistent copy may contain a half-written file. Even if the filesystem mounts cleanly after restore, the JSON parser can fail. Reliable backups require applications to write via **temp file + flush + atomic rename on the same filesystem** where appropriate, or emit manifests/checksums after commit.

### 3.3. Do Snapshots Replace Backups?

Snapshots stored within the same protection scope/privileges should not be treated as a complete strategy against all data loss. Defending against operator error, ransomware, account deletion, or region outages requires:

1. Schedules retaining multiple recovery points (not just the latest).
2. Permissions to delete backups or disable schedules separated from production write access.
3. Independent/cross-region or cross-account copies where supported.
4. Encryption and KMS keys accessible at recovery time.
5. **Restore drills** to isolated targets with measured actual RPO/RTO.
6. Immutability policies (where source/vault/region support them), without assuming every snapshot is immutable.

## 4. Designing Policies Around Risk and Lifecycle

### 4.1. What Must a Backup Policy Describe?

| Element | Design Question | Illustrative Value |
| --- | --- | --- |
| Scope | Which disks/instances, NAS file systems, directories are protected? | ECS `orders-app-01`; NAS `/invoices` |
| Schedule | Frequency, timezone, start time, and interval | Every 4 hours, explicit timezone |
| Retention | How long are recovery points kept? | Latest 7 days + longer-term points if needed |
| Vault/target | Stored in snapshot service or which Cloud Backup vault? | Vault with KMS and proper owner |
| Consistency | Need app hooks/VSS/quiesce or crash-consistent only? | App snapshots for eligible self-managed DBs |
| Replica/DR | Off-region/off-account copies? | Replication vault/snapshot as supported |
| Immutability | Lock policy against premature deletion? | Enabled for supported sources and policy types |
| Health alerts | Alert on backup fail, overdue, or missing recovery point? | Notify storage/on-call team |
| Restore owner | Who may pick points, spin up new instances/disks, and test? | SRE + DB/app owner |
| Test cadence | Periodic restore drills? | Quarterly for critical services |

An example YAML **internal policy** (not a Cloud Backup API schema):

~~~yaml
backup_contract:
  service: orders-api
  environment: production
  timezone: Asia/Ho_Chi_Minh

  datasets:
    - id: ecs-runtime-disks
      source_type: ecs-instance
      source_ref: "i-example-orders-app-01"
      schedule: "every-6-hours"
      retention_days: 14
      consistency: "crash-consistent"
      restore_strategy: "clone-to-isolated-subnet"

    - id: nas-invoice-files
      source_type: general-purpose-nas
      source_ref: "example-nas-file-system-id"
      include_paths: ["/invoices"]
      schedule: "every-hour"
      retention_days: 30
      restore_strategy: "restore-to-new-nas"

    - id: orders-database
      source_type: apsaradb-rds-mysql
      source_ref: "rm-example-orders"
      mechanism: "rds-managed-backup-with-pitr"
      restore_strategy: "restore-to-new-db-for-verification"

  recovery_objectives:
    rpo: "as-defined-per-dataset"
    rto: "4-hours-end-to-end"
  owner_team: "commerce-platform"
  drill_interval: "quarterly"
~~~

Do not import this YAML into the Cloud Backup console. It represents a contract between application teams, cloud operations, and data owners. If critical data requires a **1-hour** RPO, a 6-hour ECS schedule is inadequate; derive schedules and tools from the **data points needing protection**, not a one-size-fits-all template.

### 4.2. Retention Is More Than a Day Count

A typical design retains frequent recent points for immediate errors, daily points for a month, and monthly points for several quarters. Policies must weigh:

- High data churn → snapshot/backup size grows, and older points omit newer states.
- Investigation/compliance needs → may require longer retention and separate delete permissions.
- Ransomware may go undetected initially → with only 3-day retention, clean points may expire before discovery.
- Valid data erasure requests → must be balanced against backup retention, legal holds, and data governance workflows.
- Asynchronous replication → standby region copies may lag and cannot promise source RPO unless measured.

### 4.3. Using 3-2-1 as a Verification Principle

**3-2-1** commonly means three copies of data, across at least two storage media types, with one off-site. In cloud infrastructure, never mechanically interpret two snapshots in the same account/region as fulfilling the principle. Prioritize **independent failure domains, admin privileges, deletion boundaries, and restorability**.

For critical services, add targets for **one immutable/deletion-resistant copy** and **one verified restore**, because copy count means nothing if the KMS key is lost or the app cannot consume the data.

## 5. Instance-Level ECS Backup with Cloud Backup

### 5.1. Mechanism and Limits

**Cloud Backup ECS Instance Backup** uses Alibaba Cloud's Snapshot Service to create ECS-level recovery points. It is an **agentless backup based on disk snapshots**, unlike file backup which requires a client.

Per ECS Instance Backup documentation updated in 2026:

- Each instance backup point organizes snapshots of selected cloud disks.
- If **all** eligible cloud disks are **ESSDs**, Cloud Backup can use a snapshot consistency group to create a coordinated **crash-consistent instance backup**; certain configurations support **Application Consistent Backup** when prerequisites are met.
- If the instance includes non-ESSD disks, Cloud Backup snapshots each disk individually; exact capture timestamps can drift, so **cross-disk consistency is not guaranteed**.
- **Local disks/ephemeral storage** are not protected like standard cloud disks; check source and ECS instance family. Mounted NAS, RDS, and OSS are likewise excluded from system/data cloud disk snapshots.
- The first backup in a plan is full; subsequent ones can be incremental per product mechanics, still requiring an intact recovery chain to restore.

**Before choosing an approach:** list disk IDs, disk types, mount points, filesystems, active writers, and consistency needs. If transactional data spans two disks without group consistency, coordinate at the application layer or use DB-level backups.

### 5.2. Creating an ECS Instance Backup Plan

Steps in the Cloud Backup console (menu names may vary by UI version):

1. Activate **Cloud Backup** and **ECS Snapshot Service** as required; verify regional support and necessary service-linked roles/RAM permissions.
2. Go to **Cloud Backup → Backup → ECS Instance Backup** and select the instance's region.
3. Choose the ECS instance/disk scope; verify disk types, instance state, stateful data, and any existing backup plans.
4. Create a **backup policy** or plan specifying schedule, retention, encryption, replication choices, and immutability if available.
5. If an **Application Consistent Backup** option appears, enable it only after verifying all ESSD, Cloud Assistant, OS, and script/VSS prerequisites; flipping a toggle is not enough.
6. Attach the policy to the instance, trigger an initial run if needed, monitor `Backup Status` to `Completed`, and check recovery points in history.
7. Confirm the cloud disk list inside the recovery point, achievable consistency, and expected actual RPO.
8. Perform a test restore/clone to a new instance in an isolated subnet; never treat "backup finished" as final acceptance.

Cloud Backup can **clone an instance**, **restore an instance**, or **clone a disk** from a recovery point. If the source instance has already been released, cloning a new one is the appropriate path instead of in-place restore.

### 5.3. Restoring an ECS Instance: In-Place or Clone?

| Option | When Appropriate | Risks / Prerequisites |
| --- | --- | --- |
| **Restore original instance** | ECS still exists and must revert to a recovery point | Overwrites current disk state; preserve newer data beforehand |
| **Clone new ECS instance** | Forensics, testing, region migration, or original instance gone | Incurs new ECS charges; network/IP/SG, identity, and DNS may differ |
| **Clone new disk** | Only need to read/copy certain files or attach a copy to a test host | Avoid mounting and overwriting live data accidentally; verify partitions/FS |
| **Cross-zone/cross-region recovery** | Zone/region outage or building a DR site | Requires prior replication, target keys/quotas, and per-source limits |

**Safety recommendation:** Without an urgent hot-recovery requirement and when RTO allows, start with a **new clone in an isolated subnet**; read and validate data before cutover. When an original restore would overwrite data, take a preservation snapshot/backup first and obtain data owner approval.

### 5.4. Application-Consistent ECS Snapshots

Distinguish **snapshot consistency groups** from **application consistency**:

- A snapshot consistency group coordinates snapshot timestamps across supported disks; **it does not flush all DB/app buffers automatically**.
- ECS application-consistent snapshots require compatible disks, OS, Cloud Assistant, and permissions. On **Linux**, custom pre/post scripts follow the product contract; on **Windows**, VSS writers may be used. Per ECS docs, Linux custom scripts are customer-authored and Alibaba Cloud **does not guarantee** application consistency if scripts fail to execute properly.
- On Linux, misconfigured scripts may leave the snapshot merely **file-system-consistent**; never claim a valid transactional DB capture without verification.
- Snapshot consistency group constraints include supported ESSD series, same zone, no multi-attach, and no local/ephemeral disks. Application-consistent snapshots impose stricter constraints, requiring eligible ESSDs on the same ECS instance.

A conceptual application coordination flow:

~~~mermaid
sequenceDiagram
    participant Job as Backup scheduler
    participant App as Java/DB workload
    participant Disk as ECS cloud disks
    participant Snap as Snapshot service
    Job->>App: Announce backup / quiesce window
    App->>App: Pause writers, flush, checkpoint
    App-->>Job: Ready for consistent capture
    Job->>Snap: Create snapshot group
    Snap->>Disk: Capture consistent point
    Snap-->>Job: Snapshot capture confirmed
    Job->>App: Resume writers
    Job->>Job: Verify point, logs, metadata
~~~

This diagram illustrates **business coordination requirements**, not a built-in Java or AWS-style REST/API hook. Use each database engine's official mechanism and ensure the application resumes writes if an error occurs mid-flight. Prolonged quiescing can cause backlogs/timeouts; configure timeouts and write-resume watchdogs to prevent indefinite downtime.

## 6. Direct ECS Snapshot Service: When to Use It?

Not every task needs instance-level Cloud Backup. **ECS Snapshot Service** can snapshot **a single cloud disk**, apply an **automatic snapshot policy**, or create a **snapshot consistency group** across eligible disks. Direct snapshots are handy for protecting a specific volume, preparing for OS upgrades, building custom images, or cloning disks for testing.

### 6.1. Backing Up a Single Disk

1. Select the right account/region, instance ID, disk ID, and mount point. Confirm whether it is a system or data disk.
2. Check if the disk is already scheduled by Cloud Backup ECS Instance Backup; avoid two independent schedules colliding on one disk.
3. Create a manual snapshot or attach an automatic snapshot policy per supported rules.
4. Monitor snapshot status, recovery point count, and retention; log snapshot IDs and timestamps.
5. For restores, prefer creating a **new disk from the snapshot** to inspect/test first. **In-place disk rollback** may require stopping the instance/detaching the disk and **overwrites current data**, depending on disk type and API.
6. After restore, verify mounts, filesystems, ownership, hashes/file counts, and app/DB behavior—not just disk status.

### 6.2. Snapshot Consistency Groups

When an application stores data across multiple supported **ESSD series disks**, creating a **snapshot consistency group** ensures snapshots reflect a more coordinated point in time than independent per-disk captures. Specific constraints include disk types, same zone, multi-attach, disk count/quotas, and application-consistency prerequisites per documentation.

**Example:** Java runs on system disk A, business files on disk B, and a self-managed DB on disk C. A consistency group improves timestamp alignment across A/B/C, yet the DB still needs checkpoints/transaction logs and a supported recovery workflow. If NAS files or RDS sit outside that disk group, they are **not** captured with it.

### 6.3. Custom ECS Images for Configuration Recovery

Custom images are well suited to recreating hosts with the OS, packages, base config, and supported cloud disks. They do not replace multi-point retention for continuously changing data. For Java applications, combine:

- IaC (ROS/Terraform) to recreate VPC, ECS, Security Groups, and ALB.
- Versioned images/JARs in ACR or an artifact repository.
- Cloud Backup/snapshots for protected filesystems.
- Separate RDS/OSS/NAS backups or versioning for business data.
- DNS/ALB/credential runbooks and health endpoints for traffic cutover.

A custom image from last month without recent DB backups cannot meet transactional RPO.

## 7. Directory/File-Level ECS Backup with Cloud Backup

### 7.1. When to Choose ECS File Backup?

**Cloud Backup ECS File Backup** provides a client and recovery points to restore **individual files or directories**. 2026 documentation distinguishes:

- **Essential Edition:** streamlined solution with fixed policies, daily automatic scheduling, and file retrieval within the published retention window.
- **Standard Edition:** flexible paths, schedules, retention, backup policies, and restore targets; includes enterprise features depending on region/client version.
- **Client V2.0:** recommended client version for new ECS file backups; verify OS, resources, installation, and client status.

Use it when recovering a lost config file, report, or small folder without rolling back an entire disk/instance. **Do not treat file backup as a bootable ECS copy**, nor assume copying files while a DB is writing yields a transactional database backup.

### 7.2. Preparing Directory Scope

Example source list:

| Directory | Intent | Back Up? |
| --- | --- | --- |
| `/etc/orders-api` | App configs without plaintext secrets | Yes, if not wholly generated via IaC |
| `/var/lib/orders/documents` | Local documents requiring protection | Yes |
| `/var/log/orders-api` | Logs already forwarded to SLS | Usually unnecessary if SLS retention suffices |
| `/tmp` / rebuildable cache | Temporary files | Usually exclude |
| `/mnt/orders-share` | Mounted NAS | **Do not double-backup** if NAS has its own plan |
| Live MySQL data directory | Self-managed database | Avoid plain file copies; use database-aware backup |

In some setups, ECS File Backup can traverse mounted filesystems, causing **duplicate backups of mounted NAS** or OSS, inflating requests and fees; define explicit scope/exclusions and verify real paths.

### 7.3. Creating a File Backup Plan

1. Go to **Cloud Backup → ECS File Backup Standard Edition** and select the right region and ECS instance.
2. Install/activate the backup client per instructions; verify **Client Status=Activated** and sufficient OS/CPU/memory for the file count.
3. Choose **Source Paths**, include/exclude rules, file types if applicable, backup vault, and backup policy.
4. Set schedule/retention/encryption and choose replication/immutability if supported by the vault/policy type.
5. Run the backup; distinguish `Completed`, `Failed`, and `Partially Completed`. On partial completion, inspect the **failed files list** and do not mark RPO as met.
6. Browse recovery points, check sample files, and schedule a restore drill to an **alternate path** before overwriting production files.

Per Cloud Backup documentation on restoring ECS files, you can restore to the **original ECS**, a **new ECS with Standard Edition client activated**, or an **on-premises host with a matching backup client**. Certain file types like sockets/hard links have restore limits. When choosing a custom target path, **the target directory must already exist**; do not assume Cloud Backup creates it automatically.

### 7.4. Restoring Files Safely

- Select the right **backup point** (time and content), include/exclude items, original/new host, and conflict policy.
- Prefer restoring to **`/restore/orders-api/...`** or a separate host to compare against existing data. If the target directory does not exist, create it beforehand through an authorized process.
- Verify file sizes, hashes, JSON/CSV schemas, Unix ownership/mode, symlinks, hard links, and encoding. File restore docs note limitations for certain special file types.
- If restore-time virus scanning is available, enable it according to risk/cost; never restore suspected malware into unisolated production.
- If overwriting is unavoidable, back up the current state and obtain approval. Restoring an old config file can point the app to a wrong DB version or revoked credentials.

## 8. Backing Up File Storage NAS with Cloud Backup

### 8.1. What Does General-Purpose NAS Backup Actually Protect?

For **Alibaba Cloud General-purpose NAS**, Cloud Backup backs up **directories and files** using efficient filesystem scanning rather than treating it as an ECS disk snapshot. Per NAS docs, this works with NFS/SMB and mounted or unmounted NAS file systems depending on source and region conditions.

Example source layout:

~~~text
General-purpose NAS
  /invoices/
    2026/11/invoice-0001.pdf
    2026/11/invoice-0002.pdf
  /uploads/
    customer-attachments/
  /reports/
    monthly/
  /tmp/
    upload-in-progress/
~~~

Include `/invoices` and `/uploads` in protection scope and consider excluding `/tmp` if strictly transient. Check whether the application stores indexes, permissions, or metadata in a separate RDS/DB.

**Mandatory runbook constraint:** Cloud Backup NAS saves **file data**; it does not automatically recreate **mount targets, recycle bins, operation logs, and configuration** of the NAS file system. If the source NAS is deleted, you can restore files to a new file system, but must reconfigure mount targets, networking, permissions, and app mount points. This is a major difference from ECS instance backup.

### 8.2. Creating a NAS Backup Plan

1. Activate Cloud Backup and service-linked roles; verify the right **General-purpose NAS** and region.
2. Open **Cloud Backup → NAS Backup**, or navigate from the NAS console via **Data Service → File Backup** depending on the UI.
3. Select the NAS file system ID, source paths, include/exclude rules, and target file types.
4. Attach a backup policy or configure vault, interval, retention, and encryption; use cross-region/immutability options only where supported by vault/region.
5. Run the first backup and track job status; verify `Completed`, file count, and scope. For `Partially Completed` jobs, inspect the failed file list.
6. Check backup history, record recovery point ID/time, and test restoring sample files to an **alternate path**.
7. Monitor for missing paths, permission errors, deleted file systems, overdue jobs, and policy/vault errors.

Per Cloud Backup docs, the initial run is usually a **full backup**, followed by **incremental** runs. For NAS file systems holding millions of files, metadata scanning is critical; documentation recommends bounding per-job and per-directory scale. Partition folders/plans thoughtfully before scaling up.

**Distinguish sources:** Extreme NAS and self-managed/on-premises NAS have different documentation, requirements, and clients/networks. Do not blindly apply General-purpose NAS settings across all NAS types. If NAS is mounted on an ECS host, avoid accidentally including the mount path in ECS File Backup when a dedicated NAS plan already exists.

### 8.3. Restoring NAS to Original or New NAS

Cloud Backup supports restoring NAS files to the original NAS or a new NAS in the same region per current capabilities. For cross-region/cross-account recovery, copying backups to a corresponding target/vault may be required before restore.

**Safe runbook:**

1. Identify source NAS, source path, file types, fault time, and newest **clean** recovery point.
2. Control active writers within the restore scope (pause/drain/maintenance where feasible) to avoid concurrent overwrites.
3. Prefer **restoring to a new NAS or separate directory** to diff against existing data.
4. Choose `Restore Items`, destination, restore path, and **file conflict policy** (skip/overwrite/timestamp comparison per product). Never select overwrite before verifying.
5. Monitor job completion; verify file counts, checksums, sizes, ACLs/UID/GID, and business records.
6. If creating a new NAS, recreate **mount targets, VPC/vSwitch, Security Groups, NFS/SMB permissions, and mount options** via IaC/runbook.
7. Mount into a test app and verify the Java process reads/writes correctly under its service account before admitting real users.
8. Record elapsed time, data gaps, cost, test results, and cutover approval.

**Warning:** A completed restore job only means file copying finished. If mount targets are missing or UIDs/GIDs mismatch, the app still fails to access files. Furthermore, restoring an older point directly onto the source directory can lose files created after that backup timestamp.

## 9. Data Consistency in Java Applications

### 9.1. Classifying Data by Where It Lives

| Component | Data Examples | Protection Strategy |
| --- | --- | --- |
| Git, release artifacts | Git commits, image digests, JARs | Repository/ACR retention, CI/CD manifests, IaC |
| ECS system disk | OS, JDK, service configs | ECS backup, images, configuration management |
| ECS data disk | Local documents, stateful app files | Scoped ECS disk/instance or file backup |
| NAS | Invoice PDFs, user documents | Cloud Backup NAS + file integrity manifest |
| RDS | Orders, transaction state | **RDS** backups/PITR, separate from ECS/NAS |
| Self-managed DB on ECS | MySQL/Oracle/SQL Server | Database-aware backups/transaction logs, not live file copies |
| Message queue | Order events, retry/DLQ | Product-appropriate retention/redo/replay/idempotency |
| Cache | Recomputable data | Usually rebuildable; measure warm-up time |
| Logs/audit | SLS, ActionTrail, traces | Dedicated retention/export policies and forensics readiness |

**No single snapshot guarantees a consistent transaction state across NAS, RDS, message queues, and multiple ECS instances.** You must establish manifests, checkpoints, write-pause workflows, or application-layer reconciliation.

### 9.2. Example Transaction That Cannot Be Arbitrarily Pieced Together

~~~text
T1: INSERT order 42 in RDS
T2: Write invoice-42.tmp onto NAS
T3: Flush and rename to invoice-42.pdf
T4: UPDATE orders SET invoice_path = 'invoice-42.pdf'
T5: PUBLISH InvoiceGenerated event to message queue
~~~

If the DB is restored to **T4** while NAS only reaches **T1**, the app holds an order record pointing to a missing file. Conversely, restoring NAS past **T3** and RDS before **T1** leaves an orphan file without a DB record. If post-restore event replay is not idempotent, consumers may generate duplicate files or charges.

Mitigations:

- Commit uploaded files via **temp file → flush/verify → atomic rename** where filesystem and app support it.
- Store file ID, checksum, completion status, and version in the DB; do not mark `READY` while the file is still writing.
- Run a **reconciliation job** comparing DB metadata against actual NAS files: missing files, orphan files, checksum mismatches.
- For message queues, implement outbox/inbox patterns, idempotency keys, DLQs, and controlled replay.
- For tightly coupled data, implement **application checkpoints/consistent cuts** or compensation workflows rather than claiming "01:00 NAS backup and 01:00 RDS backup are guaranteed in sync."
- When rolling back a JAR, ensure schema and data remain compatible with the restored point; breaking migrations require separate runbooks.

### 9.3. Application-Generated Recovery Manifest

A metadata manifest emitted after committing a file batch:

~~~json
{
  "manifest_version": 1,
  "dataset": "orders-invoices",
  "batch_id": "invoice-batch-20261129-001",
  "committed_at": "2026-11-29T06:00:00Z",
  "db_checkpoint_ref": "rds-backup-or-log-reference",
  "nas_relative_path": "invoices/2026/11",
  "files": [
    {
      "name": "invoice-0001.pdf",
      "bytes": 10240,
      "sha256": "REPLACE_WITH_REAL_64_HEX_SHA256"
    },
    {
      "name": "invoice-0002.pdf",
      "bytes": 12288,
      "sha256": "REPLACE_WITH_REAL_64_HEX_SHA256"
    }
  ],
  "application_release_id": "orders-api-r20261129-02"
}
~~~

This is **custom metadata**, not a format produced by Cloud Backup. Its purpose is verifying file counts/hashes/versions tied to DB state to confirm restore completeness. The manifest itself must also be protected via retention/permissions; losing it undermines verification.

**Read-only** verification commands on a test host mounting the restored copy:

~~~bash
# Run only against the verified sandbox path.
test -f /mnt/restore/invoices/2026/11/invoice-0001.pdf
stat /mnt/restore/invoices/2026/11/invoice-0001.pdf
sha256sum /mnt/restore/invoices/2026/11/invoice-0001.pdf

# Sample file count compared against pre-backup manifest.
find /mnt/restore/invoices/2026/11 -type f | wc -l
~~~

Compare SHA-256 against **hashes recorded before backup**, not hashes newly computed from the restored files as ground truth. Also verify PDF readability, ownership/ACLs, and matching order rows in the test DB.

### 9.4. DB-Aware Backups for RDS or Databases on ECS

For **ApsaraDB RDS MySQL**, use backup/PITR per supported engine and edition. For **self-managed MySQL/SQL Server/Oracle on ECS**, evaluate Cloud Backup ECS Database Backup if the engine qualifies, or native database backups/transaction logs. **Never** rely on copying live open DB files for transaction consistency.

Database recovery procedure:

1. Confirm target recovery timestamp, transaction preservation requirements, and PITR/log availability.
2. Restore into a new **isolated** DB with restricted networking/roles to avoid accidentally pointing at production.
3. Verify schema migrations, constraints, rows, indexes, transaction logs, and safe app read/write behavior.
4. Reconcile DB file references against NAS/OSS; document missing records or compensation needs.
5. Verify idempotency before replaying message queues post-restore.
6. Remember that external side effects (payments, emails, shipping) **do not automatically roll back** when the DB is restored into the past.

## 10. Recovery Strategies by Incident Severity

### 10.1. Choosing a Restore Approach

| Incident | Affected Data | Recommended Recovery | What to Preserve |
| --- | --- | --- | --- |
| Accidental invoice deletion | Single file in NAS | NAS file restore to separate path | Newer files, ACLs, DB metadata |
| Bad config edit on ECS | One config folder | Git/IaC or ECS File Backup | Secret refs, release version, recent changes |
| ECS system disk failure | OS/instance | Clone instance/disk from ECS backup/custom image | Instance/network configs, disk IDs |
| ECS data disk failure | Local data | Restore from snapshot/backup point to new disk | Post-recovery-point data |
| NAS file system deleted | NAS files and mount config | Create new NAS + restore files + rebuild mount target | Permissions, NFS/SMB, UID/GID, ACLs |
| RDS order data corrupted | RDS data | RDS backup/PITR and reconciliation | External side effects, binlogs/logs |
| Ransomware | Hosts/files/identities may be compromised | Isolate, pick **clean backup point**, restore separately | Forensic evidence, credential revocation |
| Zone/region outage | Multi-layer and networking | Replicated backups + DR environment + failover | KMS, quotas, IAM, DNS, traffic cutover |

**Restore into original** fits only when scope is verified and overwriting is authorized. When uncertain, prefer cloning/restoring into an **isolated environment**. Every production recovery must have an accountable owner approving the recovery point and data loss.

### 10.2. End-to-End Recovery Workflow

~~~mermaid
flowchart TD
    I["Incident or restore drill"] --> Q["Determine scope, RPO/RTO, and recovery point"]
    Q --> P["Stop writes / preserve current data if needed"]
    P --> N["Provision isolated target ECS/NAS/DB"]
    N --> K["Verify RAM permissions, KMS keys, network, quotas"]
    K --> R["Restore ECS + NAS + DB via respective mechanisms"]
    R --> C["Check filesystems, checksums, schemas"]
    C --> J["Reconcile DB - NAS - queue"]
    J --> T["Java smoke tests + business tests + security"]
    T --> D{"Criteria met?"}
    D -- "No" --> F["Investigate, select alternate point / remediate"]
    F --> Q
    D -- "Yes" --> A["Approve ALB/DNS/traffic cutover"]
    A --> M["Monitor, report RPO/RTO, cleanup"]
~~~

Exact sequencing depends on dependencies. For an app using RDS and NAS, networking, NAS mounts, and the target DB may all need provisioning before the app starts. **Never open traffic while restoring** or before data consistency is verified.

### 10.3. Post-Restore Verification Checklist

| Group | Required Evidence |
| --- | --- |
| **ECS** | Instance boots, disks mounted, systemd/JVM, OS/patches, network, RAM role |
| **NAS** | File system, mount target, VPC/SG, NFS/SMB, owner/ACLs, file count/hashes |
| **RDS** | Version/schema, constraints/indexes, record counts, test queries, restore cutoff |
| **Java app** | Readiness/liveness, DB connectivity, NAS reads, env/secrets, zero startup errors |
| **Business** | Create/read synthetic order, read invoice, clean event replay, no duplicate side effects |
| **Security** | KMS, key access, malware-free data, least-privilege roles, no unintended public exposure |
| **Observability** | SLS/ARMS/CloudMonitor and audit trails active, alert routes working |
| **Cutover** | ALB backend/health, DNS, TTL, client caching, and rollback plan |
| **Cost** | New resources and temporary clones, replication traffic, cleanup plan |

## 11. Measuring RPO/RTO with Real Data, Not Guesses

### 11.1. Data Loss Window

Suppose the latest valid NAS backup point is at **09:12** and the incident occurs at **10:05**. **Recovery-point lag** is **53 minutes**, before even counting uncommitted writes or replication lag. If a 10:00 job was still running without producing a usable recovery point, do not cite 10:00 as proof of protection.

~~~text
recovery_point_lag = incident_time - last_usable_recovery_point_time
RPO met when recovery_point_lag <= target RPO
~~~

Clarify which timestamp a backup reports (start, capture point, or completion). For RDS PITR, the achievable timestamp may differ from the full backup timestamp if log-based recovery is intact.

### 11.2. End-to-End RTO

Example 4-hour RTO target:

| Phase | Illustrative Duration |
| --- | ---: |
| Detection, triage, scope assessment | 15 minutes |
| Recovery point selection, approval | 15 minutes |
| Provisioning target ECS/NAS/DB, network, permissions | 40 minutes |
| Restore and raw data checks | 80 minutes |
| Reconciliation, Java and business tests | 45 minutes |
| Cutover, monitoring, and buffer | 45 minutes |
| **Total** | **240 minutes (4 hours)** |

These are not Cloud Backup performance commitments. RTO depends on data volume, small-file count, bandwidth, quotas, KMS, and cold restores. Measure through drills.

### 11.3. Drill Report Record

~~~yaml
# Internal report template, not a Cloud Backup API.
drill_id: DRILL-2026-Q4-ORDERS-01
service: orders-api
environment: isolated-lab
incident_time: "2026-11-29T01:00:00Z"
test_started_at: "2026-11-29T01:00:00Z"
recovery_points:
  ecs_instance: ecs-point-example
  nas_files: nas-point-example
  rds_database: rds-pitr-point-example
measured:
  recovered_data_cutoff: "2026-11-29T00:25:00Z"
  app_ready_at: "2026-11-29T03:35:00Z"
  actual_rpo_minutes: 35
  actual_rto_minutes: 155
checks:
  ecs_boot: pass
  nas_hashes: pass
  db_schema: pass
  orders_api: pass
  db_nas_reconciliation: pass
owner: commerce-platform
evidence_ref: INTERNAL_DRILL_REPORT
~~~

These simulated numbers are internally consistent between `incident_time` and `app_ready_at`. In reality, each dataset has its own recovery cutoff; avoid citing a single aggregate RPO without specifying how far the most critical transactional data recovered.

## 12. Protecting Backups from Accidental Deletion, Abuse, and Ransomware

### 12.1. Permissions, Backup Vaults, and Encryption Keys

- Use the RAM roles/service-linked roles required by Cloud Backup; separate rights to create backups, view metadata, restore, and **delete vaults/snapshots**.
- Never hardcode AccessKeys/passwords in Java source or backup scripts; prefer STS, instance roles, and KMS/Secrets Manager.
- Require approvers for restores overwriting production, modifying IAM/RAM, or shortening retention.
- Audit changes to backup policies, vaults/permissions, automatic schedules, and snapshot deletions where supported; alert on anomalies.
- Consider separating backup deletion rights from production operators/accounts; evaluate DR regions/accounts per capability and data residency rules.

**Encryption:** Backup sources, vaults, and snapshots have product-specific encryption/KMS mechanisms. Runbooks must record source/destination keys and decrypt rights, especially cross-region. A backup point missing its corresponding KMS key can become **unrecoverable** even though the bytes remain stored.

### 12.2. Immutable Backups and Their Limits

Cloud Backup provides **Immutable Backup** for certain **general backup vaults/policies** and **ECS Instance Backup Policies**. Per current documentation:

- When enabled on a supported general backup policy/vault, existing and new backup points in that vault can be locked for their retention period.
- For ECS Instance Backup Policies, only **new backup points** created after enabling are locked; older points are not retroactively protected this way.
- Certain **free-trial backup vault types**, including NAS Backup Free for 30 days, do not support immutable backup. Check vault type before designing around it.
- Once immutability is enabled, it may be **impossible to disable** before backup expiration and data cannot be deleted early; pick retention and review costs carefully.

Do not assume all snapshots or archive backups are immutable. Immutability also **does not guarantee a clean backup** if ransomware encrypted files before capture. Check history and malware indicators, and preserve evidence upon detection.

### 12.3. Cross-Region and Cross-Account

Cloud Backup supports cross-region replication models depending on **backup type and policy**. ECS Instance Backup integrates with snapshot replication, whereas general backup vaults replicate data **asynchronously** to a destination vault. Do not assume one identical workflow across all sources.

Before trusting a DR plan, verify:

1. Does the source support enabling cross-region/cross-account restore or vault replication?
2. Are **pre-existing** points copied when replication is enabled, or only **subsequent** backup points?
3. Does the target vault/disk have corresponding KMS keys and restore permissions?
4. Have storage, egress/transfer, replication, and restore test costs been budgeted?
5. Does the target region have quotas for ECS, NAS, RDS, VPC/ALB, JAR images, and secrets?
6. If the source region is totally unreachable, does the recovery path depend on any API/source metadata remaining in the source region?

**DR-region RPO can exceed source-backup RPO** due to asynchronous replication. Track `last_replicated_recovery_point_time` separately for DR.

## 13. Monitoring Backup and Recovery Capability

A system with automated schedules can still lose recoverability if a client stops running, a vault loses permissions, source paths change, file counts spike, or repeated `Partially Completed` jobs go ignored.

### 13.1. Signals Requiring Alerts

| Signal | Primary Source | Action |
| --- | --- | --- |
| Backup job `Failed` | Cloud Backup history/status | Check source, storage, quotas, network, KMS, and permissions |
| Backup job `Partially Completed` | ECS/NAS file backup report | Pull failed file list; check if critical files are missing |
| No new recovery point on schedule | Backup catalog + job history | Compare lag against RPO; notify owning team |
| ECS backup missing critical disk | Recovery point scope | Review coverage; update backup plan |
| ECS file backup client `Not Activated` | Client status | Check installation, permissions, network, and host resources |
| NAS backup path missing | NAS backup job error | Check whether NAS file system/path was deleted or renamed |
| Restore job failed | Cloud Backup restore history | Inspect destination path, storage, permissions, conflict policy |
| Backup point not replicated on time | Replication status | Assess DR RPO; fix config and quotas |
| Backup policy/retention altered | Audit/ActionTrail where events supported | Verify against change ticket; assess early-deletion risk |
| Restore drill overdue | Operations register / service catalog | Open task for service owner; do not mark "protected" |

**Two commonly missed alerts:**

1. **Backup did not run:** No `Failed` job exists because the schedule was removed or the policy detached from sources. Monitor the latest successful backup timestamp.
2. **Untested restores:** Backup jobs are all green, yet the restore test environment has been broken for months. Track a dedicated `last_verified_restore_at` metric.

### 13.2. Minimum Dashboard

Recommended per dataset:

~~~json
{
  "dataset_id": "nas-invoice-files",
  "service": "orders-api",
  "source": "general-purpose-nas",
  "owner_team": "commerce-platform",
  "target_rpo_minutes": 60,
  "target_rto_minutes": 240,
  "last_backup_status": "Completed",
  "last_usable_recovery_point_at": "2026-11-29T05:00:00Z",
  "last_replicated_recovery_point_at": "2026-11-29T04:00:00Z",
  "last_restore_drill_at": "2026-10-01T02:00:00Z",
  "restore_drill_result": "passed",
  "coverage_state": "observed",
  "policy_ref": "backup-policy-example"
}
~~~

This is an **internal dashboard schema**, not JSON emitted by Cloud Backup. Compute `recovery_point_lag` from current time and the **usable recovery point**, not the scheduled job time. For sources without cross-region replication, mark `not_configured` rather than fabricating a timestamp.

You can use CloudMonitor, SLS, ActionTrail, and Cloud Backup notifications/APIs per available permissions; verify regional event emission support before designing the collection pipeline. If polling job status, handle rate limits, pagination, and alerts when the API is unreachable.

### 13.3. Who Receives Alerts?

- **P0/P1:** Total loss of recovery points for a Tier-1 source or abnormal breaking of retention/immutability → on-call SRE/cloud security + data owner.
- **P2:** Single plan failure while clean points remain within RPO and job can retry → app/storage on-call.
- **P3:** Storage growth trend, slow NAS scans, or retention optimization warnings → capacity review ticket.

Severity tiers are **operational suggestions**, not Alibaba Cloud defaults. Reduce noise by grouping by `dataset_id + source + failure_type`; never bundle all backup jobs into one incident that hides critical sources.

## 14. Backup Costs and Scalability

### 14.1. Cost Components to Budget

| Component | Potential Costs | Control Tips |
| --- | --- | --- |
| **ECS Instance Backup** | Cloud Backup software/orchestration + snapshot service storage | Scope right disks, retention, avoid conflicting snapshot plans |
| **ECS disk snapshots** | Stored snapshot volume and retention duration | Retain only needed recovery windows and meaningful milestones |
| **ECS File Backup** | Client/software usage + backup vault storage | Exclude caches/tmp; avoid double-backing up mounted NAS/OSS |
| **NAS Backup** | Vault/storage and usage policy fees | Partition paths sensibly, track file counts, balance schedule/retention |
| **Cross-region replication** | Target storage and transfer/egress where applicable | Reserve for tiers requiring DR; measure actual lag |
| **Immutability** | Cannot shorten retention or delete early | Set exact retention before enabling lock |
| **Restore drills** | ECS/NAS/RDS clones, networking, virus scans, traffic | Budget lab spend, TTLs, and post-verification cleanup |
| **KMS and security** | Keys/requests/storage per tier and usage | Check exact unit prices in target account/region |

Activating Cloud Backup may be free, yet **backup services and related resources still incur charges**. Actual pricing depends on region, edition, data change volume, file count, storage, and recovery resources; verify against Pricing/Billing and Expenses and Costs before finalizing policies.

### 14.2. Optimizing Without Losing Recovery Paths

- Exclude **caches, temp files, and rebuildable artifacts**; avoid imaging whole ECS disks when only a few folders matter, while still protecting boot/config at another layer.
- Prevent **ECS File Backup and NAS Backup** from inadvertently backing up the same mounted data twice and doubling cost.
- Use incremental backups/retention suited to **product mechanics**; for NAS with millions of small files, account for metadata scan cost and latency.
- Set schedules per **dataset RPO** rather than one blanket schedule. Invoice data differs from caches and configs.
- Retain extra clean points covering delayed ransomware discovery; do not purge every old copy simply because a new one exists.
- Size lab restore environments sufficiently to measure **realistic** RTO—undersized test machines skew conclusions.
- Check for orphaned snapshot storage on released disks, stale cross-region vaults, or uncleaned ECS clones/NAS instances after drills.
- Never let automation shorten quotas/retention without change review when compliance applies.

## 15. Hands-on Exercise: Backing Up and Restoring ECS + NAS

**Prompt:** In an **authorized sandbox environment**, build backup and restore paths for one ECS instance with a cloud disk and one test General-purpose NAS file system. Create **synthetic data only**; never delete/overwrite production data or critical network configs. If lacking permission to create paid resources, run a **simulation** and explicitly note which steps were not executed.

### 15.1. Preparation

1. Choose account/region/zone; check quotas, disk types, and ECS/NAS/vault/snapshot costs.
2. Prepare a local folder on ECS (e.g., `/data/orders-lab`) and a folder on the mounted NAS (e.g., `/mnt/orders-lab-nas/invoices`).
3. Create a synthetic dataset of at least 10 JSON/PDF/CSV files, recording checksums and file count **before backup**.
4. Build a table tracking `dataset_id`, source path, disk/NAS ID, backup owner, lab RPO/RTO, retention, and cleanup policy.
5. Use illustrative lab targets of **RPO ≤ 4 hours, RTO ≤ 90 minutes** for the small lab dataset; do not extrapolate directly to production.

### 15.2. Execution Steps

**Step A — ECS backup.** Choose one primary strategy: **ECS Instance Backup** or **direct disk snapshot**. Create a properly scoped recovery point; record disk types and achieved consistency. If testing ECS File Backup, create a separate plan for the local path and exclude the mounted NAS.

**Step B — NAS backup.** Create a NAS Backup plan/policy for the sample path. Monitor the job and record recovery point ID, backup timestamp, and file scan results.

**Step C — Safe data modification.** On the lab copy, rename or update one dummy file after backup. Do not delete original files without a saved copy and internal sign-off. Record the timestamp for RPO calculation.

**Step D — ECS restore.** Create a new **disk clone/ECS clone** from the recovery point. Verify all files, JDK/config/runtime, and checksums. Never roll back the original disk just to test.

**Step E — NAS restore.** Restore NAS data into a **different directory or new NAS**; never overwrite the source. Verify file count, hashes, ownership, ACLs, and mount targets.

**Step F — Application test.** Write/run a small Java test or simulated file-reading script checking JSON/PDF integrity, sandbox DB linkage, orphan files, and missing-file records. If no DB was deployed, document the unverified consistency scope.

**Step G — Controlled fault.** Simulate a `Partially Completed` job with synthetic data or analyze a fault report; draft a runbook for client/network/path/KMS issues without disabling production backups.

**Step H — Calculate RPO/RTO.** Record `incident_time`, `recovery_point_time`, `app_ready_time`, smoke test time, and data size. Calculate RPO/RTO from actual timestamps.

**Step I — Cleanup.** Save test outputs and reports; clean up clones/lab resources only after checking retention and backup point ownership. Reconcile billing.

### 15.3. Test Matrix

| Test | Condition | Expected Result |
| --- | --- | --- |
| T01 | ECS with system + data disk | Backup point shows scope and consistency |
| T02 | Instance has non-ESSD disk | Does not claim cross-disk application consistency |
| T03 | Mounted NAS appears under ECS paths | No duplicate backup when a dedicated NAS plan exists |
| T04 | NAS source path missing | Job failure logged and alert routed to owner |
| T05 | File updated after recovery point | Restore does not overwrite newer version without approval |
| T06 | Clone ECS/disk | Boot/mount/file hashes match |
| T07 | Restore NAS to new target | Files match and dedicated mount target created |
| T08 | Missing read/write or KMS key rights | Job/restore never falsely marked PASS |
| T09 | File shows simulated ransomware signs | Clean point selected plus scan/isolation workflow |
| T10 | DB record references missing NAS file | Reconciliation detects discrepancy |
| T11 | Backup overdue past RPO | Dashboard flags recovery-point lag |
| T12 | NAS restore succeeded but Java cannot read | Restore drill **FAILED** until permissions/mount fixed |
| T13 | DR copy has not replicated yet | DR recovery point not marked ready |
| T14 | Lab cleanup | Production backups/instances untouched |

### 15.4. Acceptance Criteria

- Backup catalog specifies sources, scope, policies, schedules, retention, owners, and recovery point IDs.
- Evidence exists of one ECS backup point and one NAS backup point created, or clearly marked `not_executed` if simulated.
- Evidence of restore into an isolated environment with hash/size/file-count/permission checks.
- Explains differences among **crash-, filesystem-, and application-consistency** and limits of the backup type used.
- Calculates RPO/RTO or reports `not_measured`; never presents targets as actual measurements.
- Includes Java app read test and exercise-level NAS–DB reconciliation.
- Includes runbooks and alerts for failed/partial/overdue backups, restore failures, and logging gaps.
- Verifies RAM/KMS, encryption, costs, and retention decisions.
- Includes a cleanup plan and archived documentation so others can repeat the drill.

## 16. Common Design Mistakes

1. **Assuming ECS snapshots back up NAS/RDS too:** data stores outside disk scope are still lost.
2. **Confusing crash-consistent with app-consistent:** filesystems mount, yet DBs/apps may lack valid transactions.
3. **Using file copies as hot database backups:** lacks transaction logs and consistent cuts.
4. **Running conflicting instance backup and direct snapshot schedules on the same disk:** causes schedule drift, extra cost, and risk.
5. **Ignoring ESSD/non-ESSD mix:** multi-disk recovery points have consistency constraints.
6. **Enabling Linux app-consistency with broken hooks:** fails to achieve promised consistency.
7. **Ignoring Partially Completed jobs:** critical files are missing while dashboards appear "backed up."
8. **Including mounted NAS in both ECS File Backup and NAS Backup:** duplicates data and inflates costs.
9. **Restoring NAS files without recreating mount targets:** Java cannot reach data after DR.
10. **Restoring directly over production before checking:** wipes newer data or reintroduces ransomware.
11. **Lacking file manifests/checksums:** hard to prove recovered content is intact.
12. **Ignoring DB–NAS–queue consistency:** invoices missing files, orphan files, duplicate consumer processing.
13. **Failing to track JAR/config/schema versions:** restored data is incompatible with current application code.
14. **Keeping only the latest backup:** clean points expire before faults are discovered.
15. **Letting production admin rights delete all backups:** creates total recovery point loss risk.
16. **Forgetting destination KMS/quotas:** backups exist, yet cross-region restore fails.
17. **Alerting only on failed jobs, not overdue jobs:** paused schedules stop running without throwing errors.
18. **Skipping restore drills:** RPO/RTO remain unmeasured and may fail in real emergencies.
19. **Treating restore Completed as full business recovery:** DB, mounts, ALB, secrets, and file ACLs may still be broken.
20. **Deleting backup points/vaults prematurely or mis-scoping cleanup:** creates data protection gaps.

## 17. Official Alibaba Cloud References

The links below help verify capabilities against real accounts, regions, and editions:

- [Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview): instance, file, and database backup options on ECS.
- [Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): snapshot-based agentless backup, policies, application consistency.
- [Cloud Backup — ECS Instance Backup vs Snapshot Service](https://www.alibabacloud.com/help/en/cloud-backup/support/what-are-the-differences-between-ecs-instance-backup-and-the-snapshot-service): differences and warnings against conflicting snapshot schedules.
- [Cloud Backup — Get started with ECS Instance Backup](https://www.alibabacloud.com/help/en/cloud-backup/getting-started/get-started-with-ecs-instance-backup): backup, restore, clone, and billing principles.
- [ECS — Snapshot consistency group overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-consistency-group-overview/): ESSD, same-zone, and multi-attach constraints.
- [ECS — Create application-consistent snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-application-consistent-snapshots-in-the-ecs-console): Linux scripts/Windows VSS and Cloud Assistant.
- [ECS — Backup and disaster recovery solutions](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions): snapshots, images, async replication, and Cloud Backup.
- [Cloud Backup — Back up files on ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-files-from-an-ecs-instance): file backup client V2.0 and backup plans.
- [Cloud Backup — Restore ECS files](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-files-to-an-ecs-instance): restore paths, destinations, conflict policies, and limitations.
- [Cloud Backup — General-purpose NAS Backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-a-nas-file-system): NAS source paths, backup policies, and restoration.
- [NAS — Back up General-purpose NAS files](https://www.alibabacloud.com/help/en/nas/user-guide/back-up-files-from-a-general-purpose-nas-file-system): file-only recovery, excluding mount targets and NAS configs.
- [Cloud Backup — NAS quick start](https://www.alibabacloud.com/help/en/cloud-backup/getting-started/get-started-with-alibaba-cloud-nas-backup): full/incremental backups, source-region and target-region restores.
- [Cloud Backup — Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup): vault/policy scope, differences for ECS instance backup.
- [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup): asynchronous vault replication.
- [Cloud Backup — Manage backup policies](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies): interval, retention, encryption, and replication.
