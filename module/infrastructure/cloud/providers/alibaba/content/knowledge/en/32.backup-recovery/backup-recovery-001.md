# Defining RPO, RTO, and Protection Scope

> **Chapter:** Backup and Recovery  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Designing and operating applications on Alibaba Cloud with VPC, ECS, OSS, ApsaraDB RDS, ACK, serverless, and integrated services; emphasizing secure, scalable, observable, and cost-controlled infrastructure.
>
> **Running Example:** An ordering platform using Java/Spring Boot running on Alibaba Cloud Container Service for Kubernetes (ACK), ApsaraDB RDS for storing orders, OSS for storing invoices, an event-processing queue, and an operational observability system.

## 1. Why Define RPO/RTO Before Choosing Backup Tools?

Suppose a misconfiguration drops the orders table in RDS at 14:00. The system has a backup from 00:00 that day, and restoring the backup takes another 3 hours. On the console, the backup is marked **Successful**. For customers, up to 14 hours of data may have been lost, and orders cannot be placed for 3 hours or longer.

What matters is not merely **whether a backup exists**, but:

- What is the **maximum amount of data** the system can afford to lose?
- **How quickly must the system restore service** once an incident begins?
- Which data types, configurations, identities, encryption keys, and dependencies **must be restored** for users to complete their work?
- Can those objectives actually be met given the current architecture, permissions, bandwidth, capacity, and operational procedures?

Those three questions correspond to **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)**, and **recovery scope** (the scope to protect/recover).

An enterprise may choose different RPO/RTO levels for journeys such as placing orders, signing in, browsing the catalog, downloading invoices, or generating internal reports. You should not copy a single generic target across every resource and assume the recovery quality of the entire product will be equivalent.

### 1.1. Lesson Objectives

After this lesson, you will be able to:

1. Accurately explain RPO, RTO, MTPD/MAO, and their relationship to SLA/SLO.
2. Conduct a Business Impact Analysis (BIA) to prioritize journeys for recovery.
3. Build a data inventory and dependency map for an Alibaba Cloud application.
4. Calculate data loss windows and recovery times across concrete scenarios.
5. Choose backup, point-in-time recovery, replication, or high availability based on needs rather than feature marketing.
6. Define scope covering RDS, ECS, OSS, ACK, configurations, secrets, audit logs, queues, and off-cloud assets.
7. Build a recovery objective register with owners, tiers, measurement methods, evidence, and drill cadences.
8. Identify gaps in consistency, retention, access permissions, cost, and ransomware resilience.
9. Organize a simulated recovery exercise with evidence without impacting production.

## 2. Definitions of RPO, RTO, and Related Terms

### 2.1. RPO: How Much Data Loss Is Acceptable?

**RPO — Recovery Point Objective** is the maximum period of data loss an organization accepts when recovering from an incident. It describes the age of the data point required after recovery relative to the time of the incident, not the time needed for the restore command to finish.

Example:

- An incident occurs at **14:00**.
- The approved RPO is **15 minutes**.
- A valid recovery point must represent data at **13:45 or newer**, provided that data is consistent and usable.

If the last valid recovery point is 13:30, the potential data loss window is 30 minutes, exceeding the 15-minute RPO.

For transactional data, "newest" is not enough: the backup must be **consistently recoverable**. A file copy of a database actively writing data may be recent without being a valid recovery point.

### 2.2. RTO: By When Must Service Be Operational Again?

**RTO — Recovery Time Objective** is the maximum allowable time from a defined incident/disruption until service capability is restored to an acceptable level.

Example:

- Checkout goes down at **14:00**.
- The agreed RTO is **60 minutes**.
- Before **15:00**, the system must meet the criteria that **valid orders are accepted, confirmed, persisted accurately, and the minimum required traffic is served**.

If the DB finishes restoring at 14:35, but DNS, application credentials, or business checks are not completed until 15:20, **RTO has been violated**.

**Do not measure RTO solely by the runtime of the restore job.** You must include incident detection, decision-making, resource provisioning, restore, data reconciliation, traffic cutover, and verification that real users can use the service.

### 2.3. MTPD / MAO and Actual Recovery Time

- **MTPD (Maximum Tolerable Period of Disruption)** or **MAO (Maximum Acceptable Outage)**: the maximum disruption duration an organization can tolerate before impact becomes unacceptable. Specific names and methodologies vary by BCP/DR framework.
- **RTO** is typically set lower than the tolerable disruption limit to provide a safety margin.
- **Actual Recovery Time (ART)**: the actual duration measured during an incident or drill.
- **Actual Recovery Point / achieved RPO**: the age of lost data or the lag of the restored point, measured against a clear incident timestamp.

An SLA provides a contractual commitment; an SLO is an internal quality target; RPO/RTO are recovery objectives during an incident. These concepts are related but do not replace one another.

### 2.4. Comparison Example

| Metric | Question | Illustrative Example |
|---|---|---|
| RPO | How much data can be lost at most? | Up to 15 minutes of transactions |
| RTO | How long can service be down at most? | Checkout recovers within 60 minutes |
| MTPD/MAO | How long before damage exceeds tolerance? | Cannot continue normal operations after 4 hours |
| Retention | How long must copies be kept? | 30 days operational, longer per policy |
| Backup frequency | At what cadence are backups created? | Periodic full backups + logs/PITR |
| Restore duration | How long does restoring the DB alone take? | Measured in each trial |
| Detection time | How long until an incident is detected? | 5 minutes from initial signal |
| Data consistency | Is restored data valid? | Orders, items, and events do not contradict |

**RPO and RTO are conceptually independent.** A system can achieve near-zero RPO through synchronous replication while still having a large RTO if logical errors must be investigated and the application re-established; or a low RTO via fast region failover while data in the standby region lags behind.

## 3. Illustrative Timelines and Calculations

### 3.1. Case with Periodic Backups Only

~~~mermaid
flowchart LR
    A["13:30<br/>Latest valid backup"] --> B["13:45<br/>15-minute RPO target"]
    B --> C["14:00<br/>Incident occurs"]
    C --> D["14:05<br/>Alert confirmed"]
    D --> E["14:20<br/>Restore started"]
    E --> F["14:50<br/>DB restore finished"]
    F --> G["15:20<br/>Application verified operational"]
~~~

*In the diagram, labels use hypothetical timestamps; they are not Alibaba Cloud service commitments.*

Restoring the 13:30 backup for a 14:00 incident:

\[
\text{Data loss window} = 14{:}00 - 13{:}30 = 30\text{ minutes}
\]

If checkout resumes operating at 15:20:

\[
\text{Actual recovery time} = 15{:}20 - 14{:}00 = 80\text{ minutes}
\]

With a **15-minute** RPO and **60-minute** RTO, both objectives are **missed**.

### 3.2. Case with Log Backups and PITR

Suppose the platform has full backup data and a valid transaction log chain up to **13:59**. You can restore to 13:59, where the engine/edition/feature supports it; the theoretical data loss window is only **1 minute**, yet the recovery procedure may still take over an hour.

A recovery point *close* to the incident does not prove RTO. You must measure the complete workflow from user impact until the service functions properly.

### 3.3. RTO Planning Formula

A sequential additive model:

\[
T_{\mathrm{recovery}} =
T_{\mathrm{detect}} +
T_{\mathrm{triage}} +
T_{\mathrm{provision}} +
T_{\mathrm{restore}} +
T_{\mathrm{validate}} +
T_{\mathrm{cutover}}
\]

Example:

| Activity | Assumed Duration |
|---|---:|
| Detection | 5 minutes |
| Triage and decision | 10 minutes |
| Provision standby DB/infra | 15 minutes |
| Data restore | 25 minutes |
| Reconciliation + smoke test | 10 minutes |
| Traffic/config cutover | 5 minutes |
| **Total** | **70 minutes** |

If RTO is only 60 minutes, the plan is insufficient. You can optimize via **warm standby, automation, rehearsal, replication, or parallelizing tasks**. In practice, steps that run in parallel make total time follow the **critical path**, rather than simply summing all job times. When calculating, map dependencies and use actual measured durations.

## 4. How Backup, High Availability, Replication, and Disaster Recovery Differ

| Mechanism | Primary Problem Solved | Does Not Automatically Guarantee |
|---|---|---|
| Point-in-time backup | Recovery after accidental deletion, logic bugs, ransomware | Short RTO or very low data loss |
| Snapshot | Captures disk state at a point in time | Application consistency without coordination |
| PITR (point-in-time recovery) | Selects a data point close to incident from full/log backups | Fast restoration of app/routes/secrets |
| Same-region / AZ replication | Provides a copy for node/disk failure | Preventing accidental deletes from propagating to replica |
| Cross-region replication | Maintains a copy in another region | Zero RPO or protection against replicated logic errors |
| High availability (HA) | Reduces disruption when a component fails | Historical data backups |
| Warm standby | Pre-provisioned secondary infrastructure | Automatic failover with accurate data and permissions |
| Active-active | Multiple sites serving concurrently | Write conflict resolution and consistency |
| DR plan / runbook | End-to-end recovery during an incident | Meeting RTO without rehearsal |

**Backup is not HA; replication is not backup.** For example, if an SQL statement accidentally deletes data, a DB replica may replicate that deletion immediately. You must have recovery points separated from the mutation stream and retained long enough.

For OSS, **cross-region replication (CRR) is asynchronous** and can replicate delete/overwrite operations depending on configuration. Thus CRR provides a copy in another region but does not replace independent versioning/backup for recovering from logic errors. ([OSS CRR documentation](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/))

## 5. Starting with Business Impact Analysis (BIA)

### 5.1. Assessing Impact by User Journey

Do not start with a list of "how many ECS instances exist." Start with what the system serves:

- Customers creating orders and receiving confirmation.
- Customers signing in and checking purchase history.
- Customers downloading invoices.
- Accounting closing revenue or issuing refunds.
- Staff handling inventory operations.
- Services sending email/SMS or updating search indexes.

For each journey, interview the **product owner, data owner, operations, legal/compliance, and engineering teams**:

1. What happens if the service is down for 5 minutes, 1 hour, 4 hours, or 1 day?
2. Is there loss of revenue, orders, irreplaceable data, legal evidence, or customer trust?
3. Which tasks can be handled manually or queued for later processing?
4. Do peak seasons, accounting close periods, or settlement hours increase the impact?
5. Is data required to recover within a specific region/country?
6. Within what timeframe do customers/contracts require incident notification or recovery?
7. Can the system temporarily run in read-only or partially degraded mode?

### 5.2. Illustrative BIA Table

| Journey | Outage Impact | Data Loss Tolerance | Suggested RTO | Suggested RPO |
|---|---|---:|---:|---:|
| Place order | Loss of transactions/revenue, hard to reconcile | Very low | 30 minutes | 5 minutes |
| Payment update | Lost or duplicated financial status | Virtually zero tolerance for confirmed transactions | 15 minutes | Near 0 for confirmed state |
| Sign in | Cannot access application | Needs consistent identity data recovery | 60 minutes | 15 minutes |
| Browse catalog | Cannot view products | Rebuildable from primary source | 4 hours | 24 hours |
| Download invoice | Delayed document access | Issued documents must not be lost | 4 hours | Very low / per source |
| Analytics dashboard | Delayed reports, does not block checkout | Can be recomputed | 24 hours | 24 hours |
| Search index | Search degraded | Can be reindexed | 6 hours | Per source data |

**These are hypothetical targets for learning purposes, not Alibaba Cloud standards.** A "near-zero RPO" target is especially costly and must be defined around synchronous architecture and transactional reliability; it cannot be assumed merely by enabling automatic backups.

### 5.3. Priority Tiering

One way to structure tiers:

- **Tier 0 — Critical:** payment flows, order creation, or unrecoverable data; requires strong recovery and reconciliation plans.
- **Tier 1 — High:** sign-in, invoice issuance, directly customer-facing functions; brief disruption may be tolerated.
- **Tier 2 — Medium:** reporting, indexing, or services with temporary workarounds.
- **Tier 3 — Low:** aggregated/rebuildable data, experimental services, non-authoritative caches.

A tier is a **priority classification**, not an automatic RPO/RTO assignment. Final targets must be approved by owners and validated through drills.

## 6. Protection Scope: Don't Just List Database Names

### 6.1. Inventory by Data Characteristics

| Category | Example | Back Up or Rebuild? | Additional Questions |
|---|---|---|---|
| Primary transactional data | RDS orders/payments | Backup/PITR + consistency | Are any records already acknowledged to clients? |
| Irreplaceable files | OSS invoice/source document | Versioning/backup based on risk | Are retention and restore permissions in place? |
| Session state data | Redis/Tair, session store | Depends on RTO and re-login capability | Is losing sessions acceptable? |
| Queue/event backlog | Message queue, outbox, DLQ | State protection/durable replay | Could events be lost or processed twice? |
| Background job data | Job state, workflow checkpoint | Durable storage, state recovery | Are retry/idempotency supported? |
| Cache | In-memory cache | Rebuildable, usually not backed up | Does warm-up time affect RTO? |
| Search index | OpenSearch/Elasticsearch | Snapshot or reindex | How long does reindexing take? |
| Images/artifacts | ACR container image | Provenance and retention | Are older digests for rollback still retained? |
| IaC/config | ROS/Terraform, Helm, GitOps | Version control and independent backup | Are permissions sufficient to rebuild infra? |
| Secrets/crypto keys | KMS, certificate, access credential | Dedicated recovery/rotation plan | Does losing a key render backups unusable? |
| Audit/observability | ActionTrail, SLS logs, metrics | Retained per retention/compliance | Are post-incident forensics required? |
| Account/DNS/network | RAM, DNS, VPC, ALB, routes | IaC + access recovery runbook | Who has authority to change routing in an emergency? |
| External configs | Payment partners, webhooks, IdP | Documentation + recovery procedure | How does recovery depend on external services? |

### 6.2. Source of Truth vs. Derived Data

Classify data into:

- **Source of truth:** no other original exists to recreate it accurately, such as confirmed orders in the DB.
- **Derived/rebuildable:** can be recreated from the source of truth, such as search indexes, caches, or summary reports.
- **Transient:** queues, sessions, in-flight jobs; partial loss may be acceptable if business-approved.
- **Compliance record:** legal/audit data with separate retention and long-term storage requirements.
- **Secret/key material:** not business data, yet lacking them can halt every system.

Data being "rebuildable" does not automatically mean it needs no protection. If reindexing tens of millions of records takes two days while search RTO is 30 minutes, you still need snapshots or a warm copy.

### 6.3. Data Lifecycle and Secondary Copies

Do not overlook:

- Prior backups and snapshots.
- Object versions in OSS.
- DB replicas, reporting databases, downstream event consumers.
- SLS logs containing payloads or PII.
- Staging/test datasets copied from production.
- Invoices/files transmitted to third parties.
- Artifact exports, data warehouses, and off-cloud backups.
- Audit records required to be retained by policy.

Protection scope must also align with **data deletion, retention, and data residency** requirements. Keeping copies forever "just to be safe" inflates costs and creates compliance risks.

## 7. Dependency Map: Recovering in the Right Order

### 7.1. Checkout System Example

~~~mermaid
flowchart LR
    USER["Customer"] --> DNS["DNS / ALB / TLS"]
    DNS --> APP["ACK: checkout-api"]
    APP --> DB[("RDS orders")]
    APP --> OBJ[("OSS invoices")]
    APP --> Q["Queue / event bus"]
    Q --> WORK["ACK worker"]
    APP --> IAM["RAM / STS / KMS / Secrets"]
    APP --> CONFIG["Helm / GitOps / service discovery"]
    APP --> OBS["SLS / ARMS / Prometheus"]
    CI["Git + ACR images"] --> APP
~~~

Restoring **RDS** is not enough if the application lacks signed images, cannot retrieve secrets, has connections blocked by security groups, or DNS/ALB still points to old addresses.

### 7.2. Commonly Forgotten Dependencies

1. **RAM / recovery permissions:** can the on-call engineer create instances, read backups, use keys, update DNS, and update ACK?
2. **KMS keys:** encrypted backups may be undecryptable if a key is disabled, misconfigured, or permissions are missing.
3. **Network:** VPC/vSwitch/CIDR, Security Groups, NAT, PrivateLink, ALB listeners, DNS, and TLS certificates.
4. **Artifacts:** ACR registry, container digests, Git source, toolchain, Helm charts, and GitOps repositories.
5. **Application config:** ConfigMaps, external config, migration scripts, feature flags, and integration endpoints.
6. **Linked data:** RDS order IDs, OSS invoice IDs, queue offsets, outbox records, and payment statuses.
7. **Operational observability:** alerts, logs, dashboards, and the ability to verify data/user flows after restore.
8. **People and communications:** runbooks, on-call access, fallback plans if the identity provider or ticketing system is down.

A dependency can be a **single point of recovery failure** even if it stores no end-user data directly.

### 7.3. Critical-Path Recovery

~~~mermaid
flowchart TD
    A["Confirm incident + choose recovery point"] --> B["Restore network, IAM, and KMS access"]
    B --> C["Restore RDS / OSS / queue state"]
    B --> D["Rebuild ACK/compute + pull artifacts"]
    C --> E["Reconcile data across systems"]
    D --> F["Start app / workers"]
    E --> F
    F --> G["Configure ALB/DNS / open traffic"]
    G --> H["Smoke tests + verify SLI/SLO"]
~~~

Steps C and D can run in parallel once dependencies are satisfied. You must measure the **longest path to functional readiness**, not just the restore time of a single DB.

## 8. Choosing Failure Domain Boundaries

### 8.1. Distinct Failure Scenarios

| Scenario | Failure Scope | Typically Suitable Recovery Approach |
|---|---|---|
| Accidental deletion of one order | Logical record | PITR, table restore, or business reconciliation |
| One Java Pod crashes | Single workload | ACK self-healing, no DB restore needed |
| One ECS disk fails | Disk/instance | Snapshot/Cloud Backup, replace disk or instance |
| Misconfigured Security Group | Network access | IaC/config rollback, no data restore |
| Loss of an AZ | Multiple components in same AZ | Multi-zone HA/failover if designed |
| Region outage | Entire region | Cross-region DR with data, compute, DNS, and permissions |
| Ransomware / compromised credentials | Multiple copies or control plane | Isolation, protected backups, key rotation, forensics |
| Operator deletes bucket | Object data/metadata | Versioning, backups, deletion safeguards |
| Release causes schema corruption | App + DB data | PITR/restore and schema compatibility reconciliation |
| External IdP/DNS outage | External dependency | Recovery access and fallback routing plan |

For an **AZ** fault domain, replicating services within the same AZ is insufficient. For **logic** errors, cross-region replication may propagate the error faster than operations can detect it. Scenarios must match recovery capabilities and protection mechanisms.

### 8.2. Choosing Targets by Scenario

A system might have:

- **5-minute** RTO for a single Pod failure via Kubernetes automatic restart.
- **30-minute** RTO for a single DB instance failure via HA/failover.
- **4-hour** RTO for a region loss when failing over to a cold/warm DR environment.
- **0–few minutes** RPO for primary DB failure depending on replication architecture.
- **15-minute** RPO for accidental deletion recovery using PITR.
- **24-hour** RPO for recomputable reports.

These thresholds are **illustrative only**. Do not put a single RPO/RTO on a chart without specifying the incident type being measured.

## 9. Model for Choosing Protection Levels from RPO and RTO

### 9.1. Recovery Capability Tiers

| Need | Reference Approach | Advantages | Trade-offs |
|---|---|---|---|
| Daily RPO, multi-hour RTO | Daily backups + restore runbook | Relatively low cost | Potential data loss and slow restore |
| Hourly RPO, few-hour RTO | More frequent backups, automated restore | Easier to manage | Higher backup/storage cost, still needs verification |
| Minute-level RPO, hour-level RTO | Full + continuous logs/PITR, IaC recovery | Recovers close to fault time | Requires log chain, data coordination, automation |
| Minute-level RPO, minute-level RTO | HA/replication + warm standby | Reduces service switchover time | Cost, complexity, risk of error propagation |
| Near-zero RPO, very short RTO | Synchronous/HA design and fault-tolerant business logic | High quality when feasible | Very expensive, increased complexity and latency trade-offs |

Do not deduce that "backing up every 15 minutes guarantees a 15-minute RPO": execution duration, failed backups, consistency, and schedule drift can make recovery points older. You must monitor the **age of the last restorable recovery point**.

### 9.2. The Budget Question

As RPO/RTO tighten, the system may require:

- More backups, storage, and retention.
- Continuous log backups/PITR.
- Multi-zone or cross-region replication.
- Pre-provisioned standby compute/DB.
- Network, NAT, ALB, DNS, certificates, and KMS keys ready in the DR site.
- Regular testing and drills.
- Capacity to process post-failover backlog.
- On-call staffing, automation, and multi-region monitoring.

Organizations should compare the **cost of protection measures** against the **expected loss from outage or data loss**. Do not choose RPO 0 just because it sounds "safest" when the business impact does not justify it; conversely, do not choose a 24-hour RPO for customer-committed financial transactions just to cut costs.

## 10. Mapping Alibaba Cloud Capabilities to Protection Requirements

### 10.1. ApsaraDB RDS: Backups and Point-in-Time Recovery

For RDS MySQL, data backups and log backups/PITR are critical mechanisms. With data backups alone, you can typically only restore to the time a backup was taken. To select a specific timestamp between full backups, log backups/PITR and a valid restoration time range are needed, depending on engine/edition/configuration. ([RDS backup](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4); [RDS PITR](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection))

Checks:

1. Correct RDS engine, edition, instance, region, and backup mode.
2. Sufficient **full backups and continuous log chain** when PITR is needed.
3. Configured recovery window is long enough for delayed detection scenarios.
4. Backup retention and log retention match recovery needs without expiring before faults are noticed.
5. Permissions to create restored instances, connect, and read KMS keys are verified.
6. Practice restoring to a **new instance or isolated environment** as supported; never overwrite source data.
7. Check whether database/table-level recovery is available for your edition/storage engine.
8. Have a procedure to compare data and cut the application over to the restored DB.

Alibaba Cloud documentation on **RDS MySQL full restore** specifies that the restore workflow creates a new instance without overwriting the source instance; database/table-level restore modes have different constraints. Cross-check documentation for your exact engine/edition before acting. ([RDS MySQL full restore](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance); [Database/table restore](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-individual-databases-and-tables-of-an-apsaradb-rds-for-mysql-instance))

**Important:** Log backups/PITR reduce recoverable data loss, but do not automatically ensure a short RTO. Provisioning the DB, applying logs, checking integrity, and switching connections can take considerable time.

### 10.2. ECS: Snapshots, Images, and Cloud Backup

Alibaba Cloud ECS supports cloud disk snapshots, images, Cloud Backup, and several replication/disaster recovery solutions. Snapshots restore data to an earlier state, but do not replace application quiescing or application-consistent backup methods while a DB is actively writing. ([ECS DR docs](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions))

**Cloud Backup ECS instance backup** uses the snapshot service to create recovery points, with restore/clone options; disk scope and consistency modes vary by configuration and disk type. **Local disks are excluded from this form of ECS instance backup**; if critical data resides on local disks, use another appropriate method. ([Cloud Backup ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances); [ECS backup vs snapshot](https://www.alibabacloud.com/help/en/cloud-backup/support/what-are-the-differences-between-ecs-instance-backup-and-the-snapshot-service))

Mandatory questions:

- Does critical data reside on system disk, data disk, local disk, or NAS?
- Does the backup policy cover disks attached later?
- Do disks need **group consistency** or application quiescing?
- Does a snapshot restore to the existing instance or must it clone a new instance?
- Must VPC/security group/IP/hostname/agents/configs be recreated?
- Could restore be blocked by KMS permissions or account policies?
- Are two overlapping snapshot policies configured simultaneously and conflicting?

Never use a disk snapshot to claim transactional DB consistency without verifying a backup mechanism suited to the database engine.

### 10.3. OSS: Versioning, Backup, and Cross-Region Replication

OSS **Versioning** preserves previous object versions when objects are overwritten/deleted, aiding recovery from operational errors. Old versions still incur storage costs and require suitable lifecycle policies. ([OSS Versioning docs](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/))

**Cross-region replication** asynchronously copies objects to a bucket in another region, helping mitigate regional outages. However, replication lag and whether deletes/overwrites are replicated depend on configuration. Do not treat CRR as a completely independent immutable backup. ([OSS CRR docs](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/))

Checklist:

- Which bucket holding real data is the **source of truth**?
- Was versioning enabled before accidental deletion occurred?
- Is retention for object versions long enough?
- Does a cross-region replica meet data residency requirements?
- Does RPO account for actual replication lag?
- Can copies be deleted/modified using the same compromised credentials?
- Is there a strategy protecting against ransomware, `DeleteObject` permissions, and bucket policy changes?
- When restoring an older object, does the application reference the right key, version, or metadata?

### 10.4. ACK: Stateless Workloads and Stateful Volumes

ACK can recreate Pods or scale replicas, but a **Kubernetes Deployment/ReplicaSet is not a data backup**. Separate:

- **Stateless:** Java containers, manifests, ConfigMaps, images, and deployment configs can be rebuilt from GitOps, ACR, and secret stores.
- **Stateful:** PersistentVolumes, PVCs, in-cluster databases, message state, or uploaded files on volumes need backup solutions matching the storage type/CSI.
- **Cluster control-plane settings:** RBAC, ServiceAccounts, NetworkPolicies, CRDs, webhooks, admission policies, resource quotas, and secrets.
- **External dependencies:** RDS, OSS, KMS, DNS, ALB, and event services are not included in a pure cluster backup.

When RTO is low, keep image digests, charts/manifests, credentials, and capacity ready in the recovery region/AZ; do not wait to download or rebuild everything from scratch during an incident.

### 10.5. Cloud Backup, NAS, and Self-Managed Databases

Cloud Backup offers multiple backup methods depending on workload: ECS instances, files, certain databases on ECS, and supported storage services. You must choose the right backup feature, agent type, region, billing, and restore destination for each data type. ([Cloud Backup ECS overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview))

If using NAS, do not assume ECS snapshots capture network filesystem contents; if running self-managed DBs on ECS, use database-aware backups rather than copying disk files while the DB is writing. ([Cloud Backup NAS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-nas-files-use-the-hbr-client-for-ecs-file-backup-to-back-up-smb-file-systems); [ECS file backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-files-from-ecs-instances))

## 11. Defining RPO/RTO for Multi-Source Systems

### 11.1. Consistency Issues Across RDS, OSS, and Event Bus

An order transaction may create:

1. `order` and `order_items` records in RDS.
2. An `OrderCreated` event in an outbox/queue.
3. An invoice file in OSS.
4. A confirmation email and payment status at an external partner.
5. A search index or analytics report.

If RDS is restored to 13:55, OSS still holds data up to 14:00, and the queue is restored to 13:50, the system may experience:

- An invoice existing without a corresponding order.
- A confirmed order whose email or event was never sent.
- Old events replayed, causing duplicate actions.
- Users having paid successfully while the application has no record.
- A search index containing data that no longer exists in the database.

**System RPO** must be evaluated according to the consistency of all components needed for the business journey to function, not by taking the smallest RPO of individual resources.

### 11.2. Techniques to Reduce Data Skew Risk

- **Transactional outbox:** persist business state and event intent in the same DB transaction, then publish replayable events.
- **Idempotency key:** handle repeated event/HTTP retries without creating duplicate transactions.
- **Reconciliation:** reconcile against payment providers, inventory, or authoritative records during recovery.
- **Immutable event ID / audit trail:** identify transactions already processed previously.
- **Application-level checkpoint:** record verified cutover checkpoints across multiple systems.
- **Read-only recovery mode:** temporarily reject new writes until data reaches a consistent state.
- **Controlled replay:** control ordering, dead-letter queues, and replay volume after recovery.

Do not enable every technique for every system; select based on BIA, transaction design, and reasonable complexity.

### 11.3. Defining "Transaction Loss" by Customer Experience

For payments, losing even one confirmed transaction may be unacceptable. RPO at the **confirmed business state** layer may therefore require reconciliation against an external ledger or durable log, even if the internal DB has an RPO of several minutes.

Explicitly state whether RPO applies to **committed transactions, acknowledged operations, event payloads, or issued files**. Writing simply "RPO = 5 minutes" for a DB may mislead other teams into assuming all payment states can tolerate 5 minutes of loss.

## 12. Estimating Backup Storage and Recovery Windows

### 12.1. Data Volume and Growth Rate

Suppose a system has:

| Data Type | Initial Size | Assumed Growth | Characteristics |
|---|---:|---:|---|
| RDS orders | 600 GB | 15 GB/day | Transactions, indexes, logs |
| OSS invoices | 3 TB | 20 GB/day | Many objects, long retention |
| Queue/outbox | 10 GB | Depends on backlog | Replayable/expirable |
| Search index | 400 GB | 5 GB/day | Reindexable |
| App/config | 2 GB | Low | Source + artifacts from registry |

These numbers are hypothetical. Capacity planning should account for:

- Full backup size, incremental blocks/logs.
- Data generated within the retention period.
- Compression/deduplication **if** supported by the feature.
- Object versions and cross-region copies.
- Temporary recovery instances, disks, network egress.
- Read/write bandwidth, IOPS, and provisioning time.
- Capacity needed for **parallel** restores rather than waiting resource by resource.

### 12.2. Approximate Storage Formula

For a full copy \(F\), daily change \(D\), and retention of \(n\) days:

\[
\mathrm{EstimatedBackupStorage}\approx F + nD
\]

This is only a rough **single full plus differential incremental** model. Actual storage depends on deduplication/compression, full backup schedule, snapshot semantics, metadata, log retention, and destination region.

Example with \(F=600\,\text{GB}\), \(D=15\,\text{GB/day}\), \(n=30\):

\[
600 + 30\times15 = 1050\,\text{GB}
\]

Do not use this result as an official quote for RDS or Cloud Backup; check billing models and actual metrics per region and feature.

### 12.3. Throughput and RTO

If restoring 600 GB over a path achieving **100 MB/s** effective throughput, data transfer alone may take roughly:

\[
600\times1000/100 = 6000\,\text{s} \approx 100\,\text{minutes}
\]

Even before provisioning, log replay, index restoration, and verification, this model already fails a 60-minute RTO. If storage/provider uses snapshot/clone/instant restore, actual times may differ sharply from a full-copy model; **you must measure on the real system**.

Lesson: RTO cannot be finalized as a wishful number; it must be proven via throughput, dependencies, and drill timings.

## 13. Backup Frequency, Retention, and Recovery Window

### 13.1. RPO Is Not Retention

- **15-minute RPO:** indicates at most 15 minutes of new data can be lost.
- **30-day retention:** indicates recovery points must remain available covering the past 30 days.
- **Backup frequency:** how often a new backup is created.
- **Recovery window:** the time span actually selectable for restore, typically depending on full backups + log chain + retention.

A service might back up every 5 minutes but retain only 24 hours. If corruption is detected after 7 days, you may have no clean point to restore. Conversely, retaining backups for 1 year while backing up only weekly provides long historical coverage with poor RPO.

### 13.2. Tiered Retention Policy

Illustrative example, requiring data owner/compliance approval:

| Tier | Hypothetical Retention | Purpose |
|---|---:|---|
| Short-term logs/PITR | 7–14 days | Point selection near incident |
| Operational backups | 30 days | Operational/app errors detected within the month |
| Long-term backups | 6–12 months | Reconciliation, audit, or business processes |
| Cross-region DR copies | Per region-failure scenario | Standby site recovery |
| OSS versioning | Per separate lifecycle | Overwrite/delete recovery |

These ranges are not default legal mandates. For personal data, deletion and retention policies must comply with applicable regulations, including across backup copies.

### 13.3. Backup Protection and Anti-Ransomware

Ransomware can delete or encrypt live data and then use the same credentials to delete backups. Therefore, when risk requires:

- Permissions to delete backups/vaults, change retention, and disable logs are separated from application operations permissions.
- Copies are stored in a separate account/region or trust boundary when supported by the architecture.
- Use encryption keys and immutable/WORM/retention lock mechanisms **where supported by the specific service**.
- Alert on failed backup jobs, retention changes, and anomalous RAM permission changes.
- Do not rely solely on synchronous replication because accidental deletions can propagate quickly to the destination.
- Maintain recovery documentation and break-glass access in case production IAM is compromised.

Never assume every Alibaba Cloud backup is immutable. Verify vault/bucket policies, lock durations, and which operations are actually denied.

## 14. Assigning Targets and Owners via a Matrix

### 14.1. Sample Recovery Objective Register

| Field | Checkout Example |
|---|---|
| Service / journey | checkout-api / create order |
| Business owner | Head of commerce |
| Technical owner | Checkout + Platform |
| Data owner | Order data steward |
| Tier | Critical |
| Failure scenario | Accidental deletion of orders table in RDS |
| RPO target | 5 minutes (hypothetical) |
| RTO target | 60 minutes (hypothetical) |
| Recovery unit | RDS orders DB + app + outbox |
| Dependencies | KMS, VPC, RAM, ACR image, queue, ALB |
| Primary region | Primary deployment region |
| Recovery location | DB restore to isolated environment or DR region |
| Method | Full backup + log/PITR + application reconciliation |
| Retention | Per approved policy |
| Success criteria | Order API works, data consistent, no duplicates |
| Test frequency | Quarterly and on major changes (example) |
| Last test | Timestamp and test report |
| Achieved RPO/RTO | Measured in drill, not configuration values |
| Open gaps | Restore time missed / event backlog loss |
| Approved by | Business + risk/data owner |

### 14.2. Which Owner Decides Targets?

- **Business owner** accepts impact, sets priorities, and approves budget.
- **Data owner/compliance** determines storage, deletion, locality, and data loss requirements.
- **Architecture/platform/DBA** assesses technical feasibility and implementation options.
- **SRE/on-call** builds automation, monitoring, and runbooks; runs game days.
- **Security** reviews backup protection, permissions, encryption, and risk acceptance.
- **Release manager** checks change risk and ensures DR documentation stays current.

Do not let a cloud administrator arbitrarily set RPO/RTO just because a service supports backups "every N hours." RPO/RTO derive from business needs first, and cloud services are chosen afterward—not the reverse.

## 15. Practical Assessment Steps on Alibaba Cloud

### 15.1. What to Collect

For each resource in scope, record:

1. Account alias/region/resource ID.
2. Service name/engine/edition and version.
3. Data location, storage type, backup scope.
4. Time of **last successful backup** and newest valid recovery point.
5. Backup schedule, retention, log backup, and PITR settings.
6. Region/AZ storing copies, and whether replication lag exists.
7. RAM/KMS permissions required to restore; key status.
8. Restore duration and data size measured from the latest trial.
9. Data reconciliation and application verification results.
10. Owner, open tickets, and next scheduled test date.

### 15.2. RDS MySQL Review Example

In the RDS console, select the target instance and inspect **Backup and Recovery** or the corresponding policy section for your console UI:

- Full/data backup is enabled and has successful runs.
- Log backups/PITR satisfy the recovery window.
- Selectable restoration time range and valid backup sets exist.
- Retention/log retention and ability to restore to a new instance.
- KMS encryption/credentials and network connectivity for the restored instance.
- Metrics, failure notifications, and required audit trails.

Exact features depend on engine/version/edition. For RDS MySQL, backup documentation notes that log backups/PITR require a valid continuous chain when restoring to a point between full backups. ([RDS MySQL full backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup))

### 15.3. ECS Review Example

Identify which disks require snapshots/backups, backup policies, and recovery points. For multi-disk instances, verify consistency requirements. If relying on Cloud Backup ECS instance backup, review restore/clone options and local disk exclusions. Do not assume cloud disk snapshots include files stored on mounted NAS. ([Cloud Backup ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances); [ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview))

### 15.4. OSS Review Example

Inspect bucket versioning, object retention/lifecycle, access control, CRR, lag monitoring, storage classes, and permissions to read older versions. Multi-AZ placement of a bucket is not sufficient evidence for cross-region DR requirements.

### 15.5. Calculating "Backup Freshness"

Measure continuously:

\[
\mathrm{RecoveryPointAge} =
T_{\mathrm{now}} - T_{\mathrm{latest\ usable\ recovery\ point}}
\]

If RPO is 15 minutes and the latest usable point is 25 minutes old, alert even if prior backup jobs succeeded. When telemetry is missing or backups are untested, status should be **UNKNOWN/NEEDS_REVIEW**, not PASS.

## 16. Recovery Strategy by Service Tier

### 16.1. Tier Critical: Orders/Payments

Typical requirements:

- Full + log/PITR for transactional data (if engine supports it).
- Multi-AZ HA/replication and a regional outage plan when BIA requires.
- Outbox/idempotency/reconciliation to prevent lost/duplicate events.
- Independently protected backups/KMS/credentials.
- Restore drills and cutover automation with business success criteria.
- Monitoring for replication lag, backup freshness, and failover readiness.

**Near-zero RPO** is not automatically achieved simply because a database runs Multi-AZ. You must verify write acknowledgment semantics, replication mode, failover behavior, and downstream state.

### 16.2. Tier High: Invoices, Identity

- OSS versioning and deletion protection where appropriate.
- Recovery of object versions, bucket policies, and access controls.
- Cross-region copies if regional failure domain is required.
- Reconstruction of IdP/config/secrets and permissions in the recovery environment.
- Negative access tests after restore: must not expose another user's invoices.

### 16.3. Tier Medium/Low: Cache, Reports, Search

- Distinguish authoritative data from computed outputs.
- Verify whether reindex/rebuild duration is less than RTO.
- If rebuild takes too long, use snapshots or warm caches.
- Maintain a minimal service mode when needed (e.g., read-only catalog).
- Optimize backup cost instead of copying the same derived dataset repeatedly.

## 17. Designing Drills to Prove RPO/RTO

### 17.1. Structure of a Recovery Drill

A valid game day includes:

1. **Scope:** one service/DB or a full user journey.
2. **Scenario:** accidental deletion, data corruption, AZ outage, region loss, revoked credentials, etc.
3. **Start time:** defined anchor for measuring RTO.
4. **Recovery point target:** target data point per RPO.
5. **Isolation:** lab/staging environment or separate restored instance with test data.
6. **Execution:** on-call follows the runbook without the runbook author standing by.
7. **Validation:** data consistency, authentication, API, queue, monitoring.
8. **Measurement:** achieved RPO, actual RTO, and critical-path subtasks.
9. **Evidence:** job IDs, UTC timestamps, redacted logs, test outputs.
10. **Follow-up:** findings, owners, remediation deadlines, retest, and runbook updates.

### 17.2. Example Drill Timeline

~~~text
Scenario: orders table logically deleted in lab DB

14:00  Incident starts, mark T0
14:04  Alert fires and incident declared
14:10  Select recovery point 13:58
14:15  Create recovery instance
14:34  DB and transaction logs finish applying
14:40  Verify consistency with outbox and payments
14:48  Point checkout-api config to restored DB
14:55  HTTP smoke tests + business order tests PASS

Achieved data loss window = 14:00 - 13:58 = 2 minutes
Actual RTO = 14:55 - 14:00 = 55 minutes
~~~

If targets are 5-minute RPO and 60-minute RTO, this lab scenario meets the measurements, **only within the rehearsed scope**. Restoring a single lab DB does not prove readiness for a full region loss.

### 17.3. Recovery Success Criteria

Do not check only "instance status Running." For checkout:

- System accepts valid requests via ALB/TLS/Ingress.
- Auth/tokens and user permissions work properly.
- New orders are created without duplicates and persisted durably.
- Orders prior to the target data point exist and reconcile cleanly.
- No invoices belonging to other users are exposed after restore.
- Queue/outbox can be replayed safely; workers do not duplicate payments.
- Latency/availability meet criteria accepted by the business owner.
- Logs, tracing, and alerts operate in the restored environment.
- No stray connections write to the old instance when isolation is required.

## 18. Recovery Runbook with Critical Decisions

### 18.1. Sample Runbook Skeleton

~~~yaml
recoveryPlan:
  service: checkout-api
  scenario: rds-logical-corruption
  tier: critical
  owner: checkout-platform
  dataOwner: order-data-owner
  rpoTarget: 5m
  rtoTarget: 60m
  scope:
    - orders-rds
    - checkout-api
    - outbox-events
    - invoice-object-references
  prerequisites:
    - readonly-incident-evidence
    - authorized-restore-role
    - kms-key-access
    - healthy-target-vpc
    - approved-recovery-point
  steps:
    - isolate-writes
    - select-verified-recovery-point
    - restore-to-isolated-rds
    - validate-data-and-outbox
    - update-app-config-through-approved-process
    - restore-app-readiness
    - switch-traffic
    - run-business-smoke-tests
    - monitor-slo
  rollback:
    - stop-new-writes
    - revert-routing-if-safe
    - investigate-failure
  evidence:
    - recovery-job-ids
    - timestamps-utc
    - consistency-test-results
    - approval
~~~

This is an **illustrative document**, not directly executable automation. A real runbook needs account/region-appropriate commands, specific IAM roles, pre-checks before impactful steps, and a controlled rollback plan.

### 18.2. Non-Negotiable Decision Points

- **Must writes be stopped?** Letting customers continue writing to a broken DB, or simultaneously to two DBs after failover, can cause split-brain.
- **Which recovery point to pick?** If data was corrupted at 13:59, choosing 13:59 may still contain corruption; identify a verified clean point with evidence.
- **Restore in the same region or another region?** On region loss, same-region restore is insufficient.
- **Who can change DNS/ALB routing?** Break-glass authority must be ready and auditable.
- **Is the app compatible with the schema at the recovery point?** Newer images may expect columns absent in older backups.
- **Will events be replayed?** Use idempotency, reconciliation, and check the DLQ.
- **When to open traffic?** Only after smoke tests and verification of data, permissions, and monitoring.

### 18.3. Deployment Rollback vs. Data Restore

Reverting a Docker image or GitOps commit only rolls back **code/config**. It does not automatically revert:

- Applied RDS schema migrations.
- Deleted or miswritten data.
- Overwritten objects in OSS.
- Consumed queues or events already emitted to partners.
- Rotated or disabled KMS keys.

Each layer has its own lifecycle, so backup/restore scope must include changes that cannot be undone merely by rolling back an image.

## 19. Monitoring and DR Effectiveness Evidence

### 19.1. Metrics to Track

| Signal | Meaning | Expectation |
|---|---|---|
| Latest usable recovery point age | Age of restorable data | Less than allowed RPO with buffer |
| Backup job status/duration | Backup success, runtime trend | Alert on failure or slowdown |
| PITR/log chain health | Full/log completeness for point selection | No gaps breaking PITR capability |
| Replication lag | Copy delay | Measured with thresholds per RPO |
| Restore test duration | Measured recovery time in drills | Less than RTO with margin |
| Restore integrity tests | Whether copies are usable | PASS against business invariants |
| Storage/retention capacity | Approaching quota or pruned backups | Forecast and alerts |
| KMS/IAM access check | Decrypt and restore permissions | Usable in emergencies |
| Recovery readiness | DNS, ALB, standby compute, images, config | Ready for cutover |
| Data reconciliation exceptions | Missing/duplicate events | Remediation workflow exists |

If there is no traffic or no backup metric data, do not display "100% healthy" by defaulting to 0 errors. Mark **NO DATA/UNKNOWN** and inspect the telemetry pipeline.

### 19.2. Evidence to Retain

- Backup policies and backup job/recovery point IDs.
- Retention/log PITR settings, region/account, encrypted key references.
- Restore job start/end timestamps.
- Data verification test outputs scrubbed of personal data.
- Alert/incident timelines and approval actions.
- Architecture diagrams and recovery runbook revisions.
- Achieved RPO/RTO for each trial versus targets.
- Open findings with owners and deadlines.

Do not store plaintext DB passwords, RAM AccessKeys, private keys, or real customer data in DR reports. Evidence repositories must have appropriate read/write permissions and retention.

## 20. Tough Risks and Trade-offs

### 20.1. Recent Backup That Is Already Corrupted

A completed backup may still contain previously corrupted data. You need **restore tests and integrity checks**, not just backup job status checks.

### 20.2. Replication Propagating Accidental Deletions

A mistaken delete replicated to a standby causes both primary and standby to lose the data. Historical backups and point-in-time recovery are required.

### 20.3. Backup Retention Too Short

Data may be silently corrupted several days before anyone notices; all retained recovery points already contain the corruption. Size the recovery window around **fault detection latency**, not just short-term RPO.

### 20.4. Unavailable KMS Keys

Encrypted backups exist, but decrypt permissions were revoked or the key is unavailable at the recovery site. Recoverability also depends on key lifecycle, KMS permissions, and data residency.

### 20.5. Cross-Region Data Inconsistency

Region B lags behind; the API opens for writes before reconciliation completes, causing duplicate or lost orders. Cutover strategy, a read-only phase, and idempotency are needed.

### 20.6. Runbook Understood Only by Its Author

If on-call cannot execute the procedure when the author is away, it is unreliable. Independent game days and clear step-by-step documentation are essential.

### 20.7. Too Many Copies Increasing Cost and Exposure

Keeping every snapshot/object version indefinitely raises costs and expands the data footprint. Choose retention based on BIA, compliance, deletion rights, audit needs, and budget.

### 20.8. Over-Reliance on Provider SLAs

A single component's SLA does not equal the RTO of a multi-tier application. Losing DNS, IAM, networking, or secrets can keep the whole system down even when the database is healthy.

## 21. Workflow for Defining RPO, RTO, and Scope in a New Project

A practical workflow:

1. **Inventory user journeys** and business owners.
2. **Conduct BIA across outage durations** (minutes, hours, days) to determine tolerance.
3. **Classify data**: source of truth, derived, transient, compliance, secret/key.
4. **Identify failure scenarios**: component, AZ, region, logic corruption, ransomware.
5. **Draw a dependency map** including cloud resources, IAM/KMS/DNS, code/config, queues, and external providers.
6. **Propose RPO/RTO per journey and scenario**, with business acceptance criteria.
7. **Assess feasibility**: backup frequency, PITR, HA, CRR, warm standby, throughput, and IAM.
8. **Estimate costs** and trade-offs across tiers, capacity, and retention.
9. **Define runbooks/backup policies** and monitoring for recovery point freshness.
10. **Run restore drills** in an isolated environment and measure achieved RPO/RTO.
11. **Record gaps**, approve residual risks, and assign remediation.
12. **Re-evaluate** when data grows, architecture changes, regions are added, or regulations shift.

~~~mermaid
flowchart TD
    A["BIA: journeys & impact"] --> B["Set RPO/RTO per scenario"]
    B --> C["Inventory & dependency map"]
    C --> D["Backup / PITR / HA / DR design"]
    D --> E["Cost / security / data consistency review"]
    E --> F["Create runbook + controls"]
    F --> G["Restore drill & measure actuals"]
    G --> H{"Targets met?"}
    H -- "No" --> I["Finding / redesign / retest"]
    I --> D
    H -- "Yes" --> J["Approve & monitor continuously"]
~~~

## 22. Hands-on Exercise: Designing Data Protection for Checkout on Alibaba Cloud

**Lab context:** Spring Boot `checkout-api` running on ACK, orders in RDS MySQL, invoices in OSS, events via queue, and images in ACR. Learners have an authorized lab account and must **not** use real data or disrupt production.

### Exercise A — Establishing Business Impact Analysis

Assumptions:

- 100 order creations occur per minute.
- The business will not tolerate losing more than 5 minutes of confirmed orders.
- Checkout must recover within 60 minutes.
- The catalog can go un-updated for 24 hours.
- Issued invoices cannot be lost without a re-issuance process.

Assign a Tier to each journey, specify RPO/RTO and decision-makers, and distinguish lost requests from actual lost business transactions.

### Exercise B — Inventory and Dependency Map

Build a table with at least 10 items:

~~~text
1. RDS orders DB
2. RDS transaction logs/PITR
3. OSS invoice bucket + object versions
4. ACK checkout-api Deployment/config
5. ACK worker Deployment/config
6. ACR image digest + GitOps manifests
7. RAM role/workload identity
8. KMS key/secret access
9. ALB/DNS/TLS routing
10. Queue/outbox and DLQ
11. SLS/monitoring
12. Backup policies and restore permissions
~~~

For each item: classify the data, owner, storage location, backup or rebuild method, restore time, and dependency level.

### Exercise C — Calculating RPO/RTO

Assumptions:

~~~text
Incident begins: 14:00
Target RPO: 5 minutes
Target RTO: 60 minutes
Latest valid recovery point: 13:57
Service passes end-to-end checkout test: 14:52

Achieved RPO: 3 minutes
Actual RTO: 52 minutes
Result: both target values met, for this scenario only
~~~

Then change the recovery point to 13:48 and test completion to 15:10. Recalculate and state the two violations.

**Answer:** achieved RPO = 12 minutes and actual RTO = 70 minutes; both targets are missed.

### Exercise D — Selecting Strategies by Data Type

| Asset | Proposed Approach to Evaluate |
|---|---|
| Orders RDS | Data backup + log backup/PITR, restore test |
| OSS invoices | Versioning + retention, backup/CRR when BIA requires |
| ACK application | GitOps manifests + ACR digest + cluster bootstrap |
| Queue/outbox | Persistent events, replay/idempotency, and DLQ control |
| Search index | Rebuild from DB, measure time; snapshot if exceeding RTO |
| Secrets | KMS/Secrets Manager, break-glass access, and rotation |
| Self-managed ECS | Snapshot/Cloud Backup for disks/files/databases needing protection |

Explain each choice in terms of RPO/RTO, logic corruption risk, and cost.

### Exercise E — Designing a Drill

1. Create **synthetic** order and invoice data.
2. Record a business checkpoint at T0 and the state of RDS/OSS/event bus.
3. Simulate accidental deletion in the **lab environment** without touching production.
4. Choose a valid PITR timestamp and restore the DB to an isolated instance.
5. Reconcile orders/items/outbox and invoices by test IDs.
6. Start the lab application pointing to the restored DB.
7. Run smoke tests, negative access tests, and duplicate-event checks.
8. Record start/end timestamps, recovery point, and achieved RPO/RTO.
9. Clean up lab resources within authorized permissions and confirm no unintended costs remain.

### Exercise F — Report Template

~~~yaml
drillId: DRILL-CHECKOUT-EXAMPLE
environment: lab
scenario: accidental-rds-table-deletion
target:
  rpoMinutes: 5
  rtoMinutes: 60
measurement:
  incidentUtc: "2026-11-29T07:00:00Z"
  recoveredPointUtc: "2026-11-29T06:57:00Z"
  serviceHealthyUtc: "2026-11-29T07:52:00Z"
  achievedRpoMinutes: 3
  actualRtoMinutes: 52
validation:
  ordersIntegrity: PASS
  outboxReconciliation: PASS
  invoiceReferences: PASS
  checkoutApiSmokeTest: PASS
result: PASS
owner: checkout-platform
notes: "Illustrative values only; not an actual cloud drill"
~~~

### Acceptance Criteria

- BIA is organized by user journey, not just a resource list.
- RPO and RTO are defined with explicit timestamps and measurement scope.
- Inventory covers RDS/OSS, ACK, credentials, network, queues, backups, and external dependencies.
- Clear distinction among backup, HA, replication, and PITR.
- Includes a dependency graph and critical-path recovery.
- Policies match data sources and cost constraints.
- Includes post-restore consistency checks, not just instance Running state.
- Report captures target vs. achieved, owner, gaps, and follow-up actions.
- Zero destructive actions on production data or exposure of secrets.

## 23. Self-Check Questions

1. How do RPO and RTO differ?
2. Incident at 14:00, restore point at 13:40. What is the achieved RPO?
3. DB restore completes in 20 minutes, but checkout works again after 90 minutes. Which timestamp determines RTO?
4. Does backing up every 15 minutes guarantee a 15-minute RPO? Why or why not?
5. Does a 5-minute RPO mean restore must finish within 5 minutes?
6. Can a synchronous replica replace historical backups when data is accidentally deleted?
7. Why must replication lag be measured for asynchronous OSS CRR?
8. OSS Versioning helps recover deletes/overwrites, but what cost impact can it introduce?
9. Do ECS instance snapshots automatically back up data on local disks or mounted NAS?
10. Why do RDS full backups without log backups fail to support PITR between full backup points?
11. If RDS and the queue are restored to different timestamps, what consistency risks arise?
12. When should you snapshot a search index rather than only reindexing from the source?
13. Why must encrypted backups be paired with a recovery plan for KMS keys and decrypt permissions?
14. Do a 30-day retention and a 30-minute RPO mean the same thing?
15. What does backup status `SUCCESS` prove, and what does it fail to prove?
16. What must be verified for a full region loss compared to losing a single ECS instance?
17. Why can retaining old image digests in ACR affect RTO?
18. Who approves RPO/RTO: the Terraform author or the business/data owner?
19. Why does a lab drill only prove the scenarios actually tested?
20. How do you monitor backup freshness and distinguish `NO DATA` from `PASS`?

## 24. Conclusion and Checklist

Before finalizing a backup/recovery strategy for an Alibaba Cloud system, be able to answer:

| Question | Required State |
|---|---|
| Which user journeys need recovery? | BIA and tiers with owners |
| Maximum data loss per journey? | Specific, approved RPO |
| Maximum acceptable outage? | RTO per scenario and success criteria |
| Which data is the source of truth? | Classified inventory |
| Are infra, permissions, keys, DNS, images, and queues in scope? | Complete dependency map |
| Does the newest valid recovery point meet RPO? | Freshness/PITR or lag metrics |
| Do restore + validation + cutover meet RTO? | Drill report and critical-path timing |
| Is data consistent across RDS/OSS/queues? | Reconciliation strategy |
| Are backups protected against human error/ransomware? | Permissions, retention, immutable controls where supported |
| Are costs and protection ownership approved? | Owner, budget, policy |
| Is there a plan to retest when the system changes? | Runbook revisions and drill schedule |

**Most important principle:** RPO and RTO are **business-impact target commitments**, not a checkbox for "backup enabled." Protection scope must include both data and every dependency enabling users to complete their tasks; only after measured, verified restore drills can you evaluate whether targets are met.

## References

- [Alibaba Cloud ECS — Backup and disaster recovery solutions](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions): snapshots, images, Cloud Backup, and DR solutions for ECS.
- [Alibaba Cloud Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): backup policies, disk scope, consistency, and local disk limitations.
- [Alibaba Cloud Cloud Backup — ECS instance backup vs snapshot service](https://www.alibabacloud.com/help/en/cloud-backup/support/what-are-the-differences-between-ecs-instance-backup-and-the-snapshot-service): distinguishing the two ECS protection approaches.
- [Alibaba Cloud Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview): file, instance, and database backup.
- [Alibaba Cloud RDS — Backup and restoration overview](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4): data backups, log backups, and restoration.
- [Alibaba Cloud RDS MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance): restoring to a new instance and PITR conditions.
- [Alibaba Cloud RDS MySQL — Configure PITR](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection): log backups and recovery time window.
- [Alibaba Cloud OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/): recovering object versions after delete/overwrite.
- [Alibaba Cloud OSS — Cross-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/): asynchronous replication, lag, and impact of delete operations.
- [Alibaba Cloud ACK Documentation](https://www.alibabacloud.com/help/en/ack/): managing Kubernetes, storage, networking, and workloads.
- [Alibaba Cloud KMS Documentation](https://www.alibabacloud.com/help/en/kms/): key permissions, encryption, and secret management.
- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): logs for incident investigation and reconciliation.
