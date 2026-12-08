# Cross-Region Backups and Replication Bandwidth Limits

A **Spring Boot** order-processing system on Alibaba Cloud may run smoothly within one Availability Zone (AZ), backed by RDS High-availability, OSS, and daily ECS snapshots. Yet when the entire **source Region** suffers an outage—or an accidental deletion replicates to a live standby—the team may discover critical data **does not exist in the recovery Region** or exists only in stale form. Or consider another scenario: a backup measures 500 GiB over a link delivering 200 Mbit/s at 70% effective efficiency; completing the initial transfer takes roughly **8.5 hours**. Promising a 15-minute RPO while data queues for hours of transfer means the architecture fails its target.

This lesson belongs to the **Backup and Recovery** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Within the roadmap for building and operating Alibaba Cloud infrastructure—from RAM, VPC, ECS, OSS, and databases to containers, serverless, event integrations, security, observability, and cost—this lesson focuses on **cross-region backups**, data paths, **replication bandwidth and latency**, meeting **RPO/RTO**, backup security, and recovery drills. Examples cover **ApsaraDB RDS for MySQL, Object Storage Service (OSS), Elastic Compute Service (ECS) snapshots, Cloud Backup, Data Transmission Service (DTS)**, and Java apps on ECS/ACK.

**Documentation note:** Capabilities below vary by product, storage type, Region pair, edition, and time. Specifically, **never conflate RDS cross-region backup, OSS Cross-Region Replication (CRR), Cloud Backup vault replication, and DTS database synchronization**. Some produce selectable point-in-time recovery points, while others stream near-real-time changes; several replicate deletes as well. Enabling one feature does not automatically make the whole application recoverable.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **backup**, **copy/replication**, **PITR**, **DR replica**, **archive**, and **immutable recovery point**.
2. Map how Region/AZ outages, accidental deletions, ransomware, credential compromise, data corruption, and network loss impact each backup mechanism.
3. Design RPO/RTO around **complete, actually restorable recovery points in the target Region**, rather than citing backup job start times.
4. Compare cross-region options across RDS MySQL, Cloud Backup, ECS snapshot copy, OSS CRR, and DTS, identifying Region/engine/storage constraints.
5. Calculate minimum transfer times from **volume, Mbps, efficiency, and backup windows**, and estimate backlogs when source change rates exceed copy throughput.
6. Analyze bottlenecks across disk/DB reads, compression/encryption, QPS/APIs, network bandwidth/RTT, throttling, and destination write speeds.
7. Configure priorities and throttling so replication does not degrade production Java transactions—measuring with metrics rather than picking arbitrary Mbps caps.
8. Protect copies with RAM/KMS, versioning, backup locks/immutability, cross-account permissions, and independent retention where supported.
9. Author a DR Region restore runbook spanning RDS, OSS, ECS/ACK, VPC, IAM, app secrets, DNS, and business consistency.
10. Practice measuring replication lag, rehearsing restores, executing failover/failback, and reporting verified costs, risks, and limits.

## 2. How Backup Differs from Replication and High Availability

| Mechanism | Purpose | Data in Another Region? | Main Risk |
|---|---|---|---|
| **Local RDS backup** | Recover data/points within the Region | Not by default | Total Region outage or insufficient backup retention |
| **RDS cross-region backup** | Copies **backup sets** to another Region | Yes, when enabled and supported | Coarse backup schedule, copy delay, log backups not enabled |
| **OSS CRR** | Asynchronously syncs object changes across Regions | Yes | Bad deletes/overwrites can replicate too |
| **Cloud Backup vault replication** | Replicates vault restore points to another Region's vault | Yes, for supported sources/vaults | Lag, retention/source-tier limits, mistaking target vault for an independent backup source |
| **ECS cross-region snapshot copy** | Copies disk snapshots to another Region | Yes | Disk snapshots do not guarantee application consistency |
| **DTS migration/sync** | Full/incremental DB sync for DR/cutover | Yes, when configured to target Region | Replicates logical errors/deletes; destination is not a PITR backup |
| **Multi-AZ HA** | Fails over to another AZ within the same Region | Insufficient for Region-wide failure | Common-mode regional failure |
| **Archive / Object Lock** | Long-term storage / deletion prevention per service | Depends on storage location | Retrieval delay, retention rules, and key access |

**Backups** create **selectable recovery points**. **Replication** streams changes elsewhere, potentially propagating corrupted data or deletes. **HA** cuts downtime, yet cannot roll back encrypted or deleted records. Sound designs combine **versioned backups with retention**, an **off-Region target**, and **replication** when tight RPO is needed.

For instance, if an app bug accidentally marks 100,000 orders `status=PAID`, a perfectly functioning synchronous replica copies that bug immediately. Fixing it requires a **pre-error recovery point**, or change journals/logs and a reconciliation procedure.

## 3. Incidents to Include in Your Threat Model

1. **AZ failure:** power/network loss in one zone; same-Region HA may suffice if designed properly.
2. **Region outage:** total loss of service availability in the source Region; requires both data and infrastructure in a target Region.
3. **Corrupt logical data:** Java bug, SQL migration error, or faulty queue consumer; replicas are often corrupted identically.
4. **Accidental deletion:** OSS objects/versions, RDS tables, snapshots, or vaults deleted via overly broad RAM roles.
5. **Ransomware/compromised account:** attacker holds permissions to delete both live data and backups; demands privilege separation and immutability.
6. **Network partition/limited bandwidth:** source keeps serving while backup lag grows continuously; actual RPO breaks target.
7. **Destination outage/quota:** target lacks storage, KMS permissions, or fails to provision RDS/ECS during DR tests.
8. **Cross-border transfer restrictions:** Region pairs, data residency laws/consent, or transfer acceleration rules alter feasible options.
9. **Backup silently failed:** old green job badge hides zero new restore points due to broken agent, scheduler, or permissions.
10. **Recovery failure:** snapshot exists, yet KMS key is disabled, image fails to boot, DB schema mismatches, or app secrets are missing.

For each threat, document **recovery point**, **recovery time**, owner, maximum tolerable loss, and test evidence.

## 4. RPO, RTO, Replication Lag, and Backup Freshness

- **RPO (Recovery Point Objective):** maximum data loss tolerated after an incident, e.g., 15 minutes.
- **RTO (Recovery Time Objective):** maximum time for essential functions to recover, e.g., 2 hours.
- **Backup interval:** gap between source backup runs; daily backups leave large data gaps regardless of fast copying.
- **Copy delay / replication lag:** elapsed time between a source change/backup and that data becoming durable and restorable at the destination.
- **Recovery point freshness:** timestamp of the newest **verified restorable** point in the target Region—not when a job was queued.
- **Achieved RPO:** actual data age observed during a recovery test at a given moment—never inferred from marketing SLAs.

Example: at **12:00** the source Region fails; the latest source RDS backup covers data up to **09:00**, while the newest **completed copy in the target Region** is from **06:00**. Even though a transfer job for 09:00 shows `in_progress`, **observed RPO from usable target backups** is roughly **6 hours**, not 3 hours or 0 minutes.

~~~text
06:00    09:00       11:00       12:00
 |--------|-----------|------------|
 Target   Newest      Copy         Region
 holds    source      running      outage
 backup   backup

Newest restorable remote point = 06:00
Observed age at incident 12:00  = 6 hours
~~~

For log-based recovery/PITR, the recovery point can advance past the full backup only if the **full backup plus a continuous incremental/log chain exist in the target Region** and the engine/edition supports it. A binlog file arriving alone cannot restore without its base snapshot and unbroken log sequence.

### 4.1. RPO Is a Business Requirement, Not Backup Interval

| Data Category | Illustrative RPO | Illustrative RTO | Setting Expectations |
|---|---:|---:|---|
| Orders & payments DB | 5–15 minutes | 1–2 hours | Needs log continuity, DR replication, and plan for unsynced transactions |
| OSS invoices/receipts | 15–60 minutes | 2–4 hours | CRR/backups with versioning and object checks |
| Java stateless API | 24 hours for image/config, artifacts must remain | 30–60 minutes | Build artifacts/ACR replicas/IaC; never rely on local disks |
| Rebuildable reports | 24 hours | 8–24 hours | Reconstructable from RDS/OSS; optimize for cost |
| Audit/security logs | Per regulations | Per query SLAs | Retention, immutability, and timestamp reconciliation |

These thresholds are **illustrative suggestions**, not Alibaba Cloud commitments. Targets must be approved by data owners and the business, backed by test evidence.

## 5. Cross-Region Recovery Architecture for a Java System

~~~mermaid
flowchart LR
    subgraph SOURCE["Region A - Production"]
      ALB["ALB / Ingress"] --> JAVA["Spring Boot ECS/ACK"]
      JAVA --> RDS["RDS MySQL"]
      JAVA --> OSS["OSS invoices"]
      JAVA --> MQ["Queue / Events"]
      DISK["ECS disks / snapshots"]
      VAULT["Cloud Backup source vault"]
    end
    RDS -. "Cross-region backup sets + log backups" .-> BKR["RDS backup sets Region B"]
    OSS -. "CRR async" .-> O2["OSS destination bucket Region B"]
    DISK -. "Snapshot Copy" .-> S2["Copied snapshots Region B"]
    VAULT -. "Vault replication" .-> V2["Replication target vault Region B"]
    subgraph TARGET["Region B - DR"]
      VPC["VPC / vSwitch / Security Groups / RAM"]
      J2["Java / ACK standby"]
      RD2["Restored RDS"]
      O2
      S2
      BKR
      V2
    end
    BKR -->|"Restore when needed"| RD2
    VPC --> J2
    J2 --> RD2
    J2 --> O2
    DNS["DNS / Traffic Manager failover"] -. "Reroute after verification" .-> J2
~~~

Dashed lines represent **asynchronous data copying**, not live application traffic. A DR Region holding only backup data **is not a recoverable system** without VPCs, images, container registries, DNS, RAM roles, TLS certificates, KMS keys, secrets, event consumers, and sufficient ECS/RDS capacity.

For order apps writing to RDS and files to OSS, verify **database-to-object consistency**. If RDS restores to 11:00 while OSS only synced to 10:30, DB records may point to invoices absent from OSS. Designs require business reconciliation, retry/outbox, and an agreed cutover point.

## 6. Choosing Mechanisms by Data Type and Recoverability

| Source | Off-Region Option | Typical Latency | What to Test |
|---|---|---|---|
| RDS MySQL | Cross-region backup/log copy in RDS console | Source backup schedule + copy delay; logs have own mode | Restore matching engine/storage, full+logs, users/privileges, endpoints |
| OSS bucket | Cross-Region Replication | Async, minutes to hours; RTC depends on Region pair | Historical objects, deletes, versioning, replication progress, overwrites |
| ECS disk | Cross-region snapshot copy | Depends on snapshot size/limits | New snapshot ID, KMS, disk creation/boot, filesystem consistency |
| ECS/NAS/OSS files | Cloud Backup vault replication | Backup point creation + async replication | Target vault receives points and restores cleanly in Region B |
| Live database | DTS full + incremental sync | Depends on RPS/throughput/lag | Data verification, lag cap, transactions, schema mapping & write cutover |
| ACK PVC/PV | Cloud disk snapshot/backup strategy per CSI & product support | Depends on storage mechanism | Rebind PV, keys, storage class/AZ, and app-level consistency |
| Spring Boot image/config | ACR image replication/cross-region artifact distribution, Git/IaC | Depends on artifact pipeline | Digest present, registry access, secrets, deployment and probes |
| Message Queue | Product-specific DR/replication or app journal | Not automatically protected by RDS/OSS | Offsets, acks, message loss/duplication, producer/consumer switchover |

**Never cite OSS CRR as proof the database has point-in-time backups.** **Never treat DTS sync as an immutable backup** when deletions/SQL bugs replicate immediately. **Never treat ECS snapshots as transaction-consistent backups** while apps write continuously without quiescing or supported snapshot consistency.

## 7. Bandwidth and Copy Time: Baseline Model

Units frequently confused:

- **MB/s**: megabytes per second; 1 MB/s = 8 Mbit/s under decimal units.
- **Mbps or Mbit/s**: megabits per second, network throughput unit.
- **GiB**: 2³⁰ bytes, distinct from GB = 10⁹ bytes.
- **TiB**: 2⁴⁰ bytes. Displayed disk/snapshot capacity and billed bytes can differ due to compression, incrementals, and metadata.

Let \(D\) be **actual GiB transferred**, \(B\) be **available Mbps**, and effective efficiency \(\eta\) (0–1):

\[
T_{\min}\,[\mathrm{seconds}] \approx
\frac{D\,[\mathrm{GiB}]\times 2^{30}\times 8}
{B\,[\mathrm{Mbps}]\times 10^6\times\eta}
\]

This is a **bandwidth lower bound**, excluding backup creation time, snapshot scanning, queue wait, retries, indexing, restore, verification, or provider rate limits. When service-managed replication uses internal provider backbones rather than ECS public NICs, \(B\) represents the **observed throughput of that mechanism**, not the ECS NIC bandwidth.

### 7.1. Example: 500 GiB Over a 200 Mbit/s Link

Suppose 500 GiB must transfer over a 200 Mbps link at 70% efficiency (140 Mbps effective):

\[
T\approx
\frac{500\times 2^{30}\times 8}{200\times 10^6\times0.70}
\approx30{,}678\ \mathrm{s}\approx8.52\ \mathrm{hours}
\]

Even ignoring overhead, 200 Mbps still takes roughly **5.97 hours**. Thus a 1-hour RTO **cannot** rely on waiting to copy a 500 GiB full backup after a Region failure unless data is pre-positioned in the target Region or another architecture is used. You must **pre-position backups/replicas** and prepare compute at the target.

### 7.2. Reference Table (Not an Alibaba Cloud Benchmark)

| Data to Transfer | Physical Bandwidth | Assumed Efficiency | Minimum Formula Time |
|---|---:|---:|---:|
| 50 GiB | 100 Mbps | 70% | ≈ 1.70 hours |
| 100 GiB | 100 Mbps | 70% | ≈ 3.41 hours |
| 500 GiB | 200 Mbps | 70% | ≈ 8.52 hours |
| 500 GiB | 500 Mbps | 70% | ≈ 3.41 hours |
| 1 TiB | 1 Gbps | 70% | ≈ 3.49 hours |

Values are **theoretical calculations** assuming \(\eta = 0.70\), rounded, excluding API throttling or startup latency. Never treat 70% as a guaranteed Alibaba Cloud figure.

## 8. Continuously Changing Sources: Can the Copy Keep Up?

Initial seeding may take hours; meanwhile the system continues generating new data. Consider:

- `r_change` = rate of source data needing replication (GiB/hour).
- `r_copy` = sustainable transfer and target write rate (GiB/hour).
- `backlog` = unreplicated data.

When `r_change > r_copy` for sustained periods, backlog **grows**. When `r_copy > r_change`, backlog **can drain** assuming no other bottlenecks.

\[
\Delta\mathrm{backlog}\approx
(r_{\rm change}-r_{\rm copy})\,\Delta t
\]

For instance, if the source grows at **50 GiB/hour** during peak while steady replication achieves only **29 GiB/hour**, backlog grows by roughly **21 GiB per peak hour**. Over a 4-hour peak, ~84 GiB accumulates for catch-up. Off-peak overnight windows may absorb the backlog, provided total daily new data does not exceed daily copy capacity.

### 8.1. "Daily Backup" Does Not Mean Transferring 100% Daily

- Snapshots can be incremental: initial copy is full and subsequent copies incremental per product conditions.
- RDS backup sets follow product-specific physical/log and storage mechanics.
- OSS CRR ships changed objects, though overwriting large objects repeatedly transfers significant volume.
- Compression saves network bytes on text, yet yields little benefit on already-compressed images/video/JPEG/PDF or encrypted ciphertext.
- A hundred million tiny objects can stall on **API/QPS/listing/metadata overhead** despite modest total GBs.

To size accurately, measure **bytes actually transferred per window**, not just bucket capacity or logical DB size.

## 9. Where Is Effective Bandwidth Bottlenecked?

~~~mermaid
flowchart LR
    SRC["Source disk/DB read"] --> CPU["Encode/compress/encrypt"]
    CPU --> LIMIT["Client/provider throttling"]
    LIMIT --> NET["Network path: RTT + available bandwidth"]
    NET --> API["Destination API/QPS/quota"]
    API --> WRITE["Destination write + indexing"]
    WRITE --> READY["Durable, usable recovery point"]
~~~

Modeled as:

\[
R_{\mathrm{effective}}
\leq\min(R_{\mathrm{read}},R_{\mathrm{encode}},
R_{\mathrm{throttle}},R_{\mathrm{network}},R_{\mathrm{API}},
R_{\mathrm{write}})
\]

Typical bottlenecks:

| Bottleneck | Symptom | Evidence to Inspect |
|---|---|---|
| Source I/O | DB CPU/IOPS/slow queries spike during backup | RDS/ECS CloudMonitor, backup job read rate |
| CPU/compression/encryption | Agent CPU near 100% while transfer Mbps stays low | ECS node metrics, agent diagnostics |
| Network/RTT | Low throughput even though NIC is unsaturated | Round-trip latency, retransmits, congestion, routing |
| Provider/service bandwidth | Slow replication progress, service-level quotas | OSS CRR progress/RTC, support limits |
| API QPS/small objects | Low objects/sec, 429/throttling errors | API metrics, request counts, SDK retry logs |
| Destination write | Target CPU/storage/write capacity saturated | RDS target metrics, disk throughput |
| Poor concurrency tuning | Too few workers or excessive 503/retries | In-flight jobs, error rates, queues |
| Encryption/KMS | Permission denied or key rotated mid-transfer | KMS key status, RAM audits, job logs |

**Not every bottleneck is solved by increasing ECS public bandwidth.** OSS CRR, RDS cross-region backups, and Cloud Backup vault replication are managed services with internal pipes, quotas, and schedules. Inspect **product-specific metrics/guidance**; if OSS CRR lags due to bandwidth quota, docs recommend opening a quota-increase ticket where appropriate.

## 10. RDS MySQL: What Does Cross-Region Backup Actually Copy?

In **ApsaraDB RDS for MySQL**, cross-region backup is an **explicitly enabled feature**, not automatically included with local backups:

1. RDS creates a local backup per its active backup policy.
2. Once the local backup completes, the system **copies the backup set to the target Region**.
3. Depending on instance type, you can enable **cross-region log backup** for finer point-in-time recovery.
4. In the target Region, select a compatible backup set and run **restore** per engine/storage rules.

**There is no separate cross-region backup schedule** in this mode: if local backups run every 24 hours, enabling cross-region does not turn them into 10-minute backups. For RDS MySQL **cloud disks**, September 2026 docs note the system copies only log backups **generated after the feature was enabled**; verify log continuity before promising PITR.

### 10.1. Critical Differences by Storage Type

| Item | RDS MySQL Cloud Disk | RDS MySQL Premium Local SSD |
|---|---|---|
| Supported engines/editions | Listed MySQL 5.7/8.0/8.4 editions; not all serverless | Specific versions/editions per docs |
| Restore destination | **Creates a new instance in the target Region only** in described mode | May offer source/target options depending on config |
| Backup retention if source released | **Existing off-region backups are not retained** per current docs | Retained until expiry, billed accordingly |
| Cross-region log backup | Separate toggle, subject to enablement timestamp | Requires unbroken log chain |
| Transfer path | Managed transfer; limited Region pairs | Managed transfer and separate billing |
| TDE | Check cross-Region restore limits per storage/engine | For some TDE setups, restore limited to source Region |

One extremely dangerous difference: **with RDS cloud disks, never release the source instance expecting to rely on its cross-region backups afterward**. Current documentation states cross-region backups are not preserved after releasing this instance type. Before deletion, **restore or create an approved, verified independent backup** per runbook.

### 10.2. Safe Enablement Procedure

1. Confirm Region A/Region B pairing is supported for your exact RDS/engine/storage type.
2. Record database size, backup frequency, backup set sizes, change rate, and target RPO/RTO.
3. In **RDS console → Backup and Restoration → Backup Strategy**, open **Cross-region Backup Settings**.
4. Enable it, pick target Region and retention, and consider enabling **Cross-region Log Backup** where appropriate.
5. Verify service-linked roles/permissions, cross-border data rules, and billing acknowledgement.
6. Wait until **a new backup set actually appears under Cross-region Backups**; log backup ID, start/end times, target Region, and restore-point range.
7. Rehearse restoring to a **new sandbox RDS instance in Region B** without touching production.
8. Connect a test Java app via JDBC, compare row counts/checksums/records, and measure duration.
9. Verify alerting on backup failures and age of the newest restorable remote backup set.

Never treat an **Enabled** toggle as proof that recovery points exist at the destination.

### 10.3. Do Not Guess Copy Size from Logical DB Size

Backup sets may be compressed, incremental/log-based, and billed differently by type. Managed replication traffic does not necessarily traverse the ECS running Java; **do not apply `tc`/NIC rate limits on Java ECS** expecting to throttle RDS managed copies. If you need to cap source load during migrations, use DTS throttling or tune backup schedules/instance sizes as supported.

## 11. OSS Cross-Region Replication (CRR) and Replication Time Control

OSS CRR automatically copies **objects** from bucket A to bucket B in another Region, within the **same or different Alibaba Cloud accounts**. It is an **asynchronous eventual consistency** mechanism—not an immutable archive or default point-in-time backup.

### 11.1. Key Options When Creating a Rule

- Source bucket and destination bucket, Region pair, and cross-account permissions if applicable.
- **Replicate historical data**: whether to copy objects existing before the CRR rule was created.
- **Replicate delete operations/delete markers** vs. creates/updates only: determines whether accidental deletions propagate to the target.
- Versioning enabled/disabled must align between source and destination; never toggle bucket versioning casually while a CRR rule is active.
- Encryption: SSE-OSS/SSE-KMS on source/target, KMS key permissions, and target-Region key setup when required.
- Prefix filters, object types/storage classes, exclusion rules, and supported Region pairs.
- Cross-border transfer acceleration if the Region pair spans Mainland China and outside per docs.
- Replication Time Control (RTC) per eligible Region pairs and billing rules when strict latency targets apply.

### 11.2. Accidental Deletions and Ransomware Can Propagate to the DR Bucket

Suppose an app or attacker deletes `invoice/2026/11.pdf` at the source. If the CRR rule replicates deletes/delete markers, the destination copy may likewise disappear from current GETs. When DR aims to resist accidental deletion:

1. Enable **versioning** where supported, understanding delete markers vs. permanent version deletion.
2. Configure **do not replicate destructive deletes** for data-protection flows if policy and service support it.
3. Use **Object Lock/WORM** or immutable backup vaults per compliance and bucket eligibility.
4. Separate source and target IAM/RAM permissions so one compromised principal cannot wipe both buckets.
5. Run restore drills using **version IDs and logical timestamps**, not only fetching current objects.

Even with CRR, independent backups remain necessary against ransomware and logical corruption.

### 11.3. RTC Does Not Guarantee Every Object Within 10 Minutes

Per OSS RTC documentation updated October 2026, once RTC **takes effect** and within QPS/bandwidth limits, it aims to replicate **99.99% of newly written objects within 10 minutes**. This:

- **Does not apply to every Region pair.**
- **Does not mean 100% of objects finish in 10 minutes.**
- **Does not take effect immediately** during historical replication: RTC activates per rules after historical data copying finishes.
- Does not prove application recoverability if RDS and OSS lack a consistent recovery point.
- May increase replication/traffic charges based on usage.

With standard CRR (without RTC), replication times can range from **minutes to hours** depending on volume, object count, and service bandwidth. Verify via **lag/progress metrics**, never marketing labels like "near real-time."

### 11.4. Historical Replication Stuck at 0%?

OSS docs explain progress displays may **not update in real time** until historical object scanning completes, especially for buckets holding hundreds of millions of objects. Still, bad source permissions can genuinely block replication. How to investigate:

- Monitor changes in source/destination storage capacity and object counts.
- Verify the CRR rule is active and destination bucket permissions are valid.
- Inspect **historical vs. incremental** sync progress separately.
- Check KMS/SSE permissions and storage class/object restrictions.
- Monitor permission errors and service bandwidth; file a support ticket for true service bottlenecks.
- Never delete and recreate rules in production to "reset progress"; many CRR rules have edit/delete constraints after creation.

## 12. Cloud Backup: Replication Target Vault in Another Region

**Cloud Backup** organizes data inside **backup vaults**; where supported, **Cross-region backup/vault replication** copies recovery points to a **replication target vault** in Region B within the same account.

### 12.1. Core Mechanism

1. Create a backup plan for ECS files, OSS, NAS, or supported sources in Region A.
2. Backup points land in the **source Standard-tier vault**.
3. Configure cross-region replication to a **replication target vault** in Region B.
4. **Async** replication copies existing Standard-tier data and eligible new backup points.
5. When Region A becomes unavailable, run a **restore job** from the replication target vault to ECS/OSS/NAS or matching targets in Region B.

A replication target vault is **read-only while replicating**—used for restores, never for hosting new backup plans. Certain vault types like archive, DB, container, or trial backup vaults **do not support this replication mode**. For **ECS whole-instance backup**, cross-region settings live inside the **backup policy**, so console wizards differ by source type.

### 12.2. Limits That Seriously Impact DR

- Cross-region vault replication supports only **published source/vault types** and allowed Region pairs.
- Per current docs: one source vault links to **one replication target vault**, and target vaults have reuse constraints.
- Backup data transitioned to the source vault's **archive tier is not replicated**; when a Standard source point moves to archive, its target copy may be removed per lifecycle rules.
- While replication is active, target lifecycle mirrors the source rather than allowing arbitrary independent retention.
- Stopping replication keeps the target vault and already-copied points intact, yet **cannot resume the same replication relationship** per current rules—plan ahead.
- Restoring ECS files requires a **new ECS instance in Region B** in the same region as the target vault; restoring OSS requires a bucket in Region B.
- Target Backup Lock/immutability depends on vault lifecycle and replication state; check docs before assuming locks while sync runs.

Bottom line: **having a vault in Region B does not prove all recovery points exist there**. Inspect the **restore point list, lifecycle, and actual restore capability**.

### 12.3. When to Choose Cloud Backup Over OSS CRR?

If the goal is **recovering backed-up data versions held within retention**, Cloud Backup fits supported sources, provided target lifecycle is checked. If the goal is **syncing live objects to serve workloads in another Region**, OSS CRR excels, though you must guard against replicating bugs/deletes. Both mechanisms can complement each other at the cost of extra storage and transfer.

## 13. ECS Snapshot Copy: Recovering Disks in Region B

For ECS system/data disks, you can create snapshots and **copy snapshots to Region B** for standby recovery. High-level flow:

1. Create a completed **source snapshot**; across multi-disk apps, use snapshot consistency/quiesce strategies where needed.
2. In **ECS → Snapshots**, select the snapshot and **Copy Snapshot** to a supported Region B.
3. For encrypted disks/snapshots, select **Copy and Encrypt** with a **destination KMS key** per product rules.
4. Monitor copy progress in Region B until status reaches **Available**.
5. Convert the target snapshot into a disk/image per use case, attach to a recovery ECS, and test filesystems/apps.
6. Set **dedicated retention in Region B**, cleanup schedules, and audits.

### 13.1. What Is Not Inherited Automatically

ECS documentation updated 2026-10-23:

- **Source snapshot retention periods and tags are not copied**; snapshots copied via console **default to permanent retention** unless configured otherwise, creating cost risk.
- The destination snapshot receives a **new snapshot ID**. It cannot directly roll back the source disk as if it were the original snapshot.
- Copied snapshots **do not support instant access**.
- **Archived source snapshots cannot be copied** via this feature.
- First copy—or copying while changing KMS keys—can run as a **full copy** rather than incremental; budget extra bandwidth and cost.
- Disk snapshots do not preserve VPCs, ECS instance profiles, EIPs, Security Groups, DNS, or RAM roles.

### 13.2. Consistent Snapshots Are Not Necessarily Database-Consistent

A crash-consistent snapshot captures disk state at snapshot time without ensuring flushed transactions, filesystem mount state, and DB logs align across disks. On restore:

- The DB engine may need to replay WAL/binlogs and run crash recovery.
- If data and logs span multiple disks, use a supported consistent snapshot set.
- For managed RDS, **always prefer RDS backup/restore mechanisms** instead of assuming ECS disk copies replace RDS backups.
- Java apps holding local uploads should move uploads to OSS/NAS with dedicated backups, letting ECS rebuild quickly from images/IaC.

## 14. DTS Full + Incremental Sync: Which DR Does It Fit?

**Alibaba Cloud Data Transmission Service (DTS)** performs initial full migration/synchronization followed by continuous incremental sync between supported source and target DB topologies. It can serve as a **warm standby** component lowering RPO, yet is not an independent point-in-time backup.

Factors to evaluate:

- Source RDS read load and target write capacity.
- DTS instance spec and records-per-second (RPS) ceiling.
- Initial full sync, incremental updates, long transactions, large tables, and DDL compatibility.
- Schema mapping errors, privileges, and binlog/WAL prerequisites.
- Inter-Region networking and latency.
- Data verification, row counts/checksums, conflict handling, and failover sequencing.
- Whether **reverse synchronization** exists for failback to avoid dual-write conflicts.

### 14.1. DTS Throttling

2026 DTS docs allow rate limits per phase:

| Phase | Configurable Limits | Effect |
|---|---|---|
| Full synchronization/migration | Source QPS, full migration RPS, migration speed MB/s | Protects production/target DB load |
| Incremental synchronization | Incremental RPS and sync speed MB/s | Protects destination, but may increase lag |
| Runtime adjustment | Dynamically adjust limits on eligible jobs per docs | Monitor side effects and subtask behavior |

Default throttling may be **disabled**, allowing DTS to saturate production reads/writes. Conversely, throttling below the source change rate makes **replication lag grow unboundedly** without catch-up windows.

When modifying sync objects, new subtasks **may not inherit** full-sync throttling limits per docs. Re-verify throttling after any task/object edits.

### 14.2. DTS Is Not a Ransomware Backup

If a user or attacker runs `DELETE FROM orders`, a change-sync pipeline propagates that deletion straight to Region B. You still need **RDS backups/PITR** or independent recovery points to rewind before the action. A warm DB replica minimizes RPO/RTO on Region loss, but requires the ability to **halt replication and isolate corrupted data** on logic errors.

## 15. Backup Windows and Copy Speed: Controlled Optimization

Cross-region backup cannot optimize throughput blindly, as backup contention can **raise Java API latency**. Define:

- **Backup window:** heavy-I/O window, e.g., 00:00–05:00 production timezone.
- **Performance budget:** max DB CPU/IOPS, app p95, queue lag, and throttling limits.
- **Recovery objective:** newest remote restore point must meet RPO on incident.
- **Bandwidth budget:** average/peak copy rate without saturating service links.
- **Catch-up reserve:** capacity to clear backlogs after peak hours or retries.
- **Destination quota:** sufficient RDS/OSS/ECS capacity, QPS, and key permissions.

### 15.1. Solving Capacity Sizing Backwards

Suppose **30 GiB of changed data** needs copying daily. Throughput needed across 24 hours:

\[
B_{\min}=\frac{30\times2^{30}\times8}
{24\times3600\times10^6}\approx2.98\ \mathrm{Mbps}
\]

At 70% efficiency, roughly **4.26 Mbps average nominal bandwidth** clears daily changes over 24 hours. However, if it must finish **within a 2-hour window**, it requires ~**35.8 Mbps effective data throughput**, or **51.1 Mbps nominal bandwidth** at 70% efficiency—plus extra buffer for bursts and retries.

Always write units, windows, and formulas explicitly:

\[
B_{\mathrm{nominal}} \approx
\frac{D_{\mathrm{GiB}}\times2^{30}\times8}
{\mathrm{windowSeconds}\times10^6\times\eta}
\]

For 30 GiB, 2 hours, \(\eta=0.70\): **51.1 Mbps** nominal. This is a lower bound; add headroom for bursts, scanning, retries, and managed-service overhead.

### 15.2. Tuning Peak vs. Off-Peak Hours

- Lower concurrency or throttle DTS/backup clients during peak shopping hours.
- Raise limits once peak traffic subsides, provided RPO remains satisfied.
- Provision enough workers to process incremental changes below lag thresholds.
- Set a **global bandwidth/concurrency budget** across jobs sharing one path rather than letting each job max out quotas.
- Prioritize ruthlessly: DB logs/order state carry tighter RPOs than caches/reports.
- Bound retries so network congestion is not amplified.
- Measure Java app latency/errors before and after changing rate limits.

**Never try using rsync's `--bwlimit` to "throttle OSS CRR/RDS managed backups"**: those are different tools and do not govern managed service transfer rates. Apply client/tool caps only to self-managed transfer jobs you control.

## 16. Priority Rules and Throttling for Self-Managed Jobs

Custom backup tools on ECS/ACK may use **token buckets**, byte/request caps, or concurrency semaphores. For managed RDS/OSS/Cloud Backup replication, use **official settings** and product support quotas.

### 16.1. Conceptual Token Bucket

~~~text
budget = 20 MiB/s
tokens = min(bucketCapacity, tokens + rate * elapsedSeconds)

for each chunk:
    wait until tokens >= bytesInChunk
    tokens -= bytesInChunk
    upload chunk
    retry with backoff only if transient error
~~~

Key details:

1. Meter by **actual transferred bytes**, not file counts when object sizes vary wildly.
2. Semaphores keep concurrent uploads within source/destination quotas.
3. Retry transient 429/503 responses with exponential backoff + jitter per API rules—never infinite retries.
4. Checkpoint/resume avoids resending 100 GiB after a network blip.
5. Verify source checksums or part ETags/checksums per API rules; **ETag does not always equal whole-object MD5**, especially with multipart uploads or encryption.
6. Protect credentials via RAM/STS roles; never embed static AccessKeys in code/logs.
7. Ensure encryption, KMS, and TLS are valid in both Regions.
8. When Java services and backup agents share an ECS host, prevent backups from starving CPU, memory, or disk I/O.

### 16.2. Do Not Treat Throttling as an End in Itself

Sometimes capping bandwidth protects production SLOs; other times increasing bandwidth is mandatory to meet RPO. Decide based on **total cost and actual lag**. If queues grow persistently, fix it by adding capacity, lowering change rate, or redesigning replication—never by throttling down further.

## 17. Consistency Across RDS, OSS, and Events

A Spring Boot app typically runs a transaction flow like:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant J as Spring Boot
    participant D as RDS MySQL
    participant O as OSS
    participant Q as Event Queue
    C->>J: POST /orders
    J->>D: Insert order / outbox
    D-->>J: Commit
    J->>O: Upload invoice
    J->>Q: Publish order event
    J-->>C: Success
    Note over D,O: RDS backup and OSS CRR have different latencies
    Note over Q: Queue offsets/messages need separate DR planning
~~~

Note on the simplified diagram: in production, use a **transactional outbox/inbox** rather than treating DB commit + OSS upload + queue publish as an atomic transaction. On restore:

- RDS has an order row whose OSS invoice has not replicated yet.
- OSS holds an invoice while RDS restored to before the order commit.
- An event producer emitted a message and a Region B consumer replays it twice.
- External emails/payment callbacks already executed outside the cloud and cannot "roll back" via DB restore.
- Idempotency keys, object version IDs, event IDs, and reconciliation jobs restore end-to-end integrity.

### 17.1. Recovery Manifest for Linked Systems

Store a non-sensitive metadata manifest **outside the source Region**:

~~~yaml
# Operational document template; NOT an official Alibaba Cloud API.
recoverySetId: "dr-2026-11-29-01"
sourceRegion: "example-region-a"
targetRegion: "example-region-b"
rdsBackupId: "example-backup-id"
rdsRestorePointUtc: "2026-11-29T01:00:00Z"
ossReplicationWatermarkUtc: "2026-11-29T00:55:00Z"
ecsSnapshotCopyId: "example-snapshot-id"
imageDigest: "sha256:replace-with-real-digest"
sourceGitCommit: "replace-with-commit"
keyPolicyVersion: "approved-v3"
outboxCheckpoint: "example-offset"
verifiedAtUtc: "2026-11-29T02:10:00Z"
verifiedBy: "team-sre"
~~~

**Watermark** timestamps must come from verifiable data sources. Avoid setting watermarks simply from "job started at 01:00." Identifiers and object references above are illustrative.

## 18. Security for Cross-Region Transfers

The goal goes beyond eavesdropping prevention to blocking **unauthorized deletion, alteration, replacement, or reading** of copies:

| Layer | Control | What to Check |
|---|---|---|
| IAM/RAM | Separate least privilege for backup, restore, metadata read | Source role cannot delete/lock target copies if policy forbids |
| Cross-account | Separate backup destination account and approvals | Whether CRR/vault supports the account topology |
| Encryption at rest | SSE-KMS/OSS-managed/ECS snapshot encryption | Region B key active; restore role holds decrypt permission |
| Data in transit | Managed service transport security or HTTPS/TLS for client copies | Cross-border routes, certs, managed product guarantees |
| Immutability/retention | OSS Object Lock, Cloud Backup Backup Lock per eligibility | Retention applies to right objects; do not assume target vault locks automatically |
| Versioning | OSS bucket versioning and version recovery | Deletes/delete markers and lifecycles do not breach retention |
| Audit | ActionTrail/SLS/CloudMonitor/backup history | Who edited policies, disabled jobs, deleted sets, or touched KMS |
| Data residency | Region pairs, laws, data contracts | Cross-border copies approved with required consent/notices |

### 18.1. KMS Keys Must Be Restorable in the Target Region

Encrypted ECS snapshot copies and SSE-KMS OSS CRR require **KMS keys** and matching permissions. If the source key is disabled, the target lacks keys, or policies fail to grant `Decrypt` to the DR role, data exists yet **cannot be read or restored**. Never settle for backup status `SUCCESS`; **test creating disks, reading objects, and restoring DBs with the actual DR role**.

Consider key separation: never share production KMS key disable/delete rights with daily backup operators. During key rotation, check impact on older copies and retain key material/metadata per supported policy.

### 18.2. Accidental Deletions Must Not Replicate Blindly

If mass-deletion defense is a primary goal, maintain **independent backup points with adequate retention** and **prevent source delete privileges from reaching copies**. Check OSS CRR delete replication settings, Cloud Backup target vault lifecycle/Backup Lock, and RDS cloud-disk backup loss upon source release.

### 18.3. Prepare Protections Before Incidents Hit

During ransomware, do not scramble to revoke credentials or build Region B from scratch. Prepare in advance:
- Break-glass roles with MFA and auditing.
- VPC/SGs/routes/DNS/KMS/ACR in the target Region.
- Versioned IaC manifests and image digests.
- Backup isolation, service quotas, and support escalation paths.
- Offline/immutable recovery evidence and owner sign-offs.

## 19. Monitoring: Proving Copies Are Fresh and Restorable

A dashboard reading "OK" is insufficient. Track:

| Signal | Definition | Alert Action |
|---|---|---|
| Last source backup success | Completion time of valid source backup | Alert if schedule lags |
| Last destination recovery point | Timestamp of newest **restorable** data at destination | Alert when age breaches RPO budget |
| Transfer queue/backlog | Bytes/objects/backup sets pending | Continuous growth → bandwidth/capacity issue |
| Effective throughput | Bytes transferred / elapsed (excluding idle gaps if needed) | Below baseline → diagnostics |
| Replication lag p95/max | Age of copied objects/log points | Exceeds source RPO threshold |
| Retries/errors | Timeouts/429/503/KMS/RAM permission errors | Triage failures |
| Destination storage | Free capacity, snapshot counts, vault retention | Quota/cost/deletion risk |
| Restore success rate | Drill pass rate and data validation status | Restore fail → backup non-compliant |
| Recovery elapsed time | Time-to-operational-service in DR drill | Exceeds RTO → redesign |
| Monthly cost | Cross-region traffic + storage + replication add-ons | Over budget → optimize |

### 19.1. Clear State Definitions

A proper dashboard separates:

- **Source backup SUCCESS**.
- **Copy/replication RUNNING**.
- **Destination backup AVAILABLE**.
- **Restore job COMPLETED**.
- **Application/business validation PASS**.

Never equate `AVAILABLE` or `100% copied` with `application recovered`. If log replication stalls, metrics ingestion may lag too; configure an independent **telemetry silence** alert.

### 19.2. Latency Alerting

Illustrative policy example:

~~~yaml
# Internal SLO policy; NOT an SLS/CloudMonitor API object.
alerts:
  - name: remote-backup-age
    thresholdMinutes: 30
    consecutiveWindows: 3
    severity: critical
    owner: sre-data
  - name: replication-backlog-growing
    thresholdGiB: 100
    observationMinutes: 60
    severity: warning
    owner: cloud-platform
  - name: restore-drill-failed
    severity: critical
    owner: recovery-operations
~~~

Pick thresholds aligned with real RPO/SLOs and product-exposed metrics. For a 24-hour RDS backup cycle, `remoteBackupAge > 30 minutes` will fire constantly; make sure the **source can physically meet the objective before setting alerts**.

## 20. Recovery Runbook When the Source Region Is Unavailable

### Phase 0: Pre-Incident Preparation

1. Confirm Region B and supported services/quotas/Region pairs.
2. Build DR VPC, vSwitches, security groups, NAT/PrivateLink if needed, DNS, TLS/CA, RAM/KMS, and private registry access.
3. Rehearse restoring RDS, OSS, ECS/ACK, and dependencies using the **exact incident identity**.
4. Store IaC configs, container image digests, secret references, and recovery manifests outside Region A.
5. Maintain application priority lists, runbooks, and failover approvers.

### Phase 1: Confirm Incident and Freeze Mutations

1. Record **incident time UTC**, blast radius, decision owner, and RPO expectations.
2. Verify ground truth: is Region A genuinely down or is it a DNS/network issue?
3. Halt dangerous delete/write automation, backup policy edits, or untested bidirectional replication.
4. **Prevent split-brain**: never allow Region A and B to accept writes to the same dataset without consensus/fencing.
5. Select the **newest complete, restorable recovery point** for each dataset at the target.

### Phase 2: Restore Foundation and Data

1. Verify KMS keys/roles and destination quotas.
2. Provision the Region B RDS instance from cross-region backup per engine/storage constraints.
3. Recover OSS data from the CRR destination bucket or Cloud Backup restore job; verify versions/metadata.
4. Create ECS disks from copied snapshots or deploy Java/ACK via IaC and ACR images.
5. Restore NAS/PVCs and event data per plan.
6. Verify DB schemas, IAM/DB accounts, secrets, and external APIs.
7. Verify restore consistency against manifests, row counts, checksums, and business invariants.

### Phase 3: Restore Application

1. Deploy Spring Boot with Region B config, new RDS/OSS endpoints, and granted service roles.
2. Check readiness/liveness, logs, traces, and HTTP smoke tests.
3. Execute **synthetic business transactions without real money**, testing invoice uploads, outbox, and consumer idempotency.
4. Switch ALB/Ingress/Global Traffic Manager or DNS failover once the service is genuinely ready.
5. Manage client DNS caching/connection pooling, TTLs, and traffic drains.
6. Monitor 5xx rates, p95/p99 latency, RDS connections, and queue lag throughout an observation window.
7. Publish **measured actual RPO and RTO**, lost data, or items awaiting reconciliation.

### Phase 4: Prevent Cascading Side Effects

- Ensure Region A cannot silently recover and start accepting parallel writes once Region B is active.
- Ensure old CRR or DTS tasks cannot overwrite Region B with stale/corrupt data.
- Never delete backup sets or restore volumes immediately after one smoke test.
- Archive the incident timeline, evidence, and action IDs for auditing.

## 21. Failback: Returning to Region A Is Harder Than Failover

Once Region A recovers, production data has mutated in Region B. You cannot simply flip DNS back to Region A without **losing new writes**.

Suggested workflow:

1. Region B remains the **source of truth**; establish commit/transaction checkpoints.
2. Prepare Region A via fresh restore/rebuild—never reactivate the stale database as primary.
3. Configure **reverse synchronization** (DTS or suitable migration), checking topology/engine/routing and conflicts.
4. Verify RDS/OSS/event consistency and replay/reconcile eventual workflows.
5. Freeze or drain writes during a change window, wait for replication catch-up, and confirm zero/acceptable lag.
6. Switch traffic back to Region A; monitor against quantitative rollback criteria.
7. Stop reverse sync or decommission Region B only after backup retention windows and separate sign-off.

An architecture with **one-way cross-region backups** alone does not support reverse sync/failback. Design and budget for failback from day one, including failback drills.

## 22. Budgeting Cross-Region Copy and Recovery Costs

Typical cost items:

| Item | Example | Notes |
|---|---|---|
| Source backups | RDS automatic backups, Cloud Backup, ECS snapshots | Free quotas/rates vary by engine/storage |
| Cross-region transfer | OSS CRR traffic, RDS geo-backup network, ECS snapshot copy traffic | Pricing varies by Region pair |
| Destination storage | OSS buckets, RDS backup sets, copied snapshots, target vaults | Retention may be independent or tied to source |
| RTC/acceleration | OSS RTC, transfer acceleration | Enable only when RPO and Region pairs justify it |
| Encryption/KMS | CMK/API usage and key management | Varies by product and key choice |
| Standby compute | Warm-standby ECS/ACK/RDS, ALB, NAT, ACR | Lowers RTO at ongoing compute cost |
| Restore drills | RDS instances, data retrieval, outbound bandwidth, testing | DR tests require recurring budget |
| Logs/monitoring | SLS, ARMS, CloudMonitor storage/queries | Needs retention and access policies |
| Cleanup/retention | Copied snapshots kept forever if forgotten | Set dedicated retention policies in Region B |

Estimate using **actual backup size, retained version counts, daily incremental change, and peak traffic**, rather than assuming "Region B costs 100% of Region A." For example, OSS CRR incurs traffic and request fees; Cloud Backup cross-region incurs storage + transfer; ECS snapshot copy incurs snapshot storage + transfer + optional KMS; RDS cross-region incurs storage and network charges.

**Pricing/unit note:** provider prices vary by Region, edition, billing model, and time. Never put static USD/GB figures from teaching examples into production budgets; consult current official pricing at purchase time.

## 23. Troubleshooting Slow or Missing Cross-Region Backups

| Symptom | Likely Cause | First Investigation Step |
|---|---|---|
| RDS cross-region enabled, no backup set yet | Local backup unfinished, unsupported storage/engine | Inspect local backup policy and Region pair |
| RDS lacks fresh log recovery points | Cross-region log backup off or newly enabled | Check log toggle, enablement timestamp, log chain |
| RDS cloud-disk source released | Cross-region backups may not be preserved | Check storage-type docs; never release without independent backup |
| OSS CRR historical stuck at 0% | Object scan progress not yet updated or bad permissions | Inspect destination capacity/objects and RAM policies |
| OSS CRR lagging for hours | Service bandwidth/RTC unsupported, high object count, quota | Inspect progress/bandwidth; escalate to support |
| OSS target missing objects | Prefix filters, unsupported storage class, KMS, propagated deletes | Inspect versioning, filters, source events |
| OSS object overwritten | Target bucket has same-key writes or direct writes | Inspect version IDs and target write policies |
| Cloud Backup target vault missing points | Source in archive tier, unsupported vault type, or replication lag | Check Standard-tier points and target vault |
| ECS snapshot copy failed | Snapshot archived, encryption/KMS, Region/quota | Inspect source state, keys, and console errors |
| DTS incremental lag rising | Source writes > throughput/RPS, slow target, large transactions | Check DTS specs, throttling, target DB load |
| Low copy Mbps while link idle | QPS/CPU/disk/API bottleneck rather than network | Profile throughput stage by stage |
| Raising concurrency triggers 429/503 | Quota or rate limit breached | Lower concurrency, add backoff+jitter |
| Restore job completed, app fails | Missing secrets/roles, schema, DNS, queues, or files | Run business smoke and consistency tests |
| RPO dashboard green, restore misses data | Tracked job start time instead of restore point | Switch metric to verified recovery points |
| Copy exists, cannot decrypt | Target KMS key disabled or missing permissions | Test restore with DR role and audit key |
| Region B lacks capacity during disaster | Unreserved quotas or changed Region support | Pre-provision critical capacity and run DR drills |

### 23.1. Short Diagnostic Flow

~~~mermaid
flowchart TD
    L["Region B recovery point too old"] --> S{"Source backup/job OK?"}
    S -- "No" --> SX["Fix source backup policy/agent"]
    S -- "Yes" --> T{"Transfer job/progress running?"}
    T -- "No" --> PERM["Check supported route, RAM/KMS/vault policies"]
    T -- "Yes" --> B{"Backlog shrinking?"}
    B -- "No" --> BOT["Measure read/network/API/write bottlenecks and throttling"]
    B -- "Yes" --> REST["Verify destination recovery set usable"]
    REST --> TEST["Restore drill + business consistency"]
    BOT --> SUP["Increase capacity/shift window/escalate support"]
~~~

Always start from the **required recovery timestamp and recovery point type** before debugging raw throughput. Some pipelines are genuinely slow; others finish copying while progress views lag behind metadata indexing.

## 24. Hands-on Exercise: Recovering Spring Boot in a DR Region

**Sandbox scenario:** Java `order-api` runs on ECS or ACK in Region A, storing orders in RDS MySQL, invoices in OSS, and dummy files on an ECS data disk. Region B is an authorized recovery Region. Use synthetic data only—never real customer names or credit cards.

### Part A — Inventory and Target Design

1. Diagram Region A/B, dependencies/backup paths, VPC/SGs/KMS/ACR, and target services.
2. Assign illustrative RPO/RTO: orders 1 hour, invoices 2 hours, Java stateless 4 hours.
3. Gather baseline metrics: DB logical size, OSS object sizes/counts, snapshot sizes, changes/day, and peak changes/hour.
4. Build the theoretical calculation for 500 GiB/200 Mbps/70% and size 30 GiB inside 2 hours.
5. Map solutions per resource type, supported Region pairs, quotas, and data residency.

### Part B — Replicating Copies to Region B

1. RDS sandbox: take a valid backup and enable **cross-region backup** where supported; enable log copy if needed and supported.
2. OSS sandbox: create bucket B in another Region, enable versioning and CRR configured **not to replicate destructive deletions** if DR policy demands and the service supports it.
3. ECS sandbox: snapshot a data disk and copy to Region B; for encrypted snapshots, configure KMS keys and test decryption.
4. Cloud Backup sandbox: create a backup vault and replication target vault where sources and Regions qualify.
5. Record start/completion timestamps, volumes/objects, restore-point IDs, cost estimates, and errors.

### Part C — Testing Bandwidth and Backlog

1. Monitor RDS cross-region backup sets, OSS historical/incremental progress, ECS snapshot copy progress, and Cloud Backup target points.
2. Log **bytes transferred** and elapsed time; compute effective throughput vs. estimates.
3. Generate synthetic object mutations to measure incremental lag and compare source/target timestamps.
4. For self-managed jobs, test capping concurrency/bandwidth; never attempt client bandwidth caps on managed copies lacking API support.
5. If using a DTS sandbox, set full/incremental throttles below load capacity and observe lag under rising source writes.
6. Compare Java/RDS p95 CPU before and after to verify copying does not hurt production latency.

### Part D — Restore Drill

1. Simulate Region A unavailability **without deleting real Region A resources**.
2. Restore RDS to a **new instance** in Region B from a backup set; log version, restore duration, and missing data window.
3. Read OSS objects from the destination bucket or run a Cloud Backup restore into a new bucket.
4. Build an ECS from image/IaC and attach a disk restored from snapshot; deploy a known Java image digest.
5. Point Spring Boot to Region B RDS/OSS with proper RAM/KMS/DB accounts; test orders/invoices/outbox.
6. Compare record counts, object checksums/version IDs, and business invariants.
7. Record **achieved** RPO/RTO and any data gaps; never mark "passed" before restore finishes.
8. Clean up **sandbox resources only** after archiving evidence per policy; leave production backups/vaults untouched.

### Part E — Report

A complete report must contain:

- Topology/Region pairs and dataset inventory.
- RPO/RTO targets versus actual restore measurements.
- Size/throughput/backlog tables with explicit units and assumptions.
- Per-product backup/replication configs, limits, and permissions.
- Source point, target point, restore job ID, and restore validation results.
- Security/KMS/immutability checks and cost/retention breakdown.
- Failover/failback runbook, split-brain risks, and owners.

## 25. Protection and Performance Test Matrix

| ID | Condition | Expected Result |
|---|---|---|
| B01 | RDS has local backup only | No cross-region recovery points by default |
| B02 | RDS cross-region enabled, local backup incomplete | Do not count transfer as having a complete point |
| B03 | RDS cloud-disk cross-region restore | Target **new instance in destination** per docs |
| B04 | RDS cross-region log copy enabled after old logs generated | Do not assume historical logs backfill |
| B05 | Source RDS instance released | Check storage-type retention first; never delete blindly |
| B06 | New OSS CRR with historical data disabled | Pre-existing objects may be absent at destination |
| B07 | OSS CRR source delete | Verify delete markers/config and version recovery |
| B08 | OSS CRR permanent version deletion | Prevent destructive deletions from wiping anti-loss copies |
| B09 | OSS RTC on unsupported Region pair | Do not promise 99.99% in 10 minutes |
| B10 | OSS bucket with vast small-object count | QPS/listing/metadata creates bottleneck |
| B11 | CRR progress stuck at 0% | Inspect source permissions and target traffic before declaring hung |
| B12 | Cloud Backup target vault receives Standard-tier point | Restore point appears and restores cleanly |
| B13 | Cloud Backup source transitions to Archive tier | Inspect target point lifecycle/deletion |
| B14 | Cloud Backup replication relationship stopped | New backups stop auto-replicating |
| B15 | ECS snapshot archived | Cross-region copy restricted per current feature limits |
| B16 | Copied ECS snapshot lacks source retention/tags | Set target policy to avoid infinite storage charges |
| B17 | Encrypted ECS snapshot copy | Target KMS key/Decrypt permissions valid |
| B18 | Unthrottled DTS full sync | Abnormal source/target DB load detected |
| B19 | DTS incremental throttle below write rate | Lag/backlog climbs and triggers alert |
| B20 | 500 GiB at 200 Mbps and 70% efficiency | Lower bound roughly 8.5 hours |
| B21 | Bandwidth cut while demanding 5-min RPO | Policy gate forces capacity redesign |
| B22 | Copy metrics missing source telemetry | Never report zero errors as copy success |
| B23 | RDS restored while OSS invoice missing | Business consistency test FAILS |
| B24 | Backup set exists, KMS key missing | Restore fails; protect keys & roles |
| B25 | Failover where both Regions accept writes | Split-brain prevented by fencing/ownership |
| B26 | Failback after Region B absorbed writes | Reverse sync/reconciliation before cutover |
| B27 | Admin deletes source backup | Target data policy verified independently |
| B28 | Unapproved cross-border transfer | Compliance gate FAILS |
| B29 | Restore job succeeds, Java smoke test fails | Do not mark DR PASS |
| B30 | Sandbox cleanup | Deletes only test IDs; preserves production backups |

## 26. Production Implementation Checklist

- [ ] Dataset inventory lists owners, sensitive data, and source/target Regions.
- [ ] Region pairs and storage/engine support verified **per product**, not assumed just because Region B exists.
- [ ] Business-approved RPO/RTO validated against actual restore points.
- [ ] Point-in-time backups clearly distinguished from async replication and warm standby.
- [ ] Source schedules, target lags, and retention known for every source.
- [ ] RDS cross-region backups enabled with log copy as needed and verified remote recovery points.
- [ ] RDS storage types/engines and post-release retention checked before destructive edits.
- [ ] OSS CRR historical/delete/versioning rules reviewed and tested.
- [ ] For tight RPOs, OSS RTC/Region support and billing/limits verified.
- [ ] Cloud Backup target vault types, Standard-tier copy, retention, and lifecycles verified.
- [ ] Destination ECS snapshots have explicit retention policies; archived snapshots not expected to copy.
- [ ] KMS keys, RAM/STS roles, and decryption tested in Region B.
- [ ] Effective transfer throughput, source change rates, backlogs, and peak windows measured.
- [ ] Bandwidth/concurrency budgets prevent Java/RDS production from breaching latency/CPU SLOs.
- [ ] Alerts active for backup/job failures, data freshness, telemetry silence, and restore drill failures.
- [ ] Retention/immutability/cross-account separation applied where data policies require.
- [ ] DR Region has VPC/SG/DNS/TLS/ACR/IaC, quotas, and budgets.
- [ ] Business consistency checks link RDS, OSS, event queues, and outbox.
- [ ] Failover/failback runbooks cover split-brain fencing and write control during cutover.
- [ ] Restore drills executed in Region B with real incident roles, keys, and capacity.
- [ ] Never delete source backups or data before independent recovery proof exists.
- [ ] Scheduled retention cleanup prevents copied snapshots from living indefinitely.

## 27. Self-Check Questions

1. Why is multi-AZ HA inadequate when an entire Region fails?
2. How do backups differ from OSS CRR and DTS synchronization during accidental deletion?
3. Is RPO measured from backup start time or the newest restorable recovery point?
4. Why doesn't enabling cross-region RDS backup automatically create a new 10-minute backup schedule?
5. What special behavior applies to RDS MySQL cloud disks when the source instance is released?
6. Why must RDS cloud-disk cross-region restores create a new instance at the target per documentation?
7. How can OSS CRR delete replication undermine DR objectives?
8. Does RTC guarantee every object across every Region pair completes within 10 minutes?
9. When OSS historical progress stays at 0%, which two root causes should be checked?
10. Can a cross-region Cloud Backup target vault host new backup plans directly?
11. When a source vault transitions backups from Standard to Archive, what must be checked at the target?
12. Do copied ECS snapshots inherit source retention and tags?
13. Why does an existing disk snapshot not prove consistent Java DB application recovery?
14. Why does 500 GiB over 200 Mbps at 70% efficiency take roughly 8.5 hours as a lower bound?
15. How does Mbps differ from MB/s, and why distinguish GiB from GB?
16. If a source mutates 50 GiB/hour while copy throughput is 29 GiB/hour, how does the backlog grow?
17. What non-network bottlenecks can throttle replication?
18. Why can increasing concurrent transfers actually reduce overall throughput?
19. DTS throttling lowers production load, yet how does it affect RPO?
20. Why don't managed RDS/OSS replication streams necessarily traverse an ECS NIC?
21. What happens if a backup is KMS-encrypted and Region B lacks decrypt permissions?
22. If Region B has RDS backups and OSS CRR, but Java lacks images/secrets, is DR complete?
23. Why keep a recovery manifest linking RDS/OSS/queue timestamps?
24. Which steps belong inside RTO beyond raw data restore time?
25. Why can't you fail back after failover simply by flipping DNS back to Region A?
26. How do Backup Lock/immutability differ from versioning and delete markers?
27. During a restore drill, what metrics and business invariants must be checked?
28. Which cross-region backup cost items are most often overlooked?

## 28. Official References

The documents below reference 2026 Alibaba Cloud content. Real support matrices, menus, billing, and Region pairs vary by service/engine/edition. Always consult current docs before production changes or source deletion.

### ApsaraDB RDS and Database Backup

- [RDS MySQL — Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance) — local backup copying, Regions, storage limits, log backups, retention, and cost.
- [RDS MySQL — Restore data across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions) — restore workflows and restore-instance limits.
- [RDS MySQL — Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide) — schedules, data/log backups, and performance impact.
- [DTS — Enable throttling for data migration](https://www.alibabacloud.com/help/en/dts/user-guide/enable-throttling-for-data-migration) — full/incremental limits and workload impact.
- [DTS — Configure data synchronization task](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-synchronization-task) — full/incremental sync speed/QPS/RPS, verification, and alerts.
- [DTS — Troubleshoot incremental synchronization lag](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed) — RPS/transaction load, task specs, and diagnostics.

### OSS Cross-Region Replication

- [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/) — async consistency, history, deletes, encryption, Region support, and billing.
- [OSS — CRR within the same account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) — Region pairs, configs, versioning, and rule warnings.
- [OSS — CRR across accounts](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-cross-region-replication) — cross-account permissions, deletion semantics, and replication acceleration.
- [OSS — Replication Time Control](https://www.alibabacloud.com/help/en/oss/user-guide/rtc) — 99.99% within 10 minutes with conditions and supported Region pairs.
- [OSS — Data replication troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-troubleshooting) — historical progress, permissions, slow replication, and event notifications.
- [OSS — Limits](https://www.alibabacloud.com/help/en/oss/user-guide/limits) — requests, bandwidth, and dedicated replication quotas.

### Cloud Backup and ECS Snapshots

- [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup) — backup vaults, replication target vaults, supported sources, retention, and restore.
- [ECS — Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot) — KMS, uncopied retention/tags, full initial copy, and pricing.
- [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview/) — snapshot security, storage tiers, and source limits.

**Remember:** the goal of cross-region copies is **recovering the system within committed RPO/RTO when the source fails**. Achieving this requires choosing the right mechanism per dataset, calculating **real bandwidth/bursts/backlog**, measuring the **newest complete recovery point at the destination**, securing permissions/KMS/retention, and running regular **full-application restore drills**. A badge reading "replication enabled" or "snapshot copied" alone never guarantees data is accurate, fresh, or restorable.
