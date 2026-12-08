# Backup Integrity Verification and Periodic Recovery Drills on Alibaba Cloud

## 1. Learning Objectives and Context

Having a daily backup schedule does not guarantee a system can recover during an incident. Backups may report `Succeeded` while missing files, lacking required transaction logs, holding unusable passwords or KMS keys, restoring a database inconsistent with OSS objects, or leaving a Java/Spring Boot app unable to boot due to missing config. If these gaps surface only when recovery is urgent, **RTO** and **RPO** are already at risk.

**Backup integrity verification** means confirming stored data is complete, uncorrupted, readable/decryptable, sufficiently consistent, and business-valid. **Periodic recovery drills** mean proactively rebuilding the system or data from backups in a controlled environment, measuring elapsed time, validating results, and improving runbooks.

This lesson belongs to the **Backup and Recovery** chapter of the `CLOUD_PROVIDERS_ALIBABA` module. The module builds toward designing and operating Alibaba Cloud applications from accounts, IAM, VPC, ECS, OSS, and databases through containers, serverless, monitoring, security, and cost control. This lesson integrates those capabilities into an end-to-end **recoverability verification workflow**, rather than merely turning on a backup schedule.

After this lesson, learners will be able to:

1. Distinguish backup, snapshot, replication, high availability, and disaster recovery; explain why they cannot fully substitute for one another.
2. Define RPO/RTO, data scope, consistency boundaries, and business recovery priorities.
3. Design multi-layer verification: backup job/metadata → checksums → restore capability → database consistency → business reconciliation → application recovery.
4. Select appropriate verification methods for ECS, Cloud Backup, ApsaraDB RDS, OSS, and workloads running in ACK.
5. Build a restore drill runbook targeting an **isolated environment**, capturing evidence, measuring timings, and verifying access controls.
6. Establish recurring drill schedules, troubleshoot failures, manage costs, and drive continuous improvement after drills or incidents.

**Running scenario:** `order-api` is a Spring Boot service running in Alibaba Cloud Container Service for Kubernetes (ACK), using ApsaraDB RDS for MySQL, objects in OSS, and select data/configurations on ECS. The team must prove order transactions recover without affecting production. Numbers and targets in this lesson are **illustrative examples**, not Alibaba Cloud SLA commitments.

## 2. Having Backups Does Not Equal Successful Recovery

| Concept | Purpose | Why Insufficient Alone? |
| --- | --- | --- |
| **Backup** | Stores data at one or more timestamps for recovery | May expire, corrupt, lose keys, or miss dependencies |
| **Snapshot** | Captures a volume/disk state at a moment in time | Often crash-consistent only and excludes data on other services |
| **Replication** | Creates near-real-time copies on another instance/region | Accidental deletes, ransomware, or bad writes also replicate |
| **High availability (HA)** | Keeps service running when a component fails | HA cannot rewind deleted or corrupted data to an earlier timestamp |
| **Disaster recovery (DR)** | Restores service per RTO/RPO during major disasters | Needs data, compute, identity, networking, DNS, and drills |
| **Restore test** | Proves a backup can actually restore | One isolated test does not prove every timestamp and scenario safe |

For example, RDS running HA automatically fails over the primary on node failure, yet if an application command accidentally deletes 10,000 orders, that deletion replicates to the standby node too. Rewinding prior to the operation requires suitable **backups and point-in-time recovery**, followed by reconciling transactions that must be preserved.

Similarly, OSS versioning retains prior object versions before overwrites or delete markers, yet cannot guarantee the whole business runs if order metadata in RDS is lost. Ultimate recoverability is a property of the **entire system**, not a single service.

## 3. Three Targets: RPO, RTO, and Post-Restore Correctness

### 3.1. RPO: How Much Data Loss Is Tolerable?

**Recovery Point Objective (RPO)** is the maximum permissible data loss, usually expressed in time. A 15-minute RPO means the business aims after a disaster to recover data close enough to the incident that losses stay within 15 minutes inside the defined scope.

Example:

```text
Incident starts:             14:00 UTC
Last transaction written:    13:59 UTC
Usable recovery point:       13:55 UTC
Window of data at risk:      4 minutes (13:55 → 13:59)
Target RPO:                  15 minutes
```

Here, estimated loss is 4 minutes, meeting the 15-minute RPO target **if actual data checks confirm completeness**. Never check a snapshot timestamp and assume all prior transactions landed safely inside it; verify transaction logs, consistency, and ending records.

### 3.2. RTO: How Fast Must Recovery Complete?

**Recovery Time Objective (RTO)** is the time limit from service disruption until the service returns to an agreed operating level. With a 60-minute RTO, do not measure only database restore duration: include environment prep, network/identity restoration, app configuration, DNS/traffic cutover, and verification.

```text
Customer impact begins:      14:00 UTC
Restore job runs:            14:07 → 14:30 UTC
App + verification complete: 14:48 UTC
Observed RTO:                48 minutes
Target RTO:                  60 minutes
```

This meets the 60-minute RTO target provided the service actually serves valid traffic at 14:48Z. Never cite `restore job completed at 14:30` as the recovery point if the database came up while the API still cannot process orders.

### 3.3. Correctness Targets

Proper recovery goes beyond hitting RPO and RTO. Additional criteria include:

- No missing tables, indexes, constraints, or critical referential data.
- Order counts, total amounts, payment statuses, and refund flows are **consistent with the recovery point**.
- Attachments and referenced metadata in OSS match RDS records.
- Credentials, certificates, and KMS keys work without **granting overly broad permissions**.
- Application runs a schema-compatible version, emitting logs and metrics normally.
- Recovery never leaks real data into less-secure drill environments.

## 4. Structuring Backups Around Failure Domains and Consistency Boundaries

```mermaid
flowchart TB
    A[Client / ALB] --> B[Spring Boot on ACK]
    B --> C[(RDS MySQL: orders)]
    B --> D[(OSS: attachments)]
    B --> E[(Cache / Queue)]
    F[Git / IaC / ACR] --> B
    G[RAM / KMS / Secrets] --> B
    C --> H[Data backup + log backup / PITR]
    D --> I[Versioning / backup / replication]
    E --> J[Business recovery plan]
    F --> K[Versioned manifests, images, configs]
    G --> L[Role, secret, key recovery process]
    H --> M[Isolated restore environment]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N[Integrity + business tests + RPO/RTO]
```

Every system must define its **consistency boundary**: which datasets must align at the same point in time. An ECS volume snapshot at 13:55 and RDS PITR at 14:00 may reflect inconsistent business states. If the API committed metadata in RDS before the OSS object finished uploading, restored rows may point to nonexistent objects.

Design by priority:

1. List the **system of record** for each domain: orders in RDS, invoices in OSS, event outboxes or queues, payment statuses externally.
2. Define **consistency windows**: is strict point alignment required, eventual consistency tolerable, or event replay feasible?
3. Document how cross-service backups combine; when exact simultaneous snapshots are impossible, build **reconciliation and idempotency**.
4. Separate failure domains: same AZ, multi-AZ, same region, multi-region, same account, and cross-account; copies in the same account poorly defend against compromised admin credentials.
5. Plan fallbacks when the newest backup is unusable: older recovery points, off-region/off-account copies, or alternate rebuild workflows.

The **3-2-1 rule** (three copies, two media types, one off-site) is a common planning guideline, not an automatic Alibaba Cloud mandate. In the cloud, adapt it into **independent copies, separate admin privileges, and storage outside the primary failure domain** per RPO/RTO and budget.

## 5. Multi-Layer Backup Integrity Verification

Build verification across multiple layers. Each layer answers one distinct question—never stop just because layer 1 passes.

| Layer | Question | Evidence |
| --- | --- | --- |
| **L1 — Job metadata** | Did the backup job run on schedule and finish? | Job ID, start/end time, status, error logs, backup point |
| **L2 — Completeness** | Are all mandatory resources/files/databases included? | Inventory, backup catalog, object counts, disk list |
| **L3 — Bit integrity** | Do read-back bytes match a trusted original? | SHA-256/checksums, sizes, object/version IDs |
| **L4 — Restorability** | Can a new disk, file, DB, or instance actually be created from it? | Restore job, mounted filesystem, connectable DB |
| **L5 — Data consistency** | Are DB tables/constraints/transactions and file links consistent? | Verification queries, consistency checks, reconciliation |
| **L6 — Application correctness** | Does the app boot and execute business transactions? | Smoke tests, integration tests, synthetic transactions |
| **L7 — Recoverability objective** | Does the system meet RPO, RTO, and access policies? | Timeline, last known transaction, metrics, sign-off |

A `Success` backup job only confirms **L1** per the service's reporting. Genuine restore tests must verify at least L4–L6. For payment systems or audited data, include business reconciliation and checks against external sources of truth.

### 5.1. Checksums and Their Limitations

Checksums detect transfer/download/storage corruption. For files with a **trusted manifest generated before the incident**, compare SHA-256 hashes after recovery:

```bash
# Example on a Linux host in a test environment.
sha256sum ./source/inventory.json
sha256sum ./restored/inventory.json

# If a trusted manifest was recorded at backup time:
cd ./restored
sha256sum -c ../trusted-manifest.sha256
```

For `sha256sum -c` to be meaningful, the manifest must record checksums and **matching relative paths**, generated from an authoritative state and stored/protected separately. Never compute a new manifest and hashes from the restored files and cite the match as proof against original data.

On OSS, the service supports ECMA-182 CRC-64 checks via the `x-oss-hash-crc64ecma` header when metadata applies. CRC-64 verifies **data transmission integrity**, yet **is not a cryptographic authenticator against intentional tampering**. Where tamper detection matters, use cryptographic hashes, trusted signatures/manifests, and strict access/auditing. Certain older objects or specific multipart uploads may lack expected CRC64 headers; inspect real object metadata.

### 5.2. Application Consistency vs. Byte Integrity

A backup with valid hashes can still contain a database in an invalid logical state. For example:

- Metadata files were saved after a DB transaction committed, whereas the OSS backup ran before it.
- A disk snapshot occurred with unflushed DB buffers, forcing crash recovery or failing required state on restore.
- Database and queue restored to different points in time, causing duplicate or dropped events.
- Keys/certificates rotated post-backup, preventing restored data from decrypting or connecting.

Therefore, classify each source as needing **crash-consistent** or **application-consistent** backups. For DB workloads, use engine-specific backup features, quiesce/freeze hooks per engine docs, or supported consistent snapshot groups/app-consistent modes—never assume a single-disk snapshot creates a system-wide transaction-consistent backup.

## 6. Inventory and Recovery Point Selection

Every critical system needs an auditable inventory:

| Item | `order-api` Example | Details to Record |
| --- | --- | --- |
| Database | RDS MySQL orders | Instance ID, engine/version, backup sets, log backup/PITR, TTL |
| Compute | ECS helper or ACK nodes/workloads | Disk/snapshot IDs, images, manifests, configs/volumes |
| Object storage | OSS invoice-attachments | Bucket, prefix, versioning, replication, KMS rights |
| Runtime state | ACK PVs, caches, queues | Durable vs. replayable data types, owners |
| IaC/config | Git, Terraform/ROS, Argo CD | Revisions, state backends, secrets, image digests |
| IAM/secrets | RAM/KMS/Secrets Manager | Role trusts, keys, secret references, recovery delegation |
| Network | VPC/vSwitch/SG/ALB/DNS | Rebuildability inside DR environment |
| Observability | SLS/ARMS/CloudMonitor/ActionTrail | Alerts, audits, evidence, retention limits |

When choosing a restore point:

1. Confirm the backup point lies inside **active retention**, the job completed, and no error alerts exist.
2. For databases, verify log backups/PITR cover the target timestamp—never extrapolate from a standalone full backup.
3. Choose a **clean timestamp** predating corruption/ransomware/human error; the newest backup may already be tainted.
4. Identify post-clean-point transactions that will need replay or manual reconciliation.
5. When restoring multiple services, plan consistency and timestamp reconciliation.
6. Confirm sufficient keys, permissions, networking, quotas, capacity, and budget in the target region/zone.

### 6.1. Illustrative Periodic Schedule

| Activity | Suggested Cadence | Scope |
| --- | --- | --- |
| Job and failure alert checks | Daily or after each scheduled backup | Backup jobs, newest point, completion time, size |
| Catalog/retention audit | Weekly | Mandatory resources, missing/expired backups, key rights |
| File restore + checksum | Monthly on representative sample | OSS, ECS file backup, signed manifests |
| RDS PITR restore to isolation | Quarterly or by criticality | Time-point selection, business invariant queries, timing |
| End-to-end app drill | At least per system risk cycle | RDS + OSS + app + network/identity + smoke tests |
| Region/account failure drill | Per business DR plan | Cross-region backups, quotas, keys, DNS/cutover |
| Post-major-change test | Per change risk (e.g., engine upgrade or KMS change) | Verify impacted recovery paths |

Cadences above are **not Alibaba Cloud SLAs or standards**. Organizations must set frequencies based on data value, change rate, RPO/RTO, compliance, and risk appetite.

## 7. Safely Verifying and Restoring ECS/Cloud Disks

Alibaba Cloud ECS supports disk snapshots, and Cloud Backup provides protection and recovery workflows for related workloads. Per 2026 Alibaba Cloud guidance:

- Standard disk snapshots are **crash-consistent**: capturing writes flushed to disk while excluding data still in RAM; workloads needing stronger consistency require appropriate snapshot modes.
- Across multiple related disks, **snapshot-consistent groups** preserve point-in-time alignment as supported by requirements/features.
- Cloud Backup creates ECS backups supporting **restore original disk/instance** or **clone new disk/instance** per backup type and state; exact UI labels may vary by version.
- **Rolling back an original disk destroys all state after the backup point** and imposes prerequisites like stopping the instance. For testing, always prefer **cloning a new disk** rather than rolling back production disks.

### 7.1. Cloud Disk Restore Test Runbook

1. Pick a **lab ECS** snapshot/backup point; record ID, region, timestamp, disk type, encryption, and retention.
2. Create a **new disk from the snapshot** or use Cloud Backup `Clone` onto an isolated test ECS. Never click `Roll Back Disk` on a production disk.
3. Verify VPC/security groups, OS version, filesystem format, and mount permissions. On Linux, identify the new disk via `lsblk`/`blkid`—never assume it will always be `/dev/vdb`.
4. Mount read-only when inspecting; watch for filesystem journal replay and sensitive volumes.
5. Compare file listings, sizes, checksums, ownership, and key app data against trusted manifests.
6. If the volume holds a database or multi-disk dependencies, follow official engine/DB recovery workflows rather than just mounting and declaring consistency.
7. Save test logs and results, unmount cleanly, and delete test resources after sign-off.

A **read-only example on a Linux test host**, run only after verifying the exact disk/partition:

```bash
lsblk -f
# Example only: /dev/vdb1 verified as the cloned volume.
sudo mkdir -p /mnt/recovery-check
sudo mount -o ro,noload /dev/vdb1 /mnt/recovery-check
find /mnt/recovery-check -maxdepth 2 -type f | head -n 30
sudo umount /mnt/recovery-check
```

Depending on filesystem type, `noload` is not universally supported; pick mount flags suited to your filesystem to avoid unintended journal replay. Never run `fsck -y` automatically on the sole copy without first taking a snapshot/clone and preserving forensic evidence.

## 8. Testing PITR on ApsaraDB RDS for MySQL

**Point-in-time recovery (PITR)** restores a database to an eligible timestamp using a **full/data backup** plus log backups (e.g., MySQL binlogs). Alibaba Cloud RDS for MySQL docs confirm restoring a full instance to a **new instance** from a backup set or a timestamp inside the usable window. PITR requires log backups and meets specific edition/version/storage conditions.

> **Important:** never treat "RDS backs up automatically" as proof PITR is enabled and retaining logs far enough back. Inspect data backup schedules, log backups, retention, available recovery time ranges, and permissions to provision new instances for your exact engine/edition.

### 8.1. Rehearsing RDS Restore to a New Instance

1. In the RDS Console, choose the right region and test instance, then open **Backup and Restoration**.
2. Confirm a completed data backup and valid log backups exist. Inspect the **available recovery time range** rather than assuming any timestamp works.
3. Record `target_time` in UTC selected prior to the simulated fault; avoid restoring to an already corrupted time.
4. Choose full-data restore to a **new instance** instead of touching production; configure VPC/vSwitch, security whitelist, engine/storage/instance type, permissions, and required settings.
5. Wait for the restore job to finish; log start/end times, DB size, version, new instance ID, and incurred cost.
6. Connect with **test credentials** inside an authorized VPC; never open public DB endpoints just for test convenience.
7. Run checks on schema, tables/indexes, constraints, record counts, transactions, foreign keys, and business invariants.
8. Boot a schema-compatible test `order-api`, running smoke/integration tests in an environment holding only authorized data.
9. Verify the latest readable transaction timestamp, calculate measured RPO, and log when the API became ready to evaluate RTO.
10. After sign-off, clean up the RDS clone, VPC/SGs, and test secrets per process; leave production backups untouched.

Never assume creating a new instance is free: cloned/restored instances immediately incur compute/storage/network charges per configuration.

### 8.2. SQL Reconciliation

Assume tables `orders`, `order_items`, and `payments` in a test DB, using **read-only** queries:

```sql
-- Check row count and timestamp span against recovery point.
SELECT COUNT(*) AS orders_count,
       MIN(created_at) AS first_order,
       MAX(created_at) AS last_order
FROM orders;

-- Counts grouped by status.
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY status;

-- Find orphan items lacking a matching order (if no FK enforced).
SELECT COUNT(*) AS orphan_items
FROM order_items i
LEFT JOIN orders o ON o.id = i.order_id
WHERE o.id IS NULL;

-- Compare amount sums and transaction counts where statuses align.
SELECT COUNT(*) AS payments_count,
       SUM(amount) AS amount_sum
FROM payments
WHERE status = 'COMPLETED';
```

Table and column names are **lab schema examples**, not default RDS structures. A bare `COUNT(*)` proves little: a backup missing 200 orders still returns a valid count. Compare against **previously recorded baselines**, ledger/event IDs, payment gateway records, or defined business invariants.

If snapshots came from live traffic, compare only records expected to exist **prior to the safe backup timestamp**—never diff directly against live production counts and call the delta corruption.

### 8.3. Rules for Running MySQL CHECK TABLE

When using `CHECK TABLE` or deep integrity checks, account for engine, features, DB size, and load, as scans can generate heavy I/O. Run heavy checks only on an **isolated restored instance** or inside approved maintenance windows—never scan all of production arbitrarily. Cross-check results with engine logs and official recovery procedures.

## 9. OSS: Versioning, CRC64, Replication, and Object Recovery

OSS offers protections such as versioning, server-side encryption, cross-region replication, and retention/WORM policies when supported and properly enabled. Each addresses different threats.

| Measure | Effect | Cannot Replace |
| --- | --- | --- |
| Versioning | Keeps old object versions for accidental overwrite/delete recovery | Independent backup when account/role is compromised and versions deleted |
| Cross-region replication (CRR) | Places object copies in another region per replication policy | Complete protection against replicated deletes/corruption |
| Server-side encryption (SSE/KMS) | Protects data at rest | Misgranted object permissions or attacker decrypt rights |
| CRC64 | Verifies data transmission integrity | Cryptographic proof against deliberate tampering |
| Object Lock / WORM | Blocks object edits/deletes during retention when supported | System-wide consistency and app recovery verification |
| Backup/export to isolated store | Creates copies separated by policy/permissions/failure domain | Restore drills, key preservation, and lifecycle control |

**Support caveat:** object-level ObjectWorm policies were described by Alibaba Cloud as an **invitation-only** feature in 2026 documentation; do not assume default availability across every account. Bucket-level WORM and object-level policies carry distinct constraints/immutability rules. Review legal, cost, and expiration mechanics before enabling irreversible retention.

### 9.1. Testing OSS Object Restoration

1. Create a non-sensitive test object; record `bucket`, `key`, `versionId` (if versioning is enabled), `Content-Length`, source-computed checksum, and timestamp.
2. Download the saved copy to a test host; compare size, checksum/trusted manifest, metadata, MIME type, and access rights.
3. Simulate overwrite/deletion on the **lab object**; pick an older version to restore—never test on production objects.
4. If using CRR, inspect replication status and readability in the destination region; measure replication lag if needed.
5. For KMS-encrypted objects, verify reading with an authorized test role and confirm out-of-scope roles receive AccessDenied.
6. Verify application URLs/access to the restored bucket and reconcile with `orders/attachments` rows in RDS.

**Never treat ETag as an object's MD5 in all cases**: multipart uploads and certain encryption/processing modes alter ETag semantics. Prefer dedicated checksums/manifests alongside CRC64 where metadata applies and security requires.

## 10. Recovering Applications on ACK: Data Alone Is Not Enough

An ACK application usually holds no critical state inside container images/Pods; data lives in RDS/OSS/PersistentVolumes, configs in Git/Helm/Kustomize/IaC, and secrets in KMS/Secret Manager. Restoring the DB alone without rebuilding identity and networking yields no working system.

**Required inventory** for `order-api`:

- Source revisions or image digests stored in Container Registry (ACR) and artifact registries.
- Manifests/Helm charts/Kustomize overlays, ConfigMaps, environment settings, namespaces, and Services/Ingresses/ALBs.
- RAM workload identities, secret references, KMS keys/policies, TLS certificates.
- VPC/vSwitches, security groups, network policies, private endpoints to RDS/OSS.
- Which PersistentVolumes/PersistentVolumeClaims hold critical data, and backups/restores matching each volume type.
- Which queue/cache states are rebuildable versus replayed from durable stores.
- SLS/ARMS/CloudMonitor alerts, logs, and operator identities used during DR.

### 10.1. Recovering in a DR Namespace or Cluster

1. Prepare a dedicated cluster/namespace or authorized DR environment isolated from production traffic and resources per network policy.
2. Provision networking/IAM via reviewed IaC; avoid assigning full production admin credentials to drill environments.
3. Restore fresh RDS and needed objects/files/PVs; verify data.
4. Deploy the compatible app image/config version pointing dependencies to **test targets**.
5. Prevent workers/event consumers from triggering real side effects: block emails, payment charges, webhooks, cron jobs, or production queues.
6. Run health checks, smoke tests, contract tests, invariant queries, and light load tests; inspect logs/traces.
7. If targeting end-to-end DR, simulate traffic cutover in the lab and time when live switchover becomes viable.
8. Document remaining manual steps (DNS, secret rotation, routes, certificates) and their impact on RTO.

**Never copy sensitive production data casually into lower-privilege environments.** If real data is required for validation, enforce approved justification, masking, access controls, and retention. Better yet, use lab datasets with known business checkpoints or isolated restores lacking unintended egress.

## 11. Periodic Recovery Drill Runbook

A runbook must let on-call staff **execute it without the original author present**, without relying on tribal memory, and include a fallback plan if restore fails.

### 11.1. Before the Drill (Prepare)

1. Choose a **scenario**: dropped RDS table, corrupted ECS disk, lost OSS object, zone outage, or region loss.
2. Confirm scope, backup inventory, RPO/RTO, authorized datasets, and success criteria.
3. Assign **Drill Lead**, Backup Owner, Restore Operator, Validator, Security Reviewer, and Scribe (roles can combine in small labs).
4. Open a change ticket, configure data safeguards, cost caps, time/region limits, and authorized lab resources.
5. Check quotas, STS/RAM roles, cross-account/cross-region permissions, KMS keys/secrets, storage capacity, and networking.
6. Prepare health/business tests, trusted checksum manifests, and pre-backup baselines.
7. Synchronize UTC clocks; confirm log/audit destinations and post-drill cleanup plans.

### 11.2. During the Drill (Execute)

```mermaid
flowchart TD
    A[Pick scenario + clean point] --> B[Check backup catalog and permissions]
    B --> C[Provision isolated restore environment]
    C --> D[Restore RDS/ECS/OSS/PVs]
    D --> E{Jobs complete?}
    E -->|No| F[Log error, triage, try approved fallback]
    F --> B
    E -->|Yes| G[Verify checksums and DB consistency]
    G --> H{Data valid?}
    H -->|No| I[Mark drill failed, preserve evidence]
    H -->|Yes| J[Deploy app/network/identity]
    J --> K[Smoke + business tests + SLO]
    K --> L[Calculate RPO/RTO, report]
```

Log UTC milestones `T0...Tn`:

| Milestone | Description | Role |
| --- | --- | --- |
| `T0` | Simulated time customer/application impact starts | Drill Lead |
| `T1` | On-call receives incident/drill and begins action | Scribe |
| `T2` | Backup point selected and permissions/consistency verified | Backup Owner |
| `T3` | RDS/disk/OSS restore begins | Restore Operator |
| `T4` | Restore jobs finish | Restore Operator |
| `T5` | Data/manifest checks and business invariants PASS | Validator |
| `T6` | App ready for test traffic; synthetic transactions PASS | App Owner |
| `T7` | DR cutover (if in scope), recovery verified | Drill Lead |

If only data restore is tested without running the application, **never report system-wide RTO**. Report `Data Restore Duration` and note which steps were not rehearsed.

### 11.3. After the Drill (Review)

- Compare target RPO/RTO against measurements, stating untested steps and uncertainty.
- Prioritize findings: missing RAM rights, expired keys, failed jobs, low quotas, checksum mismatches, failed invariants, missing runbook steps, etc.
- Assign action items with owners, deadlines, acceptance criteria, and verification tests.
- Archive evidence, update inventories/manifests, and revise IaC/runbooks through code review.
- Clean up cloned RDS/ECS instances, disks, lab OSS objects, networks, logs, and temporary roles/secrets; inspect billing afterward.
- Schedule immediate retests for failed checks instead of waiting for the next cycle.

## 12. Sample Verification Checklist and Evidence

### 12.1. Pre-PASS Checklist

- [ ] Backup point is fresh enough and within active retention.
- [ ] Zero mandatory resources/datasets excluded from backup scope.
- [ ] Credentials/RAM/KMS remain usable with least-privilege rights.
- [ ] Restore ran in an isolated environment without overwriting production.
- [ ] Jobs completed and restored data is readable.
- [ ] Hashes/sizes/metadata match a trusted manifest (where applicable).
- [ ] Database schema, foreign keys, row counts, and business invariants pass.
- [ ] OSS objects and corresponding RDS rows match.
- [ ] Spring Boot/ACK API and dependencies boot and process test transactions.
- [ ] Queues, batch jobs, webhooks, and live side effects are isolated.
- [ ] RPO/RTO calculated accurately from business milestones, not job duration alone.
- [ ] Test results, issues, owners, and action items recorded for review.
- [ ] Cost-incurring drill resources cleaned up afterward.

### 12.2. Report Template

```text
Drill ID:                DRILL-2026-11-29-01
SERVICE_NAME:            CLOUD_PROVIDERS_ALIBABA
Scenario:                <RDS PITR / ECS disk / OSS object / region loss>
Business service:        order-api
Data owner / Drill lead: <role or team>
Region/source:           <region/account>
Restore destination:     <isolated region/account/VPC>
Backup point IDs:        <non-sensitive IDs, version IDs>
Backup start/end (UTC):  <...>
Target clean point (UTC):<...>
RPO objective:           <minutes>
RTO objective:           <minutes>
Business incident T0:    <UTC>
Restore job T3/T4:       <UTC>
Verified recovery T6/T7:<UTC>
Observed RPO:            <minutes, what data missing>
Observed RTO:            <minutes, steps included>
Integrity results:       <hashes/sizes/counts/invariants>
Application tests:       <PASS/FAIL and evidence>
Security checks:         <network, RAM, KMS, masking>
Gaps and failures:       <description + evidence>
Action items:            <owner, deadline, acceptance criteria>
Costs and cleanup:       <clone instances, disks, OSS, network>
Overall outcome:         PASS / PARTIAL / FAIL
```

`PARTIAL` fits when file restore passes yet app recovery was omitted or cross-region testing was skipped; never paint everything green just because backup jobs succeeded.

## 13. Integrated Exercise: RDS + OSS + Spring Boot

**Lab goal:** prove a backup at a pre-selected point can reconstruct order data and attachments, boot the test app, measure RPO/RTO, and verify security.

### Part A — Establish a Verifiable Baseline

1. In test RDS, create a set of `orders`/`order_items` and attached OSS documents containing **zero real personal data**.
2. Generate a list of order IDs, object keys, and checksums for representative files; store the manifest in a trusted location **separate** from the backup under test.
3. Record a business checkpoint (e.g., last confirmed order ID, order count/total amount).
4. Confirm RDS data/log backups and matching OSS versions exist; verify retention.

### Part B — Simulate an Incident Without Harming Production

Choose one approach:

- **Tabletop:** simulate an accidental deletion at 14:00Z, select PITR point 13:55Z, without actually deleting anything.
- **Isolated lab:** seed test data, intentionally alter/delete one object or row strictly inside the test environment, then restore from the recorded point.

Never execute `DELETE`/`DROP` on production RDS to test recovery.

### Part C — Restore into an Independent Environment

1. Restore RDS to a new test instance via backup/PITR.
2. Recover OSS objects from versions or backups matching the clean timestamp.
3. Verify record counts, checksums, and consistency between metadata records and existing objects.
4. Deploy a compatible `order-api` build in a test ACK namespace pointed at test RDS/OSS.
5. Block all production consumers/webhooks/payments; enable secret-free auditing/logging.

### Part D — Business Validation

Run checks:

- Fetch order details prior to the restore point and confirm accurate fields.
- Verify all sample attachments download with matching sizes and checksums.
- Confirm zero orphan items/records and accurate totals.
- Verify app credentials can read test RDS/OSS while unauthorized principals are denied.
- Verify `/actuator/health/readiness` or health endpoint reports Ready and business APIs handle test requests.
- Record recovery time **after** business tests PASS.

### Part E — Conclusion and Resource Cleanup

Compute measured RPO from the last preserved transaction to the loss point, and RTO from `T0` to `T6/T7` per scope. On failure, never alter metadata to force a pass; log defects, plan reviewed fixes, and schedule a retest. Delete cloned RDS, ECS/disks, lab OSS objects, pods, and test secrets, then confirm billing for test compute stopped.

## 14. Cost and Security Optimization During Drills

| Issue | Mitigation |
| --- | --- |
| RDS restores incur compute/storage | Choose pay-as-you-go/lab sizing, limit lifespan, clean up after sign-off |
| Cloud disks/snapshots inflate costs | Monitor snapshot retention, cloned disks, and images; delete unused test disks |
| OSS versioning/CRR adds storage | Manage lifecycle/retention with review; budget per-version and replication traffic costs |
| Backups/logs retained too long | Separate mandatory audit records from operational logs; tune retention per policy |
| Overly broad IAM "for fast restores" | Use dedicated drill RAM roles, explicit short TTLs, audit all changes |
| KMS keys unavailable at DR site | Verify key availability/decrypt rights at target before incidents occur |
| Real data leaks into lab | Enforce masking, network isolation, deny public endpoints, restrict human access |
| Drills disrupt production | Always **restore to new resources**; separate VPCs/accounts where suitable with guardrails |

**Pricing and feature availability vary by region, edition, disk type, and billing mode.** Never assume a free restore job means **new RDS instances, ECS disks, network egress, snapshots, or OSS clones** are free. Set budgets and automate cleanup reminders for owners.

## 15. Common Issues and Troubleshooting

| Symptom | Likely Cause | Investigation Step |
| --- | --- | --- |
| Backup says Success, files missing | Scope excludes newly added paths/volumes | Reconcile inventory vs. backup scope |
| Cannot restore RDS to exact time | Missing matching full backup, log backup off/expired | Check recovery time range and backup logs |
| Hash mismatch after restore | Wrong backup timestamp, transfer corruption, stale manifest, tampered data | Check source/target versions and trusted manifest |
| Restored ECS disk fails to mount | Incompatible filesystem/partition/RAID or crash-consistent snapshot | Clone again, check group/app-consistency, read-only forensics |
| RDS table opens, business data wrong | DB/OSS at mismatched points, missing/replayed events | Reconcile transactions, objects/versions, outbox/queues |
| Cannot read restored OSS | Wrong RAM/OSS policy, KMS Decrypt, or bucket/prefix | Check roles, key access, endpoints, version IDs |
| App fails despite restored DB | Missing config/secrets/DNS/ACR/namespace or incompatible image | Inspect IaC revision, GitOps, readiness, logs |
| Actual RTO misses target | Quota waits, network build, slow restore, manual steps | Time each phase; pre-build DR foundations/capacity |
| Target DR region backups unusable | Cross-region backup off or copies not ready | Inspect destination copies and run separate cross-region tests |
| Drill causes live side effects | Production workers/webhooks/payments unisolated | Halt test flow immediately, audit impact, fix runbook |
| Ongoing charges post-drill | Uncleaned RDS/ECS/OSS clones and snapshots | Inventory by tags/IDs and clean up with approval |
| Restored infected backup | Picked latest backup instead of clean point | Pinpoint fault onset, choose older backup, verify |

## 16. Design Mistakes to Avoid

1. **Seeing green backup jobs and claiming recoverability:** lacks restore verification and business correctness checks.
2. **Skipping drills out of fear of production impact:** restore/clone into isolated environments using lab data and guardrails.
3. **Confusing HA/replication with backups:** deletes/corruption propagate to replicas.
4. **Assuming disk snapshots are DB-consistent by default:** snapshots are typically crash-consistent and miss memory buffers.
5. **Rolling back production disks just to test:** risks losing live data and causing outages.
6. **Equating RPO with backup schedule:** actual RPO depends on the last restorable backup/log and business checkpoints.
7. **Equating RTO with restore job duration:** omits networking, apps, permissions, cutover, and verification.
8. **Comparing checksums against a manifest generated from the restored copy:** proves nothing against original data.
9. **Treating OSS ETag as absolute MD5:** multipart uploads and other behaviors break that equivalence.
10. **Failing to back up the path to the system:** missing IaC, ACR images, secrets, RAM roles, or KMS keys.
11. **Restoring DB without reconciling OSS/queues:** transactions lack files or duplicate side effects.
12. **Exposing restored RDS publicly for test convenience:** breaks isolation and risks leaks.
13. **Keeping all copies in one failure domain:** leaves no plan for account/region disasters.
14. **Leaving drill resources uncleaned:** compute, storage, and networking keep billing.
15. **Not turning failures into owned action items:** future drills repeat the same breaks.

## 17. Self-Check Questions

1. Why does a backup job reporting `Succeeded` not guarantee an application can recover?
2. How do snapshots, replication, HA, and backups differ under accidental data deletion?
3. Incident at 14:00Z, restored backup preserves up to 13:55Z, last transaction at 13:59Z: what is the estimated time loss, and what else needs checking?
4. Why must RTO measure until business APIs serve requests, not merely when the RDS restore job finishes?
5. How does a crash-consistent-only ECS snapshot affect a multi-volume database app?
6. When should you use snapshot-consistent groups or application-consistent backups?
7. How do you prove a restored object's checksum genuinely matches the trusted original?
8. Why does CRC64 detect transmission corruption without stopping intentional tampering?
9. Which backup types does RDS MySQL need for PITR? What happens if log backups expire?
10. How do you prevent a restored DB from pointing to missing or overwritten OSS objects?
11. Why can restoring both RDS and ACK apps still fail DR if KMS keys/roles are missing?
12. How should cross-region/cross-account drills be structured to prove recoverability without touching production?
13. If a drill tested only file restoration without starting the app, should the report state "System-wide RTO PASS"?
14. What costs accrue during a restore drill even when serving zero customer traffic?
15. After a drill exposes missing backup read permissions, what makes an action item acceptable to close?

## 18. Official References

- [Alibaba Cloud ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview): snapshots, retention, and recovery usage.
- [Alibaba Cloud ECS — Manually create a single snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot): crash consistency and cases requiring application consistency.
- [Alibaba Cloud ECS — Roll back a disk with a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/roll-back-a-disk-by-using-a-snapshot): rollback conditions and risk of losing post-snapshot data.
- [Alibaba Cloud Cloud Backup — Restore a disk](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-a-disk): cloning a disk vs. rolling back the original disk.
- [Alibaba Cloud Cloud Backup — Back up an ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): backup prerequisites and ECS snapshot model.
- [Alibaba Cloud RDS for MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance): restoring to a new instance, backup sets, and PITR.
- [Alibaba Cloud RDS for MySQL — Log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature): binlogs, retention, and point-in-time recovery conditions.
- [Alibaba Cloud OSS — Check CRC-64 data transmission integrity](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64): CRC64 and usage limits.
- [Alibaba Cloud OSS — Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview): versioning and replication.
- [Alibaba Cloud OSS — Object-level retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/object-level-retention-policy-object-worm): ObjectWorm prerequisites and constraints.
- [Alibaba Cloud ACK](https://www.alibabacloud.com/help/en/ack/): Kubernetes workloads, state, and environment management.
- [Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/): recovery access permissions and credentials.

**Key takeaway:** the goal of backups is not stockpiling copies, but **restoring accurate data and services within RPO/RTO bounds**. On Alibaba Cloud, verify jobs and catalogs, checksums/consistency, ECS/RDS/OSS restores, RAM/KMS rights, and ACK apps; rehearse in isolated environments, capture objective evidence, time from the business perspective, and fix every discovered failure immediately.
