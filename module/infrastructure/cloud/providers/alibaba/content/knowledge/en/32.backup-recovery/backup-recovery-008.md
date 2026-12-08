# Full-System Recovery vs. Component Recovery on Alibaba Cloud

## 1. The Problem: Restoring the Right Scope, Not Just "Having Backups"

In the `CLOUD_PROVIDERS_ALIBABA` module, learners build applications on Alibaba Cloud with accounts and RAM permissions, VPC networking, ECS, OSS, databases, containers, serverless, and event services. A Java/Spring Boot service may run on ECS or ACK, store business state in ApsaraDB RDS, files in OSS, logs in SLS, and rely on KMS for data protection. When an error happens, restoring at the wrong scope can cause greater damage than the original incident.

For example: an employee accidentally deletes **a single OSS file**. Restoring the entire VPC, ECS, and RDS is unnecessary. Conversely, a **region outage** renders applications, networking, and data stores unreachable together; restoring a single file will not bring the service back.

This lesson belongs to the **Backup and Recovery** chapter and answers the core question: **when should you perform full-system recovery, when should you restore only individual components, and how do you guarantee consistency across components?**

After this lesson, learners will be able to:

1. Distinguish *full-system recovery*, *component recovery*, *restore in-place*, *restore-to-new*, *failover*, and *failback*.
2. Set **RTO/RPO** targets, pick valid recovery points, and build a dependency map covering ECS, ACK, RDS, OSS, RAM/KMS, and DNS.
3. Choose the right tools from **Cloud Backup**, ECS snapshots, RDS backups/PITR, OSS Versioning/Cloud Backup, and **ACK Backup Center**.
4. Author runbooks for lost files, disks, databases, PVCs/workloads, cluster loss, or full region outages.
5. Control risks of **overwriting newer data**, schema incompatibility, message replay, missing credentials, keys, or networking during recovery.
6. Run evidence-backed restore drills and evaluate **measured RTO/RPO**, security, and costs.

**Running scenario:** The `order-platform` system runs a Java API on ACK, an ECS instance for background jobs, RDS MySQL for orders, OSS for invoices, VPC/vSwitch/Security Groups for networking, ACR for images, KMS for keys, and DNS/SLB/ALB for user routing. It may also use Redis/caches and an event queue service. These components must be recovered according to **dependency relationships and authoritative data sources**, not merely by resource listing order.

> **Assumptions:** service names, regions, timestamps, metrics, IDs, and retention policies are illustrative. Recoverability depends on engine/edition, disk types, existing backup configs, regions, and key types. Never run restores that overwrite production data without approvers, safety snapshots, verification criteria, and a rollback plan.

## 2. Recovery Terminology and Measurements

### 2.1. Full-System vs. Component Recovery

| Criterion | Full-System Recovery | Component Recovery |
| --- | --- | --- |
| Scope | Entire service and all essential dependencies | One file, object, disk, database/table, Pod/PVC, or service |
| When applied | Region outage, deleted environment, spreading ransomware, cross-system config corruption | Single deleted object, corrupted DB table, failed disk, deleted namespace |
| Goal | Restore the **end-to-end business service** | Fix the broken part while keeping the rest running normally |
| Sequence | Identity/network/keys → data → workloads → routing → validation | Locate exact resource → isolate → restore separately → merge back and verify |
| Risk | Complex dependencies; high time/cost/consistency overhead | Picking wrong data version or overwriting recent updates |
| Example | Rebuild VPC, ACK, RDS, OSS access, secrets, and shift traffic to DR region | Copy an older OSS version, clone an ECS disk, PITR a table and merge |

**Restore** recreates data or configuration from a recovery point. **Failover** shifts load to a running or standby system without necessarily restoring backups at that instant. **Failback** returns traffic to the primary site after restoring/syncing. Each operation carries distinct goals and controls.

### 2.2. RPO and RTO

- **Recovery Point Objective (RPO):** *maximum acceptable* data loss, measured between disruption time and a **consistent recovered data point**.
- **Recovery Time Objective (RTO):** *maximum acceptable* duration from incident onset until the business service is verified operational again.
- **Recovery Time Actual (RTA):** actual recovery duration measured during a drill or incident; may differ from RTO.
- **Recovery Point Actual (RPA):** timestamp of data usable after recovery; used to calculate actual data loss.
- **MTTR:** mean time to recover—not a complete synonym for RTO.

Hypothetical example:

```text
10:20 UTC  Last valid database backup
10:28 UTC  Important OSS object version saved
10:30 UTC  System goes down
11:40 UTC  API resumes and business checks pass

Actual DB RPO ≈ 10 minutes (if only restorable to 10:20)
Actual RTO    ≈ 70 minutes (measured from 10:30 to 11:40)

A snapshot existing at 10:20 does not automatically prove
the DB can restore and the application can read it properly.
```

With valid **RDS MySQL log backups/PITR**, you can select a timestamp closer to 10:30; however, you must verify the log chain, engine/edition support, and avoid picking a time **after** the accidental deletion you want to undo.

### 2.3. Four Consistency Levels

| Level | What It Protects | What It Does Not Guarantee |
| --- | --- | --- |
| **File/object consistent** | A single file/object or version reads back intact | Alignment with DB rows or message queues |
| **Crash-consistent snapshot** | Disk state as if power cut suddenly; flushed disk writes | Unflushed memory buffers, in-flight app transactions |
| **Application-consistent backup** | App/DB quiesced or integration flushes/transactions consistently | Consistency across multiple independent services without coordination |
| **Business-consistent recovery** | Business invariants across DB, OSS, event queues, and services hold | Requires checks/reconciliation; never guaranteed by backup success alone |

**Core lesson:** multiple backups reporting `Completed` do not guarantee a consistent business state. Know write timestamps, transaction IDs/checkpoints, and cross-system links.

## 3. Choosing Recovery Scope via Impact Analysis

### 3.1. Decision Tree

```mermaid
flowchart TD
    A["Fault / data loss detected"] --> B{"Blast radius?"}
    B -->|"Single object, table, disk, workload"| C["Component recovery"]
    B -->|"Multiple dependencies / cluster / region"| D["Full-system recovery or failover"]
    C --> E{"Remaining source safe and healthy?"}
    E -->|Yes| F["Restore-to-new, verify, merge into live system"]
    E -->|No| D
    D --> G{"DR environment ready?"}
    G -->|Yes| H["Check replication lag then fail over"]
    G -->|No| I["Provision foundation + restore data in dependency order"]
    F --> V["Business checks + reconciliations"]
    H --> V
    I --> V
    V --> J["Close incident and prepare failback"]
```

Mandatory questions before choosing:

1. Does the incident affect only the **data plane**, or also the control plane, identity, networking, and storage?
2. Is the original resource **alive and isolatable**, or already released/deleted?
3. Does a pre-incident backup point exist, is it **readable**, and is it **untouched by attackers**?
4. Will an in-place overwrite lose valid transactions created since the backup?
5. Can you **restore-to-new** to diff and selectively migrate data?
6. Is recovery required in **another region/account**, and do those targets have quotas, VPCs, keys, and copies?
7. What data loss is permitted by RPO, and who holds approval authority?

### 3.2. Quick Selection Matrix

| Incident | Preferred Approach | When to Escalate to Full-System |
| --- | --- | --- |
| 1 OSS file accidentally deleted | Restore historical version or Cloud Backup OSS object | Bucket/IAM/KMS configs destroyed concurrently or broad compromise suspected |
| 1 MySQL table accidentally dropped | Restore database/table or restore RDS to **new instance** and merge | Multiple related DBs and services lost data beyond isolated reconciliation |
| ECS disk corrupted | Clone disk from prior recovery point, mount to inspect, copy selectively | System and data disks fail together; instance unrecoverable |
| 1 ECS OS broken | Cloud Backup clone new instance, or controlled instance restore | ASG, network, and data across many hosts lost simultaneously |
| ACK Deployment accidentally deleted | GitOps redeploy; ACK Backup Center if PVC/data needed | Entire cluster/API server/storage lost or zone/region unavailable |
| ACK PVC failed | ACK Backup Center/volume snapshot or Cloud Backup per volume type | Many PVs and linked apps affected |
| RDS instance unreachable | Fail over to replica/HA or restore new instance per service, fault, and RTO | Region lost along with all dependencies |
| Entire region disrupted | Cross-region DR plan + reconstruct/failover | Already full-system; requires cutover and business validation |
| Credentials/KMS lost | Restore IAM/KMS/key paths per plan; rotate if compromised | Backups may be undecryptable; requires full identity-layer DR |

A single-component fault **can escalate to full-system recovery** when shared data trust is lost (e.g., multi-host ransomware), but make that call on evidence rather than reflexively.

## 4. Dependency Maps and Consistent Recovery Sets

### 4.1. Map Dependencies Before an Incident

```mermaid
flowchart TD
    DNS["DNS + SLB/ALB"] --> API["order-api: ACK / Java"]
    API --> DB["RDS MySQL: transactions"]
    API --> OSS["OSS: invoices/files"]
    API --> MQ["Queue / event bus"]
    API --> KMS["KMS/Secrets: keys and credentials"]
    API --> CACHE["Redis/cache"]
    VPC["VPC / vSwitch / SG / NAT"] --> API
    VPC --> DB
    ACR["ACR: image digest"] --> API
    IAM["RAM/STS/RBAC"] --> KMS
    IAM --> OSS
    IAM --> API
    JOB["ECS: background workers"] --> DB
    JOB --> MQ
    JOB --> OSS
    OBS["SLS/CloudMonitor/ARMS"] -.-> API
    OBS -.-> DB
```

A full recovery package can comprise:

- **Infrastructure as Code:** Terraform/ROS templates for VPC, vSwitches, Security Groups, ECS, ACK node pools, RDS settings, and OSS bucket policies.
- **Workload definitions:** Kubernetes Deployments/StatefulSets/Services/Ingresses/ConfigMaps/HPAs, Helm/Kustomize manifests, release digests in ACR.
- **Persistent data:** RDS backups + binary logs; OSS object versions/backups; ECS data disk/file backups; ACK PV/PVC volume backups.
- **Identity & security:** RAM roles, Kubernetes RBAC, service accounts, KMS keys, and Secrets Manager; verify rebuild and grant capability in the DR region.
- **Traffic/communications:** DNS records, SLB/ALB, SSL certificates, allowlists, NAT, routes, queue/consumer offsets.
- **Operations evidence:** backup job IDs, restore runbooks, dependency versions, change/incident timelines, and validation checks.

**IaC is not a data backup.** Git holds Deployment YAML without PVC bytes; ACR images may have expired per retention; Terraform state is not a copy of RDS rows.

### 4.2. Recovery Sets Must Align Business Semantics

Suppose the DB holds row `invoice_id=INV-123` pointing to OSS object `invoices/INV-123.pdf`. If the DB restores to 10:20 while OSS restores to 10:29, some files may be **newer than the DB row**. Conversely, a DB newer than OSS may point to missing objects.

Design for detection:

- Record **object version IDs**, checksums, and business IDs in DB rows where feasible.
- Use the **outbox pattern** to emit events post-commit and deduplicate via idempotency keys.
- Have each backup job store a **manifest** capturing UTC time, recovery point ID, schema version, Git SHA, image digest, and covered components.
- Maintain a **reconciliation tool** comparing DB ↔ OSS ↔ queue references; never declare recovery done merely because the API returns HTTP 200.
- Pick the **recovery point** anchored by the **slowest/most constrained component** to preserve valid business RPO.

Do not attempt building an "atomic system-wide snapshot" out of separate point-and-click snapshot buttons. Strict transaction consistency requires app/DB coordination, write quiescing, or suitable replication/DR designs.

## 5. Preflight Checks Before Any Restore

### 5.1. Check Seven Conditions

1. **Authorization:** who is incident commander, and who approves overwrites or traffic switches? Confirm exact account/region/project/resource IDs.
2. **Scope:** what is restored, what is excluded, and which resources are still receiving writes?
3. **Recovery point:** timestamp, `Completed` job status, consistency level, checksum/encryption, and expected RPO.
4. **Dependencies:** network region, KMS keys/Secrets, ECS/RDS/ACK quotas, disk types, ACR images, and RAM/RBAC rights.
5. **Safety:** can you restore **into new/isolated resources** and verify before overwriting? Does a fresh safety backup preserve remaining good data?
6. **Workload state:** must writers stop, traffic drain, crons/queue consumers pause, and GitOps auto-sync suspend?
7. **Validation/rollback:** exact data criteria, smoke tests, go/no-go owner, and failback path.

### 5.2. Recovery Point Inventory Table

| Component | Recovery ID | UTC Time | Type | Check Result | Restore Target |
| --- | --- | --- | --- | --- | --- |
| ECS worker | `instance-backup-example` | 10:15 | Crash-consistent instance | Backup completed, restore untested | Clone ECS staging |
| RDS MySQL | `backupset-example` + binlog | 10:28 | Data backup + PITR | Log chain verified | New RDS instance |
| OSS invoices | `versionId-example` | 10:27 | Object version | Checksum metadata present | Copy version to new key |
| ACK order-api | `backup-job-example` | 10:10 | YAML + PVC snapshot | Volume backup completed | DR namespace/cluster |
| IaC/GitOps | `git-sha-example` | 10:00 | Desired state | CI checks passed | Separate DR workspace |

Table entries are **samples**, not real backups. If a `KMS key` is disabled or absent in the new region, `Completed` does not guarantee encrypted data can be restored.

### 5.3. Freezing Writes Properly

Rewinding state to an older timestamp while live traffic continues writing causes **lost recent transactions, split-brain, or reverted state**. Depending on component:

- Enable maintenance/read-only mode or drain traffic at ALB/SLB.
- Stop scheduled jobs and queue consumers **after checkpointing**.
- Enforce **fencing/leader ownership** between active and standby during failover so two writers never run concurrently.
- Do not halt unrelated services if only restoring one file; keep isolation minimal.
- Record **cutover timestamps and transaction positions** for post-incident reconciliation.

## 6. ECS: Restoring a Whole Instance vs. Only Disks/Files

### 6.1. Choosing Cloud Backup ECS Instance Backup vs. Direct Snapshots

**Cloud Backup ECS Instance Backup** uses the snapshot service to protect system/data disks by policy, supporting **in-place instance restore, cloning a new instance, or cloning individual disks**. It fits restoring an entire host (OS/configs/disks) without manual rebuilds. Requires enabling Cloud Backup and the snapshot service beforehand with valid policies/retention.

**ECS Snapshot Service** protects single or multiple disks directly. Single-disk snapshots default to **crash-consistent**; unflushed RAM contents are not guaranteed. Self-managed DBs on ECS need **application-consistent snapshots** with verified support (e.g., Windows VSS or validated Linux flush/quiesce scripts). Multi-disk consistency depends on disk types and features; never assume cross-disk consistency by default.

Notes from Cloud Backup docs:

- ECS instance backup supports **instance-level** crash-consistency across disks when **all** cloud disks are ESSDs; otherwise verify per-disk consistency.
- **Local disks are excluded from ECS Instance Backup**; local storage requires separate file/database backup methods where supported.
- Avoid overlapping schedules between Cloud Backup ECS instance backup and native snapshot service on the same disk to prevent conflicts.
- Snapshots of encrypted disks inherit encryption/key requirements; recovery requires key access.

### 6.2. Restore In-Place: A Destructive Action

Cloud Backup workflow:

1. Open **Cloud Backup Console → Backup → ECS Instance Backup** and pick the region.
2. Locate the ECS and target **recovery point**, verifying backup ID/time/disks.
3. **Stop the ECS before direct restore** and ensure no backup job is actively running.
4. Authorized approver executes **Restore** on the original instance.
5. Monitor **Jobs** until restore completes, then boot per plan.
6. Verify OS, disks, apps, networking, credentials, and health.

**Warning:** direct restore resets all protected cloud disks to **their exact backup-point state**; **all newer writes after that point on those disks are permanently erased**. Therefore, never use in-place restore just to retrieve one deleted file: restoring to a **new disk/instance** to extract needed files is far safer.

### 6.3. Clone New Instance: Preferred for Inspection

When the original instance still exists, cloning lets you:

- Launch an ECS from a backup point **without overwriting the live host**.
- Attach restricted vSwitches/SGs without accidentally exposing services publicly.
- Mount/inspect data, run smoke tests, and diff configs.
- Cut traffic over to the new host cleanly, or simply extract rescued data.

If the original ECS **has been released**, Cloud Backup docs specify you must **clone** from the backup point to build a new ECS; direct restore into a non-existent instance is impossible. Cloned ECS instances may receive different network settings; check private IPs, DNS, SLB/ALB, identity, SSH/Windows domain membership, and certificates. Cloned ECS instances and new disks incur new resource costs.

### 6.4. Cloning a Disk Instead of Rolling Back

When a **data disk** has filesystem corruption or a user deleted a folder:

1. Select a recovery point prior to the fault.
2. Use Cloud Backup **Clone Disk** or create a disk from a snapshot per supported features.
3. Attach the new disk to a **recovery/isolated ECS** to avoid data conflicts with production processes.
4. Mount **read-only first**, verify filesystem, checksums, and target files.
5. Copy needed files/table dumps to the destination through a reviewed process.
6. Keep the original disk and backups intact until validation completes.

On Linux, read-only inspection commands in staging:

```bash
lsblk -f
df -hT
mount | head -n 30
journalctl -p err --since "1 hour ago" --no-pager
```

Never put `mkfs`, `fdisk`, `fsck -y`, or `mount -o rw` into automated recovery scripts without verifying device paths; targeting the wrong block device destroys data. For root disk rollbacks and encrypted disks, check current docs for your OS and disk type.

### 6.5. Restoring ECS Files with Cloud Backup

**Cloud Backup ECS File Backup** handles files/folders via Essential and Standard modes matching scope/schedules. Once valid backups exist:

- Select the **recovery point** and exact files/folders.
- Restore to the **original ECS**, a **new ECS**, or supported targets; a new ECS may need the backup client installed and activated.
- Verify owners, file modes, symlinks/app compatibility, and service readability.
- Never overwrite production files before comparing newer versions against older copies.

File restore limitations can include special file types such as sockets/hard links, so review feature limits rather than assuming exact inode-for-inode POSIX restoration.

## 7. RDS MySQL: Point-in-Time Restore and Selective Recovery

### 7.1. Data Backups and Log Backups Serve Distinct Roles

For **ApsaraDB RDS for MySQL**, complete recovery typically pairs **data backups** (instance-level full physical/logical) with **binary log backups** for **point-in-time recovery (PITR)**. Binlogs alone cannot restore without a matching base backup.

- **Restore from backup set:** restores data to the exact timestamp of that backup set.
- **PITR:** uses a prior full backup plus a continuous log chain to restore to any valid timestamp within retention.
- **Restore databases/tables:** partial recovery where supported by engine/edition/instance mode; can restore into **new tables/new instances** for merging.
- **Full restore:** typically **creates a new RDS instance**, leaving the original untouched for forensics or extraction.

If log backups are disabled, PITR coverage changes or disappears. Per current docs, disabling log backups can delete older log backups shortly afterward; never toggle retention policies mid-incident without evaluating impact.

### 7.2. Procedure to Recover a Dropped Table

Suppose `orders` is accidentally dropped at **10:31 UTC**, while production RDS stays online accepting transactions.

1. Record timestamp, SQL/migration audit, DB instance ID, and owner; pause **only** relevant writers if needed to halt further corruption.
2. Confirm data and log backups cover **a point right before the mistake**, e.g., 10:30:59 UTC; watch clock precision and transaction commit boundaries.
3. In **RDS Console → Backup and Restoration → Data Restoration**, pick **restore by time** or DB/table restore where supported by engine/edition.
4. **Prefer restoring to a new RDS instance** or new table; never roll back all of production by default.
5. Verify table schema, primary keys, row counts, foreign keys, checksums/business samples, and app compatibility.
6. Plan a **conditional merge** back into production, avoiding overwriting valid rows inserted after 10:31.
7. Log backfill/reconciliation trails, run integration tests, and confirm APIs/workers do not replay bad events.
8. Clean up temporary restore instances per policy after retaining required evidence/retention.

Where in-instance database/table restore is supported, it may create tables with a suffix rather than overwriting directly. **Never assume a restore overwrites the source**; inspect dialog prompts and exact engine/edition behavior.

### 7.3. Full RDS Restore When the Database Is Untrustworthy

Full restore makes sense when:

- Ransomware or logic corruption hits many tables without clear boundaries.
- The DB instance is released/failed and replicas/failover cannot help.
- Rebuilding the entire DB environment in a prepared DR region/zone.

Flow: select recovery point → create **new RDS instance** → verify accounts/network/parameters/backups → restore → validate data → update app connection/credentials in Secret Manager → smoke test → cut over traffic → monitor. **RDS backups do not rebuild VPCs, RAM, DNS, app binaries, or external OSS links**; handle those in separate plan steps.

**HA caveat:** an RDS HA standby/replica is not an independent backup against accidental deletion. If an accidental `DELETE` replicates, both nodes lose the data identically. Historical backups/PITR are mandatory.

### 7.4. Post-Restore DB Verification

Illustrative read-only SQL checks run on the **restored database** against authorized tables/schemas:

```sql
SELECT COUNT(*) AS total_orders FROM orders;

SELECT MIN(created_at) AS oldest_order,
       MAX(created_at) AS newest_order
FROM orders;

SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status
ORDER BY total DESC;
```

These queries are basic sanity checks—they **do not prove** complete integrity. Reconcile order IDs, amounts, OSS invoices, accounting ledgers, foreign keys, and emitted/pending events. Watch read load and performance on large DBs.

## 8. OSS: Restoring One Object, a Prefix, or a Whole Bucket

### 8.1. Versioning: First Line of Defense on Accidental Delete/Overwrite

**OSS Versioning** retains historical versions upon overwrite/delete if enabled **before** the mistake occurred. OSS has no global recycle bin like a desktop OS; if neither versioning nor backups were enabled beforehand, recovery may be impossible.

Suppose `invoices/2026/INV-123.pdf` is overwritten.

1. Open OSS Console, pick bucket/region, go to `Object Management → Objects`.
2. Toggle **Previous Versions** and find the target object key.
3. Inspect `versionId`, LastModified, size/checksum, and permissions.
4. **Prefer restoring by copying the historical version** to become the current version; other versions remain preserved.
5. For critical data, restore the old version to a **temporary new key** first to verify checksum/content.
6. Promote the verified copy to current version only after DB/app cross-checks.
7. Log event ID, actor, object version ID, and restore reason.

**Never permanently delete a version** to "get a file back" unless explicitly guided. Permanent version deletion is irreversible. For delete markers, understand OSS versioning behavior: you cannot restore a delete marker itself; manipulate versions/markers per supported mechanics.

### 8.2. When Errors Affect Many Objects

Consider:

- **Cloud Backup OSS scheduled backup:** restores by recovery point, bucket, or prefix where supported. Requires activation, Cloud Backup authorization, and policy setup beforehand.
- **OSS cross-region replication (CRR):** helps during region outages, yet replication **can propagate bad deletes/edits** depending on rules; never treat live sync copies as immutable backups.
- **OSS Versioning + lifecycle:** retains prior versions per retention rules; lifecycle rules can purge noncurrent versions, so review carefully.
- **Retention/Object Lock** for tamper-proof compliance; review constraints and irreversibility of locked retention policies.

Per current Cloud Backup docs, OSS backup has **storage class limits**, supporting primarily **Standard and Infrequent Access**, not Archive/Cold Archive/Deep Cold Archive directly. Also **object ACLs are not backed up/restored by Cloud Backup**; reapply ACLs/bucket policies after restore. Restored IA objects may land as Standard per product rules.

### 8.3. You Cannot Roll Back Bucket Policies by Restoring Objects

Object bytes and **bucket configuration** live in separate layers. Restoring objects does not restore:

- Bucket ACLs, bucket policies, CORS, static hosting, lifecycle, or replication rules.
- KMS encryption defaults, default SSE, or RAM conditions.
- CDN/caching, custom domains, or routing.
- Application database references to version IDs.

Manage bucket configs via code-reviewed **ROS/Terraform**, and object data via versioning/backups; full-system recovery requires both.

## 9. ACK: Restoring Manifests and Persistent Volume Data

### 9.1. What Does ACK Backup Center Protect?

**ACK Backup Center** supports backing up/restoring and migrating stateless/stateful apps. Per Alibaba Cloud docs, it selects underlying engines by data type:

| Type | Mechanism | Restore Behavior |
| --- | --- | --- |
| **Kubernetes application YAML** | Velero stores resources into OSS | Recreates Deployment/Service/ConfigMap/PVC definitions in target cluster |
| **Cloud disk PV** | ECS disk snapshots via CSI/Backup Center | Restores into new disk/PV/PVC matching AZ/StorageClass |
| **NAS/OSS/CPFS/local/NFS and other volumes** | Cloud Backup per volume support | Restores files/volumes after backend and permissions are prepared |
| **Cross-region volumes** | Depends on backup path/volume type | Backup Center docs note **cross-region data sync supports disk volumes**; do not assume NAS/local volumes work |
| **Cluster settings/infrastructure** | IaC, ACK provisioning, external governance | Must rebuild cluster, CSI/add-ons/CRDs/RAM/VPC separately if cluster is lost |

**Backing up YAML does not back up bytes inside PVCs.** Conversely, disk snapshots without manifests, StorageClasses, and compatible CSI plugins will not mount cleanly onto a fresh cluster.

### 9.2. Restoring a Stateless Deployment

If only an image/config broke or a Deployment was accidentally deleted:

1. Inspect GitOps `desired manifests` and confirm the last healthy Git commit/image digest.
2. Use Argo CD/Flux sync to **recreate** the Deployment/Service/ConfigMap from Git; no full backup needed if no state was lost.
3. Check `ImagePullBackOff`, RBAC, ConfigMaps, Secret references, Ingress, and probes.
4. Wait for rollout `Available`, verifying APIs and error rates.
5. If a Git commit caused the fault, merge a **Git revert PR** per release policy rather than hot-patching live state that GitOps will overwrite.

### 9.3. Restoring Stateful PVCs/Applications

For stateful workloads:

1. Identify exact Namespace, PVC, PV, StorageClass, CSI driver, backing disk/NAS/OSS, and Kubernetes version.
2. Confirm backup jobs/volume snapshots succeeded and cover the actual PVC/PV data.
3. Create a **separate namespace/test cluster** and apply a **PVC restore prefix/suffix** where supported to avoid colliding with live volumes.
4. For block disks, remember disks mount only within supported AZs/scopes. Across AZs/regions, replicated snapshots and properly provisioned volumes are required.
5. Never mount a **`ReadWriteOnce` disk** onto two Pods/clusters simultaneously; fence/stop old producers first.
6. Run schema/data checks, then switch workloads to the verified PVC via approved GitOps rollouts.
7. Monitor disk throughput, permissions, CSI/attach events, and app health.

**Note:** Backup Center enforces Kubernetes version, CSI, and `migrate-controller` prerequisites; resources in `Terminating` state during backup may be skipped. Check current requirements before relying on recovery.

### 9.4. Restoring an Entire ACK Cluster

If an entire ACK cluster fails, clicking "Restore YAML" is nowhere near enough. You need:

- IaC rebuilding **VPC/vSwitches/SGs, ACK cluster/node pools, storage/network add-ons, CSI, ingress controllers**, RAM/RRSA, and domain/network access.
- Installing **CRDs/operators** at compatible versions before restoring custom resources that depend on them.
- Installing/restoring **GitOps controllers**, repo credentials, and Argo CD projects/secrets.
- Restoring apps and data from Backup Center in sequence: databases/identity → shared volumes → services.
- Preventing two clusters from writing concurrently to shared storage backends/queues without fencing.
- Cutting over DNS/SLB, running smoke tests, operating in DR, and planning failback.

## 10. Full-System Recovery: An Ordered Plan

### 10.1. When to Activate Disaster Recovery?

Trigger full-system recovery when impact breaches RTO/RPO or multiple dependencies cannot recover independently: region outage, lost VPC/ACK, widespread ransomware, corrupted identity/permissions, or simultaneous app and data loss. DR activation requires an **incident commander** and pre-defined triggers—never wait until backups expire.

DR topologies commonly include:

- **Cold standby:** IaC/backups ready; provision compute on disaster; higher RTO, lower cost.
- **Warm standby:** partial networking/compute/data replicas pre-warmed; faster recovery, higher cost.
- **Active-passive:** standby environment running or near-ready; requires lag checks and failover orchestration.
- **Active-active:** multiple regions serving live traffic simultaneously; highest complexity for consistency, write conflicts, and routing—never achieved by backups alone.

**Do not confuse HA with DR:** multi-AZ inside one region survives zone faults, yet does not survive full region loss or user-driven logical deletions.

### 10.2. Recommended Full-System Sequence

```mermaid
flowchart TD
    DET["Incident: scope assessment + evidence preservation"] --> DEC{"Activate DR?"}
    DEC -->|No| COMP["Component restore runbook"]
    DEC -->|Yes| FREEZE["Freeze writes + fencing + choose recovery set"]
    FREEZE --> ID["IAM/RAM, KMS keys, Secrets, recovery rights"]
    ID --> NET["IaC: VPC, routes, SG, NAT, core DNS"]
    NET --> DATA["RDS PITR, OSS, ECS disks, ACK PVs"]
    DATA --> PLAT["ACK/ECS/ACR, CSI, add-ons, app manifests"]
    PLAT --> VER["Validate data/schema/event offsets and health"]
    VER --> CUT["Canary traffic → DNS/SLB cutover"]
    CUT --> MON["Monitor SLOs, RPO/RTO, fresh backups"]
    MON --> BACK["Failback plan, postmortem, drills"]
    COMP --> VER
```

**Order may adapt** when restoring data requires another prerequisite first (e.g., Cloud Backup client on ECS needs networking up first). Treat this as a **dependency graph**, not a rigid linear list. At minimum:

1. **Declare incident and select recovery point:** timestamps, backup IDs, confidence level, expected RPO, overwrite vs. clone decision.
2. **Isolate and fence:** cut writes to the broken primary, prevent dual writers/consumers, preserve logs/evidence.
3. **Identity, keys, and permissions:** prepare RAM roles/STS, KMS keys, Secrets Manager, certificates, authorized service-linked roles.
4. **Network foundation:** VPC, vSwitches, routes, SGs, NAT, private endpoints, DNS, peering/VPN if needed.
5. **Data:** RDS full/PITR, OSS backups/replicas, ECS disks, and ACK volumes at consistent checkpoints.
6. **Runtime:** ECS/ACK/ACR image digests, add-ons, CSI, gateways/ingress, verified GitOps/ROS/Terraform state.
7. **Business validation:** controlled read/write canary APIs, order/invoice counts, event queues, security policies.
8. **Cutover:** ALB/SLB/DNS with pre-lowered TTLs, updated allowlists, traffic monitoring, rollback path.
9. **Stabilize:** enable fresh backups in DR; keep old primary write-locked until reconciliation finishes.
10. **Failback/postmortem:** decide whether/when to return to the original region, syncing new writes cleanly without split-brain.

### 10.3. High-Level Region DR Runbook Example

```yaml
# Simulated operations template; NOT an executable API/ROS template.
incident_id: INC-DR-EXAMPLE
source_region: ap-southeast-1
target_region: eu-central-1
mode: cold-standby
recovery_point_utc: "2026-11-29T10:20:00Z"
rto_target_minutes: 180
rpo_target_minutes: 30
authority:
  incident_commander: sre-oncall
  data_owner: order-platform
  security_approver: security-team
preconditions:
  - source_write_fenced
  - target_region_quota_checked
  - kms_key_access_verified
  - backup_replication_complete_for_selected_points
stages:
  - restore_identity_and_network
  - restore_rds_and_object_data
  - restore_ack_volumes_and_workloads
  - verify_business_invariants
  - canary_then_cutover
validation:
  - no_dual_writer
  - order_count_and_payment_reconciliation
  - invoice_objects_accessible
  - error_rate_and_latency_within_slo
```

Do not treat YAML RTO/RPO entries as provider guarantees. Only **drills at realistic data volumes and loads** prove targets are achievable.

## 11. Cross-Region: Replication Is Not Independent Backup

### 11.1. Cloud Backup Cross-Region Backup

Per Cloud Backup docs, a **source backup vault** can replicate backups to a **replication target vault** in another region **asynchronously**. Target vaults serve DR restores and impose vault type, retention, and encryption rules. RPO **is not zero by default**; inspect the timestamp of the last synced copy.

Key details:

- For **ECS whole-instance backup**, cross-region replication is configured inside the **backup policy** (unlike vault-replication flows for certain other sources).
- Replication target vaults are normally **read-only** while replicating; never try running new backup jobs into them.
- Targets must use compatible encryption; customer KMS-encrypted backups require valid keys and permissions at the restore site.
- Not every **source type or free trial vault** supports cross-region backup.
- Retention, archive tier, and stop-replication rules apply: never assume target copies stay forever.
- Replication moves **backup data only**—it does not build VPC, IAM, ACK, app code, or DNS.

### 11.2. OSS CRR and Delete Operations

OSS Cross-Region Replication copies objects to a target bucket, helping during region outages. Still:

- Depending on rule settings, deletions or overwrites can propagate to the target region.
- Target copies can lag because replication is asynchronous.
- Versioning/retention and Cloud Backup may need **independent** setup against logical deletions.
- On region failover, point apps to the target bucket/endpoint and ensure RAM/KMS permissions and CORS/policies match.

For ransomware defense, establish **privilege/admin separation** and anti-delete/immutability policies per product—never just a copy sharing the same delete permissions as the source.

## 12. Event Systems: Preventing Replay Loops and Split Divergence

An often overlooked hazard: the database restores to 10:20, yet queues still hold messages produced up to 10:30. Starting consumers immediately can **double-charge payments, send duplicate emails, or create duplicate orders**.

Essential controls:

1. **Fence producers/consumers** during failover so only one environment emits events or mutates data.
2. Attach a **business event ID / idempotency key** so duplicate handling is safe.
3. Use a transactional outbox or equivalent to reconcile DB commits against event publishing.
4. Check **offsets/acks/retries/dead-letter queues** and retention before resuming consumers.
5. Identify the `[recovery_point, failover_time]` window needing replay or reconciliation.
6. For critical flows (payments/invoices), **reconcile with external providers**, since DB restore cannot undo third-party completions.

Example:

```text
09:59  Order #123 committed in RDS
10:00  Event payment.requested published
10:01  Payment provider confirmed charge
10:02  Order status updated to PAID
10:05  RDS backup point
10:10  Incident; RDS restored to 10:05

If payment.requested remains in the queue and is re-consumed,
the consumer must recognize the same idempotency key and not charge twice.
```

Never claim "end-to-end exactly-once" solely because a broker supports transactions/acks; business correctness usually requires application-layer idempotency and reconciliation.

## 13. Safe Recovery Workflow: Restore-to-New First, Cutover Second

### 13.1. Component Recovery Pattern

```mermaid
flowchart TD
    INC["Resource fault"] --> SEL["Identify exact resource/version/recovery point"]
    SEL --> TEST["Restore-to-new in isolated environment"]
    TEST --> CHECK["Checksum/schema/business validation"]
    CHECK --> OK{"Data valid?"}
    OK -->|No| ALT["Pick alternate point / investigate backup"]
    ALT --> TEST
    OK -->|Yes| MERGE["Plan merge or cutover, back up current state"]
    MERGE --> CHG["Approval + controlled execution"]
    CHG --> VER["Verify read/write + monitoring"]
    VER --> DONE["Close incident, document lessons learned"]
```

**Why choose restore-to-new:** preserves post-backup writes, gives time to inspect copies, and avoids targeting the wrong resource. Note that restore-to-new consumes extra resources/costs, requires quotas, and adds provisioning time that must enter RTO budgets.

### 13.2. Verification Windows

**Technical verification:**

- Backup job status, exact source/target IDs, reasonable checksums and sizes.
- Filesystems mounted, DB schemas/tables intact, Kubernetes PVCs attached, matching app versions/image digests.
- KMS decrypt and Secrets Manager roles work; APIs do not return access denied.
- Zero dual active writers; recovered test data does not leak writes into production.

**Business verification:**

- Linked orders and invoices readable; business invariants pass.
- Quantities/totals/payment statuses reconciled.
- Jobs and message consumers do not emit duplicate side effects.
- 5xx rates, p95/p99 latency, and error logs within SLO.
- Data owners confirm critical transactions are intact.

**Post-cutover verification:**

- Routing, TLS, DNS, CORS, caches, and allowlists match the new region.
- Fresh backups running/scheduled; monitoring and alerts switched over.
- Old primary kept non-writable until approved failback/retirement.

## 14. Security and Compliance During Recovery

| Issue | Risk | Control |
| --- | --- | --- |
| **Backups hold PII/credentials** | Restore admins might view out-of-scope sensitive data | Least-privilege RAM, audits, data masking in staging |
| **KMS key disabled/deleted** | Ciphertext intact yet undecryptable | Protect keys, DR-capable key plan, periodic decrypt tests |
| **Vault/bucket shares production rights** | Ransomware/accidental delete hits backups too | Role separation, retention/backup locks/immutability where supported |
| **Sensitive data crosses regions** | Violates data residency and privacy rules | Verify regions, encryption, legal sign-off before replication |
| **Restored to public VPC/SG** | Exposes databases, buckets, or internal services | Isolated targets; audit SGs, bucket ACLs/policies, endpoints |
| **Old backup holds outdated OS/image** | Known vulnerabilities reappear post-restore | Patch/scan and control egress before admitting traffic |
| **Logs/tickets leak snapshot metadata** | Exposes secrets and resource IDs | Redact logs; store evidence with restricted access |
| **Backup contains infected data** | Restore reintroduces malware | Scan in an isolated environment before cutover |

For customer-managed KMS keys: ciphertext can be copied, yet **cannot be decrypted without key material and permissions**. Ensure key recovery plans match the data layer's RTO/RPO, not just objects/disks.

**Never test ransomware defense by running real malware** in organizational environments. Use controlled fault injection or synthetic datasets for safe drills.

## 15. Cost Modeling and RTO/RPO Trade-Offs

### 15.1. Cost Components

- **Cloud Backup:** software/backup storage, cross-region vault replication, restore resources per feature.
- **ECS Snapshots:** snapshot storage, replication/transfer, and newly cloned disks/instances.
- **RDS:** backup retention/log backup storage, newly created restore instances, and data transfer.
- **OSS:** all historical versions/storage, API requests, egress/restore, CRR, and backups.
- **ACK Backup Center:** feature itself may carry no separate surcharge, yet consumes OSS snapshots, Cloud Backup, compute/storage.
- **Warm/active DR:** standby ECS/ACK/RDS in another region, networking/DNS, monitoring—much higher than cold standby.
- **KMS/keys:** key instances/quotas/requests and cross-region key operations.
- **Drills:** staging environments, restore trials, engineering/on-call time, and controlled disruption costs.

**No single flat USD price** covers all backup/restore workloads; inspect current pricing by region, class, edition, retention, and network transfer.

### 15.2. Simple Estimation Formula

Suppose 2 TB of critical data changes by 100 GB/day, retained 30 days, with quarterly restore drills. Separate budget items:

```text
monthly_backup_cost ≈
  snapshot_or_vault_storage
  + backup_software_usage
  + cross_region_replication_and_traffic
  + data_transfer_and_api_requests
  + restore_drill_compute_and_storage
  + monitoring_and_key_management

RTO_budget >=
  detection_and_approval
  + infrastructure_provisioning
  + data_restore_duration
  + integration_validation
  + traffic_cutover

RPO_actual = failure_time - latest_business_consistent_recovery_point
```

Do not multiply raw capacity naively: incremental snapshots, deduplication, compression, historical version retention, provisioned throughput, and cross-region fees change actual spend. **Total RTO is typically governed by the slowest stage or sequential dependency chain**, not merely the time to copy 2 TB.

### 15.3. Sample Protection Tier Matrix

| Service Layer | Sample Target RTO | Sample Target RPO | Strategy |
| --- | --- | --- | --- |
| Stateless API | 30 minutes | 0 for code/config in Git/ACR | Rebuild ACK + GitOps from image digests |
| ECS worker with temp files | 2 hours | 1 hour | Cloud Backup ECS/file or IaC rebuild; verify what is truly stateful |
| Business RDS | 2 hours | 15 minutes | Backups + PITR, DR region per need |
| OSS invoices | 4 hours | 1 hour | Versioning + scheduled backup/CRR per policy |
| Whole system | 4 hours | 30 minutes | Consistent recovery set and verified DR runbook |

Matrix figures are **training assumptions**, not Alibaba Cloud SLAs. If the whole system targets a 30-minute RPO while one layer guarantees only a 1-hour RPO, **the overall system cannot promise a 30-minute RPO** without reconciling that layer.

## 16. Common Fault-Handling Runbook

| Symptom | Common Cause | Verification / Action |
| --- | --- | --- |
| ECS in-place restore refuses to run | Instance not stopped or active backup job running | Check instance status and active jobs; do not force via another API |
| Recent data lost after instance restore | Rolled back all protected disks to older point | Check recovery point, PITR independent data, reconcile losses |
| Cloned ECS boots, service unreachable | Different IP/vSwitch/SG/DNS, missing certs/identity | Compare network/SG, SLB targets, app configs |
| Cloned disk fails to mount | Wrong device/AZ, filesystem, encryption key | Use `lsblk -f`, check disk ID and KMS, mount read-only |
| RDS lacks time selection | Log backup off, retention expired, unsupported engine/edition | Verify data backups and binlog chain |
| New RDS readable, app fails | Different endpoint, whitelist/VPC, account, schema version | Inspect Secrets, JDBC URL, schema migrations, grants |
| Deleted OSS object lacks historical version | Versioning off or noncurrent version purged | Check Cloud Backup/replica; do not assume recycle bin |
| Restored OSS object returns 403 | ACLs/bucket policies/RAM/KMS not restored | Reapply policies from IaC and test permissions |
| OSS backup missing Archive files | Feature does not support that storage class | Check limits; use appropriate retrieval/archive workflow |
| ACK manifests exist, PVC empty | Only YAML backed up; volume data unprotected | Verify Backup Center data protection job/snapshots |
| PV fails to attach on new ACK | AZ/CSI/StorageClass mismatch or disk attached elsewhere | Inspect VolumeAttachment, driver, zone, fencing |
| Argo CD restores wrong version | Desired Git points to newer release than backup | Pin revision/digest to recovery set; review sync |
| Queue duplicates payments post-restore | Consumer replay lacks idempotency | Stop consumer, reconcile external payments, fix handler |
| DR region fails to run | Missing quotas, KMS keys, VPC, ACR images, or DNS | Check dependency map and run periodic drills |
| Backup Completed yet data broken | Crash consistency, corrupted backup, schema mismatch | Restore-to-new and run integrity/business invariant checks |
| Cross-region vault lacks target point | Replication lag/retention/archive limits | Check replication status and destination backup timestamps |
| Costs jump after drill | Uncleaned ECS/RDS clones and snapshots | Clean up under approval while preserving evidence/real backups |

## 17. Recovery Drills: Proving RTO/RPO by Measurement

### 17.1. Testing Schedule

| Drill | Sample Cadence | Purpose |
| --- | --- | --- |
| Restore single OSS object/version | Monthly | Prove versioning and checksums |
| Restore ECS file to new instance | Quarterly | Verify client, permissions, recovery window |
| RDS PITR to new instance | Quarterly | Measure RPO, provisioning time, and data validation |
| ACK PVC + manifests to test namespace | Quarterly | Confirm Backup Center protects both YAML and volumes |
| ECS instance backup clone | Quarterly / semi-annually | Verify boot/network/application |
| Full-system DR simulation in another region | Semi-annually / annually or per risk | Measure end-to-end RTO/RPO and missing dependencies |
| Failback rehearsal | After major DR drills | Prove split-brain prevention and sync of new data |

Cadences are **samples**; stricter organizations increase frequency. Never drill by deleting production data without full safeguards.

### 17.2. Timestamps to Record

```text
T0  Incident detected
T1  Incident declared, scope + authority confirmed
T2  Recovery point selected and writers fenced
T3  Target network/identity/KMS ready
T4  Restore jobs completed
T5  Technical integrity checks passed
T6  Business validation passed
T7  Traffic cutover completed / service accepted
T8  New backups and monitoring enabled

Observed RTO = T7 - T0
Observed RPO = T0 - consistently restored data timestamp
Total data restore duration = T4 - T3
Business validation duration = T6 - T4
```

Remember **RPO** uses the timestamp of consistently recoverable data—never blindly the backup job end time. Replication lag and post-snapshot writes must be accounted for.

### 17.3. Evidence for Each Test

- Backup job IDs, policies, retention, protected resources, volume types.
- UTC timestamps, regions, and permitted instance IDs; Git SHA and image digests.
- Checksums, row counts, sampling logic, business tests, and reconciliation reports.
- KMS/RAM access checks, cloud network checks, restore job statuses.
- Encountered errors, resolution time, and incurred costs.
- RTO/RPO pass/fail verdict and **action items with owners/deadlines**.

A `Backup job succeeded` check **never replaces** proof of actually restoring into a test environment and having the app process data cleanly.

## 18. Practice Across Both Recovery Scopes

### Part A — Design

1. Draw the dependency graph for Java `order-api` spanning VPC, ECS/ACK, RDS MySQL, OSS, RAM/KMS, ACR, DNS/ALB, and event queues.
2. Define target RTO/RPO by component group and **overall system**.
3. Specify backup mechanisms and a recovery point catalog with owners/retention/regions.
4. Explain when to choose restore-to-new, when in-place is mandatory, and who approves.

### Part B — Component Recovery: OSS

1. In a **private lab bucket with versioning pre-enabled**, upload a text file with a checksum.
2. Overwrite it with new content; locate the older version ID.
3. Restore the old version to a **new key**, read it back, and compare checksums.
4. Once verified, copy the old version to become the current version in the test environment.
5. Document lifecycle/retention and RAM permission effects—never permanently delete retained versions.

### Part C — Component Recovery: RDS or Simulation

1. Create a small table in **staging** RDS MySQL or a synthetic dataset with business-ID rows.
2. Verify base backups and authorized log backups/PITR; record transaction timestamps.
3. Run **restore-to-new** to a point before a lab edit/deletion (if engine/edition permits).
4. Execute read-only SQL checks, compare against baseline, and explain how to merge newer data.
5. Never run full production rollbacks; if lacking permissions, document the plan and mark results "simulated."

### Part D — ECS/ACK

1. Choose Cloud Backup ECS instance/disk or ACK Backup Center per lab workload.
2. Create a fresh backup; record job ID, consistency mode, and protected volumes.
3. Clone/restore to a new instance/namespace; inspect OS/app or PVC data.
4. Verify the right volume restored alongside permissions, networking, and app health.
5. Log restore duration and resource costs incurred during the drill.

### Part E — Full-System DR Tabletop

1. Simulate a **region outage** at T0.
2. Order recovery across identity/network/data/workloads/routing.
3. Choose RDS and OSS recovery points keeping DB rows ↔ object versions aligned.
4. Compute actual RPO from **data timestamps** and map RTO across T0–T8.
5. Describe fencing producers/consumers, restoring KMS/Secrets, switching DNS/ALB, and failback.
6. Run checklist validation; note items unrecoverable from existing backups alone.

**Pass criteria:** distinguishes full-system vs. component scope by blast radius; chooses valid recovery points and knows which restores overwrite data; explains differences across ECS instance/file/disk, RDS PITR, OSS versioning, and ACK volume backups; covers business validation, permissions, KMS, cross-region constraints, replay prevention, and measured RTO/RPO evidence.

## 19. Review Questions

1. Why shouldn't deleting a single OSS object trigger a full RDS and ECS rollback?
2. If an ECS direct restore runs at 10:30 using a 10:20 backup, what happens to data written between 10:20 and 10:30?
3. What is the difference between cloning an ECS disk and an in-place restore?
4. Why is a crash-consistent snapshot insufficient to guarantee consistent recovery for a live Java/MySQL database?
5. Which backup types does RDS MySQL PITR require, and what timestamp should you pick before an accidental `DROP TABLE`?
6. Can OSS Versioning recover a version that was permanently deleted?
7. Why doesn't enabling CRR guarantee backups against deletions or ransomware?
8. Does ACK Backup Center backing up YAML via Velero mean PVC data is also backed up?
9. What can happen if both regions start queue consumers simultaneously after failover?
10. Why doesn't a GitOps Deployment revert restore mutated DB/OSS data?
11. If KMS keys or RAM permissions are missing in the DR region, what happens to encrypted backups?
12. How do target RTO/RPO differ from RTO/RPO measured during drills?
13. Why must you configure fresh backups and monitoring in the DR environment immediately after cutover?
14. Which conditions demand **full-system recovery** rather than restoring a single component?

## 20. Official References

- [Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview): protecting files, disks, instances, and databases on ECS.
- [Cloud Backup — Back up an ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): backup policies, consistency, and local disk limits.
- [Cloud Backup — Restore an ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-an-ecs-instance): in-place/clone restore and post-backup-point overwrites.
- [Cloud Backup — Restore a disk](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-a-disk): disk rollback vs. cloning a separate disk.
- [Cloud Backup — Restore files to ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-files-to-an-ecs-instance): source/target instances and backup clients.
- [ECS — Manually create a disk snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot): crash consistency and snapshot policies.
- [ECS — Create application-consistent snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-application-consistent-snapshots-in-the-ecs-console/): flush/quiesce and constraints.
- [RDS MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance): restoring backups to a new RDS instance.
- [RDS MySQL — Log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature): binlogs and PITR.
- [RDS MySQL — Restoration methods](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restoration-1/): full DB, table/database, point-in-time, and limits.
- [OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/): object history across overwrites/deletes.
- [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket): copying historical versions, delete markers, and permanent deletions.
- [OSS — Scheduled backup](https://www.alibabacloud.com/help/en/oss/user-guide/configure-scheduled-backup): Cloud Backup OSS, storage class/ACL limitations.
- [OSS — Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview): versioning, replication, and data protection.
- [ACK — Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/): Velero YAML, disk snapshots, Cloud Backup volumes, and cross-region.
- [ACK — Back up and restore applications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster): prerequisites, migrate-controller, CSI, and operations.
- [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup): replication target vaults, supported data, and retention constraints.

*Compiled for the `CLOUD_PROVIDERS_ALIBABA` module and cross-referenced against Alibaba Cloud sources as of **2026-11-29**. Specific features, regions, editions, billing, instance types, storage classes, and recovery capabilities vary by live configuration; consult current guides and verify via a test restore before production execution. This completes the knowledge authoring step; academic Content QA follows in the next workflow stage.*
