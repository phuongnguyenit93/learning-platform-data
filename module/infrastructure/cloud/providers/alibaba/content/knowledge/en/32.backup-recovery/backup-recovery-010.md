# Managing Retention, Backup Costs, and Recovery Evidence

> **Chapter:** Backup and Recovery  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Operating applications on Alibaba Cloud using accounts/RAM, VPC, ECS, OSS, ApsaraDB RDS, containers, and integrated services; designing secure, scalable, observable, cost-controlled, and recoverable infrastructure.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish **backup schedules**, **retention**, **recovery points**, **immutable backups**, **archive tiers**, and **usable recovery points**.
2. Define **RPO, RTO**, recovery priorities, and retention obligations for each data category.
3. Design daily/weekly/monthly retention tiers ensuring needed recovery points exist without unbounded accumulation.
4. Explain billing mechanics for **Cloud Backup vaults**, **ECS snapshots**, **RDS backups**, **OSS versioning/lifecycle**, and **cross-region copies**.
5. Configure backup job monitoring, evaluate `Completed` vs. `Partially Completed` statuses, and alert when valid copies are missing.
6. Build safe **restore drills** verifying data content, access permissions, consistency, and recovery duration.
7. Gather **recovery evidence** for operations, audits, and runbook improvement without exposing customer data.
8. Audit lingering backups after deleting or releasing resources to eliminate hidden charges and recovery blind spots.

**Running scenario:** A Spring Boot e-commerce platform runs on ECS/ACK behind an ALB; orders reside in ApsaraDB RDS MySQL, attachments in OSS, operational docs on NAS, and logs in SLS. A bad deployment or human error could wipe orders, delivery photos, and configs. The team needs to know **how long to keep backups**, **where billing charges originate**, and **what evidence proves checkout still recovers**.

## 2. Terms You Must Understand Before Choosing Retention

| Concept | Practical Question | Example |
| --- | --- | --- |
| **Backup job** | Did the task run and finish? | Backup at 01:00, status `Completed` |
| **Recovery point** | Which point in time can data recover to? | Point from 01:00 on Nov 29 |
| **Retention period** | How long is a recovery point or backup set kept? | 30 days, measured from backup completion per policy |
| **Backup frequency** | How often are new copies created? | Every 24 hours |
| **RPO** | Maximum tolerable data loss measured in time? | 15 minutes of transactions |
| **RTO** | Maximum tolerable service outage duration? | 60 minutes |
| **Restore drill** | Have we tested restoring and verifying the app? | Restore RDS to test instance, run smoke tests |
| **Archive** | Which backups move to cheaper, slower-to-restore storage? | 90-day copies not needed for urgent restores |
| **Immutable backup** | Are copies locked against early edits/deletion? | Backup Lock or OSS WORM where supported |
| **Recovery evidence** | Can we prove recovery meets RPO/RTO? | Job IDs, timestamps, test results, approvers |

**Retention is not RPO.** Retaining **weekly** backups for 365 days can still lose nearly a full week of data if an outage hits right before the next run.

**Backup job `Completed` is not restore test `PASS`.** A job may faithfully back up corrupted data, omit configs, preserve latent corruption, fail decryption due to missing keys, or lack enough time to rebuild the app.

### 2.1. Example Pairing RPO, RTO, and Retention

| Data | Hypothetical RPO | Hypothetical RTO | Suggested Design Retention |
| --- | --- | --- | --- |
| RDS orders | 15 minutes | 60 minutes | Short-term PITR if supported; daily and long-term backups per obligations |
| Customer uploads in OSS | 24 hours or tighter per need | 4 hours | Versioning + scheduled backup, retained per policy |
| Deployment configs | Latest commit | 30 minutes | Git + repo/config backups, secret references |
| Internal NAS documents | 24 hours | 1 day | Daily backups and monthly points |
| Audit logs | Per audit regulations | Per investigation requirements | Separate retention in SLS/OSS with tamper/delete protection |

All timeframes are **illustrative requirements**. Feasibility must be verified against products, editions, regions, backup/restore throughput, data size, and on-call capacity.

## 3. Backup vs. HA, Replication, and Archive

~~~mermaid
flowchart LR
    A["Shop app"] --> DB["RDS primary"]
    A --> OSS["Source OSS"]
    DB --> HA["HA replica / failover"]
    DB --> B1["Backup + logs/PITR"]
    OSS --> V["Versioning"]
    OSS --> B2["Cloud Backup vault"]
    B1 --> T["Restore drill in isolated environment"]
    B2 --> T
    V -. "Restore single version" .-> T
    HA -. "Availability, not accidental-delete history" .-> DB
~~~

- **HA / Multi-AZ** keeps serving through node or AZ outages; accidental deletes or faulty SQL hit both primary and replica.
- **Replication** copies mutations, including deletions or corruption. Replication alone does not replace historical backups.
- **Backups** store one or more recovery points to restore data to an earlier state.
- **Archive** optimizes long-term cold storage at the trade-off of rehydration latency/jobs and retrieval fees.
- **Versioning** retains older object versions to recover accidental deletes/overwrites; it does not automatically protect against account-wide compromise or region failures.

Well-rounded designs combine **HA to cut downtime**, **backups/PITR to rewind data**, and **independent/immutable copies against broad outages or attacks**.

## 4. Complete Inventory of Backup Sources

Before tuning retention, build a **backup inventory**. Go beyond listing job names; map original sources to where copies actually live.

| Field | What to Record? |
| --- | --- |
| Source ID | RDS instance, ECS disk, OSS bucket, NAS file system, Tablestore table |
| Owner | Data steward and on-call owner |
| Criticality | Confidentiality/integrity/availability classification |
| Source region | Region, AZ, account, VPC |
| Backup mechanism | RDS backup/PITR, ECS snapshot, Cloud Backup, OSS versioning, etc. |
| Backup location | Vault/instance/region, replication destination |
| Schedule | Run times, frequency, timezone |
| Retention | Day counts or daily/weekly/monthly rules, exceptions |
| Recovery objective | RPO/RTO, service recovery order |
| Restore destination | Isolated environment, planned resources and quotas |
| Encryption | KMS keys/permissions, encryption status |
| Last valid point | Latest completed and accessible recovery point |
| Last successful drill | Timestamp, job ID, test outcome, measured RPO/RTO |
| Cost center | Tags, resource group, billing owner |
| Legal hold / immutable | Blocked from early deletion? Who approves? |

**Sample inventory** maintained by operations:

~~~yaml
# Internal inventory record — NOT an Alibaba Cloud API config.
dataset: "shop-orders-prod"
owner: "commerce-platform"
source:
  service: "ApsaraDB RDS for MySQL"
  region: "<approved-region>"
  instance_id: "<rds-instance-id>"
policy:
  backup: "full + log backup/PITR if supported"
  desired_rpo: "15m"
  desired_rto: "60m"
  retention: "30-day operational + monthly archive where approved"
recovery:
  destination: "isolated recovery VPC"
  last_drill_id: "<restore-drill-id>"
security:
  encrypted: true
  key_owner: "security-platform"
  restore_role: "restricted-recovery-role"
cost:
  owner: "commerce"
  budget_reference: "<budget-id>"
~~~

### 4.1. Commonly Forgotten Copies

- **Manual** ECS snapshots surviving after instances/disks are deleted.
- RDS backups for **released instances** continuing to accrue storage charges.
- Backup vaults with **paused schedules** whose existing backup points still consume storage.
- OSS **previous versions**, delete markers, replication targets, and archive copies.
- Snapshots backing ECS custom images or launch templates that remain dependencies.
- File exports, downloads, test copies of production data, and temporary drill folders needing retention and safe disposal.

## 5. Designing Retention Policies Around Risk and Obligations

Do not pick 365 days merely because it "sounds safe." Ask in order:

1. **Operational recovery:** how many days back must we rewind after late fault detection?
2. **Data loss protection:** max tolerable minutes/hours lost; need log backups/PITR or daily backups?
3. **Security incidents:** need clean versions predating stealthy intrusions discovered late?
4. **Legal/contractual:** minimum statutory holds, legal holds, or mandatory deletion once purpose ends?
5. **Cost/availability:** which data needs instant restore vs. tolerating archive latency?
6. **Dependencies:** do app backups align consistently with RDS, OSS, secrets, DNS, networking, IAM, and schemas?

**Retention is a decision for data owners and compliance officers**, not merely an engineer typing numbers into a console.

### 5.1. GFS (Grandfather–Father–Son) as a Learning Model

GFS organizes tiered recovery points with distinct lifespans:

| Tier | Example Frequency | Example Retention | Purpose |
| --- | --- | --- | --- |
| **Son / Daily** | Daily | 14–30 days | Recover recent accidental deletes or bad deploys |
| **Father / Weekly** | Weekly representative point | 8–12 weeks | Incidents discovered weeks later |
| **Grandfather / Monthly** | Monthly representative point | 12 months | Historical milestones/audits or longer investigations |
| **Special / Annual** | Annual point if mandated | Per policy | Long-term record keeping |

This table is an **architectural pattern**, not mandatory retention or identical features across all services. Different backup types use distinct schedules, special retention rules, or approved exports.

**Never add mechanically "30 + 12×7 + 12×30" to predict exact physical copies.** Full/incremental chains share blocks via deduplication, and weekly/monthly rules often tag a shared recovery point. Check actual counts and sizes in the console.

### 5.2. Sample Policy Matrix

| Data Group | Short-Term Retention | Long-Term | Deletion Prerequisites |
| --- | --- | --- | --- |
| RDS orders | RDS backup + logs/PITR per capability | Longer copies if required | Obligations ended, drill passed, approved |
| Active NAS files | Daily Cloud Backup | Selective monthly points | No dependent jobs/legal holds |
| ECS system/data disks | Pre-change + scheduled snapshots | Tested golden images/snapshots as needed | No dependent instances/Auto Scaling/DR |
| OSS customer photos | Versioning + suitable backup | Archive if cold & eligible | Checked previous versions/replicas/holds |
| SLS logs | Retention per investigation/security | Approved exports if needed | Per policy and data owner |

Retaining data "forever" is not a safe default: it raises costs, expands exposure, and complicates lawful erasure. Conversely, pruning too early wipes clean recovery points before testing occurs.

## 6. Cloud Backup: Policy Center, Vaults, and Lifecycle

Alibaba Cloud **Cloud Backup** manages backups across ECS files, NAS, OSS, Tablestore, ECS instances, and more. Supported sources, regional availability, and capabilities vary by **data source/region/policy type**.

Per `Cloud Backup → Backup → Policy Center` documentation, a policy typically defines:

- **Execution Plan:** start time, frequency, and run schedule.
- **Lifecycle / Retention Period:** duration recovery points stay stored, usually counted from backup completion.
- **Special Retention:** keeps weekly/monthly/annual points longer where policy supports it.
- **Automatic Archive:** transitions backups to archive tier after N days.
- **Backup Vault / Encryption:** destination repository, vault type, encryption method.
- **Replication Policy:** whether to replicate across regions.
- **Data Security:** Backup Lock/Immutable Backup and backup-point inspection options where applicable.
- **Resource association:** binds policies to scoped sources or tags.

**Check availability per source:** permanent retention, archiving, special retention, and replication vary across backup types. Notably, Policy Center documentation states **ECS instance backup cannot be configured for permanent retention**.

### 6.1. Example 210-Day Policy

An architectural template for an archive-eligible source:

~~~text
Daily backup
  │
  ├─ Days 0–29: kept in Standard tier for fast restore
  │
  ├─ After Day 30: eligible points transition to Archive tier
  │
  └─ Day 210: total retention expires
      (180 days stored in Archive tier)
~~~

Cloud Backup docs require **at least 60 days in the Archive tier**; therefore **total retention ≥ days-before-archive + 60 days** when enabled. If checkout must recover in 30 minutes, be careful transitioning the **newest recovery point** to Archive: rehydration latency can blow RTO.

**An archived copy is not immediately restorable.** Set two separate targets: long-term historical copies and hot/Standard copies for rapid incident response.

### 6.2. Keep At Least One Backup and Limitations

Cloud Backup docs mention **Keep At Least One Backup Version** on many policies to prevent zero-backup states when older points expire. Still, never rely on this toggle alone for RPO: the sole remaining point could be stale, incomplete, or unrestorable.

Monitor at least:

- **Age of the newest valid backup point**.
- **Count of backup points within RPO/retention**.
- **Status of recent scheduled runs**.
- **Restore drill outcomes** and recurring errors.

### 6.3. Backup Lock / Immutable Backup

Cloud Backup supports **Backup Lock/Immutable Backup** depending on source/policy/vault type. In immutable vaults, locked points cannot be deleted early per enabled settings. Some modes **cannot be disabled once turned on**. Docs also note **ECS instance backup points only lock from cycles run after enabling**—never retroactively locking older points.

Before enabling:

1. Verify exact **targets, regions, sources, permissions, and duration**.
2. Confirm data has no conflicting early-erasure mandates.
3. Set appropriate retention; **never experiment in production** without understanding immutability and billing lock-in.
4. Obtain owner sign-off and save config evidence.
5. Test restoring a locked backup point in an isolated environment without altering or deleting the source.

**Immutability protects against deletion/tampering—it does not guarantee the backup was corruption-free when taken.** Post-restore content validation remains mandatory.

## 7. ECS: Snapshot Retention and Cost Caveats

ECS cloud disk snapshots restore disk contents to a chosen timestamp. Alibaba Cloud docs explicitly note **ECS does not automatically back up cloud disks merely because an instance is running**; snapshots must be scheduled or managed via a backup service.

### 7.1. Automatic Snapshot Policy

In **ECS Console → Storage & Snapshots → Automatic Snapshot Policies** (menu paths may vary by UI):

1. Select **region** and exact disks or disk/instance groups.
2. Create a policy specifying time/frequency, retention, and cross-region options if needed.
3. Bind the policy to disks or supported tag associations.
4. Monitor actual snapshot creation schedules, completion statuses, and newest recovery points.
5. Inspect charges under **Snapshots → Snapshot Size** or Billing to see real footprint.
6. Verify the effect of **Delete Automatic Snapshots While Releasing Disk**.

**Important note:** Per September–October 2026 ECS docs, editing a policy's retention applies to **snapshots created afterward**; existing snapshots retain their previous expiry. Do not expect storage bills to drop immediately after changing a policy from 30 days to 7 days.

### 7.2. Snapshots Are Not Always Application-Consistent

Default cloud disk snapshots reflect writes flushed to disk (**crash-consistent**), without guaranteeing in-memory transaction state or multi-disk/DB business alignment.

For RDS or transactional workloads:

- Use **product-supported database backups** instead of OS disk snapshots alone.
- For self-managed DBs on ECS: verify quiesce/flush methods, consistent snapshot groups, backup agents, and DB logs where suitable.
- Perform test restores and run integrity/transaction checks post-rebuild.
- Never alter production data to "test restore" when you can restore to new resources.

### 7.3. Snapshot Pricing Factors

ECS snapshot charges depend on **actual stored snapshot size**, **Standard/Archive tier**, **retention duration**, **region**, and cross-region copy options; subsequent snapshots leverage unchanged block sharing rather than storing full standalone copies.

Watch out for:

- Creating a policy incurs no fee itself, yet generated snapshots **incur storage charges**.
- Copying snapshots across regions adds **transfer and destination storage fees**.
- Archive snapshots carry minimum retention and **early deletion fees** if purged early; 2026 ECS docs specify a 60-day minimum for Archive tier.
- Certain packages/SCUs may offset **Standard snapshot storage** within allowances, without automatically covering replication traffic.
- Manual snapshots can persist after disk deletion; automatic snapshots depend on the delete-with-disk setting.

**Never delete snapshots just because a disk was released**: check dependent images, backups, recovery needs, and retention obligations first.

## 8. RDS: Backup Retention, PITR, and Post-Release Billing

For **ApsaraDB RDS for MySQL**, 2026 docs state **data backup is enabled by default** and cannot be fully turned off ("zero backups"). Policies typically keep at least 7 days with automatic runs at least twice weekly, though exact limits vary by engine/edition/storage type. Never apply these figures blindly to PostgreSQL, SQL Server, PolarDB, or all RDS variants.

### 8.1. Data Backup vs. Log Backup

| Component | Purpose | Limitations |
| --- | --- | --- |
| **Data/full backup** | Restores to backup set completion time | Cannot target arbitrary minutes without logs |
| **Log backup** | Replays changes after full backup during restore | Requires log retention/config and feature support |
| **PITR** | Restores to a specific timestamp within supported range | Works only when backup/log/edition conditions hold |
| **Manual backup** | Safety checkpoint before migrations/DDL | Check retention and resource impact |
| **Deleted-instance backups** | Recovery after source instance is released | Separate retention policy and potential charges |

Per RDS MySQL docs, **disabling log backups** drops minute-level PITR, leaving only discrete data backup points. Shortening data/log backup retention can prune points needed for PITR; inspect **available restoration time range** on the console before modifying policies.

### 8.2. Backups Retained After Releasing RDS MySQL

This is a frequent source of **forgotten charges**.

Per official docs updated 2026-10-28:

- RDS MySQL **cloud-disk instances purchased on or after 2024-02-01** default to **Latest** post-release retention (keeping the newest completed backup) within supported scope.
- Retained backups are stored **free for the first 7 days post-release**; from day 8 onward, storage charges apply based on size and duration.
- Post-release retention modes include **Latest / All / Do Not Retain**.
- Rather than a fixed day count, retained backups can persist until users change the policy or delete the copies.
- Inspect via **RDS Console → Backups → Backups for Deleted Instances**.
- Some instance classes/editions lack this feature or have **different defaults**, such as certain local SSD instances.

**FinOps lesson:** deleting an RDS instance **does not guarantee all backup fees stop**. Before releasing, decide whether to keep a final rollback/migration copy; after releasing, audit billing and backup inventories.

### 8.3. RDS Restoration and Required Evidence

Restoring a data backup or PITR timestamp typically requires **provisioning a new clone/temporary instance** in supported workflows instead of overwriting the live source. RDS MySQL docs describe restoring to a new instance and then verifying integrity.

A valid restore drill record includes:

- Source instance ID, engine/edition, and region.
- Selected data backup set ID / restore timestamp.
- Clone/temporary destination ID and access control config.
- Elapsed time until **the application can use the data**.
- Integrity checks: schema, expected row counts, checksums, or seeded synthetic records.
- Results of simulated sign-in/checkout, permissions, and connectivity.
- Costs of the new instance, backups/traffic, and post-drill cleanup plan.

Never treat `RDS restore succeeded` as sole evidence if Spring Boot fails to start, KMS secrets fail decryption, or data does not reflect the target timestamp.

## 9. OSS: Versioning, Lifecycle, Backups, and Object Lock

In OSS, distinguish **current version**, **noncurrent version**, **delete marker**, **Cloud Backup copy**, and **CRR replica**.

### 9.1. What Versioning Helps With and What It Costs

When bucket versioning is enabled:

- Overwriting an object creates a **new version** while retaining the prior one.
- Standard deletion inserts a **delete marker** without physically erasing prior versions.
- Restoring an older version copies that noncurrent version to become current.
- Both current and noncurrent versions **incur storage charges**.
- **Permanent deletion by version ID** differs from adding a delete marker and may be unrecoverable.

**Never treat OSS versioning as a complete independent backup.** If the account is compromised or all versions/policies are abused, data can still be lost. Combine with Cloud Backup OSS, immutability policies, and thoughtfully designed replication.

### 9.2. Lifecycle Management for Current/Noncurrent Versions

A versioned bucket requires explicit rules for:

| Object State | Goal | Caution |
| --- | --- | --- |
| Current version | Active data | Never expire before business lifecycle ends |
| Noncurrent versions | Overwrite/delete history | Transition class or expire per policy |
| Delete markers | Markers for deleted objects | Clean cleanly to avoid restore confusion |
| Replicated versions | Copies in another region/target | Independent rules and cross-border terms |
| Legal-hold/WORM objects | Locked against early deletion | Avoid conflicting lifecycle rules |

Alibaba Cloud explicitly warns: lifecycle expiration on a **current version** in a versioned bucket can insert a **delete marker** rather than wiping history. Conversely, expiration on **noncurrent versions** can **permanently delete those versions**.

Therefore, a "delete after 30 days" rule must clarify **30 days as current vs. 30 days since becoming noncurrent** and match recovery needs.

### 9.3. WORM Retention vs. Backup Lock

OSS offers **Bucket-level WORM retention policies (BucketWorm)** preventing object modification/deletion during the locked period. Per 2026 OSS docs, **locking** a policy is difficult or impossible to reverse within the protection period; understand interactions with versioning and lifecycle rules.

Cloud Backup offers **Backup Lock** tied to backup vaults/points per product rules. Never swap these terms or assume source OSS protections automatically govern Cloud Backup vaults.

Enable WORM only when:
1. Data owners and compliance confirm retention mandates.
2. Exact retention, bucket/object scope, and policy lock mechanics are understood.
3. Storage costs for non-deletable data are budgeted.
4. Legal exceptions/erasure request processes exist.
5. Tested thoroughly on a dummy-data test bucket.

### 9.4. Cold/Archive Storage and Restore Latency

OSS offers Standard, Infrequent Access, Archive, Cold Archive, and Deep Cold Archive tiers. Cooler tiers carry retrieval fees, minimum storage durations, and restore delays. Per 2026 OSS docs, minimum durations are typically **30 days IA; 60 days Archive; 180 days Cold/Deep Cold**.

A backup needed to recover **checkout within 1 hour** must never sit solely in a tier requiring hours to rehydrate. Pair short-term hot recovery points with cold archives for approved long-term retention.

## 10. Cloud Backup for OSS, NAS, ECS Files, and Other Sources

Not all workload data lives in RDS and ECS system disks. Backups may also cover:

- **ECS files**: config files or documents outside managed databases.
- **Apsara File Storage NAS**: files shared across ECS/Pods.
- **OSS objects**: objects needing independent recovery-point copies.
- **Tablestore tables**: NoSQL data per supported sources.
- **ECS instances**: entire instances or disk sets with protection goals.
- **ACK persistent data**: evaluate volume/storage types and supported backup services; never treat container images as PersistentVolume backups.

Cloud Backup stores deduplicated/compressed data in **backup vaults**; **ECS instance backup** follows snapshot storage/billing models distinct from vault-based file backups.

### 10.1. Choosing Cloud Backup Over Standalone Snapshots/Versioning

| Need | Option to Evaluate |
| --- | --- |
| Restore a deleted file from ECS/NAS | Cloud Backup file/NAS with selectable target path |
| Restore an entire ECS disk to an earlier point | ECS snapshot or Cloud Backup ECS instance backup |
| Restore an older object version | OSS versioning, or Cloud Backup OSS per policy |
| Point-in-time RDS restore | RDS data + log backups/PITR |
| Greater isolation from source in same region | Cloud Backup vault and replication per capabilities |
| Resist intentional/accidental backup deletion | Immutable Backup, OSS WORM, or product-specific privilege separation |

**Never double-back-up data without recovery value.** For instance, if RDS managed backups already satisfy RPO/RTO, filesystem backups reading live DB files inconsistently waste money and create false confidence.

## 11. Backup Cost Models and Budgeting

Backups accrue charges across **multiple layers**, not merely "stored GBs."

### 11.1. Cost Drivers Table

| Cost Driver | Cause | Control Strategy |
| --- | --- | --- |
| Cloud Backup Standard vault | Post-dedup/compression volume and duration | Forecast retention; monitor usage per vault |
| Cloud Backup software/client | Protected ECS/file clients or sources by type | Audit unneeded agents, clients, and plans |
| Cloud Backup Archive tier | Archive volume, retrievals, minimum billing periods | Archive cold backups only; check RTO impact |
| Cloud Backup cross-region | Target vault storage + replication traffic | Enable only where DR/residency mandates |
| ECS snapshots | Actual snapshot GB × duration × region/tier | Prune old disks/snapshots, tune retention/archive |
| ECS snapshot replication | Transfer + destination storage | Review DR requirements and region counts |
| RDS backups | Storage exceeding free quota, specialized logs/backups | Tune policies within limits; track billing |
| RDS released-instance backups | Backups retained post-release | Audit Deleted Instance Backups |
| OSS versioning | All current + noncurrent versions | Version-aware lifecycle rules to curb sprawl |
| OSS requests/replication/retrieval | Requests, copies, egress, restores | Evaluate replication design and drill footprint |
| KMS/audits/monitoring | Keys, API calls, log storage, events | Permissions, log retention, usage tracking |
| Restore drills | Cloned ECS/RDS, disks, traffic, engineering time | Clean up test targets promptly; bound lab spend |

Per 2026 Cloud Backup billing docs: **pausing a backup plan does not delete existing backups**, so storage billing continues; certain software usage fees may also persist while client backup data remains stored. Pre-purchased resource plans do not necessarily cover **cross-region replication traffic, archival fees, or ECS snapshots**. Inspect exact **billing items**, not just total Cloud Backup invoice lines.

### 11.2. Simple Estimation Formulas

For volume-time-billed storage:

~~~text
Estimated storage cost
  ≈ average billable GB × regional unit price (per GB-month)
    × fraction of month

Total backup cost
  ≈ storage + software/client + replication traffic
    + archive/retrieval + restore resources
    + OSS requests + KMS/log/other service charges
~~~

**Illustrative calculation — DO NOT use as Alibaba Cloud pricing:**

- Average volume after dedup/compression: **500 GB**.
- Hypothetical unit price for math practice: **USD 0.025/GB-month**.
- Full-month estimate: **500 × 0.025 = USD 12.50** for hypothetical storage alone.
- With an average **200 GB** target copy at the same hypothetical rate, add **USD 5.00** target storage—**excluding traffic, software, archive, and taxes**.

Always use **actual usage/billing data per region, source type, and period**. Never multiply raw DB capacity by full-backup counts to forecast spend when backends rely on incrementals, dedup, or block-sharing snapshots.

### 11.3. Why Longer Retention Costs Do Not Scale Linearly

- **Incremental change rate**: high-churn data produces larger snapshot deltas.
- **Full/incremental chains**: deleting one recovery point may free little space if blocks remain referenced by other points.
- **Versioning**: frequently overwritten objects multiply stored versions.
- **Archive minimum duration**: early deletion triggers minimum-term fees.
- **RDS logs/PITR**: continuous restore windows demand sufficient log retention.
- **Replication**: identical datasets can incur storage charges across two separate sites.

Optimize responsibly by measuring **backup volumes, change rates, retention, restore frequency, and actual invoices** before altering policies.

## 12. Backup FinOps: Visibility, Budgets, and Stopping Hidden Fees

### 12.1. Cost Ownership Allocation

Tag every source/vault/snapshot with internal metadata:

~~~yaml
# Organization-defined cost allocation tag sample.
application: shop-api
environment: production
owner: commerce-platform
cost_center: shop-operations
data_classification: confidential
retention_policy_id: SHOP-BACKUP-PROD-001
review_cycle: monthly
restore_owner: sre-oncall
~~~

Tags help, yet billing allocation support varies by resource type; where tags lack coverage, rely on instance IDs, billing exports, or inventory mappings.

### 12.2. Monthly Bill Review Checklist

1. Open **Billing / Cost Management** and filter by account, product, region, resource, and billing item.
2. Reconcile against **Cloud Backup vault usage** and ECS Snapshots/Snapshot Size.
3. Inspect **RDS Backups for Deleted Instances**: are released DBs still incurring charges?
4. Check paused backup plans or deleted sources whose **backup data persists**.
5. Audit **cross-region replicas** and target regions—are DR or residency justifications still valid?
6. Audit OSS noncurrent versions, delete markers, WORM/holds, and archive tiers.
7. Check whether recent retention edits affected **only new points** or existing points as well.
8. Identify backup points **past business need** yet locked by legal holds/Backup Lock; separate mandatory cost from waste.
9. Document cost-reduction proposals **paired with RPO/RTO/retention impact** and approver sign-offs.
10. Configure cost budgets/alerts tracking trends rather than reacting to single monthly bills.

### 12.3. Practical FinOps KPIs

| Metric | Meaning |
| --- | --- |
| Backup spend / service / month | Protection cost per application |
| Storage growth per week | Steady vs. anomalous backup growth |
| Cross-region spend | Copy/target vault costs vs. DR plan |
| Cost per valid recovery point | Ties spend to genuinely usable points |
| Unowned backup spend | Backup costs missing an accountable owner |
| Expired/unneeded backup candidates | Obsolete points still accruing storage |
| Restore drill cost | Cost of validating recoverability |
| Percentage with successful restore drill | Actual protection effectiveness |

**Never optimize a single metric blindly.** Cutting backup spend to zero by deleting all backups creates unacceptable risk for order-taking systems.

## 13. What Is "Recovery Evidence"?

Recovery evidence is the body of artifacts proving **data and applications were rebuilt to an acceptable state** from a recovery point. It distinguishes **job execution**, **data restoration**, **application readiness**, and **time objectives**.

### 13.1. Five Evidence Tiers

| Tier | Evidence | Limitation |
| --- | --- | --- |
| **E0: Job scheduled** | Policy exists and next run is scheduled | Does not prove backups ever ran |
| **E1: Backup completed** | Job ID, recovery point ID, status `Completed` | Does not prove contents are usable |
| **E2: Restore completed** | Restore job ID, destination, status `Completed` | Does not prove data or app correctness |
| **E3: Data verified** | Hashes/checksums, row/sample checks, schema, and access pass | Does not prove full business flows work |
| **E4: Service verified** | Smoke/E2E and RPO/RTO measured; owner signed off | Strongest proof for a specific drill |

Target **E4 for critical services** and E2/E3 by data tier. A report containing only a "Backup Success" screenshot falls short of proving application recovery.

### 13.2. Sample Restore Drill Record

~~~yaml
# Sample evidence record — NOT an Alibaba Cloud API.
drill_id: "DRILL-SHOP-2026-11"
scope:
  application: "shop-checkout"
  dataset: "orders-db"
  source_region: "<approved-region>"
  recovery_destination: "isolated-drill-vpc"
backup:
  product: "ApsaraDB RDS for MySQL"
  recovery_point_id: "<backup-set-or-restore-time>"
  backup_completed_at_utc: "2026-11-29T00:15:00Z"
execution:
  started_at_utc: "2026-11-29T03:00:00Z"
  service_ready_at_utc: "2026-11-29T03:42:00Z"
  elapsed_minutes: 42
verification:
  schema_version: "V18"
  sample_records_checked: 100
  known_test_order_present: true
  integrity_check: "PASS"
  application_smoke: "PASS"
  network_and_permissions: "PASS"
  rpo_check: "Requires incident reference time; not inferred from drill runtime"
outcome:
  measured_rto_minutes: 42
  expected_rto_minutes: 60
  evidence_result: "PASS_WITH_SCOPE_NOTES"
  approver_role: "data-owner"
  cleanup_completed: true
references:
  restore_job_id: "<job-id>"
  dashboard_ref: "<internal-reference>"
  runbook_version: "<git-commit>"
~~~

**A 42-minute RTO does not automatically prove a 15-minute RPO.** Measuring RPO requires comparing the **newest recoverable data timestamp** against a **simulated incident/recovery target timestamp**.

### 13.3. Types of Evidence to Retain

- **Inputs:** source ID, policy version, region, backup set/point ID, test checksums if applicable.
- **Execution:** job ID, initiator, timestamps, status, error/skip lists.
- **Data results:** destination, file/row counts, hashes or integrity checks, schemas, data types.
- **Service readiness:** API/readiness/checkout dry-run outcomes, business checks, permissions.
- **Timings:** start, restore ready, traffic restored, contextualized RTO/RPO calculations.
- **Security:** key/secret references (never raw values), recovery environment access controls.
- **Costs and cleanup:** provisioned resources, deletion timestamps, estimated spend.
- **Sign-off:** owner comments on scope limits, open issues, fix deadlines, next drill date.

Never capture screenshots exposing PII or secrets; rely on IDs, hashes, synthetic records, and access-controlled reports. Retain audit evidence per policy, ensuring evidence-read rights do not grant broad read access to backup payloads.

## 14. Safe Restore Testing: From Backup Point to Running System

### 14.1. General Workflow

~~~mermaid
flowchart TD
    A["Select source and recovery point"] --> B["Verify backup job, retention, encryption"]
    B --> C["Prepare isolated restore destination"]
    C --> D["Restore via service mechanism"]
    D --> E{"Restore job Completed?"}
    E -->|"No"| F["Analyze Failed/Partially Completed"]
    F --> G["Fix root cause, rerun drill"]
    E -->|"Yes"| H["Check hashes/schema/rows and permissions"]
    H --> I["Start test app, run smoke/E2E"]
    I --> J["Measure RTO/RPO, archive evidence"]
    J --> K["Sign off and clean up drill environment"]
~~~

**Safety principle:** default to restoring to a **new instance/bucket/path inside an isolated test environment**, using synthetic data or tightly controlled production data. Never overwrite production in a lab drill.

### 14.2. ECS Files — Verifying File by File

Cloud Backup provides ECS file restores and a **Restore Jobs** status view. Per 2026 docs:

- `Completed (100%)` means the restore job finished; operators must still inspect the destination to **confirm files**.
- `Partially Completed` requires inspecting skipped/failed files—never declare full PASS.
- `Failed` requires inspecting configuration, client status, logs, and error codes.

A file restore drill should:

1. Create a **non-sensitive** test file; record SHA-256 and attributes.
2. Pick a backup point containing that file.
3. Restore to a **test directory/instance** without overwriting source folders.
4. Compare file count, hashes, read permissions, ownership, and timestamps if needed.
5. Confirm software can read the restored file.
6. Archive job ID, status, and evidence; clean up test data per policy.

### 14.3. RDS — Checking Business Consistency

After restoring RDS MySQL to a test clone:

1. Verify engine/edition/schema and login accounts.
2. Inspect **summary counts** and **expected synthetic test IDs** rather than dumping the entire DB.
3. With PITR, prove pre-cutoff records exist and post-cutoff mutations match expectations.
4. Run Spring Boot in an isolated environment with test secrets pointing at the DB clone.
5. Exercise product/order reads and a dry-run checkout without real payments.
6. Measure time until the app serves valid requests, not just instance creation completion.

### 14.4. OSS — Checking Version IDs and Checksums

For versioned buckets:

1. Pick a synthetic object; record **object key, version ID, size, and self-computed checksum**.
2. Create a new version or delete marker in the **test bucket**.
3. Restore the older version via proper console/API actions.
4. Download the test object or read via authorized paths; compare SHA-256 against the baseline.
5. Confirm retention/lifecycle rules did not purge needed versions.
6. Clean up test data properly post-drill, saving results without exposing private objects.

**Never use ETag as general SHA-256 proof.** With multipart uploads or varying encryption/copy paths, ETag is not guaranteed to match full-content MD5. Compute and compare actual hashes on test payloads.

## 15. Multi-Service App Backups Need Cut-Point Checks

The shop stores orders in RDS and attachment images in OSS. If RDS restores to 03:00 while OSS restores to 02:00, order rows may reference objects that **do not exist at the restored OSS timestamp**. Conversely, orphan objects may lack matching DB records.

### 15.1. Designing a System "Consistency Window"

~~~mermaid
sequenceDiagram
    participant App as Shop API
    participant DB as RDS Orders
    participant OBJ as OSS Attachments
    participant BK as Backup Systems
    App->>DB: Write order + attachment reference
    App->>OBJ: Upload document
    DB-->>BK: Data/log backup point at tDB
    OBJ-->>BK: Object backup point at tOSS
    BK-->>App: Restore trial at selected points
    App->>DB: Verify referential IDs
    App->>OBJ: Verify referenced object versions
~~~

To protect consistency:

- Define the **source of truth** and write ordering. For uploads, write the object first and store order references afterward, or use intermediate states.
- When two products lack distributed transactional snapshots, define **rules for picking compatible recovery points** and reconciliation jobs.
- Record **object version IDs** for critical links when apps must restore exact versions.
- Run **orphan record / orphan object** scans post-restore.
- Use idempotency and retries to resolve transactions interrupted before the incident.
- Back up **IAM/secret references, DNS, ALB, VPC/networking, and deploy configs** via IaC so restored data actually runs a live service.

### 15.2. Sample Recovery Order

1. Provision required VPC, Security Groups, RAM roles, and KMS keys/permissions.
2. Restore RDS to a safe instance choosing the RPO-compliant recovery point.
3. Restore OSS objects/versions or mount the point-consistent bucket.
4. Start ECS/ACK workloads in the recovery environment with updated endpoints.
5. Run DB integrity, object reference, and safe smoke/E2E tests.
6. Verify traffic routing, certificates, and DNS if cutting over production.
7. Log status, approver, achieved RTO/RPO, and return-to-service timestamp.

**Broken KMS keys or missing decrypt permissions can render backups useless** even when copies are intact. Keys and permissions are mandatory parts of every recovery plan.

## 16. Protecting Backups Against Accidental Deletion and Ransomware

Long retention means little if an attacker holds permissions to wipe all copies. Consider:

1. **Separation of duties**: users mutating production data cannot by default delete backups or shorten retention.
2. **RAM least privilege/STS/MFA**: restrict identities and sensitive session lifetimes.
3. **Immutability/Backup Lock/WORM** on supported products after evaluating cost and lock implications.
4. **Separate region or account backups** for high-risk workloads; cross-region requires residency and cost approval.
5. **KMS key governance**: block unauthorized key deletion/disabling; test decryption during drills.
6. **Audits/alerts**: alert on policy edits, snapshot deletions, role changes, backup failures, and storage spikes.
7. **Restoration testing**: verify pre-infection points restore cleanly without reintroducing malware or risky permissions.
8. **Maintain multiple clean points over time** so corrupted runs cannot overwrite every good copy.

The **3-2-1** model is a helpful discussion framework (three copies, two media/failure domains, one off-site), yet cloud designs must specify exact **failure domains and admin permissions**; three copies inside one account under shared delete privileges do not provide attack independence.

## 17. Alerting Must Track Both Recovery Point Age and Restore Capability

### 17.1. Monitoring Sources

| Source | What to Check |
| --- | --- |
| **Cloud Backup Jobs / Policy Center** | Schedules, Completed/Partially Completed/Failed, client status |
| **CloudMonitor Event Center** | Backup job events for supported sources, timestamps, error levels |
| **RDS Backup Management** | Latest data/log backup, available PITR range, storage growth |
| **ECS Snapshots** | Newest snapshots, retention and size, policies still bound to disks |
| **OSS Lifecycle/Versioning** | Version counts, tier/delete rules, storage deltas |
| **Billing / Cost Management** | Regional backup spend, post-release backups, cross-region fees |
| **SLS / ActionTrail** | Policy edits, privilege grants, data deletion events |
| **Restore drill records** | Latest drill, open defects, measured RTO/RPO |

Per Cloud Backup's 2026 `Monitoring and alerting` docs, CloudMonitor Event Center emits system events for **select backup source types** such as NAS, OSS, Tablestore, and ECS files. Never assume every backup type or ECS instance backup emits identical events. Cross-check against your exact Cloud Backup console, account, region, and source type.

### 17.2. Example Alert Rules

| Severity | Illustrative Condition | Action |
| --- | --- | --- |
| Critical | Zero valid recovery points inside RPO window | Check policies/agents and prepare recovery fallback |
| Critical | Consecutive backup job failures on RDS/critical source | On-call investigates errors, permissions, quotas, storage |
| Warning | Cloud Backup job `Partially Completed` | Inspect missing file/record list; never mark PASS |
| Warning | Restore drill overdue or result `FAIL` | Reschedule drill after fixing runbook |
| Warning | Snapshot/vault spend exceeds budget | Review change rate, retention, and replicas |
| Operational | Backup plan paused or agent disconnected | Verify status, permissions, alert owner |
| Governance | Retention/Backup Lock altered without change ticket | Inspect audit trail, assess blast radius |

**A `Completed` job whose newest point is 10 days old** cannot satisfy a 24-hour RPO. Monitor **last restorable point age**, not merely job success rates.

## 18. Safely Modifying or Shortening Retention

Shortening retention can erase recovery points still needed by applications or laws. Follow a safe process:

1. Inventory sources, recovery points, expiry dates, vaults, archives, replicas, and costs.
2. Confirm **data owner, RPO/RTO, legal holds, and restore drill schedules**.
3. Compare the proposed retention against **required recovery milestones** to see which points expire immediately.
4. Check whether policy edits apply **retroactively** or only to new recovery points per product—never assume uniform behavior.
5. Check **immutable/minimum-retention locks**: data cannot be purged early despite policy changes.
6. Prepare a **backout plan** and verify a recent backup restores cleanly.
7. Apply edits with scoped RAM rights under a change ticket.
8. Monitor several cycles afterward for new schedules, fresh points, alerts, and billing changes.
9. Record effective retention of both old and new points in the inventory.

### 18.1. Stopping Backup Charges Carefully

**Never confuse these operations:**

| Action | Impact |
| --- | --- |
| **Pause backup plan** | Stops new backups; existing copies still incur storage fees |
| **Uninstall backup client** | May not stop software usage fees if backup data persists |
| **Release ECS instance/disk** | Manual/automatic snapshots persist or vanish depending on type and policy |
| **Release RDS MySQL** | Post-release backups may be kept and billed after 7 days |
| **Disable OSS lifecycle** | Older versions stay stored and continue billing |
| **Delete backup vault/points** | Risks permanent data loss; blocked if immutable |
| **Delete KMS key** | Can render encrypted backups permanently unrecoverable |

**Never delete recovery-critical data just to shave a billing line item.** Clean up only after verifying replacements, retention, DR, and approvals.

## 19. Real-World Scenario: Green Backups That Fail Recovery

**Context:** The shop uses Cloud Backup ECS file backups and RDS backups. The dashboard shows all nightly jobs `Completed`. After a deploy, checkout returns HTTP 500; on-call needs recovery under 1 hour.

**Simulated sequence:**

1. Cloud Backup restores ECS files to a new host reporting **Completed (100%)**, yet the restored config points to an old RDS endpoint.
2. A cloned RDS instance is created from backup, yet log backup retention had been shortened, limiting recovery to a 24-hour-old data backup—**15-minute RPO missed**.
3. The app needs KMS credentials, yet the recovery role lacks key usage permissions. The service fails to start post-restore.
4. Once permissions and endpoints are patched, the app boots, yet orders placed after the DB backup point are missing in the clone; business owners must decide how to reconcile.
5. Operations concludes **backup jobs PASSED** while **restore objectives FAILED**, refusing to close the incident on backup job status alone.

**Post-drill improvements:**

- Monitor available PITR ranges and newest point age.
- Pre-test emergency recovery roles and KMS key workflows.
- Track config revisions, restore runbooks, and endpoint switch steps.
- Run periodic end-to-end checkout recovery drills.
- Report **E4 PASS/FAIL** status rather than backup job success counts.
- Budget for RDS clones and Cloud Backup restore drills so small test fees do not discourage verification.

## 20. Hands-on Exercise: Retention Review and Non-Destructive Restore Drill

**Conditions:** Use synthetic data, lab environments, or console read-only views if lacking write permissions. Never create production backups/restores or modify retention/Backup Lock/WORM on live data without sign-off.

### Part A — Classify and Design Retention

Pick at least four sources: RDS orders, OSS attachments, ECS data disk, NAS documents.

1. Build an inventory with owners, regions, assumed sizes, change rates, and RPO/RTO.
2. Design Daily/Weekly/Monthly retention (or equivalent) **with clear rationale**.
3. For eligible sources, decide which points stay Standard vs. Archive and explain RTO trade-offs.
4. Flag points held for legal holds, restore drills, or rollbacks.
5. Identify one source needing PITR and explain why daily data backups fall short.

### Part B — Console Audit (Read-Only)

1. Cloud Backup: open **Policy Center** and inspect schedules, retention, special retention, vaults, and Backup Lock in your lab region.
2. ECS: open **Snapshots/Automatic Snapshot Policies** and inspect snapshot sizes, expiry, and delete-with-disk flags.
3. RDS: check **Backup Management** and available restoration time range; if permitted, inspect **Backups for Deleted Instances** in the lab account.
4. OSS: check versioning, current/noncurrent versions, and lifecycle rules; never delete data or enable WORM on shared buckets.
5. Billing: inspect product names, billing items, regions, storage fees, and replication fees to build a forecast table.

### Part C — Simulated File or Object Restore

If authorized in a lab environment:

1. Create a small file containing e.g. `ORDER-TEST-001`; record SHA-256 locally.
2. Run a backup per supported service or wait for a populated recovery point.
3. Restore to a **new path/bucket** without overwriting the source.
4. Verify hashes/sizes and read permissions.
5. Archive job ID, recovery point, start/end times, and any errors.
6. Clean up test data properly; never try deleting backup points locked by immutability or holds.

Example SHA-256 capture on a Linux lab host:

~~~bash
printf '%s\n' 'ORDER-TEST-001' > synthetic-order.txt
sha256sum synthetic-order.txt
~~~

This command is a **local test file handling example**. Never point it at real data paths or overwrite existing files. After restoring from backup, recompute SHA-256 on the restored file and compare against the original output.

### Part D — Cost Forecast and Report

A complete report includes:

| Component | Required Details |
| --- | --- |
| Dataset/source | ID and owner (no PII) |
| Backup policy | Schedule, retention, vault/region |
| Recovery point | Recovery point ID and timestamp |
| Monitoring | Last point age, job statuses |
| Data checks | File hashes or synthetic record checks |
| RPO/RTO | Targets vs. measured values, noting unverified scope |
| Costs | Storage, replication, software, restore, archive |
| Security | RAM/KMS/immutability/retention, isolated environment |
| Verdict | PASS/FAIL/PARTIAL and remediation actions |

**Pass criteria:** Learner never concludes solely from `Completed` job badges; explains backup vs. replication; forecasts all cost drivers; restores test data and times it; understands consequences of deleting backups or releasing RDS/ECS; produces clean evidence exposing zero real data.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking retention as an arbitrary day count | Excess spend or missing critical history | Tie to owners, RPO/RTO, and compliance |
| Assuming 1-year retention guarantees 15-min RPO | Backup intervals remain far too wide | Distinguish frequency, logs/PITR, and retention |
| Job `Completed` = restore `PASS` | Copies lack data/secrets/configs | Restore drills, hashes, DB & business checks |
| Backing up managed RDS via ECS disk snapshots | Fails consistent DB point recovery | Use supported RDS backups/PITR |
| Assuming pausing a plan drops cost to zero | Vault still holds points and bills storage | Audit backup points and billing items |
| Releasing RDS MySQL yet ignoring post-release backups | Ongoing fees after free period | Inspect Backups for Deleted Instances |
| Shortening ECS policy retention expecting old snapshots to shrink | Costs do not drop immediately | Check expiry per snapshot |
| Enabling Backup Lock/WORM untested | Cannot delete early; unexpected bills and legal conflicts | Approve, lab-test, understand immutability |
| Archiving points needed for tight RTO | Rehydration takes too long | Retain needed Standard/hot recovery points |
| Setting OSS lifecycle for current versions only | Noncurrent versions accumulate costs | Design version-aware lifecycle rules |
| Deleting noncurrent versions unchecked | Permanent recovery point loss | Verify restore needs and legal holds first |
| Assuming replication protects against accidental deletes | Deletes/corruption propagate to replicas | Keep historical backups and controlled delete rules |
| Ignoring DR traffic/destination fees | Bills exceed budget | Estimate source + destination storage and transfer |
| Missing KMS keys/restore roles | Encrypted backups undecryptable | Rehearse permissions and key dependencies |
| Restoring data while forgetting config/routing | App still fails to run | Use an end-to-end restore checklist |
| Using real customer data in public labs | Personal data leak | Synthetic data, isolated VPC/roles |
| Measuring only restore job completion time | RTO understates real service outage | Measure until business smoke tests PASS |
| No assigned data owner | Nobody approves retention or cleanup | Inventory ownership and change workflows |
| Saving screenshots containing PII in audits | Creates new sensitive data copies | Redact evidence and restrict access |

## 22. Self-Check Questions

1. How do RPO and retention differ? Why isn't daily backup kept 365 days enough for a 15-minute RPO?
2. How does evidence tier E1 (Backup Completed) differ from E4 (Service Verified)?
3. A Cloud Backup vault holds data, yet the plan is paused. Do storage bills necessarily stop?
4. Why might a new ECS snapshot retention policy fail to reduce used capacity immediately?
5. Are ECS snapshots taken while an app runs automatically application-consistent?
6. For RDS MySQL, what prerequisites enable PITR to a specific timestamp rather than just full backup times?
7. An RDS MySQL cloud-disk instance created after 2024-02-01 is released; why might backup bills continue?
8. In OSS versioning, how does deleting the current object differ from deleting a version by ID?
9. When archiving backups, what factors matter beyond price per GB?
10. Do Backup Lock and OSS BucketWorm protect identical objects and share identical defaults?
11. Why can cross-region replication raise costs and require data residency approval?
12. Which measurement reflects real application RTO: RDS clone job `Completed`, or checkout operating again?
13. If a backup restores cleanly yet the KMS key is unusable, is recovery readiness proven?
14. Why are test file checksums helpful yet insufficient to prove business consistency across RDS + OSS?
15. Which fields must a restore drill record contain so auditors can verify outcomes?
16. Why avoid deleting expired backup points if a legal hold is active?
17. How can you tell whether backup spend grew due to change rate versus enabling cross-region copies?
18. Does "having 3 backup copies" protect against ransomware if one identity can delete all three?
19. How should you handle a `Partially Completed` Cloud Backup ECS file job?
20. After a restore drill, which resources must be cleaned up to prevent ongoing bills?

**Hints:** (1) Retention is storage duration, RPO is tolerable data loss; needs sufficient frequency/logs. (2) E4 verifies data, app, and elapsed time. (3) No. (4) Policy edits usually affect only new snapshots. (5) No. (6) Log backups and valid PITR range. (7) May keep Latest, free 7 days then billed. (8) Delete marker vs. permanent version purge. (9) Rehydration time, retrieval fees, minimum duration, RTO. (10) No. (11) Target storage + traffic + residency. (12) When business flows resume. (13) No. (14) Referential consistency and configs still matter. (15) Source/point, timestamps, jobs, checks, approver, cleanup. (16) Retention holds. (17) Break down usage by snapshot/vault/region/replication. (18) No. (19) Inspect failed files and recover cleanly. (20) Cloned RDS/ECS/disks, lab buckets/paths, test backups without holds, and helper resources.

## 23. Official References

Documents below were cross-checked against **Alibaba Cloud Documentation Center** (2026). During operations, verify **exact engines/editions/regions, account quotas, enabled configurations, and current pricing**; reference policies are not universal defaults.

1. [Cloud Backup — Backup policies / Policy Center](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies) — execution plans, retention, special retention, archiving, backup locks, and replication.
2. [Cloud Backup — Basic concepts](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/basic-concepts) — backup points, vaults, restore jobs, and retention.
3. [Cloud Backup — Billing methods and billable items](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/billing-methods-and-billable-items) — storage, software, replication, archive, and restore fee components.
4. [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup) — replication vaults, charges, and copy protection.
5. [Cloud Backup — Monitoring and alerting](https://www.alibabacloud.com/help/en/cloud-backup/security-and-compliance/monitoring-and-logging) — CloudMonitor events and job alerts.
6. [Cloud Backup — Restore files to ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-files-to-an-ecs-instance) — Completed, Failed, and Partially Completed states.
7. [ECS — Automatic snapshot policies](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-automatic-snapshot-policy-1) — schedules and retention, cross-region copy, disk-release rules.
8. [ECS — Optimize snapshot costs](https://www.alibabacloud.com/help/en/ecs/user-guide/reduce-snapshot-fees) — reducing snapshot fees and deletion risk warnings.
9. [ECS — Snapshot billing](https://www.alibabacloud.com/help/en/ecs/snapshots-1) — snapshot size, retention duration, archive, and fees.
10. [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview) — recovery traits, consistency, and limits.
11. [RDS MySQL — Automatic and manual backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup) — retention, full backup schedules, and quota billing.
12. [RDS — Backup and restoration](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4) — data/log backups and point-in-time recovery.
13. [RDS MySQL — Long-term backup retention](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/retain-the-backup-files-of-an-apsaradb-rds-for-mysql-instance-for-a-long-period-of-time) — long-term and post-release retention.
14. [RDS MySQL — Retain backups after release](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances) — Latest/All/Do Not Retain and charges after 7 days.
15. [RDS — Log backup and PITR](https://www.alibabacloud.com/help/en/rds/support/use-the-log-backup-feature) — log retention duration and recovery windows.
16. [OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78) — current/noncurrent versions and charges.
17. [OSS — Lifecycle for object versions](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) — delete markers and expiring noncurrent versions.
18. [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) — viewing and restoring history.
19. [OSS — Bucket-level WORM retention](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies) — immutable retention and versioning effects.
20. [OSS — Storage duration minimum billing](https://www.alibabacloud.com/help/en/oss/billing-method-for-objects-whose-storage-duration-is-less-than-the-minimum-storage-duration) — minimum storage fees for cooler tiers.

---

**Remember:** Good backup governance is not picking the shortest retention or turning on every toggle. A system achieves **verified recoverability** only when you know **what data to retain, which recovery points remain valid, the cost of each copy and location, which permissions/keys are needed, what restore drills proved, and when to safely purge**.
