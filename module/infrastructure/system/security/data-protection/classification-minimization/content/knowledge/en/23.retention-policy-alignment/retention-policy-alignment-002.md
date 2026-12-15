# Retention by Purpose: Aligning Data Retention Periods with Processing Purposes

A scheduling application stores email addresses to send confirmations, keeps appointment statuses for customer support, writes logs to diagnose errors, and generates monthly appointment count reports. If the development team sets `retention_days = 365` for all appointment-related data, they have merged **multiple purposes with different lifecycles** into a single rule. Email serves a one-time delivery, logs serve incident investigation, transaction records may carry separate obligations, and aggregated metrics may need long-term retention for trend comparisons. When one purpose ends, not all data must be deleted immediately; yet not all data may continue being used simply because one reason remains to retain part of the record.

**Retention by purpose** is the practice of designing **retention durations and continuation conditions** around **specific processing purposes**, data categories, lifecycle milestones, related obligations, and copy scopes. Instead of asking "how many days does this table keep data?", ask: **"for which purpose is this field or record set being retained; when does that purpose end; and once it ends, should we delete, minimize, isolate, or restrict use?"**.

This lesson belongs to the **Retention Policy Alignment** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides learners in designing data classification and minimization policies from inventory and sensitivity labeling to purposes and sharing scope; applying masking, collection restriction, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle.

After this lesson, learners can:

- Distinguish **purpose limitation**, **storage limitation**, **retention schedule**, **data minimization**, **archive**, **legal hold**, and **deletion**.
- Build a **purpose → data scope → time anchor → retention condition → action** matrix for business data, logs, audits, exports, and derived copies.
- Properly handle cases where **multiple purposes apply to the same record or field** without equating "retained" with "usable for every purpose."
- Design policies with versioning, owners, termination conditions, exceptions, recipients, verification, and modifiability.
- Identify deletion/minimization mechanisms across databases, caches, queues, logs, backups, vendors, search, and AI/RAG.
- Write YAML policies, exploratory SQL, policy evaluator pseudocode, flowcharts, test cases, and acceptance checklists.
- Avoid false conclusions such as "SECRET must be kept longest," "removing from a dashboard equals full deletion," or "just take the longest duration for the whole table."

> **Scope note:** This lesson presents governance and technical design methods, not legal advice. There is no universal retention day count for all data or all jurisdictions. Durations, processing conditions, preservation obligations, and deletion cases must be verified against applicable law, contracts, business purposes, and organizational authority.

## 1. What Is Retention by Purpose?

**Retention** refers to maintaining data for a period of time or until a **lifecycle condition** is satisfied. It is not necessarily a fixed number of days counted from record creation.

Examples:

- Notification data may be needed during delivery and retries per policy.
- Support records may be retained while a ticket is open and for an approved subsequent period or condition.
- Diagnostic logs are kept to investigate operational issues for an appropriate window.
- Audits of privileged actions may carry distinct purposes and preservation requirements.
- Monthly aggregated data may continue serving analytics, while individual-level details need not follow.
- Temporary exports may lose their purpose once the request is fulfilled, even if the source data has not yet expired.

**Retention by purpose** requires connecting three elements:

1. **Why retain?** An active valid purpose or obligation.
2. **What exactly is retained?** The necessary asset, field, record, category, copies, and derived data.
3. **Until when and what next?** Anchor, expiry condition, exceptions, and specific action.

### 1.1. Differences from Related Principles

| Concept | Core question | Relationship to retention by purpose |
|---|---|---|
| **Collection minimization** | Do we need to collect this field at all? | Not collecting avoids future retention/deletion duties |
| **Processing minimization** | May we read, use, transmit, or infer from this data? | Retaining a copy does not grant permission for all uses |
| **Purpose limitation** | For what purpose is the data processed? | Each purpose requires its own conditions and scope |
| **Storage limitation** | Is data kept longer than permitted needs/conditions? | Basis for reviewing retention periods |
| **Retention schedule** | What are duration/condition rules per asset and purpose? | Implementable and auditable artifact |
| **Deletion/disposal** | When no longer required, what happens to data and copies? | Verifiable end-of-lifecycle action |
| **Archive** | Move data to a lower-access tier? | Still storing data; does not mean deleted |
| **Legal/regulatory hold** | Is there a specific preservation duty blocking deletion? | Exception with distinct scope, basis, and review |

**Encrypting data does not make its retention period more justifiable.** Encryption is a security control for data that is still permitted or required to be kept.

## 2. Why "One TTL for the Whole Table" Is Usually Not Enough

An `appointments` table may contain fields with different purposes and lifecycles:

| Field group | Typical purpose | End of need may rely on | Issue with a single TTL |
|---|---|---|---|
| `contact_email` | Send confirmation/reminder | Notification status and retry conditions | Kept long simply because the transaction record persists |
| `appointment_time`, `status` | Schedule management | Appointment lifecycle, service obligations | Early deletion may destroy needed records |
| `free_text_notes` | Handle special requests | When related support need ends | Sensitive data sits in the same table unnecessarily |
| `transaction_ref` | Transaction reconciliation | Appropriate obligation or reconciliation cycle | Cannot be decided solely by appointment age |
| `error_code`, `duration` | Error diagnostics | Investigation/observability window | Log copies have different purpose and storage from business tables |
| `monthly_count` | Trend analytics | Approved reporting purpose | Can keep aggregate while dropping details |
| `audit_action_ref` | Action traceability | Audit policy/separate obligation | Audits should not inherit application log TTLs |

This does not mean every field must always have an independent TTL in the database. A system can design **partitions, auxiliary tables, views/projections, field-reduction workflows, or state-based policies**. What matters is determining retention by **actual purpose and scope**, not storage structure convenience.

### 2.1. Classification Is Not a Duration Formula

SECRET data may need a very short lifespan; an INTERNAL record may need long-term retention under an active obligation. **Classification indicates protection level, not automatically valid duration**.

| Attribute | Determines what? |
|---|---|
| Classification level | How to protect data while it exists |
| Data category | Information class and specific risks |
| Purpose | Reason for processing and necessary scope |
| Retention condition | When retention continues or conditions end |
| Legal/contractual obligation | Obligations or exceptions needing verification |
| Storage/recipient location | Where copies reside that need policy enforcement and verification |
| Deletion capability | Practical method and timing of handling, including platform limits |

Requiring strong protection **does not justify keeping data longer**, and short retention **does not justify over-collection or excessive processing**.

## 3. Structure of an Executable Retention Rule

A useful rule is more than `duration_days`. It needs enough metadata to evaluate authority, scope, and lifecycle.

| Rule field | Question it must answer | Illustrative example |
|---|---|---|
| `purpose_id` | Why is it retained? | `SEND_APPOINTMENT_REMINDER` |
| `asset_id` / `field_scope` | What data is in scope? | Contact value of eligible appointment |
| `record_scope` | Which record group? | Appointments not yet finished sending |
| `classification` / `category` | How to protect the data? | PERSONAL_CONTACT, CONFIDENTIAL |
| `retention_anchor` | Start point or event for retention? | `notification_completed_at` |
| `retention_condition` | When does retention need end? | Retries finished and approved period elapsed |
| `timezone/clock` | How is time compared? | UTC instant for technical processing |
| `allowed_uses` | What is permitted while retained? | Send notification and reconcile result |
| `recipients` | Which copies are permitted to receive/hold it? | Approved notification provider |
| `action_on_expiry` | DELETE, REDUCE, AGGREGATE, or REVIEW? | Delete working copy; manage status metadata separately |
| `hold_checks` | Any specific preservation exceptions? | Verified hold reference |
| `owner` / `approvals` | Who decides and approves? | Data owner + required reviewers |
| `policy_version` | Which policy version applies? | `BOOKING_RETENTION_V3` |
| `evidence` | How is execution proven? | Job ID, record count, verification status |

**A rule lacking a time anchor or termination condition must not default to "keep forever."** It should route to a review queue with restricted access/uses while waiting, with an owner and resolution deadline, rather than auto-deleting without sufficient basis.

### 3.1. Anchors Must Be Tied to Business Semantics

Suppose a support record is created on Feb 01 but resolved on Mar 28. A policy defining retention after **ticket closure** differs significantly from one counting from **ticket creation**. You need to know:

- Can a ticket be reopened?
- Is `closed_at` counted from the first closure or the final effective closure?
- Is there a `resolved` state that is not yet `closed`?
- Is there an active appeal/dispute process?
- Can update events arrive late?

Do not use `created_at` merely because that column already exists in the table.

## 4. The Purpose–Retention Matrix

A useful retention schedule can first be laid out as a table for joint review by data owners, engineering, security, and privacy/legal.

| Purpose | Data scope | Anchor / end event | Action after completion | Notes |
|---|---|---|---|---|
| Create and manage schedule | Appointment data needed to deliver service | Completion/cancellation and related conditions | Minimize or delete unneeded parts | Transaction records may carry separate obligations |
| Send confirmation | Contact channel and minimal notification payload | Delivery outcome, retry, or workflow end | Delete working copy; manage status metadata separately | Do not store credentials or raw requests in logs |
| Ticket support | Assigned ticket and related contents | End of support per policy | Review/minimize/delete unneeded content | Attachments may contain unexpected data |
| Measure latency | Route template, duration, error code | Event time or ingest per rule | Delete/roll off telemetry | No need for email or body |
| Access auditing | Actor ref, asset ref, action, decision | Audit event and separate audit conditions | Retention per confirmed obligation | Preserve integrity, do not copy payloads |
| Monthly reporting | Month, metric dimensions, counters | Reporting period and analytics purpose | Keep aggregate in scope; handle details separately | Assess small-group inference |
| Share data with vendor | Minimal dataset per agreement | Request end/termination per terms | Return/delete or substantiated exception | Track recipient copies |
| Specific security investigation | Approved incident-related data | End of investigation and retention conditions | Restrict/delete strictly in scope | Do not turn investigations into indefinite blanket retention |

The table intentionally omits fixed day counts because **durations must be verified and approved**. Implementations may add `period`, `business_calendar`, `timezone`, or policy-specific conditions.

### 4.1. Distinguish Usage Limits from Retention Limits

A record may have:

- **Processing eligibility:** purpose A only allows using the data until task A finishes.
- **Storage retention:** data must still be retained for obligation B, but may no longer be used for A.
- **Archive access:** the retained copy is isolated, readable only by a group authorized under active conditions.
- **Deletion eligibility:** once all valid retention conditions end and no exceptions apply, deletion/minimization can be scheduled per scope.

"Still retained" **does not mean "still readable by every service."**

## 5. Purpose Lifecycle: From Approval to Termination

A purpose should not rely solely on a boolean `active=true/false` flag. Useful states include:

| State | Meaning | Data behavior |
|---|---|---|
| **DRAFT** | Newly proposed purpose | No new processing permissions granted |
| **APPROVED** | Approved under verified conditions | Open permissions only within scope |
| **ACTIVE** | Task is underway | Process minimal fields and records |
| **COMPLETING** | Ending, with remaining jobs/retries/reconciliation | Do not open new out-of-scope flows |
| **ENDED** | Corresponding processing purpose has ended | Block new uses for this purpose |
| **RETENTION_ONLY** | Data must be kept due to another condition or obligation | Store/read only within permitted scope, no reuse |
| **ELIGIBLE_FOR_DISPOSAL** | No verified retention condition remains | Plan approved deletion/minimization |
| **PENDING_REVIEW** | Insufficient facts or conflict exists | Restrict and route to review, do not expand |
| **COMPLETED** | Processed and verified per scope | Retain evidence metadata; list remaining exceptions |

This is an **illustrative state model**, not a mandatory standard. Systems may merge states, but should avoid letting a single `is_deleted` flag obscure multiple distinct stages.

### 5.1. When a Purpose Ends

Steps to evaluate:

1. Stop **new** tasks from using data for that purpose.
2. Check active batches, queues, retries, and caches.
3. Identify which assets/fields/records served only the ended purpose.
4. Check independent purposes and active retention obligations.
5. Move data requiring retention to an appropriate state/access zone, halting use for the old purpose.
6. Plan minimization/deletion for eligible parts, including copies.
7. Reconcile and record evidence; do not declare completion until fully processed.

An `ENDED` purpose may also need to be recorded as **audit metadata** for a substantiated period. There is no need to retain the entire original payload just to prove it once existed.

## 6. One Record Serving Multiple Purposes: The Core Problem

Suppose an `order` record is used for:

- **A — Order fulfillment:** requires shipping address during delivery.
- **B — Support:** requires order ID and certain details during the support window.
- **C — Financial reconciliation:** requires transaction fields within confirmed obligations.
- **D — Trend reporting:** requires only aggregated outcomes.
- **E — Error diagnostics:** requires only error codes and technical metadata.

When A ends, **do not automatically delete the whole record** if B/C still have retention conditions, nor **treat B/C as permission to keep and use the shipping address for D/E**.

### 6.1. Why "Take the Longest Period" Is Often Wrong

A naive algorithm:

~~~text
retention_until(record) = MAX(
    purpose_A_expiry,
    purpose_B_expiry,
    purpose_C_expiry,
    ...
)
~~~

This may avoid premature deletion of data that truly must be kept, yet it **over-retains all fields** and leaves the door open for expired purposes to keep using the data. It also ignores that each purpose has different **record scopes, field scopes, and allowed operations**.

A better approach:

1. Identify the exact set of fields and records **genuinely needed for each purpose**.
2. Independently evaluate processing/retention conditions and exceptions per purpose.
3. When A ends, **revoke A's permissions**, even if the physical record persists for B/C.
4. Split/minimize data: delete fields serving only A, or isolate what still must be kept.
5. If keeping the intact record for a specific obligation, **restrict read, use, and sharing permissions** to that obligation's scope.
6. When no valid retention condition remains for a data unit, evaluate end-of-lifecycle disposal.
7. Track copies/derivatives by their own purposes and retention.

**Not every system can delete individual fields immediately.** Migrations, table splits, or controlled archival may be required; implementation limitations must be documented transparently and addressed via a plan.

### 6.2. Field and Purpose Matrix Example

| Field | Purpose A: delivery | Purpose B: support | Purpose C: reconciliation | Purpose D: reporting |
|---|---|---|---|---|
| `order_ref` | Yes | Yes | May be needed | Not necessarily exported |
| `shipping_address` | Yes during delivery | Only when specific support case needs it | Usually no; verify | No |
| `customer_contact` | Per required channel | Conditionally per case | Not by default | No |
| `transaction_ref` | May be needed | May be needed | Per policy | Detail not needed |
| `error_code` | Per business flow | Per case | May not be needed | Aggregated form usable |
| `monthly_count` | No | No | No | Yes |

This table is an **analytical example**, not a conclusion about payment or commerce industry obligations. In implementation, business/data owners and legal roles must confirm the actual scope.

## 7. Retention by Field, Record, Asset, and Derived Data

### 7.1. Field-Level Retention

A sensitive `notes` column may only be needed while resolving a ticket. If the ticket table must keep metadata for another purpose, you can:

- Delete/minimize `notes` content on eligible records.
- Split sensitive content into a separate table or object with its own retention.
- Replace original content with a status code or verified summary.
- Ensure logs, search indexes, snapshots, and exports are handled accordingly.

**Masking in the UI is not field-level deletion** if the original content still resides in the database or index.

### 7.2. Record-Level Retention

Records may differ by milestone:

- Open ticket.
- Closed ticket.
- Reopened ticket.
- Record under dispute/investigation.
- Record eligible for deletion.

Do not mass-delete via `created_at < now() - interval 'N days'` if policy is actually based on `closed_at`, status, and retention obligations.

### 7.3. Asset-Level Retention

A log set or export bucket may follow lifecycles based on **event time, object creation, or export completion**, but this does not guarantee every object in the bucket shares the same purpose. Use partitioning/metadata or asset classification to avoid mixing streams with different retention periods.

### 7.4. Derived-Data Retention

An aggregate report, search index, OCR text, embedding, or cached answer has **its own purpose and lifecycle**, yet maintains lineage back to the source. If the source is modified/deleted or permissions change, assess which derivatives must be updated/deleted and which still have independent grounds for retention.

**Reducing data can change protection levels**, but outputs must not be declared "anonymous" simply because IDs were hashed or aggregated; small groups, joinability, and re-identification must still be evaluated.

## 8. Determining Time Anchors and Retention Calculations

A retention rule may use days, months, years, business events, or compound conditions. However, **duration alone is insufficient**; the anchor and time semantics must be defined.

| Asset | Anchors typically needing review | Risk if misused |
|---|---|---|
| Application log | `event_at` or `ingested_at` per policy | Late events keep data longer or trigger surprise deletion |
| Audit event | Time of audited event | Mixing with debug log TTLs |
| Support ticket | Effective closure, or event defined in policy | Reopened ticket still deleted under old timestamp |
| Temporary export | Delivery completion or request termination | File persists after link expires |
| Session/cache | Expiry, task end, or absolute deadline | Sliding-only TTL keeps sessions alive too long |
| Backup | Snapshot time and backup rotation | Misunderstanding backups as supporting instant per-record delete |
| Data warehouse snapshot | Cutoff/snapshot version | Confusing historical "as-of" data with current data |
| AI index | Source/purpose lifecycle, indexed version | Chunks persist after source permissions expire |

### 8.1. Absolute vs. Sliding Windows

- **Absolute expiry:** expires at a point calculated from a defined anchor.
- **Sliding expiry:** valid activity may refresh the window; use only when the purpose permits.
- **Event-based expiry:** waits until a ticket closes, case ends, or specific obligation terminates.
- **State-dependent retention:** OPEN, CLOSED, and UNDER_REVIEW states follow different rules.
- **Combined condition:** requires multiple conditions to hold simultaneously before processing.

**Never reset the retention clock every time a record is read**, if that is merely automated access unrelated to business need; otherwise, a stale dashboard could keep data from ever expiring.

### 8.2. Timezones, Calendar Months, and Clocks

- Use UTC instants consistently for technical processing.
- For durations counted in calendar days/months, define the timezone and end-of-day rules.
- Do not substitute `created_at` for `closed_at` when policy specifies lifecycle completion.
- Use trusted time sources, distinguishing client-sent `event_at` from system-recorded `ingested_at`.
- Control clock skew, late events, and update ordering.
- Version policies so any deletion decision can be traced back to the exact rule used.

`2026-11-30T08:00:00Z` and `2026-11-30T15:00:00+07:00` can represent the exact same instant; do not report a retention inconsistency when timezone strings differ for the same instant.

## 9. Aligning Classification Labels and Purposes with Retention

Classification determines risk while data persists, whereas purpose determines **why storage continues**.

| Label/type | Associated controls | Do not infer |
|---|---|---|
| Verified PUBLIC | Permissions/retention per publication and governance purpose | Indefinite retention just because it is public |
| INTERNAL | Limit internal users and copies | Usable for all internal purposes |
| CONFIDENTIAL | Need-to-know, export restrictions, appropriate encryption | Must be kept longer than INTERNAL |
| SECRET/credential | Avoid logging/excess copies, very narrow access | Permitted to log secrets for investigation |
| UNKNOWN/UNSCANNED | Temporarily restrict, assign owner review | Defaults to PUBLIC or immediate auto-delete |
| PERSONAL_CONTACT | Clear contact scope, recipients, and purpose | Every service needs email just because one does |
| FREE_TEXT/ATTACHMENT | Classify by content and limit lifecycle | Safe just because regex found nothing |

For example, a file containing CONFIDENTIAL data used only to diagnose a single error may require **very short retention** in a protected store; meanwhile, an audit record with less content may have a distinct retention obligation. Two assets need not share the same expiry.

### 9.1. Label Propagation and Retention Metadata

When creating a derived copy, at minimum track:

- `source_asset_id`, `source_version`, `derived_asset_id`.
- Source label and derived label evaluation outcome.
- `purpose_id` for creating the derivative.
- Retention policy and anchor applied to the output.
- Permitted permissions/recipients and approval status.
- How to handle source changes, expiry, or deletion.

Do not pass all metadata to every application unnecessarily; a trusted catalog/registry can be used. However, missing metadata must lead to **review or restriction**, not broad default access.

## 10. Retention Linked to Data Maps and Lineage

Applying a rule only to the primary database is insufficient if data has already been copied.

~~~mermaid
flowchart LR
    A["Approved source and purpose"] --> B["Primary database"]
    B --> C["Service API / worker"]
    B --> D["ETL / BI / reporting"]
    C --> E["Cache / queue / DLQ"]
    C --> F["Log / trace / audit"]
    B --> G["Search / OCR / vector index"]
    B -. "Replica / backup" .-> H["Backup and snapshot"]
    C --> I["Export / vendor"]
    B --> J["Non-production copy"]
    D --> K["Aggregates / derivatives"]
    E --> L["Retention/Deletion coordinator"]
    F --> L
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
~~~

**Lineage** must represent relationships between originals, derivatives, and recipients. This does not mean every copy inherits the exact same duration; each copy must be **evaluated for its own purpose**, yet source relationships remain vital when permissions, labels, or source records change.

### 10.1. Commonly Missed Locations

- Queue retries, dead-letter queues, and local failure spools.
- CSV files in tickets, emails, or shared folders.
- Browsers, downloads, and broadly shared exports.
- Session replays, RUM, crash dumps, traces, and third-party SDKs.
- Object versions, thumbnails, metadata, and incomplete multipart uploads.
- BI snapshots and temporary notebooks.
- Production copies in staging/dev.
- OCR, transcripts, chunks, embeddings, prompt/response caches.
- Vendors and subprocessors across multiple systems.
- Backups not yet past expiry and restores that have not reapplied deletions.

Never assert "no copies exist" simply because an inventory missed them; distinguish **verified** from **no evidence yet**.

## 11. Dedicated Retention for Logs, Audits, and Telemetry

An application log line containing an error code and duration serves a different purpose than an audit event recording a data access decision. Do not apply an identical retention policy solely because both use Elasticsearch, object storage, or the same observability platform.

| Data type | Purpose | Minimal data to retain | Lifecycle issues |
|---|---|---|---|
| **Application logs** | Error diagnostics | Event code, service, route template, correlation ref | Do not log request bodies/credentials |
| **Traces** | Distributed performance analysis | Span ID, operation, duration, status | Baggage/headers may contain excess data |
| **Metrics** | Trend measurement | Bounded-label counters/histograms | User ID/email in metric labels creates risk |
| **Security events** | Anomaly detection | Actor ref, event, result, necessary context | Need-to-know, controlled retrieval |
| **Audit records** | Accountable action traceability | Actor, asset, action, decision, policy version | Integrity, retention per separate obligation |
| **Temporary debug captures** | Investigate a specific incident | Approved fields, bounded volume | Auto-expiry, owner, isolated store and purge |

**Do not log raw secrets simply because logs are kept briefly.** Once a token or credential leaks into logs, assess impact, revoke/rotate where appropriate, and clean up copies rather than merely deleting one line.

### 11.1. Logs Must Also Be Minimized When Shared

An observability provider only needs diagnostic data matching a schema and is not automatically entitled to receive emails or business payloads. Retention by purpose must apply across **producers, collectors, backends, exports, and vendors**, not only in dashboards.

### 11.2. Auditing the Deletion Process

When a deletion batch succeeds, audit logs can record:

- Job ID and timestamp.
- Policy ID/version and purpose.
- Asset ID and batch scope as references.
- Expected record count, processed count, and error/exception counts.
- Approving or executing person or workload.
- Verification results across copies.

Do not retain full deleted records in the audit log as "proof" if the purpose does not require it and conditions do not permit it.

## 12. Purpose-Based Retention When Sharing Data with Vendors

A **Data Sharing Agreement (DSA)** or related contractual terms must help define **what data the recipient holds and until when**. A non-disclosure agreement (NDA) alone does not govern retention durations, purposes, or copy deletion.

For any sharing flow, specify:

1. Each party's purpose and owner.
2. Minimal dataset, fields, records, and granularity.
3. Approved recipients, locations, and subprocessors.
4. Date/condition when the purpose ends and corresponding retention.
5. Received originals, working copies, reports, logs, caches, backups, and AI indexes.
6. Return/deletion conditions, copies kept under obligations, and use restrictions.
7. Reconciliation and completion confirmation methods; parts not directly verifiable.
8. How changes to purpose, schema, recipients, or retention periods are reviewed.

### 12.1. Link Expiration Does Not Mean the Recipient Deleted the Data

A signed URL may expire, yet a partner has already downloaded the file and created copies. **Download rights revoked** and **data still held by the recipient** are two separate states.

When deletion is requested, identify which copies fall under contractual scope, who is responsible, execution outcomes, and appropriate evidence. Never declare "vendor deleted it" merely because the source link is no longer accessible.

## 13. Backups, Snapshots, and Retention by Purpose

Backups typically serve a **system recovery purpose** independent of individual record business purposes. That does not turn backups into a freely queryable data store.

Distinguish:

- **Primary data retention:** when records are deleted/minimized at the source.
- **Backup retention:** cycles and conditions for retaining snapshots for recovery.
- **Access restriction:** who may view/restore backups.
- **Restore replay:** how deletions/permissions/policies occurring after the snapshot timestamp are reapplied.
- **Expiry:** lifecycle handling when snapshots are no longer needed or eligible for retention.
- **Exceptions:** substantiated preservation demands with scope and review schedules.

~~~mermaid
flowchart TD
    A["Data eligible for deletion"] --> B["Approved decision/version"]
    B --> C["Purge primary, cache, and index"]
    B --> D["Write minimal deletion ledger/tombstone"]
    C --> E["Reconcile directly deletable copies"]
    D --> F["Old backups protected per lifecycle"]
    F --> G{"Backup restored?"}
    G -- "Yes" --> H["Isolate and reapply deletion/permission decisions"]
    H --> I["Verify before opening service"]
    G -- "No" --> J["Snapshot expires per policy"]
    E --> K["Record evidence + open items"]
    I --> K
    J --> K
~~~

**Note:** not every backup allows immediate per-record deletion. A design may rely on approved rotation, restricted access, and restore safeguards. However, "hard to delete" must never be confused with "entitled to keep indefinitely." Evaluate technical limits, obligations, and risks.

### 13.1. Object Versioning and Delete Markers

An object storage platform may create a `delete marker` while retaining older versions in history. If policy requires handling prior versions, configure appropriate features and lifecycles with verification. A file disappearing from the default listing **is not proof that all versions were removed**.

### 13.2. Cryptographic Erasure

Deleting an encryption key can render data undecryptable under specific conditions. However, you must prove **no usable copy of the key remains**, addressing key versions, backups, rotation, and cross-asset dependencies. Never use the "crypto erasure" label as a substitute for actual verification.

## 14. Search, OCR, AI/RAG, and Derived Data

A document deleted at the source may still appear through OCR text, vector indexes, prompt caches, or stored outputs. These assets have **purposes and retention requiring independent evaluation**.

| Data form | Risk | How to align retention |
|---|---|---|
| OCR text | Copies sensitive content from scans/images | Source ID, classification, retention/deletion ref |
| Transcript | Sensitive information in speech | Extraction purpose and source/derived duration |
| Search index | Indexed content or metadata persists after deletion | Reindex/delete per source and policy |
| RAG chunks | Split from files, easily losing labels/ACLs | Retain source version, label, ACL, and expiry |
| Embeddings | May link or infer information | Do not assume anonymous; maintain deletion sync |
| Prompt/response cache | Stores excerpts or answers containing data | Separate purpose, limit logs/retention |
| Training set | Data enters long-term processing | Evaluate purpose, conditions, technical limits |
| Model output export | Creates new derivative for recipient | Classify output, recipient, and lifecycle |

### 14.1. Do Not Equate Deleting a File with Removing All Influence from a Model

If data has already been used to train a model, deleting the source file **does not prove its influence vanished from model parameters**. Distinguish inference/RAG from training and evaluate processing conditions, technical verifiability, training datasets, model versions, and applicable obligations.

### 14.2. Permissions and Retention Must Align Before Retrieval

In RAG, expired or unauthorized data should not enter the prompt hoping the model refuses to answer. Filter documents by **identity, tenant, purpose, ACL, classification, and retention/deletion state** before retrieval and before sending context to the model.

## 15. Policy YAML Linking Purpose and Lifecycle

The sample below is a **conceptual format for learning**, not a default schema for a specific storage tool or policy engine. Codes, policy names, and conditions must be verified for real-world deployment.

~~~yaml
policy_set_id: RETENTION_BY_PURPOSE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: data-governance
policy_state: APPROVED_EXAMPLE

defaults:
  unknown_purpose: RESTRICT_AND_REVIEW
  unknown_retention_anchor: RESTRICT_AND_REVIEW
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_recipient: DENY_NEW_SHARING
  no_automatic_indefinite_retention: true
  no_unapproved_early_deletion: true

purposes:
  APPOINTMENT_CONFIRMATION:
    business_owner: booking-data-owner
    source_assets:
      - booking/appointments
    field_scope:
      - appointment_ref
      - selected_contact_channel
      - selected_contact_value
      - appointment_time
    processing_scope:
      allowed: [SEND_CONFIRMATION, CHECK_DELIVERY_RESULT]
      denied: [MARKETING, UNAPPROVED_TRAINING]
    time_anchor: notification_workflow_completed_at
    expiry_condition_ref: BOOKING_NOTIFICATION_EXPIRY_V2
    on_expiry:
      working_contact_copy: DELETE
      delivery_status_metadata: REVIEW_OTHER_PURPOSE
    recipients:
      - approved-notification-provider
    classification_ref: BOOKING_CONTACT_LABEL_V3
    hold_check_required: true

  SUPPORT_CASE:
    business_owner: customer-support-owner
    source_assets:
      - support/tickets
      - support/attachments
    record_scope: assigned_cases_only
    time_anchor: case_closed_at
    reopening_policy_ref: SUPPORT_REOPEN_RULE_V2
    expiry_condition_ref: SUPPORT_CASE_EXPIRY_V2
    on_expiry: REVIEW_AND_DISPOSE_BY_FIELD
    allowed_recipients_ref: SUPPORT_RECIPIENTS_V2
    hold_check_required: true

  APPLICATION_DIAGNOSTICS:
    business_owner: platform-observability-owner
    source_assets:
      - telemetry/application-events
    allowed_fields:
      - event_name
      - error_code
      - route_template
      - duration_ms
      - safe_correlation_ref
    forbidden_fields:
      - raw_request_body
      - auth_token
      - contact_email
      - free_text_notes
    time_anchor: event_at
    expiry_condition_ref: APP_DIAGNOSTIC_RETENTION_V2
    on_expiry: DELETE
    raw_payload_logging: forbidden

  MONTHLY_BOOKING_ANALYTICS:
    business_owner: analytics-owner
    source_assets:
      - booking/monthly-aggregates
    allowed_fields:
      - report_month
      - completed_count
    time_anchor: reporting_period_end
    expiry_condition_ref: REPORTING_RETENTION_V2
    on_expiry: REVIEW_OR_DELETE
    small_group_inference_review_required: true

  SECURITY_AUDIT:
    business_owner: security-audit-owner
    source_assets:
      - audit/privileged-actions
    allowed_fields:
      - actor_ref
      - asset_ref
      - operation
      - decision
      - policy_version
    time_anchor: event_at
    expiry_condition_ref: SECURITY_AUDIT_RETENTION_V2
    on_expiry: OBLIGATION_CHECK_THEN_DISPOSE
    integrity_controls_ref: AUDIT_INTEGRITY_V2

multi_purpose_resolution:
  keep_only_fields_with_current_approved_retention: true
  expired_purpose_loses_processing_rights: true
  evaluate_record_field_and_copy_scope: true
  require_approved_hold_before_suspending_deletion: true
  record_reason_for_restricted_retention: true
  no_implicit_max_duration_for_full_record: true

downstream:
  track_primary_and_derived_assets: true
  cache_queue_log_export_vendor_review: required
  restore_reapplies_deletion_and_access_decisions: true
  record_unverified_recipients_as_open_issues: true

governance:
  policy_version: 1
  require_owner_for_exception: true
  review_when_purpose_changes: true
  review_when_field_changes: true
  review_when_new_recipient: true
  review_when_retention_anchor_changes: true
  metadata_only_execution_evidence: true
~~~

**Note:** `expiry_condition_ref` references intentionally omit day counts. They must point to approved rules with explicit semantics for time, events, and obligations. Simply writing `policy_state: APPROVED_EXAMPLE` in YAML does not mean real approval exists.

### 15.1. Does a New Rule Alter Historical Data?

Not automatically. When changing a policy, determine:

- Effective scope for new records vs. historical records.
- Existing processing/retention conditions and associated permissions.
- Whether applying the new rule to legacy records is permitted under applicable obligations.
- Migration plan and impact testing.
- Policy version, approver, and effective timestamp.
- Handling of in-flight jobs running with cached old policies.

Do not extend retention for all historical records just because someone edited `expiry_condition_ref`; nor automatically delete records covered by a valid exception.

## 16. Pseudocode: Evaluating Retention at the Data-Unit Level

A policy evaluator can determine a **recommended action** per field/record/copy. This is a conceptual model, not drop-in production code.

~~~text
evaluateRetention(dataUnit, evaluationInstant):
    asset = catalog.getVerified(dataUnit.assetId)
    if asset is missing or asset.owner is missing:
        return PENDING_REVIEW("UNKNOWN_ASSET_OR_OWNER")

    labels = classificationRegistry.getVerified(dataUnit)
    purposes = purposeRegistry.getApplicablePurposes(dataUnit)
    lineage = dataMap.getKnownCopiesAndDerivatives(dataUnit)

    if labels are missing or purposes are uncertain:
        return PENDING_REVIEW("UNVERIFIED_CLASSIFICATION_OR_PURPOSE")

    if lineage.hasMaterialGaps:
        flagScopeGapForReview(dataUnit)

    activeUseScopes = []
    justifiedRetentionScopes = []

    for purpose in purposes:
        rule = retentionRegistry.getEffectiveRule(
            purpose.id,
            asset.id,
            dataUnit.fieldScope,
            dataUnit.recordScope
        )

        if rule is missing or rule.anchorIsUnverified(dataUnit):
            return PENDING_REVIEW("NO_VERIFIED_RETENTION_RULE_OR_ANCHOR")

        decision = rule.evaluate(evaluationInstant, dataUnit)

        if decision.processingAllowed:
            activeUseScopes.add(decision.allowedOperationsAndRecipients)

        if decision.retentionRequiredOrPermitted:
            justifiedRetentionScopes.add(
                decision.fieldAndRecordScope,
                decision.expiryCondition,
                decision.reason
            )

    holds = legalHoldRegistry.getVerifiedActiveHolds(dataUnit)
    if holds.exist:
        justifiedRetentionScopes.add(
            holds.exactScope,
            holds.restrictedPurpose,
            holds.reviewCondition
        )

    if justifiedRetentionScopes.isEmpty:
        return PROPOSE_DISPOSAL_WITH_APPROVAL(
            dataUnit,
            verifyCurrentStateAndCopies = true
        )

    if activeUseScopes.isEmpty:
        return RETAIN_RESTRICTED_ONLY(
            exactScope = justifiedRetentionScopes
        )

    if someFieldsNoLongerRequired:
        return PROPOSE_FIELD_REDUCTION(
            keptScope = justifiedRetentionScopes,
            allowedUses = activeUseScopes
        )

    return KEEP_WITH_SCOPED_ACCESS_AND_NEXT_REVIEW(
        justifiedRetentionScopes,
        activeUseScopes
    )
~~~

### 16.1. Safeguards Required in Implementation

- **Current processing conditions** must be verified at an authoritative source; a client-supplied `purpose_id` in a payload grants no authority.
- **Field-level tracking** is difficult if data is embedded in free-text documents; asset review and content transformation may be required.
- **TOCTOU:** a new hold or record state change occurring between candidate selection and execution.
- **Late events:** delayed business events can change anchors or states.
- **Policy version:** jobs must know which version is applied and how rule changes are handled.
- **Partial failures:** DB deletion succeeding while search/vendor deletion fails must never report overall COMPLETE.
- **Retention-only state:** data kept for an obligation does not reopen marketing/analytics rights.
- **Audit:** record decision metadata, not the deleted raw source data.

**Never execute deletion directly inside the evaluation function.** Separate evaluation, approval, dry-run, execution, and verification to avoid acting destructively on uncertain results.

## 17. SQL: Surveying and Building Candidates by Purpose

Hypothetical PostgreSQL metadata table example. It holds no personal payloads; record IDs may still link to source data and require appropriate query permissions.

~~~sql
CREATE TABLE data_retention_state (
    data_unit_id UUID PRIMARY KEY,
    asset_id TEXT NOT NULL,
    purpose_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    retention_anchor_at TIMESTAMPTZ,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    hold_status TEXT NOT NULL,
    last_review_at TIMESTAMPTZ
);
~~~

### 17.1. Inventorying States and Policies

~~~sql
SELECT
    asset_id,
    purpose_id,
    lifecycle_state,
    policy_ref,
    policy_version,
    COUNT(*) AS unit_count
FROM data_retention_state
GROUP BY
    asset_id, purpose_id, lifecycle_state,
    policy_ref, policy_version
ORDER BY asset_id, purpose_id, lifecycle_state;
~~~

This query only summarizes metadata. It does not indicate whether records are due for deletion without evaluating `expiry_condition_ref`, obligations, and lifecycle state.

### 17.2. Checking Records Missing Anchors

~~~sql
SELECT
    asset_id,
    purpose_id,
    policy_ref,
    COUNT(*) AS missing_anchor_count
FROM data_retention_state
WHERE retention_anchor_at IS NULL
GROUP BY asset_id, purpose_id, policy_ref;
~~~

Never turn `NULL` into the current date or record creation date. If an anchor is undetermined, route to review and apply temporary protection.

### 17.3. A Dangerous Query

~~~sql
-- DO NOT RUN: anti-pattern example.
DELETE FROM appointments
WHERE created_at < now() - interval '365 days';
~~~

Problems:

- Some records still have active purposes or separate retention obligations.
- `created_at` may not be the retention anchor.
- Some fields need earlier deletion while the record itself must remain.
- Processor permissions or legal holds may have changed.
- Deleting from the main table does not handle object storage, indexes, vendors, queues, or backups.

### 17.4. Safer Candidate Generation

Depending on the system, an `approved_disposal_candidates` table can be produced by a verified policy evaluator containing **ID/version, action type, policy version, hold status, scope, and evaluation timestamp**. Re-verify current conditions before executing each batch.

Do not store full user payloads in the candidate manifest. An entry in a manifest is also not an approved deletion order; permissions, exceptions, and versions still must be rechecked at execution time.

## 18. Flow from Purpose to Verified Deletion

~~~mermaid
flowchart TD
    A["Inventory: asset/field/record/copies"] --> B["Purpose + retention policy registry"]
    B --> C["Time anchor + current lifecycle"]
    C --> D["Evaluate obligations, holds, approved uses"]
    D --> E{"Sufficient evidence?"}
    E -- "No" --> F["PENDING_REVIEW + restricted access"]
    F --> B
    E -- "Yes" --> G{"Valid retention condition remains?"}
    G -- "Yes" --> H["KEEP in scope / REDUCE / RETAIN_RESTRICTED"]
    G -- "No" --> I["PROPOSE_DISPOSAL"]
    H --> J["Set next review/expiry milestone"]
    I --> K["Approval + dry run + dependency check"]
    K --> L["Version/hold recheck"]
    L --> M{"Safe to execute?"}
    M -- "No" --> F
    M -- "Yes" --> N["Checkpointed batch deletion/reduction"]
    N --> O["Propagate to cache, index, export, vendor"]
    O --> P["Backup lifecycle + restore safeguards"]
    P --> Q["Verify each target + evidence"]
    Q --> R{"All scoped targets complete?"}
    R -- "No" --> S["PARTIAL + retry/escalate"]
    R -- "Yes" --> T["COMPLETE + metadata audit"]
~~~

### 18.1. Execution States to Distinguish

| State | Meaning |
|---|---|
| `CANDIDATE` | Proposal only, not yet eligible to delete |
| `PENDING_APPROVAL` | Awaiting authorized role |
| `APPROVED` | Scope approved; still requires pre-execution checks |
| `RUNNING` | Processing in batches |
| `PARTIAL` | Some targets succeeded, others failed/unverified |
| `BLOCKED_BY_HOLD` | Active preservation exception applies |
| `PENDING_VENDOR_CONFIRMATION` | External party has not provided sufficient evidence |
| `VERIFIED` | Target scope verified |
| `CLOSED_WITH_DOCUMENTED_LIMITATIONS` | Closed per process with explicit exceptions/limits, without pretending everywhere was deleted |

Never change `PARTIAL` to `COMPLETE` merely because the job timed out or the primary store returned OK.

## 19. Legal Holds and Independent Preservation Obligations

A valid evidence preservation demand may alter end-of-lifecycle timing. However, holds **must not become an excuse to keep all data indefinitely or reopen all purposes**.

Information to govern:

- Hold ID, owner, and asset/record/field scope.
- Verified rationale and authority.
- Start timestamp and termination conditions.
- Operations permitted during retention.
- Authorized users, storage location, and safeguards.
- Review milestone and release confirmer.
- Impact on copies and backups.
- How normal retention resumes once the hold ends.

### 19.1. Hold Does Not Mean Broader Use of Copies

If data must be kept for a dispute, marketing teams do not thereby gain permission to re-query all emails. Move retained records to a **retention-only zone** with narrow permissions and exclusion from new ETL pipelines.

### 19.2. Do Not Delete Data Without Verifying Obligations

When a record appears past its business purpose, check active obligations/exceptions before executing. Conversely, when retention policy is ambiguous, do not set `hold_forever=true`. The proper state is **review with an owner, restricted access, and a clear resolution deadline**.

## 20. When Policies Change or New Purposes Emerge

A common change: a report previously used customer details and now needs only monthly counts; or a team proposes keeping data for AI training.

### 20.1. When Previous Needs Narrow

1. Stop creating unnecessary new copies.
2. Assess legacy data across warehouses, caches, reports, and exports.
3. Build a minimal replacement dataset if needed.
4. Check permissions, provenance, and retention of source and derived data.
5. Handle fields/copies whose need has ended per active conditions.
6. Update policies, tests, data maps, and recipients.

### 20.2. When a New Purpose Arises

Never conclude that because data still sits in an archive it may be used for a new purpose. You must:

- Define the specific purpose, conditions, and processing authority.
- Prove the minimum data actually needed, evaluating synthetic/aggregate options first.
- Determine classification, recipients, processing regions, and risks.
- Create a newly approved policy/retention rule.
- Verify purposes and conditions on historical data rather than reusing blindly.
- Design the lifecycle and revocation/deletion workflow for derived outputs.

### 20.3. Versioning and Effective Timing

A new retention policy may:

- Apply to records created after the effective timestamp.
- Apply to eligible legacy records following an approved migration.
- Replace rules within a specific scope per verified obligations.
- Not yet take effect for records currently in review/hold.

Store **decision evidence and policy version** to explain why a record was kept or deleted at a given time. Never silently apply a new version to historical data without assessing impact.

## 21. End-to-End Scenario: Multi-Purpose Booking Platform

**Hypothetical context:** The platform uses a Spring Boot API, PostgreSQL, Redis, broker, object storage, logs/traces, BI warehouse, search index, notification vendor, backups, and staging. Assets include:

- `appointments`: booking ID, tenant, service, time, status, contact email, notes.
- `notification_jobs`: schedule, contact channel, delivery result, retries.
- `support_tickets`: issue description, attachments, case state.
- `application_logs` and `security_audit`.
- `monthly_booking_aggregate`.
- `report_exports`, `search_chunks`, and `backups`.

After a review, the team discovers: emails remain in the reminder queue long after appointments end; BI reports retain identifiable details; old tickets hold PDFs with no owner; export links expired while the vendor still keeps copies; old backups still contain pre-deletion data.

### 21.1. Separating Purposes

| Asset / field | Purpose | Evaluation direction |
|---|---|---|
| Email in notification worker | Send requested reminder | Once workflow/retries finish, delete working copy if no other retention condition applies |
| Delivery status metadata | Delivery diagnostics/traceability | Needs separate retention and access; does not necessarily need email |
| Ticket attachment | Resolve case | Check closed status, content, obligations, classification, and permissions |
| Monthly count | Trend reporting | Can retain approved aggregate results |
| BI CSV containing email | Count bookings | Email field is likely redundant; minimize and clean copies |
| Application logs | Error diagnostics | Stop logging raw payloads; assess old backlog and retention limits |
| Security audit | Traceability | Separate policy, integrity protection |
| Vendor export | Purpose under DSA | Define deletion/return conditions and recipient copies |
| Backup snapshot | Recovery | Separate lifecycle and reapply deletions on restore |

### 21.2. Decisions to Avoid

**Mistake 1:** Setting retention by `appointments` age and deleting entire records, ignoring active tickets or obligations.

**Mistake 2:** Keeping **all emails, notes, and attachments** for the same period and allowing analytics to keep reading them just because a transaction field must be retained.

**Mistake 3:** Keeping emails in `notification_jobs` and the DLQ with no TTL/conditions when email is only needed for notification.

**Mistake 4:** Allowing the vendor to continue holding CSVs with unused emails because BI is already aggregated.

**Mistake 5:** Declaring deletion complete when the primary DB is clean while search, backups, or vendors remain unverified.

### 21.3. Redesign

1. Attach `purpose_id`, owner, data category, and policy ref to every key asset and data segment.
2. Define business time anchors (completion, closure, event time, reporting period).
3. Distinguish **active-use data** from **retention-only data**.
4. Use projections or auxiliary tables to avoid keeping contact values with full transaction data.
5. Generate aggregated BI data and evaluate disposal for unneeded detailed records.
6. Restrict consumers and recipients; do not forward full objects everywhere.
7. Use a lifecycle coordinator with hold checks, versioning, and idempotent jobs.
8. Verify caches, queues, logs, indexes, vendors, staging, and backup/restore.
9. Store evidence metadata along with statuses for unhandled items.
10. Re-review whenever purposes, vendors, data types, or obligations change.

## 22. Retention Engine and Deletion Orchestration: Technical Responsibilities

A **retention engine** can evaluate rules and select candidates; a **deletion coordinator** can orchestrate processing across stores. Two separate products are not mandatory, but **decision-making** should be separated from **irreversible actions**.

### 22.1. Designing Boundaries

| Component | Responsibility |
|---|---|
| **Data inventory/catalog** | Assets, fields, owners, classification |
| **Purpose registry** | Approved processing purposes and scopes |
| **Retention policy registry** | Rules, anchors, conditions, versions, approvals |
| **Hold/exception registry** | Active preservation exceptions and scopes |
| **Lineage registry** | Originals, derivatives, recipients |
| **Policy evaluator** | Proposes KEEP/RESTRICT/REDUCE/DELETE/REVIEW |
| **Approval workflow** | Authorized roles confirming decisions |
| **Execution coordinator** | Batches, checkpoints, retries, idempotency |
| **Verification service** | Reconciles results per target, backups/restores |
| **Audit/metrics** | Decision metadata, outcomes, and backlog |

Never let a retention registry lookup failure default blindly to `DELETE_ALL` or `KEEP_FOREVER`.

### 22.2. Controlled Execution

- Dry-run counts candidates and calculates impact.
- Check dependencies and current authoritative source data.
- Enforce least privilege on the executor.
- Recheck active purposes and holds at batch boundaries.
- Delete/minimize transactionally within each system where feasible.
- Use checkpoints and idempotency so retries do not cause unintended side effects.
- Maintain `PARTIAL` state if downstream fails.
- Prevent stale events or restores from resurrecting data.
- Alert on backlogs instead of silently skipping.
- Never write deleted raw data into logs, tickets, or evidence files.

### 22.3. Limited Rollback Capability

Physical deletion may not be rollback-able in the sense of restoring exact prior state, and restoring from backups could violate the deletion decision itself. Plans must prioritize **dry-runs, condition checks, versioning, approvals, and phased rollouts**, while defining incident recovery without automatically recreating validly deleted data.

## 23. Testing Retention by Purpose

Test **rule logic, permission states, data copies, and end-to-end deletion**, not just date arithmetic.

| Test | Scenario | Expected outcome |
|---|---|---|
| **Missing purpose** | Record has no verified purpose | REVIEW/RESTRICT; do not auto-delete or open access |
| **Active purpose** | Notification workflow still within approved conditions | Retain proper working data and necessary scope |
| **Purpose ended** | Notification completed and retry conditions exhausted | Stop sending; evaluate deleting working contact |
| **Two purposes on one record** | Support ended, reconciliation still has retention condition | Delete/reduce support-only fields, retain needed part narrowly |
| **Retain-only** | Data has retention obligation without operational purpose | Block new analytics/marketing; store in appropriate zone |
| **Unknown anchor** | `closed_at` missing | Do not arbitrarily substitute `created_at` or `now()` |
| **Ticket reopen** | Ticket legitimately reopened | Re-evaluate anchor/version per policy |
| **Late event** | Completion event arrives after candidate job | Do not delete under stale decision |
| **Timezone** | Two timestamps at same instant with different offsets | No expiry drift from string comparison |
| **Calendar month** | Retention measured in calendar months | Apply approved timezone and calendar rules |
| **Policy version change** | Pending job under old rule | Do not continue deletion when active conditions unexpectedly changed |
| **New legal hold** | Hold takes effect after dry-run | Recheck and block held record |
| **Hold release** | Exception terminates | Return to policy evaluation; do not keep indefinitely |
| **Unknown classification** | Dataset lacks trusted label | Restrict processing/sharing and route to review |
| **Field reduction** | Keep status while email is no longer needed | Record has fields reduced and copies handled |
| **Log purpose** | Application log contains sensitive fields | Stop emitting new ones; review retention/existing copies |
| **Audit purpose** | Audit retention differs from app logs | Not deleted by diagnostic log TTL |
| **Queue/DLQ** | Worker fails, message sits in DLQ | Has lifecycle and no out-of-scope raw payload use |
| **Cache** | Key without TTL or unexpected sliding TTL | Detected and handled per purpose |
| **BI aggregate** | Report only needs `monthly_count` | Stop keeping unneeded customer list |
| **Small groups** | Aggregate for a single-person group | Do not treat as PUBLIC; evaluate inference |
| **Export recipient** | DSA expires while vendor copy persists | Track delete/return and evidence; do not just revoke link |
| **Object versions** | Current object deleted while prior versions remain | Do not report full deletion |
| **Backup restore** | Old snapshot contains deleted records | Apply deletions/ACLs before serving |
| **AI index** | Document expires while chunks persist | Retrieval excludes expired-permission data; process index/cache |
| **Training output** | Source deleted after training | Do not claim model influence is removed without evidence |
| **Concurrent update** | Record modified during purge batch | Recheck version/state; prevent erroneous delete |
| **Partial deletion** | DB succeeds, search fails | PARTIAL, with retry/reconciliation |
| **Vendor no-response** | Unconfirmed copy handling | Keep open issue; do not mark VERIFIED |
| **Non-production** | Staging has old production copy | Review and handle per policy |
| **Metric/log canary** | Failed deletion job contains synthetic sensitive canary | No raw payload written to telemetry |
| **Out-of-purpose export** | Analytics requests email from retention-only store | Blocked by purpose/operation/recipient controls |
| **Access revocation** | Purpose ends while service account retains access | Cannot continue out-of-scope reads/writes |
| **Ownerless record** | No one confirms action | `PENDING_REVIEW` assigned to responsible escalation owner |
| **Idempotency** | Deletion job reruns | No unintended errors or data resurrection |
| **Verification evidence** | Auditor inspects job results | Metadata, counts, scope, and exceptions only; no raw payloads |

### 23.1. Testing at Real Ingestion and Storage Points

A unit test `isExpired(record)` may pass while a broker holds old messages or an index still serves results. Check:

- Primary DB and views/projections.
- Caches, queues, retries, and DLQs.
- Application logs, audit logs, and collectors.
- Warehouses, BI exports, object storage versions.
- Vendors/recipients as far as verifiable.
- Search, OCR, vector indexes, and RAG retrieval.
- Staging/test and CI artifacts.
- Backup lifecycles and restore isolation.
- Permissions and purposes after transitioning to `RETENTION_ONLY`.

Use **synthetic data and canaries**; never use real tokens or real customer records to test edge failures.

## 24. Metrics for Monitoring Retention Alignment

| KPI | Meaning |
|---|---|
| % of assets with purpose, owner, and retention policy ref | Governance coverage |
| % of rules with verified time anchor and expiry condition | Policy quality |
| % of fields/records with multi-purpose mapping | Ability to avoid over-retention |
| Count of assets retained past ended purpose without processing | Storage minimization backlog |
| Access count to `RETENTION_ONLY` data outside allowed scope | Purpose limitation effectiveness |
| Count of records missing owner/anchor/label | Risk of unsubstantiated decisions |
| Count of holds/exceptions lacking review dates | Risk of indefinite storage |
| % of deletion batches with version recheck and evidence | Execution quality |
| % of copies with identified lineage and retention | Downstream visibility |
| % of vendor deletion requests confirmed | Recipient assurance |
| Count of purge/partial job failures and time to remediate | Lifecycle completion capability |
| Count of deleted records reappearing after restore | Backup safeguard quality |
| % of SDKs/logs/analytics free of excess data | Practical minimization |
| % of releases with regression tests for rule changes | Preventing policy drift |
| Count of AI/RAG assets lacking deletion propagation | Derived-data risk |

**Do not measure effectiveness solely by TB deleted.** Mistakenly deleting records under a retention obligation creates severe risk; conversely, stripping a sensitive field from a pipeline can dramatically cut risk even if it saves little disk space.

### 24.1. Metrics Must Accompany Evidence Statuses

Distinguish:

- `VERIFIED`: substantiated by appropriate evidence.
- `PARTIAL`: partially handled.
- `UNKNOWN`: insufficient ability to verify.
- `EXEMPT_WITH_REASON`: justified and reviewed exception.
- `OVERDUE`: past policy deadline without processing.

Never report 100% compliance by dropping unknown copies from the denominator without documenting scope.

## 25. Roles and Change Governance

| Role | Responsibilities |
|---|---|
| **Data owner** | Defines purposes, truly necessary data, termination points, and business decisions |
| **Business/process owner** | Verifies workflows, terminal states, reopenings, and dependencies |
| **Privacy/legal/compliance** | Determines retention/deletion obligations, processing conditions, and valid exceptions |
| **Security owner** | Assesses classification, permissions, labels, copy risks, and safeguards during retention |
| **Data steward/catalog owner** | Maintains field–purpose mappings, lineage, policy metadata, and data quality |
| **Engineering/storage owner** | Designs storage schemas, TTLs, purges, idempotency, backup/restore, and tests |
| **Platform/SRE** | Operates jobs, metrics, retries, DLQs, alerts, and recovery drills |
| **Vendor/contract owner** | Data sharing terms, subprocessors, return/delete confirmations |
| **Authorized risk owner** | Approves exceptions and residual risks within delegated scope |

### 25.1. Triggers Requiring Re-Evaluation

- Adding a purpose or changing purpose definitions.
- Adding sensitive fields, attachments, or data sources.
- Adding vendors, subprocessors, regions, or AI models.
- Changing business states that shift time anchors.
- Changing retention policies, legal holds, or obligations.
- Moving jobs from synchronous APIs to events/CDC.
- Creating new warehouses, data lakes, vector indexes, or exports.
- Changing backup, object versioning, or restore mechanisms.
- Opening read access from a `retention-only` store.
- Detecting overdue copies, excess logs, or post-deletion data reappearance.

Every change should undergo an **impact assessment, owner assignment, policy versioning, evidence capture, and regression testing** before expanding against live data.

## 26. Common Mistakes

1. **Applying a single TTL across all fields and records** without accounting for distinct purposes.
2. **Using the longest purpose duration to keep the entire table** and letting all purposes continue using it.
3. **Assuming retained data may automatically be used for analytics/marketing.**
4. **Assuming SECRET must stay longest or PUBLIC can stay forever.**
5. **Omitting time anchors** and defaulting to `created_at`.
6. **Resetting retention whenever a job reads a record**, causing indefinite persistence.
7. **Failing to handle reopened tickets and late-arriving events.**
8. **Treating cold storage migration as deletion or minimization.**
9. **Masking only in dashboards** while raw data and copies remain.
10. **Removing email from the main table while continuing to emit it to logs/queues.**
11. **Giving audit logs and application logs the same retention** because they share a storage platform.
12. **Failing to track field–purpose mappings**, tracking only tables/assets.
13. **Neglecting retention at vendors and subprocessors.**
14. **Treating signed URL expiration as proof that downloaded copies were deleted.**
15. **Assuming an object delete marker eliminated all versions.**
16. **Ignoring backup restores**, re-exposing deleted data/permissions.
17. **Deleting the source while forgetting OCR, chunks, embeddings, or output caches.**
18. **Claiming a model unlearned data solely because the source file was deleted.**
19. **Using "just in case of disputes" to create indefinite holds.**
20. **Deleting without verifying obligations or owners**, risking evidence loss.
21. **Missing scope restrictions on `RETENTION_ONLY`**, allowing legacy ETL to keep reading.
22. **Failing to recheck holds/policies before batches**, relying on stale dry-runs.
23. **Reporting COMPLETE when downstream deletion jobs failed.**
24. **Failing to separate human actor permissions from service account permissions.**
25. **Logging full deleted payloads in audits to prove deletion.**
26. **Defaulting missing retention rules to unreviewed indefinite retention.**
27. **Defaulting missing retention rules to immediate deletion**, ignoring active obligations.
28. **Failing to specify rule versions and applicability to historical data.**
29. **Using aggregated statistics without evaluating small groups or inference risks.**
30. **Measuring bytes deleted instead of alignment with approved purposes.**

## 27. Practical Exercise: Building Purpose-Based Retention for a Booking System

**Context:** A platform includes a Spring Boot API, PostgreSQL, Redis, message broker, logs/traces, audits, object storage, BI, notification vendor, search/RAG, and backups. It manages:

~~~text
appointments(
  appointment_id,
  tenant_id,
  appointment_time,
  status,
  contact_email,
  notes,
  payment_reference,
  completed_at
)

notification_jobs(
  job_id,
  appointment_ref,
  contact_reference,
  delivery_status,
  retry_state,
  completed_at
)

support_tickets(
  ticket_id,
  appointment_ref,
  assigned_team,
  free_text_description,
  attachment_ref,
  closed_at,
  reopened_at
)
~~~

Observed issues:

- Emails in notification workers persist after reminders finish.
- Old tickets hold PDFs with no assigned retention owner.
- Some appointments have disputed transactions.
- BI reports only need monthly appointment counts yet keep CSV files containing emails.
- Audits share the same TTL as application logs.
- The vendor holds an export with an unclear deletion deadline.
- Search indexes and RAG chunks retain data slated for deletion.
- Old backups could restore revoked access permissions.

### Task 1 — Purpose Inventory

Define purposes for booking, reminders, support, reconciliation, analytics, diagnostics, and auditing. Document owners, expected outcomes, and permitted operations.

### Task 2 — Retention Matrix

Build a matrix covering **purpose–field–record–anchor–expiry condition–action–recipient–policy ref**. Explain why a single TTL cannot apply across `appointments`, `notification_jobs`, and `support_tickets`.

### Task 3 — Multi-Purpose Resolution

For an `appointment` record where reminders ended, support remains open, and reconciliation obligations still apply, specify which data can be minimized/deleted, which must be retained, and which purpose's permissions must be revoked. Do not use `MAX(expiry)` for the whole payload.

### Task 4 — Time Anchors

Define anchors for tickets, application logs, audits, temporary exports, BI aggregates, backups, and notification queues. Explain handling for ticket reopens, late events, timezones, and clock skew.

### Task 5 — Policy YAML

Draft YAML containing `policy_id`, `purpose_id`, `field_scope`, `record_scope`, `time_anchor`, `expiry_condition_ref`, `hold_check`, `on_expiry`, `recipients`, `policy_version`, and `evidence_required`.

### Task 6 — Exploratory SQL

Write queries counting records by purpose and lifecycle state, and detecting missing anchors. Explain why `DELETE` must never run solely on `created_at` without evaluating purposes/holds.

### Task 7 — Deletion Workflow

Diagram the flow: inventory → policy evaluator → approval → dry-run → recheck → batch → downstream → verify. Design `PARTIAL` states, retries, checkpoints, and metadata evidence.

### Task 8 — Vendors and Copies

Propose a data map covering DB, cache, broker/DLQ, logs, vendor, object versions, staging, BI, search, RAG, and backups. Define return/delete request mechanisms, access restrictions, and per-target confirmation.

### Task 9 — AI/RAG and Backups

Describe how to preserve source lineage, classification, expiry, and ACLs for chunks. Design a test ensuring expired-permission documents are never retrieved **before entering a prompt**. Explain how to prevent data resurrection after restore.

### Task 10 — Retention Exceptions

Simulate an active hold on a disputed subset of records. Specify scope, owner, verified basis, approver, read permissions, and review conditions. Explain why a hold does not reopen analytics purposes.

### Task 11 — Testing

Design at least **15 tests** covering missing anchors, ended purposes, multi-purpose records, unknown classifications, new legal holds, policy version changes, unconfirmed vendors, DLQs, object versions, AI indexes, restores, partial purges, and unauthorized reads from retention-only stores.

### Task 12 — KPIs and Governance

Propose KPIs for policy coverage, field–purpose mappings, overdue copies, retention-only access violations, overdue hold reviews, purge backlogs, vendor confirmations, and deletion verification. Assign responsibilities across data owners, privacy/legal, security, engineering, platform, and vendor managers.

### Guided Solution Hints

- Separate **permitted to retain** from **permitted to process for a current purpose**.
- Never pick arbitrary time anchors; bind them to business lifecycles.
- Retain only fields genuinely needed for active purposes/obligations.
- Fields lacking policies or with unverified obligations require **review and protection**, not immediate deletion or indefinite retention.
- Deletion must cover primaries, caches, logs, indexes, exports, vendors, and backup/restore according to actual capabilities and obligations.
- A DSA or retention YAML only has value when translated into permissions, lifecycle jobs, tests, and evidence.

## 28. Acceptance Checklist for Retention by Purpose

- [ ] Every in-scope data group has a clear owner and purpose.
- [ ] Purposes have defined states, usage permissions, and termination conditions.
- [ ] Retention policies are versioned with field/record/asset scopes and reliable time anchors.
- [ ] Each asset type has an approved expiry condition rather than an arbitrary TTL.
- [ ] Multi-purpose records are handled without over-retaining unnecessary fields.
- [ ] `RETENTION_ONLY` data is blocked from use by ended purposes.
- [ ] Obligations or holds have scope, basis, authority, and review schedules.
- [ ] Classification is used for protection, not as a duration formula.
- [ ] Data maps trace through logs, queues/DLQs, caches, exports, vendors, tests, indexes, and backups.
- [ ] Derived copies track source IDs, purposes, labels, retention, and appropriate permissions.
- [ ] New uses/recipients are never granted simply because data remains in an archive.
- [ ] Policy evaluation is separated from execution; no deletion occurs without evidence.
- [ ] Approvals, dry-runs, hold/version rechecks, and checkpointed batching are enforced.
- [ ] Downstream job failures report `PARTIAL` with retries and reconciliation.
- [ ] Deletion logs/audits store only appropriate metadata without duplicating sensitive payloads.
- [ ] Vendors have retention/return/deletion workflows and evidence tracking.
- [ ] Backups have lifecycles, access controls, and mechanisms to reapply deletions on restore.
- [ ] Unverified copies are explicitly recorded rather than counted as complete.
- [ ] Changes to purposes, schemas, vendors, time anchors, or retention rules trigger reviews.
- [ ] Negative/end-to-end tests verify actual storage and ingestion points.
- [ ] Metrics reflect true scope, obligations, and remaining items, not solely bytes deleted.

**Remember:** *Retention by purpose* connects **continued data storage** to **active valid purposes, genuinely needed data scopes, lifecycle milestones, obligations, and verified exceptions**. Never apply a single TTL across all tables or use the longest purpose duration to retain and keep using an entire payload. When a purpose ends, **stop out-of-scope processing, minimize or delete what is no longer needed**, protect what must be kept, and verify copies across logs, caches, exports, vendors, AI indexes, and backups. Rules only matter when implemented, versioned, monitored, and reconciled in practice.
