# Cloud Backup and Designing Workload Protection Policies

## 1. Why Is a Workload Protection Policy Needed?

An application on **Alibaba Cloud** can span multiple layers: Spring Boot APIs on ECS or Container Service for Kubernetes (ACK), ApsaraDB RDS storing transactions, Object Storage Service (OSS) storing invoices, Apsara File Storage NAS storing shared files, and EventBridge/Message Queue handling background tasks. When accidental deletion, ransomware, bad application updates, data corruption, or a region outage occur, recreating servers is only a small piece of recovery. Data, access permissions, configurations, and service startup order all need protection.

**Cloud Backup** is Alibaba Cloud's backup, recovery, and backup lifecycle management service. It supports many cloud and on-premises data sources with capabilities such as backup schedules, retention, backup vaults, backup replication, encryption, immutable backups, and recovery-point restoration. Exact features vary by data source type and region.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design secure, scalable, observable, and cost-controlled infrastructure. This lesson belongs to the **Backup and Recovery** chapter and focuses on building a **workload protection policy** rather than merely turning on a backup job.

After this lesson, learners will be able to:

- Classify data and define **Recovery Point Objective (RPO)** and **Recovery Time Objective (RTO)** per workload.
- Choose appropriate backup mechanisms for **ECS instances, ECS files, OSS, NAS, Tablestore, databases on ECS, and ACK**, distinguishing them from RDS-managed backups.
- Design backup policies: sources, frequencies, start times, retention, special retention, archiving, replication, security, and owners.
- Understand the difference between a **backup vault** and an **ECS instance snapshot**; avoid confusing snapshots with independent out-of-region copies.
- Restrict RAM permissions and properly apply encryption/KMS and immutable backups.
- Design **restore drills**, verify data consistency, and measure actual RPO/RTO.
- Monitor jobs, detect unprotected resources, troubleshoot errors, and optimize storage costs.

## 2. Defining Recovery Objectives Before Choosing Services

### 2.1. RPO and RTO Are Different Commitments

**RPO** describes the maximum acceptable data loss, measured from the last usable recovery point to the incident time. **RTO** describes the maximum acceptable time to restore service to a defined operational level.

Example retail system:

| Workload / Data | Target RPO (Hypothetical) | Target RTO (Hypothetical) | Meaning |
| --- | --- | --- | --- |
| Orders MySQL | 15 minutes | 60 minutes | Must not lose over 15 minutes of data; transactions back within 1 hour |
| PDF invoices on OSS | 4 hours | 4 hours | Invoices newer than 4 hours can be regenerated from another source if process allows |
| Shared data on NAS | 24 hours | 8 hours | Accepts prior day's recovery point, slower recovery |
| ECS holding app code | 24 hours | 2 hours | Code/config can be redeployed; local data must be evaluated separately |
| Dev environment with synthetic data | 48 hours | 24 hours | Prioritizes lower cost over production standards |

Values in the table are **illustrative business requirements**, not default RPO/RTO guarantees from Cloud Backup.

If backups run only **every 24 hours**, a workload normally cannot expect a 15-minute RPO from that policy alone. Yet scheduling every 15 minutes **does not automatically guarantee a 15-minute RPO**: jobs take time to run, can fail, can be skipped if the prior job is still running, the latest point may lack consistency, and off-site replication is asynchronous.

~~~text
07:00         07:15         07:30         07:35
|-------------|-------------|-------------X  Incident
 Completed     Backup runs    Job queued/failed
 backup        but no valid
               point yet

Newest usable recovery point: 07:00
Actual time-based RPO: 35 minutes
~~~

**RTO** includes detection, recovery decision, permission grants, retrieving data from Standard/Archive tiers, restoration, correctness validation, and returning traffic. A "restore completed" job does not mean the business system has met RTO.

### 2.2. Workload Criticality and Retention Requirements

Before building a policy, classify by:

- **Criticality:** direct revenue, supporting systems, test/dev, irreplaceable vs. rebuildable data.
- **Rate of change:** rapidly growing data, mostly static data, or rebuildable from primary sources.
- **Consistency:** whether disk snapshots suffice or database-aware backups, transaction logs, and app-consistent points are required.
- **Incident blast radius to survive:** single file deletion, ECS failure, account compromise, ransomware, or full region loss.
- **Business/legal retention:** how long to keep, who authorizes deletion, whether immutable/WORM is required.
- **Data location and access:** which region backups reside in, whether cross-region replication is permitted, who may restore.
- **Cost/performance:** whether data needs rapid restore reads or can tolerate Archive retrieval latency.

**One blanket policy for every workload is usually wrong.** Sensitive transactions require frequent recovery points and data validation; lab environments may only need nightly backups or IaC rebuilds.

## 3. What Components Make Up Cloud Backup?

### 3.1. Backup Source, Client, Plan, Policy, and Vault

| Component | Meaning | Example |
| --- | --- | --- |
| **Backup source** | Data source to protect | ECS files, OSS bucket, NAS, Tablestore, DB on ECS |
| **Backup client** | Software collecting and restoring data for certain source types | Client on ECS for file/database backups |
| **Backup policy** | Shared rules for schedule, retention, and extra protections | Daily backup, 30-day retention, cross-region if available |
| **Backup plan/association** | Links a data source to a policy or protection config | Invoices bucket linked to `invoice-daily` policy |
| **Recovery point** | Usable data checkpoint from a completed job | Backup point from 23:00 on Nov 28 |
| **Backup vault** | Cloud Backup repository storing backup data per source type; has Standard/Archive | General Backup Vault for ECS files/OSS/NAS |
| **Replication target/mirror vault** | Vault copy in another region per corresponding feature | Recovery vault when source region is unavailable |
| **Restore job** | Job moving data from a recovery point to source or another target | Restore folder to a new ECS |

For most file/object/database backups, data goes into a **backup vault** suited to the source type. However, **ECS instance backup (whole instance)** currently relies on **ECS cloud disk snapshots** and **does not require creating a backup vault**; storage/snapshots and replication follow that mode's policies. Do not extrapolate vault behavior directly to instance snapshots.

~~~mermaid
flowchart LR
  SRC["ECS files / OSS / NAS / CPFS"]
  TAB["Tablestore"]
  DB["MySQL / Oracle / SQL Server on ECS"]
  ACK["ACK apps / PVs"]
  ECSP["Whole ECS instance"]
  POLICY["Cloud Backup Policy Center<br/>(for supported sources)"]
  V1[("General / specific backup vault")]
  V2[("Database backup vault")]
  V3[("Container backup vault")]
  VT[("Tablestore backup vault")]
  SNAP[("ECS snapshot / snapshot group")]
  REMOTE[("Mirror vault or other-region snapshot")]
  RESTORE["Restore / recovery drill"]
  SRC -->|"supported plan + policy"| POLICY
  POLICY --> V1
  TAB -->|"supported plan + policy"| POLICY
  POLICY --> VT
  DB -->|"DB backup workflow"| V2
  ACK -->|"ACK application backup / Cloud Backup integration"| V3
  ECSP -->|"instance backup policy"| SNAP
  V1 -.->|"replication as supported"| REMOTE
  SNAP -.->|"snapshot cross-region replication"| REMOTE
  V1 --> RESTORE
  V2 --> RESTORE
  V3 --> RESTORE
  VT --> RESTORE
  SNAP --> RESTORE
~~~

**Conceptual** diagram: ACK backups use a **container backup vault** and are managed from the ACK console, whereas Tablestore uses its dedicated vault type. Not every backup type is configured via Policy Center or supports cross-region replication. Vault/source types carry different limits; verify actual feature support before deployment.

### 3.2. Backup Types

- **Full backup:** reads all data to establish a baseline; typically heavier on the initial run.
- **Incremental backup:** stores changes since the prior backup; allows higher frequency, though dependency chains matter if the tech does not synthesize recovery points.
- **Incremental-forever:** first run is full, subsequent runs send only changes, and Cloud Backup synthesizes each recovery point like a full point for supported sources (e.g., OSS/NAS).
- **Application-consistent backup:** data is in a state valid for applications/transactions; differs from **crash-consistent** snapshots, which resemble a sudden power-off disk state.
- **PITR/transaction-log backup:** suited for databases needing recovery near an exact timestamp, **only when** the product/DB type and configuration actually support it.

Never label files or snapshots "application-consistent" without proper quiescing, transaction coordination, or verification results.

## 4. Selecting Protection Mechanisms by Alibaba Cloud Workload

| Workload | Relevant Protection Approach | Capabilities / Limits to Evaluate |
| --- | --- | --- |
| **Whole ECS instance** | Cloud Backup **ECS Instance Backup** (snapshot) | Disk snapshots, consistency groups as supported; **does not back up local disks**; no backup vault |
| **Files on ECS** | ECS File Backup Essential / Standard | Essential has fixed schedule; Standard supports custom policies, paths, bandwidth, and enterprise features |
| **Self-managed DB on ECS** | Cloud Backup ECS Database Backup | MySQL, Oracle, SQL Server; requires registration/precheck, DB account and backup privileges; test restores |
| **OSS bucket/objects** | Cloud Backup OSS Backup | Bucket/prefix config, backup plan; does not replace OSS versioning or access control |
| **File Storage NAS / CPFS** | Cloud Backup per file system type | Select file system/paths, permissions and data types, client if required |
| **Tablestore** | Cloud Backup Tablestore Backup | Select tables, supported full/incremental schedule; check policy configuration |
| **ACK stateful workload** | ACK application backup and Cloud Backup integration | Backs up app manifests and PVs per storage type; backup/restore primarily in **ACK console**, Cloud Backup console displays container backups |
| **ApsaraDB RDS managed database** | **RDS backup/PITR mechanisms**, plus evaluating DBS if extra features needed | Do not confuse with ECS Database Backup for **self-managed** MySQL/Oracle/SQL Server on ECS |
| **Function Compute / Event-driven** | Protect OSS/RDS/NAS/Tablestore and store configs in IaC/Git | Function code, env, triggers, secrets need redeploy workflows; do not assume "backing up a Function Compute instance" |
| **VMware/on-premises** | Cloud Backup VM/file/database via suitable connector | Bandwidth, client, network, encryption, retention, and time-to-restore |

### 4.1. ECS Instance Backup and Disk Snapshots

Cloud Backup creates snapshots of cloud disks; depending on instance/disk, it can create a **consistent snapshot group** and use application-consistent snapshots when configuration and disk types qualify. For instances using only supported ESSDs, the service provides suitable consistency mechanisms; other setups may produce per-disk crash-consistent snapshots only. Inspect actual snapshot results rather than assuming multi-disk transaction consistency.

Key considerations:

1. **Local disks are not protected by ECS Instance Backup.** Files/databases on local disks need a separate backup plan.
2. You can choose to protect all current and future attached disks; if protecting only selected disks, track new disks to avoid coverage gaps.
3. Running native ECS snapshots concurrently with Cloud Backup instance snapshots on the same disk can cause schedule conflicts; designate one primary schedule owner and verify.
4. ECS instance backup charges Cloud Backup software usage plus ECS snapshot storage; cross-region replication adds network and destination snapshot fees.
5. **Instance backups do not share a general backup vault** like ECS file/OSS/NAS backups.

### 4.2. ECS File Backup: Essential or Standard?

Per 2026 service descriptions:

- **Essential Edition** suits basic file protection with a fixed **once-daily** schedule, **30-day** retention, minimal customization, and without full enterprise capabilities.
- **Standard/Advanced Edition** supports configuring source paths, schedules, retention, vault/encryption, cross-region, and other options within supported scope.

If the business requires an RPO under 24 hours, Essential's once-daily policy **cannot meet it directly**. For application directories, identify target datasets, locked files, symlinks, ACLs, permissions, and sensitive files in paths.

### 4.3. OSS, NAS, and Databases

**OSS:** backs up object data from selected buckets/prefixes, optionally via policy in supported regions. Objects modified between backups can still be lost if an incident hits before the next backup. For buckets using versioning/retention/WORM, design both those features and Cloud Backup together rather than assuming they replace each other. When millions of objects exist, measure actual scan and recovery-point creation time.

**NAS/CPFS:** choose file systems and paths to protect, ensuring the backup client/service role can read the data. If workloads generate files continuously or write large files, evaluate metadata-to-payload consistency. Measure full-directory restore times, not just a single small file.

**Databases on ECS:** requires **prechecks**, protected DB credentials, choosing full/incremental/real-time per source type, monitoring transaction logs, and testing consistent restores. For databases running **inside containers**, ECS Database Backup has documented limitations; consider appropriate database-native or ACK backup mechanisms instead of assuming the agent supports them.

### 4.4. ACK and Container Data Boundaries

ACK offers **application backup** covering workload definitions and persistent volume data via appropriate technologies; **Cloud Backup Container Backup** documentation primarily describes backing up **OSS/NAS PVs** and viewing status in the Cloud Backup console, while backup/restore actions take place in the **ACK console**. For **disk snapshot backups**, use the corresponding ACK feature per Kubernetes/CSI version.

Inventory must include:

- Kubernetes resource YAML/Helm values, Secrets and ConfigMaps (storing secrets securely), service accounts/RAM roles.
- PVCs/PVs and **storage types**, reclaim policies, volume snapshot support, and consistency.
- RDS/OSS/NAS outside the cluster that the application depends on.
- Ingress/ALB, DNS, event triggers, network policies, and restore sequence.

Backing up a Pod or Deployment manifest **does not protect external databases**; backing up volumes **does not automatically recreate IAM/secret/KMS permissions**.

## 5. Designing Backup Policies in Policy Center

### 5.1. How Policies Differ from Sources and Jobs

Cloud Backup **Policy Center** lets you define schedules, retention, and protection options, then **attach the policy to multiple supported data sources**. Documentation updated October 2026 scopes Policy Center to **ECS File Backup, ECS Instance Backup, OSS, Alibaba Cloud NAS, on-premises NAS, Tablestore, CPFS, and local file backup** in **supported regions**. Sources like ECS Database Backup or ACK container backups have separate workflows/policies; do not attempt to force a single shared policy where unsupported.

Policies fall into two groups:

- **General Backup Policy**: file/object/NAS/Tablestore/CPFS sources, writing into an appropriate backup vault.
- **ECS Instance Backup Policy**: exclusively for ECS instance backups, snapshot-backed; does not write to general policy vaults and **does not allow permanent retention**.

One **policy** can attach to multiple allowed sources of the same type, but each ECS instance can attach to only **one** backup policy. When editing a policy, verify which sources are linked and that new jobs follow the updated schedule.

### 5.2. Key Fields When Creating a Policy

| Group | Field / Meaning | What to Verify |
| --- | --- | --- |
| **Identity** | Policy name, policy type, owner, account, region | Naming avoids dev/prod confusion; right policy type selected |
| **Execution Plan** | Backup frequency (hourly/daily/weekly/monthly), first execution time, interval | Timezone, overlap with batch/load peaks, bandwidth and job duration |
| **Lifecycle** | Retention period measured from backup completion | Meets legal/recovery needs without excessive cost |
| **Special Retention** | Longer retention for weekly/monthly/annual backups | Do not assume all backups get long retention |
| **Keep At Least One Backup** | Retains at least one recovery point per policy behavior | Prevents zero-backup state; monitor long-term storage cost |
| **Auto Archive** | Days in Standard before transitioning to Archive | Fits restore time; respects minimum Archive duration |
| **Backup Vault** | Existing vault or auto-create, encryption method | Cloud Backup-managed vs. KMS; key/decrypt rights and key lifecycle |
| **Cross-region** | Destination region/replica vault, target retention | Async replication; source/vault type limits, network and cost |
| **Data Security** | Backup Lock/immutable backup, virus detection per source type | Lock cannot be turned off; virus scan not supported on all types |
| **Associated Resources** | Specific resource IDs or resource tags per supported type | Tags/associations in right account; no new resources missed |

**Specific constraints to remember:**

- If the prior job is still running when the next scheduled time arrives, **the next job may be skipped** until the following slot. An "hourly" frequency does not guarantee 24 recovery points per day.
- When modifying a policy, new settings typically take effect from the **next backup run**, not retroactively regenerating past recovery points.
- Auto Archive applies only to supported sources. Under current policy, once data moves to the **Archive tier**, it must remain in Archive for **at least 60 days**; thus total retention must be long enough (e.g., 30 days Standard + 60 days Archive = at least 90 days).
- **ECS Instance Backup Policy does not support Permanent retention**, due to snapshot limits/quotas; set a fixed retention period.
- **Tag association** supports only certain sources (ECS instance/file, OSS, NAS, Tablestore per docs). Never assume every tagged resource is automatically protected.

### 5.3. Illustrative Policy Model (Not an API Template)

~~~yaml
# LEARNING MODEL ONLY — not valid YAML for direct import into Cloud Backup.
policyName: shop-oss-prod-daily
policyType: GENERAL
account: prod-account-approved
region: ap-southeast-1
dataSources:
  - type: OSS
    bucket: shop-invoices-prod
    prefix: invoices/
execution:
  frequency: DAILY
  firstExecutionTime: "01:00 Asia/Ho_Chi_Minh"
  interval: "1 day"
retention:
  standardDays: 30
  archiveAfterDays: 30
  totalDays: 90
  keepAtLeastOne: true
  specialMonthly: "if required and supported"
security:
  vaultEncryption: KMS
  immutableBackup: "requires explicit approval"
crossRegion:
  enabled: "depends on region and vault type"
operations:
  owner: team-platform
  restoreTestCadence: quarterly
  alertOnJobFailure: true
~~~

These values are for **policy decision discussion**, not creating or editing resources. Specifically, choosing **Backup Lock** is a long-lasting action that cannot be disabled once enabled and requires sign-off on retention and cost. Real execution times must match the console/Policy Center timezone settings and be verified via schedule preview.

### 5.4. Console Configuration Steps

1. Verify the active **AccountId/RAM role** and select the right **region** in the Cloud Backup console.
2. Confirm the region has **Policy Center** and supports the target data type.
3. Navigate to **Backup > Policy Center > Create Backup Policy** and choose the **Policy Type**.
4. Configure schedule, first execution time, interval, retention, and special retention if needed.
5. Select **archive, vault encryption, backup lock, virus detection, and replication** options if suitable and approved.
6. Attach **data sources** or resource tags within supported scope, and verify the actual list of resource IDs.
7. Run the initial backup/`Execute Immediately` if appropriate, wait for **job success**, and verify a recovery point actually appears.
8. Configure alerts, owners, restore drills, and periodic backup coverage checks.

**"Create Policy" alone produces zero useful protection** without linked sources, completed jobs, and proven restorability.

## 6. Policy Matrix by Workload Criticality

Values in this table are **illustrative options** for design practice, not recommendations to apply unadjusted.

| Protection Tier | Workload | Target RPO | Suggested Schedule / Retention | Enhanced Protections |
| --- | --- | --- | --- | --- |
| **Gold** | Orders, transactional customer data | ≤15 minutes | DB-native/real-time log backup where supported, daily full/appropriate incrementals; regulatory retention | KMS, delete locks, off-site copies, frequent restore drills |
| **Silver** | OSS invoices, business documents, shared NAS | 4–24 hours | Every 4–24 hours per runtime; 30–90 days, monthly/yearly special retention if needed | General vault, cross-region where supported, object restore tests |
| **Bronze** | Stateless ECS, lab/test with synthetic data | 24–48 hours | On-demand snapshots or IaC rebuild, short retention | Templates/code/secrets managed separately, restore drills on major changes |

**Every tool must be proven against RPO:** if a self-managed backend database needs a 15-minute RPO, enabling daily ECS instance snapshots is inadequate. If the business accepts rebuilding app files from images/IaC, frequent root-disk snapshots may be less effective than protecting genuine stateful data.

### 6.1. Requirement Matrix for an E-Commerce System

| Component | Restore Source | Accompanying Data / Conditions | Owner |
| --- | --- | --- | --- |
| Spring Boot API on ACK | Container image + manifests/IaC + ACK application backup when needed | DNS, ALB/Ingress, RAM role, secrets, KMS, and readiness | Platform/SRE |
| Managed RDS MySQL | RDS backup/PITR mechanisms per edition | Log window, restore permissions, endpoint, transaction reconciliation | DBA |
| OSS invoices | Cloud Backup OSS + OSS versioning if suitable | Prefix, version/retention, signed URLs, and decrypt permissions | App + storage owner |
| NAS internal files | Cloud Backup NAS | File permissions, mount points, app dependencies | Platform/storage |
| ECS worker with local files | ECS File Backup or appropriate disk snapshot | Local disks excluded from ECS Instance Backup; needs separate plan | Platform |
| Queue/events | Replay/DLQ, queue retention policy, idempotent consumers | Do not assume queues are backed up just because worker ECS is | Backend owner |
| Secrets and keys | Secret manager, KMS key governance, secure config backups | Never place plaintext secrets in test backups or Git | Security |

## 7. Protecting Backup Copies: Encryption, Permissions, and Immutable Backups

### 7.1. Vault Encryption and Access Permissions

A general backup vault can use **Cloud Backup-managed** encryption or **KMS-based** encryption where supported. When using KMS, manage the key lifecycle, decrypt permissions for recovery roles, disable/delete policies, and key availability during account incidents. **Encrypted backups without their decryption key may be unrecoverable.**

Minimum design:

- **Backup operator:** allowed to create policies/backup jobs within scope, without default rights to delete vaults or modify KMS permissions.
- **Restore operator:** allowed to read recovery points and restore to approved environments; avoid broad production overwrite rights.
- **Security admin:** manages key policies, IAM, and anti-deletion controls; does not need plaintext access to business data.
- **Auditor:** inspects job status, config changes, and audit logs; cannot delete or restore sensitive data.
- **Break-glass:** controlled emergency privileges, periodically tested and logged.

Cloud Backup permissions, data source IAM, KMS permissions, and restore target paths must all be verified; a restore job can fail because a key, vault, resource ID, network, or role is no longer valid.

### 7.2. Immutable Backups and Backup Lock

**Immutable Backup/Backup Lock** follows **WORM (write once, read many)** principles: stored backups cannot be modified or deleted before retention expires. Per 2026 Cloud Backup documentation:

- Once **Backup Lock is enabled, it cannot be disabled**; during retention, even privileged principals cannot delete protected backups.
- Backups are automatically removed by the system after retention expires per vault/policy rules.
- If off-site replication is configured, verify lock behavior on the destination vault/backup.
- Restrictions and regional availability vary by backup/vault type. Verify before enabling in production.

Do not use Backup Lock to "fix" an unclear retention design; locking a policy with overly long retention traps data and costs longer than intended. Test with synthetic data first, with data owner and security approval.

### 7.3. Malware and Ransomware

Cloud Backup supports **backup point virus detection** for certain sources (e.g., ECS files, local files, OSS/NAS per supported versions). Scanning helps surface threat indicators but does not guarantee a backup is **100% clean**; before restoring to production, review alerts, pick a trustworthy point, and inspect the target system.

"Yesterday's" backup might already contain files encrypted by ransomware that started two days earlier. Designing retention and knowing how to locate the **last known good recovery point** are just as important as enabling scans.

## 8. Replication vs. Backup; Cross-Region vs. Cross-Account

### 8.1. Incident Resilience Layers

| Mechanism | What It Protects Against | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| High Availability / failover | Reduces downtime when a node/zone fails | Does not undo accidental deletion or app-level encryption |
| OSS versioning / DB logs | Retrieves past versions or timestamps per config | Does not replace off-site backups against region/account loss |
| Same-region backup | Recovers deleted or corrupted files/disks/instances | Restore capability if the entire region is unavailable |
| Cross-region backup | Places data in another region | Does not switch DNS, apps, IAM, or guarantee zero RPO |
| Cross-account backup | Isolates backup admin/authorization per account | Not automatically a copy in an independent region |
| Immutable backup | Reduces risk of backups being deleted/altered within retention | Does not stop attackers using plaintext data they already had read access to |

**Cross-region backup** with a general vault uses a **mirror/replication target vault** per source/vault eligibility, with data synchronized **asynchronously**. For **ECS Instance Backup**, replication is **cross-region snapshot** replication configured in the policy rather than via a general vault. Some vault types such as database, container, archival, or trial vaults have replication limits; check the support matrix before committing to DR targets.

### 8.2. Replication Lag and Off-Site RPO

Suppose:

~~~text
01:00  Backup completes in Region A
01:20  Replication of this recovery point finishes in Region B
01:25  Region A suffers an outage

Newest recovery point in Region B: 01:00
Off-site RPO based on valid data: 25 minutes (hypothetical)
~~~

In practice, measure **actual replication lag**, especially with large data volumes or fluctuating bandwidth. If a new recovery point has not yet arrived in Region B, **never use Region A's backup creation time to report DR RPO**.

### 8.3. Availability in the Target Region

Having a data copy in Region B is only a necessary condition. The runbook must also ensure:

1. Region B has ECS/ACK/RDS/NAS quotas and capacity to create the required resources.
2. KMS keys/secrets/roles/permissions are usable at the destination; do not assume a source key ID decrypts across regions.
3. IaC/network: VPC/vSwitch, routes, SGs, DNS, certificates, and inter-service links are ready.
4. Recovery order: data → service dependencies → application → ingress/traffic.
5. Test data and traffic-switching methods can be rehearsed independently of production.

## 9. Monitoring Backup Coverage, Jobs, and Recovery Points

The Cloud Backup console has an **Overview** page showing backup policies, vault capacity, job success/failed/running counts over time, and protected source counts by type and region. However, **counts on a dashboard do not prove full coverage**: if a team forgets to register a new database or bucket, it simply will not appear in protected resources.

### 9.1. Metrics to Track

| Metric / Event | Question | Action |
| --- | --- | --- |
| **Protected source coverage** | How many mandatory workloads have policies/plans? | Reconcile CMDB/Resource Center/inventory against protected list |
| **Last successful backup** | When did the last recovery point finish? | Alert when recovery point age exceeds threshold |
| **Backup job failures/skips** | Did jobs fail or skip due to long-running prior jobs? | Inspect client, permissions, network, quota, schedule |
| **Recovery point count/age** | Is at least one valid point left within retention? | Check Keep At Least One and lifecycle rules |
| **Restore success** | Can copies actually be restored? | Schedule tests; check checksums/data/SLIs |
| **Vault storage/Archive usage** | Unusual growth compared to data change rate? | Review retention, deduplication, archive costs |
| **Replication status/lag** | Did the DR region receive new copies? | Alert when destination backups grow stale |
| **Policy/key changes** | Were schedules, vaults, retention, or RAM/KMS altered? | Audit and verify against change tickets |

Monitoring can leverage Cloud Backup console/job status, EventBridge/CloudMonitor, and supported APIs/logs. Each source type has different APIs/events; verify actual subscription support and fields rather than assuming a universal metric name across all services.

### 9.2. Formula for Checking Recovery Point RPO

~~~text
actualBackupAge = nowUtc - latestVerifiedSuccessfulRecoveryPointTimestamp

if noVerifiedRecoveryPoint:
    state = CRITICAL
else if actualBackupAge > RPO_TARGET:
    state = VIOLATION
else:
    state = WITHIN_TARGET
~~~

This checks **recovery point age**, not transaction consistency or target-region replication. For continuously changing data, add transaction/DB log checks; for DR, use the **timestamp of the recovery point at the destination**, not at the source.

### 9.3. Troubleshooting Common Backup Errors

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Resource missing in policy association | Wrong account/region, unsupported source type, or missing permissions | Verify STS, region, and supported scope |
| Backup job fails during run | Client offline, wrong bucket/DB credentials, network, quota/bandwidth | Check job logs, precheck, permission policies, connectivity |
| Recovery point missing on schedule | Prior job still running, backup skipped, wrong schedule timezone | Check execution history, job duration, adjust schedule |
| New ECS disk not backed up | Only specific disks selected without "protect all disks" | Audit new disks and policy scope |
| Restore fails due to key | KMS key disabled/deleted, role lacks decrypt permission | Inspect key lifecycle/permissions, recovery runbook |
| Off-site RPO breached | Slow replication or unsupported vault type | Check replication status and alternative DR solutions |
| Backup point flagged malicious | Source was already compromised prior to backup | Pick last known good point, scan/test in isolated environment |
| Costs spike sharply | Long retention, frequent intervals, Archive retrieval, snapshots, and cross-region | Break down costs by source/vault/region, tune to RPO/RTO |

## 10. Restore Drills: Proving Backups Work

**Backup success does not equal recoverability.** Only an **actual restore** reveals whether a copy is readable, decryptable, uncorrupted, properly permissioned, and complete enough to bring the workload back.

### 10.1. Testing Levels

| Level | Content | Verification Scope |
| --- | --- | --- |
| **Level 1 — Metadata** | List recovery points and job statuses | Valid copies exist, retention sufficient |
| **Level 2 — Sample restore** | Restore a few files/objects or a table to a separate target | Permissions, sample data, hashes/checksums |
| **Level 3 — Workload restore** | Full restore of DB/PVs/files and start app | Schema, transactions, service dependencies |
| **Level 4 — Region DR drill** | Restore from copies in another region | Quotas, KMS, VPC/DNS, traffic switch, end-to-end RPO/RTO |

Drill cadence should reflect criticality and architectural change. For instance, Gold might run monthly data restore tests and periodic DR drills; Silver quarterly; Bronze after major changes or quarterly/semi-annually. Illustrative cadences must be approved by service owners.

### 10.2. Isolated Restore Procedure (Separate from Production)

1. **Lock targets:** resource IDs, application, data to restore, recovery point/time, isolated destination, and success criteria.
2. **Select a trustworthy recovery point:** cross-check backup timestamp, retention, virus-detection result, cross-region lag, and consistency.
3. **Check destination prerequisites:** quotas, storage/network, RAM roles, KMS keys and permissions, compute capacity, and potential cost.
4. **Restore data to a separate destination:** never overwrite production during a drill; test accounts, VPCs, and buckets must restrict access.
5. **Restore service dependencies:** database first, then workers/APIs, then ingress/DNS/traffic per runbook.
6. **Technical and business checks:** file checksums, record counts, schema, key queries, test order flow, idempotency checks.
7. **Measure RPO/RTO:** measure RPO from last recoverable data and RTO from incident declaration until SLIs reach agreed service levels.
8. **Controlled cleanup:** maintain a plan and owner for restored artifacts without accidentally deleting source backups or shared resources.

### 10.3. Frequently Underestimated Scenarios

- **Restoring the database without restoring secrets:** the app cannot connect.
- **Data stored on local disks:** ECS Instance Backup has no copy of local disks.
- **Restoring pre-upgrade data while the API runs a newer schema:** incompatibility breaks transactions.
- **KMS key disabled:** ciphertext exists but cannot be decrypted.
- **Archive tier:** requires retrieval time/cost before restore, potentially missing short RTOs.
- **DR destination lacks quota:** cannot launch ECS/RDS/ACK even though backups replicated.
- **Replicated data lacks a recent recovery point:** actual off-site RPO is longer than expected.
- **Partially processed queues/events:** improper replay duplicates messages/transactions.

## 11. Sample Runbook: Lost Invoice Files and Recovery from Cloud Backup

**Assumptions:** bucket `shop-invoices-prod` stores invoice objects under prefix `invoices/`. A daily OSS backup policy runs and has valid recovery points. A buggy job accidentally deletes a batch of objects at 14:00.

### 11.1. Assessment and Decision

~~~text
Incident: invoices lost after faulty application job
Scope: bucket + prefix + object keys + affected tenants
Sources to check: OSS versioning if enabled, Cloud Backup recovery points
Target RPO: 24 hours (hypothetical)
Target RTO: 4 hours (hypothetical)
Prohibited action: full-bucket restore overwriting newer unassessed data
~~~

Check whether OSS versioning can restore deleted object versions directly; if not, pick the latest Cloud Backup recovery point **from before the error occurred**. Verify exact prefixes and objects to restore to avoid overwriting new invoices created after 14:00.

### 11.2. Execution Plan

1. **Preflight:** verify account/region, bucket owner, backup policy, completed backup job, and target object names.
2. **Prefer restoring to a temporary bucket/prefix** with strict IAM to validate data via checksums/metadata and verify tenant ownership.
3. **Compare against newer data:** application owner decides which objects to copy back into production.
4. **Log restore actions:** change ID, operator, recovery point ID, object key list, outcome, duration.
5. **Application verification:** API signing invoice URLs, tenant access isolation, object access, error logs, and user feedback.
6. **Postmortem:** fix root cause of accidental deletion, add guardrails, review backup RPO and recovery workflow.

These steps form an **illustrative runbook**, not copy-paste delete/restore CLI commands. Confirm exact operation names against your console/SDK version.

### 11.3. Post-Restore Evidence Table

| Check | Expectation | Evidence |
| --- | --- | --- |
| Recovery point | Completed before fault time | Recovery point ID, timestamp, job status |
| Objects restored | Only authorized invoice files restored | Key list, checksums/sizes, owner sign-off |
| IAM | Tenant A cannot read Tenant B's invoices | Integration/API test |
| KMS | Restore role uses correct key without broad access | Access logs / Key policy |
| RPO | Data loss within approved threshold | Latest restored data timestamp |
| RTO | Users access invoices again within threshold | Timestamps from incident to app SLI recovery |

## 12. Costs and Storage Lifecycle

Cloud Backup has multiple billing dimensions: **backup vault/Archive storage**, software or client fees by source type, per-job/object fees per product, **ECS snapshots**, **replication traffic**, destination-region storage, KMS, and **Archive retrieval/restoration**. Exact costs must be checked against regional pricing tables and terms, not extrapolated solely from initial GBs.

| Decision | How It Cuts Costs | Risk If Over-Optimized |
| --- | --- | --- |
| Increase interval | Fewer backup runs / I/O operations | RPO degrades |
| Shorten retention | Fewer retained recovery points | No clean point left before delayed fault detection |
| Special retention | Retain selective weekly/monthly/yearly points | Must be structured so desired points are not missing |
| Archive after N days | Lower Standard storage | Slow restores, retrieval fees, 60-day Archive minimum |
| Compression/dedup | Shrinks backup footprint per source traits | Does not alter consistency/RPO targets |
| Cross-region replication | Increases DR capability | Adds network/storage, off-site lag, destination effort |
| Immutable backup | Protects against premature deletion | Cannot turn off; retention costs persist |
| ECS File vs. ECS Instance | Back up only needed data | Misses system state/local disks if design is incomplete |

Using a growth model, estimate **daily changed data**, retention days, realistic compression/dedup ratios, archiving, and replication. After deployment, compare **actual billed usage and spend** to adjust. For backups in trial vaults especially, monitor trial expiration so recovery capability is not lost.

## 13. Operations Governance and Auditing

### 13.1. Policies Must Have Owners and Review Cycles

Each workload needs a minimum record:

~~~yaml
# GOVERNANCE TEMPLATE (not for direct import into Cloud Backup).
workloadId: order-service-prod
owner: team-order
accountId: VERIFIED_ACCOUNT_ID
region: ap-southeast-1
criticality: GOLD
dataSources:
  - managed-rds-mysql
  - oss-invoices
  - ack-persistent-volumes
rpo: "15 minutes for order DB; 4 hours for invoices"
rto: "60 minutes for order API"
backupPolicy:
  database: "RDS native backup/PITR according to RDS edition"
  oss: "Cloud Backup OSS policy"
  ack: "ACK application backup workflow"
crossRegion:
  required: true
  availabilityVerified: false
security:
  encryption: "KMS where supported"
  immutableBackupApproved: false
restoreDrill:
  cadence: quarterly
  latestResult: NOT_RUN
alarms:
  backupStaleness: true
  jobFailure: true
  replicationLag: true
~~~

This template expresses a **per-workload** policy spanning multiple services, since a single Policy Center policy does not cover RDS, ACK, IAM, and app dependencies. Any `false` or `NOT_RUN` items must be resolved before claiming DR compliance.

### 13.2. Checklist Before Declaring a Workload Protected

1. Complete data source inventory covering buckets/prefixes, databases, disks, PVs, NAS, and off-cloud components.
2. RPO/RTO and retention approved by business/data owners.
3. Backup type/policy matches source and region; plan associations point to exact resource IDs.
4. At least one verified **successful recovery point** exists; backup status is active.
5. Encryption/KMS, RAM, vault lock/immutability, and cross-region configured where required.
6. Monitoring/alerts active for backup age, failed jobs, skips, restore tests, and replication lag.
7. Recovery runbook, designated owner, and latest **restore drill** evidence exist.
8. Costs, legal retention, policy review dates, and infra-change processes verified.

### 13.3. When Must a Policy Be Re-Evaluated?

- Adding databases, buckets, disks, PVs, or renaming/moving sources across regions/accounts.
- Migrating from ECS to ACK, changing storage classes, or refactoring data flows.
- Changes to SLOs, customer data types, or legal requirements.
- Rotating KMS keys, changing RAM policies, backup operators, or DR accounts.
- Backup jobs running longer than schedule intervals causing skips, missed retention, or restore times exceeding RTO.
- After restore failures, ransomware, incidents, or major billing shifts.

## 14. Practice: Designing a Protection Policy for an Alibaba Cloud App

**Scenario:** an e-commerce platform has:

- APIs and workers running on ACK with 3 replicas across nodes;
- ApsaraDB RDS MySQL storing orders and payment records;
- An OSS bucket storing PDF invoices (~2 million objects, changing daily);
- NAS storing internal report files;
- A batch-processing ECS instance with directory `/data/export`;
- Jobs emitting events via Message Queue/EventBridge.

**Hypothetical requirements:** 15-minute RPO and 1-hour business RTO for orders; 4-hour RPO and 4-hour RTO for invoices; 24-hour RPO and at least 90-day retention for reports. Must survive region outages and mitigate ransomware.

### Task 1 — Inventory and Data Classification

Document resource IDs, accounts/regions, data types, change rates, owners, IAM/KMS, RPO/RTO, and criticality. Distinguish **managed RDS** databases from **self-managed databases on ECS**. Identify stateful data in ACK versus sources rebuildable from images/IaC.

### Task 2 — Select Backup Methods

Map each source to **Cloud Backup General/Instance**, RDS-native/PITR mechanisms, or ACK application backup. Explicitly note which sources are **outside** Policy Center and why; evaluate local disks, PVs, and event replay.

### Task 3 — Write Policies and Retention Matrix

For each Policy Center-supported source, document policy name/type, schedule, region, retention, auto-archive, special retention, vault encryption, replication, and owner. Base **backup intervals on RPO**, accounting for job durations/skips to compute actual recovery point age.

### Task 4 — Propose Security and DR Controls

Design IAM separating backup/restore/audit roles, KMS choices, key lifecycle controls, Backup Lock decisions with approvers, cross-region backup where supported, and IaC to rebuild apps/networking. Never claim cross-region backup exists for every vault type.

### Task 5 — Restore Drill

Pick an invoice object, a NAS folder, and a DB recovery point. Restore into an isolated environment, verifying checksums, transactions, access permissions, and elapsed time. Outline the DR plan if the source region is unavailable.

### Task 6 — Monitoring and Handover

Build a dashboard/checklist tracking source coverage, last successful backup, job failures, skipped jobs, retention, replication lag, restore results, and monthly storage costs. Designate who handles newly created unprotected sources.

**Expected deliverables**:

| Illustrative Artifact | Contents |
| --- | --- |
| `workload-inventory.md` | Sources, owners, accounts/regions, data types, and dependencies |
| `backup-policy-matrix.md` | RPO/RTO, backup methods, schedules, retention, archive/replication |
| `security-controls.md` | IAM, KMS, immutable backups, separation of duties |
| `restore-runbook.md` | Recovery procedure, isolated targets, verification criteria |
| `backup-monitoring.md` | Metrics and alerts, on-call owner, review cadence |

These are **illustrative deliverable filenames for the exercise**, not directives to create files outside the lesson scope.

## 15. Self-Check Questions and Common Design Mistakes

**Questions:**

1. A policy runs hourly, but jobs usually take 75 minutes. Why can actual RPO exceed 1 hour?
2. Why is ECS Instance Backup insufficient for protecting data on local disks?
3. What is the difference between a **General Backup Policy** and an **ECS Instance Backup Policy**?
4. When a backup vault uses a KMS key and that key is deleted, does long retention still allow data restoration?
5. Why does a mirror vault in Region B not guarantee business RTO if VPC/ACK/RDS and IAM are not ready?
6. Can Backup Lock be turned off once enabled? What must be decided before activating it?
7. Why shouldn't ECS Database Backup be used by default to protect managed RDS MySQL?
8. Which timestamps and pieces of evidence measure **actual RPO** and **actual RTO**?
9. Why is backing up ACK manifests different from backing up external RDS data?
10. Is a restore drill successful if files are restored yet users still receive HTTP 403?

**Common mistakes:**

- Creating a policy in the console without attaching sources or verifying a successful backup job.
- Assuming a policy named `prod-daily` implies correct RPO/region/permissions without inspecting the actual schedule.
- Assuming ECS snapshots protect **local disks**, database consistency, and all dependencies.
- Assuming enabling Cloud Backup for an ACK workload automatically backs up external RDS/OSS.
- Applying one generic schedule/retention across business transactions, test files, and long-term compliance data.
- Treating HA/replication as a backup against accidental deletion or ransomware.
- Turning on immutable backups before approving retention, cost, and data types.
- Using cross-region replication without tracking **destination copy RPO**.
- Checking only backup job success without running **restore drills** and business data checks.
- Forgetting passwords/KMS keys, DNS, networking, quotas, or roles in the restore environment.
- Cutting retention to save cost without consulting owners/legal/compliance.

## 16. Official References

The Alibaba Cloud documents below help verify behavior by region, version, and data source type; check them again before production rollout:

1. [Cloud Backup — What is Cloud Backup?](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-hbr).
2. [Cloud Backup — Basic concepts and vault types](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/basic-concepts).
3. [Cloud Backup — Vault types and storage tiers](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/storage-vault-types).
4. [Cloud Backup — Policy Center / Manage backup policies](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies).
5. [Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview).
6. [Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances).
7. [Cloud Backup — ECS file backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-file-backup-overview).
8. [Cloud Backup — ECS database backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-hosted-database-overview).
9. [Cloud Backup — OSS backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/oss-backup-overview).
10. [Cloud Backup — NAS backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-a-nas-file-system).
11. [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup).
12. [Cloud Backup — Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup).
13. [Cloud Backup — Overview and job statistics](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cloud-backup-overview).
14. [ACK — Back up and restore applications in a cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster).
15. [Cloud Backup — ACK container backups](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/view-cluster-backups).
16. [Cloud Backup — Special retention periods](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/special-retention-periods-of-granular-recent-backups-with-long-term-sparse-retention).

**Expected outcome:** a workload protection policy must connect **business objectives → data classification → RPO/RTO → backup methods → policy/retention & security → verified recovery points → restore drills & measurements → monitoring/costs → owners**. A workload should only be marked "protected" when **evidence of usable recovery** exists within agreed targets.
