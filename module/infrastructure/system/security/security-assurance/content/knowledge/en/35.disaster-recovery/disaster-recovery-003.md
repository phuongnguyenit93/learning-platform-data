# Backup Strategy: Designing a Recoverable and Verifiable Backup Strategy

## 1. What Is a Backup Strategy?

A **backup strategy** is the set of decisions defining **which data must be protected, how copies are created, where they are stored, for how long, how they are protected against loss or tampering, and how data is restored to support business operations within committed limits**. A complete strategy encompasses technology, schedules, retention policies, identities and access permissions, encryption key protection, monitoring, recovery procedures, testing, and the responsibilities of each team.

In the **Disaster recovery** chapter of the **SECURITY_SECURITY_ASSURANCE** module, backups represent a critical group of controls supporting data availability and integrity during infrastructure failures, human errors, attacks, or disasters. The course focuses on **evidence-based assessment demonstrating that the system meets security objectives**, from risk analysis and requirements to security controls, testing, auditing, and finding remediation. Consequently, a backup strategy must prove **successful restoration in required scenarios**, rather than merely providing screenshots saying "backup job succeeded."

For example, an application stores orders in a PostgreSQL database. The backup job completes daily at 01:00. If the database fails at 23:50, the latest backup may force the business to reconstruct nearly an entire day of transactions. When the business requires at most 15 minutes of data loss, daily backups alone are insufficient. The strategy may require continuous transaction log archiving (WAL), point-in-time recovery checkpoints, isolated copies, and order reconciliation tests.

After this lesson, learners can:

- Distinguish **backup, snapshot, replication, high availability, and disaster recovery**.
- Choose backup methods suited to data types, RPO/RTO, threats, and resources.
- Design backups resilient against accidental deletion, privilege compromise, and ransomware.
- Establish schedules, retention policies, integrity checks, restore testing, and monitoring.
- Build evidence to evaluate backups as a **security control** within a security assurance program.

## 2. Placing Backups in the Disaster Recovery Picture

A backup strategy is one component of **disaster recovery (DR)**. DR also covers target infrastructure, application configurations, access permissions, networking, DNS, encryption keys, recovery order, personnel, communications, and post-recovery operational verification.

| Concept | Purpose | What It Does Not Automatically Guarantee |
|---|---|---|
| **Backup** | Maintain independent copies or recovery points to retrieve data | Applications running again on time |
| **Snapshot** | Capture point-in-time state, typically supporting fast creation/restoration | A truly independent copy isolated from the source account, device, or repository |
| **Replication** | Synchronize data to a target system to improve availability and reduce switchover time | Preserving good data when the source is deleted or encrypted; errors can be replicated |
| **High availability (HA)** | Reduce downtime when a component fails | Recovering data prior to accidental deletion, logical corruption, or malware |
| **Business continuity (BC)** | Maintain business operations at required levels, including alternative operating modes | Automatically providing backups or technical recovery |
| **DR plan** | Coordinate system and data recovery after severe disruption | Meeting objectives if untested or missing dependencies |
| **Backup verification** | Check that copies exist, are complete, and are usable | Concluding the entire system has safely recovered for business |

**Replication and backups usually must work together.** If a user accidentally drops a database table and the delete command immediately syncs to the replica, the replica can suffer the same logical corruption. A point-in-time copy from before the event enables recovery; that capability is trustworthy only when backups are isolated from faults or privileges capable of destroying the source.

Similarly, a "snapshot" feature may store data internally within the same storage array and be lost along with the device. To count as an independent safeguard, you must verify **physical location or failure domain, deletion permissions, metadata storage, export/restore capability, and independence from the original volume**.

## 3. Starting from Business Impact Analysis and Data Requirements

The strategy must be built from **Business Impact Analysis (BIA)** and risk assessment. Business teams identify disruption impacts and data needing protection; engineering teams evaluate fulfillment options, residual risks, and real-world recoverability.

Key terms:

- **RPO — Recovery Point Objective:** the target limit on how far back a recoverable data point may lag relative to the disruption milestone. For example, a 15-minute RPO means the goal is not to recover to a data state older than 15 minutes within the defined scenario.
- **RTO — Recovery Time Objective:** the target duration to restore a **defined operational capability** after the disruption milestone. RTO does not end merely when a server boots if customers still cannot use the service.
- **MTPD — Maximum Tolerable Period of Disruption:** the maximum outage duration whose consequences remain acceptable per business impact assessment.
- **MBCO — Minimum Business Continuity Objective:** the minimum service level required during a disruption, which may be lower than normal capacity.

Remember that **RPO does not equal backup frequency**. Running a backup every 15 minutes when transfer and verification take 7 minutes, jobs occasionally fail, or related data components do not share a consistent point does not prove a 15-minute RPO. Similarly, having the latest copy does not prove a 2-hour RTO if accessing encryption keys, downloading data, starting systems, and reconciling take 5 hours.

Example requirements table for **a hypothetical system**:

| Operation / Data | Required RPO | Required RTO | Business Acceptance Criteria |
|---|---:|---:|---|
| Orders and payments | 5 minutes | 2 hours | Orders are not lost or erroneously duplicated; payment gateway reconciliation passes |
| Customer profiles | 1 hour | 4 hours | Accessible and updatable with proper permissions; data uncorrupted |
| Regenerable internal reports | 24 hours | 24 hours | Regenerated or restored with accurate content to an acceptable point |
| Infra/IaC config and secret metadata | Per approved changes | Aligned with system recovery sequence | Environment rebuilt and permissions securely assigned |
| Audit logs for investigation | Per retention obligations and investigation scenarios | Retrievable when investigation is needed | Data complete, intact, and with provable provenance |

These durations are illustrative only, not legal mandates or default standards. Each data category must have a **business owner, technical owner, scope, requirement version, and approval evidence**.

### 3.1. Classifying Data Before Selecting Tools

Data groups requiring separate evaluation:

1. **Transactional data:** consistency relationships, event ordering, recovery points, replay or reconciliation capability.
2. **Files and objects:** versioning, metadata, ACLs, paths, deletion states, and access permissions.
3. **Infrastructure configuration:** IaC, policies, DNS, certificates, dependencies, and parameters not regenerable from code.
4. **Secrets and encryption keys:** mechanisms to restore access while protecting keys; plaintext secrets should not be placed in ordinary backups.
5. **Logs and evidence:** timelines, retention, integrity, forensic usability, and data protection obligations.
6. **SaaS data:** provider responsibility scope, export/restore limits, quotas, versioning, and recovery testing.

**"Having database backups" does not mean "the service can be restored."** Applications may also need blobs/objects, queue state, configs, IAM, certificates, keys, and third-party data. The backup catalog must link each component to **business processes and dependencies**.

## 4. Backup Methods and Trade-offs

### 4.1. Full Backup

**Full backup** creates a complete copy of the dataset in scope. It generally simplifies restoration because fewer dependent components are needed to recover. Conversely, read time, transfer time, and storage consumption can be high.

Appropriate when datasets are small, change infrequently, have ample backup windows, or require independent milestones for testing. Jobs labeled "Full" must be inspected: some tools create a *synthetic full* assembled from existing copies.

### 4.2. Incremental Backup

**Incremental backup** typically captures changes since the previous backup point in the chain. After one full backup, smaller, faster, and less storage-intensive incrementals can follow.

During restoration, depending on design and product, the full backup plus related incrementals may be required, or the tool may reassemble the chain. If **a required link in the chain is corrupted** or the catalog is lost, target data may fail to restore to the needed point. Therefore, besides testing individual incremental files, test **full-chain restoration**.

### 4.3. Differential Backup

**Differential backup** stores changes since the latest full backup. Each differential's size can grow until the next full backup. Restoring typically requires the full backup and a single suitable differential, making it simpler than multi-step incrementals, though storage cost and backup duration may be larger.

### 4.4. Synthetic Full and Incremental-Forever

Some products build a **synthetic full** by combining existing backup components without re-reading the entire source. This reduces source system load but relies heavily on the catalog, metadata, target repository, and assembly logic. The mechanism does not automatically make copies independent from faults or deletion in the repository.

### 4.5. Snapshots and Continuous / Point-in-Time Recovery

- **Snapshots** are useful for rapid rollback or creating consistent points; however, verify failure domain boundaries, dependency on source volumes, and offsite exportability.
- **Continuous data protection (CDP)** or archiving **transaction logs** allows selecting recovery points closer to the fault time, depending on the system.
- Database **point-in-time recovery (PITR)** may require a base backup plus a continuous chain of WAL/binlog/transaction logs up to the target timestamp. If logs are missing or incompatible with the base backup, the desired recovery point may be unachievable.

| Method | Common Benefits | Risks to Verify |
|---|---|---|
| Full | Simpler recovery, fewer chain dependencies | High storage consumption, backup duration, and retention cost |
| Incremental | Fast backups, reduced change storage | Chain, catalog, and per-part integrity dependencies |
| Differential | Recovery typically needs fewer steps than chained incrementals | Later differentials can swell with changes |
| Synthetic full | Reduces read load on source systems | Dependent on processing and metadata in the backup repository |
| Snapshot | Fast rollback point, suitable for certain workloads | May share failure domain and deletion permissions with source data |
| PITR / CDP | Reduces data loss lag, enables specific target timestamps | Complexity around log shipping, continuity, and application alignment |

No single method fits every source. A strategy often **combines multiple methods**, even per table type, bucket, workload, or business group.

## 5. Consistency: Backing Up Files Does Not Guarantee Backing Up the Application

A backup can exist with valid checksums yet **fail to restore a consistent business state**. This is common in databases and distributed systems.

Distinguish consistency levels:

- **Crash-consistent:** reflects a state equivalent to sudden machine power loss, requiring application/database crash recovery on startup.
- **Application-consistent:** coordinates with the application or database to ensure a valid recovery point per system mechanics.
- **Business-consistent:** multiple related components hold a state usable by the business, including orders, payments, queues, objects, and reconciliation data.

Simultaneous snapshots of multiple volumes do not by default achieve consistency across **payment services, databases, and message queues**. Define transaction boundaries, idempotency, replay capabilities, and restoration ordering.

Example with PostgreSQL:

1. Create a **base backup** using PostgreSQL-supported mechanisms or compatible tools, ensuring required metadata is saved.
2. Capture and archive **WAL continuously** if PITR is required; monitor lag, missing segments, storage errors, and checkpoint timing.
3. Protect both the base backup and WAL from the same failure domain or dangerous deletion permissions.
4. Test restoring to an isolated instance at a specific timestamp, then query and verify business data.
5. If the application has external integrations outside the database, reconcile transactions to prevent erroneous replay or duplicate processing.

This example illustrates principles; exact commands and sequences depend on PostgreSQL version, backup tooling, standby architecture, and operational policy. There is no basis to conclude "saving WAL automatically achieves a 5-minute RPO" without verifying the log chain and real lag.

### 5.1. Catalogs and Metadata Are Part of Recoverability

Backups may rely on a catalog to know which points exist, which copies depend on others, where keys reside, key versions, snapshot metadata, or object mappings. The strategy must protect and test **the ability to rebuild or restore the catalog**.

Especially with **incremental-forever** systems, if the catalog is corrupted or deleted, assembling copies and locating recovery points may be slow or impossible. Exercises should test scenarios where the primary catalog is unavailable, rather than just clicking "Restore" in an active UI.

## 6. Protecting Backups Against Security Risks

Backups are high-value targets in many attack scenarios. If an attacker can delete or encrypt all backups, the strategy exists only on paper.

| Scenario | How Backups Can Fail | Controls to Evaluate |
|---|---|---|
| **Ransomware** | Encrypts source data and deletes/encrypts backup repository | Isolated copies, appropriate immutable/offline copies, anomalous deletion monitoring |
| **Admin account compromise** | Attacker edits schedules, disables jobs, shortens retention, deletes backups | Privilege separation, MFA, least privilege, approval for sensitive changes |
| **Storage failure or site loss** | Production and backups in the same location are affected together | Region/site or failure-domain separation, offsite copies |
| **Operational mistake** | Accidentally deleting buckets, skipping backups, overwriting good backups | Versioning, recycle/retention where appropriate, alerts, and recovery procedures |
| **Silent source data corruption** | New backups also capture corrupted data | Multiple recovery points, logic checks, clean data tests |
| **Loss of encryption keys/KMS** | Ciphertext remains but cannot be decrypted | Key recovery procedures, permission controls, authorized decrypt tests |
| **Backup exposure** | Customer data and secrets accessed or exfiltrated | Encryption, access restrictions, auditing, minimizing sensitive data |
| **Data sync error** | Replicas synchronize accidental deletions | Multi-point retention, independent backups, PITR |
| **Service provider failure** | Unable to download or restore from dependent platform | Export/restore tests, fallback options, contract review |

For backups, distinguish **availability, integrity, and confidentiality**. Backup vaults hold highly sensitive data; fast restoration does not mean good data protection if every administrator can download copies containing customer information.

### 6.1. The 3-2-1-1-0 Rule as a Self-Check

A common heuristic is **3-2-1-1-0**:

- **3** copies of data per defined counting rules, typically including production and at least two backup copies.
- **2** different media types or storage mechanisms to reduce correlated failures.
- **1** copy in another location or failure domain.
- **1** **offline or immutable** copy strong enough for the threat model.
- **0** **undetected** errors via backup verification and restore tests.

This is a **guiding principle**, not a security certification or legal mandate. Three copies in the same cloud account under a single admin key authorized to delete all of them may still share a common failure. A copy marketed as "immutable" is not automatically safe if a privileged account can alter policies, delete decryption keys, or hijack lifecycle controls.

Assess based on the actual **failure domain and control plane**: accounts, organizations, regions, IAM roles, KMS keys, networks, backup management systems, providers, and approvers.

### 6.2. Offline, Air Gap, and Immutable

- **Offline copy:** a copy disconnected from potentially compromised systems during its retention period. Requires controlled procedures for reconnecting, checking, updating, and restoring.
- **Air gap:** a defined level of network/operational isolation; "behind a firewall" or "in another cloud account" does not automatically constitute an air gap.
- **Immutable / WORM:** data cannot be modified/deleted before the protection timestamp per platform capabilities and configuration. Must inspect enforcement mode, object/version scope, override operations, retention locks, and admin permissions.

Never promise "undeletable under all circumstances": depending on technology, risks may still include **key loss**, whole-account deletion under certain conditions, provider bugs, root/highest-privilege compromise, or retention expiration. Assurance documentation should state **which actions are resisted and under which verified conditions**.

## 7. Sample Architecture: Separating Backups from Production Failure Domains

```mermaid
flowchart TD
    A["Production: app, DB, object storage"] --> B["Backup agent / database-aware export"]
    B --> C["Monitored backup orchestration"]
    C --> D["Fast recovery tier, short retention"]
    C --> E["Separated, offsite backup vault"]
    E --> F["Policy-based offline/immutable copy"]
    G["Security / Audit monitoring"] -.-> C
    G -.-> E
    D --> H["Isolated restore lab"]
    E --> H
    F --> H
    H --> I["Verify data, apps, evidence"]
```

The diagram is a conceptual organization, not a requirement that every organization use exactly three repositories. Design clearly:

1. **Data plane:** where backup data resides, which versions are kept, integrity check mechanisms, and storage tiering.
2. **Control plane:** who creates jobs, alters schedules, deletes objects, changes retention, silences alerts, or swaps encryption keys.
3. **Identity boundary:** if a production account is compromised, does it retain rights to delete protective copies? Are dedicated backup accounts and controlled restore rights in place?
4. **Encryption boundary:** where do KMS keys reside, can decryption occur if primary production or IAM is down, and who can rotate or destroy keys?
5. **Recovery boundary:** is there an isolated environment with adequate networking, DNS, secrets, software, capacity, and test data for secure restoration?
6. **Evidence boundary:** who can access backup logs, restore results, change history, and approvals, especially if the source system is compromised?

Storing backups offsite is necessary for certain scenarios, but must account for **network latency, accessibility, data residency rules, and storage obligations**. "Offsite" adds value only when location and control privileges are genuinely separated from the disruption cause under consideration.

## 8. Designing Backup Schedules Around RPO, System Load, and Consistency

Schedule design should flow from requirements to implementation:

1. Select **RPO** per data group based on BIA.
2. Choose mechanisms supporting recovery point creation: full, incremental, log shipping, snapshots, PITR, or a combination.
3. Account for **backup write latency, offsite transfer, verification, metadata sync, and failed job states**.
4. Schedule considering peak hours, resource limits, consistency protection, and application impact.
5. Alert when **the age of the latest usable recovery point approaches the RPO limit**, not merely on job failures.
6. Test restores right at boundary timestamps and simulate losing one or more backup cycles.

For example, a workload needs a 15-minute RPO but only runs a successful backup every 15 minutes with a 10-minute transfer time. If production fails right before the new copy completes, the **confirmed recovery point** may be older than the objective. The strategy must adjust mechanisms and buffer for latency rather than simply setting a 15-minute cron.

For continuously changing data, define the **effective backup timestamp** based on the consistently recoverable checkpoint/transaction rather than when the job started or finished. Those two timestamps can differ substantially.

## 9. Retention: How Long, Which Tiers, and How to Handle Deletion?

Backup retention is the **duration for which recovery points are retained**, expressed in days, weeks, months, or retention tiers; it differs from forensic log retention or in-application data query availability.

Common models:

- **Rolling retention:** keeps the most recent points within a fixed window, e.g., 14 or 30 days.
- **Grandfather–Father–Son (GFS):** retains short-, medium-, and long-term milestones (e.g., daily/weekly/monthly) to serve recovery needs across varying horizons.
- **Tiered retention:** recent recovery data sits on fast storage; older milestones move to cheaper archive tiers with slower restore times.
- **Exception hold:** temporarily prevents deleting specific milestones for investigations or valid obligations, with an approver and review schedule.

Never infer that every system "must keep backups for 7 years" or "keep forever just to be safe." Retention depends on need, risk, applicable regulations, contracts, privacy, cost, and accessibility. Old copies containing personal data or secrets can introduce extra risk if kept without justification.

When setting retention, examine:

- When might recovery points have become corrupted or contained contaminated data?
- Is it necessary to roll back **prior to the time of an undetected compromise**?
- What deletion rights or deletion schedules apply to customer data? What technical limits do backups have, and what procedures apply upon restore?
- How do backups depend on incremental chains, dedup, or catalogs? Could deleting one component break unexpired recovery points?
- Will encrypted archives still be decryptable at the end of their retention window?
- When retention expires, how are replicas, snapshots, tapes, exports, and test copies disposed of?

If backups do not support per-record deletion, design **backup lifecycles, restore controls, and post-restore data policy re-application**. A record deletion request in production does not automatically remove it from every snapshot or backup. These exceptions and limits must be explicitly governed.

## 10. Building a Backup Policy by Data Layer

The following table is a **design example for a hypothetical environment** illustrating organization, not an optimal config or standard retention period:

| Data Layer | Recovery Points / Method | Illustrative Retention | Protective Repository | Required Tests |
|---|---|---|---|---|
| **PostgreSQL transactions** | Daily full + continuous WAL archiving; supports PITR | Recent points 30 days, monthly milestones 6 months | Fast recovery store + separated/immutable vault per policy | PITR restore, order and payment reconciliation |
| **User objects** | Versioning + daily incremental backup | 30 days, longer milestones if justified | Repository in separate failure domain, separate IAM | Restore objects, metadata, ACLs, versions |
| **Infrastructure config** | Versioned repo/IaC + export of critical configs on change | Per project lifecycle and audit requirements | Repo and independent copy | Rebuild isolated environment |
| **Key metadata and KMS config** | Service-supported export/recovery plan per security policy | Per protection requirements for encrypted data | Separately controlled store/access path | Decryption and authorization post-DR |
| **Security audit logs** | Centralized forwarding + independent archive storage | Per obligations and investigation needs | Integrity-protected repository | Restore and query historical events |
| **Team collaboration SaaS** | Export/API backup if provider falls short of requirements | Per content classification | Alternative provider or separated account | Restore data, sharing permissions, metadata |

A production policy table should also add: system name, owner, source/destination, run cadence, required RPO/RTO, allowed lag, bandwidth, encryption, permissions, test schedule, last test result, exceptions, and BIA linkage.

**A directory or bucket absent from the backup catalog is a gap requiring verification.** Pay special attention to newly autoscaled resources, tag-based resources, SaaS environments, new cloud accounts, or user upload buckets outside legacy discovery patterns.

## 11. Estimating Storage Capacity, Bandwidth, and Recovery Time

### 11.1. Storage Capacity

A rough formula for changing data is:

\[
V_{\text{logical}} \approx V_{\text{full}}
    + \sum_{i=1}^{n} V_{\text{incremental},i}
\]

Actual storage varies due to compression, deduplication, versioning, files modified multiple times, metadata, replication, encryption, and overhead. Measure **actual changed data** rather than assuming a fixed daily percentage.

Hypothetical example: source data is **1 TB**, daily unique change rate is roughly **20 GB**, retaining one full plus 6 incrementals. Before compression and overhead, estimated logical storage needed is:

\[
1{,}000\ \text{GB} + 6 \times 20\ \text{GB}
= 1{,}120\ \text{GB}
\]

If creating a second independent copy with equivalent content, budget separate storage for the second repository; do not assume identical deduplication savings across both repositories. For end-to-end encrypted data or fully rewritten files, compression/dedup ratios may be lower than expected.

### 11.2. Restore Time Is Not Just Data Read Time

A **lower bound** on data transfer time can be estimated as:

\[
T_{\text{transfer}} \approx \frac{V_{\text{restore}}}{B_{\text{effective}}}
\]

Downloading **1 TB** at a sustained effective rate of **200 MB/s** yields an ideal transfer time of roughly **5,000 seconds**, or about **83 minutes** in decimal units. That **excludes** resource provisioning, permission approvals, metadata downloads, database restoration, transaction log replay, application startup, reconciliation, and business owner sign-off.

Real bandwidth may be constrained by cloud egress, throttling, many small files, disk throughput, encryption, networking, CPU, and cold-storage retrieval delays. Hence, backup sizing and RTO must rely on **full-chain restore exercises** at representative scale.

### 11.3. Evaluating the Recovery Chain via Critical Path

Example recovery scenario:

- 15 minutes to mobilize on-call team and confirm recovery authority;
- 20 minutes to create an isolated environment, configure networking and permissions;
- 85 minutes to download data;
- 35 minutes to apply WAL and verify structural integrity;
- 25 minutes to start applications and run functional tests;
- 30 minutes for transaction reconciliation and business owner approval.

If steps run sequentially, total time is roughly **210 minutes (3 hours 30 minutes)**. A 2-hour RTO fails in this scenario. You must shorten the **critical path**, safely parallelize appropriate steps, pre-provision infrastructure, or change the strategy; RTO cannot be deemed met simply because the **download** task finished in 85 minutes.

## 12. Access Control, Encryption, and Separation of Duties

Backups contain copies of high-value assets. Privilege design should separate roles for **creating backups, reading backups, restoring, altering retention, rotating keys, and deleting protective copies**.

| Example Role | Recommended Permissions | Permissions to Restrict |
|---|---|---|
| **Backup operator** | Monitor jobs, run scheduled/procedural backups, check health | Arbitrarily reducing retention or deleting vaults |
| **Recovery operator** | Restore per approved case into authorized environments | Accessing arbitrary sensitive copies or exfiltrating data |
| **Backup security administrator** | Manage guardrails, protection configs, audit permissions | Reading plaintext backups unless necessary |
| **Auditor / assurance reviewer** | Read policies, logs, test results, and evidence | Modifying/deleting backups or configs |
| **Break-glass role** | Emergency access under authorized conditions and time windows | Standing privileges, unmonitored or unaudited usage |

Apply these principles:

1. **Encrypt in transit and at rest**, aligned with data classification; test decryption during recovery.
2. **Restrict IAM permissions** of workloads and service accounts; separate vault administration domains from production where risk requires.
3. **Monitor sensitive changes:** disabling backups, editing schedules, shortening retention, swapping keys, deleting snapshots, deleting catalogs, altering policies, or silencing alerts.
4. **Require multi-party approval where appropriate** for destructive operations or protection changes.
5. **Manage key lifecycles** so keys are not destroyed while copies needing recovery remain; test recovery when production IAM/KMS fails.
6. **Restrict access to restore test environments** because restored data may contain real personal information; prefer synthetic or anonymized data when it meets test objectives.
7. **Store access and change logs** in a vault sufficiently independent for investigation if production is compromised.

A backup can be properly encrypted yet useless if **no one retains permission to decrypt it after an incident**. Therefore, DR tests must exercise real access paths and permissions, including break-glass procedures if applicable.

## 13. Recovering After Ransomware and Contaminated Data

After an attack, "restore the latest copy" may be the wrong decision: the newest backup may already contain **malware, persistence, altered credentials, or tampered logical data**. Combine backup protection with a cleanliness verification workflow before reopening systems.

Controlled recovery flow:

```mermaid
flowchart TD
    A["Detect disruption / suspected attack"] --> B["Activate IR + DR, preserve evidence"]
    B --> C["Secure privileges and backup repository"]
    C --> D["Identify candidate trusted data point"]
    D --> E["Restore into isolated environment"]
    E --> F{"Data and system sufficiently trusted?"}
    F -->|Not yet| D
    F -->|Yes| G["Restore configs, IAM, monitoring"]
    G --> H["Application testing + data reconciliation"]
    H --> I{"Meets business criteria?"}
    I -->|No| J["Investigate discrepancies, fix, and retest"]
    J --> H
    I -->|Yes| K["Approve service opening and enhanced monitoring"]
```

In practice, **incident response and disaster recovery operate in coordination**. Do not shut down systems, reset credentials, wipe data, or isolate networks with a generic command if doing so could cause harm or destroy forensic evidence, unless authorized by a specific playbook/authority.

Key decision milestones:

- Pinpoint **time of compromise and data alteration** as accurately as possible using logs, events, threat hunting, and source analysis; acknowledge unknowns.
- Select **candidate backup points** and document why they are likely trustworthy; "backup succeeded" does not prove data is clean.
- Restore into an **isolated environment** for inspection, avoiding reconnecting to compromised zones.
- Review **IAM, secrets, keys, policies, infrastructure, and service accounts**, not just files and databases.
- Verify **business consistency**, in-flight transactions, and actual RPO impact.
- Record **approvers, residual risks, and test results** before shifting traffic back.
- Monitor post-recovery to detect reinfection, configuration drift, and faulty transactions.

Note: if **the root cause remains unresolved**, fast recovery can lead to reinfection. Thus, safe recovery criteria must include appropriate detection and prevention controls.

## 14. Recovery Runbook: From Backup to Live Service

A good runbook must be clear enough for different on-call engineers to execute when primary systems are unreachable.

| Phase | Tasks | Output Evidence |
|---|---|---|
| **Activation** | Identify incident, scope, relevant RTO/RPO, commander, notifications | DR/IR case, start timestamp, approvals |
| **Preserve state** | Protect backups, logs, keys, and traces; block copy deletion paths if authorized | Action audit, vault status confirmation |
| **Select recovery point** | Query catalog, verify integrity, backup age, scenario fit | Backup ID, timestamp, checksum/manifest, selection rationale |
| **Prepare target** | Isolated network, compute, storage, IAM, keys, and app version | Configuration evidence, access permissions |
| **Restore data** | Restore full/incremental/PITR in order, check logs and errors | Restore job ID, progress logs, timestamps |
| **Verify data** | Check schemas, counts, relations, transactions, malware or anomalies | Query results, reconciliation, security check evidence |
| **Start service** | Restore secrets, configs, networking, monitoring; run end-to-end tests | Test results, operational logs, alert status |
| **Approve production cutover** | Business owner and authorized teams confirm criteria | Decision, timestamp, remaining limitations |
| **Monitor and close** | Heightened monitoring, backlog handling, failback checks, and archiving | Actual RTO/RPO report, findings, improvement actions |

The runbook must be accessible **outside the failed system**, with updated contacts, emergency permissions, and instructions for operating if the primary backup management tool is unavailable. Documentation must not contain plaintext passwords or secrets.

## 15. Testing: The Central Evidence of Backup Assurance

Testing must answer: **can the backup restore the right data, to the required point, with full application and secure permissions, within business limits?**

Distinguish testing levels:

| Level | Objective | Limitations to State |
|---|---|---|
| **Job health** | Backup task completes, data written | Does not prove recoverability |
| **Checksum / metadata verification** | Detects corrupted or missing copies per verification method | Does not prove business validity or clean source |
| **Automated sample restore** | Can retrieve sample files/objects/tables from defined repository | Checks only a sample, does not cover full workload |
| **Database / application restore** | Database starts and application runs with restored data | May not measure full business capacity |
| **End-to-end DR exercise** | Infra, dependencies, IAM, data, capacity, and process restored together | Test scenario limited; explicitly record scope and assumptions |
| **Security recovery exercise** | Recover when production/IAM/KMS or control plane is compromised | Requires controlled simulation and safety conditions |
| **Cross-region/account restore** | Recover when primary failure domain/region/account is unusable | Residual dependencies and network connectivity may differ from reality |

### 15.1. Checking RPO Using Actual Data Points

Suppose an incident is simulated at **10:00:00 UTC**. The latest transaction data point **consistently recoverable** is **09:48:00 UTC**. The lag is 12 minutes. If **required RPO = 5 minutes**, the conclusion is **RPO failed** in the test scenario even if the backup reported "success."

Note three distinct timestamps:

- Time the business event was created;
- Time the data became durable and sufficient for consistent recovery;
- Time the job received/sent/marked success.

RPO must be based on the **usable data point** by definition, not unverified proxies like backup filenames or job end times.

### 15.2. Checking RTO by Business Capability

If the scenario starts at **10:00 UTC**, the database starts at **11:00**, but checkout only processes payments, verifies permissions properly, and reconciles transactions at **12:35**, RTO to the defined business capability is **2 hours 35 minutes**. Against a **2-hour** requirement, the conclusion is **not met**. Database startup time can be a secondary technical metric, but does not replace the business owner's acceptance milestone.

### 15.3. Minimum Test Suite

1. **Positive restore:** restore files/DB and use required data, schemas, metadata, and ACLs.
2. **PITR boundary:** recover right before/after a specific transaction; verify no missing, duplicate, or wrong states per hypothesis.
3. **Corrupted backup:** corrupt a component in a test environment; system detects it and falls back to another recovery point per procedure.
4. **Missing incremental/log:** simulate a missing chain link; verify alerts and restore limits are accurately reported.
5. **Unauthorized deletion:** normal production roles cannot delete protective copies or shorten retention outside procedure.
6. **Lost production environment:** exercise recovery when production account, region, or IAM is unavailable within simulated scope.
7. **Lost/rotated key:** verify key rotation cases; copies still within retention decrypt properly via authorized paths.
8. **Ransomware-style clean restore:** use simulated data/actions to select a trusted point and verify prior to reconnecting.
9. **Retention expiration / hold:** expired copies are handled; copies under valid hold are preserved; releasing hold triggers policy re-evaluation.
10. **Recovery monitoring:** emit test events post-restore, ensuring logs, alerts, audits, and operational privileges work.
11. **Large-scale restore:** test throughput, quotas, capacity, and duration at production-scale data volumes.
12. **Handoff:** a different on-call shift executes the runbook, recording all decisions, approvals, and evidence.

Never run destructive tests on production data without an approved scope. Isolated environments, synthetic data, authorized copies, and appropriate drill methods can be used, but gaps compared to real scenarios must be stated.

## 16. Monitoring, Alerting, and Operational Quality

Do not track only "success/failure" job counts. A backup strategy must monitor **availability of usable recovery points** and **health of protective layers**.

| Metric or Alert | What Must Be Detected? |
|---|---|
| **Last recoverable point age** | Is the latest verified recovery point older than the objective? |
| **Backup job completion / failures** | Which jobs failed, missed schedules, or completed abnormally? |
| **Backup lag / WAL archive lag** | Unprotected data, delayed transfer to standby repository? |
| **Coverage / discovered assets** | Are new assets outside policy or missing sources? |
| **Integrity verification failures** | Corrupted backups, checksum/manifest mismatches, or missing parts? |
| **Restore test success / elapsed time** | Are copies usable, and do actual durations meet criteria? |
| **Immutable/retention drift** | Were protections or retention periods altered outside procedure? |
| **Deletion / policy change events** | Who attempted to delete vaults, alter schedules, disable jobs, or change keys? |
| **Vault capacity and cost** | Is the vault near full, or do quotas/egress/archive retrieval times hinder restore? |
| **Recovery key health** | Are keys, certificates, break-glass accounts, and restore rights still valid? |
| **Unreviewed exceptions** | Paused jobs, excluded data, or holds lacking periodic review? |

Every alert needs an **owner, notification channel, runbook, thresholds derived from RPO/RTO, and measurement method**, avoiding green dashboards with nobody acting. A periodic check can enforce that *every workload in the catalog has at least one successful test restore within the applicable period*. Cadence depends on criticality and resources.

A workload exempted from backups as "regenerable" also needs a record confirming **from which source it regenerates, how long it takes, whether it depends on services that may be down, and who approved the exception**.

## 17. Sample Traceable Backup Policy

Below is an **illustrative descriptive schema**, not a ready-to-run configuration for a vendor product or API. When applying it, translate each field into real configurations and verification checks.

```yaml
policy_id: DR-BACKUP-001
version: "1.0"
service: order-processing
environment: production
business_owner: commerce-operations
technical_owner: platform-data
security_reviewer: security-operations

requirements:
  rpo_minutes: 5
  rto_minutes: 120
  restore_acceptance:
    - "Payment and order records reconcile"
    - "Application processes priority orders"
    - "IAM and monitoring operate correctly"

datasets:
  - id: orders-postgresql
    type: postgresql
    protection:
      base_backup: daily
      transaction_log_archive: continuous
      recovery_mode: point_in_time
      destination: independent-backup-vault
    retention:
      daily_days: 30
      monthly_points: 6
      exception_hold_process: required
    security:
      encryption_in_transit: true
      encryption_at_rest: true
      delete_separation_of_duties: true
      immutable_copy: required

assurance:
  verify_backup_integrity: every_job
  sample_restore_frequency: weekly
  end_to_end_restore_frequency: quarterly
  restore_test_requires:
    - "Consistent recovery point timestamp"
    - "Application-level reconciliation"
    - "Measured RPO and RTO"
    - "Versioned evidence and approvals"
  evidence_repository: protected-dr-evidence

exceptions:
  requires_owner: true
  requires_expiration_or_review_date: true
  requires_risk_approval: true
```

Frequencies in the example are design assumptions. Weekly sample restores and quarterly E2E tests cannot be assumed sufficient for every organization. Cadence must reflect risk, rate of change, impact, and obligations for each system.

Note further: the `continuous` field merely states an intent to protect transaction logs; it **does not guarantee logs ship continuously without gaps and are verified**. Similarly, `immutable_copy: required` is only a requirement, not proof that the vault actually has immutability enabled.

## 18. Backup Strategy from a Security Assurance Perspective

A credible backup evaluation must cover both **control design** and **actual operation**, following the chain:

```mermaid
flowchart LR
    A["BIA / risk / data classification"] --> B["RPO, RTO, retention, security objectives"]
    B --> C["Backup policy and architecture"]
    C --> D["Jobs, vaults, IAM, keys, catalog"]
    D --> E["Integrity checks + restore exercises"]
    E --> F{"Meets requirements?"}
    F -->|Pass| G["Retain evidence, periodic review"]
    F -->|Fail / untested| H["Finding: owner, due date, remediation"]
    H --> E
```

### 18.1. Requirement-to-Evidence Matrix

| Control Requirement | Implementation to Inspect | Evaluation Evidence |
|---|---|---|
| Recover transactional data with RPO ≤ 5 minutes | Backups, WAL/PITR, transfer lag, and log chain continuity | Checkpoint timelines, PITR tests, transaction reconciliation |
| Restore processing capacity with RTO ≤ 2 hours | Runbooks, DR environment, dependencies, permissions, capacity | E2E exercise with timestamps and business tests |
| Avoid losing all copies from a common failure | Repositories separated by failure domain and control plane | Architecture diagrams, IAM, cross-account/region configs, restore tests |
| Prevent unauthorized deletion of protective copies | Role separation, immutable/offline copies as appropriate | Configurations, deny-delete tests, admin event audits |
| Protect backup confidentiality | Encryption, IAM, export/restore restrictions | Encryption configs, access permissions and logs, decrypt tests |
| Retain copies for proper duration and enforce holds | Lifecycle, catalog, exception workflows | Copy age reports, expiration/hold tests, and approvals |
| Ensure integrity and usability | Checksums/manifests, sample restores, app data checks | Validation logs, restore reports, test results |
| Detect new unprotected sources | Asset inventory reconciled against backup policy | Coverage reports, exception lists, and remediation |

### 18.2. Minimum Evidence Package for an Assessment

Include:

1. **Requirement sources:** approved BIA, data classification, risks, RPO/RTO, retention obligations, and dependency maps.
2. **Approved design:** effective policy version, failure domain diagrams, IAM roles, encryption/key mechanisms, lifecycle/immutability, recovery plans.
3. **Actual configuration:** exports of job states, target repositories, schedules, permissions, backup catalog, and deletion protections at assessment time.
4. **Operational evidence:** job history, failure alerts, log shipping status, checkpoint age, and coverage metrics.
5. **Restore results:** durations, copy IDs, recovery points, verification data, measured RPO/RTO, test scope, and business sign-off.
6. **Change history:** who edited policies, approvals, versions, exceptions, and remediation progress.
7. **Findings and retests:** gaps, root causes, impacts, owners, due dates, retest results, or properly authorized risk acceptance.

A green backup dashboard **supports only part** of the conclusion. Without exercising recovery using keys managed by a separate account, you cannot conclude backups will work if the production account is completely lost.

## 19. Case Study: Ransomware and a Seemingly Complete Backup Chain

A hypothetical company has two production databases and one backup vault in the same cloud account. Nightly full jobs succeed, plus 4-hourly incrementals. Approved business RPO is **15 minutes**, and RTO is **3 hours**.

At **10:00 UTC**, the SOC detects ransomware on an admin host and observes that this account can modify backup configurations. Initial triage and recovery assessment findings:

| Observation | Consequence |
|---|---|
| Last night's full backup succeeded | Older points likely exist, but restore and cleanliness are untested |
| 4-hourly incrementals | No basis to guarantee a 15-minute RPO |
| Backup vault in same account, deletable by production admins | Risk of losing all copies if credentials are compromised |
| Never restored from an offsite/cross-account copy | No evidence of an independent recovery path |
| Recovery KMS/secrets depend entirely on production IAM | Risk of being unable to decrypt or start DR environment |
| Backup dashboard shows no errors | Insufficient proof of safe post-attack recovery |

**Hypothetical Remediation Plan:**

1. Make the **15-minute RPO** requirement drive selection of appropriate PITR/log shipping rather than arbitrarily increasing incrementals.
2. Separate vault admin rights, add immutable/offline protection aligned with the threat model, and restrict delete rights from production.
3. Design a recovery path when production IAM/KMS are unavailable, with approvals and decryption testing.
4. Provision an isolated restore environment, select a trusted milestone based on investigation, and validate data/apps before reconnecting.
5. Run end-to-end exercises under simulated scenarios, measure **actual RPO and RTO**, log findings on misses, and retest after fixes.

Suppose a post-remediation exercise yields **actual RPO = 18 minutes** and **actual RTO = 2 hours 40 minutes**. Against the targets above, **RTO passes but RPO fails**; one cannot state "DR completed" without disclosing the data loss boundary. Causes to investigate may include slow log shipping, WAL gaps, or extra consistency check time. Improvements must be retested.

## 20. Common Strategic Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating job `success` as proof of recoverability | Fails to catch corrupted data, missing keys, or slow restores | Test restoring data and business workflows |
| Backing up only databases, skipping objects/configs/secrets | Apps fail to start or data is inconsistent | Maintain inventory and dependency maps |
| Equating snapshots with independent backups | Same storage failure or delete permission destroys both | Evaluate failure domains, export/go offsite |
| Using replication instead of point-in-time backups | Accidental deletes or ransomware replicate to targets | Keep independent point-in-time recovery points |
| Setting backup cadence equal to RPO without measuring lag | Usable data points are older than required | Monitor recoverable point age and test boundaries |
| Failing to protect catalog/transaction log chains | Many files exist, yet restoration cannot assemble them | Back up metadata, test full chains and PITR |
| Encrypting without a key recovery path | Data remains but cannot be decrypted | Manage key lifecycles, run DR drills |
| Letting production accounts delete all backups | Attackers/insiders wipe protective copies | Separate duties, immutable/offline, alerts |
| Keeping all backups indefinitely | Rising cost, confidentiality, and personal data risks | Justified retention, holds, and disposal |
| Testing restores only with small files | Fails to prove RTO for large workloads | E2E and stress restores recording throughput |
| Restoring the latest copy after ransomware | Reintroduces infected data or persistence | Verify clean points, restore isolated |
| Reporting RTO at server boot time | Business workflows aren't working or reconciled | Measure against business acceptance criteria |
| Skipping reviews after schema/service changes | New data unprotected or restore incompatible | Trigger reviews on changes and regression test |

## 21. Hands-on Exercise: Designing Backups for an Order System

**Hypothetical Context:** a company runs an ordering app with PostgreSQL, object storage holding invoices, a payment processing queue, IaC deployment configs, and cloud IAM. The business owner requires a **2-hour RTO**, a **10-minute RPO** for transactions, and capacity for 30% priority orders during disruption. Assume production has one primary region, an untested DR environment, and logs/backups share the same cloud account.

Design a backup strategy within these assumptions:

1. **Inventory:** list all datasets, required backup types, owners, sensitivity levels, regenerability, and dependencies.
2. **RPO/RTO:** define recovery points per source; explain how to handle differences among DB, objects, queues, and external payment systems.
3. **Backup method:** choose full/incremental, PITR/log shipping, versioning, or snapshots; state rationale and limits.
4. **Failure domain:** design local and separated repositories; specify who can create, read, restore, alter retention, delete, and manage keys.
5. **Retention:** propose short- and long-term windows justified by risk and obligations; describe holds, personal data, and restored copies.
6. **Recovery workflow:** outline recovery ordering for identity, keys, DB, objects, queues, apps, monitoring, and transaction reconciliation.
7. **Testing:** design at least two scenarios: accidental data deletion and ransomware with compromised admin privileges. Specify how to determine trusted recovery points and business completion time.
8. **Assurance evidence:** build a table of **requirement → control → test → result → finding → owner**; distinguish untested, failed, and passed states.
9. **Improvement:** suppose restore takes 3 hours while RPO achieves 8 minutes. Identify what fails, the impact, improvement actions, and the retest plan.

**Evaluation Criteria:** an independent reviewer can determine exactly where data is protected, which failure scenarios are mitigated, who governs copies, when recovered data is valid, what evidence proves RPO/RTO, and what unresolved gaps remain. Do not claim compliance merely from backup configuration files.

## 22. Key Takeaways

A backup strategy must completely answer: **what data must be recovered, to what point in time, within how long, under what protections, and with what evidence proving it works**.

Design and verification chain:

**BIA/risk → RPO/RTO and data requirements → backup methods + retention → failure domain separation, IAM, keys, integrity → restore runbook → RPO/RTO and business testing → evidence → remediation and review.**

In **SECURITY_SECURITY_ASSURANCE**, backups count as effective controls only when copies **cover complete data, resist faults and threats in the threat model, restore under required conditions, and produce test evidence sufficient for independent verification**.
