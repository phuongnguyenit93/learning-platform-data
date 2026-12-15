# Storage and Backups

> **Chapter:** Data Lifecycle  
> **Scope:** Designing, operating, and controlling storage locations, copies, and backups containing personal data. The content combines information security requirements with privacy protection across the entire data lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **primary storage**, **active replicas**, **caches**, **snapshots**, **backups**, and **long-term archives**.
2. Choose locations, formats, scopes, and retention periods for personal data based on **processing purpose, data minimization, usage requirements, and applicable obligations**.
3. Explain **RPO/RTO** targets, backup mechanisms, and trade-offs across cost, recoverability, security, and privacy.
4. Design access controls, encryption, key management, restore testing, and protection against unauthorized deletion/modification for both primary data and copies.
5. Describe how to handle **data subject rights**, especially deletion, when information still exists in snapshots, backups, logs, or at service providers.
6. Build an auditable storage system inventory, retention policies, recovery procedures, and control evidence.

## 1. Why Are Storage and Backups a Privacy Issue?

When developing a software system, engineering teams often ask: "Where is data stored?", "If a server fails, how do we recover?", "Who can access the database?" These are essential reliability and **security** questions.

Yet for **personal data**, the questions do not stop there:

- Why must each data field be stored?
- Who uses it and for what purpose?
- Which locations will the data disclosed to users pass through?
- When users update or request deletion of information, are primary records and copies handled consistently?
- Do any copies continue to exist after the storage purpose has ended?
- If an old backup is restored, will deleted information **reappear**?

**Privacy protection** is governing personal data processing purposefully, within limits, transparently, and in respect of applicable individual rights. **Security** protects data against unauthorized access, alteration, loss, and disruption. Backups serve availability, yet every additional copy also extends the surface requiring control.

Example: an online learning platform stores names, emails, study history, and assessment results in a database. Daily, the system creates backups; learning events are copied to an analytics store; application logs record part of requests. When a learner submits a valid deletion request, deleting one row in the primary database **does not reflect the full storage footprint**.

This lesson focuses on two goals that must be designed together:

1. **Do not lose necessary data:** the system can recover after hardware failure, human error, operational incidents, or attacks.
2. **Do not keep or use personal data excessively:** stored copies have a reason to exist, defined timeframes, appropriate access permissions, and a handling path when the purpose ends.

Specific rules regarding processing grounds, retention periods, erasure rights, cross-border data transfers, or evidence preservation obligations depend on applicable law, data categories, and organizational roles. Timeframes in the examples below are hypothetical for design learning, **not universal mandatory benchmarks**.

## 2. Identifying Everywhere Data Can Exist

### 2.1. "One Database" Does Not Mean "One Copy of Data"

| Storage Type | Primary Purpose | Characteristics and Privacy Questions |
| --- | --- | --- |
| **Primary storage** | Serve current business requests | Primary source of updates, but not necessarily the only place holding personal data. |
| **Replica** | Increase availability or read speed | Near real-time copy; requires access permissions, location policy, and deletion sync. |
| **Cache** | Reduce query latency | May retain account info longer than expected if TTL or invalidation mechanisms fail. |
| **Search index** | Search and filter content | Often duplicates part of personal info; deleting the DB may not clear the index. |
| **Event stream/queue** | Transmit changes between services | Has retention or replay mechanisms; requires reviewing payloads, TTL, and access permissions. |
| **Audit/operational logs** | Monitoring, troubleshooting, auditing | Easily captures excessive request bodies, tokens, or personal identifiers. |
| **Data warehouse/lake** | Reporting, statistics, analytics | Contains copies, exports, historical partitions, and inferred outputs. |
| **Snapshot** | Capture system state at a point in time | May contain data deleted from the primary system after the snapshot timestamp. |
| **Backup** | Recover from data loss/corruption | Has its own retention cycle; usually prevents direct per-record modification. |
| **Archive** | Keep infrequently accessed data needed longer | Does not mean keep forever; requires clear basis, permissions, and deadlines. |
| **Object storage and old versions** | Store files or objects, possibly versioned | Deleting the current object may not remove previous versions or other copies. |

**Replication** should not be treated as backup. Replicas typically receive accidental deletions or corrupted data too. Isolated backups capable of point-in-time rollback can recover from such incidents, yet require separate protection policies and retention periods.

Nor should **archive** be treated as another name for backup. Archives typically serve record-keeping or infrequent lookup purposes; backups prioritize disaster recovery. Both can contain personal data and both require lifecycle governance.

### 2.2. Example Storage Map

~~~mermaid
flowchart LR
    U["Learner"] --> API["Application API"]
    API --> DB[("Primary DB<br/>accounts and progress")]
    DB --> RP[("Read replica")]
    DB --> BK[("Backup / Snapshot<br/>recovery copy")]
    API --> CA[("Cache")]
    DB --> IDX[("Search index")]
    API --> EV["Event / Queue"]
    EV --> DW[("Analytics Warehouse")]
    API --> LOG[("Application Logs")]
    BK --> OFF["Isolated copy<br/>storage zone"]
    REQ["Access / edit / delete request"] --> WF["Data rights workflow"]
    WF -. "Determine scope" .-> DB
    WF -. "Sync jobs" .-> CA
    WF -. "Sync jobs" .-> IDX
    WF -. "Sync jobs" .-> DW
    WF -. "Backup and<br/>restore policy" .-> BK
~~~

In practice, the diagram must reflect existing data flows, geographic locations, providers, and processors. An external error-tracking tool or an employee's laptop containing an export can also become personal data storage points.

### 2.3. Mandatory Questions in a Data Map

For every storage location, document: **which data, from where, what purpose, who is accountable, who has access, processing region/location, encryption form, retention period/conditions, where copies arise, edit/delete mechanisms, and how results are verified**.

Consistent data deletion cannot be guaranteed if the organization does not yet know where data has gone.

## 3. Storage Design Begins with Purpose and Minimization

### 3.1. Store Only What Is Needed

Suppose a product needs to display "lesson currently in progress." To fulfill the feature, it may only need:

- Authorization-checked learner ID;
- Lesson or course ID;
- Resume position and update timestamp.

GPS location, contacts, browser history, or search query contents are not automatically needed. Encrypting unnecessary fields does not make collecting or retaining them appropriate.

**Data minimization** applies to backups as well. Before snapshotting an entire database cluster, teams should check whether the source contains data genuinely needing recovery or temporary data, test data, and regenerable caches that need not be backed up. Reducing copy scope reduces costs, recovery time, and risk surface.

### 3.2. Define Separate Purposes for Each Data Type

A system may need to hold:

- **Account data:** for authentication and service usage;
- **Learning progress:** supporting learning resumption;
- **Transaction records:** for receipts or legal obligations if applicable;
- **Security logs:** anomaly detection and incident investigation;
- **Backups:** recovery after unintended data loss.

These purposes do not automatically share the same retention period. For instance, an obligation to preserve certain transaction records is no reason to retain full learning activity history forever.

### 3.3. Classify Data and Choose Appropriate Measures

Direct identifiers, credentials, legally sensitive data, and inferred data should be risk-assessed in context. Depending on risk level, consider:

- Separating storage or access permissions between operational data and sensitive data.
- Limiting fields exported to analytics services.
- Using aggregated data, synthetic data, or on-device processing when fitting the purpose.
- Applying stronger encryption, key management, and access controls for high-risk datasets.
- Restricting sensitive info in logs, exception traces, dumps, and support tools.

**Pseudonymization** reduces direct identifiability, yet data may remain personal data when linkable back to an individual. **Anonymization** requires assessing re-identification risk in the real context, not merely deleting the `name` column.

## 4. Security Controls of Storage Systems

Privacy requires using data for proper purposes; security provides necessary measures to prevent unauthorized access and modification.

### 4.1. Least Privilege and Separation of Duties

Apply access permissions by **role, resource, task-execution purpose, and time needed**. A service account sending course notifications may need recipient emails, yet needs neither payment profiles nor full learning history.

For backups, restore accounts, copy-creation accounts, and copy-deletion accounts should have appropriate permissions and be governed separately. Do not allow every employee with application query access to download backups containing all users.

Typical controls:

1. Strong authentication for personnel with admin and restore privileges; privileged access controls.
2. Each service uses a separate identity and permissions, restricted to required data sources.
3. Log backup creation, read, export, restore, and destruction events at a necessary level.
4. Review and revoke permissions when staff change roles or providers end partnerships.
5. Control read permissions on temporary restore environments just as strictly as production.

### 4.2. Encryption, Key Management, and Avoiding False Inferences

**Encryption in transit and at rest** mitigates leakage risks from stolen devices, eavesdropped connections, or improperly accessed copies. Yet encryption does not answer whether data needed collection, is used for valid purposes, or when it must be deleted.

Specify in the design:

- Is data encrypted at rest in databases, object storage, snapshots, and backups?
- Where do encryption keys reside? Who can use, rotate, or revoke them?
- Are key management permissions and data access permissions appropriately separated?
- How do key backups or key recovery work so a key incident does not cause permanent data loss?
- When rotating keys, can older backups still be decrypted per retention policy?
- When deleting keys to render data unreadable, have all key copies, key caches, and recovery capabilities been evaluated?

**Crypto-shredding** (rendering data undecryptable by destroying dedicated keys) can assist deletion in some architectures, particularly with immutable backups; however, it is only effective when key scope is genuinely isolated, all key copies are managed, and no decrypted copies exist in other systems. Do not assume "destroying a key" always equates to fulfilling legal erasure requirements.

### 4.3. Integrity, Monitoring, and Verifiability

Backups are only useful if uncorrupted and restorable. File verification mechanisms, manifests, checksums, or equivalent validation are needed; verify copy job outcomes and detect missing or corrupted copies.

Monitoring should track **operation outcomes** and access risks, without copying raw personal data into logs merely to check backups. An event log stating "snapshot X created by job Y at time T" is generally more appropriate than printing full learner profile contents.

## 5. Backups, Replication, and Recovery Objectives

### 5.1. Mechanisms Frequently Confused

| Mechanism | Typical Operation | When Suitable | Main Limitation |
| --- | --- | --- | --- |
| **Replication** | Copies updates to another node | High availability and distributed reads | Can replicate application bugs and accidental deletions too. |
| **Snapshot** | Captures storage state at a point in time | Rolling back to milestones, creating recovery points | Architecture-dependent; not always independent of source system. |
| **Full backup** | Backs up protected dataset at creation time | Independent recovery baseline | Consumes more storage and time for large data. |
| **Incremental backup** | Stores only changes since previous milestone per tool mechanics | Reduces transmitted/stored data | Recovery chain may depend on multiple copies. |
| **Differential backup** | Stores changes since latest full backup | Simplifies certain recovery paths | Size grows between full backups. |
| **Point-in-time recovery (PITR)** | Uses backups plus change logs to recover near a target timestamp | Recovering prior to accidental ops/corruption | Requires managing log chains, recoverability, and retention limits. |
| **Archive** | Moves infrequently used data to separate storage | Keeping records for defined purposes and durations | Slower access; still subject to appropriate protection and deletion requirements. |

**Backups do not replace restore testing.** A system reporting "backup job succeeded" that cannot restore consistent data has not proven recoverability.

### 5.2. RPO and RTO

- **Recovery Point Objective (RPO):** maximum acceptable data loss, measured as the time interval of unprotected data prior to an incident.
- **Recovery Time Objective (RTO):** target time to restore the service after an incident.

**Hypothetical** example: if a platform sets an RPO of 15 minutes and an RTO of 4 hours for learning progress data, the architecture needs mechanisms capturing and retaining changes frequently enough, alongside recovery workflows meeting the allowed timeframe. This is a risk-based business decision, not a universal standard for all data.

Stricter RPO/RTO may increase backup frequency, copy counts, and operational cost. Privacy teams should participate to verify **whether newly created copies are added to the data map, authorization, and retention rules**.

### 5.3. Redundancy Principles

The "**3-2-1**" model is often used as a starting principle: multiple copies, diverse media/storage zones, and at least one copy in an isolated location. In many modern systems, also consider **immutable or air-gapped copies**, key recoverability, and periodic restore testing.

Regardless of chosen strategy, determine:

- Which failures and within which system scope are backups meant to recover?
- How independent are copies if production is deleted, hit by ransomware, or admin privileges are compromised?
- In which country/region do backups reside? Are there data transfer flows requiring further evaluation?
- Who reads, decrypts, restores, and destroys copies?
- How long do copies exist at maximum and by what mechanism do they expire?
- When restoring old data, how will personal data edit/deletion workflows be re-applied?

## 6. Retention Periods: One Policy per Purpose

**Retention** defines how long or under what conditions data is permitted to remain in existence. For each data category, policies need:

1. **Data type and purpose:** e.g., account email, learning progress, security logs.
2. **Processing basis and retention conditions:** service need, legal obligation, dispute-handling requirement if genuinely applicable.
3. **Clock start trigger:** record creation, transaction completion, account closure, contract end, or defined event.
4. **Duration/end criteria:** specific approved rules, not "keep until convenient to delete."
5. **End-of-life action:** delete, anonymize, or move to restricted retention if validly justified.
6. **Copy scope:** primary, replicas, caches, logs, exports, analytics, snapshots, backups, archives, and recipients.
7. **Owner, evidence, and exceptions:** who approves, runs jobs, reviews failures, and confirms completion.

### 6.1. Example Retention Matrix

| Dataset | Why Retained | End-Review Condition | Backup Note |
| --- | --- | --- | --- |
| Account profile | Authentication and service use | Account closed or purpose ended, excluding validly retained data | Consider old data in snapshots and reappearance risk on restore. |
| Learning progress | Display and resume courses | End of purpose or valid rights request | Deletion must account for analytics stores and recovery copies. |
| Login logs | Security and investigation | Expiration of log policy period | Avoid duplicate logging and recording unneeded sensitive content. |
| Transaction records (if any) | Operations and applicable obligations | Expiration of corresponding obligation period | Separate from other data so surplus fields are not kept. |
| Snapshots/backups | Incident recovery | End of backup cycle and valid exceptions | Expire and destroy via verified mechanism; restrict non-recovery use. |

Do not set specific numerical periods merely by guessing. Official rules must be approved by data owners and responsible functions based on purpose, operational needs, and applicable law.

### 6.2. TTL, Versioning, and Object Lifecycle

**TTL (time to live)** works for caches or records with clear expirations, provided one knows when TTL starts and how expiration tasks execute. Object storage has **versioning**, logs have **rotation**, databases have **partitioning**, and backups have **retention schedules**: these mechanisms must be coordinated, because deleting a current version may not delete older versions.

For legally relevant data, policies may require a **legal hold** or temporary preservation. Preservation scope must be defined and controlled; do not use a narrow exception as justification to keep all copies or use data for other purposes.

## 7. When Users Request Deletion While Data Remains in Backups

This is one of the most important practical scenarios.

Suppose a learner requests data deletion and the request is determined valid. The team deletes the account in the primary DB at 10:00, yet a backup created at 09:00 still holds that profile. If the backup is used to restore next week, the profile may return unless the workflow prevents it.

**Do not claim "completely deleted from everywhere"** solely after a delete command on the primary database.

### 7.1. Distinguishing Active Sources from Recovery Backups

**In active systems**, data eligible for deletion should be processed via trackable workflows: databases, replicas, caches, indexes, analytics stores, exports, or corresponding partner services.

**In recovery backups**, immediate selective deletion inside a copy may be impossible or break recovery integrity, depending on technology and immutability configs. Handling must be evaluated per applicable law, technical capability, and approved policy; measures may include:

- Restricting backup access and use **strictly to recovery purposes**.
- Keeping backups within **defined expiration cycles**, never extending indefinitely.
- Recording effective deletion or modification requests to **re-apply** after restoration.
- Where architecture supports, using dedicated encryption/keys or appropriate copy-handling solutions.
- Documenting constraints and appropriate timelines in internal procedures, avoiding promises to data subjects beyond what is verified.

No single design is valid for every system. Each case and corresponding legal requirement must be evaluated, especially when handling sensitive data or data subject to preservation obligations.

### 7.2. Safe Deletion and Restore Flow

~~~mermaid
flowchart TD
    A["Valid deletion request"] --> B["Determine scope and<br/>retention exceptions"]
    B --> C["Delete/anonymize<br/>active sources"]
    C --> D["Sync caches, indexes,<br/>analytics, and recipients"]
    D --> E["Record minimal evidence<br/>and processing status"]
    E --> F["Backups protected,<br/>kept per expiration schedule"]
    G["Incident requiring restore"] --> H["Restore into isolated<br/>environment, check security"]
    H --> I["Re-apply changes/deletions<br/>effective after backup timestamp"]
    I --> J["Verify data and permissions<br/>before reopening service"]
    F -. "Backup copy used" .-> H
~~~

A critical point to note: if a backup is used to restore data to a point before a deletion occurred, post-restore processing must have sufficient information not to reintroduce deleted data into user-facing systems.

### 7.3. Deletion Logs Also Require Minimization

A **deletion journal** or event ledger can assist re-applying operations performed after the backup timestamp. Yet this ledger can also be personal data, needing purpose, permissions, retention limits, and minimal data. Store object IDs, event types, versions, or needed timestamps; do not automatically save full copies of just-deleted profiles.

**Pseudocode** example of a recovery sequence, not production code:

~~~text
restore(candidate_backup)
verify_backup_integrity()
isolate_restored_environment()

for event in approved_post_backup_change_log:
    if event.kind == "DELETE_SUBJECT_DATA":
        apply_deletion_to_all_relevant_stores(event.subject_reference)
    if event.kind == "RESTRICT_PROCESSING":
        reapply_processing_restriction(event.subject_reference)

verify_authorization_and_privacy_state()
verify_required_data_consistency()
approve_service_reopening()
~~~

Real solutions must also handle **orders, transactions, and other data changes** after the backup timestamp, cross-service consistency, newly generated data, and event ordering. The goal here is recognizing **personal data reappearance risk**, not presenting pseudocode as a complete recovery workflow.

## 8. Immutable Backups and Erasure Rights: Managing Trade-Offs Properly

**Immutable** or **write once/read many (WORM)** backups can prevent attackers, ransomware, or administrators from deleting/altering recovery copies during the protection window. This improves recoverability.

However, the **inability to edit/delete immediately** can conflict with expectations of direct per-record deletion when a data-rights request is accepted. Therefore, before enabling long-term immutability policies, answer:

- Which personal data falls within the snapshot/backup scope?
- Is the immutability period as short as possible while still meeting recovery objectives?
- Can data be partitioned or keys separated to avoid locking an entire large dataset?
- Is the expiration schedule enforced automatically and demonstrably?
- After a restore, how are deletions, processing restrictions, and permission changes re-applied?
- Are there mandatory exceptions handled via defined legal and governance workflows?

This is a simultaneous design problem balancing **recoverability, data obligations, and technical feasibility**. Deferring decisions until the first deletion request arrives usually increases cost and risk.

## 9. Transparency Regarding Storage, Sharing, and Data Location

Users may be informed that a service uses data to deliver courses. Yet if data also moves to an email service, support center, analytics store, or backup region in another country, the organization must check whether current notices and processing grounds accurately reflect that activity.

Questions to verify:

1. Who are the **recipient categories**, which fields do they receive, and for what purpose?
2. Is the provider allowed to use data for its own purposes or subcontract processing?
3. Where do they store data? Does disaster recovery location differ from active operating location?
4. Upon contract termination, are there data return/deletion terms and appropriate confirmations?
5. When access, rectification, or deletion requests arrive, do they have coordination workflows and suitable timelines?
6. Does moving data across countries/regions trigger additional obligations under applicable law?

A system may store its primary database in the expected region while automatically replicating backups to another region. Thus, data maps and processing-location assessments must include **all redundancy mechanisms**, not just the primary database region config.

## 10. Example Storage and Backup Policy Design

Engineering teams can use a structured configuration record or document to describe approved decisions, while keeping **documentation templates** separate from enforcement systems.

Illustrative YAML example:

~~~yaml
data_asset: learner_progress
owner: learning_product_team
data_subject: learner

purpose:
  primary: resume_learning_and_track_completion
  authorized_secondary: []

storage:
  primary: learning_database
  replicas: [learning_read_replica]
  derived_copies: [learning_analytics_aggregate]
  logs: minimize_personal_fields

security_controls:
  encryption_in_transit: required
  encryption_at_rest: required
  access: least_privilege
  restore_access: restricted_and_audited

backup:
  objective: disaster_recovery
  schedule: approved_recovery_policy
  protection: isolated_and_integrity_checked
  restore_validation: scheduled_restore_test
  retention: approved_backup_retention
  expiration: automated_and_verified

lifecycle:
  retention_trigger: account_closed_or_purpose_ended
  exceptions: evaluate_applicable_legal_obligations
  deletion_targets:
    - primary_database
    - read_replica
    - cache
    - search_index
    - relevant_analytics_copies
  restored_data: reapply_effective_deletion_and_restriction_events

accountability:
  policy_approver: privacy_and_data_owner
  operations_owner: platform_operations
  review_trigger: new_storage_or_new_processing_purpose
~~~

**Example limitations:** values like `approved_backup_retention` and `approved_recovery_policy` are placeholders for approved policies, **not automatically effective durations or measures**. Deletion capability across indexes/stores depends on architecture. Teams must fill in actual rules, real storage locations, accountable owners, and verification mechanisms prior to production deployment.

### How Does Storing "Less Data" Differ from "Fewer Copies"?

A dataset may require **multiple copies for recovery** while containing only **necessary fields**. Conversely, a single database retaining excessive fields for years still poses privacy risks. Evaluate **copy count, data types, purposes, and duration together**.

## 11. Safe Data Recovery: Responsible Step-by-Step Process

A recovery workflow must go beyond the technical restore command:

### Before an Incident Occurs

1. Define **services, datasets, RPO/RTO**, and appropriate copies.
2. Map related components: apps, databases, object storage, keys, queues, search, analytics.
3. Manage permissions and secrets for recovery; maintain an isolated environment for testing.
4. Document copy retention policies and handling of personal data modified/deleted after the backup timestamp.
5. Test recovery on schedule and upon major changes, logging duration and discovered issues.

### When Recovery Is Needed

1. **Determine incident scope and clean recovery point**; avoid opening compromised or corrupted copies.
2. **Verify integrity, access permissions, and keys** prior to reading the copy.
3. **Restore into an isolated environment**, restricting staff and service access.
4. **Reconcile post-backup changes**, especially effective deletion, restriction, or rectification operations.
5. **Verify business data, access permissions, and privacy state**, including derived copies needing regeneration.
6. **Approve service reopening**, monitor residual errors, and complete the incident report.

### After Recovery

- Delete or restrict access to temporary copies used for testing, per policy.
- Revoke temporary permissions and credentials if used.
- Verify new copies did not inadvertently alter approved locations, scope, or retention limits.
- Retain minimal evidence of the test/recovery and accountable decisions.
- Update procedures if deleted data reappeared, deletion jobs failed, or backups failed to restore.

## 12. Privacy Impact Assessment for Storage Changes

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** is a method to identify impacts on individuals, test necessity, and design risk-mitigation measures. Whether assessment is mandatory and execution thresholds depend on applicable law; it is also a useful governance tool when storage scope changes significantly.

Changes warranting review include:

- Moving from a single region to multiple regions/providers or transferring data across borders.
- Enabling more frequent snapshots, retaining backups longer, or using long-term immutable backups.
- Creating new data stores by combining multiple sources or adding sensitive data.
- Bringing production data into test environments, support services, or AI systems.
- Changing retention duration policies or moving data from active stores to archives.
- Deploying backup/restore flows incapable of re-applying deletion or processing-restriction requests.

### Illustrative Risk Table

| Scenario | Consequence for Individuals | Measures to Consider |
| --- | --- | --- |
| Backup read without authorization | Exposure of profiles and sensitive data | Encryption, separate permissions, isolation, access audits, and key management. |
| Retaining backups too long | Prolongs exposure or use risk for unneeded data | Expiration and copy destruction schedules, retention compliance monitoring. |
| Restore causes deleted data to reappear | Nullifies fulfilled approved rights requests | Appropriate change logs, reconciliation, and post-restore job re-application. |
| Copies moved to unexpected regions | Impacts transparency, transfer obligations, and control | Update data map, assess grounds and provider/region conditions. |
| Export/test files contain real data | Leakage via personal laptops or less-protected environments | Synthetic/aggregated data, export controls, retention limits, and post-test deletion. |
| Backups contain excessive unneeded data | Magnifies incident consequences | Classify and minimize backed-up datasets. |

A good PIA does not stop at scoring "high/medium/low"; it must record accountable owners, mitigations, residual risks, and conditions for moving changes into operations.

## 13. Testing and Operational Evidence

### 13.1. Testing Backup Contents and Recoverability

A test cycle should check:

- **Are enough necessary copies present?** Do jobs run on schedule, verify success, and detect missing backups?
- **Can they be restored?** Is data consistent, and are keys and dependencies still usable?
- **Are defined RPO/RTO met?** Measure in real tests, do not assume from vendor specs.
- **Are permissions preserved properly?** Test accounts must not open broader access than production.
- **Is privacy preserved properly?** Data deleted or restricted after the backup timestamp must not inadvertently reappear.
- **Are expired copies destroyed?** Are failures tracked and retention exceptions handled?

### 13.2. Trackable Metrics

| Metric | Meaning |
| --- | --- |
| Backup success rate and integrity check results | Detects risk of losing recoverability. |
| Rate of recovery tests meeting RPO/RTO | Measures designed recovery capability. |
| Percentage of personal data stores with clear policies and owners | Measures storage governance coverage. |
| Count of overdue copies not yet processed per policy | Detects unnecessary retention extension. |
| Count of unsynced deletion/edit requests across stores | Detects lifecycle state drift. |
| Count of restore tests failing due to deleted data reappearance | Evaluates post-recovery privacy workflow effectiveness. |
| Count of unclosed backup access exceptions | Detects privilege creep beyond need. |

Metrics must also follow minimization principles: reporting percentages, statuses, and appropriate task IDs is usually enough; there is no need to put full learner profiles into operational dashboards.

## 14. End-to-End Scenario: Database Loss on an Online Learning Platform

Suppose a platform has 200,000 accounts. The system stores learner data in a primary database, performs scheduled backups, and keeps snapshots to recover from human error. Two weeks before an incident, some learners requested data deletion and eligible requests were processed across active systems.

An operational incident renders the primary database unusable. Operations prepares to restore from a snapshot predating the deletion requests.

### Uncontrolled Approach

- Restore the snapshot directly into production and reopen immediately to users.
- Fail to check whether the snapshot contains deleted data.
- Fail to re-apply changes and rights requests post-snapshot.
- Keep temporary copies "in case needed."
- Treat successful restore execution as sufficient proof of complete recovery.

Consequences may include closed accounts or deleted data reappearing, stale learning info being processed outside appropriate scope, or data leaking in the recovery environment.

### Controlled Approach

1. **Determine recovery point** and expected data loss window per RPO.
2. **Verify snapshot integrity and security**, restoring into an isolated zone with restricted permissions.
3. **Reconcile data generated and changed since the backup timestamp**, including effective deletion/edit/restriction events.
4. **Sync related stores** such as caches, search, analytics, and partner systems per defined processing flows.
5. **Test business logic and access permissions**, verifying validly deleted profiles do not reappear in the service.
6. **Approve reopening service**, monitor errors, and clean up temporary restore copies per policy.
7. **Record outcomes and update recovery tests**, so the process can be demonstrated next time.

In distributed systems, not every post-backup change can be re-applied via a simple log. Consistent design, change logs, and testing workflows suited to real business data are required. Data unable to meet RPO or rights that cannot be re-applied must be explicitly evaluated before reopening the service.

### Discussion Questions

1. If only an old snapshot containing deleted data remains, what must be checked before reopening the service?
2. Why can immutable backups be both good for security and challenging for deletion requests?
3. Why does increasing snapshot frequency not equal reducing all privacy risks?
4. If a cloud provider replicates copies to another region, what must product and privacy teams review?

**Hint:** review purpose, copy scope, grounds and notice, recipients, retention limits, recoverability, and mechanisms for re-applying data-rights requests.

## 15. Checklist for Responsible Storage and Backup Design

Use this checklist when designing a new system or reviewing an active one.

### Data and Purpose

- [ ] Inventory exists detailing personal data fields, purposes, and owners per dataset.
- [ ] Unnecessary data is minimized before entering primary stores, logs, caches, analytics, and backups.
- [ ] Data flow diagram shows primary records, copies, and providers.
- [ ] Processing grounds and notice contents are verified when changing storage locations or purposes.

### Technical Design

- [ ] Data is protected in transit and at rest using appropriate measures.
- [ ] Backup, restore, and key management permissions are restricted, monitored, and revocable.
- [ ] Replicas, snapshots, and backups have clear roles; they are not treated as interchangeable mechanisms.
- [ ] RPO/RTO are defined per business needs and tested.
- [ ] Ability exists to detect failed backups, corrupted copies, and abnormal operations.
- [ ] Storage locations and recovery regions are evaluated, including data transfer obligations if any.

### Lifecycle and Privacy

- [ ] Each dataset has a retention policy, expiration conditions, and valid exceptions.
- [ ] Mechanisms exist to delete/anonymize data in primary sources and addressable copies per workflow.
- [ ] Backups have realistic expiration lifecycles and are restricted from non-recovery uses.
- [ ] Handling for deleted/modified personal data when restoring from older points is designed.
- [ ] Data subject rights workflows can verify outcomes across related stores.
- [ ] Test evidence, exception reports, and error-handling owners exist.
- [ ] Major changes to storage, copies, or retention periods undergo privacy impact review.

## Takeaways

**Storage and backups are two inseparable parts of the personal data lifecycle.** Security ensures data is not lost, exposed, or altered without authorization; privacy requires knowing why data and each copy exist, who has the right to use them, until when they are kept, where they are shared, and how processing ends. A good architecture ensures **recoverability when needed** while being able to **enforce and demonstrate privacy decisions**, even after restoring from an old copy.
