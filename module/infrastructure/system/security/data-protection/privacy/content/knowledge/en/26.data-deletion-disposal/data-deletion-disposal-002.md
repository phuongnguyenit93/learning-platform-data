# Logical Deletion and Physical Deletion

> **Chapter:** Data Deletion and Disposal  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Lesson:** Distinguish between logical/soft deletion, application- and database-level hard deletion, and eliminating data recoverability on storage media. Understand when an operation merely hides data, when data is genuinely removed from active storage, and why deleting a database row does not mean every copy has been safely destroyed.

A learner clicks **“Delete Account.”** The application displays “Account successfully deleted,” yet the **users** table still retains their email and learning history with a **deleted_at** column. Meanwhile, the marketing system keeps sending emails from a warehouse copy; old backups still hold the full profile; and the support team can restore the account with an admin button. To users, the word **“delete”** usually implies data is no longer used. To engineering teams, “delete” sometimes means only **not shown on screen**.

Conversely, an engineer runs **DELETE FROM users** in the primary database and announces “absolute physical deletion completed.” That command may remove the row from the active data model, yet **does not automatically guarantee** the data has disappeared from WALs, read replicas, backups, SSDs, logs, caches, or third-party services. Without clearly defining **deletion level and scope**, both users and staff can misinterpret the outcome.

This lesson establishes **precise deletion semantics** and a verifiable process: deciding which data must stop being used, which data needs logical deletion first, which data must be removed from active systems, which data needs media sanitization, which data is retained under valid exceptions, and how to prevent data from returning after restores or syncs. This is a core pillar of **Privacy by Design** in the **SECURITY_DATA_PROTECTION_PRIVACY** module: protecting privacy across the entire personal data lifecycle—from purpose specification, collection minimization, transparent notice, and data subject rights to sharing governance, retention, deletion, and privacy impact assessments.

> **Legal Note:** Erasure rights, processing deadlines, retention duties, exceptions, notifications, and data disposal techniques depend on applicable law, data categories, party roles, and purposes. Do not assume GDPR applies to every activity in Vietnam; nor assume one country's statutory provisions automatically apply everywhere. Timing, states, and workflows in examples below are strictly educational. Organizations must verify applicable law, contracts, evidentiary duties, and instructions from competent authorities before implementation. **Logical deletion, database row deletion, and media sanitization are three technical concepts distinct from fulfilling legal erasure obligations.**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain how **logical deletion**, **data-system-level physical (hard) deletion**, **secure deletion/media sanitization**, **crypto-erasure**, and **anonymization** differ.
2. Explain why **soft delete** does not equal removing personal data, and why SQL **DELETE** does not automatically guarantee data cannot be recovered from all storage tiers.
3. Identify copies across **database replicas, MVCC/WAL, caches, search indexes, data warehouses, file/object storage, logs, events/queues, backups, endpoints, and vendors**.
4. Design a workflow from **request intake/retention rules → scope and exception assessment → isolation/decommissioning → active-store deletion → copy reconciliation → verification → response**.
5. Establish criteria for when a controlled recovery window is appropriate and when a **grace period** must not be used to delay erasure obligations.
6. Analyze risks of **data reappearance** via CDC, queue retries, ETL, imports, restores, and vendor copies.
7. Identify technical controls such as **tombstones, version/generation, idempotency, outbox, retries, suppression, key management, and reconciliation**.
8. Handle the interplay between deletion and **legal holds, retention duties, complaints, receipts, security, and individual rights** without treating any exception as a license for indefinite retention.
9. Write verification criteria and transparent responses distinguishing **decommissioned from use, deleted in active systems, backup pending lifecycle, and media sanitized**.
10. Practice with SQL, TypeScript, YAML, Mermaid diagrams, checklists, and scenarios to embed Privacy by Design into product architecture.

## 2. The Concept of “Deletion” Must Be Defined by Layer

### 2.1. UI Deletion

A button disappearing from a dashboard or a profile no longer appearing in search results **only confirms a display change**, not that underlying data was deleted. For instance, a profile page is hidden while Support staff can still view and export it. This is not sufficient evidence for a data deletion request.

### 2.2. Logical Deletion (Soft Deletion)

The system **marks data as inactive** while retaining the record or content in storage. Common patterns include:

- Non-null **deleted_at**.
- **status = DELETED/INACTIVE/PENDING_DELETION**.
- **is_deleted = true**.
- A **tombstone** indicating a data key was deleted.
- Moving the record to a quarantine zone awaiting conditional processing.

Purposes may include supporting undo for mistakes, syncing state across systems, resolving valid disputes, or preserving data relationships for a vetted window. However, **personal data remains present** and may still be accessed or misused.

### 2.3. System-Logical Physical Deletion (Hard Delete)

A record, object, or file is **removed from active data structures** via operations such as:

- Conditional SQL **DELETE**.
- Deleting a document from a document database.
- Deleting an object/version in an object store via appropriate APIs.
- Deleting a file from a filesystem.
- Removing data from a search index or cache.

In software development, this is commonly called **hard delete** or **physical delete** to distinguish it from soft delete. Yet **database-level hard delete does not equal device-level sanitization or removal across all copies**, because storage engines, disks, and external services maintain separate storage mechanisms.

### 2.4. Media-Level Physical/Secure Deletion (Media Sanitization)

This covers measures aimed at rendering data **unrecoverable by practical methods commensurate with risk and media type**, such as vendor-supported secure erase commands, crypto-erasure with proper key management, or physical media destruction. Effectiveness depends on **drive technology, data state, protection level, and verification method**, and cannot be inferred merely from a file-delete command.

No single multi-pass overwrite method universally fits all SSDs, cloud storage, databases, or mobile devices. For cloud-managed storage, physical-layer sanitization typically rests with the provider per contract/architecture, while the organization must still govern **logical object deletion, versions, keys, permissions, and copies**.

### 2.5. Cryptographic Erasure (Crypto-Erasure)

In an appropriate design, data is encrypted with keys whose lifecycle is controlled; destroying **the exact decryption keys and related copies** can render ciphertext practically undecipherable. This is not an automatic “delete everything” button: if keys are shared across people, or if key escrow, key backups, plaintext caches, logs, exports, or decrypted copies exist, destroying one key does not erase all related data.

### 2.6. De-Identification, Pseudonymization, and Anonymization

- **Masking/redaction:** Hiding part of a display or stripping specific fields; may remain personal data.
- **Pseudonymization:** Replacing identifiers with codes, while still linkable or reversible in context.
- **Anonymization:** Processing to reduce identifiability to meet criteria under applicable context and law.
- **Aggregation:** Grouping figures; small groups or rare attributes can still enable inference.

Do not claim **“personal data has been deleted”** merely because an email was hashed or a name column was dropped. Evaluate re-identification likelihood from remaining fields and linkable sources.

### 2.7. The Right to Erasure Is a Legal/Business Requirement, Not a Function Name

When a right to erasure applies, the organization must evaluate activities and copies in scope, conditions, deadlines, exceptions, and recipient duties. Outcomes may require **ceasing processing, deleting, or other measures** under law. A method named **softDeleteUser()** does not prove compliance; conversely, limited retention of a receipt under a mandatory obligation may need different treatment than marketing data.

## 3. Method Comparison Table

| Criterion | Logical Deletion | Hard Delete in DB/File/Object | Sanitization / Crypto-Erasure |
| --- | --- | --- | --- |
| Content still in active storage? | Usually yes | No longer an active record/object per operation | Depends on media and key scope |
| Easily recoverable via app features? | Possible, if permitted | Usually not from active data | Should not be if proper scope was destroyed |
| Guaranteed deleted from backups? | No | No | Only if backups are appropriately handled/assessed |
| Guaranteed deleted from logs/caches/vendors? | No | No | No, if outside processing scope |
| Supports syncing deletion state? | Possible via tombstone/event | Possible via supplemental event/manifest | Requires external location mechanisms and evidence |
| Means legal compliance is achieved? | Not automatically | Not automatically | Not automatically |
| Typical risks | Hidden data persists and gets reused | Missed copies, no rollback, race conditions | Wrong key chosen, plaintext remains, method unsuited to media |
| Evidence needed | Status and blocked usage/access | Operation outcome, source/target reconciliation | Method/key/media, scope, and verification |

**Key takeaway:** Choose the **desired outcome** before picking the tool. Saying “we use hard delete” fails to answer the user's question: **which data, in which locations, when, and can it still be used or recovered?**

## 4. Why Soft Delete Exists and When It Is Appropriate

### 4.1. Designed Recovery from Accidental Actions

An application may let users undo deleting **a document** within a clearly displayed window, provided it does not conflict with erasure requests/applicable processing rules. Data is marked logically deleted during that window, then transitions to hard delete.

However, **a request exercising the right to erasure of personal data** does not automatically carry the same delay as a trash-bin feature. Any grace period must be vetted under law and purpose; do not invent a “30-day” rule and treat it as a right to retain.

### 4.2. Syncing Capability in Distributed Systems

If a row is deleted immediately, an offline consumer may never learn the row was removed. A tombstone or **AccountDeletionRequested/RecordDeleted** event helps consumers purge copies. Tombstones should carry only **minimal identifiers and version required for sync**, not the full deleted payload.

### 4.3. Preventing Recreation from Old Data

A deletion state carrying version/generation lets systems distinguish **replayed historical records** from **validly created new data**. Without this check, an old import job could recreate a deleted account.

### 4.4. Resolving Data Dependencies During Transition

Deleting an account can affect invoices, payment history, access rights, transcripts, courses, reviews, and others' data. A transitional state helps coordinate across systems, but **is not a justification to retain the full original profile indefinitely**.

### 4.5. Limitations of Soft Delete

If data remains readable in:

- Queries lacking **deleted_at** filters.
- Admin dashboards and export APIs.
- Search indexes.
- Analytics warehouses.
- Backups and logs.
- AI tools or vendors.

then soft delete may barely reduce out-of-scope usage. Access must be blocked and copies handled within scope.

### 4.6. Choosing Soft Delete Is a Lifecycle Decision

Before using it, document:

1. Purpose for still holding the data.
2. Data categories and accountable owner.
3. When restoration is allowed and who is authorized.
4. Which activities are prohibited after soft delete.
5. Conditions for transitioning to hard delete.
6. How backups, queues, and vendors are handled.
7. Non-misleading user messaging.

## 5. Hard Delete Does Not Equal Unrecoverable

### 5.1. SQL DELETE Changes Logical Database State

In many DBMSs, **DELETE** marks/removes a row from valid query results under transaction rules. Depending on the engine, old data may persist in pages, MVCC versions, WAL/redo logs, replication logs, or backups until corresponding cleanup and lifecycle processes run. Never claim an SQL command guarantees physical overwriting of every byte.

### 5.2. MVCC and Old Versions

Multi-Version Concurrency Control lets transactions read consistent snapshots. The engine may keep old row versions for open transactions or recovery for a period. **VACUUM/compaction/garbage collection** reclaims space under system conditions, though command names and storage behavior vary by engine.

### 5.3. WAL/Redo/Binlog and CDC

Write-Ahead Logs, transaction logs, or change-data-capture streams may contain:

- Row change metadata.
- Partial or full before/after values.
- Identifiers for replay.
- Deletion events.

These streams need separate retention, permissions, encryption, and copy governance. Do not manually delete transaction logs and break recovery; use mechanisms supported by the engine and operational procedures.

### 5.4. Replicas and Search Indexes

A row deleted on primary may not yet be processed on a read replica or asynchronous index. Checking only primary could return “no data,” while a search API still returns the profile. Verify **replication lag, retry outcomes, and copy state**.

### 5.5. SSDs, Flash, and Wear Leveling

Overwriting a file does not guarantee overwriting the exact prior physical cells on an SSD due to wear leveling, over-provisioning, and controller logic. Device disposal must rely on **appropriate hardware/software sanitization capabilities** and governed procedures. Do not treat **rm**, emptying the recycle bin, or manual file overwrites as proof of secure destruction across all media.

### 5.6. Cloud-Managed Storage

In the cloud, organizations rarely touch physical drives directly. Responsibilities split into:

- Customer manages **objects, versions, snapshots, IAM, retention/deletion schedules, keys, and services** under the shared responsibility model.
- Provider manages hardware and physical sanitization layers within their committed scope.

Review **terms, technical documentation, versioning/retention/immutability features, and assurance evidence**. Do not claim media sanitization merely from deleting an object from a bucket.

### 5.7. The Word “Permanent” Needs Explicit Scope

The message “Permanently deleted” can be taken literally. If only active-store hard delete finished while backups persist until separate lifecycle expiry, wording must be vetted and accurately reflect obligations. Define **permanent with respect to object, system, scope, and recoverability** rather than using it as a marketing label.

## 6. Choosing Methods by Data Type and Request

### 6.1. Do Not Apply One Policy to Everything

| Data Group | Scenario and Purpose | Direction to Assess |
| --- | --- | --- |
| Account profile | User requests closure/deletion | Distinguish account lock, in-scope data deletion, retention duties |
| Marketing profile | Purpose ended or preference changed | Stop use/sharing, delete or restrict per law |
| Invoices / receipts | Potential recordkeeping obligation | Separate required data from unneeded fields; restrict purpose and access |
| Support content | Tickets with free-text/sensitive data | Retention period, redaction, vendor/AI copies |
| Security logs | Needed for investigation or abuse prevention | Assess conditions, minimize PII, set retention and access |
| Learning records | May tie to certificates/terms | Classify purposes, necessity, individual requests, and duties |
| Test data | No longer needed after testing | Prefer synthetic data; clean up logs/snapshots/artifacts |
| Data on devices | Device replaced or decommissioned | Sanitization matching media and actual data |

This table does not assert which data types are always deletable or non-deletable by law; it is a **questioning framework** prior to decision-making.

### 6.2. When a User Says “Delete Account”

Distinguish at least four outcomes:

1. **Disable login:** Account unusable, data may still be retained.
2. **Hide / soft delete:** Profile hidden from normal views, data still present.
3. **Delete in-scope personal data:** Removed from identified processing locations, subject to valid exceptions if any.
4. **Device/media sanitization:** Typically tied to physical storage/device disposal, distinct from account handling.

UI and policies must distinguish these outcomes where material to users.

### 6.3. Do Not Use Vague Investigative Needs as a Permanent Exception

An organization may need to keep some data for a specific dispute or obligation, but must record **purpose, scope, legal basis, approver, permissions, and end criteria**. Never dump all data into a “legal archive” to dodge deletion.

### 6.4. Derived Data and Personal Identifiability

Embeddings, predictive scores, inference profiles, or models trained on data may require evaluation for remaining personal linkage and applicable obligations. Do not assume only raw data in the `users` table relates to erasure rights.

### 6.5. Balancing Accuracy and Others' Rights

A post involves User A and User B; an invoice involves buyer, recipient, and transaction. Deleting per A's request may impact B's data/rights or recordkeeping duties. **Analyze entities and relationships** to avoid under-deletion or over-deletion.

## 7. Data Lifecycle and Deletion States

### 7.1. Illustrative State Model

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Restricted: Valid request / purpose ended
    Restricted --> PendingAssessment: Determining scope and exceptions
    PendingAssessment --> RetainedException: Specific retention duty exists
    PendingAssessment --> SoftDeleted: Needs marking for orchestration
    SoftDeleted --> Purging: Start deletion across sources and copies
    Purging --> Verification: Results from systems and vendors
    Verification --> Purging: Incomplete or remaining copies need handling
    Verification --> CompletedScoped: Met within defined scope
    RetainedException --> RestrictedRetention: Limited retention, no out-of-scope use
    RestrictedRetention --> PendingAssessment: Retention condition ended
    CompletedScoped --> [*]
~~~

This is an illustrative governance model. Law may dictate different sequences/timelines; do not assume soft delete must always precede hard delete. **RetainedException** does not permit continued advertising or arbitrary reuse.

### 7.2. Difference Between Business State and Physical State

A **COMPLETED_SCOPED** ticket should explain:

- Which data stores were deleted/verified.
- Whether backups exist with separate lifecycles.
- Which retention exceptions were approved.
- Which sources sit under organizational control vs. independent vendors.
- Any verification limitations.

Never treat a ticket system status as self-proving that every byte has been sanitized.

### 7.3. A “Do Not Use” State May Be Necessary

While awaiting deletion, data may need restricted access and exclusion from marketing, analytics, or out-of-scope profiling. **Soft delete does not enforce these limits automatically**; controls must exist at sources and consumers.

### 7.4. Retained Data and Deletable Data Can Share an Account

An invoice required to be kept by law may contain an ID linked to a deleted account. Isolate **the required receipt**, minimize attributes, and restrict purpose/roles; never keep full clickstreams or ad preferences merely because a receipt exists.

### 7.5. Request Closure Date Does Not Equal Media Sanitization Date

If backups or shared hardware follow separate lifecycles, responses must accurately reflect what was processed, what is retained with justification, and what remains under controls. Avoid unverifiable promises, while never using technical complexity to shirk obligations.

## 8. Distinguishing System Actions

### 8.1. Disable

Blocks authentication or locks features. Data may remain intact. Useful for account security or suspending activity, but **not a data deletion method itself**.

### 8.2. Hide from UI (Hide/Unpublish)

Prevents others from seeing content via one channel. If already shared/public, copies may exist. Check APIs, search indexes, CDNs, and downloaded data.

### 8.3. Archive

Moves data from frequent-use storage to a zone with different purpose and permissions. **Archive does not equal delete.** Some data requires controlled archival; archiving is not a default substitute for a valid erasure request.

### 8.4. Soft Delete

Marks the object deleted, potentially keeping payloads for a vetted purpose over a limited duration. Must block out-of-scope usage and plan the next transition.

### 8.5. Active-Store Hard Delete

Removes the active row/document/object. Account for secondary systems holding copies and exact engine behavior.

### 8.6. Replica / Downstream Purge

Deletes copies in warehouses, indexes, caches, email, CRM, analytics, and processors within required scope. This usually involves **multiple tasks with separate outcomes**, not inferable from a single DB command.

### 8.7. Media Sanitization / Destruction of Access

Applies when decommissioning drives, tapes, devices, or where encryption architecture enables proper key disposal. Select methods by device type, data classification, applicable standards/policies, and execution evidence.

### 8.8. Qualified Anonymization

If data is transformed into non-personal data per practical assessment and applicable legal criteria, the organization may retain statistical/knowledge value without holding personal profiles. However, **pseudo-anonymization or pseudonymization cannot replace deletion** where duties require removing personal data.

## 9. Mapping Every Place Data Can Exist

### 9.1. Start from Subject, Purpose, and Source

A deletion workflow is incomplete if it only knows table names. For each personal data group, identify:

1. **Subject:** User, recipient, child, employee, third party in a ticket?
2. **Purpose:** Account, billing, support, marketing, anti-fraud, reporting, AI?
3. **Source:** Forms, sensors, SDKs, APIs, partner imports?
4. **Linking identifiers:** User ID, tenant ID, email, transaction ID, device ID, pseudonymous ID?
5. **Origin system:** Database, object store, CRM, data lake?
6. **Copies/consumers:** Caches, indexes, queues, warehouses, logs, vendors, CDNs, devices?
7. **Lifecycle:** Purpose and duration, valid exceptions, deletion method, backup/restore?
8. **Owner:** Who determines obligations, executes, and verifies?

### 9.2. Diagram of a Hypothetical Learning Platform

~~~mermaid
flowchart LR
    U[Learner] --> A[Account service]
    U --> L[Learning service]
    A --> DB[(Primary DB)]
    L --> DB
    DB --> RP[(Read replica)]
    DB --> BK[(Backup / DR)]
    DB --> CDC[CDC / Event stream]
    CDC --> WH[(Data warehouse)]
    CDC --> SI[(Search index)]
    A --> CA[(Cache)]
    A --> CRM[Support CRM / Vendor]
    A --> EM[Email provider]
    L --> AI[AI / Analytics if any]
    DB --> LOG[(Logs / Monitoring)]
    CDC --> DLQ[(Dead-letter queue)]
    CRM --> SUB[Subprocessor]
    D[Deletion coordinator] --> DB
    D --> RP
    D --> BK
    D --> CDC
    D --> WH
    D --> SI
    D --> CA
    D --> CRM
    D --> EM
    D --> AI
    D --> LOG
    D --> DLQ
    D --> SUB
~~~

Arrows from the coordinator represent **governance/reconciliation responsibility**, not that the coordinator literally holds direct delete privileges over every system. Some vendors receive instructions via contracts or APIs; some recipients carry independent obligations. **Allocate roles and prove outcomes within scope.**

### 9.3. Storage / Deletion Matrix

| Data Location | Example Records/Copies | What Logical/Hard Delete Means | What Must Be Verified |
| --- | --- | --- | --- |
| Primary SQL | User row, course status | Mark deleted or DELETE row | Queries, relations, transaction outcome |
| Read replica | Copy from primary | Replication applies change | Lag, replica status, queries |
| Search index | Profile text and tokens | Delete document / refresh index | Search results and index cache |
| Cache | Session/profile object | Invalidate key/TTL | Stale data not returned post-delete |
| CDN | Edge objects/cache | Purge/invalidate as appropriate | In-scope edges/URLs |
| Warehouse | Event rows and aggregate tables | Delete/update rows per lineage | ETL/backfill/replay does not recreate |
| Object storage | Avatar, ticket images, exports | Delete object and relevant versions | Versioning, lifecycle, multipart, snapshots |
| Event bus | Event messages and tombstones | Deletion state propagated to consumers | Consumer offsets, retries, DLQ, retention |
| Log/APM | Requests, exceptions, traces | Redaction, TTL, mechanism-based deletion | Excess PII, storage locations, log backups |
| Backup/DR | Snapshots or encrypted copies | Retention / restore guard / appropriate measures | Lifecycle and recovery drill |
| Vendor | CRM, email, AI | Instruct/handle rights per role | Status confirmation, subprocessors |
| User device | App cache and offline files | Clear local data where feasible | App sync/offline, device control limits |

### 9.4. Data Lineage and Identifiers

When an email changes, searching solely by current email can miss old records in CRM or email tools. Correlate via **governed reference IDs, data lineage, and mappings**. Yet mapping tables themselves can contain PII: control access, set retention, and avoid creating an indefinite identity warehouse just to find deleted data.

### 9.5. An Export File Is Also a Copy

A CSV downloaded by staff for notebook analysis sits outside the primary database. When data reaches end-of-purpose or faces a scoped erasure request, consider **downloads, cloud drives, emails, issue trackers, CI artifacts, and device copies** per law and control feasibility. Do not promise to recall every externally distributed copy without evidence.

### 9.6. Inactive Sources Still Require Inventory

A legacy system shut down from production may still leave snapshots or exports behind. Never infer “no longer running” means “no data left.” Decommissioning and migration plans must include **reconciliation and disposal via appropriate methods**.

## 10. Properly Designed Soft Delete: Hidden Data with Restricted Processing

### 10.1. Soft Delete Must Filter Across Layers

If a table has a **deleted_at** column, every read path must explicitly decide whether deleted entities are visible:

- Public and profile APIs.
- Support dashboards.
- Exports and reports.
- Search and autocomplete.
- Indexing / batch analytics.
- Marketing/notification jobs.
- Webhooks, events, and vendors.
- Authorized admin / break-glass access.

**Excluding deleted data by default** in standard APIs is generally good design, though specific features and laws must be checked. Never hide only in the frontend while the backend still serves all rows.

### 10.2. Illustrative SQL Pattern

~~~sql
-- Illustrative schema, not a production migration.
CREATE TABLE learner_account_demo (
    id                  BIGINT PRIMARY KEY,
    tenant_id           BIGINT NOT NULL,
    email               VARCHAR(255),
    account_status      VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    deleted_at          TIMESTAMP NULL,
    deletion_request_id VARCHAR(80) NULL
);

-- Mark logical deletion after verifying scope and authority.
UPDATE learner_account_demo
SET account_status = 'PENDING_DELETION',
    deleted_at = CURRENT_TIMESTAMP,
    deletion_request_id = 'DSR-FAKE-002'
WHERE id = 101
  AND tenant_id = 7
  AND deleted_at IS NULL;

-- Standard app query excludes inactive records.
SELECT id, tenant_id, email
FROM learner_account_demo
WHERE tenant_id = 7
  AND account_status = 'ACTIVE'
  AND deleted_at IS NULL;

-- Illustrative hard delete, run only after evaluating
-- scope, relations, and retention exceptions:
DELETE FROM learner_account_demo
WHERE id = 101
  AND tenant_id = 7
  AND deletion_request_id = 'DSR-FAKE-002';
~~~

**Important:** These statements illustrate **data changes in a demo table only**. Do not run directly in production, do not assume every DB supports identical syntax or physical behavior, and never treat a `DELETE` result as proof all copies were sanitized.

### 10.3. Default Queries Can Be Bypassed

In an ORM, if some queries use a **global filter** while raw SQL, batch jobs, or BI tools omit it, soft-deleted data can still be read. Test every real access path, especially **bulk exports and service-account jobs**.

### 10.4. Controlled Restoration

If a product feature allows undo, restoration privileges should:

- Have a clear scope and duration valid under purpose and law.
- Require commensurate authentication/authority.
- Never restore another person's data.
- Log minimal restoration audit events.
- Prohibit using restricted data for marketing/AI during the interim.
- Prohibit restoration after a legally mandated erasure workflow completes.

### 10.5. Soft Delete Can Break on Unique Constraints

An account marked deleted whose email still holds a unique key can block the user from re-registering or tempt engineers to improperly resurrect the old row. Consider **partial unique indexes, surrogate IDs, or identifier lifecycles** per DB; avoid using convenience workarounds to keep real emails indefinitely.

### 10.6. Pending Data Is Not Normal Operational Data

A record with **deleted_at** still feeding analytics profiling is a common contradiction. Enforce **suppression/processing restrictions** at consumers rather than trusting every team to remember a flag column.

### 10.7. Tombstones Must Be Minimal and Have a Lifecycle

A tombstone only needs **technical IDs, version, and timestamps/status needed** for sync; it should not carry emails, phone numbers, or full history requested for deletion. Tombstone lifespan must prevent replay as designed, but must not be kept forever if still linkable to a person with no remaining purpose/basis.

## 11. Hard Delete in Relational Databases

### 11.1. Foreign Key Constraints

An account may be referenced by invoices, learning history, certificates, tickets, and events. **ON DELETE CASCADE** can delete too broadly, whereas **RESTRICT** can block deletion requests. Before designing schemas, determine:

- Which data actually belongs to the target subject?
- Which records involve others' rights?
- Which receipts must be retained on valid grounds?
- Can unnecessary personal info be stripped from retainable business data?
- Are delete commands executed and audited under proper authority?

### 11.2. Deletion Rarely Uses a Single Key

One person may hold multiple IDs across tenants, old emails, merged accounts, or indirect records. Perform **identity resolution** by purpose and scope—without granting system-wide search access to every employee.

### 11.3. Transactions and Consistency

Within one DB, transactions can coordinate status updates, related-table deletes, and **outbox event** writes. However, DB A's transaction **does not span** cloud CRMs, email providers, or object stores. External coordination with retries, audits, and controlled eventual states is required.

### 11.4. MVCC, VACUUM, and Storage Reclamation

MVCC-based DBMSs reclaim old versions via vacuum/compaction per engine mechanics. Never manually delete WAL files or manipulate raw pages to “delete faster,” as that risks corruption and unrecoverability. Media sanitization is a separate problem.

### 11.5. Bulk Deletion and Performance

Purging millions of rows can lock tables, bloat WALs, lag replication, and degrade availability. Approaches like **keyed batch deletes**, partition lifecycles, or conditional archival must be designed without unjustifiably delaying obligations. Batches need **checkpoints, idempotency, load throttling, and monitoring**, never citing downtime as an excuse for indefinite retention.

### 11.6. Do Not Log Raw PII Inside Deletion Logs

A job might accidentally log statements containing emails, JSON payloads, or ticket text for debugging. Deleting data must not create a fresh copy in audit logs. Log **request ID, resource type, counts, outcomes, and minimized errors** as needed.

### 11.7. Purge Execution Privileges Must Be Restricted

An application account rarely needs privileges to `DROP` tables. Use dedicated service accounts, table/tenant-scoped grants, vetted operations, and approval workflows. Never hand full production privileges to a script just because it is named **purge**.

## 12. Object Storage, Files, and On-Device Data

### 12.1. Deleting an Object Does Not Always Delete All Versions

In versioned object stores, a delete command may insert a **delete marker** hiding the current version while prior versions remain stored. Scoped removal may require handling individual versions, lifecycle rules, replication, and immutability settings per service. Read the exact provider semantics.

### 12.2. Retention Locks and Immutable Objects

Some systems protect objects via retention locks or write-once controls, blocking deletion until expiry or valid legal/technical mechanisms apply. **Never break immutability locks or delete improperly** just to close a ticket; design architecture and transparent notices upfront with clear handling for rights/exceptions.

### 12.3. Attachments, Thumbnails, and Previews

Deleting an original image may leave behind:

- Thumbnails.
- Compressed/resized variants.
- OCR/text extractions.
- Search indexes and alt text.
- CDN caches.
- Temporary upload files.
- Attachment copies in tickets or emails.

One logical file may have many physical/object variants. Data lineage must cover them all.

### 12.4. Personal Devices and Offline Caches

Apps may store learning content, avatars, or tokens on phones/laptops. When a user deletes an account:

- Server can revoke tokens and stop sync.
- App can clear local cache on next connection/launch per design.
- Offline devices may not immediately receive the signal.
- Users or third parties may already hold downloaded copies.

Do not promise **absolute remote deletion** of copies on devices beyond control; define realistic boundaries and obligations.

### 12.5. Disposing of Hard Drives and Media

When servers, laptops, or drives reach end-of-life, apply sanitization methods matching **sensitivity and media type**. Records may include:

- Device ID, owner, media type.
- Approved method and hardware support capability.
- Operator, date, and verification.
- Exceptions, failures, and rework/destruction.
- Vendor certificates if outsourced.

Omit raw credentials/PII from disposal certificates unless needed.

## 13. Backups and Recovery: The Most Misunderstood Area

### 13.1. Backups Exist to Recover

Where backups serve incident recovery, they retain historical state for a policy-defined period. A backup cannot be edited row-by-row like an active database, yet that does not mean **every backup is permanently exempt from deletion duties or can be kept forever**.

### 13.2. Backup Lifecycle Handling Model

Depending on law and technology, combine:

- Immediate scoped deletion in active stores.
- Strict restrictions on backup access/usage.
- Prohibition on using backups for analytics/marketing.
- Backup retention aligned with valid purpose/conditions.
- Lifecycle-based backup deletion where appropriate.
- A **restore guard**: post-recovery, reapply active deletion/rectification/restriction events before serving data.
- Recovery testing and reconciliation.

**Do not treat an illustrative backup retention number as a universal rule.** Organizations must justify and enforce an appropriate backup policy.

### 13.3. Example of a Restore Resurrecting Data

On Day 1, a user requests deletion; primary and warehouse are cleaned. On Day 2, operations restores the DB from the prior day's snapshot, bringing the old profile back into the restored environment. If services go live without applying a **deletion ledger/suppression** or verification, the user's rights are compromised.

### 13.4. Designing a Restore Guard

One approach:

1. Restore only into an isolated environment.
2. Identify snapshot timestamp and subsequent deletion/rectification/restriction requests.
3. Fetch an **integrity-protected, scoped event list** from a separate authoritative store.
4. Reapply changes for data requiring obligatory handling.
5. Verify no deletable records remain in the restored active dataset.
6. Ensure consumers do not backfill stale data.
7. Reopen services only after gated verification.

The deletion event store itself may touch personal data; apply **minimization, access controls, and retention** rather than creating an unjustified permanent ID archive.

### 13.5. Immutable Backups and Exceptions

If backups are immutable for safety or legal reasons, determine how to meet active obligations, restrict access, govern recovery, manage lifecycles, and inform individuals. Never rely on blanket claims like “immutable so nothing can be done” or “break immutability immediately” for every case.

### 13.6. Backup Crypto-Erasure

If each data scope is encrypted with dedicated keys and all key copies are properly governed, crypto-erasure may be considered within an evaluated architecture. However, if keys are shared across people, destroying a key destroys others' data; if backups hold plaintext, destroying a key is insufficient.

### 13.7. Backup Evidence Should Be Specific

A record might state:

- In-scope backup systems.
- Retention policy and enforcement outcomes.
- Handling scope for deletion requests.
- Restore guard verification using synthetic data.
- Limitations and exceptions approved by specialists.

Never write “deleted from all backups” when unverified.

## 14. Events, CDC, Queues, and Data Resurrection

### 14.1. Deleted at Source While Consumer Remains Unaware

Analytics systems may ingest via CDC. If consumers handle **INSERT/UPDATE** yet ignore **DELETE**, the source DB deletes while the warehouse keeps stale data. Implement **deletion events/tombstones** and consumer execution rules.

### 14.2. Queues and Retries

An email-send event queued before a purpose stopped may remain in flight. After opt-out or scoped deletion, old jobs will still email users unless systems **check current state prior to execution and support suppression/cancellation**.

### 14.3. Out-of-Order Events

Suppose:

1. **Upsert user v8** is sent but delayed.
2. **Delete user v9** arrives at the consumer and is processed.
3. **Upsert v8** arrives later and recreates the profile.

If consumers rely on arrival time, data **reappears**. Use versions/generations or consistent ordering suited to the architecture, rejecting stale messages against deleted state.

### 14.4. Tombstones and Retention Limits

A tombstone may hold **resource reference, generation, and deletion version** to block stale upserts. Yet if the resource reference identifies a person, the tombstone itself can be personal data. Evaluate purpose, retention length, access rights, and tombstone expiry once no longer needed.

### 14.5. Idempotency

A deletion command may retry multiple times. Operations should converge to **the same desired state** when repeated rather than erroring or recreating objects. For example:

- Object already deleted → return appropriate status without recreating records.
- Vendor times out → look up status by request ID before resending.
- Consumer receives duplicate tombstone → no corrupted side effects on other data.

### 14.6. Dead-Letter Queues

A failed delete event may land in a DLQ and never be processed. Logging “event published” is insufficient. Require monitoring, bounded retries, error ownership, and **periodic reconciliation**.

### 14.7. Event Sourcing

In immutable-event architectures, current state may lack personal data while historical events still hold PII. Design must address **payload minimization upfront, separating personal data from long-lived events, encryption keys, retention, and valid handling methods**. Never claim event sourcing is inherently exempt from erasure rights.

### 14.8. ETL/Backfill Jobs and Warehouses

A pipeline job may read old snapshots and re-insert rows into the warehouse post-purge. Apply **deletion suppression/state** at ingestion paths, reconcile source vs. target, and establish truly anonymized metrics if retaining aggregate reports.

### 14.9. Deletion May Require “Stopping Recreation”

Purging without fixing the recreation source leads to endless delete-recreate loops. Completion criteria must answer two questions:

1. **Has in-scope data been handled at identified destinations?**
2. **Are practical controls in place preventing unauthorized data from returning?**

## 15. Vendors, Processors, and Data Sharing

### 15.1. Organizational Systems Are Not the Endpoint

An account may involve:

- CRM providers and remote support teams.
- Email/SMS/push providers.
- Cloud hosting, object storage, and backups.
- Certificate issuers.
- Analytics/advertising tools.
- AI providers and logging systems.
- Each vendor's subprocessors.

Upon a scoped deletion request, know **who received data, in what role, for what purpose, where stored, and coordination mechanisms**, without assuming every party is a processor with identical duties.

### 15.2. Determine Exact Legal Relationships

In frameworks using controller/processor terms, processors act on instructions within contract scope, whereas independent controllers carry separate responsibilities. Deletion/rectification requests and completion evidence must match **actual processing nature and applicable law**.

Never promise the organization can delete all data held by an independent controller merely because data was once shared. Equally, never cite recipient independence to skip assessing coordination duties required by law/contract.

### 15.3. Sending a Request Is Not Deletion Confirmation

Distinguish vendor states:

| Vendor State | Meaning | What Can Be Concluded? |
| --- | --- | --- |
| **REQUEST_CREATED** | Organization created request | Not certain vendor received it |
| **RECEIVED** | Vendor acknowledged receipt | Not certain it was processed |
| **ACCEPTED_IN_SCOPE** | Vendor evaluated and accepted scope | Not certain it finished |
| **PROCESSING** | Sources currently executing | Insufficient for final closure |
| **COMPLETED_SCOPED** | Vendor confirms specific scope handled | Must check copies and exceptions |
| **EXCEPTION_RECORDED** | Subset retained per evaluated reason | Review conditions/limits |
| **VERIFIED** | Evidence satisfies stated objective | Conclude strictly within scope; do not generalize |

### 15.4. Deletion at Subprocessors

A processor may use subprocessors for logs, storage, or AI. Depending on law/contract, establish instruction forwarding, coordination, and reconciliation. Do not assume direct reach into every subprocessor lacking contractual privity, yet clarify **evidence and liability boundaries**.

### 15.5. Contracts Must Support Deletion

Before onboarding a vendor with data, verify:

- Export/return and deletion capabilities upon exit.
- Terms/contacts for handling rights requests.
- Which data, if any, the vendor uses for its own purposes.
- Retention of primary records, logs, backups, and subprocessors.
- Channels for confirming outcomes, evidence, and exceptions.
- Incident reporting, handling, and coordination duties.
- Audit/verification rights per law/contract.

**An NDA does not replace deletion architecture**, just as the word “delete” in a clause does not prove a working delete endpoint.

### 15.6. When a Vendor Lacks a Deletion API

Controlled manual workflows with proper evidence may be needed; if capabilities fail critical obligations, consider **minimizing sent data, replacing the feature/vendor, or withholding real data**. Never accept indefinite vendor retention simply because “SaaS doesn't support it.”

## 16. Data Subject Rights and Transparency in Deletion

### 16.1. Requests Must Be Classified Before Execution

Not every “I want to delete” carries the same scope:

- Delete a user-uploaded file.
- Delete a public post.
- Close an account.
- Erase personal data under a statutory right.
- Stop a marketing purpose.
- Withdraw consent under conditions.
- Restrict processing during a dispute.
- Rectify inaccurate data.

Support must record **the individual's intent**, verify authority appropriately, and route for assessment to determine action. Never treat every request as full-system wipe or mere account lock.

### 16.2. Verification Prevents Erroneous Deletion

Full account deletion can be hard to reverse. Verify identity and authority proportionately, **without collecting extra ID papers or sensitive data when less intrusive methods work**. Protect verification channels and govern verification data lifecycles.

### 16.3. When Erasure Rights Are Not Absolute

Laws/activities may recognize exceptions or retention duties—such as receipts, disputes, statutory obligations, or protecting others' rights. Document **legal basis, scope, duration, and purpose limits** rather than invoking “legal” as a blanket excuse for indefinite retention.

### 16.4. Deadlines Come from Applicable Law and Procedures

No single day count fits all request types and legal systems. When responding:

1. Record valid intake date.
2. Check statutory response and notice duties.
3. Determine if additional info is needed from the individual.
4. Check exceptions or extension rules where permitted by law.
5. Track statuses and reconcile vendors.
6. Reply truthfully on actions taken, pending items, or legal grounds.

### 16.5. Never Use Soft Delete to Promise “Deleted”

If records are merely flagged and remain restorable by Support, exercise caution before stating **“permanently deleted.”** Notices must reflect actual semantics and legal requirements, explaining transition periods or retained items where appropriate.

### 16.6. Rights of Others

A chat history involves two people, an invoice includes recipient details, or course grades span multiple subjects. Assess deletion impact on **others' data and rights**; in some cases A's personal info can be removed/redacted while keeping necessary business records.

### 16.7. How to Respond When Verification Is Incomplete

A responsible reply might state:

> “We have completed account deactivation and deleted in-scope data from the active operational systems listed in the case record. Certain backup copies or records required under specific obligations are governed under restricted procedures; we will provide scope and status details per applicable rights. We have not confirmed physical destruction of any external copies.”

Use such phrasing only when **evidence genuinely covers the deleted systems and retention bases**. Never assume a single template applies across all jurisdictions.

### 16.8. Avoid Fear-Mongering or Bait-and-Switch Notices

Never coerce users into waiving other rights just to delete an account. Never say “since you can't undo, we get to keep all data.” When warning about lost access or features, **honestly explain operational consequences**, separate from personal data handling duties.

## 17. Retention, Legal Holds, and Retention Exceptions

### 17.1. Retention Rules Are Not Indefinite Holding Licenses

Each data class needs:

- Retention purpose.
- Legal basis/conditions.
- End date or trigger criterion.
- Owner for review and updates.
- Authorized reader groups.
- Reuse rules / prohibitions on secondary purposes.
- End action upon expiry.

### 17.2. Legal Holds Must Be Scoped

In disputes, preservation notices, or legal obligations, organizations may need to **temporarily preserve** specific data under authority. A legal hold must include:

1. Decision ID and valid legal basis.
2. Target objects/data categories to retain.
3. Approver per workflow.
4. Access and purpose restrictions.
5. Review/release conditions.
6. Duty to lift the hold and resume deletion once grounds expire.

**Not every item in an account under hold automatically requires blanket preservation.**

### 17.3. Receipts and Secondary Records

Invoices may carry statutory retention duties while ad histories or clickstreams do not. Architectures should **separate receipt records** from deletable profiles and minimize unnecessary identifying fields.

### 17.4. Fraud Prevention and Security

Some systems need minimal data to defend services, detect abuse, or meet obligations. Never assume “security” justifies retaining full private content or device IDs forever. Apply **necessity, data minimization, time limits, permissions, and legal review**.

### 17.5. Legal Holds Do Not Require Keeping Profiles Visible

Systems may restrict display and processing of preserved items in isolated privilege zones, while accurately governing what that state means. Do not call the entire profile “deleted” if personal content remains held; explain scope per obligations.

### 17.6. Parallel Workstreams

A deletion request can split into:

- **Stream A:** Data lacking basis / eligible for deletion → execute deletion.
- **Stream B:** Data under valid obligation/exception → partition, restrict, document basis and review date.

Splitting prevents situations where retaining one record halts **deleting all other unrelated data**.

## 18. Orchestrating Multi-System Deletion Workflows

### 18.1. Governance Steps

1. Intake request or retention expiry trigger.
2. Verify source/responsibility/scope and legal review if needed.
3. Identify in-scope systems and recipients.
4. Block out-of-scope reuse/new generation where appropriate.
5. Log request with an **idempotent ID**.
6. Delete at origin system and emit consumer events.
7. Process search, caches, warehouses, objects, logs, vendors.
8. Address backups/restores, legal holds, and exceptions.
9. Reconcile outcomes; retry recoverable errors.
10. Verify evidence and respond within scope.
11. Monitor post-closure to catch resurrection.

### 18.2. Orchestration Diagram

~~~mermaid
flowchart TD
    A[Deletion request or retention expiry] --> B[Verify authority and data categories]
    B --> C[Assess conditions, exceptions, and others' rights]
    C --> D[Set scope, owner, and relevant legal deadline]
    D --> E[Restrict use / stop disallowed flows]
    E --> F[Orchestration marker or hard delete per design]
    F --> G[Emit versioned deletion event]
    G --> H[Cache / Index / Warehouse / Object store]
    G --> I[Event bus / Queue / DLQ]
    G --> J[Vendors and subprocessors per responsibility]
    G --> K[Backup / Restore guard / Retention]
    H --> L[Collect outcomes and reconcile]
    I --> L
    J --> L
    K --> L
    L --> M{Sufficient evidence for obligated scope?}
    M -- No --> N[Retry / investigate / escalate]
    N --> L
    M -- Yes --> O[Conditional closure and response]
    O --> P[Monitor against resurrection]
~~~

This diagram does not force every case through **soft delete**, does not imply every backup deletes instantly, and does not replace legal decisions. It emphasizes **collecting and reconciling multi-destination outcomes** rather than treating one source operation as enough.

### 18.3. Why a Deletion Coordinator Is Needed

A coordinator or workflow tracks:

- Request ID.
- Data groups and target systems.
- Per-destination processing state.
- Errors/retries and deadlines.
- Vetted retention exceptions.
- Accountable owners.
- Verification outcomes and unknowns.

It **does not need to store raw original personal data**. Any person-linkable references must still be protected as potentially personal data.

### 18.4. Avoid Fake Global Transactions

Across multiple vendors, no single ACID transaction spans everything. Design **controlled eventual consistency, idempotency, retries, dead-letter handling, and per-destination states**. Never assume an API call success means a vendor instantly erased every copy.

### 18.5. Handling Partial Failures

If primary deletion succeeds while warehouse fails:

- Do not restore the primary profile just to keep systems “in sync.”
- Keep restricted/deleted state at the source.
- Log a finding for the warehouse, owner, and remediation path.
- Block reporting or out-of-scope data usage where needed.
- Retry idempotently and verify.
- Never report outcomes beyond what was achieved.

### 18.6. Statutory Deadlines and Asynchronous Design

Workflows may span multiple steps, yet **eventual completion after arbitrary delay is not automatically compliant**. Design to meet applicable statutory/contractual deadlines while communicating transparently on limits or exceptions.

## 19. Privacy by Design for Deletability

### 19.1. Design Deletion at Collection Time

Do not wait for the first erasure request to ask “Where is this data?” When designing a feature, document:

- Collection purpose and retention limits.
- Stores/consumers receiving the data.
- IDs enabling location without excessive identification.
- Ways to block out-of-scope use and halt sync.
- Deletion/rectification in sources and copies.
- Vendors/subprocessors and responsibilities.
- Backups/restores and media lifecycles.
- Fields carrying separate retention duties.

### 19.2. Avoid Over-Collection to Simplify Deletion

An app needing only course completion status may not need exact GPS coordinates. What is never collected, copied, or sent to vendors never needs erasing. **Data minimization reduces deletion failure risk at the root.**

### 19.3. Separate PII from Long-Lived Business Data

If receipts must be kept, design schemas to strip unnecessary personal attributes while preserving mandatory figures. Assess **remaining linkability**; never assume a pseudonymous code makes a receipt anonymous.

### 19.4. Data Contracts with Deletion Terms

Events sent to vendors should not carry every user field. Data contracts should specify:

- Purpose and scope.
- Schema/fields and matching identifiers.
- Rectification/deletion or sync-stop mechanisms.
- Retention and consumers.
- Versioning and tombstone handling.
- How schema changes are tested.

### 19.5. Never Retain Indefinitely by Default

Establish TTLs/lifecycles and purpose checks right when designing caches, logs, queues, artifacts, snapshots, or trial datasets. **Do not apply arbitrary blanket TTLs** across all data; govern by conditions and law.

### 19.6. Deletion Must Not Cause New Leaks

Staff searching for data to delete might export entire tables to laptops, creating fresh copies during remediation. Design **permissioned queries, in-place operations, and minimized evidence**.

### 19.7. Deletion Testing as a Release Gate

Before enabling a new data-collection feature, ask:

> “If a user or retention rule requires handling this record tomorrow, how do we locate every copy, delete/restrict under proper authority, and prove the outcome?”

If the answer is merely “run DELETE on the main table,” refine the design before collecting or sharing more data.

## 20. Access Control During Deletion

### 20.1. Viewing Privileges Differ from Deletion Privileges

Support staff may intake requests and check status without holding bulk production deletion rights. A purge service may hold namespace/table-scoped privileges for authorized operations without reading full profile payloads.

### 20.2. Break-Glass and Emergency Deletion

During an incident, exposed data may require rapid handling. Emergency privileges should have:

- Valid purpose and appropriate approver.
- Time bound and scope limit.
- Operation audits without excess payloads.
- Post-incident review path.
- Evidence preservation controls when investigative duties apply.

Never use “emergency” privileges to destroy evidence unlawfully or bypass preservation duties.

### 20.3. Authenticating Requesters and Sensitive Operations

For irreversible deletions, verify identity and anomalous behavior. Avoid **unnecessary collection of ID documents** for convenience; if verification evidence is collected, assign separate purpose, access controls, and retention.

### 20.4. Tenant- and Resource-Level Authorization

A request from tenant A must never delete tenant B's data even with matching IDs. Enforce **object-level/tenant-level authorization at the backend**, not relying on frontend or URL ID strings.

### 20.5. Preventing Erroneous Mass Deletion

Controls may include:

- Explicit scope and metadata/count dry-runs.
- Record count/rate caps.
- Independent approval for high-risk tasks.
- Appropriate transactions/checkpoints.
- Verification of impacted targets.
- Alerts on large deviations from expected counts.

Never let dry-run features dump full deletable records into logs.

### 20.6. Separate Restore Privileges from Delete Privileges

Staff executing hard deletes should not unilaterally restore data, and vice versa. Restore mechanisms must reconcile deletion events to prevent unauthorized resurrection.

## 21. Illustrative YAML: Scoped Deletion Case Record

This sample uses **synthetic IDs and governance metadata only**, containing no real names, emails, or profiles. It shows how to separate **request, legal decision, technical outcomes, and evidence**. Pending fields do not imply approval.

~~~yaml
deletion_case_id: "DSR-FAKE-002"
module: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Data Deletion and Disposal"
topic: "Logical Deletion and Physical Deletion"
source:
  channel: "privacy_request_portal"
  verified_requester: "pending_identity_verification"
  authority: "pending"
  request_type: "personal_data_erasure"
  request_received_at: "example-not-a-real-timestamp"
subject:
  internal_reference: "FAKE-SUBJECT-101"
  tenant_reference: "FAKE-TENANT-7"
  affected_data_categories:
    - "account_profile"
    - "learning_progress"
    - "support_ticket"
    - "analytics_events"
decision:
  applicable_law_review: "pending"
  verified_scope: "pending"
  verified_legal_conditions: "pending"
  legal_holds: []
  retained_exceptions: []
  retention_and_deadline_review: "pending"
  authorized_decision_reference: null
protection:
  restrict_processing_when_applicable: true
  revoke_active_sessions_when_appropriate: true
  prevent_new_exports_where_required: true
  log_raw_personal_data: false
execution:
  idempotency_reference: "ERASURE-JOB-FAKE-002"
  generation: 12
  versioned_tombstone: "pending"
  active_sources:
    - system: "account-db"
      method: "hard_delete_after_scope_review"
      state: "NOT_STARTED"
      evidence_reference: null
    - system: "learning-db"
      method: "purge_or_restrict_by_decision"
      state: "NOT_STARTED"
      evidence_reference: null
  derived_and_copies:
    - system: "search-index"
      state: "NOT_STARTED"
    - system: "redis-cache"
      state: "NOT_STARTED"
    - system: "warehouse"
      state: "NOT_STARTED"
    - system: "object-store-attachments"
      state: "NOT_STARTED"
    - system: "cdc-and-queues"
      state: "NOT_STARTED"
    - system: "support-crm-vendor"
      state: "NOT_STARTED"
  backup:
    sources: ["primary-backup-demo"]
    policy_and_legal_review: "pending"
    restore_guard: "requires_test"
    next_lifecycle_action: "pending"
    status: "PENDING_ASSESSMENT"
  physical_media:
    action_required_for_this_case: "pending_architecture_assessment"
    method_reference: null
    verification_reference: null
verification:
  checklist_version: "demo-v1"
  active_data_query_check: "pending"
  queue_replay_check: "pending"
  vendor_completion_check: "pending"
  backup_restore_guard_check: "pending"
  findings: []
  confidence_and_limitations: "pending"
communication:
  owner: "privacy-response-owner"
  response_status: "draft_not_sent"
  confirmed_scope: []
  pending_sources: []
  exception_explanation: "pending_if_applicable"
governance:
  product_owner: "learning-product-owner"
  technical_owner: "deletion-workflow-owner"
  privacy_legal_reviewer: "designated-privacy-role"
  vendor_owner: "vendor-management-role"
  decision_source: "trusted_approval_workflow_only"
  audit_retention_policy: "pending"
  incident_escalation: "approved_channel"
status: "PENDING_REVIEW_NOT_COMPLETE"
~~~

### 21.1. Deletion Records Must Not Store Data Being Deleted

Copying entire user JSON objects into **deletion_case.payload** “for proof” is poor design, creating a new hard-to-purge PII store. Use **minimal references, data categories, scoped outcomes, and evidence sources**. If references remain person-linkable, protect them as linkable data.

### 21.2. Prevent Self-Modification to “COMPLETE”

Status updates must originate from trusted workflows with permissions, history, and per-system results. Requesters must never self-assign **status: COMPLETE** as proof a right was fulfilled.

### 21.3. Retained Items Need Targets and Grounds

In **retained_exceptions**, valid exceptions must record data scope, purpose/basis, read permissions, expiry conditions, and approver—never a bare **legal_hold: true** on the whole account lacking details.

### 21.4. Do Not Mistake Sample YAML for Real Retention Rules

The sample leaves deadlines blank because law, purposes, and architecture are unvetted. Do not invent **7/30/90-day** milestones as statutory deadlines or apply one limit to every copy.

## 22. Illustrative TypeScript: Deletion States and Idempotency

The snippet below uses **synthetic data and pure functions** without deleting any real DB. Goal: show that **deletion requires an approved scope, per-system tracking, and never reporting completion while unverified targets remain**.

~~~ts
type DataTarget =
  | "account-db"
  | "learning-db"
  | "search-index"
  | "warehouse"
  | "cache"
  | "support-vendor"
  | "backup-review";

type TargetState =
  | "NOT_STARTED"
  | "IN_PROGRESS"
  | "VERIFIED"
  | "EXCEPTION_APPROVED"
  | "FAILED"
  | "EVIDENCE_PENDING";

type TargetResult = {
  target: DataTarget;
  state: TargetState;
  evidenceReference?: string;
  approvedExceptionReference?: string;
};

type DeletionCase = {
  caseReference: string;
  scopeReference: string;
  generation: number;
  authorizedByTrustedWorkflow: boolean;
  results: TargetResult[];
};

type CompletionDecision = {
  completed: boolean;
  outstanding: DataTarget[];
  reasons: string[];
};

const requiredTargets: readonly DataTarget[] = [
  "account-db",
  "learning-db",
  "search-index",
  "warehouse",
  "cache",
  "support-vendor",
  "backup-review"
];

function assessDeletionCompletion(
  deletion: DeletionCase
): CompletionDecision {
  const reasons: string[] = [];
  const outstanding: DataTarget[] = [];

  if (!deletion.authorizedByTrustedWorkflow ||
      !deletion.scopeReference ||
      deletion.generation <= 0) {
    reasons.push("Missing trusted scope or decision");
  }

  for (const target of requiredTargets) {
    const result = deletion.results.find(item => item.target === target);
    if (!result) {
      outstanding.push(target);
      reasons.push("Missing result for " + target);
      continue;
    }

    const verified =
      result.state === "VERIFIED" &&
      Boolean(result.evidenceReference);
    const approvedException =
      result.state === "EXCEPTION_APPROVED" &&
      Boolean(result.approvedExceptionReference);

    if (!verified && !approvedException) {
      outstanding.push(target);
      reasons.push("Unreconciled " + target);
    }
  }

  return {
    completed: reasons.length === 0,
    outstanding,
    reasons
  };
}

function acceptDeletionVersion(
  storedGeneration: number | null,
  incomingGeneration: number
): boolean {
  // Ignore older or already-processed duplicate events.
  return storedGeneration === null ||
    incomingGeneration > storedGeneration;
}

const demo: DeletionCase = {
  caseReference: "DSR-FAKE-002",
  scopeReference: "SCOPE-FAKE-002",
  generation: 12,
  authorizedByTrustedWorkflow: true,
  results: [
    { target: "account-db", state: "VERIFIED",
      evidenceReference: "EV-A" },
    { target: "learning-db", state: "VERIFIED",
      evidenceReference: "EV-B" },
    { target: "search-index", state: "VERIFIED",
      evidenceReference: "EV-C" },
    { target: "warehouse", state: "VERIFIED",
      evidenceReference: "EV-D" },
    { target: "cache", state: "VERIFIED",
      evidenceReference: "EV-E" },
    { target: "support-vendor", state: "EVIDENCE_PENDING" },
    { target: "backup-review", state: "VERIFIED",
      evidenceReference: "EV-G" }
  ]
};

const outcome = assessDeletionCompletion(demo);
// outcome.completed === false because vendor lacks evidence.
// Never report "all copies deleted" in this state.
void outcome;
~~~

### 22.1. Valid Metadata Status Does Not Prove Legal Compliance

The function checks metadata only. It **does not assess whether an exception is legally valid, whether system coverage is complete, or whether evidence reflects real outcomes**. An ID like **EV-A** could point to an out-of-scope file; authorized specialists and technical controls must verify.

### 22.2. Target Lists Must Be Generated from Live Data Maps

In the demo, **requiredTargets** is static. Production systems need target lists generated by **data category, subject, tenant, purpose, lineage, and vendor**. Hardcoding 7 targets allows a newly added SDK to slip past closure checks undetected.

### 22.3. Limits of Idempotency and Versioning

**acceptDeletionVersion** illustrates simple numeric ordering; real systems must ensure trusted version generation, handle duplicates, multi-source conflicts, legitimate new account creation, and tombstone lifespans. Never accept client-supplied version numbers to drive deletion decisions.

### 22.4. Never Use "EXCEPTION_APPROVED" to Mask Failures

An exception requires **an explicit authority reference and scope**, never to excuse technical glitches like lost vendor responses. **Unverifiable outcomes** must be recorded as missing evidence, not disguised as legal exceptions.

## 23. TypeScript Example: Consumer Blocking Stale Events from Recreating Profiles

In distributed systems, an **upsert** event can arrive after a **delete** event. This state simulation uses synthetic data only; production execution requires transactions, concurrency control, reliable event sources, message ordering, and appropriate retention.

~~~ts
type DemoEvent =
  | { type: "UPSERT"; resourceId: string;
      generation: number; label: string }
  | { type: "DELETE"; resourceId: string;
      generation: number };

type RecordState = {
  lastGeneration: number;
  deleted: boolean;
  label?: string;
};

function applyDemoEvent(
  prior: RecordState | undefined,
  event: DemoEvent
): RecordState {
  if (prior && event.generation <= prior.lastGeneration) {
    return prior; // ignore replay, duplicate and stale messages
  }
  if (event.type === "DELETE") {
    return {
      lastGeneration: event.generation,
      deleted: true
      // No user content in the tombstone.
    };
  }
  return {
    lastGeneration: event.generation,
    deleted: false,
    label: event.label
  };
}

let state: RecordState | undefined;
state = applyDemoEvent(state, {
  type: "UPSERT",
  resourceId: "FAKE-USER-1",
  generation: 8,
  label: "Fixture learner"
});
state = applyDemoEvent(state, {
  type: "DELETE",
  resourceId: "FAKE-USER-1",
  generation: 9
});
state = applyDemoEvent(state, {
  type: "UPSERT",
  resourceId: "FAKE-USER-1",
  generation: 8,
  label: "Old fixture"
});
// state.deleted === true: v8 event does not recreate data.
void state;
~~~

### 23.1. Why Generation Numbers Matter

Relying purely on **message arrival time** allows delayed events to overwrite deletions. Generation numbers or consistent per-resource ordering determine **which change is newer**.

### 23.2. Do Not Keep Tombstones Forever Without Assessment

Resource IDs can link to subjects. Keeping tombstones to block replay serves a technical purpose yet still requires **a lifecycle and processing conditions**, especially if carrying emails/phones or stable identifiers.

### 23.3. Legitimate Account Re-Registration

If a deleted user validly registers again, the architecture must distinguish **a new resource** from replayed old data. Never resurrect old history merely because emails match. Use new IDs/generations and reviewed account-linking rules.

### 23.4. Limitations of the Example Model

This code lacks persistent storage, multi-consumer race handling, authorization checks, retry/DLQ management, and external vendor integration. It is a teaching tool—**never copy verbatim into a production deletion pipeline**.

## 24. Physical Media Deletion and Sanitization Evidence

### 24.1. Objectives of Sanitization

When disposing of or repurposing storage media, goals may include:

- Preventing device recipients from reading personal data.
- Reducing recovery feasibility below validly accepted risk thresholds.
- Complying with security policies, laws, contracts, and applicable standards.
- Preserving evidence of appropriate method execution.

Some practices distinguish **clear, purge, and destroy** by objective and recoverability, though applicable current guidance, media type, and exact methods must be consulted; **never assign an assurance level to a software command** without verification.

### 24.2. HDD, SSD, and Cloud Require Different Methods

| Media | Considerations | Verification to Check |
| --- | --- | --- |
| Magnetic HDD | Overwrite mechanics and drive traits apply | Approved method, drive health, outcome |
| SSD/NVMe | Wear leveling and spare blocks undermine file overwrite | Device-level sanitization commands where suited, confirmation, fallback when unsupported |
| USB / flash cards | Firmware quality and wear leveling vary widely | Never assume quick format equals secure destruction |
| Encrypted smartphone/laptop | Device keys, secure reset, security chips, secondary storage | Encryption/key state and manufacturer-supported methods |
| Backup tapes | Device-level overwrite, reuse, or destruction | Tape labels, backup scope, certificates, chain of custody |
| Cloud managed disk/object | Users do not directly control physical drives | Shared responsibility, lifecycle, copies, crypto/keys, and vendor assurance |
| Multi-tenant storage | Cannot destroy a drive holding other customers' data | Provider logical/cryptographic/sanitization controls and appropriate evidence |

### 24.3. Conditions for Crypto-Erasure

For key destruction to work within intended scope:

1. Data must actually be encrypted across relevant copies.
2. Target keys must not be shared outside the deletion scope.
3. No uncontrolled key copies, wrapping/escrow, or recovery paths remain.
4. Plaintext must not remain in caches, logs, snapshots, or other exports in scope.
5. Key revocation/destruction follows an authorized process with evidence.
6. A remediation plan exists if misconfiguration or key backups are discovered.

Destroying the wrong key can cause **loss of others' data** and breach preservation duties; design and verify upfront.

### 24.4. Physical Destruction Is Not the Default for Single Erasure Requests

A multi-tenant cloud server or SSD holding many users' data cannot be physically shredded each time one account requests deletion. Application-level deletion must be properly engineered; physical sanitization typically belongs to **media, service, hardware lifecycles, or proper encryption architectures**.

### 24.5. Sanitization Evidence

Records may log:

- Asset/media identifier.
- Device type and condition.
- Operator and authority.
- Applied method/internal standard.
- Outcome and verification method.
- Date, location, and third party if any.
- Exceptions, failures, and alternative actions.
- Record retention conditions and access control.

Never treat a generic disposal-service invoice as sufficient proof for **a specific drive** lacking asset-level scope.

### 24.6. Internal Device Reuse

Reassigning a laptop from Employee A to Employee B must not just create a new login profile while leaving the drive intact. Enforce governed handling for local profiles, offline files, secrets, backups, and sync tools. Never delete data subject to preservation duties without authority.

### 24.7. Media Disposal Vendors

When outsourcing disposal, inspect **contracts, chain of custody, asset counts, methods, audit rights, and evidence**. Risk spans not only destruction itself, but transport, staging storage, authorized personnel, and proof records.

## 25. Evidence, Testing, and Completion Criteria

### 25.1. “Command Sent” Differs from “Verified”

A delete API returning HTTP 202 generally means **the request was accepted for processing**; even a 200 response carries API-contract-specific semantics and does not prove all replicas, caches, and backups are clean. Read exact **contracts and verification outcomes**.

### 25.2. Evidence by Objective

| Objective | Example Evidence | Does Not Automatically Prove |
| --- | --- | --- |
| Hidden in UI | Test via scoped account | Backends and exports are empty |
| Soft delete | Row shows expected status/timestamp | Payloads removed from storage |
| Primary hard delete | Transaction query, job result | Replicas, WALs, backups, or vendors are clean |
| Search/cache purge | Index query and cache miss in tests | Warehouse is clear |
| CDC consumer deletion | Tombstone processed, consumer ACK | All retries/backfills halted |
| Vendor deletion | Scoped confirmation and evidence ID | All subprocessors/backups clear |
| Backup controls | Retention config, lifecycle result, restore test | Immediate physical erasure of all backups |
| Media sanitization | Asset ID, method, outcome, verification | Copies on other devices destroyed |
| Prevent recreation | Replay/backfill/restore test using fixtures | Zero future bugs forever |

### 25.3. Positive and Negative Verification

A strong deletion test should:

1. **Before:** Verify synthetic data is readable across expected sources.
2. **Execute:** Run the workflow in an authorized test environment.
3. **After:** Verify synthetic data is no longer available in in-scope locations.
4. **Follow-up:** Replay old events, rerun ETL, or test restore to confirm no reappearance.
5. **Limits:** Document which systems cannot be directly tested and alternative evidence used.

Never use “not found” from a wrong-key query as proof of successful deletion.

### 25.4. Do Not Over-Trust Rows Affected

A `DELETE` returning **0 rows affected** may mean:

- Data was already deleted earlier.
- Wrong ID/tenant.
- Data resides in another table.
- Request was out of scope.
- A transaction rolled back.

Returning **1 row affected** likewise does not prove copy removal. Require **idempotency, scope, and verification queries** rather than trusting row counts alone.

### 25.5. Periodic Reconciliation

A governance program should reconcile:

- Approved deletion requests.
- Mandatory systems/consumers per the data map.
- Per-source completion status.
- Unresolved errors or DLQs.
- Suspected resurrected records.
- Justified retained subsets.
- Vendor/schema changes lacking deletion mappings.

Even a flawless workflow fails if a **stale data map** misses a newly deployed system.

### 25.6. Verify Within Scope, Never Promise Absolutes

A sound conclusion reads:

> “Verified account absence in primary, read replica, and search index within tested scope; CRM request confirmed processed by vendor; backups are restricted and managed under an assessed policy with a tested restore guard. We lack sanitization evidence for all physical media at the vendor.”

State this only when those facts are verified. **Internal technical reports may be more detailed than user replies**, yet must never contradict them.

### 25.7. Audit Details

Audits should log:

- Request ID / data categories.
- Authorized decision and scope version.
- Target systems.
- Operation type, timestamps, and outcomes.
- Evidence IDs, owners, and exceptions if any.
- Retry or verification-failure status.

Avoid logging raw emails, chat contents, tokens, ID photos, or system secrets. **Deletion evidence itself requires retention and access controls.**

### 25.8. Limitations That Must Not Be Hidden

Systems cannot confirm deletion of copies on uncontrolled personal devices or outputs copied by independent recipients. Where legal rights demand extra steps, comply with law—while communicating honest verification bounds and party responsibilities.

## 26. Roles, RACI, and Decision Governance

### 26.1. Roles Requiring Coordination

- **Product / Business Owner:** Defines purposes, features, and deletion impacts.
- **Data Owner:** Classifies data, maintains data maps, and defines record relationships.
- **Privacy / Legal:** Determines rights, obligations, exceptions, authority, and responses.
- **Security:** Governs access controls, evidence, incidents, and sanitization standards.
- **Engineering:** Designs schemas, APIs, CDC, tombstones, and delete/restore flows.
- **Operations / SRE:** Operates databases, backup/DR, retention, and media lifecycles.
- **Vendor Owner:** Coordinates processors/recipients, contracts, evidence, and subprocessors.
- **Support:** Intakes requests, runs proportionate verification, delivers approved responses.
- **Internal Audit / Risk:** Performs independent checks and policy-aligned reviews where applicable.

Smaller teams may combine roles, yet must maintain **privilege separation and evidence**, preventing one account from self-approving, executing, and self-certifying sensitive decisions.

### 26.2. Illustrative RACI

R = Responsible, A = Accountable within process, C = Consulted, I = Informed. **RACI does not alter legal controller/processor roles or statutory authority.**

| Activity | Product / Data Owner | Privacy / Legal | Engineering / Ops | Security | Vendor / Support |
| --- | --- | --- | --- | --- | --- |
| Define data purposes/categories | **A/R** | C | C | C | I |
| Verify requests and rights | C | **A** legal scope | I | C | **R** intake/verification |
| Determine valid retention exceptions | C | **A/R** | C | C | I |
| Build deletion target map | **A** on scope | C | **R** | C | R for vendors |
| Design soft/hard deletion | C | C | **A/R** | C | I |
| Control purge and backup privileges | I | C | **R** | **A** on policy protection | C |
| Execute cross-system deletion | I | C | **A/R** | C | **R** vendor coordination |
| Reconcile evidence and errors | C | C | **R** | **A** on policy verification | R for vendors |
| Respond to individual rights | I | **A** content/rights | C | C | **R** communication |
| Device sanitization | I | C when duties affected | **R** | **A** policy method | R if vendor outsourced |
| Respond to data reappearance | C | **R** obligations | **R** containment | **A/R** technical coordination | C |

### 26.3. Exception Approval Authority Differs from Technical Privileges

A DBA holds `DELETE` execution rights yet **has no inherent authority to decide legal retention**. A Privacy/Legal specialist vets legal criteria yet cannot confirm backup erasure without technical evidence.

### 26.4. Periodic Review of Deletion Runbooks

Review triggers:

- New systems, data fields, SDKs, or vendors added.
- Retention or contract changes.
- AI integration or embedding storage introduced.
- Database engine, backup, or DR changes.
- Legal, compliance, or regulatory order changes.
- Deletion failures, incidents, or user complaints.
- Service retirement and media disposal.

### 26.5. KPIs Must Not Incentivize Reckless Deletion

| KPI | Value | Risk of Mis-Optimization |
| --- | --- | --- |
| % requests with scope/owner | Is accountability assigned? | Purely ticking paperwork boxes |
| % targets VERIFIED | Are copies actually handled? | Marking success upon command dispatch |
| % DLQ errors resolved | Are consumers keeping up? | Deleting DLQ messages to drop error counts without purging data |
| Processing time per duty | Are deadlines met? | Skipping verification to close fast |
| Data reappearance count | Are restores/backfills reliable? | Assuming zero by not monitoring |
| % vendors with evidence | Is the chain governed? | Accepting unscoped “Done” emails |
| % backup restore guard passes | Does recovery prevent resurrection? | Testing only one snapshot |
| % media sanitization with certs | Is disposal compliant? | Certificates lacking asset mapping |

Report metrics alongside **denominators, system scope, request types, and review periods**. Never optimize for “fast deletion” by bypassing law or evidence.

## 27. Eight Practical Scenarios

Scenarios below are **training hypotheticals** and do not establish legal conclusions for real enterprises.

### Scenario A — User Deletes Account, Database Only Flags It

**Context:** A learner clicks “Permanently delete account.” The app sets **is_deleted = true**, hides the profile, yet keeps email, learning history, support records, and restore rights for every Support agent. No hard-delete schedule exists.

**Analysis:** This is logical deletion—insufficient to claim data exited active stores or ceased being usable. Broad restore access heightens risk, and the word “permanently” misleads users.

**Remediation:**

1. Distinguish account closure features from statutory erasure rights.
2. Identify retainable vs. deletable data categories and legal bases.
3. Restrict access immediately where appropriate.
4. Design transitions from soft delete to timed/conditional purge.
5. Check search, warehouse, email, and vendors.
6. Correct UI copy and notices to match reality.

**Takeaway:** **A status flag is not proof of permanent deletion of all data.**

### Scenario B — DELETE Succeeds, Search Still Returns Results

**Context:** Engineering runs `DELETE` in the primary DB. Primary queries show no profile, yet a search API still returns the name and ticket snippets in autocomplete.

**Analysis:** The search index is a separate copy needing dedicated handling. Delete events may have failed, index refresh lagged, or caches held documents. DB outcomes do not prove end-to-end completion.

**Remediation:**

1. Scope data exposed via search.
2. Inspect outbox/CDC consumers and DLQs.
3. Delete documents scoped by tenant/resource; refresh/invalidate.
4. Verify via search APIs across relevant roles.
5. Add deletion propagation tests before release.
6. Periodically reconcile deletion events against indexes.

**Takeaway:** **Source hard delete does not auto-purge indexes or derived copies.**

### Scenario C — Backup Restore Resurrects Profile

**Context:** Account and warehouse purged a user's data. An incident restores an old snapshot. Post-restore ETL jobs reload the profile into the warehouse, and the email provider receives an old signup event.

**Analysis:** Restore and replay are **recreation vectors**, not just incomplete initial deletion. Architecture requires restore guards and version/suppression controls.

**Remediation:**

1. Contain/restrict usage of reappeared data.
2. Identify affected snapshot, timeframe, and records.
3. Reapply deletion/restriction state from trusted sources.
4. Block replay of stale events.
5. Reconcile warehouse, email, vendors, and backups.
6. Assess rights/incident duties and respond within scope.
7. Run restore drills with fixtures to prevent recurrence.

**Takeaway:** **A sound deletion system must survive recovery.**

### Scenario D — Running DELETE and Claiming “SSD Overwritten”

**Context:** An engineer deletes personal data rows from an SSD-backed database and writes in an audit report that bytes were physically overwritten and unrecoverable.

**Analysis:** Database `DELETE` operates at the engine/data-model level; MVCC, WALs, pages, and SSD mechanics may preserve data at lower tiers. No valid sanitization evidence exists.

**Remediation:**

1. Correct claims exceeding evidence.
2. Document exact active-DB actions performed.
3. Identify backups, logs, replicas, and media.
4. Review device sanitization needs under policy/contracts.
5. Upon hardware disposal, execute approved media-specific sanitization.
6. Retain certificates bound to exact assets and scope.

**Takeaway:** **Database hard delete and secure media sanitization are not the same operation.**

### Scenario E — Legal Hold Retains All Marketing Data

**Context:** A customer disputes an invoice. Staff set **legal_hold = true** across the entire account, freezing clickstreams, ad preferences, location logs, and multi-year tickets without review.

**Analysis:** An exception has specific scope, purpose, and duration; it does not justify keeping everything. Unrelated data still requires processing under applicable conditions.

**Remediation:**

1. Identify the disputed items and retention grounds.
2. Separate invoices/required evidence from unrelated marketing and behavioral data.
3. Restrict view privileges and forbid out-of-scope reuse.
4. Set review/release triggers on the hold.
5. Execute deletion for eligible in-scope items.
6. Document the exception for accountability without creating excess PII copies.

**Takeaway:** **Retaining one subset does not justify keeping everything.**

### Scenario F — CRM Vendor Reports “Done” While AI Retains Copies

**Context:** A user requests deletion of support content. The CRM vendor replies “Completed,” yet an AI ticket-summarization tool still shows old content and logs prompts at a subprocessor.

**Analysis:** Determine which systems “Completed” covers, AI purposes, party roles, and respective duties. Never assume a primary vendor cleared every branch.

**Remediation:**

1. Classify AI summaries/logs as subject-linked data per context.
2. Request scoped evidence covering CRM, AI, and subprocessors.
3. Check contracts, retention, and rights-execution paths.
4. Handle in-scope copies per law/conditions.
5. Ensure sources stop re-sending tickets.
6. Update data maps and vendor deletion runbooks.

**Takeaway:** **One vendor's completion status does not reflect the entire processing chain.**

### Scenario G — Out-of-Order Events Resurrect Data

**Context:** A warehouse consumer receives `DELETE user v12`, then receives `UPSERT v11` from a retry. Lacking version checks, the deleted profile reappears.

**Analysis:** An event-orchestration bug, not merely missing DB permissions. Needs tombstones/generations/ordering and replay guards.

**Remediation:**

1. Isolate reappeared data within scope.
2. Reconcile event sources and versions.
3. Fix consumers to reject stale versions overwriting newer states.
4. Test duplicate, out-of-order, DLQ, and restore paths.
5. Govern tombstone lifecycles and minimum retention.
6. Reconcile sources and consumers.

**Takeaway:** **Deletions must hold across retries, replays, and async sync.**

### Scenario H — Disposing of a Laptop by “Deleting Files”

**Context:** An employee transfers teams; their old laptop holds customer CSVs and support tokens. IT deletes the Downloads folder and reassigns the hardware. The SSD was not sanitized per procedure, and cloud sync still holds copies.

**Analysis:** File deletion cannot prove SSD sanitization; credentials, synced copies, and app data also remain. Govern assets and storage across scope.

**Remediation:**

1. Inventory data sources, accounts, and cloud sync.
2. Revoke related tokens and access rights.
3. Apply device- and policy-appropriate sanitization.
4. Verify method, asset ID, and operator.
5. Check cloud drives and backups.
6. Never delete evidence under unauthorized preservation duties.

**Takeaway:** **Deleting files and handing over hardware do not prove data destruction.**

## 28. Edge Cases and Difficult Decisions

### 28.1. Account Deletion Followed by Re-Registration with Old Email

A user may re-register with a previously used email. Never resurrect old history without valid grounds. Distinguish:

- **The deleted old account.**
- **The new account with its own ID/generation.**
- **Data validly retained** in receipts or elsewhere under separate purposes.
- **Suppression/tombstones** sufficient to block old replays without holding excess personal info.

Avoid using raw emails as indefinite global keys lacking purpose/conditions.

### 28.2. One File Containing Multiple People's Data

A group project document holds identities of A, B, and C; A requests removing their info. **Deleting the whole file** harms B/C's rights; **doing nothing** ignores A's rights. Consider redaction, splitting data, scoped evidence retention, and legal requirements.

### 28.3. Data in Aggregated Reports

A completion report for a 1,000-person class may not identify individuals, whereas statistics for a one-person class or rare cohort allow inference. Never invoke **aggregated** as a blanket basis for indefinite retention when individuals remain identifiable.

### 28.4. Already-Trained AI Models

A trained model may encode or reproduce personal info in hard-to-trace ways. Neither assume **deleting source data** automatically clears model traces nor assume full model retraining is always required. Analyze **data types, memorization/reproduction risk, rights obligations, risk mitigations, and evidence** per law and architecture.

### 28.5. Difference Between Email Opt-Out and Account Deletion

Opting out of ads requires **stopping marketing use**; it does not automatically erase transactional records. Equally, it forbids keeping marketing profiles without valid purpose. Manage suppression properly with minimal data and lifecycles.

### 28.6. Offline Devices

A mobile app holding an offline cache may miss deletion events. The server must block stale syncs, manage tokens, and design apps to wipe local data upon reconnect/conditions, without promising remote access to uncontrolled devices in every situation.

### 28.7. Copies Sitting in Email History

Staff emailed a customer CSV. Deleting primary DB records does not erase recipient inboxes, downloads, mail archives, or mail backups. Determine authority, obligations, and coordination—and better yet, **stop creating ad-hoc export files upfront**.

### 28.8. Publicly Exposed Data

Removing a profile from a public page does not erase external screenshots, scrapes, or caches. Organizations must fulfill obligations within their capability/authority, explain limits, and avoid promises they cannot verify.

### 28.9. Cloud Contracts Allowing Logical Deletion Without Media Inspection

Multi-tenant cloud providers do not grant customers access to physical drives. Rely on **contracts, assurance docs, audit reports, and provider-executed sanitization** to assess—rather than assuming lack of datacenter access precludes data protection.

### 28.10. Records Encrypted Under Shared Keys

Destroying a shared key destroys others' data; keeping it allows decrypting the requester's copy. Design **key granularity, key lifecycles, plaintext caches, and copy handling** upfront.

### 28.11. Data in Immutable Logs

Append-only logs for recovery/accounting may contain PII. Design **minimal PII-free events**, offload sensitive fields to deletable stores, use appropriate restrictions/lifecycles/key disposal, and vet exceptions rather than treating “append-only” as a license to keep forever.

### 28.12. Lost or Inaccessible Backups

If backup media is lost before a deletion decision, “device missing” is not proof of disposal. It may constitute an asset/incident issue needing evaluation of data types, encryption, permissions, and recoverability.

### 28.13. Rolled-Back Deletion Commands

A `DELETE` transaction may roll back on error. Logging “deletion succeeded” pre-commit falsifies reports. **Confirm only post-commit with state verification**, keeping outbox/events atomic with the transaction.

### 28.14. Queries Missing Data Due to Insufficient Permissions

A tester with Row-Level Security restrictions may see zero rows not because data is deleted, but because access is denied. Tests must specify **observation sources and privileges**, never equating empty results alone with proof.

### 28.15. Data Restored for Incident Investigation

Responders may restore copies into isolated environments under proper authority and duties. Control purpose, access, retention, restore guards, and post-investigation disposal. Never assume restores are always banned or unconditionally permitted.

## 29. Incidents, Deletion Failures, and Remediation Paths

### 29.1. Signals Requiring Reporting

- Soft-deleted data still receiving marketing messages.
- APIs returning hard-deleted records from caches/indexes.
- Backup restores causing deleted profiles to reappear.
- Vendors failing to confirm mandatory deletion scope.
- Purge jobs deleting the wrong tenant/person.
- Tokens or support data left on decommissioned devices.
- Deleted records appearing in AI outputs or new exports.
- Deletion scripts logging raw PII into new logs.

Not every failure is an externally reportable incident; assess **nature, impact, and legal/contractual duties**.

### 29.2. Initial Steps

1. **Record event and scope:** System IDs, data, affected subjects, time, and symptoms.
2. **Escalate via right channels:** Privacy/Legal/Security/Ops per runbook.
3. **Contain:** Restrict APIs, exports, queues, permissions, or vendors under authority.
4. **Avoid extra copies:** Never paste real data into team chats for debugging.
5. **Preserve evidence:** Do not improperly purge investigative logs.
6. **Separate knowns from unknowns:** Never state absolutes without proof.
7. **Fix root cause:** Repair consumers, data maps, retention, permissions, contracts, or restore guards.
8. **Reconcile and respond:** Verify sources and fulfill obligations.

### 29.3. Erroneous Deletion Impacts Other Rights

A faulty purge can destroy mandatory receipts, break others' files, or obstruct contracts. This demands **authorization controls and error reduction**—not skipping valid deletion. Test for both **under-deletion and over-deletion**.

### 29.4. Upon Detecting Data Reappearance

Do not merely rerun `DELETE` and close the ticket. Find **the recreation source**—ETL, retries, snapshot restores, or re-imports—otherwise the error repeats.

### 29.5. When Vendors Do Not Confirm

Check:

- What rights do contracts/laws provide?
- What alternative evidence can the vendor supply?
- Can data sharing be reduced or halted?
- Who assesses risk and user obligations?
- Is an incident investigation or escalation needed?

Never turn **“vendor didn't reply”** into “deleted” or “definitely breached.”

### 29.6. Incident Notification Duties

Deadlines, thresholds, and recipients depend on applicable law, incident specifics, and contracts. Never apply one global timeframe or label every failure a breach without specialist review.

### 29.7. Post-Incident Lessons

Review:

- Missing lineage/owners?
- APIs/SDKs/vendor feeds added without deletion paths?
- Backup restores untested?
- Missing per-system outcome evidence?
- Excessive permissions or missing audits?
- User notices overpromising capabilities?
- Can collection be minimized to prevent recurrence?

### 29.8. Data Reappearance Response Diagram

~~~mermaid
flowchart TD
    A[Detect data that should be deleted] --> B[Assess source, scope, and impact]
    B --> C[Contain access and recreation flows]
    C --> D{Recreation source known?}
    D -- No --> E[Inspect queues / ETL / restores / vendors / caches]
    E --> D
    D -- Yes --> F[Fix logic, permissions, or source config]
    F --> G[Execute deletion within valid scope]
    G --> H[Test replay / restore and reconcile]
    H --> I{Verification evidence sufficient?}
    I -- No --> E
    I -- Yes --> J[Assess obligations, respond, document lessons]
~~~

This diagram does not replace evidence preservation or emergency handling; follow authorized runbooks, especially if out-of-scope disclosure is suspected.

## 30. Checklists and Common Misconceptions

### 30.1. Before Implementing Soft Delete

| Question | Requirement |
| --- | --- |
| Why retain payload after hiding? | Specific valid purpose, condition, and timeframe |
| Who can restore? | Roles, authority, and audit—never all admins by default |
| Which APIs must stop returning data? | Backend authorization/query filtering |
| Which jobs must stop using data? | Marketing, analytics, AI, exports, notifications |
| Does data linger in search/cache? | Invalidation plan and tests |
| Is sync state emitted to consumers? | Tombstone/event/version where suited |
| When does hard delete start? | Triggers, owners, targets, and error handling |
| Are special erasure rights triggered? | Legal review; avoid unjustified delays |
| Must subsets stay for other purposes? | Segregate and minimize data |
| What does the UI mean by “delete”? | Transparent wording matching reality |

### 30.2. Before Hard Delete in Databases

| Question | Verification Needed |
| --- | --- |
| Right person and right tenant? | Server-side verification/authorization |
| Table/relationship inventory ready? | Data map and foreign keys |
| Receipts/holds involved? | Grounded decision; avoid over-deletion |
| Copies in replicas/indexes/warehouses? | Target list and methods |
| Could others' data be impacted? | Test cascades/restricts and relations |
| Did the transaction commit? | Appropriate results and queries |
| MVCC/WAL/CDC implications? | Engine mechanics, retention, and downstream |
| Performance risks? | Batching, checkpoints, and monitoring |
| Job privileges too broad? | Service accounts, scope, and approvals |
| Do logs capture PII? | Redaction and minimal audits |
| Post-deletion evidence exists? | Scoped queries/ACKs/reconciliation |

### 30.3. Before Claiming Complete Deletion

| Scope | Evidence / Condition |
| --- | --- |
| Primary | Record absent from active data per operation |
| Replica | Replication synced and query state verified |
| Search/cache | Queries return no profile; invalidation verified |
| Warehouse | Consumers processed tombstones; in-scope rows removed |
| Event/queue/DLQ | No resend jobs or unresolved errors |
| Object/file | In-scope objects and versions handled |
| Backup/restore | Lifecycle, restrictions, and restore guard evaluated |
| Vendor/subprocessor | Scoped results/exceptions per role and contract |
| Devices/media | Appropriate method when scope requires sanitization |
| Legal hold/retention | Justified retained items have separate access and timelines |
| Derived data | Linkability and obligation scope assessed |
| Communication | State only verified facts; never promise absolutes |

### 30.4. Media Disposal Checklist

1. Identify asset and media type.
2. Identify data and sensitivity.
3. Check preservation obligations or other constraints.
4. Select approved sanitization method for the device.
5. Revoke associated accounts, tokens, and keys.
6. Control device access and transport.
7. Execute method per procedure.
8. Verify and handle failures.
9. Record outcome tied to asset, operator, date, and method.
10. Account for cloud sync, backups, and external copies.

### 30.5. Backup / Restore Checklist

- Do you know what data categories and regions backups hold?
- Are permissions, retention, and recovery rules defined?
- Do immutable or subprocessor copies exist?
- Can post-snapshot deletion requests be identified?
- Do restores run inside isolated environments?
- Are deletions/rectifications/restrictions reapplied before going live?
- Are ETL and CDC tested against recreation?
- Is backup handling aligned with law and architecture?
- Does evidence honestly disclose what still exists?

### 30.6. Feature Release Gate Checklist

- Does the new feature genuinely need the personal data it collects?
- Can fields be minimized or aggregated?
- Are data flows, consumers, vendors, and backups documented?
- Is retention set per purpose?
- Do deletion operations exist at sources and copies?
- Do APIs/SDKs/queues react to deletion states?
- Are out-of-order and idempotent tests in place?
- Is tenant/object-level authorization enforced?
- Are legal holds and separate retentions supported?
- Is there a plan for reconciliation, failures, and subject rights?
- Is the meaning of “delete” clearly explained to users?
- Are owners and re-evaluation triggers assigned for architectural changes?

### 30.7. Misconceptions About Soft Delete

**“Soft delete erases personal data.”** Not automatically; data may remain intact in tables.

**“Hidden from UI means nobody can see it.”** Backends, exports, admins, and BI may still access it.

**“Adding `deleted_at` means every query filters it.”** Raw SQL, ETL, search, and other services may omit filters.

**“Soft delete is always mandatory before hard delete.”** No. Workflows depend on obligations and architecture.

**“Keep soft-deleted data forever in case users change their minds.”** Needs purpose/basis/timeframe; erasure rights cannot be stalled arbitrarily.

**“Tombstones lack emails so they are never personal data.”** Stable IDs can still link to individuals depending on context.

**“Any Support agent should be able to restore deleted accounts.”** Restoration requires authority, time limits, and valid purpose.

### 30.8. Misconceptions About Hard Delete and Media

**“DELETE FROM x guarantees every byte is overwritten.”** False; DB engines, WALs, MVCC, and media maintain separate storage layers.

**“VACUUM means all backups vanish too.”** VACUUM/compaction are engine mechanics and do not purge external snapshots.

**“Deleting files on SSD is always unrecoverable.”** Hardware-appropriate sanitization methods are required.

**“Overwriting a file five times always beats secure erase.”** No universal rule applies across all SSDs and environments.

**“Quick format securely destroys a hard drive.”** Not automatically; follow media- and goal-specific procedures.

**“A lost USB drive can be marked ‘destroyed’.”** Unaccounted-for hardware is not proof of sanitization.

**“Destroying an encryption key always deletes one person's data.”** Shared keys or lingering plaintext/key copies invalidate claims or destroy others' data.

**“Cloud provider saying ‘secure infrastructure’ proves all objects are erased.”** Distinguish customer controls, versioning, lifecycles, physical layers, and evidence scope.

**“Shred the disk on every user deletion request.”** Impractical for multi-tenant architectures; use layered methods.

### 30.9. Misconceptions About Copies and Sync

**“Deleting on primary deletes replicas instantly.”** Replication lag or sync failures occur.

**“Publishing a DELETE event means all consumers are done.”** Consumers may fail, route to DLQ, or ignore events.

**“Deleting from search clears the warehouse too.”** Those are separate stores.

**“Backups are just for emergencies so they sit outside privacy.”** Backups may contain PII needing lifecycles and controls.

**“Restored databases remember who was deleted.”** Mechanisms must reapply deletions and block replays.

**“Aggregated reports are always anonymous.”** Small cohorts and rare values allow individual inference.

**“Hashed data is no longer personal data.”** Assess dictionary/linkage and re-identification risks.

**“AI outputs have nothing to do with erasure rights.”** Outputs/embeddings may still link to individuals.

**“Deleting the DB deletes CSVs downloaded by staff.”** Exports follow separate lifecycles.

### 30.10. Misconceptions About Rights and Evidence

**“User clicking delete account means wiping all receipts.”** Assess separate statutory retention duties.

**“Legal hold allows keeping all data indefinitely.”** Exceptions need scope, legal basis, review dates, and purpose limits.

**“One deletion timeframe fits all laws and systems.”** Timelines depend on law and context.

**“Sending a vendor command means the vendor deleted it.”** Distinguish received, processing, completed, and verified.

**“Vendor saying ‘Done’ proves all subprocessors acted.”** Verify scope and evidence.

**“No rows found means definitely deleted.”** Queries may use wrong IDs/tenants or lack read permissions.

**“Locked account means data no longer exists.”** Disable differs from delete.

**“We encrypt data so no erasure rights apply.”** Encryption does not replace processing/deletion obligations.

**“Deletion proof should archive full original profiles for audits.”** That creates sensitive duplicate copies.

**“Privacy is Legal's job; deletion is the DBA's job.”** Requires Product, Data, Security, SRE, Support, and Vendor Management coordination.

**“100% closed tickets means data won't reappear.”** Requires reconciliation and restore/replay testing.

**“If you can't delete immediately, promise deleted and clean up later.”** Never promise beyond evidence; comply with law and communicate truthfully.

**“Every deletion bug is a breach reportable on a fixed clock.”** Obligations depend on law/contract and incident specifics.

## 31. Self-Check Questions and Practical Exercises

### 31.1. Foundational Questions

1. Distinguish **logical deletion**, **database hard delete**, and **media sanitization** with three examples.
2. Why is a “permanently delete account” button misleading when the system only sets **deleted_at**?
3. Does a query returning 0 rows after `DELETE` prove data cannot be recovered from SSDs or backups? Why?
4. How can MVCC, WAL, and CDC preserve or recreate copies after hard delete?
5. When is soft delete useful for distributed sync, and when can it not be the final step?
6. Is a tombstone containing only a user ID guaranteed not to be personal data?
7. Distinguish masking, pseudonymization, anonymization, and crypto-erasure.
8. Why is destroying a multi-customer shared encryption key risky?
9. What issues arise when deleting objects in a versioned bucket?
10. Why does deleting a thumbnail not delete the original image or OCR data?
11. An app deletes an account at primary, yet search still surfaces it. Which components need checking?
12. Why might a CDC consumer ignore a `DELETE` event?
13. Why can a late old-version `UPSERT` resurrect data?
14. How does idempotency help retried deletion workflows?
15. What causes deleted data to return after a restore? How do you design a restore guard?
16. When might a data subset carry a retention obligation, and why does that not allow keeping everything?
17. Someone emails a deletion request. Why verify authority without collecting excess ID documents?
18. How do **REQUESTED, RECEIVED, COMPLETED_SCOPED, and VERIFIED** differ?
19. Why is a vendor “Done” insufficient to declare subprocessors clean?
20. Why must retention of deletion evidence itself be governed?
21. On SSDs or cloud disks, how does file deletion differ from sanitization?
22. When decommissioning a laptop, besides local files, what systems and secrets must be checked?
23. Why must a legal hold have scope and release triggers?
24. Can a data warehouse keep aggregate reports after deleting personal profiles? What must be assessed?
25. Why is fulfilling erasure rights a multi-team responsibility rather than just a DBA task?
26. How does synthetic data support deletion testing and Privacy by Design?
27. When can an erroneous deletion violate another person's rights?
28. Without download logs, can you conclude nobody accessed a resurrected record?
29. What does an API returning HTTP 202 for a delete command mean, and what does it not mean?
30. What scopes, evidence, and limits must a transparent “deleted” conclusion disclose?

### 31.2. Exercise A — Redesigning the “Delete Account” Button

**Hypothetical Context:** A learning app has **users**, **learning_progress**, **certificates**, **payments**, **support_tickets**, and **marketing_events** tables. Currently “Delete account” only updates **users.is_deleted = true**, yet tells users “Your data has permanently vanished.”

**Tasks:**

1. Rewrite possible outcomes: account disablement, soft delete, hard delete, and justified retention handling.
2. Identify tables and consumers to inventory, including warehouse/search/CRM/email.
3. Design tenant/object-level authorization checks for deletion requests.
4. Propose isolated handling for receipts under verified retention duties without deleting or keeping everything.
5. Design a deletion workflow with request IDs and per-destination results.
6. Draft user messaging showing verified status accurately without absolute promises.
7. Define conditions prohibiting continued marketing use of soft-deleted data.
8. Design a test ensuring deleted accounts cannot be restored by routine Support privileges when prohibited.

**Passing Criteria:** Identifies mismatch between promise and action; separates scope, duties, copies, and verification outcomes.

### 31.3. Exercise B — SQL DELETE and Missed Copies

**Hypothetical Context:** An engineer runs account deletion in an MVCC relational DB with read replicas, CDC to warehouse, Redis cache, search index, and scheduled backups. They report “physically deleted customer data across all systems.”

**Tasks:**

1. List layers where data may remain after the command.
2. Explain why row disappearance from queries does not prove sanitization.
3. Propose a target map and execution order.
4. Identify which consumers need deletion events and tombstones.
5. Design checks ensuring no stale responses from replicas, search, cache, or warehouse.
6. Address backup/restore guards and legally aligned retention.
7. Rewrite a technical conclusion with scope, statuses, and limitations.
8. Analyze the failure if an event fires before `DELETE` commits.

**Passing Criteria:** Avoids confusing engine transactions with physical destruction; verifies per source and handles async sync.

### 31.4. Exercise C — Preventing Data Resurrection from Queues

**Hypothetical Context:** A consumer receives events:

| Arrival Order | Type | Generation | Meaning |
| --- | --- | --- | --- |
| 1 | UPSERT | 17 | Old profile |
| 2 | DELETE | 19 | User deleted |
| 3 | UPSERT | 18 | Delayed event |
| 4 | DELETE | 19 | Duplicate retry |
| 5 | UPSERT | 16 | Backup replay |

**Tasks:**

1. Describe expected state after each event.
2. Write pseudocode or explain the version/generation logic.
3. Explain how stale or duplicate events are rejected.
4. Define tombstone lifecycle and linkable-ID risks.
5. Design tests for out-of-order, duplicate, retry, DLQ, and replay.
6. Specify how a new resource is created if the user validly re-registers.
7. Identify limits of generation numbers if events come from multiple unordered sources.

**Passing Criteria:** Prevents v18/v16 from overwriting deletion v19; accounts for permissions, retention, and event provenance.

### 31.5. Exercise D — Deletion Request with Retention Exceptions

**Hypothetical Context:** A user requests erasure of personal data. Systems hold learning history, support content, marketing data, and invoices/receipts subject to specialist-confirmed statutory retention.

**Tasks:**

1. Classify each data category and purpose.
2. Identify deletable items, retainable items, and questions for Privacy/Legal.
3. Document legal basis, scope, and exception release conditions.
4. Design access separation between retained receipts and marketing profiles.
5. Determine how to strip unneeded attributes from receipts or related copies where appropriate.
6. Draft an honest response covering retained portions without saying “all data is gone.”
7. Set triggers to resume deletion upon retention expiry.
8. Check third-party rights in related receipts/tickets.

**Passing Criteria:** Never uses legal holds or “retention obligations” to justify keeping everything indefinitely.

### 31.6. Exercise E — Handling Backups and Recovery

**Hypothetical Context:** Production stores accounts and learning progress. Daily backups sit in DR storage; a restore next week recovers an older snapshot predating several erasure requests. ETL and email jobs are running.

**Tasks:**

1. Map backups, restores, ETL, and the email provider.
2. Specify how to store deletion events with integrity, minimization, and proper permissions.
3. Describe the isolated-environment restore sequence.
4. Reapply in-scope deletions/rectifications/restrictions before opening production.
5. Design guards blocking old jobs or event replays.
6. Address backup retention and snapshot handling per obligations.
7. Write a synthetic-data test table covering pre- and post-restore scenarios.
8. Specify evidence proving active systems post-restore do not recreate in-scope data.

**Passing Criteria:** Solves recreation risk rather than merely “re-deleting,” without imposing one universal backup rule.

### 31.7. Exercise F — Designing Media Sanitization

**Hypothetical Context:** An enterprise decommissions 20 SSD laptops, 5 removable HDDs, 3 backup tapes, and several unused cloud block volumes. Devices vary in sensitivity; one HDD is under evidence preservation.

**Tasks:**

1. Classify media, data, and related duties.
2. Select **sanitization method categories** per medium under organizationally approved standards/procedures.
3. Distinguish logical file deletion, app hard delete, secure erase, and physical destruction.
4. Explain why file overwriting is insufficient on SSDs.
5. Assign execution and verification roles.
6. Design records covering asset, method, outcome, errors, and chain of custody.
7. Address cloud provider tasks under shared responsibility, contracts, and versioning.
8. Handle the preserved HDD without unauthorized deletion.

**Passing Criteria:** Matches methods to media, data, law/contracts, and verification; avoids losing preserved data or under-sanitizing devices.

### 31.8. Exercise G — Auditing Vendor Deletion Confirmations

**Hypothetical Context:** Requests were sent to CRM, email provider, AI summarizer, and a subprocessor. Responses:

- CRM: **DONE** without stating scope.
- Email provider: **RECEIVED**.
- AI provider: **COMPLETED_SCOPED** with a report ID.
- Subprocessor: no response.

**Tasks:**

1. Distinguish the meaning and gaps of each status.
2. Identify which cases are not yet verified.
3. Request privacy-minimized evidence from each vendor.
4. Check request grounds/authority per actual legal relationship.
5. Assess remaining data in logs, prompts, backups, or exports.
6. Write an internal report separating knowns and unknowns.
7. Propose final status and user response decisions per applicable law.

**Passing Criteria:** Refuses to close everything on one “Done” email; manages uncertainty and party responsibilities.

### 31.9. Group Exercise — Deletion Feature Design Board

Assign roles:

- **Product:** Defines user intent and UX impacts.
- **Privacy/Legal:** Vets rights, purposes, conditions, exceptions, and deadlines.
- **Engineering:** Builds schemas, APIs, events, tombstones, idempotency, and tests.
- **SRE/Operations:** Controls backup/restore, DBs, media, deletion rights, and logs.
- **Data/Analytics:** Inspects warehouses, data lakes, models, and derived data.
- **Vendor Owner:** Maps recipients and disposal evidence.
- **Support:** Drafts notices and tracks user requests.
- **Security/Audit:** Verifies outcomes and incident impacts.

**Scenario:** The organization plans to launch “Delete Personal Data” for a learning platform featuring accounts, certificates, payments, CRM, analytics, AI, and backups.

Deliverables:

1. Purpose, rights, and scope specification.
2. Data diagram and deletion target matrix.
3. Soft-delete locations with valid justifications/timelines.
4. Locations requiring hard delete/purge/sanitization.
5. Justified retained subsets and review owners.
6. Event, tombstone, retry, DLQ, and restore guard mechanisms.
7. Pre/post test scenarios and “VERIFIED” criteria.
8. Clear notices avoiding unproven “permanent” promises.
9. Incident plans for data reappearance and vendor offboarding.
10. Decision authority and post-release monitoring plan.

### 31.10. Guiding Solution Criteria

A satisfactory design does not delete everything with one command. It must be:

- **Semantically accurate:** Distinguishes disable, hide, soft delete, hard delete, and sanitization.
- **Accurately scoped:** Identifies whose data, where, why, and under what obligations.
- **Properly authorized:** Enforces verification, authority, law, and explicit exceptions.
- **Data-minimized:** Retains only justified subsets, cutting excess attributes.
- **Technically thorough:** Covers replicas, indexes, caches, warehouses, logs, queues, backups, and vendors.
- **Distributed-safe:** Implements versioning, idempotency, retries, and anti-resurrection.
- **Media-aware:** Avoids applying one file-delete recipe across SSDs, cloud, and backups.
- **Evidence-driven:** Separates sent, received, executed, reconciled, and sanitized.
- **Privacy by Design:** Engineers deletability from collection/sharing onward.
- **Truthfully communicated:** Claims only verified facts, stating valid retentions and meaningful limits.

## 32. Conclusion

**Logical deletion and physical deletion** are distinct techniques solving different problems. **Logical deletion** marks data inactive while potentially retaining payloads and recoverability. **Hard delete** removes records or objects from active storage models, yet does not automatically prove data vanished from MVCC, WALs, replicas, caches, indexes, backups, vendors, or physical media. **Sanitization and crypto-erasure** aim to eliminate recoverability at the media/key layer within designed bounds, yet likewise do not automatically erase external copies.

A reliable deletion workflow begins with **purpose, data scope, individual rights, and actual legal conditions**. Organizations must decide what stops being used, what requires retention under valid exceptions, who holds authority, and when execution must occur. Deletion must then span **sources, copies, derived systems, queues/CDC, backups/restores, devices, and vendors**, backed by reconciliation, error handling, anti-resurrection testing, and minimal evidence.

In the spirit of **Privacy by Design**, the best solution is not an ultra-powerful **DELETE** command, but **avoiding unnecessary collection and sharing upfront, mapping lifecycles, setting justified retentions, enforcing proper access controls, and building deletability and verification into the product**. UIs and responses must also stay honest: confirming **where data was deleted, within what scope, what is validly retained, and what remains to be verified** rather than making unproven absolute promises.

When these principles are upheld, **data deletion** ceases to be an isolated DBA command and becomes an organization-wide privacy capability tied directly to **purpose, minimization, transparency, responsible sharing, controlled retention, subject rights, and accountability across the personal data lifecycle**.
