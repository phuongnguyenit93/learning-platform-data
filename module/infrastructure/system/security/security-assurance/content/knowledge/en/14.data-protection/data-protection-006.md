# Data Retention: Designing, Enforcing, and Verifying the Data Retention Lifecycle

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **data retention** and why organizations must govern **how long data is kept, why, where, who may access it, and what happens upon expiration**.
2. Distinguish *retention*, *archiving*, *backup*, *data minimization*, *deletion/erasure*, *sanitization*, *anonymization*, and *legal hold*; avoid mistaking UI removal for system-wide deletion.
3. Build a **retention schedule** from business purpose, asset type, start trigger (*retention trigger*), applicable obligations, and approved policies.
4. Track copies across databases, search indexes, object storage, logs, queues, caches, analytics, test data, backups, vendors, and recovery systems.
5. Design **lifecycle controls** to retain for the right duration, restrict access, delete when eligible, protect legal holds, and verify processing.
6. Analyze complex scenarios: deletion requests, retention duration changes, immutable snapshots, derived data, backup restores, and third-party dependencies.
7. Establish **risk-control-evidence mappings**, positive/negative/failure tests, and audit evidence to assess *design effectiveness* and *operating effectiveness*.
8. Apply concepts to a Java/Spring Boot system featuring transactions, payment schedules, databases, event brokers, logs, backups, and periodic cleanup jobs.

This lesson belongs to the **Data protection** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module focuses on **evidence-based evaluation that a system meets security objectives**, from risk assessment, security requirements, and controls to testing, auditing, finding remediation, and maintaining security assurance across development and operations. For data retention, the key question is not merely "is there a retention policy?" but **"do all data copies actually adhere to that policy, and do we have sufficient version-accurate evidence to assert it?"**

## 2. What Is Data Retention?

**Data retention** is the practice of defining and controlling **how long data is kept**, the retention purpose, access conditions, and disposition once the valid duration or purpose ends.

A practical retention policy must answer at minimum:

- **Which data?** Customer profiles, orders, transactions, security logs, export files, backup copies...
- **Why keep it?** Service delivery, investigation, warranty, accounting, auditing, contractual obligations, or legal obligations.
- **When does the clock start?** Record creation, transaction completion, account closure, contract termination, case closure...
- **How long is it kept?** Approved duration or condition, referencing the requirement source.
- **Who may access it while retained?** Differs across active data, archives, audit evidence, and backups.
- **What exceptions apply?** Legal holds, active incident investigations, disputes, or justified preservation duties.
- **What happens upon expiry?** Deletion, qualified anonymization, state transition, usage prevention, or managing copies incapable of selective deletion...
- **How is it evaluated?** Inventory records, queries, job logs, tests, copy reconciliation, and vendor evidence.

**Keeping data too long** extends exposure windows for data breaches, insider abuse, credential compromise, ransomware, and investigation overhead. **Deleting too early** can destroy information needed to deliver services, resolve disputes, recover, or meet obligations.

Thus, the goal is not "delete as early as possible in every case," but to **keep the right data, for the right purpose, for the right duration, and handle it properly when conditions change**.

### 2.1. Data Retention Is a Lifecycle Control, Not Just a Cron Job

A nightly job deleting records with old `created_at` timestamps **does not prove retention policy compliance** if:

- The system uses the wrong start trigger.
- Transactions carry longer retention obligations.
- A legal hold requires preservation.
- Data persists in search indexes, logs, caches, object stores, or vendors.
- Records deleted from the primary table were previously exported to downloadable files.
- The job fails silently without detection, retries, and reconciliation.
- Deletion mechanics conflict with backups/recovery or audit needs.

Therefore, data retention must be engineered as **a combined policy + architecture + operations + verification program**.

## 3. Distinguishing Retention from Related Concepts

| Concept | Purpose | Example | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Retention** | Governs continued data storage by duration/purpose | Retain transaction records until policy duration expires | Does not itself state where data resides or whether deleted |
| **Archiving** | Moves infrequently used info to long-term/different-cost storage | Move closed records to a controlled archive store | Archives remain **retained data**, not deletion |
| **Backup** | Enables recovery after incidents or data loss | Database and object storage snapshots | Backups are not an "infinite data warehouse" to evade retention |
| **Data minimization** | Limits data collected/processed relative to need | Store transaction ID instead of full identity payload | Collecting less does not replace duration policies |
| **Data deletion** | Removes data from a store/record set per design | Purge expired records in database | Copies and physical erasure issues may remain |
| **Erasure / sanitization** | Renders data inaccessible or unrecoverable per target assurance level | Sanitize media prior to disposal/reassignment | Requires specifying method, scope, and verification |
| **Anonymization** | Transforms data so it can no longer link to individuals per suitable criteria | Statistical report removing re-identification feasibility as needed | Hashing IDs alone is typically **pseudonymization**, not default anonymity |
| **Pseudonymization** | Replaces direct identifiers with codes while keeping conditional linkability | Reference ID backed by a separate mapping table | Remains data requiring protection and retention governance |
| **Legal hold** | Temporarily preserves scoped datasets due to valid legal/investigative needs | Retain dispute-related records even after normal expiry | Does not permit holding all unrelated data indefinitely |

These mechanisms relate to one another yet **serve different purposes**. For example, backups may temporarily retain data deleted from the primary database due to backup lifecycles; this must be accurately documented and controlled during restoration.

## 4. From Risk Assessment to Retention Objectives

A security assurance program should begin with **assets, threats, and obligations** rather than copying one fixed retention number across the entire system.

Examples:

| Asset | Risk Scenario | Control Objective |
| --- | --- | --- |
| Customer profiles | Stale data persists too long and suffers unauthorized access | Do not keep personal fields beyond permitted duration/purpose |
| Transaction ledger | Deleted before record-keeping obligations end, breaking reconciliation | Retain necessary records with protection and traceability |
| Security logs | Logs purged too early, preventing incident investigation | Ensure critical logs remain available for the defined window without tampering |
| Export files | Links and sensitive data copies linger after tasks conclude | Enforce expiry, access limits, and post-expiry purge mechanisms |
| Backups | Old data or secrets leak via backup copies | Protect, bound lifecycles, and restore within proper scope |
| Data warehouse | Personal data copies exceed analytics purposes | Keep only approved fields/linkability with duration and deletion/de-identification |
| Provider data | Vendor keeps information after service termination | Establish responsibilities, durations, and third-party disposal evidence |

### 4.1. Verifiable Control Objectives

A weak statement:

> "Data is retained according to regulations."

A stronger statement:

> For each data type within the payment service scope, the organization must define **purpose, requirement source, retention trigger, and effective duration**; all copies under management responsibility must be protected during retention and disposed of upon expiry unless a valid exception applies, backed by **verifiable evidence tied to environment, version, and operational period**.

This objective is stronger because it specifies **targets, policy inputs, handling mechanisms, and proof criteria** without hardcoding an arbitrary timeframe.

## 5. Determining Retention Periods: Legal, Contractual, Business, and Security

Retention periods depend on **country/jurisdiction, information type, industry, processing purpose, contracts, and actual obligations**. No universal rule states "keep all personal data for 30 days" or "keep all logs for 7 years."

Sources can be categorized as:

1. **Mandatory obligations:** Laws or regulations applicable to the data/process.
2. **Contractual obligations:** Agreements with customers, data processors, or suppliers.
3. **Valid business purposes:** Service delivery, customer care, warranty, reconciliation, or auditing.
4. **Security needs:** Logs for detection/investigation, backups for recovery, control evidence.
5. **Approved internal policies:** Data classification standards, retention schedules, and review milestones.
6. **Preservation exceptions:** Legal holds, disputes, valid investigative requests, unfinished obligations.

Sources may introduce **conflicting or overlapping conditions**. Data stewards/owners, Legal/Privacy, business units, and Security must clarify applicability scope, resolve conflicts under authorized policy, and document decisions.

### 5.1. Two Opposite Mistakes

**Mistake A — Deleting on request without checking obligations:** A customer closes an account; the app deletes all transaction history immediately, even though certain records must be retained under applicable obligations.

**Mistake B — Keeping indefinitely "just in case":** A service keeps all debug payloads and ID document photos past their purpose merely because "auditors might want them," with no justification, expiry, or owner.

Good practice is to **separate data/fields by purpose and obligation**, restrict access to parts still required, delete copies no longer needed, and clearly document the rationale.

### 5.2. Never Treat Illustrative Durations as Obligations

In this lesson, intervals like "7 days," "90 days," or "5 years" help illustrate algorithms. Where used, they are **hypothetical values for testing**, not interpretations of Vietnamese law or mandatory standards. Production systems must pull durations from an **approved retention schedule and versioned requirement sources**.

## 6. Retention Schedule: The Central Governance Record

A **retention schedule** is a catalog specifying **under what conditions each data class is retained**, who is accountable, and how it is handled upon expiration.

A record should include:

| Field | Meaning |
| --- | --- |
| Data class / record type | Data category and specific description |
| Business purpose | Approved retention purpose |
| Legal/contract/policy basis | Obligation source, version, applicable jurisdiction, and decision-maker |
| Data owner | Party accountable for purpose/classification/retention |
| System/location | Database, object store, SIEM, analytics, vendor, or backup |
| Retention trigger | Event starting the clock, from a verifiable source |
| Retention period/condition | Time duration or expiration condition |
| Disposition action | Purge, archive then purge, valid anonymization, or other method |
| Hold/exception handling | Conditions and authority for suspending disposition |
| Access while retained | Who may use the data and for what purpose |
| Evidence/verification | Reports, tests, and logs proving accurate retention/deletion |
| Effective date/review | Effective schedule version and review triggers |

### 6.1. Hypothetical Retention Schedule Example

**Durations in this table are illustrative training data only, not requirements from any law or standard.**

| Data Class | Trigger | Illustrative Duration | Disposition | Owner |
| --- | --- | --- | --- | --- |
| API debug traces containing no required records | Trace creation time | 14 days | Purge from log store per lifecycle | SRE |
| Export CSV file serving one ticket | File creation time | 48 hours | Revoke links and purge object per policy | Product/Service Owner |
| Response cache containing personal data | Cache insertion/refresh | Minutes or hours per policy | Expire/invalidate and restrict content | Engineering |
| Closed support ticket | Valid case closure date | 180 days | Delete unneeded parts; controlled archive for required parts | Customer Support Owner |
| Transaction records subject to record-keeping | Business completion event per applicable rules | Per verified legal schedule; do not assign fake numbers | Store protected; purge once eligible | Finance/Legal/Data Owner |
| Database backup | Snapshot timestamp | Per approved backup/DR policy | Expire snapshot; handle media/keys properly | Platform/SRE |

**Do not copy illustrative numbers into production.** More important than numbers are **trigger semantics, copy scope, decision authority, and execution evidence**.

## 7. Retention Triggers and Determining Expiration

A common mistake is using `created_at` as the start point for all data. In reality, retention clocks can start on many events:

- Record creation date.
- Transaction completion/reconciliation date.
- Contract end date.
- Successful user account closure date.
- Ticket closure or investigation completion date.
- Date a newer record version supersedes an older one.
- Date a specific obligation ends or condition is confirmed.
- Creation time of a temporary copy, such as an export or cache entry.

One way to express this:

\[
expiration\_time = retention\_trigger\_time + approved\_retention\_period
\]

This formula applies only to policies **calculated from a point in time plus a duration**. Some rules require calculations based on **fiscal year-end, condition fulfillment, or other business events**; implement the corresponding rule logic rather than adding a constant.

### 7.1. Timestamps Must Come from Trusted Sources

Never trust a client-submitted "case closed date" if it can arbitrarily alter retention windows. From an assurance perspective, establish:

- Which event starts the retention clock?
- Which actor/system is authorized to create or modify that timestamp?
- Can `completed_at` be backdated or edited?
- Is there an audit trail for status and timestamp changes?
- If a status is reopened, what policy dictates whether the clock resets or preserves prior elapsed time?
- Does the system use UTC `Instant` or calendar interpretation by timezone/legal day?
- When defining "year" or "month," how are leap days, DST, and calendars handled?

Define this **precisely in policy**, never leaving cleanup jobs to guess.

### 7.2. Eligible Date Differs from Purge-Permitted Date

Records may pass their normal expiration date yet **must not be purged** because a legal hold or another obligation remains active. Distinguish:

- `eligible_at`: When the record becomes eligible for scheduled disposition review.
- `hold_status`: Whether additional preservation conditions apply.
- `disposition_approved_at`: If policy requires explicit approval.
- `purged_at`: When deletion executed in a specific storage system.
- `replica_completed_at`: When in-scope copies were verified processed.

Having `eligible_at < now` alone does not permit immediate deletion everywhere.

## 8. Data Inventory and Data-Flow Mapping

Enforcing retention requires knowing **where data traveled**. Listing only the "primary database" fails when the app distributes the same data along multiple paths.

```mermaid
flowchart LR
    U["Users / Partners"] --> API["Spring Boot API"]
    API --> DB[("Primary Database")]
    API --> MQ["Event Broker"]
    API --> LOG["App Logs / APM / SIEM"]
    API --> EX["Export Service"]
    DB --> CDC["CDC / ETL"]
    CDC --> WH["Data Warehouse / Analytics"]
    DB --> BK["Backup / DR Snapshots"]
    MQ --> WK["Workers"]
    WK --> OBJ["Object Storage"]
    EX --> OBJ
    OBJ --> V["Vendors / Downloads"]
    DB --> CACHE["Cache / Search Index"]
```

Copies to inspect:

1. **Transactional stores:** Primary DB, history tables, audit/event stores, materialized views.
2. **Secondary storage:** Read replicas, caches, search indexes, document/object storage.
3. **Asynchronous data:** Broker topics, dead-letter queues, retry payloads, and outboxes.
4. **Observability:** Application logs, access logs, traces, crash dumps, SIEM, and APM.
5. **Analytics:** ETL/CDC, data warehouses, lakes, ML datasets, derived features.
6. **User-facing artifacts:** Exports, reports, downloads, notification attachments.
7. **Recovery media:** Snapshots, backups, offline copies, disaster recovery.
8. **Non-production:** Staging, sandboxes, QA test fixtures, real-data clones.
9. **Third parties:** Payment providers, SaaS, infrastructure providers, and data processors.
10. **Human workflows:** Email attachments, shared drives, investigation docs, and audit records.

### 8.1. Data Lineage Is More Useful Than a Product List

For each data type, record:

> **Origin -> transmission/transformation points -> existing copies -> owner -> applicable policy -> purge/de-identification method -> evidence.**

For instance, a backend change does not merely add a PII column to a database. It may inject PII into **event JSON payloads, error logs, or CSV exports**. Until the data inventory is updated, retention coverage cannot be claimed complete.

## 9. Principles for Designing Retention Controls

### 9.1. Purpose Limitation and Data Minimization

Keep data strictly for its purpose; never use "might be useful later" as an open-ended excuse. If a report only needs statistics, consider **aggregating or de-identifying data** instead of retaining personal records long term.

### 9.2. Identifiable and Approved Policies

Durations must tie to `policy_id`, version, requirement source, owner, and effective date. Avoid letting individual services hardcode arbitrary durations unknown to governance.

### 9.3. Separation of Duties

Anyone authorized to alter retention policies, place legal holds, or wipe archives wields high impact. Segregate duties commensurate with risk, require approvals and audits; never allow an operational job to alter both its own eligibility criteria and its evidence.

### 9.4. Least Privilege During Retention

Retained data does not mean unrestricted access for all purposes. Once a ticket closes, records kept for dispute resolution can move to a restricted store and disappear from everyday support views.

### 9.5. Disposition Must Complete Across Copies

A purge operation must specify where data is deleted, where it expires under a separate lifecycle, and where vendor confirmations are needed. **Never equate deleting the primary record with deleting all data.**

### 9.6. Error Handling and Idempotency

Jobs must behave safely across retries, restarts, network drops, and duplicate events. Never delete out-of-condition records; if partial deletion occurs, detect and resume processing in a controlled manner.

### 9.7. Traceability and Evidence

Every claim of "deleted per policy" must trace to **data type, scope, policy version, job/run ID, outcome, reconciliation, and limitations**. Never log raw deleted data just to prove it was deleted.

## 10. Lifecycle State Machine: From Creation to Disposition

A practical workflow typically spans multiple stages:

```mermaid
flowchart TD
    A["Purposeful data creation/collection"] --> B["ACTIVE: authorized processing"]
    B --> C["INACTIVE / CLOSED: operational purpose changes"]
    C --> D{"Remaining obligation or retention purpose?"}
    D -- "Yes" --> E["ARCHIVED/RESTRICTED: reduce access, track duration"]
    D -- "No" --> F["ELIGIBLE_FOR_DISPOSITION"]
    E --> H{"Valid legal hold or exception?"}
    F --> H
    H -- "Yes" --> I["ON_HOLD: retain within scope, restrict permissions"]
    I --> J["Review / release hold under authority"]
    J --> H
    H -- "No" --> K["Purge/anonymize per approved rule"]
    K --> L["Propagate to replicas/cache/index/vendors"]
    L --> M["Verify, evidence, closure"]
    M --> N["Track backups remaining in separate lifecycle"]
```

**Not all data passes through archiving.** Short-lived caches may expire directly; mandatory retention records may shift into a restricted state without physical relocation.

### 10.1. Legal Holds Do Not Automatically Reset Retention Clocks

If a record passes its normal duration while a legal hold applies, the system retains it under the exception. Once the hold releases, **re-evaluate all active obligations** and execute disposition. Do not automatically start a brand-new standard retention period unless justified policy demands it.

### 10.2. Archiving Does Not Reduce Risk If Access Remains Broad

Moving data from a database to object storage while leaving the bucket open to developers, workers, or analytics **solves neither need-to-know nor retention protection**.

Archives require policies for:

- Access by purpose and role.
- Encryption/key management where appropriate.
- Immutability/WORM when justified, with a defined lifecycle.
- Audit events and retrieval permissions.
- Search/retrieval capability for obligations without permitting out-of-purpose exploitation.
- Disposition conditions upon expiration.

## 11. Legal Hold: Scoped Preservation with Evidence

A **legal hold** or comparable justified preservation measure may require temporarily retaining data tied to a case, investigation, or dispute.

A system should record:

| Hold Attribute | Meaning |
| --- | --- |
| Hold ID/case ID | Unique identifier for the preservation instruction |
| Authority/approver | Authorized source/unit per policy |
| Scope | Relevant record types, customers, transactions, periods, or object sets |
| Reason | Preservation purpose and basis |
| Effective time | When the hold takes effect and applicability scope |
| Current state | Active, under review, released, revoked per workflow |
| Owner/reviewer | Person checking ongoing retention necessity |
| Access controls | Who may view, extract, or process held data |
| Release decision | Who approves termination and supporting evidence |
| Audit/evidence | Scope edits, approvals, blocked purge jobs, and history |

### 11.1. Critical Rule: Purges Must Never Override Holds

When a record reaches expiration yet an active hold applies:

1. The cleanup job checks holds against an approved source.
2. Records inside the hold scope are not purged.
3. The system records required counts/technical IDs without exposing content.
4. Holds undergo periodic or trigger-based review.
5. Upon approved release, the job re-evaluates retention and other obligations.
6. If eligible, disposition executes and is verified.

Never let bulk deletion scripts or vendor TTLs **bypass holds** where holds must govern that data. Choose architectures/lifecycle tools supporting scoped preservation or design valid preservation copies.

### 11.2. Never Use Legal Holds as a "Keep Forever Switch"

Applying broad holds across entire datasets without justification, owners, or reviews turns into **indefinite retention bypass**. This creates confidentiality and governance risks. Ensure hold creation, modification, and release are governed, traced, and reviewed.

## 12. Deletion Requests and Data Subject Rights

A "delete my data" request does not necessarily trigger immediate erasure of every record; scope and timing depend on **request scope, requester verification, and ongoing obligations**.

General workflow:

1. Intake request through a managed channel.
2. Verify identity/representation authority appropriately to prevent deleting someone else's profile.
3. Locate relevant data types and copies via the data inventory.
4. Cross-check processing purposes against continuing retention obligations, legal holds, or exceptions.
5. Determine what can be deleted, what must remain restricted, and processing timelines.
6. Dispatch disposition tasks across systems, including data processors where appropriate.
7. Track progress, handle errors, and record evidence without over-retaining personal details.
8. Communicate outcomes/limitations per applicable policy and obligations.

### 12.1. Account Closure Differs from Ledger Deletion

Hypothetical banking example:

- A user account may close and lose service access.
- Certain profile/marketing records may lack ongoing purpose and require deletion/de-identification.
- Certain transaction records may require retention under applicable obligations.
- Retained data must **reduce access permissions and stop being used for terminated purposes**.

**Account closure does not automatically equate to data erasure**, and record-keeping obligations do not justify continuing to send promotional marketing.

## 13. Handling Active Database Data: Soft Delete vs. Hard Delete

### 13.1. Soft Delete

Soft delete typically sets a flag like `deleted_at`, `is_deleted`, or transitions record status.

**Benefits:** Supports business workflows, recovering from accidental edits, sync, and traceability per design.

**Limitations:** Data **still exists** in the database, snapshots, and indexes; a query missing a filter can return "deleted" records; users with direct DB read access can still view it without additional controls.

Therefore, soft delete is a **visibility and state change**, not permanent deletion.

### 13.2. Hard Delete and Purge

Hard delete removes records via database/storage mechanisms. Yet you must still consider:

- Are there **foreign keys** and child/history tables holding copies or linked data?
- Do binlogs/WAL/CDC, replicas, or snapshots retain the data?
- Did search indexes/warehouses previously ingest the payloads?
- Must archives or legal holds be preserved?
- Does the database guarantee block-level physical erasure? Rarely inferable from one SQL statement.
- Upon backup restore, could purged records reappear?

**Application-layer purges** are just one piece of the deletion lifecycle; disposition policies must describe **assurance level and completion scope**.

### 13.3. Defining Completion Standards

Example two milestones:

- **Operational deletion:** Records are no longer accessible via defined operational systems after a bounded processing cycle.
- **Full lifecycle expiration:** Associated backup/snapshot copies have expired or been processed via approved methods; no out-of-policy reappearance remains possible.

Clearly state **which case proves which milestone**; never report full deletion when only the primary database completed.

## 14. Caches, Search Indexes, Event Brokers, and Dead-Letter Queues

### 14.1. Caches

TTL helps cache entries expire, yet verify:

- Which timestamp anchors TTL and whether reads extend it?
- Does key/value contain sensitive data or metadata only?
- When users lose access, can stale cached responses still be retrieved?
- Are there cache replicas, snapshots, or disk persistence?
- Does an invalidation mechanism fire upon user deletion requests?

TTL is a useful **retention control**, yet requires verification against actual architecture and configurations.

### 14.2. Search Indexes

When records leave the database, search indexes may retain names, partial account numbers, ticket contents, and metadata until the next sync.

Actions required:

1. Trace document IDs back to source records.
2. Emit events or run reconciliation to update/delete.
3. Monitor indexing pipelines in case CDC fails.
4. Verify search queries return no expired info and legacy aliases/indexes no longer serve traffic.
5. Manage separate search snapshots if enabled.

### 14.3. Event Brokers and Outboxes

Brokers often configure retention per topic, size, or duration. Identify **payloads containing personal data and required retention windows**, never assuming events are harmless.

- Topic/queue retention must have justification rather than unchecked long defaults.
- Dead-letter queues can preserve failed payloads indefinitely; enforce dedicated retention and permissions.
- Outbox and inbox/idempotency tables need separate durations aligned with retry and reconciliation risks.
- Replaying historical events must not resurrect records already purged under policy.
- If historical events are needed for auditing, **strip sensitive data or use dedicated audit mechanisms**, rather than keeping full payloads forever.

### 14.4. Logs and Traces

Application logs, APM, error tracking, and SIEM can capture PII via query strings, exceptions, request bodies, or debug payloads. Data retention must coordinate with **log minimization**, log retention policies, and log read permissions. A job log stating "deleted 120 records" is far less sensitive than logging every deleted name and account number.

## 15. Backups, Snapshots, and Disaster Recovery

Backups serve **recovery**, not permanent storage evading data-handling rules. At the same time, not all backup systems support **deleting a single record inside an immutable snapshot** without breaking recovery integrity.

### 15.1. Describe Backup Retention Separately

A backup policy must define:

- Which systems/data are backed up.
- Frequency, versions, backup types, and expiration cycles.
- Storage, regions, and access/decryption permissions.
- Protection against unauthorized deletion/tampering, ransomware, and copy exposure.
- How long backups retain records after primary purge.
- Whether specific record-keeping obligations and legal holds affect backups.
- Restore mechanisms ensuring **deleted data is not reactivated against policy**.
- Evidence of backup expiry, restore tests, and media disposal.

**Never claim "immediately deleted from all backups"** if the system cannot support that operation. Document actual architecture, limits, expiry schedules, and copy safeguards.

### 15.2. Restores Can Resurrect Expired Data

A failure mode:

1. On Day D, a user's valid deletion request executes on the primary database.
2. On Day D+1, the system must restore from a pre-Day-D snapshot.
3. The snapshot contains data purged on Day D.
4. If the app serves the restored snapshot without reconciliation, deleted data reappears.

A proper design needs **reconciliation of confirmed disposition instructions**, backed by sufficiently trusted logs/evidence or protected suppression mechanisms, before serving restored data per policy.

Never assume a single tombstone list is a silver bullet; suppression records may need minimal identifiers, protection, and their own lifecycle/trusted source.

### 15.3. Snapshot Immutability and Holds

Immutable snapshots defend against destructive tampering, yet complicate per-subject disposition. Security Architects must analyze **protection levels, backup lifecycles, recoverability, legal holds, access restrictions, and expiration timing**, then reason about residual risks using real data.

## 16. Data Warehouses, Analytics, ML, and Derived Data

Data generated from source records is not automatically exempt from retention.

Datasets to inspect:

- ETL and staging tables.
- Raw data lakes, parquet/object partitions.
- Data warehouses and materialized views.
- Feature stores and ML training sets.
- BI/analytics reports and extract files.
- Data products shared with external teams/parties.
- Mapping tables linking raw identifiers to pseudonyms.

### 16.1. Derived Data Can Still Be Identifiable

Examples:

- Replacing `customer_id` with a hash while keeping address, transaction date, activity patterns, and a lookup table can **still allow re-identification**.
- An aggregate showing numbers for a single-customer cohort exposes that person's details.
- Embeddings or models can risk data leakage under specific conditions; never assume "fed into ML means personal data vanished."

Evaluate **contextual re-identifiability**, not merely the technical step just executed.

### 16.2. Data Contracts for Downstream Consumers

A data-flow contract may specify:

| Attribute | Example |
| --- | --- |
| Source | Transaction API / `transaction_completed` event |
| Data classes | Reference, amount, status, approved PII fields |
| Purpose | Approved reconciliation or analytics |
| Consumer | Reconciliation service / analytics team |
| Allowed retention | Separate policy and conditions by purpose |
| Prohibited copies | Do not write raw sensitive payloads into debug logs |
| Disposition signal | Record expiry, delete event, batch reconciliation |
| Evidence | Consumer config, purge report, reconciliation test |
| Responsible owner | Data/consumer team and data owner |

When onboarding consumers, retention reviews must happen **before new data flows into that system**.

## 17. Third-Party Retention and Data Accountability

Payment providers, SaaS, analytics, cloud storage, or external support may process data and keep copies.

A **shared-responsibility matrix** must answer:

1. Which party decides purpose/duration and which processes on behalf of the other?
2. What do contracts, terms, and applicable obligations require on retention/disposition?
3. Are sub-vendors or subprocessors involved?
4. Can deletion/processing cessation be requested at record or full-dataset granularity?
5. Do vendors maintain separate backups and what are their expiry schedules?
6. Upon contract termination, how is data exported/transferred/retained/deleted?
7. What evidence proves deletion executed and what limits remain?
8. If a provider supplies only generic documentation, is it sufficient to support claims for this specific data?

### 17.1. Sharing Example

An app sends a payment provider data needed to execute instructions. The provider may carry its own record-keeping obligations; the application owner **does not directly control every external copy**.

For assurance:

- Record source, purpose, scope, and contractual duties.
- Avoid sending unnecessary extra fields.
- Distinguish retention of app-controlled copies from the provider's independent obligations.
- Preserve evidence of requests sent or disposition confirmations received where appropriate.
- Disclose what **lies outside direct verification reach**.

A certificate or single contract clause **does not itself prove every third-party record was deleted**.

## 18. Secure Deletion, Media Sanitization, and Cryptographic Erasure

### 18.1. Logical Deletion Differs from Media Sanitization

On many systems, deleting files or rows unlinks metadata while physical bytes linger temporarily across filesystems, storage layers, or backups. Distinguish **application-level inaccessibility** from **irrecoverability assurance via sanitization methods**.

When media is reused, disposed of, transferred, or retired, organizations may consult appropriate **media sanitization** guidance (such as the applicable version of the NIST SP 800-88 family), selecting methods commensurate with **media type, data, risk, and vendor responsibilities**.

### 18.2. Cryptographic Erasure

**Cryptographic erasure** relies on properly encrypted data where **keys required for decryption are handled to render data unrecoverable at the target assurance level**.

It is not "just rotate the key":

- If old keys, key backups, escrow, or plaintext copies persist, data remains readable.
- If a key is shared across data that must be retained, destroying it destroys valid data.
- Algorithm quality, key management, copy storage locations, and key-destruction verification determine assurance levels.
- Retain evidence of key lifecycles and encryption scope, not just a "rotation succeeded" log.

### 18.3. Anonymization Is Not a Simple SQL Command

Dropping a `name` column and hashing `customer_id` does not automatically render data "anonymous." Evaluate remaining attributes, cross-linkable sources, and contextual re-identifiability. Until criteria are met, continue governing it as risk-bearing data.

## 19. Designing a Retention Engine: Policy, Eligibility, Holds, and Disposition

An architecture may include:

1. **Policy registry:** Policy ID, version, requirement source, effective window, disposition rules.
2. **Data catalog:** Data classes, locations, owners, data lineage.
3. **Event/time source:** Retention start timestamps anchored in trusted business activities.
4. **Eligibility evaluator:** Determines whether a record meets eligibility criteria.
5. **Hold registry:** Active holds with scope and authority.
6. **Disposition orchestrator:** Dispatches tasks to stores/consumers, tracks retries and status.
7. **Adapters:** DB, object store, search, cache, analytics, vendor, backup lifecycles.
8. **Evidence ledger:** Data-minimized logs of decisions/policy/run IDs, outcomes, errors, and exceptions.
9. **Reconciliation:** Cross-checks eligible records against unprocessed copies.
10. **Monitoring:** Detects backlogs, drift, failed jobs, and overdue hold reviews.

### 19.1. Pre-Purge Decision Flow

```mermaid
flowchart TD
    A["Data with trigger and policy"] --> B["Evaluate eligibility per active rule"]
    B --> C{"Due for disposition?"}
    C -- "No" --> K["Continue controlled retention"]
    C -- "Yes" --> D["Check other obligations and active holds"]
    D --> E{"Continued retention required?"}
    E -- "Yes" --> F["Retain in scope; review and audit rationale"]
    F --> K
    E -- "No" --> G["Create operation with ID and scope"]
    G --> H["Purge/anonymize across active stores"]
    H --> I["Propagate to copies / vendors per contract"]
    I --> J{"Reconciliation and evidence complete?"}
    J -- "No" --> L["Retry/escalate, record partial failure"]
    L --> I
    J -- "Yes in scope" --> M["Close; manage remaining backup lifecycle"]
```

**Purge jobs must not infer legal grounds** from column names. Policies must be set by authorized owners and remain auditable.

### 19.2. Explicit Disposition States

| State | Meaning |
| --- | --- |
| `ACTIVE` | Data continues serving permitted purposes |
| `RESTRICTED` | Primary purpose ended; data retained with narrowed permissions |
| `ELIGIBLE` | Meets schedule criteria; pending final hold/obligation checks |
| `ON_HOLD` | Must be preserved under active valid decision |
| `PURGE_REQUESTED` | Operation created with explicit rule and scope |
| `PARTIALLY_PURGED` | Some copies processed; failures or pending targets remain |
| `PURGED_IN_SCOPE` | Defined in-scope stores confirmed processing |
| `AWAITING_BACKUP_EXPIRY` | Active data deleted; backups remain inside valid lifecycle |
| `CLOSED_VERIFIED` | Evidence supports completion per published definition |

State names are examples. What matters is **never displaying a green "deleted" status while unprocessed copies remain**.

## 20. Java/Spring Boot Example: Safely Computing Eligibility

Suppose a service stores payment support tickets. Retention policies are managed outside code; tickets normally expire after `closedAt`, yet must not be purged if obligations/holds exist.

### 20.1. Domain Policy Pseudocode

```java
public record RetentionDecision(
        boolean eligible,
        boolean blockedByHold,
        String policyId,
        String policyVersion,
        Instant evaluatedAt,
        String reason) {}

public RetentionDecision evaluate(
        SupportCaseMetadata record,
        RetentionPolicy policy,
        Instant now) {

    if (record.closedAt() == null) {
        return new RetentionDecision(
            false, false, policy.id(), policy.version(),
            now, "case-not-closed");
    }

    // Method implemented by policy engine per approved schedule and obligations;
    // never assume createdAt + constant days.
    Instant eligibleAt = policy.computeEligibleAt(record.closedAt());

    if (now.isBefore(eligibleAt)) {
        return new RetentionDecision(
            false, false, policy.id(), policy.version(),
            now, "retention-not-expired");
    }

    // Hold check must use a trusted source with matching record scope.
    boolean held = retentionHoldService.hasActiveHold(
        record.tenantId(), record.caseId(), now);

    if (held) {
        return new RetentionDecision(
            false, true, policy.id(), policy.version(),
            now, "active-retention-hold");
    }

    if (otherObligationService.mustKeep(record, now)) {
        return new RetentionDecision(
            false, false, policy.id(), policy.version(),
            now, "other-obligation-active");
    }

    return new RetentionDecision(
        true, false, policy.id(), policy.version(),
        now, "eligible-for-controlled-disposition");
}
```

This is **pseudocode**; interfaces are undefined and not built-in Spring Boot libraries. Its goal is to demonstrate **separating policy from decisions**, rather than hardcoding a day count inside a scheduler.

### 20.2. Essentials Before Production Use

- **Concurrency/race:** A hold may be placed while a job runs; enforce consistency checks right before irreversible actions.
- **Authorization:** Who can edit `closedAt`, create policies, or open holds?
- **Policy snapshot:** If the retention schedule changes mid-run, operations must record the exact rule version applied.
- **Time handling:** Dates and timezones, month-end/year-end rules, clock skew.
- **Atomicity:** Disposition spanning DBs and external stores cannot fit inside one simple ACID transaction.
- **Idempotency:** Retries must neither purge extra data nor record false conclusions.
- **Monitoring:** Detect broken jobs, overdues, mismatches, and alert on critical errors.
- **Data minimization:** Evidence logs hold only sufficient metadata, never raw records.

### 20.3. Never Auto-Delete Based on "Plausible-Looking Conditions"

Business-hazardous SQL example:

```sql
-- ILLUSTRATES A FLAWED APPROACH ONLY; DO NOT RUN ON LIVE SYSTEMS.
DELETE FROM support_case
WHERE created_at < :arbitrary_cutoff;
```

It ignores **closure dates, other obligations, legal holds, record relationships, and copies**. It risks accidental deletion and misleading assurance reports.

### 20.4. Use IDs and States Instead of Immediate Bulk Deletes

An implementation pattern:

1. Identify eligible records via bounded queries driven by the policy engine.
2. Create a `DispositionOperation` with ID, policy version, scope, timestamp, and risk guardrails.
3. Re-verify eligibility and holds **immediately prior to commit** under the designed consistency model.
4. Restrict data access once disposition is approved, if the workflow includes this step.
5. Purge in size- and rate-limited batches; log reconcilable results.
6. Dispatch downstream tasks via reliable mechanisms (outbox/events or equivalent).
7. Retry failed adapters; never report `CLOSED_VERIFIED` while inconsistencies persist.
8. Handle backups per lifecycle and defined restore suppression.

This pattern requires **transaction consistency and legal hold semantics review** prior to production; never infer legality from a sample implementation.

## 21. Databases and Relational Data: Prevent Bad Cascade Deletes

When a primary record links to other tables, define **retention by data type** instead of blindly cascading everywhere.

Example:

- `customer_profile` holds marketing and contact info.
- `transaction_ledger` holds financial records with dedicated obligations.
- `support_case` and `case_attachment` retain from case closure.
- `audit_event` serves traceability with its own retention window.
- `idempotency_record` prevents duplicates within a business window.
- `export_file` is a short-lived downloadable copy.

If deleting `customer_profile` cascades into deleting required `transaction_ledger` rows, that is a data-model and retention flaw.

### 21.1. Decouple Active Identifiers from Required Records

One approach to evaluate is retaining **references needed for reconciliation** while removing or reducing links to unneeded data within permitted obligations. Never arbitrarily sever links in ways that break ledger integrity, audits, or mandatory evidence.

Coordinate with **data models, foreign keys, referential integrity, backups, data owners, and Legal/Finance**.

## 22. Practical Scenario: Data Retention for a Java/Spring Boot System

### 22.1. Hypothetical Architecture

A money transfer platform comprises:

- **Spring Boot Transfer API** creating transactions and payment schedules.
- **PostgreSQL** storing accounts, transfer instructions, schedules, and support cases.
- **Scheduler, broker, and payment workers** executing recurring schedules.
- **Payment provider** executing transactions.
- **Object storage** holding export files and certain documents.
- **Search index and analytics pipeline** supporting customer care/reconciliation.
- **Central logging/SIEM**, backup snapshots, and staging environments.
- **Data owner, SRE, AppSec, Legal/Privacy, Finance** holding distinct responsibilities.

### 22.2. Three Data Classes with Distinct Retention

| Data Class | Why Retained | Trigger | Challenges to Solve |
| --- | --- | --- | --- |
| **Transaction records** | Reconciliation, accountability, applicable obligations | Business event per approved schedule | Do not delete early or corrupt state |
| **Support case/attachments** | Resolve requests and disputes | Case closed/task completed | Separate unneeded data from retained obligations |
| **Export CSVs/diagnostic traces** | Short-term operational aid | File/trace creation time | Do not retain sensitive copies without remaining purpose |

One rule cannot apply to all three. A retained transaction record may still have **export copies prohibited from long-term storage**.

### 22.3. Lifecycle of One Support Case

1. A customer inquires about a transaction and opens ticket T.
2. Support Portal displays need-to-know details and logs metadata.
3. Staff exports a report for case T with proper approval.
4. Ticket closes, starting the case retention clock per policy.
5. The export file carries a separate shorter retention window from creation time.
6. Analytics receives reconciliation-needed fields under its own policy.
7. A legal hold applies to dispute-related transactions where justified.
8. When the case expires while the hold remains active, records in hold scope are preserved; export files outside hold scope do not stay forever by default.
9. Upon hold release, the retention engine re-evaluates obligations and conditions, then processes the right copies.
10. When an old backup is restored, reconciliation ensures completed dispositions are not reversed against policy.

This is a **hypothetical learning scenario**, not an interpretation of real banking record-retention laws.

### 22.4. Risk-Control-Evidence Matrix for the Case

| Risk ID | Scenario | Primary Controls | Required Evidence |
| --- | --- | --- | --- |
| RET-01 | Export file persists too long and is downloaded improperly | TTL/lifecycle, scoped access, disposition job | Export expiry tests, object existence/access tests |
| RET-02 | Old tickets never purged | Eligibility engine, scheduler, monitoring | Policy queries, job reports, and reconciliation |
| RET-03 | Required transaction deleted prematurely | Data-class policies, hold/obligation checks, approvals | Negative deletion tests, policy reviews, audit trails |
| RET-04 | Backup restore resurrects purged records | Backup lifecycle, restore suppression/reconciliation | Restore exercises and checks on disposed data |
| RET-05 | Search index retains deleted data | CDC/delete propagation, index reconciliation | Search negative tests and lag metrics |
| RET-06 | Logs/traces capture raw customer payloads | Logging minimization, lifecycles, access controls | Log inspections and SIEM retention configs |
| RET-07 | Vendor retains copies indefinitely | Contracts/control duties, verification | Scoped vendor evidence, deletion request trails |
| RET-08 | Legal hold fails to block batch purge | Hold registry, transaction/race controls, auditing | Tests with holds before/during jobs, audit decisions |
| RET-09 | Retention rules altered to purge early or keep forever | Policy reviews, RBAC, change control | Policy versions/provenance, change approvals |
| RET-10 | Staging holds production clones without TTL | De-identification, test-data governance | Inventories, access/expiry reviews, deletion tests |

### 22.5. Hypothetical Finding: Legal Hold Bypassed

A controlled test creates expired ticket T and places a valid hold. Cleanup still deletes the ticket because SQL checks only `closed_at` and record age.

Analysis:

- **Finding:** Purger fails to check holds under concurrency or against the authoritative policy source.
- **Risk:** Loss of required preserved data, impaired dispute resolution, and violation of applicable obligations.
- **Root cause:** Cron job decoupled from the hold registry, lacking pre-purge guards.
- **Treatment:** Add consistently designed policy/hold enforcement with logging and permission controls.
- **Verification:** Test hold placed before job, hold placed mid-job, hold release, job retries, and records with other obligations.
- **Evidence:** Build-linked test reports, policy/hold decision logs, and database states.
- **Decision:** Assess residual risk and release gates under authority; never close finding without retest.

### 22.6. Hypothetical Finding: Absent from Primary DB Yet Present in Index

A deletion request purges a profile from PostgreSQL, yet the search index still returns the customer's full name.

- **Completed scope:** Primary database.
- **Gap:** Index not yet purged/synced.
- **Insufficient claim:** "Customer record has been fully deleted from serving systems."
- **Treatment:** Delete propagation/reconciliation with the index, restrict query access, and clear backlogs.
- **Retest:** Queries across relevant fields and IDs return nothing; inspect index aliases and replicas.
- **Limitations:** Backups and partners reported separately under their own lifecycles and scopes.

Assurance must express **exactly what was proven**, neither denying primary deletion efforts nor concealing index exposure.

## 23. Deletion APIs and Jobs: Access Control, Safety, and Audit

Deletion endpoints are sensitive because attackers can abuse them as **destructive operations**.

Controls:

- Authenticate callers and authorize against requested data.
- Verify the requester is actually the valid subject/representative per policy.
- Log a **request/ticket** instead of hard-deleting from client-supplied `retentionDays`.
- Scope requests and check obligations/holds prior to disposition.
- Separate request submission rights from rights to alter policies or delete critical records.
- Defend against replays/duplicates and enforce idempotency by operation ID.
- Apply rate limits, volume caps, and abuse controls.
- Avoid leaking other people's records in status responses.
- Maintain audit trails without retaining excessive deleted details.
- Handle partial failures, retries, escalations, and case closure.

### 23.1. A Protected Enforcement Point

```mermaid
sequenceDiagram
    participant R as Requester
    participant API as Spring Boot API
    participant P as AuthZ / Data Policy
    participant H as Hold / Obligation Service
    participant Q as Disposition Orchestrator
    participant S as Data Stores
    participant E as Evidence Ledger
    R->>API: Submit disposition request by ID
    API->>P: Verify caller, scope, purpose
    P-->>API: Decision
    API->>H: Check valid obligations and holds
    H-->>API: Retain/delete constraints
    API->>Q: Create operation with ID and policy version
    Q->>S: Execute disposition per store
    S-->>Q: Outcomes and limitations
    Q->>E: Log metadata/evidence, no raw payloads
    Q-->>API: Pending/partial/completed status
    API-->>R: Result matching permissions and scope
```

This is a **conceptual sequence**. Real designs must establish atomic boundaries and handle holds placed mid-execution. No simple distributed transaction guarantees instant synchronization across all external stores.

## 24. Testing Retention Across Positive, Negative, and Failure Cases

Retention controls must be tested for both **proper retention and proper deletion**, not only the happy path.

| Test ID | Scenario | Expectation |
| --- | --- | --- |
| RET-T01 | Record has not reached retention deadline | Do not purge |
| RET-T02 | Record expired; no other obligations/holds | Create disposition; purge exact scope |
| RET-T03 | Record past normal period with active legal hold | Do not purge; log decision/audit appropriately |
| RET-T04 | Hold released; no remaining obligations | Processed per applicable rule and timing |
| RET-T05 | Client alters `created_at`/`closed_at` in request | Does not affect rules without valid authority/source |
| RET-T06 | Export file TTL expires | Undownloadable; object disposed per policy |
| RET-T07 | Search index sync lags | Do not mark closed verified until resolved or mark partial |
| RET-T08 | Duplicate purge operation retried | Deletes no unintended data or records false results |
| RET-T09 | Worker crashes after DB delete before object delete | Reconciles/retries cleanly; partial state recorded |
| RET-T10 | Hold placed right as purger prepares to commit | Never violates approved preservation semantics |
| RET-T11 | Restoring from pre-purge snapshot | Expired data does not reappear against policy |
| RET-T12 | Backup snapshot reaches end of life | Expires per config with appropriate evidence |
| RET-T13 | Retention schedule version changes | Records follow effective rule; controlled migration |
| RET-T14 | Analytics/vendor holds copies | Scoped deletion/de-identification/confirmation verified |
| RET-T15 | Unauthorized user requests another's deletion | Denied with zero side effects |
| RET-T16 | Deletion flow hits "not found" data | Outcome leaks no other sensitive details |
| RET-T17 | Job backlog/monitoring failure | Alerts and escalates; never stalls silently |
| RET-T18 | Data retains another valid purpose | Not purged against policy; rationale documented |

### 24.1. Gherkin Examples

```gherkin
Feature: Policy-driven disposition with legal holds

  Scenario: A retained record is not deleted early
    Given support case T is closed
    And the approved retention period for T has not expired
    When the disposition worker evaluates T
    Then T is not purged
    And the decision refers to the applicable policy version

  Scenario: An active legal hold blocks an otherwise due deletion
    Given support case T is eligible for disposition
    And T is covered by an active authorized legal hold
    When the disposition worker evaluates T
    Then no protected T data is purged
    And the hold-blocked decision is recorded

  Scenario: A released hold allows policy reevaluation
    Given T has passed its normal retention period
    And the prior legal hold has been properly released
    And no other obligation requires T to be retained
    When the disposition worker reevaluates T
    Then a disposition operation for T can proceed
    And its results are tracked across the in-scope stores

  Scenario: Restoration does not reexpose a previously deleted record
    Given customer record C was lawfully disposed in the active system
    And a backup from before disposal is restored
    When the restored system is made available to users
    Then C is not exposed contrary to the applicable policy
```

These scenarios **specify expected behavior**, not proof the system runs accordingly. Evidence requires build/config-linked test reports and concrete data checks in valid environments.

## 25. Evaluating Design and Operating Effectiveness

### 25.1. Design Effectiveness

Question: If the architecture operates as designed, will it meet retention objectives under critical risk scenarios?

Inputs:

- Data inventory/classification and data-flow diagrams.
- Approved retention schedule, obligation bases, and owners.
- Policy engine and retention triggers.
- Hold/exception workflows and approval rights.
- Data lineage, downstream propagation, and backup lifecycles.
- Access controls for retained/archived data.
- Concurrency, restore, partial failure, and idempotency scenarios.
- Verification plan capable of distinguishing proper vs. improper deletion.

For example, a design ignoring **backup restore reintroduction** may fail controlled deletion goals despite a well-written DB purger.

### 25.2. Operating Effectiveness

Question: Have controls **actually operated** per objectives on the evaluated release and period?

Evidence:

- Job schedules, deployment artifacts, runtime configs, policy versions.
- Disposition runs, eligible/processed/failed counts, discrepancy reconciliations.
- Database/index/object existence checks in target environments.
- Legal hold and release approvals, sampled blocking checks.
- Backup expiration records and restore exercises.
- Consumer/vendor notifications and responses.
- Security logs on policy/deletion/restore privilege changes.
- Findings/post-fix retests and residual-risk decisions.

### 25.3. Conclusion Statuses

| Status | Meaning and Reporting |
| --- | --- |
| **Planned** | Requirement/design planned, not yet implemented |
| **Designed/reviewed** | Architecture reviewed; runtime unproven |
| **Implemented** | Code/configs/jobs exist; needs tests and evidence |
| **Verified in scope** | Defined copies and scenarios passed tests |
| **Partial** | Only some stores processed; do not claim full deletion |
| **Failed** | Evidence shows premature deletion, over-retention, or leakage |
| **Insufficient evidence** | Insufficient grounds to prove compliance |
| **Accepted exception** | Unresolved risk conditionally approved; control does not become "passing" |

## 26. Evidence: Proving Retention Without Creating New Copies

A paradox: **to prove data was deleted, do not copy the full deleted contents into evidence.**

An evidence record should include:

| Field | Example |
| --- | --- |
| Evidence/operation ID | `EV-RET-2026-DEMO-001` |
| Policy ID/version | `RET-SUPPORT-CASE-v3` |
| Record class/scope | Support cases in one tenant/environment |
| Eligibility method | Triggered by `closed_at` and obligations |
| Hold check | Count blocked by active holds or valid case references |
| Execution scope | Primary DB, search, object store; backups follow separate process |
| Build/config | Commit, job version, infrastructure config, and store policies |
| Time range | Start/end, UTC, review period |
| Outcome | Eligible, processed, failed, retrying, in hold, awaiting backup expiry |
| Independent check | Sample/aggregate queries, control audit, or reconciliation |
| Limitations | Unverified vendor directly, un-expired snapshots |
| Owner/reviewer | Control owner, assessor, risk decision-maker |
| Artifact protection | Internal link with dedicated permissions, integrity, and retention |

### 26.1. Minimal Yet Traceable Evidence

- Store **opaque IDs or reconciliation hashes** where appropriate, avoiding raw PII.
- Never treat hashes as automatically anonymous; govern them if linkable.
- Protect access and retention of **the evidence itself** to avoid creating a "shadow database."
- When proving handling for a specific record, link to controlled requests/tickets and status logs without retaining record contents.
- Maintain independent/post-check methods commensurate with risk rather than trusting purger logs blindly.

### 26.2. A Single "Success" Log Is Insufficient

A service may log "purge successful" as soon as the database returns 200 while search indexes and object storage fail. Assurance requires **reconciling in-scope copies and disclosing limitations**, not just one API status.

## 27. Source-Backed, Versioned Data-Level Retention Policy

Illustrative YAML for the lesson. **Durations and sources below are placeholders, not rules applicable to a real system.**

```yaml
retention_policy:
  id: "RET-SUPPORT-CASE"
  version: "v3"
  state: "approved"
  owner: "<data-owner>"
  effective_at: "<UTC-timestamp>"
  data_class: "support-case"
  classification: "<approved-data-classification>"
  purpose: "Transaction support and customer issue resolution"

  source_requirements:
    - type: "business-policy"
      reference: "<approved-policy-id-and-version>"
    - type: "legal-or-contract-review"
      reference: "<review-record-if-applicable>"

  trigger:
    event: "support-case-closed"
    authoritative_field: "closed_at"
    source: "case-service"
    timezone_rules: "<approved-calendar-semantics>"

  duration:
    kind: "configured-period"
    value: "<approved-value>"
    unit: "<day-month-year-or-other-rule>"
    notes: "Must be drawn strictly from an approved retention schedule"

  disposition:
    method: "controlled-purge"
    in_scope_stores:
      - "support-database"
      - "support-search-index"
      - "case-attachments-object-store"
    backup_handling:
      policy: "<backup-lifecycle-policy-id>"
      reintroduction_protection: "<approved-restore-reconciliation>"

  exceptions:
    legal_hold:
      registry: "<hold-service>"
      approval_role: "<authorized-legal-or-records-owner>"
      review_due: "<approved-review-trigger>"
    other_obligations:
      evaluation: "<applicable-requirement-check>"

  control_owners:
    policy: "<records-or-data-owner>"
    application: "<engineering>"
    operations: "<platform-or-SRE>"
    assurance: "<assessor>"

  verification:
    - "Test retention eligibility and holds"
    - "Test search/object-store propagation"
    - "Verify backup expiration and restore behavior"
    - "Review job failure/backlog and independent reconciliation"

  evidence:
    last_assessed_build: "<build-id>"
    result: "not_yet_verified"
    limitations:
      - "<external-copies-or-scenarios-not-assessed>"

  reassessment_triggers:
    - "New data field, event, warehouse consumer, or provider"
    - "Retention law/contract/policy revision"
    - "New legal hold or disposal incident"
    - "Changes to backup/restore or encryption-key lifecycle"
```

### 27.1. Policy Versioning Means More Than Writing "v3"

When altering durations, evaluate:

- Do records created **before** the effective date adopt the new rule?
- Are there transition clauses, holds, or legacy obligations to maintain?
- Is a migration or re-evaluation needed to avoid backlogs of overdue data?
- If shortening periods, how is the backlog drained without overloading systems?
- If lengthening periods, already-deleted data **cannot be arbitrarily restored** merely due to a new policy.
- Are downstream consumers applying the right version with evidence?

A change request should document **old rule, new rule, rationale, approvers, record scope, test plan, and rollout/rollback plan**.

## 28. Ownership and RACI

Retention demands collaboration across **business/data governance + privacy/legal + engineering + security operations**.

| Role | Responsibility |
| --- | --- |
| **Data Owner / Records Manager** | Defines record types, purposes, retention schedules, and disposition criteria |
| **Legal/Privacy/Compliance** | Clarifies applicable obligations, legal holds, limits, and notices when needed |
| **Business/Service Owner** | Articulates impact of data loss or over-retention; balances business needs |
| **Risk Owner** | Owns residual risk treatment/acceptance decisions within authority |
| **Security Architect** | Analyzes threats, trust boundaries, controls, and replicated data |
| **Engineering/Data Engineering** | Implements policy enforcement, ETL/CDC, exports/indexes, deletion, and idempotency |
| **Platform/SRE/DBA** | Operates backups/snapshots, IAM, retention jobs, monitoring, restores |
| **AppSec/QA/Assessor** | Verifies design/operation, gathers evidence, records findings and limitations |
| **Vendor/Contract Owner** | Manages third-party data obligations and evidence |
| **Internal Audit** | Performs independent assessment of records/control operations within scope |

### 28.1. Illustrative RACI Matrix

**R**: Responsible; **A**: Accountable; **C**: Consulted; **I**: Informed.

| Activity | Data Owner | Legal/Privacy | Engineering/SRE | Assessor |
| --- | --- | --- | --- | --- |
| Approve retention schedule within authority | **A/R** | C | C | I |
| Define scoped legal holds | C | **A/R** | C | I |
| Design and implement disposition | **A** | C | **R** | C |
| Protect backups and restore lifecycles | C | C | **A/R** | C |
| Test and evaluate evidence | I | C | C | **A/R** |
| Remediate findings | **A** | C | **R** | C |
| Accept residual risk | Dedicated risk owner | C | C | C |

This table is an example. Organizations must **explicitly designate authorities** approving policies, exceptions, data deletions, and risk acceptance. A developer modifying a job does not automatically hold authority to drop record-keeping duties.

## 29. Integrating Retention into SDLC and CI/CD

Retention must be considered **when designing new data**, not only when a deletion request arrives.

### 29.1. Design Phase

- Does the data schema add PII/transaction fields?
- What purpose does each field/data class serve?
- Are retention triggers and owners defined?
- Does the DFD include caches, events, logs, analytics, and backups?
- Are legal holds, immutable archives, or exceptions needed?
- Are premature-deletion and over-retention risks captured in threat models/risk registers?

### 29.2. Pull Requests and Releases

- Do schema changes update the data catalog/policy mappings?
- Do new endpoints push payloads into logs, exports, or new consumers?
- Do tests cover eligibility, holds, and propagation?
- Are job permissions appropriately scoped without unguarded bulk-delete paths?
- Is there a migration plan if retention rules change?
- Can rollbacks occur without reintroducing records purged under policy?
- Is evidence linked to build/config and assessment periods?

### 29.3. Production Operations

- Monitor backlogs, job failures, overdue volumes, and overdue hold reviews.
- Reconcile active stores, indexes, exports, and vendor responses.
- Review read permissions for retained/archived data and policy-editing rights.
- Rehearse restores involving prior dispositions.
- Watch for drift: cloud lifecycle configs modified outside IaC.
- Log findings, fix, retest, and update residual risk.
- Review periodically or on triggers when obligations/vendors/data change.

**A green CI pipeline does not prove all expired production data has been handled.** Operational evidence and periodic reconciliation are required.

## 30. Metrics: Tracking Effectiveness Without Misleading Decision-Makers

| Metric | Purpose | Warning |
| --- | --- | --- |
| % data classes with policy, owner, and trigger | Governance coverage | Having a list does not mean all copies were found |
| % stores/consumers with disposition mapping | Data lineage coverage | Misses hidden exports or vendor copies |
| Records eligible yet un-disposed | Backlog needing action | Some are validly held or under other obligations |
| Time from eligibility to scoped completion | Lifecycle responsiveness | Must stratify by data class and holds |
| Failed/retried purge jobs | Enforcement reliability | Successful retries do not eliminate systemic causes |
| Holds past review date | Risk of unreviewed retention | Valid holds cannot auto-delete without approval |
| % downstream reconciliation checks passing | Propagation reliability | Measuring only inventoried stores creates false coverage |
| Overdue un-expired snapshots/backups | Detect flawed backup lifecycles | Immutable copies under obligations need separate handling |
| Policy/config drift | Detect deployment deviation from baseline | Zero logged drift does not mean none exists |
| Evidence freshness for critical controls | Assurance conclusion reliability | Fresh evidence checking the wrong claim remains weak |
| Over-retention / premature-deletion incidents | Design and operational quality | Zero known incidents do not prove zero errors |

One technical metric:

\[
DispositionCoverage = \frac{\text{verified completed disposition operations within scope}}{\text{total due and eligible disposition operations within scope}}
\]

Only meaningful when the **denominator** is accurate, exclusions/holds are transparent, and **copy scope** is thoroughly inventoried. Never claim "100% deleted" when backups or vendors lie outside conclusions unstated.

## 31. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one retention period for all tables | Premature deletion or over-retention | Policy per data class/purpose/obligation |
| Using `created_at` for all records | Wrong retention trigger | Define trusted business timestamps |
| Marking "deleted" on soft delete alone | Data persists and remains readable | Separate statuses/define purge clearly |
| Deleting only from the primary DB | Search, logs, exports, warehouses retain data | Data lineage and deletion propagation |
| Treating archives as deletion | Archives still hold sensitive data | Dedicated access controls and disposition |
| Treating backups as permanent storage | Expired data lingers unchecked | Backup lifecycles and restore reconciliation |
| Promising instant deletion from immutable snapshots | Conflicts with system capabilities | Document limits/expiry and protect copies |
| Leaving legal holds open indefinitely without review | Becomes retention bypass | Hold scope, owner, approvals, reviews |
| Purgers bypassing legal holds | Loss of preserved data | Consistent hold checks and negative tests |
| Letting clients supply retention days | Accidental deletion or indefinite abuse | Server-side approved policies |
| Hardcoding policies inside each service | Divergence and hard updates | Registry, versioning, and owners |
| Neglecting policy migrations | New rules misapplied to old data | Impact assessment and migration plans |
| Relying on "success" job logs alone | Misses downstream failures | Reconciliation and scope-based closure |
| Deleting without auditing | Cannot prove proper execution | Sufficient yet minimal evidence metadata |
| Logging full records to prove deletion | Creates a new PII copy | Privacy-preserving evidence |
| Calling hashed IDs anonymous | Re-identification remains possible | Evaluate contextual linkability |
| Destroying shared keys to "delete" one record | Destroys others' data or fails due to backed-up keys | Key scoping/lifecycles and verification |
| Ignoring test environments | Production data persists in staging | Test-data inventories, de-identification |
| Ignoring vendors | External copies persist long term | Contracts, data-sharing inventories, evidence |
| Skipping retests after fixing purge jobs | Bugs persist or over-delete | Retest both retention and deletion conditions |
| Cutting retention just to "save storage" | May violate obligations | Review requirement sources and approvals |
| Deleting instantly on customer request | May violate record-keeping obligations | Verify identity, scope, and obligations |
| Counting deleted rows only | Hides overdue data or wrongful deletions | Coverage, errors, legal holds, and independent checks |

## 32. Data Retention Assessment Checklist

- [ ] Are data classes, owners, purposes, and classifications defined?
- [ ] Is there an approved, versioned **retention schedule** with requirement sources?
- [ ] Are triggers and timestamp semantics clearly defined from trusted sources?
- [ ] Are applicable legal, contractual, business, and security obligations reviewed?
- [ ] Are retention, archiving, backup, soft delete, hard delete, and sanitization distinguished?
- [ ] Does the data-flow/lineage inventory cover DBs, events, caches, search, logs, object stores, analytics, backups, and vendors?
- [ ] Does each copy have a disposition method, owner, environment, and verification method?
- [ ] Does retained data have purpose-based access control, especially archives and backups?
- [ ] Is there an approved legal hold source, scope, edit rights, and review cadence?
- [ ] Do jobs avoid purging data under holds or other obligations?
- [ ] Do policy changes include impact analysis, effective dates, versioning, and migration plans?
- [ ] Do eligibility/purge mechanisms handle races, retries, partial failures, and idempotency?
- [ ] Are search indexes/caches/queues/DLQs/exports handled within policy?
- [ ] Are backup lifecycles documented and restores prevented from re-exposing disposed data against policy?
- [ ] Is data in test/staging/analytics appropriately restricted or de-identified?
- [ ] Are vendor obligations and evidence/limitations documented?
- [ ] Are there positive, negative, and failure tests for proper retention and proper deletion?
- [ ] Is there independent reconciliation between eligible records and purged stores?
- [ ] Does evidence include policy version, build/config, timestamp, counts/results, and limitations?
- [ ] Are raw deleted records kept out of proof logs?
- [ ] Do findings have remediation owners, deadlines, retests, and residual-risk decisions?
- [ ] Is monitoring active for drift, purge backlogs, legal-hold reviews, and backup expiry?
- [ ] Do assurance conclusions avoid claiming "all data deleted" when scope is unproven?

This checklist is a starting point for **control design and assessment**, not a replacement for legal/contractual texts and specialist activities to establish real retention periods.

## 33. Practical Exercises

**Exercise 1 — Distinguishing concepts.** An app closes an account with `is_deleted=true`, archives transactions, and keeps backups. Identify which parts are soft delete, retention, archiving, backup, and which are not yet erasure.

**Exercise 2 — Retention schedule.** Build a table for support tickets, event logs, transaction ledgers, CSV exports, and caches. Specify trigger, purpose, owner, requirement source, disposition, and evidence. Do not invent guessed legal durations.

**Exercise 3 — Designing expiration conditions.** A ticket is created on day X, closed on day Y, and reopened on day Z. Explain why `created_at` fails and how to define reopen trigger behavior per policy.

**Exercise 4 — Legal hold.** A ticket reaches retention expiry yet carries a dispute hold. Design the decision flow, hold open/release rights, auditing, and tests preventing accidental purge.

**Exercise 5 — Multi-copy data.** A customer requests deletion after closing their account. Draw a DFD spanning DB, search, object store, warehouse, logs, backup, and payment provider, and describe how to evaluate each copy.

**Exercise 6 — Restore reintroduction.** A snapshot predating a purge is used for recovery. Design a mechanism preventing expired data from resurfacing and a verification test inside restore drills.

**Exercise 7 — Cryptographic erasure.** A team claims merely rotating a KMS key deleted all data. Explain the conditions that invalidate this claim and the evidence needed to assess crypto-erasure.

**Exercise 8 — Deletion request authorization.** A support agent can submit deletion requests for any customer using `customerId`. Analyze risks, access controls, requester verification, approvals, and idempotency.

**Exercise 9 — Downstream failure.** Primary DB purge succeeds while the search index errors out. Write an honest disposition status table and assurance summary, listing actions and tests to rerun.

**Exercise 10 — Legal obligations vs. privacy rights.** A customer wants all transaction records erased, yet certain records must stay under applicable obligations. Write a workflow separating purpose, restricting access, explaining results, and preserving evidence.

**Exercise 11 — CI/CD and schema changes.** A developer adds a new PII field to broker events and ETL. Conduct an impact analysis covering data inventory, policies, retention adapters, logs, vendors, and tests.

**Exercise 12 — Audit evidence.** A report states "cron job succeeded nightly." Propose evidence proving **right data deleted and no wrong data deleted**, covering policy versions, holds, reconciliation, stores, and restores.

**Exercise 13 — Non-misleading dashboard.** An organization has TTLs on 100% of database tables yet lacks visibility into APM, warehouse, and vendors. Draft a scoped status report and propose metrics.

**Exercise 14 — Retention change.** Duration for one data class changes under a new decision. Design an impact review, approval authority, migration, checks on already-deleted records, and downstream reconciliation.

## 34. Conclusion

**Data retention** is the governance of **which data still needs keeping, under what purposes and obligations, what triggers the clock, and how to dispose of it once conditions end**. It goes far beyond setting a TTL or running a delete statement: outcomes depend on **data inventories, versioned retention schedules, legal holds, access controls, multi-copy disposal, backup/restore mechanics, and shared party accountability**.

In **SECURITY_SECURITY_ASSURANCE**, the goal is sustaining a traceable chain: **assets/risks -> retention requirements -> policies and triggers -> enforced controls -> testing/audits -> evidence -> conclusions, limitations, and residual risks -> remediation and reassessment**. Credible conclusions clarify **where data was processed, how, on which release/period, what stays in backups or third parties, and when to re-verify**, enabling organizations to protect information without destroying records they are obligated to keep.
