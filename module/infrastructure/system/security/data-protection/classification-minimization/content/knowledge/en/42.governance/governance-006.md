# Records manager role: The role of records governance in data classification and minimization

A multi-tenant booking system stores customer information, transaction confirmations, support requests, logs, exports, message events, and backups. Engineering wants to delete transaction records after a period to lower risk; customer support wants to retain history for lookups; security wants to keep a minimal audit set; legal notifies teams that certain dispute-related records must be preserved; BI wants to reuse older data for reporting; and vendors hold their own copies. Who determines **when the retention clock starts**, **the legal basis for keeping records**, **which records require preservation**, **when destruction is permitted**, **what evidence must be saved**, and **who coordinates across copies**?

That forms a core part of the **Records Manager** role—the individual or function that designs and maintains **policies, retention schedules, record structures, preservation/destruction criteria, accountabilities, evidence, and retrievability** aligned with business, statutory, contractual, and risk requirements defined by authorized parties. A Records Manager is not a database administrator and does not automatically hold permission to read all personal data.

This lesson belongs to the **Governance** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: designing data classification and minimization policies from inventory and sensitivity labels through purpose definition, sharing limits, masking, collection minimization, retention, deletion, and safeguarding logs, copies, and test data. **Records manager role** addresses this directly: defining powers, boundaries, RACI, decision workflows, execution coordination, proof requirements, and hands-on exercises across diverse record types and storage systems.

> **Scope note:** The Records Manager title and final decision authority vary across organizations, industries, and jurisdictions. All roles, durations, thresholds, catalogs, and APIs in this lesson are **illustrative models**, not legal advice or ready-made statutory retention schedules. Statutory mandates, holds, preservation orders, and destruction approvals must be confirmed by qualified internal authorities; never delete production data to test workflows.

### Learning Outcomes

After this lesson, learners can:

- Explain a **record** as evidence of an activity carrying content, context, and structure; distinguish a record from a database row, operational copy, working draft, personal data, and audit logs.
- Design a versioned and owned **Records Management Policy, File Plan, Records Classification Scheme, Retention and Disposition Schedule, and Record Series Inventory**.
- Partition responsibilities across **Records Manager, Data Owner, Privacy/DPO, Legal, Security, DBA/Platform, Service Owner, Archivist, Auditor, and Vendor Owner**.
- Determine **business event T0, preservation basis, retention rules, legal holds, restrictions on use, approved disposition, and evidence requirements**.
- Coordinate across **paper/digital records, DBs, queues, search/RAG, logs/APM, export files, object versions, backups, vendors, and test data** respecting each system's technical limits.
- Design **RACI, segregation of duties, dual approvals, hold override guards, record declaration, disposition reviews, custody transfers, and incident escalation**.
- Write and interpret **YAML governance contracts, JSON decisions/evidence, SQL metadata tables, Java/Spring Boot policy integrations, pseudocode, and Mermaid diagrams**.
- Build **KPIs, 100 test scenarios, runbooks, a multi-tenant case study, exercises, and checklists** without creating leaks through the records governance system itself.

## 1. What Is a “Record” and Why Does It Need Governance?

In records management, a **record** is typically information created, received, and maintained as evidence and an information asset of an activity or obligation. It needs **content + context + structure** to remain understandable, trustworthy, and usable for its intended purpose. A record may take the form of a paper document, electronic file, structured system record set, transaction message, signed contract, decision ticket, or audit event.

### 1.1. A Record Differs from a Database Row

A booking table row may be one component of a transaction record; complete evidence might include the booking confirmation, timestamp, status, approvals, contract terms, and revisions. Conversely, a transient cache key may be merely an operational copy rather than an authoritative record of its own—yet it remains **data requiring lifecycle governance** if it holds sensitive values.

### 1.2. A Record Does Not Mean “Keep Every Byte”

Not every event trace, debug screenshot, or intermediate ETL Parquet file warrants business-record retention. **Records management** principles forbid “keeping everything just in case”. Teams must define which record groups possess evidential value, their preservation purpose, and approved schedules; data lacking retention basis or active purpose must be restricted or disposed per policy.

### 1.3. Records Can Contain PII, Secrets, or Trade Secrets

A long retention period never turns a record public. Classification, access policies, and minimization remain active throughout preservation. A record kept for dispute resolution may shift to **`RETENTION_ONLY`** and be barred from marketing or AI training.

### 1.4. Record Qualities Requiring Protection

| Property | Question | Example control |
|---|---|---|
| Authenticity | Can origin and authority be verified? | Trusted actor/source metadata |
| Reliability | Does it faithfully represent the event? | Business event controls |
| Integrity | Has it suffered unauthorized alteration? | Versioning, approvals, checksums |
| Usability | Can authorized users locate, read, and retrieve it? | File plan, metadata, format preservation |
| Confidentiality | Who may view and use it? | Labels, RBAC/ABAC, encryption |
| Retention integrity | Is it preserved on schedule and disposed cleanly? | Triggers, schedules, holds, disposition proof |

The Records Manager helps specify these requirements, while technical teams and authorized governance bodies enforce them across platforms.

## 2. The Records Manager Charter

A **role charter** specifies objectives, scope, authority, limitations, deliverables, escalation paths, and independent verification.

### 2.1. Objectives

Ensure records:
1. Are accurately **identified and declared** by category.
2. Carry complete **metadata, owners, and classifications** per policy.
3. Remain **intact and access-controlled** for their required duration.
4. Are never retained or reused outside approved purposes and clocks.
5. Undergo **transfer, hold preservation, review, and disposition** under proper authority.
6. Retain sufficient **inspection, destruction, and exception evidence** for accountability.
7. Never spawn unnecessary sensitive copies via the governance process itself.

### 2.2. Typical Records Manager Duties

- Maintain the **records taxonomy / record series / file plan**.
- Coordinate the **records inventory**, source systems, and custodians.
- Lead creation and periodic review of **retention schedules** with business, legal, privacy, and security.
- Specify **triggers, hold workflows, disposition reviews, and evidence standards**—without inventing laws.
- Guide **record declaration, metadata, versioning, preservation, retrieval, and approved access**.
- Manage or coordinate **disposition review queues, exceptions, legal hold integration, and custody transfers**.
- Train staff and custodians, audit completeness, and uncover shadow archives.
- Partner with auditors and report **evidence-scoped compliance**, avoiding painting unverified copies green.

### 2.3. What This Role Does Not Hold Automatically

- Does not default to **SQL superuser `SELECT` across all DBs or raw PII access**.
- Does not self-approve legal holds, lawful bases, or disclosure duties on behalf of Legal.
- Does not unilaterally force identical retention periods across every asset type.
- Does not replace Data Owners in defining business purpose, scope, or business access.
- Does not replace Security in designing IAM, encryption, or technical incident containment.
- Does not directly execute destructive SQL/S3 purges outside approved change control.
- Must never bypass an active preservation hold merely because a dashboard flags an overdue item.

### 2.4. Authority to Block Non-Compliant Disposal Workflows

If a purge job requests destroying records while missing an **approved schedule, live hold check, source version, custodian/owner, or verification plan**, the Records Manager has authority to trigger **`REVIEW`/`BLOCK`** under the charter. Actual technical blocking of destructive actions may sit at a policy gate or separate change approver rather than relying on urgent emails or goodwill.

## 3. Distinguishing Records Manager from Easily Confused Roles

| Role | Focus | Powers and bounds |
|---|---|---|
| Records Manager | Records lifecycle, retention/disposition workflows, evidence | Governance, coordination, chartered approvals |
| Business/Data Owner | Business value/purpose, operational use, access scope | Owns purpose and business classifications |
| Data Steward | Metadata standards, quality, lineage/custodians | Supports inventory and classification |
| Privacy Officer/DPO | Privacy obligations, subject rights, processing purposes | Privacy oversight; never replaces all records rules |
| Legal / Legal Hold Authority | Statutory retention, disputes, hold issuance/release | Decides preservation and litigation holds |
| Security | Confidentiality, threat response, IAM/DLP | Designs controls, handles security incidents |
| DBA | Database schemas, retention jobs, backup/restore | Executes technical tasks per approved workflow |
| Platform/Cloud Owner | Queues, object versions, archives, IAM, DR | Runs copy lifecycle and restore workflows |
| Application Owner | DTOs, source events, declaration hooks | Integrates policy into applications |
| Archivist | Long-term historical/cultural preservation and discovery | Manages permanent archival custody transfers |
| Internal Auditor | Assesses governance design and control effectiveness | Independent; never approves controls it audits |
| Vendor Owner / Procurement | Processors, subprocessors, contractual controls | Embeds retention, return/delete, and attestations |
| Data Subject Support | Intakes individual privacy requests | Routes into privacy/legal/records workflows |

### 3.1. Shared Hats in Small Organizations

Small teams may combine roles, yet **segregation of duties** must remain: requesting a purge, verifying holds, executing deletion, and verifying results must not lack independent checks. Compensate via dual approval, time-bound privileges, and immutable logs.

### 3.2. Data Owner vs. Custodian

The Data Owner decides purpose, sensitivity, and approved business uses; the Custodian manages storage locations and technical execution. The Records Manager establishes lifecycle/retention governance and gathers evidence—never forcing custodians to invent legal schedules.

### 3.3. A Legal Hold Is Not a Boolean Flag Toggled by the Records Manager

Holds require recognized authority, `matterRef`, scope, effective dates, approvers, and formal release workflows. The Records Manager operates the register and dispatches notices, while **legal authority** determines preservation duties.

## 4. Records Governance Model: Policy, Controls, Evidence

~~~mermaid
flowchart TD
    A["Business purpose and legal/contract authority"] --> B["Records policy and schedule"]
    C["Data inventory, classification, lineage"] --> B
    D["Records Manager + Data/Legal/Privacy/Security"] --> B
    B --> E["Record declaration and capture"]
    E --> F["Controlled active use and protection"]
    F --> G["Purpose transition / retention-only"]
    G --> H["Hold and disposal eligibility evaluation"]
    H --> I{"Valid hold/other obligation?"}
    I -- "Yes" --> J["Preserve with use restrictions"]
    J --> H
    I -- "No" --> K["Approved disposition plan"]
    K --> L["Custodian executes per sink"]
    L --> M["Scoped verification and evidence"]
    M --> N{"All known sinks resolved?"}
    N -- "Yes for scope" --> O["Closed for verified scope"]
    N -- "No" --> P["Partial/unknown + owner and escalation"]
    Q["Independent audit / policy change control"] --> B
    Q --> M
~~~

### 4.1. Policy Does Not Equal Execution

A YAML rule specifying 36-month retention does not magically purge Kafka DLQs or shred paper binders. Systems need triggers, owners, permissions, jobs, verification methods, and escalations. The Records Manager ensures **policy translation and control design**, while engineering executes.

### 4.2. Evidence Does Not Need Full Record Payloads

Audits store safe `recordRef`, `seriesRef`, decision version, hold verdict, disposition, sink, timestamp, approver, and verification method. Copying raw customer records into audit logs just to prove erasure only spawns another sensitive copy.

### 4.3. Multi-Tier Policy Stack

- Enterprise Records Management Policy: overarching principles.
- Record Series Taxonomy / File Plan: record classes and business contexts.
- Retention and Disposition Schedule: triggers, durations, authorities, dispositions.
- Classification and Handling Standard: sensitivity tiers and protections.
- Legal Hold / Preservation Procedure: rules and preservation orders.
- Operational Runbooks: DBs, object stores, brokers, physical media, vendors.
- Evidence and Audit Standard: proof tiers and retention of evidence itself.
- Exception / Change Control: non-standard approvals, expiries, and reviews.

## 5. Records Management Policy and Governance Artifacts

### 5.1. Questions a Sound Policy Answers

- **What:** Which records, fields, or record series are governed?
- **Why:** What business, statutory, contractual, or accountability basis applies?
- **Who:** Who are Data Owner, Records Owner, Custodian, Approver, Verifier?
- **Where:** Systems of record, copies, backups, regions, vendors?
- **When:** `T0`, retention duration/cutoff, review cadence, hold transitions?
- **How:** Capture, labeling, protection, preservation, transfer, restriction, disposal?
- **Proof:** Verification methods, audit trails, scope limits?
- **Exceptions:** Legal holds, disputes, archives, `retention-only`, unknowns?

### 5.2. File Plan / Record Series

A **record series** groups records sharing business function and management rules. Illustrative series:
- `BOOKING_CONFIRMATION_RECORD`
- `SUPPORT_CASE_RECORD`
- `BILLING_TRANSACTION_RECORD`
- `SECURITY_ACCESS_AUDIT_RECORD`
- `VENDOR_PROCESSING_AGREEMENT`
- `QA_SYNTHETIC_TEST_EVIDENCE`

One series does not map 1:1 to a single DB table; its records can span PDFs, object stores, rows, events, and copies.

### 5.3. Retention Schedules Are Authoritative Artifacts

Include **`scheduleRef`, version, record series, purpose/basis, T0, period/calendar semantics, event logic, disposition action, hold precedence, locations, owners, approvals, and review dates**. Never guess durations from blog posts or cloud default TTLs.

### 5.4. Never Default to “Retain Forever” Because T0 Is Missing

When trigger or legal basis is unknown, mark **`REVIEW_REQUIRED`**, halt destructive automation and unauthorized use per policy, and assign an owner and deadline to clarify. Never flip `UNKNOWN` arbitrarily to “forever” or “delete immediately”.

### 5.5. Inherit Structure, Never Blindly Inherit Authority

Business processes evolve; copying a legacy record series into a new product or tenant rarely carries identical retention, recipients, or statutory rules. Changes to purpose, schema, jurisdiction, or vendor must trigger Records Manager review.

## 6. Records Inventory: Knowing Which Assets Are Records

### 6.1. Inventory Sources to Inspect

- Authoritative business systems and transactional DBs.
- EDRMS/DMS stores, email, chat, and ticketing systems.
- Kafka/RabbitMQ/SQS events, outboxes, retries, and DLQs.
- Object storage, exports, PDFs, CSV/XLSX/ZIPs, and file shares.
- Read replicas, CDC streams, warehouses/BI, search/RAG/vectors.
- Local/container logs, SIEM/APM, alerts, and incident tickets.
- Backup snapshots, WORM archives, and physical paper boxes.
- SaaS vendors, subprocessors, and cross-region mirrors.
- Dev, staging, QA/CI artifacts, and test snapshots.

### 6.2. Classifying Originals vs. Copies

| Category | Meaning | Records Manager view |
|---|---|---|
| System of record | Stores authoritative live state | Business owner, trusted triggers |
| Official record | Declared and preserved evidence | Series, authenticity/integrity |
| Derived data | BI, views, aggregates, search, RAG | Linkage, purpose, and retention review |
| Operational copy | Caches, retries, temporary exports | Short lifecycle, no uncontrolled reuse |
| Preservation copy | Backups, WORM archives | Recovery, holds, expiries, restore guards |
| External copy | Vendors, partners, user downloads | Sharing contracts and visibility limits |
| Audit/evidence | Logs, holds, disposition ledgers | Minimal separate retention basis |

### 6.3. Do Not Count Clones as Separate Obligations

One booking confirmation across five replicas remains one business record with five physical/logical instances. **Record series count** differs from **copy inventory count**. Never drop a copy from the data map simply because it is not the authoritative master.

### 6.4. Unknown Copies Are Governance Gaps

If vendor log retention is unknown, never mark “deleted” when local rows purge. Record **`UNKNOWN`/`PARTIAL`**, contract follow-up, an owner, and a review deadline. Where external recipients remain unobservable, bound governance claims accordingly.

## 7. Record Declaration: When Data Becomes an Official Record

**Record declaration/capture** fixes a dataset with trusted metadata under policy to serve as reliable evidence across its lifecycle. Simply flipping `isRecord=true` on an app row does not make it governed.

### 7.1. Capture Metadata

| Field | Purpose |
|---|---|
| `recordRef` | Stable scoped reference, zero raw PII |
| `seriesRef`/`version` | Governing schedule policy |
| `sourceSystemRef` | Origin system and custodian |
| `trustedEventRef` | Validated business completion event |
| `sourceVersion` | Content revision at declaration |
| `declaredAt` | Timestamp of declaration |
| `businessEventAt` | Candidate `T0` per rule |
| `classificationRef` | Sensitivity and handling rules |
| `owner`/`custodianRef` | Assigned accountabilities |
| `purposeRef` | Authorized processing purpose |
| `approvedRecipients` | Permitted distribution boundaries |
| `integrityEvidenceRef` | Hash, signature, or version proof |
| `retentionScheduleRef` | Governing schedule and expiry math |
| `holdRefs` | Scoped preservation rulings |
| `lifecycleState` | `ACTIVE`, `RETENTION_ONLY`, etc. |

### 7.2. Records Can Maintain Valid Revisions

Corrections must not silently overwrite history without controls; depending on series type, preserve originals, append-only audit trails, or current snapshots. The Records Manager specifies **integrity and history rules**, while engineering builds versioning and access separation.

### 7.3. T0 Does Not Always Equal `declaredAt`

Contracts may measure retention from **contract termination**, cases from **case closed**, and audits from **event time** per schedule. Using `createdAt` for SQL convenience risks premature purge or illegal over-retention. Confirm business triggers with Data Owners and Legal.

### 7.4. Closing Discovery and Capture Gaps

Customer confirmation emails, PDF invoices, or paper signatures may constitute official records even when the app DB only holds summaries; map authoritative custody cleanly rather than treating UI screenshots as original records.

## 8. Classification and Minimization in Records Governance

### 8.1. Classification Governs Protection, Not Duration Alone

A `SECRET` record does not automatically require longer retention than a `PUBLIC` one; duration stems from purpose, legal basis, and holds. Classification sets **access, handling, encryption, sharing, redaction**, and copy risk controls.

### 8.2. Collaborating on Classification

The Records Manager needs clarity on which categories inhabit each record series: direct identifiers, linkable IDs, financial data, confidential case notes, credentials, or inferred traits. Data Owners, Security, and Privacy validate labels and rules, requesting field-level tagging where selective masking or retention applies.

### 8.3. Minimize at Record Creation

Do not stuff HTTP headers, entire `CustomerDTO` blobs, and debug stack traces into official records when only booking confirmation details, timestamps, and approved fields matter. Long retention for official evidence is never an excuse to archive bloated raw PII.

### 8.4. True Redaction vs. Visual Masking

When sharing contract or evidence copies with lower-privilege viewers, apply **approved redaction** stripping restricted bytes (including PDF text layers, attachments, and metadata) rather than drawing black boxes visually. Preserve unredacted originals separately under strict access if required by policy.

### 8.5. Keep Audit Records Minimal

Audit entries may need actor type, action, `eventRef`, `policyVersion`, and disposition—not customer emails or notes. Stable refs remain potentially linkable and require dedicated access controls and retention.

## 9. Retention Schedules: Grounding Timeframes in Authority

A sound retention schedule contains far more than a **days** column.

### 9.1. Essential Rule Attributes

| Field | Question |
|---|---|
| `recordSeries` | Which record group? |
| `purpose`/`basis` | Why is it retained? |
| `retentionTrigger` | When does `T0` start? |
| `periodRule` | Fixed duration or calendar period? |
| `timezone`/`calendar` | Which timezone governs day/month cutoffs? |
| `expiryCondition` | Inclusive/exclusive math and approved grace rules? |
| `disposition` | Destroy, transfer, archive, reclassify, or restrict? |
| `holdPrecedence` | How do holds/other duties take priority? |
| `systemCopies` | Where do live and derived copies sit? |
| `evidenceMethod` | How is execution proven? |
| `owner`/`approver` | Who decides and executes? |
| `scheduleVersion` | Which policy revision applies? |

### 9.2. Illustrative Duration Example

Suppose a synthetic support case closes at `T0`, and a lab schedule calls for **12 calendar months** from closure in a designated timezone. That does not automatically convert into `12 * 30` days or `365` days; month-end cutoffs, leap days, and DST (where relevant) must be specified. Real deployments require authoritative sign-off on durations.

### 9.3. Retention Triggers Must Come from Trusted Sources

Client-submitted timestamps, automatic `updatedAt` columns, or Kafka ingestion timestamps are unreliable `T0` anchors; the authoritative business system must emit trusted close, termination, or approval events carrying `eventRef` and `sourceVersion`.

### 9.4. Overlapping Obligations on One Record

One record holding booking confirmations and billing lines can sit under multiple rules. Neither pick the shortest window blindly and destroy required financial records early, nor retain marketing profiles indefinitely because tax records need years. Separate **field/purpose-specific retention** or split records where feasible under Legal/Privacy review.

### 9.5. Recalculating Retention on Lifecycle Shifts

Reopened cases, renewed contracts, corrections, withdrawn consent, and issued/lifted holds shift permitted use and retention. Never reset `T0` on every minor edit unless rules mandate it; version and audit every state transition.

## 10. Retention Clocks: Records Manager Validates Rules Rather Than Improvising Dates

“Keep 6 months after case closure” demands answering **which closure event, calendar months vs. fixed hours, timezone, cutoff boundary, and hold checks**.

### 10.1. Two Time Semantics Models

- **Fixed duration:** e.g., `90 * 24` hours from a trusted instant, when authorized.
- **Calendar period:** e.g., 3 calendar months from a business date in a specified `ZoneId`, requiring explicit rules for Jan 31 and leap years.

Illustrative figures are not universal laws. Records Manager, Legal, and Data Owners approve semantics; engineering implements deterministic Java `Clock`/`Instant`/`Period` logic.

### 10.2. Anchor T0 to Authoritative Provenance

~~~text
recordSeries      = SUPPORT_CASE_RECORD
trigger           = VERIFIED_CASE_CLOSED
sourceEventRef    = synthetic-case-close-037
trustedTriggerAt  = 2026-11-30T09:00:00Z
scheduleRef       = SUPPORT_CASE_POLICY_EXAMPLE_V1
timeRule          = CALENDAR_PERIOD_WITH_REVIEWED_ZONE
holdState         = NONE / ACTIVE / UNKNOWN
sourceVersion     = 19
~~~

Each attribute demands provenance: a user-supplied `closeAt` cannot trigger disposal without server verification.

### 10.3. Mandatory Clock Checks

- Prior to expiry: never purge prematurely.
- At exact cutoff: enforce reviewed inclusive/exclusive logic.
- Post-cutoff: restrict ordinary use or queue approved disposal per policy.
- Active hold: preserve safely while blocking unauthorized processing.
- Hold `UNKNOWN`: halt destructive automation and escalate for review.
- Reopen/correction: enforce explicit clock-reset or preservation semantics.
- Restore/replay: prevent deleted or restricted records from resurfacing.

### 10.4. Expiry Differs from Disposal Completion

Suppose expiry hits at `00:00` and the janitor runs at `02:00`. If policy bars marketing use once expired at `00:00`, promotional sends must halt immediately rather than waiting two hours. Track **business use restriction** separately from **disposal job execution**—never mark queued work as deleted.

### 10.5. DB vs. Application Time Discrepancies

PostgreSQL `TIMESTAMPTZ`, Java `Instant`, browser local dates, and vendor retention clocks differ in granularity and zones. Test with deterministic `Clock.fixed(...)` scenarios rather than relying on OS cron timezones as proof.

## 11. Legal Holds, Preservation Orders, and Exceptions

A **legal hold / preservation obligation** requires protecting records within a defined matter and scope. The Records Manager coordinates across Legal, Privacy, and custodians—never lifting holds unilaterally.

### 11.1. Hold Lifecycle

~~~mermaid
sequenceDiagram
    participant L as Legal authority
    participant R as Records Manager
    participant O as Data Owner
    participant P as Platform Custodian
    participant J as Retention Janitor
    participant A as Audit Evidence

    L->>R: Issue scoped preservation decision
    R->>O: Confirm record series and custodians
    R->>P: Route hold notice and protected-sink scope
    P->>J: Install current hold guard/version
    J->>J: Exclude scoped records from destructive disposal
    P->>A: Report safe hold enforcement evidence
    L->>R: Review/lift hold when authorized
    R->>P: Release decision + effective time/version
    P->>J: Re-evaluate all remaining obligations
    J->>A: Scoped disposition or continued preservation
~~~

### 11.2. Minimum Hold Metadata

Capture `HoldRef`, `matterRef`, `authorityRef`, `effectiveAt`, `releaseAt` (when lifted), scope predicate, custodians, record series, approved viewers, confidentiality, status, `sourceVersion`, and `evidenceRef`. Free-text notes must omit unnecessary raw customer data.

### 11.3. Never Let Holds Turn Perpetual by Default

Apply holds narrowly to in-scope matters with review owners and cadences. Out-of-scope records follow standard retention. Once a hold releases, re-evaluate remaining statutory or contractual duties rather than blindly wiping everything immediately.

### 11.4. “Preserve” Differs from “Process Freely”

Records kept for litigation may require locking down access and blocking marketing or model training. Enforce separate purpose/actor gates so `HELD` never invites arbitrary browsing.

### 11.5. Dangerous Concurrency Races

Suppose the janitor `SELECT`s an expired record at `T`, Legal issues a hold at `T+ε`, and the janitor runs `DELETE` at `T+2ε`. Checking holds only prior to the batch read leaks deletions past the guard. Require **atomic mutation-time hold/version guards** with safe retries.

### 11.6. Never Default Hold Status to FALSE on Service Outage

If the hold registry times out, treat status as `UNKNOWN` and block destructive jobs per fail-safe policy. Assign an owner to resolve connectivity rather than silently assuming no hold exists.

## 12. Disposition: Destruction, Transfer, Archival, or Restriction

**Disposition** spans more than `DELETE`. It covers **destruction, archival custody transfer, long-term preservation, processing restriction, vendor return, controlled sanitization**, or scheduled conversions.

### 12.1. Disposition Decision Matrix

| Condition | Candidate decision | Required evidence |
|---|---|---|
| Prior to expiry | `KEEP`/`ACTIVE` or purpose-`RESTRICTED` | `T0`, policy, `sourceVersion` |
| Expired, zero holds/duties | `ELIGIBLE_FOR_REVIEW`/`DISPOSAL` | Current authority and scope |
| Expired, active hold | `PRESERVE`, restrict use | `HoldRef`/version |
| Hold recently lifted | `RE-EVALUATE` | Release order and remaining duties |
| Long-term archival value | `APPROVED_TRANSFER` | Chain of custody and receipts |
| External recipient | `DELETE_OR_RETURN_REQUEST` | Contract and copy scope |
| Immutable backup | `RETENTION_PENDING_WITH_RESTORE_GUARD` | Backup rotation and limits |
| Unknown policy | `BLOCK_DESTRUCTIVE_REVIEW` | Owner and escalation |
| Destroyed at single sink | `VERIFIED_FOR_SCOPE` | Method, verifier, timestamp |

### 12.2. Multi-Step Disposition Coordination

1. Propose eligible batch under approved schedule.
2. Reconcile authoritative state and active holds.
3. Send **review notices** to Data Owner, Legal, and Privacy where required.
4. Record `decisionRef` and authorized approvers.
5. Dispatch scoped custodian workflows per sink.
6. Gather per-sink events, receipts, and proof.
7. Record `VERIFIED_FOR_SCOPE`/`PARTIAL`/`UNKNOWN`—never masking gaps.
8. Run post-disposition reviews and open copy-remediation backlogs.
9. Archive audit records under governance retention rules.

### 12.3. Disposition Authorization Must Be Independent

Never let a developer write rules, self-approve batches, and wipe production using one unchecked service account. Require **four-eyes approval** or reviewed policy-as-code gates paired with least privilege.

### 12.4. Destruction Evidence Needs Zero Destroyed Content

Paper or media certificates record `lotRef`, method, vendor, chain of custody, timestamp, witness/approver, and scope. Never attach raw PII or document scans to tickets to “prove what was destroyed”.

### 12.5. Failed Disposals Must Remain Visible

Vendor timeouts, Object Locks, pending broker compaction, wrong-scope verifiers, or DB version conflicts stay `PENDING`/`FAILED`/`UNKNOWN`—never closing the whole workflow simply because the primary `DELETE` succeeded.

## 13. RACI: Practical Lifecycle Division of Labor

**R** = Responsible (executes), **A** = Accountable (single charter-designated decision owner), **C** = Consulted, **I** = Informed. This table is illustrative; **each decision needs exactly one A**, adapted to organizational bylaws and law.

| Activity | RM | Data Owner | Legal/Privacy | Security | Platform/Custodian | Audit |
|---|---|---|---|---|---|---|
| Record series / file plan | A/R | C | C | C | C | I |
| Business purpose definition | C | A/R | C | C | I | I |
| Classification rule approval | C | A/R | C | R/C | I | I |
| Retention schedule drafting | R | C | A/C | C | C | I |
| Retention schedule final approval | R/C | C | A | C | I | I |
| Legal hold issue / release | R/C | C | A/R | I | I | I |
| System hold enforcement | C | C | A/C | C | R | I |
| Candidate disposal review | R | A/C | C | C | C | I |
| Technical purge / archival move | C | I | C | C | A/R | I |
| Per-sink verification | R/C | C | C | C | R | A/C |
| Independent audit | I | I | C | C | C | A/R |
| Vendor deletion attestation | R/C | C | C | C | A/R (vendor owner) | I |
| Time-bound policy exception | R | C | A/C | C | C | I |

### 13.1. RACI Is Not Absolute Legal Delegation

This matrix does not replace formal legal delegations, DPO independence, or statutory sign-offs. In some companies Legal sits as Consulted on operational schedules while a Records Governance Committee holds **A**. Always verify against your charter.

### 13.2. Multiple Rs Allowed, Yet One Clear Decision Owner

If Data Owner, Records Manager, and Platform all look “involved” without naming who signs final releases, holds or purges will deadlock or run unchecked. Bind `approverRef` explicitly and test missing-owner failures.

### 13.3. System-Level SoD Controls

- Requesters cannot self-approve requests when dual control applies.
- Technical executors cannot alter hold ledgers directly.
- Independent verifiers cannot rely solely on mutable executor logs.
- Raw content access stays time-bound and case-scoped.
- Emergency overrides carry justification, approval trails, logging, and post-review.

## 14. Schedule Approval and Exception Workflows

### 14.1. Versioning Schedules

Approved rules require **`effectiveFrom`, scope, `supersedes`, approver, time semantics, migration impact, and sunset review**. Never edit retention days directly in a production DB row and let batch janitors immediately erase historical records.

### 14.2. Change Request Flow

~~~mermaid
flowchart LR
    A["Change request"] --> B["Data series/purpose impact"]
    B --> C["Legal/privacy/records review"]
    C --> D["Security and technical feasibility"]
    D --> E["Approved schedule version"]
    E --> F["Implementation mapping + tests"]
    F --> G["Controlled rollout"]
    G --> H["Evidence + monitoring"]
    H --> I["Periodical recertification"]
~~~

### 14.3. Exceptions Must Expire

Suppose support receives an approved exception keeping one subset longer; capture **exact series/scope, basis, owner, authority, `effectiveAt`, expiry/review date, usage restrictions, and technical mappings**. Never grant open-ended exceptions just to dodge cleanup.

### 14.4. Retroactive Schedule Migrations

Shortening retention from 2 years to 1 year must never instantly purge historical datasets without legal, hold, and contract checks. Run impact assessments, isolated staging, re-evaluation, approvals, and auditing before applying changes backward.

### 14.5. Retaining Policy History

Auditors must reconstruct which schedule version governed a record at `T` and why disposal occurred. Never overwrite prior rules and erase historical decision provenance.

## 15. Coordinating Data Subject Rights, Privacy, and Records Preservation

Individuals may request access, rectification, or erasure. The Records Manager maps **record locations, series, retention, holds, and disposition**, while Privacy and Legal determine statutory applicability and duties.

### 15.1. Do Not Equate Erasure Rights with Instant Blanket Wiping

Erasure requests can intersect statutory retention obligations. Confirm valid policy rules, which purposes remain lawful, and which records must be restricted, purged, or preserved—never hiding marketing copies behind a blanket “records policy says keep everything”.

### 15.2. Differentiating Copies and Purposes

| Data copy | Questions the Records Manager coordinates |
|---|---|
| Official transaction record | Does a specific preservation duty apply? |
| Marketing profile | Is consent/purpose still active? |
| Security audit | What minimal evidence window does policy demand? |
| Support case notes | Case lifecycle, sensitive notes, restricted viewers? |
| BI / warehouse | Is raw PII needed or do aggregates suffice? |
| Search / RAG | Do deletions/corrections reach indexed chunks? |
| DLQ / retry | Could old retries fire stale side effects? |
| Backups / WORM archives | Recovery policies and restore restrictions? |
| Vendor copies | Data return/deletion and subprocessor status? |

### 15.3. Preservation Never Authorizes Marketing Reuse

If records stay preserved on statutory grounds, invalid commercial purposes must stop. Verify RBAC/ABAC, `sourceVersion`, and egress restrictions independently of physical deletion.

### 15.4. Scope Responses Honestly

Privacy replies must never claim every copy vanished if vendor backups or user downloads remain unverified. Report completed actions, preserved categories/bases (where appropriate), pending sinks, and review channels accurately.

## 16. Electronic Records Governance: EDRMS/DMS and Business Applications

An **Electronic Document and Records Management System (EDRMS)** or DMS manages declaration, versioning, file plans, metadata, search, holds, archiving, and disposal—yet app databases, message brokers, and SaaS tools retain separate copy lifecycles.

### 16.1. Record Container Design

- `SeriesRef`, `logicalRecordRef`, `sourceSystemRef`.
- Version, `declaredAt`, trusted business event.
- Classification, purpose, owner, custodian.
- Document manifest: approved file refs and attachment types.
- Integrity metadata: hash algorithm and signature/verifier.
- Retention `scheduleRef` and expiry rule.
- Legal hold register refs.
- Access policies and approved recipients.
- Disposal status/evidence and archival transfer receipts.

### 16.2. Checksums Do Not Prove Origin or Absence of Hidden Metadata

Hashes detect byte tampering against trusted baselines; they neither prove authorship nor strip hidden PDF metadata. Digital signatures and timestamps provide assurance strictly within their trust model.

### 16.3. Long-Term Preservation Formats

Multi-year readability demands reviewing format migration, character encodings, metadata, expiring signatures, software support, encryption keys, storage durability, and access controls alongside Archivists—never assuming today's PDF opens cleanly forever.

### 16.4. Custody Transfers

Moving paper boxes to offsite vaults or digital files to archives requires batch manifests, checksums/chain-of-custody (where relevant), recipient authority, and signed receipts—never pasting raw personal records into transfer spreadsheets.

### 16.5. “Archived” Does Not Mean “Deleted”

Moving files to cold tiers or paper vaults merely changes storage conditions; classification, access, holds, retention, and eventual disposition still govern unless permanent archival authority applies.

## 17. Paper Records and Physical Media: Chain of Custody

Records governance covers more than databases. Paper contracts, invoices, removable drives, signed forms, and printouts risk loss, silent copying, and mistimed destruction.

### 17.1. From Intake to Disposal

- Receive and verify origin and series.
- Assign ref/`containerID`/classification without printing subject names on shelf labels.
- Store behind physical access controls and suitable environmental protections.
- Log check-out/check-in with actor, purpose, and timestamps.
- Digitize via approved workflows; scanned copies become governed records/copies per policy.
- Check holds and schedules prior to transfers or destruction.
- Engage vetted destruction vendors with documented chain of custody.
- Reconcile manifests and log missing boxes or exceptions.

### 17.2. Scanning Spawns New Copies

Digitizing paper to PDF/OCR embeds searchable text and metadata while leaving copies on scanner spools, network shares, and emails. Inventory every copy—paper does not automatically vanish once scanned.

### 17.3. Shredding Certificates Have Scope Limits

A destruction certificate covers strictly the boxes/lots processed by that vendor under stated methods; it never purges photos or emails staff made earlier.

### 17.4. Curb Over-Sharing in Printouts

For physical audit packs, print minimal fields via secure release, tracking custodians and approved viewers rather than binding full customer directories for summary counts.

## 18. Records Manager and Access Security: Least Privilege

### 18.1. Metadata Governance Differs from Content Reading

A Records Manager generally needs **record series, owners, schedules, statuses, holds, and disposition proof**—not raw contact notes. Split **metadata governance views** from **case-scoped content access**.

### 18.2. Example Permission Matrix

| Action | RM | Data Owner | Technical Custodian | Legal Hold Authority |
|---|---|---|---|---|
| View file plan / record series | Within scope | Within scope | Within scope | Within matter |
| View safe retention metadata | Governed access | Per ownership | Per system | Within matter |
| Propose schedule update | Yes | Yes | Technical input | Yes |
| Approve legal hold basis | Not by default | Not by default | No | Per delegation |
| Alter hold state | Approved workflow only | No | Applies trusted order | Approved authority |
| Read raw record content | Case-approved scope | Per purpose | Minimal necessary | Case/authority scope |
| Run production purge | Not by default | Not by default | Post-authorization | Not by default |
| Verify deletion | Reviews metadata/receipts | Confirms scope | Technical verifier | Hold verification |
| Approve own purge request | Restricted per SoD | Restricted | Not by default | Per charter |

### 18.3. Attribute-Based Authorization

Evaluate **role, purpose, classification, tenant/record scope, matter/hold, system, time, and recipient**. Being catalog administrator never grants browsing rights across millions of customer rows.

### 18.4. Emergency Access

Break-glass sessions require reasons, strict TTLs, independent reviewers, real-time alerts, and post-event audits—never becoming routine shortcuts to inspect records.

## 19. Governance Inside Spring Boot: Source Events and Policy Gates

An approved schedule achieves nothing if applications omit **case closed** events, drop `seriesRef` on exports, or skip hold checks during janitors. Align on a concrete **domain event contract**.

### 19.1. Integration Points

- **Data capture:** Record series, purpose, classification, and trusted origin.
- **Business events:** Close, reopen, termination, transfer, rectification, consent withdrawal.
- **Access control:** Record class, tenant, purpose, and role enforcement.
- **Data minimization:** Explicit DTO/field allowlists before vendor/export egress.
- **Retention eligibility:** Schedule resolvers, calendar/trigger evaluators, competing duties.
- **Hold authority:** Live scoped hold validation and fail-safe degradation.
- **Disposition dispatchers:** Versioned, idempotent per-sink tasks.
- **Evidence collectors:** Metadata-only receipts capturing `PARTIAL`/`UNKNOWN`.
- **Restore gates:** Re-apply live holds and deletions before opening traffic.

### 19.2. Lifecycle Events Need Rich Metadata

~~~json
{
  "eventType": "record_lifecycle_event",
  "eventRef": "synthetic-case-close-037",
  "eventVersion": 2,
  "recordRef": "test-record-037",
  "recordSeriesRef": "SUPPORT_CASE_RECORD",
  "sourceSystemRef": "support-service",
  "sourceVersion": 19,
  "lifecycleEvent": "VERIFIED_CASE_CLOSED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "classificationRef": "CONFIDENTIAL_CASE_DATA",
  "policyVersion": 3,
  "rawRecordPayloadIncluded": false
}
~~~

Stable `recordRef` values can still be linkable: keep them in restricted stores and omit them from Prometheus labels. Never broadcast raw `supportNotes` merely to signal `T0`.

### 19.3. Out-of-Order or Duplicate Events

Case v19 closes, v20 reopens, then v19 arrives late on retry. Consumers must enforce current `sourceVersion`/state checks so stale closes never purge reopened records. Records Manager defines acceptance criteria; engineering ensures ordering and idempotency.

### 19.4. Different Record Types Require Different Adapters

Paper custody, SQL rows, and AI prompt logs exhibit distinct retention and proof mechanics. Governance sets the outcome contract rather than forcing one Java microservice to dispose of physical boxes.

## 20. Database/SQL: Managing Metadata and Dispositions Without Cloning PII

Dashboards require **series, policies, holds, copies, owners, and decisions**—never `SELECT *` on customer tables just to count records.

### 20.1. Illustrative Metadata Schema

~~~sql
CREATE TABLE record_series_governance (
    series_ref TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    data_owner_ref TEXT NOT NULL,
    records_manager_ref TEXT NOT NULL,
    approved_schedule_ref TEXT NOT NULL,
    classification_policy_ref TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE retention_schedule_versions (
    schedule_ref TEXT NOT NULL,
    schedule_version BIGINT NOT NULL,
    series_ref TEXT NOT NULL REFERENCES record_series_governance(series_ref),
    trigger_kind TEXT NOT NULL,
    time_rule_ref TEXT NOT NULL,
    disposition_kind TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    PRIMARY KEY (schedule_ref, schedule_version)
);

CREATE TABLE record_lifecycle_governance (
    record_ref TEXT PRIMARY KEY,
    series_ref TEXT NOT NULL REFERENCES record_series_governance(series_ref),
    source_system_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    trusted_trigger_at TIMESTAMPTZ,
    schedule_ref TEXT NOT NULL,
    schedule_version BIGINT NOT NULL,
    record_state TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE record_copy_disposition (
    record_ref TEXT NOT NULL REFERENCES record_lifecycle_governance(record_ref),
    sink_ref TEXT NOT NULL,
    sink_type TEXT NOT NULL,
    disposition_state TEXT NOT NULL,
    evidence_ref TEXT,
    last_checked_at TIMESTAMPTZ,
    PRIMARY KEY (record_ref, sink_ref)
);
~~~

### 20.2. What Remains Omitted

This **sample SQL lacks full production hardening**: scoped hold predicates/histories, owner changes, multi-purpose duties, event versions, canonical copy pointers, RBAC/RLS, tamper-evident audit logs, encryption, migrations, and concurrency guards.

### 20.3. Safe Backlog Query

~~~sql
SELECT
    s.series_ref,
    c.sink_type,
    c.disposition_state,
    COUNT(*) AS copy_count
FROM record_copy_disposition AS c
JOIN record_lifecycle_governance AS r
  ON r.record_ref = c.record_ref
JOIN record_series_governance AS s
  ON s.series_ref = r.series_ref
WHERE c.disposition_state IN (
    'PENDING', 'PARTIAL', 'UNKNOWN', 'FAILED'
)
GROUP BY s.series_ref, c.sink_type, c.disposition_state
ORDER BY s.series_ref, c.sink_type, c.disposition_state;
~~~

Aggregate counts never prove every external sink was discovered. Include known-sink scope, discovery health, and owners—and guard tiny-cohort counts where inference risk arises.

### 20.4. Query Permission Bounds

Restrict Records Managers to sanitized **governance views** rather than granting `SELECT` on customer notes inside a shared database. Privileged technical verifiers run within bounded, authorized cases.

### 20.5. Never Use `updated_at` as a Default Expiry Anchor

Updating metadata rows resets `updated_at`, shifting retention endlessly if used as `T0`. Always anchor retention clocks on verified business lifecycle events.

## 21. Kafka, Outboxes, Retries/DLQs, and Records Governance

Official records emit event streams. Even transient messages carry real lifecycle and access duties when they carry sensitive payloads.

### 21.1. Governing Message Envelopes

Contracts should track `seriesRef`, `purposeRef`, `classificationRef`, `sourceVersion`, approved fields, and recipient registries—never cramming full customer profiles into Kafka headers just to keep “complete evidence”.

### 21.2. Broker-Specific Semantics

| System | Distinctions to maintain |
|---|---|
| Kafka | Offset commits do not erase logs; retention/compaction/tombstones carry delays and segments |
| RabbitMQ | ACK/NACK/TTL/DLX route to DLQs rather than performing global wipe |
| SQS | Visibility timeouts, `DeleteMessage`, and DLQs have distinct persistence |
| CDC / Connect | Snapshots, before/after images, and sink connectors spawn new copies |
| Outbox | Transactional dispatch, duplicate delivery, idempotency |
| Retry / DLQ | Stored payloads, keys, headers, and stack traces stay sensitive |

### 21.3. What Must the Records Manager Verify?

- Topics and queues assign custodians and classifications.
- Raw PII inside retry/DLQ topics holds valid purpose and bounded retention.
- New consumers, subscribers, and connectors register approved purposes and recipients.
- Historical replays cannot fire unauthorized notifications or state mutations.
- Broker TTLs align with records schedules and copy policies.
- Cleanup queues report broker API verification limits honestly.
- Offset commits or ACKs are never equated with replica/backup erasure.

### 21.4. Redrives Following Erasure Requests

Consumers must re-verify `sourceVersion`, live lifecycle status, and consent prior to sending external notices. If contact rights were revoked, verify synthetic `SUPPRESSED_STALE` handling rather than trusting old event payloads.

### 21.5. Streaming Pipes Process Data Too

Cross-region mirror topics or BI sinks trigger data transfer reviews; Kafka ACLs grant transport reads, not business purpose authorization.

## 22. Logs, APM, and Audits: Preventing Evidence Gathering from Becoming a Leak

### 22.1. Do Not Dump Everything into Audit Logs

Exception handlers dumping full HTTP bodies, headers, tokens, customer emails, and SQL parameters “for legal audit” create unregulated sensitive stores. Records Managers define **minimal needed proof**, while Data Owners, Privacy, and Security guard minimization and access.

### 22.2. Distinct Retention Across Log Classes

- Application debug logs.
- Security audit and access trails.
- Gateway, WAF, and load balancer logs.
- APM traces, span tags, and baggage.
- CI/test logs and crash dumps.
- SIEM findings, incident tickets, and alerts.
- Vendor support and telemetry stores.

Never inherit multi-year business-record schedules across noisy debug logs; strip PII/secrets at log emission instead of collecting and purging later.

### 22.3. Minimum Safe Audit Metadata

~~~json
{
  "eventType": "record_disposition_decision",
  "eventRef": "safe-disposition-demo-19",
  "seriesRef": "SUPPORT_CASE_RECORD",
  "scheduleRef": "SUPPORT_CASE_EXAMPLE_V3",
  "recordScopeRef": "synthetic-case-037",
  "requestedAction": "DESTROY",
  "decision": "BLOCKED_BY_HOLD",
  "holdState": "ACTIVE",
  "policyVersion": 3,
  "approvedAuthorityRef": "legal-matter-demo",
  "observedAt": "2026-11-30T09:30:00Z",
  "rawPersonalDataRecorded": false
}
~~~

### 22.4. Never Cite Single-Sink Logs as Global Deletion Proof

A log entry reading “delete success” covers **that single sink**. Replicas, broker segments, backups, vendors, and user downloads may retain data. Report **per-sink evidence plus explicit limits**.

### 22.5. Govern Retention of Evidence Itself

Disposition journals, hold notices, and audit outcomes carry their own accountability lifespan—secure them appropriately without saving `subjectRefs` forever unnecessarily.

## 23. Cloud Object Storage, Immutable Archives, and Backup/Restore

### 23.1. Current Objects vs. Historical Versions

S3-style versioned buckets hold delete markers, prior versions, replication targets, cold tiers, and lifecycle rules. Deleting the current key never removes prior versions or replicas automatically; maintain version-aware copy tracking.

### 23.2. Archive Tiers Are Not Destruction

Moving objects to Glacier/cold tiers cuts cost while retaining every byte. Apply classifications, holds, and schedules transparently—never report `ERASED` upon seeing `ARCHIVED`.

### 23.3. Immutable / WORM Storage

Object Lock/WORM and legal holds intentionally block early deletion. Never abuse elevated credentials to bypass locks solely to hit cleanup metrics. Clarify preservation obligations and post-lock disposal paths cleanly.

### 23.4. Backups Follow Recovery Lifecycles

Backups legitimately hold bytes past source deletion under approved DR policies. Ensure you:
- Register system, region, owner, and rotation schedule.
- Restrict restore and browsing permissions tightly.
- Bind backups to classifications.
- Enforce **pre-reopen restore gates** re-applying live deletions, holds, purposes, and consent.
- Test stale record and replay suppression cleanly.
- Document physical erasure limitations honestly.

### 23.5. Never Open APIs Immediately After Restore

~~~mermaid
flowchart TD
    A["Approved backup restore request"] --> B["Restore in isolated environment"]
    B --> C["Fetch current lifecycle/hold ledger"]
    C --> D["Apply current restrictions, corrections and tombstones"]
    D --> E["Run scoped policy + synthetic reappearance tests"]
    E --> F{"Approved verification PASS?"}
    F -- "No/Unknown" --> G["Keep isolated; escalation"]
    F -- "Yes" --> H["Controlled release of APIs/consumers"]
    H --> I["Capture per-sink evidence and copy inventory"]
~~~

If restored old rows re-trigger marketing notifications prior to reconciliation, DR caused an unauthorized exposure despite source cleanup. Mandate this test in DR runbooks.

## 24. Vendors, SaaS, Partners, and External Records Custody

Records Managers own **governance duties and evidence standards**, Vendor Owners/Legal/Privacy handle contracts, and Platform runs integration adapters.

### 24.1. Key Contractual Clauses for Records Governance

- Record/data categories, official copies vs. transient processing.
- Approved purposes, recipients, and subprocessors.
- Retention triggers, durations, and exit procedures.
- Return, deletion, disposal workflows, and backup/archive limits.
- Access controls, locations, and cross-border duties.
- Legal hold notifications and preserving authority.
- Incident assistance and auditable attestations.
- Inspection rights, proof formats, and escalation.
- Export portability and transfer chain of custody.

### 24.2. Vendor ACK Differs from Verified Disposal

HTTP 200/202 or a closed vendor ticket merely acknowledges intake—never proving subprocessors or backups purged. Track **`REQUESTED`, `ACKNOWLEDGED`, `VERIFIED_FOR_SCOPE`, `RETENTION_PENDING`, `PARTIAL`, `UNKNOWN`**.

### 24.3. Outsourcing Never Eliminates Accountability

Vendors execute contract tasks while business owners and organizations retain governance obligations. Never upgrade evidence to `VERIFIED` unless proof meets approved standards.

### 24.4. Never Canary with Live Production Data

Validate deletion adapters using isolated mock sinks and synthetic refs—never sending live customer rows to unapproved endpoints.

### 24.5. Offboarding Is a Major Lifecycle Event

Upon SaaS contract exit, retrieve official records cleanly with format/integrity guarantees, revoke credentials, purge temporary stores per schedule, assess backup limits, and retain chain-of-custody receipts.

## 25. Analytics, Data Lakes, Search, and AI/RAG

### 25.1. Raw Data Products Differ from Aggregates

Even when BI dashboards display clean daily booking counts, intermediate staging Parquet files, materialized views, scheduled exports, and query caches often keep raw identifiers. Inventory and schedule every intermediate copy.

### 25.2. Search and RAG Create Record-Like Copies

Indexing support notes creates chunks and vector embeddings that persist even after source records close or purge. Track lineage: **`source recordRef/version → document → chunk → index → authorized retrieval/prompt recipients`**.

### 25.3. Embeddings Are Not Automatically Anonymous

Vectors still support linkage and attribute inference. Never downgrade embeddings to `PUBLIC` automatically; require reviewed transformations, risk assessments, and explicit provider retention tracking.

### 25.4. AI Prompt and Response Retention

Sending confidential records to external LLM prompts demands approved purposes, recipients, provider logging/retention settings, and authorization. Coordinate with Privacy and Security rather than editing prompts unilaterally and assuming logs cleared.

### 25.5. Never Default Official Records into AI Training Sets

Keeping records for transaction evidence never authorizes reusing them for model training or tuning—**purpose limitation** governs even under long retention or pseudonymization.

### 25.6. Holds vs. RAG Indexes

Records under legal hold may require preserving raw sources while blocking retrieval inside general-purpose RAG assistants. Test preservation and retrieval ACLs separately.

## 26. Test/Dev/CI and Declared Records

### 26.1. Test Artifacts Carry Lifecycles Too

CI logs, failure screenshots, JUnit XMLs, coverage bundles, test DB dumps, browser traces, and temp exports can leak identifiers or tokens. Define **provenance, retention, disposal, and proof** with QA and Platform without forcing official multi-year legal schedules onto synthetic build logs.

### 26.2. Production-Derived Test Data Requires Exceptional Review

Never clone production customer DBs into staging just to “test Records Manager purges”. Default to synthetic fixtures; if production-derived extracts hold documented approval, enforce minimization, isolation, residency, and strict cleanup.

### 26.3. Cancelled CI Jobs Often Leak Artifacts

Successful pipelines clean temp storage; aborted builds often orphan volumes, caches, and archives. Test **success, failure, cancellation, runner crash, and cleanup-job outage**.

### 26.4. Secret Scanners Do Not Replace Records Governance

Regex token scanning misses unstructured case notes, PDFs, and DB snapshots. Verify purpose, classification, and copy inventories directly.

## 27. Policy-as-Code: YAML for Records Manager Governance

This YAML illustrates a **conceptual schema**, not native syntax for Spring Boot, Microsoft Purview, OpenText, AWS, PostgreSQL, or EDRMS suites. Real systems require authority bindings, validation, approval workflows, and fail-closed enforcement tests.

~~~yaml
policy_id: RECORDS_MANAGER_GOVERNANCE_EXAMPLE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Governance
topic: Records manager role
state: EDUCATIONAL_EXAMPLE
version: 1

authority:
  records_manager_team: team/records-management
  records_policy_approver: committee/records-governance
  business_owner_registry: BUSINESS_DATA_OWNERS_V3
  legal_hold_authority: team/legal-matters
  privacy_authority: team/privacy-records
  security_authority: team/security
  technical_custodian_registry: TECHNICAL_ASSET_OWNERS_V4
  approved_record_series: RECORD_SERIES_FILE_PLAN_V3
  approved_retention_schedules: RETENTION_SCHEDULES_V5
  data_classification_registry: DATA_CLASSIFICATION_V4
  purpose_registry: APPROVED_PROCESSING_PURPOSES_V3
  recipient_registry: DATA_RECIPIENTS_V4
  evidence_policy_ref: RECORDS_EVIDENCE_HANDLING_V2

scope:
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  require_series_ref: true
  require_business_owner: true
  require_custodian: true
  require_classification: true
  require_purpose: true
  require_source_and_copies_inventory: true
  no_unknown_copy_assumed_erased: true

record_declaration:
  require_trusted_source_event: true
  require_source_version: true
  require_declared_at: true
  require_record_series_mapping: true
  require_minimal_metadata: true
  original_and_derived_copies_are_distinct: true
  no_raw_personal_data_in_common_evidence: true

retention:
  time_zero_source: APPROVED_BUSINESS_EVENT
  time_zone_and_calendar_rule: FROM_SCHEDULE
  illustrative_duration_is_not_regulation: true
  unknown_schedule: RESTRICT_AND_ESCALATE
  unknown_trigger: REVIEW_NO_DESTRUCTIVE_ACTION
  unknown_hold_status: REVIEW_NO_DESTRUCTIVE_ACTION
  preserve_while_applicable_hold: true
  require_other_obligations_review: true
  restrict_expired_purpose_use_separately: true
  hold_release_triggers_re_evaluation: true

disposition:
  require_current_schedule_version: true
  require_current_source_version: true
  require_approved_scope_and_actor: true
  require_pre_execution_hold_recheck: true
  requester_cannot_self_approve_when_sod_required: true
  require_disposition_authorization_ref: true
  require_per_sink_tasks_and_evidence: true
  status_transitions:
    - PROPOSED
    - REVIEW_REQUIRED
    - APPROVED
    - IN_PROGRESS
    - VERIFIED_FOR_SCOPE
    - PARTIAL
    - UNKNOWN
    - BLOCKED_BY_HOLD
  never_claim_global_erasure_from_one_sink: true

copies:
  known_system_types:
    - TRANSACTIONAL_DATABASE
    - READ_REPLICA_AND_CDC
    - CACHE_AND_SEARCH
    - BROKER_MAIN_RETRY_DLQ
    - OBJECT_STORAGE_VERSIONS
    - LOGS_APM_AND_AUDIT
    - BI_AND_DATA_LAKE
    - AI_RAG_VECTOR_AND_PROMPT_LOGS
    - BACKUPS_AND_ARCHIVES
    - PAPER_AND_REMOVABLE_MEDIA
    - EXTERNAL_VENDOR_AND_SUBPROCESSOR
    - CI_TEST_PREVIEW_ARTIFACTS
  unowned_copy: UNKNOWN_WITH_ESCALATION
  external_delete_ack_is_not_verification: true
  restore_requires_current_lifecycle_reconciliation: true

security:
  records_metadata_access: ROLE_AND_SCOPE_AUTHORIZED
  raw_record_content: CASE_SCOPED_MINIMAL_ACCESS
  technical_purge: AUTHORIZED_CUSTODIAN_ONLY
  dual_approval_when_required: true
  break_glass_requires_audit: true
  audit_events_are_metadata_only: true

reporting:
  require_scope_and_method_for_verified: true
  disclose_unknown_vendors_and_backups: true
  no_raw_pii_in_metrics_labels: true
  monitor_overdue_review_and_unknown_sinks: true
  evidence_retention_is_separate: true

review_triggers:
  - NEW_RECORD_SERIES_OR_PURPOSE
  - CLASSIFICATION_CHANGE
  - RETENTION_SCHEDULE_VERSION_CHANGE
  - LEGAL_HOLD_APPLIED_OR_RELEASED
  - NEW_SAAS_VENDOR_OR_SUBPROCESSOR
  - NEW_BROKER_TOPIC_OR_DLQ
  - NEW_BACKUP_REGION_OR_RESTORE_PLAN
  - NEW_LOG_OR_AI_DATA_COPY
  - DATA_SUBJECT_RIGHTS_CASE
  - UNSUPPORTED_DISPOSITION_OR_INCIDENT
~~~

### 27.1. Having YAML Does Not Prove Live Control

YAML reflects **intended governance**. Verify series mappings, live holds, atomic DB mutations, replay guards, vendor contracts, and proof pipelines—`require_per_sink_tasks: true` erases nothing by itself.

### 27.2. Never Embed Fake Statutory Durations in Educational YAML

Real durations belong solely in approved schedules; mark any test values clearly as lab examples rather than universal law.

### 27.3. Policy-as-Code Requires Code Review

Changes to hold rules or scope exclusions demand tested approvals—never letting requesters edit YAML and run immediate purges. Version and audit configuration cleanly instead of hiding business policy in unreviewed application code.

## 28. JSON Evidence: Governance Decisions Without Excess Content

Disposition spans stages. This synthetic example **explicitly avoids claiming every byte was erased**:

~~~json
{
  "decisionRef": "records-disposition-demo-042",
  "recordSeriesRef": "SUPPORT_CASE_RECORD",
  "recordScopeRef": "test-case-037",
  "sourceSystemRef": "support-service",
  "sourceVersion": 19,
  "scheduleRef": "SUPPORT_CASE_EXAMPLE_V3",
  "scheduleVersion": 3,
  "classificationRef": "CONFIDENTIAL_CASE_DATA",
  "businessPurposeRef": "CASE_RESOLUTION",
  "trustedTriggerAt": "2026-11-30T09:00:00Z",
  "evaluationAt": "2027-12-01T00:00:00Z",
  "preservationDecision": "NO_APPLICABLE_HOLD_IN_TEST",
  "requesterRole": "RECORDS_MANAGER",
  "authorizerRef": "test-disposition-reviewer",
  "approvalStatus": "APPROVED_FOR_ISOLATED_TEST",
  "executionStatus": "PARTIAL",
  "perSinkStatuses": [
    {
      "sinkRef": "test-primary-db",
      "status": "VERIFIED_ABSENT_FOR_SCOPED_QUERY",
      "method": "AUTHORIZED_FIXTURE_QUERY"
    },
    {
      "sinkRef": "test-search-index",
      "status": "VERIFIED_RESTRICTED_FOR_TEST_SOURCE_VERSION",
      "method": "AUTHORIZED_RETRIEVAL_NEGATIVE_TEST"
    },
    {
      "sinkRef": "test-broker-dlq",
      "status": "RETENTION_PENDING",
      "method": "BROKER_POLICY_AND_REPLAY_GUARD"
    },
    {
      "sinkRef": "mock-vendor",
      "status": "ACKNOWLEDGED_NOT_VERIFIED",
      "method": "FAKE_VENDOR_RECEIPT"
    },
    {
      "sinkRef": "backup",
      "status": "RETAINED_UNDER_APPROVED_TEST_DR_POLICY",
      "method": "ISOLATED_RESTORE_GUARD_TEST"
    }
  ],
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalContentIncluded": false,
  "limitations": [
    "No production content inspection",
    "No claim of physical erasure of broker/backup bytes",
    "External vendor copies not independently verified"
  ]
}
~~~

### 28.1. Evidence Claims Are Bound by Scope

Finding a row absent via an authorized query proves absence **strictly within that snapshot, role, scope, and method**—not erasure across WALs, replicas, backups, or downloads. Keep limitations explicit.

### 28.2. “Blocked by Hold” Can Be Compliant

When records sit under active holds, `BLOCKED_BY_HOLD` is healthy compliance, not job failure. Separate **lawful preservation** from **overdue cleanup** so metrics never push teams to destroy held records.

### 28.3. `evidenceRef` Values Can Still Be Linkable

Even opaque `recordRef` tokens can correlate back to people; restrict access, set expiries, audit reads, and keep them off public dashboards and Prometheus labels.

### 28.4. Use `UNKNOWN` for Unobservable Sinks

Never convert vendor ACKs or broker commits into `VERIFIED`. Distinguish `REQUESTED`, `ACKNOWLEDGED`, `IN_PROGRESS`, `VERIFIED_FOR_SCOPE`, `RETENTION_PENDING`, `PARTIAL`, and `UNKNOWN`.

## 29. Spring Boot / Java: Governance Service Without Self-Appointed Legal Authority

This skeleton demonstrates **authorization checks, version pinning, and separating requests from purges**. Domain interfaces are conceptual and must never deploy to production without real authorities and transactional guarantees.

~~~java
@Service
public final class RecordsDispositionCoordinator {

    private final CurrentRecordsPolicy recordsPolicy;
    private final TrustedLegalHoldAuthority legalHolds;
    private final AuthorizedRecordRepository records;
    private final DispositionApprovalService approvals;
    private final DispositionOutbox outbox;
    private final RecordsAuditEvents audit;
    private final Clock clock;

    public RecordsDispositionCoordinator(
            CurrentRecordsPolicy recordsPolicy,
            TrustedLegalHoldAuthority legalHolds,
            AuthorizedRecordRepository records,
            DispositionApprovalService approvals,
            DispositionOutbox outbox,
            RecordsAuditEvents audit,
            Clock clock) {
        this.recordsPolicy = recordsPolicy;
        this.legalHolds = legalHolds;
        this.records = records;
        this.approvals = approvals;
        this.outbox = outbox;
        this.audit = audit;
        this.clock = clock;
    }

    @Transactional
    public DispositionVerdict requestScopedDisposition(
            WorkloadIdentity actor,
            String safeRecordRef,
            String approvedScheduleRef,
            long expectedSourceVersion,
            String authorizationRef) {

        recordsPolicy.requirePermittedRequester(actor);
        CurrentRecord record = records.requireScopedCurrent(
                actor, safeRecordRef);

        CurrentSchedule schedule = recordsPolicy.requireApproved(
                approvedScheduleRef,
                record.recordSeriesRef());

        if (record.sourceVersion() != expectedSourceVersion) {
            audit.metadataOnly("SOURCE_VERSION_CHANGED",
                    record.recordSeriesRef());
            return DispositionVerdict.REVIEW_REQUIRED;
        }

        HoldVerdict hold = legalHolds.requireCurrentScopedDecision(
                record.safeRef(), record.recordSeriesRef());

        if (hold == HoldVerdict.ACTIVE) {
            audit.metadataOnly("BLOCKED_BY_HOLD",
                    record.recordSeriesRef());
            return DispositionVerdict.BLOCKED_BY_HOLD;
        }

        if (hold == HoldVerdict.UNKNOWN) {
            audit.metadataOnly("HOLD_UNKNOWN",
                    record.recordSeriesRef());
            return DispositionVerdict.REVIEW_REQUIRED;
        }

        if (!schedule.isExpiredAt(
                record.trustedTriggerAt(), clock.instant())) {
            return DispositionVerdict.NOT_YET_ELIGIBLE;
        }

        approvals.requireApprovedForExactScope(
                authorizationRef,
                actor,
                record.safeRef(),
                schedule.version());

        // Database mutation must atomically recheck current version,
        // scope, obligations and hold state in real design.
        boolean marked = records.markPendingIfStillEligible(
                record.safeRef(),
                expectedSourceVersion,
                schedule.version(),
                clock.instant());

        if (!marked) {
            return DispositionVerdict.REVIEW_REQUIRED;
        }

        // Outbox task carries only safe recordRef + policy/version,
        // without attaching original CustomerDTO.
        outbox.enqueueScopedPerSinkWork(
                record.safeRef(), schedule.version());

        audit.metadataOnly("DISPOSAL_REQUESTED",
                record.recordSeriesRef());

        return DispositionVerdict.REQUESTED_NOT_VERIFIED;
    }
}
~~~

### 29.1. DB Transactions Do Not Span External Hold Services Atomically

Because `legalHolds` may live outside the database, races exist between hold checks and DB mutations. Real systems require **authoritative synchronized hold states/versions, transaction-safe final guards, leases/barriers, or reviewed fail-safe designs**. `@Transactional` alone cannot protect external state consistency.

### 29.2. SoD and Approvals Require More Than a Role Name

Holding `ROLE_RECORDS_MANAGER` does not authorize approving one's own request. Bind approvals to **exact record scope, schedule version, reviewer identity, effective window, and evidence**—never accepting client `authorizationRef` strings without server checks.

### 29.3. `REQUESTED_NOT_VERIFIED` Status Is Crucial

The outbox only schedules downstream work. Databases, brokers, vendors, and backups each execute and verify independently—never render `ERASED` immediately on dashboards.

### 29.4. `Clock` Injection Aids Testing Without Choosing Policy

Governance selects schedule durations and calendar rules; `Clock` merely enables deterministic testing. Never assume a UTC `Instant` handles calendar months cleanly everywhere.

### 29.5. Interface Definitions Are Study Exercises, Not Production Code

Verify Spring runtime behavior, persistence boundaries, authorization, distributed hold races, retries, idempotency, deduplication, and audit integrity thoroughly on real deployments.

## 30. Pseudocode: End-to-End Records Lifecycle Governance

~~~text
declareRecord(source, event, actor):
    requireAuthorizedBusinessSource(actor, source)
    series = filePlan.requireApprovedMapping(source.businessProcess)
    purpose = processingPurposeRegistry.requireApproved(series, event)
    classRef = dataClassificationRegistry.requireCurrent(source)
    trigger = trustedBusinessEventResolver.resolve(event, series)

    if missing series/purpose/owner/classification/trigger:
        createReviewTicketWithSafeMetadata()
        restrictUnapprovedUse()
        return RECORD_DECLARATION_INCOMPLETE

    emitMetadataOnlyRecordDeclaration(
        sourceRef, sourceVersion, seriesRef,
        purposeRef, classRef, trustedEventRef
    )
    return DECLARED_FOR_APPROVED_SCOPE

evaluateRecordDisposition(record, asOf):
    schedule = scheduleAuthority.requireEffectiveVersion(record)
    hold = legalHoldAuthority.requireCurrentScopedState(record)
    otherObligations = recordsPolicy.requireOtherPreservationDecisions(record)

    if schedule unknown or trusted T0 missing or hold unknown:
        return REVIEW_NO_DESTRUCTIVE_ACTION

    if hold active or other preservation obligation:
        restrictUnapprovedProcessing(record)
        return PRESERVE_WITH_SCOPE_AND_PURPOSE_RESTRICTIONS

    expiry = schedule.computeReviewedCalendarOrInstantExpiry(record)
    if asOf before expiry:
        return KEEP_NOT_YET_ELIGIBLE

    restrictExpiredPurposeUse(record)
    return ELIGIBLE_FOR_APPROVED_DISPOSITION_REVIEW

authorizeDisposition(request):
    verifyRequesterRoleAndExactRecordScope()
    verifyIndependentApproverAndCurrentScheduleVersion()
    verifyCurrentHoldOtherObligationsAndSourceVersion()
    if any gate fails:
        emitSafeDecision(BLOCK_OR_REVIEW)
        return

    atomicallyMarkPendingWithFinalPolicyGuard()
    enqueueIdempotentPerSinkTasks()
    emitSafeDecision(REQUESTED_NOT_VERIFIED)

verifyRecordCopies(recordRef, verifier):
    requireScopedVerificationPermission(verifier)
    for sink in knownCopyInventory(recordRef):
        result = sinkSpecificVerificationWithMethodAndTime(sink)
        recordStatusAndLimitationsWithoutRawRecordContent(result)

    if sink discovery incomplete or unknown external copies:
        return PARTIAL_WITH_OWNER_AND_REVIEW

    return COMPLETE_ONLY_FOR_VERIFIED_SCOPE

restoreHistoricRecords(snapshot):
    isolateRestoredEnvironment()
    applyCurrentHoldCorrectionDeletionAndPurposeLedger()
    preventOldEventsFromRecreatingDisallowedState()
    testAuthorizedUseAndVersionGates()
    releaseConsumersOnlyAfterApprovedVerification()
    reportBackupPhysicalCopyLimits()
~~~

### 30.1. Governance Orchestrators Must Not Hoard Data

APIs exchange safe refs, versions, and metadata—never full record bodies. Legal eDiscovery or forensic inspection requires dedicated **case-scoped workflows** and tight authorizations.

### 30.2. `UNKNOWN` Is an Honest, Actionable State

Missing vendor attestations, unobservable backups, or offline hold registries stay `UNKNOWN`/`PARTIAL` with assigned owners—never coerced to booleans for workflow convenience.

### 30.3. Audit Trails Must Resist Arbitrary Edits

Disposition evidence requires append-oriented history and integrity protections so technical operators cannot rewrite decisions to cover accidental purges. Protect audit logs under fitting classification and retention.

## 31. Approval Workflows and State Transitions

### 31.1. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> DECLARED: approved series/purpose
    DECLARED --> ACTIVE
    ACTIVE --> RETENTION_ONLY: purpose ends
    RETENTION_ONLY --> HOLD_PRESERVED: valid hold
    HOLD_PRESERVED --> REVIEW_REQUIRED: hold lifted
    ACTIVE --> REVIEW_REQUIRED: time/record lifecycle transition
    RETENTION_ONLY --> REVIEW_REQUIRED: expiry
    REVIEW_REQUIRED --> BLOCKED: missing authority/unknown
    BLOCKED --> REVIEW_REQUIRED: evidence resolved
    REVIEW_REQUIRED --> APPROVED_DISPOSITION: independent approval
    APPROVED_DISPOSITION --> IN_PROGRESS: scoped custodian action
    IN_PROGRESS --> VERIFIED_FOR_SCOPE: verified per sink
    IN_PROGRESS --> PARTIAL: unknown/failed copies
    PARTIAL --> IN_PROGRESS: remediation
    VERIFIED_FOR_SCOPE --> [*]
~~~

### 31.2. Approval Precedes Side Effects

Follow **request → purpose/scope check → hold check → owner approval → conditional mutation → per-sink tasks → verification**. Never run SQL `DELETE` first and ask the Records Manager to sign off retroactively.

### 31.3. Statuses Differ from Physical Data Presence

`RESTRICTED` preserves physical bytes. Even `VERIFIED_FOR_SCOPE` can retain copies in approved legal archives or DR backups. Overall summaries require **per-sink evidence**, not one boolean.

### 31.4. Failed Jobs Must Keep an Owner

Vendor timeouts, Object Locks, pending broker compaction, wrong-scope verifiers, and failed migrations never turn `COMPLETED` automatically after retries; track backlogs, SLAs, and escalations.

### 31.5. Training Content Requires Independent QA Too

Drafting domain markdown does not constitute **academic content QA**, legal clearance, or live system compliance.

## 32. KPIs and SLIs: Measuring Records Governance Instead of Counting Deletions

Measure **coverage, policy fidelity, hold safety, disposition progress, copy inventory, and evidence integrity**—never optimizing strictly for raw deletion volume, which incentivizes premature wipes or breaking holds.

### 32.1. Recommended Metric Suite

| KPI / SLI | Definition | Caveat / interpretation |
|---|---|---|
| Record series ownership coverage | Series with owner + RM / known in-scope series | Discovery may remain incomplete |
| Approved schedule mapping | Records/series with live schedule / eligible | Mapping != enforcement |
| Trusted trigger completeness | Records holding validated `T0` proof | Never substitute `updatedAt` |
| Classification mapping coverage | Series/copies with current labels | Does not prove accuracy |
| Purpose mapping coverage | Record flows holding approved purpose | Does not prove runtime blocking |
| Legal hold reconciliation | Holds issued, applied, and verified across custodians | Sent notice != applied guard |
| Hold safety incidents | Blocked/missed destruction attempts on active holds | High severity even at low counts |
| On-time use restriction | Expired-purpose accesses blocked within window | Physical bytes may persist |
| Eligible disposition backlog | Eligible unheld records queued by age | Exclude held records |
| Approved disposition completion | Approved tasks verified per scope | Single-sink PASS != all erased |
| Copy inventory coverage | Known source → sink copies with owner and policy | Shadow copies stay `UNKNOWN` |
| Unknown sink backlog | Copies lacking proof or owners | Zero may indicate blind discovery |
| Vendor disposition evidence | Scoped attestations and verifications | ACK != erasure |
| Restore reconciliation coverage | Restore pipelines re-applying live ledgers | Does not erase backup bytes |
| Records retrieval compliance | Valid retrievals work; unauthorized denied | Omit raw payloads from metrics |
| Audit evidence completeness | Decisions holding requester, approver, time, policy, method | Complete != correct decision |
| Schedule review freshness | Rules staying within review cadence | Business shifts trigger earlier reviews |
| Exception expiry compliance | Exceptions reviewed on time | Never assume all exceptions valid |
| Training / compliance review | Custodians completing role training | Attendance != enforcement |
| Incident triage latency | Detection → owner acknowledgment | Not full recovery |
| Premature destruction rate | Confirmed early-wipe violations per scope | Blindness can yield false zeros |
| Classification / retention drift | Unresolved shifts by age and severity | Wider scanning can dip KPIs briefly |
| Safe evidence conformance | Audits/metrics/tickets free of raw PII in tests | Sampling has blind spots |
| Archive usability | Approved preserved files remain readable/retrievable | Guard against broad browsing |

### 32.2. Never Compare Percentages Without Denominators

Team A at 10/10 (100%) and Team B at 900/1,000 (90%) do not average to 95% overall: `(10 + 900) / (10 + 1000) = 910 / 1010 ≈ 90.1%`. Publish scope, units, denominators, and timestamps cleanly.

### 32.3. Measure Hold Controls Bidirectionally

Track both **hold delivery and blocked purges** alongside **overbroad holds or unreviewed lifted holds**—more held records is not inherently better.

### 32.4. Track Disposal Progress per Sink

If 100 records cleared in primary DB while 20 sit pending in DLQs and 5 remain unknown at vendors, report per-sink counts, owners, age, and approvals—never 100% erased.

### 32.5. Exclude PII from Metric Labels

Restrict Prometheus/Micrometer tags to low-cardinality enums such as `series_code`, `sink_type`, `outcome`, `policy_code`, `environment`, and `severity`—never `subjectId`, emails, full object keys, or notes.

### 32.6. Illustrative PromQL over Aggregate Metrics

~~~promql
sum by (series_code, sink_type) (
  records_disposition_tasks{
    state="unknown"
  }
)
~~~

This gauge draws from metadata inventory without per-`recordRef` time series. Verify **series existence and snapshot health**: missing data may reflect a broken collector rather than `unknownCount=0`.

~~~promql
sum by (series_code, reason_code) (
  increase(
    records_disposition_decisions_total{
      decision="blocked"
    }[1h]
  )
)
~~~

Blocked counters can demonstrate healthy hold protections; separate hold guards from unauthorized disposal attempts before firing incident pages.

### 32.7. KPIs Depend on Governance Policies

Thresholds, SLAs, and retention periods must derive from approved policies rather than arbitrary `30`/`90`/`365`-day rules copied from articles.

## 33. Governance Assurance: Audits, Evidence, and Change Control

### 33.1. Lifecycle Audit Scope

Meaningful audits assess:
1. File plans, series taxonomy, and inventory coverage.
2. Schedule approval authority and active versions.
3. Classification, owner, and purpose links.
4. Trusted triggers and time-rule accuracy.
5. Hold register scoping, delivery receipts, and releases.
6. Disposition sign-offs and SoD controls.
7. Actual per-sink execution and verification.
8. Unknown/failed copies and vendor/backup constraints.
9. Retention of audit evidence itself.
10. Remediation owners and re-verification tests.

### 33.2. Evidence Hierarchy

| Evidence | What it proves | What it omits |
|---|---|---|
| Approved schedule | Intent and authority | Actual DB cleanup |
| Record declaration | Capture occurred | Full copy inventory |
| Janitor job log | Step ran cleanly | Whether backups keep copies |
| Scoped DB verifier | Absent in queried scope/method | Kafka, vendors, physical wipes |
| Object version list | Known bucket versions | User downloads |
| Vendor attestation | Contractual/scoped claim | Unlisted subprocessors |
| Restore drill | Ledger gate passed in test | All future restores |
| Destruction certificate | Paper/media lot destroyed per method | Scanned copies or emails |
| Independent audit | Governance/control review | Zero-incident guarantee |

### 33.3. Discipline Your Assertions

Use **`VERIFIED_FOR_SCOPE`** instead of “all erased”, **`ACKNOWLEDGED_NOT_VERIFIED`** instead of “vendor deleted”, **`RETAINED_UNDER_APPROVED_POLICY`** when backups or holds legitimately apply, and **`UNKNOWN`/`PARTIAL`** whenever sinks stay unobservable.

### 33.4. Review Cadences and Change Triggers

New products, record series, vendors, data classes, fields, purposes, jurisdictions, retention rules, lifted holds, backup regions, or AI pipelines invalidate stale baselines immediately—trigger reviews at change time rather than awaiting annual cycles.

### 33.5. Avoid Turning Audit Evidence Requests into Leaks

Provide safe metadata and receipts for proof; enforce case-scoped authorizations and audit logs whenever raw inspection is strictly justified. Never email full customer exports because “auditors asked for proof”.

### 33.6. Remediation Continues Beyond Audit Sign-Off

Track findings through root cause, control owners, approved SLAs, and re-verification—re-scoping whenever copies or policies change afterward.

## 34. Threat Model: Risks When Records Governance Fails or Misallocates Authority

| Failure / threat | Mechanism | Control / accountability |
|---|---|---|
| Undeclared official records | Missing source declaration events | Declaration hooks and data maps |
| Perpetual retention due to missing clock | Unowned or absent schedule | Escalate/review rather than guessing forever |
| Premature wipe from bad `T0` | Using `createdAt` over closure event | Trusted trigger enforcement |
| Purging held records | Hold missing in janitor path | Mutation-time hold/version guard |
| Overbroad holds hoarding all data | Unscoped matter predicates | Periodic hold scope reviews |
| Lifted hold opens unauthorized reuse | Confusing preservation with purpose | Purpose-restriction tests |
| Data owner self-approves purge | Missing SoD | Four-eyes and approval scoping |
| Admin alters audit journal | Unprotected ledger | Independent audit and integrity controls |
| Partition drop wipes mixed records | Blind date partitioning | Series/hold eligibility tests |
| FK cascades delete preserved rows | Unmapped schema links | Retention dependency matrix |
| SQL `DELETE` reported as all erased | Flawed proof semantics | Per-sink disposition statuses |
| Replayed Kafka events resurrect PII | Unchecked consumers | Version and tombstone guards |
| DLQ hoards sensitive raw payloads | Unmanaged broker lifecycle | Broker copy inventory |
| S3 delete markers leave old versions | Versioning overlooked | Version-aware verification |
| DR restore exposes services early | Old snapshots served live | Pre-reopen ledger reconciliation |
| Vendor ACK treated as wipe | Missing proof | Strict state semantics |
| Long-term archives turn unreadable | Format/key obsolescence | Format/key migration tests |
| RM reads raw tenant tables | Overbroad catalog rights | Metadata-only least privilege |
| Auditor mailed full customer dumps | Evidence overcollection | Scoped safe audit workflows |
| Paper scans stranded on SMB shares | Spool/share blind spots | Device/spool copy maps |
| Destruction certificate lists wrong lot | Broken chain of custody | Manifest/witness reconciliation |
| Unversioned retention edits | Silent retroactive wipes | Versioned rules and migration reviews |
| Perpetual exceptions | Missing expiry/owner | Exception alerts and reviews |
| Marketing queries held records | Hold != processing permission | Purpose enforcement gates |
| PDF black boxes fail redaction | Hidden text layers remain | Content-level redaction validation |
| Secrets dumped to debug logs | Unsafe logging | Structured metadata events |
| Stale RAG index after source wipe | Missing copy lineage | Source version and retrieval ACLs |
| CI artifacts capture production PII | Unsafe fixtures | Synthetic provenance and cleanup |
| AI tools query broad history | Implicit purpose drift | Tool and recipient authz |
| Unmapped cloud backup regions | Incomplete copy graph | Topology and vendor reviews |
| Unclassified fields default `PUBLIC` | Fail-open defaults | Owner reviews and QA |
| RLS returns 0 rows to wrong verifier | False absence check | Positive authorized verification |
| `UNKNOWN` backlog masked as zero | Telemetry outage | Collector health alerts |
| KPI rewards deletion volume | Destructive incentives | Hold safety and quality metrics |
| Hold notice misses custodians | Broken routing | Delivery receipts and ACKs |
| Stale approvals survive role departure | Unrevoked access | Ownership recertification |
| Business change skips file plan | Stale taxonomy | Change triggers |
| Silent purge failures | Missing outbox journals | Reconciliation and runbooks |
| Multi-purpose records hit single TTL | Oversimplified schedule | Field/purpose-specific retention |
| Copies lose source classification | Broken propagation | Lineage label reviews |
| Same buggy logic used as test oracle | Circular verification | Independent reviewed policy oracle |

### 34.1. Under-Preservation and Over-Retention Both Harm

Destroying official records early undermines legal accountability; hoarding contact profiles or shipping them to vendors creates privacy and security breaches. Balance **preservation against minimization** instead of defaulting to “keep everything” or “wipe everything”.

### 34.2. Physical and Digital Risks Intersect

Shredding paper contracts cleanly fails if scanned PDFs sit on shared drives; wiping SQL tables fails if vendor support tickets hold attachments. Maintain unified **copy inventories, custody chains, and per-sink proof**.

### 34.3. Absence of Proof Never Equals Absence of Data

Report `UNKNOWN` on unreachable buckets or opaque vendors—never treat missing telemetry as proof zero copies survive.

## 35. 100-Scenario Records Manager Role Test Matrix

Execute tests using **synthetic records, mock legal holds, lab schedules, isolated DB/broker/object stores, fake vendors, and mock paper manifests**. Keep production PII and real secrets out of CI, and never test purges against live data.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | New business flow lacks record series | Declaration routed to `REVIEW` |
| T02 | Series lacks assigned Records Manager owner | Ownership gap and escalation |
| T03 | Data Owner and Custodian conflated | RACI correction required |
| T04 | Single actor requests and approves purge breaching SoD | Authorization `DENY` |
| T05 | Governance role granted raw `SELECT` across customers | Least-privilege `FAIL` |
| T06 | `recordRef` embeds customer email | Safe-reference policy `FAIL` |
| T07 | `seriesRef` absent from active taxonomy | Declaration rejected |
| T08 | Missing `purposeRef` | `RESTRICT`/`REVIEW` |
| T09 | Official record vs. cache copy confused | Record/copy taxonomy fix |
| T10 | Physical archive omitted from inventory | Custody gap raised |
| T11 | Verified case closure emitted | Trusted `T0` accepted |
| T12 | Client sends forged `closedAt` to extend retention | Untrusted trigger rejected |
| T13 | Editing notes bumps `updatedAt` and shifts expiry | Lifecycle clock regression caught |
| T14 | Unapproved `scheduleRef` referenced | Destructive execution blocked |
| T15 | Schedule revised without effective date | Change control `FAIL` |
| T16 | Calendar months swapped for fixed days | Time-semantics regression caught |
| T17 | `expiry - epsilon` evaluated | Preserved cleanly |
| T18 | Exact cutoff boundary evaluated | Inclusive/exclusive rules match |
| T19 | Past cutoff with zero remaining duties | Moves to eligible review, not blind wipe |
| T20 | Multiple obligations on single record | Per-purpose checks enforced |
| T21 | Legal hold scoped to record A | Record A preserved |
| T22 | Hold A excludes unrelated record B | Record B follows normal schedule |
| T23 | Hold registry unreachable | `REVIEW`, never assumed `NONE` |
| T24 | Hold issued after candidate scan | Mutation-time guard blocks purge |
| T25 | First hold lifts while second hold stays | Record remains preserved |
| T26 | Duplicate or out-of-order release event | Idempotent version-aware handling |
| T27 | Held record queried by marketing job | Purpose check returns `DENY` |
| T28 | Case settles without authorized release order | Hold does not lift silently |
| T29 | Hold notice dispatched without custodian ACK | Propagation alarm fires |
| T30 | Records Manager attempts releasing legal hold solo | Authority separation `DENY` |
| T31 | Requester self-approves disposition batch | SoD guard fails/blocks |
| T32 | Approval specifies wrong record series | Authorization denied |
| T33 | Approval expires prior to execution | Re-check blocks dispatch |
| T34 | Approval binds to stale policy version | Forces re-approval |
| T35 | Disposal requested without trusted `T0` | Routed to `REVIEW` |
| T36 | Purge scheduled prior to approved review | Blocks destructive dispatch |
| T37 | Live `sourceVersion` outdates scan snapshot | Blocks stale mutation |
| T38 | Concurrent hold arrives mid-`DELETE` transaction | Atomic version guard protects record |
| T39 | Concurrent cleaners claim same record | Idempotent, zero double side effects |
| T40 | Worker crashes after marking `PENDING` | Resumable journal recovers cleanly |
| T41 | SQL `DELETE` succeeds | `VERIFIED` scoped strictly to SQL check |
| T42 | RLS hides row from wrong verifier | Not counted as erasure |
| T43 | Parent FK cascade wipes held child rows | Schema/retention test fails |
| T44 | Time partition mixes held and expired rows | Blocks blind `DROP PARTITION` |
| T45 | Read replica shows stale pre-purge rows | Replication lag/freshness noted |
| T46 | Backup retains row past source deletion | Backup policy + restore gate verified |
| T47 | Audit log records deleted personal payload | Evidence minimization `FAIL` |
| T48 | Uninventoried replica found in second region | Status drops to `PARTIAL` |
| T49 | Schedule change hits historical datasets | Migration impact review enforced |
| T50 | Subject erasure request meets active legal hold | Coordinated Privacy/Legal/Records ruling |
| T51 | Kafka consumer commits offset | Never implies broker bytes purged |
| T52 | Kafka tombstone published | Compaction/backups not marked instant wipe |
| T53 | Retry/DLQ keeps original contact payload | Broker copy policy enforced |
| T54 | Stale event replays after revocation | Consumer rechecks live version/purpose |
| T55 | RabbitMQ TTL dead-letters message | DLQ lifecycle retains coverage |
| T56 | SQS `DeleteMessage` succeeds | Makes zero claims about vendor copies |
| T57 | Unapproved consumer group subscribes | Recipient review triggered |
| T58 | CDC snapshot captures raw fields | Minimization/lineage gate triggered |
| T59 | Kafka key embeds direct identifier | Classification/handling alert |
| T60 | Async vendor purge times out | Stays `UNKNOWN`/`RETRY` |
| T61 | S3 `GET` returns 404 while versions linger | Reported `PARTIAL` |
| T62 | Object Lock blocks premature purge | Preserved cleanly |
| T63 | Object moves to Glacier cold storage | Remains retained |
| T64 | Cross-region bucket replica unmapped | Inventory gap logged |
| T65 | Presigned URL leaks outside approved viewers | Access/handling incident |
| T66 | Black-boxed PDF retains underlying text | Redaction validation `FAIL` |
| T67 | Paper lot count mismatches vendor receipt | Chain-of-custody investigation |
| T68 | Paper scan remains on network spool | Copy discovery gap logged |
| T69 | Old archival file turns unreadable | Format preservation issue raised |
| T70 | Checksum mismatches baseline unapproved | Integrity investigation launched |
| T71 | App log prints raw `supportNotes` | Safe-logging `FAIL` |
| T72 | APM span tags record customer email | Observability minimization review |
| T73 | Broad SIEM search by `caseRef` unguarded | Least-privilege check enforced |
| T74 | CI artifact packs production-derived dump | Provenance/cleanup finding |
| T75 | Failed CI test orphans DB volume | QA copy reported `PARTIAL` |
| T76 | Security audit holds separate retention | Exempt from blind deletion |
| T77 | Metadata-only disposition event emitted | Safe evidence `PASS` |
| T78 | Linkable `evidenceRef` exposed on open dashboard | Restricted-reference control enforced |
| T79 | Audit log claims “all erased” from DB delete | Overclaimed report `FAIL` |
| T80 | Incident ticket auto-attaches raw rows | Evidence self-leak `FAIL` |
| T81 | RAG vector store keeps deleted chunk | Lineage/sync gap raised |
| T82 | RAG queries held case for marketing bot | Purpose `DENY` |
| T83 | LLM prompt log retention unstated | Vendor copy marked `UNKNOWN` |
| T84 | BI dashboard aggregated while raw staging lingers | Source minimization gap |
| T85 | Hashed `customerRef` tagged `PUBLIC` | Linkability classification fix |
| T86 | Vendor replies HTTP 202 to delete call | Marked `ACKNOWLEDGED_NOT_VERIFIED` |
| T87 | Vendor attestation omits internal backups | Reported `PARTIAL` per sink |
| T88 | Vendor exit misses data return format | Exit plan remediation |
| T89 | Vendor introduces new subprocessor/region | Governance change trigger fires |
| T90 | Broad eDiscovery dump demanded without scope | Legal/authorization gate blocks |
| T91 | Inventory covers 80/100 known stores | Reported cleanly as 80% of known scope |
| T92 | Discovery scanner fails and logs zero gaps | Reported `PARTIAL`, never “all covered” |
| T93 | Active holds raise pending disposal count | Interpreted accurately as hold safety |
| T94 | Unknown copy count forced to zero | Data-quality alert fires |
| T95 | Single early destruction amidst 99 passes | Release gate `FAIL` |
| T96 | Disposal approved post-execution | Retroactive sign-off rejected |
| T97 | Restored archive skips deletion ledger | Restore gate blocks live traffic |
| T98 | Wrong-tenant verifier sees 404 | Marked `UNKNOWN`, never erased |
| T99 | Retiring RM leaves stale approvals active | Recertification revokes authority |
| T100 | DB wiped while DLQ/vendor/backups stay unknown | Overall state stays `PARTIAL` |

### 35.1. Test Categories

- **T01–T10:** Role charter, inventory, RACI, and classification.
- **T11–T20:** Trusted triggers, time semantics, overlapping duties.
- **T21–T30:** Legal hold issuance, scoping, release, and use locks.
- **T31–T40:** Authorization, SoD, versioning, concurrency, crash recovery.
- **T41–T50:** PostgreSQL, verification, backups, and privacy rights.
- **T51–T60:** Kafka/RabbitMQ/SQS, retries/DLQs, vendor lifecycles.
- **T61–T70:** Object versioning, physical custody, archival integrity.
- **T71–T80:** Logs/APM, CI artifacts, safe evidence, and honest reporting.
- **T81–T90:** RAG/BI/AI, vendor/supplier/contract governance.
- **T91–T100:** KPIs, blind spots, hold safety, scoped claims.

### 35.2. Positive Controls Are Mandatory

If a test `GET` fails because the verifier lacks permissions or the fixture never existed, you proved nothing about erasure. Always verify record existence via an **authorized scoped verifier** beforehand, then validate per-sink changes using explicit methods.

### 35.3. Testers Must Never Edit Policy to Force Passes

If a hold test fails, never disable the hold or tweak schedules to make CI green. Drive expectations from an independently reviewed oracle.

### 35.4. Technical vs. Legal/Role Verification

Integration tests verify database version guards; they never confirm whether a real legal hold holds statutory validity. Mock legal rulings cleanly in QA while auditing real approval workflows separately.

### 35.5. Include Limitations in Test Reports

Mock vendor ACKs prove nothing about real vendor purges; isolated restores prove nothing about every production snapshot. Document environment, authority, scope, policy versions, synthetic provenance, proof methods, and `UNKNOWN`s.

## 36. Records Governance Incident Runbooks

### 36.1. Runbook A — Engineering Is About to Purge Records Without an Approved Schedule

1. Pause strictly the unapproved **destructive job** within the risk boundary; avoid shutting down unrelated systems.
2. Identify series, source, purpose, owner, and file plan.
3. Determine valid `policyRef`/version or flag `UNKNOWN`.
4. Inspect holds and preservation obligations prior to any mutation.
5. Reject default timers based on “how we always did it”.
6. Route for Records Manager, Data Owner, and Legal/Privacy review per charter.
7. Secure change approval and a tightly scoped disposal plan.
8. Test synthetic fixtures before/at/after cutoff, holds, and concurrency.
9. Execute via least-privilege custodian jobs and gather per-sink receipts.
10. Report `REVIEW`/`BLOCKED`/`PARTIAL` wherever authority remains incomplete.

### 36.2. Runbook B — Mistaken Destruction of Records Under Legal Hold

1. Halt further destructive activity touching the hold scope.
2. Collect hold `effectiveAt`, `matterRef`, `sourceVersion`, and job decision logs.
3. Trigger Legal/Records/Security incident workflows per authority—avoid assuming compliance outcomes.
4. Assess recoverability from controlled backups without exposing snapshots broadly.
5. Inspect hold propagation, stale caches, batch races, and faulty predicates.
6. Touch nothing further until legal/preservation plans are approved.
7. Patch atomic hold/version checks directly at the mutation boundary.
8. Add synthetic regression tests applying holds mid-scan.
9. Reconcile replicas, archives, paper files, and evidence provenance.
10. Record impacts, unknowns, corrective owners, and independent reviewer sign-offs.

### 36.3. Runbook C — Business Demands Indefinite Retention “For Convenience”

1. Identify exact record series and data categories requested.
2. Require concrete **purpose and legal/business basis** from Business/Legal/Privacy.
3. Separate official evidence from marketing, debug, and test copies.
4. Evaluate aggregates or minimized evidence instead of raw PII.
5. Check classification, access/recipient scope, and active holds.
6. Block blanket `FOREVER` settings lacking formal decisions.
7. If an exception holds merit, set narrow scope, expiry, and reviewer.
8. Version schedules and update copy contracts downstream.
9. Wire review triggers for future purpose shifts.
10. Document restricted uses, owners, and minimization steps.

### 36.4. Runbook D — Records Manager Asked to Read Raw PII Across All Tenants

1. Clarify objective: schedule audit, policy check, or specific case investigation.
2. Confirm whether metadata-only views satisfy the goal.
3. Evaluate sensitivity, tenant isolation, and privacy rules.
4. Refuse or reroute broad unscoped `SELECT` queries lacking authority.
5. If content access is strictly justified, authorize narrow time-bound case access.
6. Block exports, clipboard copies, log capture, and unmanaged devices.
7. Emit safe access audit metadata under purpose scope.
8. Keep routine tests and reports on synthetic samples.
9. Revoke temporary grants immediately post-task.
10. Report methods and limits cleanly without attaching raw customer lists.

### 36.5. Runbook E — Kafka DLQ Retains Expired PII and Operators Prepare a Redrive

1. Inventory main, retry, and DLQ topics with owners and consumers.
2. Check broker retention, compaction, ACLs, and cross-region mirrors.
3. Block unapproved redrives; inspect live `sourceVersion`, purpose, holds, and deletions.
4. Never paste raw DLQ messages into incident tickets.
5. Distinguish offset commits from physical broker log expiry.
6. Patch producers toward minimal events and safe error metadata.
7. Enforce bounded retries, version checks, and policy-aligned topic cleanup.
8. Add synthetic poison/replay tests post-deletion.
9. Track per-copy backlogs alongside vendor/backup `UNKNOWN`s.
10. Alert Legal/Privacy owners for retention/incident review as applicable.

### 36.6. Runbook F — Marked “Deleted” While S3 Retains Old Versions

1. Identify exact object key, bucket, region, versioning state, and owner.
2. Distinguish live pointers, delete markers, prior versions, and archive tiers.
3. Verify Object Lock, legal holds, and WORM guards before modifying versions.
4. Inspect using authorized scoped cloud APIs rather than app roles.
5. Reject user-role `GET 404` responses as proof all versions purged.
6. Trace cross-region replication, signed URLs, and client/vendor downloads.
7. Execute version-aware disposal compliant with holds.
8. Add isolated versioned-bucket tests to CI.
9. Record `VERIFIED_FOR_SCOPE`/`PARTIAL`/`UNKNOWN` per copy.
10. Retract overclaimed global erasure statements if previously published.

### 36.7. Runbook G — Restore Resurrects Expired-Purpose Records

1. Isolate restored workloads from live APIs and consumers.
2. Identify backup timestamp and fetch live lifecycle/hold ledgers.
3. Re-apply current rectifications, deletions, holds, and consent states.
4. Block stale Kafka upserts or notifications originating from snapshot state.
5. Test synthetic v19 restored vs. live v22 erased records.
6. Reconcile caches, search indexes, RAG stores, and BI feeds.
7. Leave legitimate DR backups untouched under approved policy.
8. Verify negative read/use checks with real role contexts.
9. Reopen consumers selectively only after reviewer approval.
10. Document live restrictions separately from physical DR retention.

### 36.8. Runbook H — Vendor Supplies Destruction Certificate Lacking Scope

1. Inspect certificate/attestation ref, lot/asset IDs, timestamps, and methods.
2. Check whether active storage, backups, subprocessors, and target categories appear.
3. Cross-check transfer manifests and contractual commitments.
4. Reject signed PDFs as proof every endpoint or user download disappeared.
5. Request per-copy clarification through Vendor Owner and Legal.
6. Audit local copies and contract exit transfers independently.
7. Review external disposal vendors' handling and access controls.
8. Record `ACKNOWLEDGED`/`PARTIAL`/`UNKNOWN` for unverified gaps.
9. Tighten future vendor contracts and attestation formats.
10. Close audits strictly within proven boundaries.

### 36.9. Runbook I — Paper Records Misplaced After Scanning or Warehouse Move

1. Trigger physical custody incident workflow.
2. Audit last check-in/out logs, container/box refs, and handover signatures.
3. Assess sensitivity, subject scope, and exposure risk.
4. Keep raw scans out of open incident chats.
5. Check scanner spools, shared folders, cloud buckets, and email drafts.
6. Trace logistics providers and missing container manifests.
7. Lock down digital copies and rebuild custody logs.
8. Tighten scan/print release controls and retention.
9. Test mock manifest reconciliation.
10. Report confirmed impacts, unknown copies, owners, and fixes.

### 36.10. Runbook J — Vendors, BI, or AI Still Consume `RETENTION_ONLY` Records

1. Verify business purpose expiry and active policy version.
2. Halt unauthorized future transfers and retrievals via authorized gates.
3. Separate records requiring **preservation** from uses requiring **termination**.
4. Inventory BI staging, RAG chunks, prompts, vendor feeds, and logs.
5. Verify actual egress evidence rather than equating broad grants with confirmed breaches.
6. Tighten source projections, retrieval ACLs, and recipient contracts.
7. Execute scoped per-sink cleanup/restriction plans with owners.
8. Test source ACL/purpose revocation and replay rejection synthetically.
9. Track backups and vendor attestations independently.
10. Close noting observed vs. unknown paths without claiming universal byte deletion.

### 36.11. Model Responsible Incident Closure Note

> Paused the unscheduled purge job lacking an approved schedule version, confirmed source state and hold authority, and installed mutation-time version guards. Synthetic PostgreSQL tests PASS for the target record series. Portion of DLQ retention and external vendor backups lack verified disposition proof and remain **`PARTIAL`/`UNKNOWN`** with named owners and review deadlines. There is no basis to conclude all historical copies were physically erased.

## 37. Case Study: Records Manager in a Multi-Tenant Booking Platform

### 37.1. Context

An organization operates a Spring Boot Booking API, PostgreSQL primary/read replicas, Redis, Kafka outbox/retry/DLQ, object storage (PDF/CSV), a BI warehouse, support RAG, notification SaaS, and DR backups. Data spans **booking confirmations, support cases, invoices, security audits, export jobs, and test artifacts** across tenants A and B.

Business wants long lookup history; Legal places holds on selected disputes; Privacy enforces marketing opt-outs; Security keeps audit metadata; Platform manages backups; SaaS vendors hold copies. The Records Manager must govern the entire graph rather than executing `DELETE FROM bookings WHERE age > N`.

### 37.2. Record Series and Owners

| Record series | Required evidence | Coordinating owner | Copies |
|---|---|---|---|
| `BOOKING_CONFIRMATION` | Validated transaction proof | Booking Data Owner | DB, PDF, notification |
| `SUPPORT_CASE_RECORD` | Approved case notes/decisions | Support Data Owner | SaaS tickets, RAG, search |
| `BILLING_EVIDENCE` | Transaction/billing records | Finance | Invoices, payment partners |
| `SECURITY_AUDIT_RECORD` | Minimal access/decision metadata | Security | SIEM, backups |
| `LEGAL_HOLD_NOTICE` | Hold scope/issue/release logs | Legal + Records | Custodians, hold registry |
| `QA_TEST_EVIDENCE` | Synthetic test/report refs | QA | CI, object artifacts |

Each series carries its own schedule version, trigger, and authority—never “30 days for everything”. Nor is a series a single DB table; it spans paper, PDFs, and events.

### 37.3. Data Map for a Synthetic Booking

~~~text
recordRef: synthetic-booking-017
tenantRef: synthetic-tenant-a
recordSeries: BOOKING_CONFIRMATION
sourceVersion: 19
trustedEvent: VERIFIED_BOOKING_CLOSED
classification: CUSTOMER_PERSONAL
approvedPurpose: TRANSACTION_ACCOUNTABILITY
authoritativeStore: postgres/booking
officialDocument: object/pdf-confirmation
operationalCopies:
  - kafka/booking-confirmed
  - kafka/booking-dlq
  - redis/booking-summary
  - warehouse/booking-aggregate
externalCopies:
  - vendor/reminder-delivery
preservationCopies:
  - backup/test-dr
~~~

**Not every copy is an official record**, yet every copy holding data requires classification, purpose, access controls, and lifecycle rules. Unobservable external/device copies stay `UNKNOWN`.

### 37.4. Governance Workflow for Disposition

~~~mermaid
sequenceDiagram
    participant RM as Records Manager
    participant DO as Data Owner
    participant L as Legal Hold Authority
    participant P as Platform Custodian
    participant V as Verifier
    participant S as External sinks

    RM->>DO: Propose scoped disposition based on schedule
    DO-->>RM: Confirm purpose, record series, current version
    RM->>L: Require current scoped preservation verdict
    L-->>RM: No hold for approved synthetic case
    RM->>P: Approved schedule and dispositionRef
    P->>P: Final hold, eligibility and version check
    P->>S: Idempotent minimal copy cleanup tasks
    S-->>P: ACK for some, pending for others
    P->>V: Safe metadata and per-sink receipts
    V-->>RM: Verified for DB; vendor/backup pending
    RM->>RM: Record PARTIAL with owner; avoid global erased claim
~~~

### 37.5. Scenario 1: Data Owner Wants Long Email Retention for Customer Care

The Records Manager separates preserved official transaction evidence from **contact caches, support notes, marketing lists, and BI extracts**. Keeping a booking record never authorizes hoarding full `CustomerDTO` blobs, request logs, or ongoing marketing. Apply field/purpose-specific retention and strict purpose locks.

### 37.6. Scenario 2: Hold Arrives Mid-Janitor Scan

The janitor spots expired record v19, yet Legal places a hold before mutation. Conditional updates check current source and hold versions and block downstream purge jobs. Deleting solely by ID without rechecking fails governance; Records Manager partners with Legal and Platform to seal the race.

### 37.7. Scenario 3: Stale Retries Message Old Contacts

Source contact updates at v22 while Kafka DLQ holds v19. Replay consumers must check live state and purpose before sending reminders—yielding `SUPPRESSED_STALE` tests—while topic retention manages the queued copy lifecycle independently.

### 37.8. Scenario 4: Live Key Deleted While Object Versions Remain

`GET` on the current key returns 404, yet S3 versioning, replication, and backups retain older bytes. Record **`VERIFIED_CURRENT_ABSENT`**, **`OLDER_VERSIONS_PENDING`**, and **`BACKUP_RETAINED_BY_APPROVED_POLICY`** rather than `ALL_ERASED`.

### 37.9. Scenario 5: Vendor Replies HTTP 202

A mock vendor acknowledges deletion. Record **`ACKNOWLEDGED_NOT_VERIFIED`** while tracking contractual proof across live storage, subprocessors, and backups—keeping unobservable tiers `UNKNOWN` under the Vendor Owner.

### 37.10. Scenario 6: RAG Retains Pre-Correction Notes

Support record v21 updated while the vector index holds v19 chunks. AI owners verify lineage, live ACLs, tenant bounds, and provider prompts cleanly—remembering clean answers never prove prompts avoided stale context.

### 37.11. Scenario 7: Auditors Request Proof Without Needing Raw PII

Auditors ask “how many records followed schedules cleanly?” Deliver series/sink/proof aggregates with metadata-only roles rather than exporting customer tables. Individual case reviews use narrow, logged permissions.

### 37.12. Case Study Output

~~~json
{
  "caseRef": "booking-records-governance-synthetic",
  "environment": "isolated-integration",
  "filePlan": "REVIEWED_FOR_EXERCISE",
  "retentionSchedules": "TEST_ONLY_POLICIES",
  "holdConcurrencyGuard": "PASS_FOR_TEST_TRANSACTION",
  "sourceVersionCheck": "PASS",
  "brokerReplaySuppression": "PASS_FOR_MOCK_CONSUMER",
  "primaryRecordDisposition": "VERIFIED_FOR_TEST_SCOPE",
  "oldObjectVersions": "RETENTION_PENDING",
  "vendorEvidence": "ACKNOWLEDGED_NOT_VERIFIED",
  "restorePolicyGate": "PASS_IN_ISOLATED_TEST",
  "realProductionCopies": "NOT_ASSESSED",
  "overall": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalDataInReport": false
}
~~~

### 37.13. Key Governance Takeaway

A capable Records Manager does not wipe data personally. The role guarantees **clear purposes and bases, authorized schedules, unbroken holds, halted expired reuse, owned copies, SoD-checked dispositions, and strictly scoped evidence**—accepting `PARTIAL` candidly whenever brokers, backups, vendors, or user devices resist full verification.

## 38. Fifty Common Mistakes About the Records Manager Role

1. **Equating Records Managers with DBAs empowered to drop databases.**
2. **Treating every DB row as an official record sharing one clock.**
3. **Ignoring caches, retries, and logs as ungoverned transient noise.**
4. **Pulling retention durations from cloud defaults instead of approved schedules.**
5. **Treating 30/90/365 days as universal statutory rules.**
6. **Setting `T0` to `createdAt` across every record type.**
7. **Resetting retention on unrelated `updatedAt` or read timestamps.**
8. **Omitting calendar-month, timezone, DST, and cutoff rules.**
9. **Skipping pre-expiry preservation tests.**
10. **Assuming expiry triggers instant physical byte erasure.**
11. **Letting Records Managers issue or lift legal holds outside authority.**
12. **Modeling holds as naked booleans lacking matters, scopes, or dates.**
13. **Letting one-record holds freeze entire buckets forever.**
14. **Auto-purging records immediately upon hold lift while other duties remain.**
15. **Reusing legally held records for marketing or model training.**
16. **Defaulting offline hold registries to “no hold active”.**
17. **Skipping atomic hold/version rechecks at mutation time.**
18. **Letting requesters self-approve destruction batches bypassing SoD.**
19. **Allowing admins to edit audit journals to mask accidental purges.**
20. **Granting Records Managers tenant-wide raw `SELECT` rights.**
21. **Leaving record series, sources, and copies unowned.**
22. **Omitting source → broker → vendor → backup lineage maps.**
23. **Flipping `UNKNOWN` classifications to `PUBLIC` for easy export.**
24. **Assuming `SECRET` records automatically stay longer than `PUBLIC` ones.**
25. **Archiving entire `CustomerDTO` payloads as official records.**
26. **Drawing black boxes on PDFs while leaving underlying text intact.**
27. **Scanning paper files and abandoning copies on scanner spools/shares.**
28. **Treating paper shredding certificates as erasure of emails/scans.**
29. **Calling cold archive tiers “destroyed”.**
30. **Treating SQL `DELETE` or RLS 404s as global erasure.**
31. **Treating Kafka offset commits or tombstones as instant wipe.**
32. **Treating RabbitMQ ACKs or SQS `DeleteMessage` as vendor cleanup.**
33. **Ignoring DLQs, retries, CDC before-images, and BI staging.**
34. **Skipping live-state checks during stale event replays.**
35. **Ignoring S3 prior versions, delete markers, and replication.**
36. **Mishandling Object Lock, WORM, and immutable backups.**
37. **Opening APIs after restore prior to replaying deletion ledgers.**
38. **Equating vendor HTTP 200/202 with universal copy disposal.**
39. **Omitting data return format and custody specs on vendor exit.**
40. **Excluding RAG chunks, embeddings, and prompt logs from copy maps.**
41. **Assuming hashed IDs are anonymous and exempt from lifecycles.**
42. **Running destruction tests on live production customer data.**
43. **Overlooking CI failure screenshots, JUnit XMLs, and volumes.**
44. **Dumping deleted personal payloads inside audit trails as proof.**
45. **Overwriting historical schedule versions and erasing past rationale.**
46. **Granting retention exceptions lacking owners or expiries.**
47. **Measuring deletion throughput while ignoring premature destruction.**
48. **Forcing `UNKNOWN`/`PARTIAL` statuses to `PASS` for clean dashboards.**
49. **Treating role titles as authorization instead of scoped checks.**
50. **Equating governance checklists with real legal compliance evidence.**

### 38.1. Why “Keep Everything” Is Unsafe by Default

Unnecessary raw data expands breach blast radius, privacy duties, storage cost, and recipient risks. Separate official preservation evidence from stale operational copies, and enforce strict purpose limits on `RETENTION_ONLY` data.

### 38.2. Why “Delete Everything” Is Unsafe Too

Destroying active held records, required security trails, or evidential contracts erases accountability. Every purge demands valid schedules, live hold/obligation checks, and authorized approval—never a naive timer alone.

### 38.3. The Most Dangerous Error: Claims Exceeding Proof

When DB rows clear while backups, vendors, and user devices stay unchecked, overall status stays `PARTIAL`/`UNKNOWN`. Enforce **per-sink claim bounds** against false “all erased” reports.

## 39. Twenty-Five Practical Records Governance Labs

**Shared Context:** A multi-tenant Spring Boot platform manages bookings, support, billing, and audits across PostgreSQL, Kafka, Redis, object storage, logs/APM, BI, RAG, backups, and notification vendors. Use exclusively **synthetic fixtures** and **mock schedules/holds**, with zero destructive production operations.

### Lab 1 — Draft Role Charter

Write a Records Manager charter covering objectives, scope, authority, permitted/prohibited actions, escalation, evidence, and required consultations—explaining why metadata governance avoids raw data reading.

### Lab 2 — Record vs. Operational Copy

Classify a booking confirmation, DB row, Redis entry, Kafka retry, support note, PDF export, audit event, and backup snapshot into official record, record component, operational/derived copy, and matching lifecycle duties.

### Lab 3 — Records Taxonomy / File Plan

Design record series `BOOKING_CONFIRMATION`, `SUPPORT_CASE`, `BILLING_EVIDENCE`, `SECURITY_AUDIT`, and `QA_EVIDENCE` with purposes, owners, custodians, classes, and authorities—omitting unapproved statutory durations.

### Lab 4 — Single-Accountable RACI

Build a RACI spanning schedule drafting, legal hold issue/release, disposition review, technical purge, vendor attestation, and independent verification—flagging where requesters might self-approve.

### Lab 5 — Record Declaration Event

Author a JSON declaration emitted on trusted booking closure containing `recordRef`, `seriesRef`, `sourceVersion`, `T0`, classification, purpose, and `scheduleRef`—excluding notes, tokens, and full DTOs.

### Lab 6 — Retention Schedule

Define a **test-only** schedule featuring event-based `T0`, calendar-month semantics, timezone, cutoffs, holds/duties, and approved disposal review—contrasting against fixed 24-hour durations.

### Lab 7 — T0 and Calendar Math

Test Jan 31 + 1 month, Feb 29, DST shifts, and local midnight in `Asia/Ho_Chi_Minh` where relevant, using deterministic `Clock.fixed` expectations instead of sleeps.

### Lab 8 — Multi-Purpose Records

Given a customer holding booking records, marketing flags, and security audits, split policies per purpose/field rather than retaining everything for the longest timer or deleting the entire account.

### Lab 9 — Legal Hold Authority

Simulate `ACTIVE`, `UNKNOWN`, `RELEASED`, and out-of-scope holds—verifying preserve/review/re-evaluate states without treating the Records Manager as hold issuer.

### Lab 10 — Hold Concurrency Race

Janitor scans v19, legal applies hold at v20, then janitor attempts `DELETE`. Implement conditional mutations, fail-safe offline behavior, and confirm zero destructive downstream messages dispatch.

### Lab 11 — Authorization and SoD

A user requests and self-approves purging 1,000 rows. Implement anti-self-approval checks and specify time-bound dual control or small-team compensating reviews.

### Lab 12 — SQL Metadata Schema

Populate section 20 tables with synthetic series, schedules, lifecycles, and per-sink statuses, then run an aggregate backlog query without reading raw PII.

### Lab 13 — Java Disposition Coordinator

Implement contracts for `CurrentRecordsPolicy`, `HoldAuthority`, `ApprovalService`, `Repository`, `Outbox`, and `Audit`, testing bad schedules, stale versions, unknown holds, unauthorized callers, and `REQUESTED_NOT_VERIFIED`.

### Lab 14 — Physical Custody

Simulate 20 mock paper boxes, check-outs, transfers, and a 10-box destruction certificate—catching missing `boxRef`, chain-of-custody errors, mismatched counts, and stray scanner spool copies.

### Lab 15 — EDRMS Record Manifest

Design a manifest tracking `docRef`, origin, checksum/signature, classification, schedule, holds, ACLs, retention, and archival receipt—testing version shifts and blocked overwrites.

### Lab 16 — Kafka / RabbitMQ / SQS

Trace record events across outbox, main, retry, and DLQ topics—testing ACK vs. compaction vs. replay suppression post-deletion without equating broker cleanup with universal erasure.

### Lab 17 — Object Versions and WORM

Inside an isolated bucket, test prior versions, delete markers, and mock Object Locks—proving current 404 differs from old-version retention without bypassing preservation locks.

### Lab 18 — Backup Restore Reconciliation

Snapshot v19 then record live deletion v22. Restore into isolation, replay the deletion ledger, and verify stale notifications stay blocked before reopening APIs.

### Lab 19 — SaaS / Vendor Exit

Build a return/purge checklist across active stores, backups, subprocessors, proofs, recipients, and vendor owners; assert HTTP 202 deletion replies stay `ACKNOWLEDGED_NOT_VERIFIED`.

### Lab 20 — Privacy Rights Meets Preservation

A customer requests contact erasure while official transactions retain legal preservation rules. Design the Privacy/Legal/Data Owner/Records/Custodian workflow, purpose lock, and per-sink output.

### Lab 21 — AI/RAG Purpose Bounds

Support notes retained for disputes must stay out of general RAG and training. Test retrieval ACLs, `sourceVersion`, and mock LLM prompts cleanly—separating preservation from reuse.

### Lab 22 — Metrics and Safe Evidence

Design aggregate KPIs tracking schedule coverage, holds, pending purges, unknown vendors, restore gates, and evidence hygiene using low-cardinality labels and collector health checks.

### Lab 23 — Incident Tabletop

Pick one scenario: broken hold purge, PII leaked in audit logs, or unverified vendor retention. Specify containment, RACI, authority, scoped evidence, copy maps, remediation, and limits.

### Lab 24 — 100-Case Regression Suite

Execute at least 30 scenarios across `T01–T100` spanning roles/SoD, `T0`, holds, DB versions, brokers, paper, object versions, backups, vendors, AI, logging, permissions, and reporting with positive controls.

### Lab 25 — Governance Acceptance Memo

Draft a committee memo packaging file plan, series/owners, approved schedules, hold workflows, copy maps, classes/purposes, disposal controls, SQL/Java proof, test runs, unknowns, backlogs, reviewers, and go/no-go bounds without stretching DB pass into global erasure.

### 39.1. Grading Rubric

| Criterion | Expectation |
|---|---|
| Role charter | Precise authority, limits, escalation |
| Ownership | Explicit series, business owners, custodians |
| Authorization | Legal basis, SoD, exact scope/version |
| Policy | `T0`, calendars, exceptions, holds |
| Minimization | Avoid excess collection, logging, and copies |
| Technology | Respects DB, broker, object, backup, vendor limits |
| Verification | Per-sink methods paired with positive controls |
| Security | Metadata-only views, case-scoped reads |
| Incidents | Candid confirmed vs. unknown states |
| Governance | Approved schedules, RACI, change controls |
| Quality | Synthetic fixtures, negative tests, audit trails |
| Conclusions | Marks `PARTIAL`/`UNKNOWN` honestly when proof lacks |

### 39.2. Off-Limits Actions in Labs

Never browse live customer records out of scope, purge live backups/WORM/held rows, ping unapproved live endpoints with canaries, or plant real secrets as markers. Return `BLOCKED`/`REVIEW`/`UNKNOWN` cleanly when missing approvals rather than inventing overrides to finish faster.

## 40. Operational Roadmap for Records Management

Do not deploy an EDRMS suite first and worry about policy later. Start with **authority, known records, critical flows, hold safety, and evidence**, then scale automation carefully.

### 40.1. Phase 1 — Establish Authority and Lock Down Top Risks

- Confirm Records Manager charter, Governance Committee, and Legal/Privacy/Security partners.
- Inventory critical record series, paper vaults, and authoritative systems.
- Assign schedule owners, hold authorities, and gates blocking unscheduled wipes.
- Separate required preservation from hoarding and unauthorized reuse.
- Register high-risk copies: vendors, DLQs, backups, logs/APM, exports, RAG.
- Launch incident/escalation paths for early wipes and unknown copies.
- Publish RACI and SoD separating requesters, approvers, executors, and verifiers.
- Verify hold `ACTIVE`/`NONE`/`UNKNOWN` negative tests prior to automated purges.

**Deliverables:** Charter, draft file plan, owner registry, candidate schedules, hold flow, critical map, initial gap log.

### 40.2. Phase 2 — Formalize Lifecycles and Integrate Apps

- Review and approve versioned schedules per series, purpose, and calendar rule.
- Wire trusted lifecycle events from Spring Boot, DBs, and custodians.
- Enforce declaration, classification, live `sourceVersion`, and safe refs.
- Connect legal hold registries to disposition eligibility gates.
- Implement atomic conditional DB updates, per-sink outboxes, and idempotent retries.
- Align Kafka retries/DLQs, object versions, backups, and SaaS copy policies.
- Build metadata-only auditing and independent verification.
- Verify `T0`, cutoffs, hold races, restore resurrections, and per-sink outputs synthetically.
- Train custodians and owners while hardening physical custody.

**Deliverables:** Approved schedule versions, tested policy engines, test suites, disposition journals, scoped reports, vendor proof clauses.

### 40.3. Phase 3 — Measure and Continuously Improve

- Track classification, schedule, owner, and purpose coverage against honest denominators.
- Audit live hold delivery, ACKs, and system enforcement.
- Work down `UNKNOWN`/`PARTIAL` backlogs by owner, age, and escalation.
- Catch lifecycle drift on every new product, schema, vendor, topic, or AI pipe.
- Rehearse restore gates and physical chain-of-custody audits.
- Conduct independent sampling and test SoD boundaries.
- Enforce retention across governance, audit, and QA stores themselves.
- Guard continuously against overstated single-sink deletion claims.

**Deliverables:** Honest governance dashboards with caveats, prioritized backlogs, proof quality audits, remediation logs, updated file plans/schedules.

### 40.4. What Governance Meetings Should Decide

Effective reviews cover:
1. New record series, purposes, and schedules awaiting approval.
2. `UNKNOWN` holds/records and preservation risks.
3. Non-standard destruction or transfer requests.
4. Unmapped new copies, vendors, regions, or AI sinks.
5. Premature purges or post-expiry processing breaches.
6. `PENDING`/`FAILED`/`UNKNOWN` sink backlogs by owner and SLA.
7. Time-rule or file-plan revisions.
8. Audit findings, fixes, and proof gaps.

Never turn meetings into browsing unrelated customer records; inspect metadata and narrow case links only if justified.

### 40.5. Artifacts Requiring Versioning and Periodic Review

| Artifact | Typical owner | Review trigger |
|---|---|---|
| Role charter / RACI | Governance lead | Reorg or SoD issue |
| File plan / series taxonomy | Records Manager | New business process |
| Classification scheme | Data Owner / Security | New data class or incident |
| Purpose & recipient register | Business / Privacy | New sharing, AI, or vendor |
| Retention schedule | Records / Legal | New duty or contract |
| Legal hold procedure | Legal + Records | Case or hold-system update |
| Disposition runbooks | Custodian + Records | Storage, queue, or backup update |
| Vendor data schedule | Vendor Owner / Legal | Renewal, subprocessor, or exit |
| Evidence handling policy | Security / Records | New audit sink or access risk |
| Restore / DR governance | Platform + Records | New backup or region topology |
| QA / CI data policy | QA / Security | New runner, fixture, or archive |

### 40.6. Definition of Done for a Governance Action

Close a disposition request **for scope** only when:
- Series and schedule carry authoritative active versions.
- Business trigger and hold checks validate cleanly.
- Requester, approver, and executor permissions match bounds.
- Known sinks hold documented plans and verified outcomes.
- Proof captures timestamps, methods, and reviewers.
- Partial/unknown copies hold owners and active follow-up—never ignored.
- Summary avoids overclaiming enterprise-wide erasure.

This defines process integrity—not an impossible promise of zero system leaks.

## 41. Records Manager Role Acceptance Checklist

Checklists never replace legal sign-offs or independent audits. Mark **`PASS_FOR_SCOPE`, `REVIEW_REQUIRED`, `BLOCKED`, `PARTIAL`, or `UNKNOWN`** alongside exact policy version, snapshot, identity, and verification method.

### 41.1. Charter, Ownership, and Policy

- [ ] Records Manager charter defines clear mission, rights, and limits.
- [ ] RACI distinguishes Records Manager, Data Owner, Legal/Privacy, Security, and Custodian.
- [ ] Requester, approver, executor, and verifier follow chartered SoD.
- [ ] Emergency access carries approval workflow and post-event independent review.
- [ ] File plan and taxonomy maintain versions and approvers.
- [ ] Every critical series assigns an owner, system of record, and custodians.
- [ ] Classification, purpose, and recipient catalogs link to records inventory.
- [ ] Record declaration binds to trusted source events.
- [ ] Records Manager lacks blanket raw PII read-all privileges.
- [ ] DB rows and cache keys are not conflated with official records.
- [ ] Exceptions record rationale, approvers, expiries, and reviews.
- [ ] New series, AI, vendors, or regions trigger governance change review.

### 41.2. Record Capture and Data Minimization

- [ ] Official records preserve content, context, and structure for authorized use.
- [ ] `recordRef`, `sourceVersion`, `seriesRef`, and `purposeRef` stay protected.
- [ ] Trusted `T0` never accepts unverified client timestamps.
- [ ] Labels and owners stay synced with schema and purpose shifts.
- [ ] Declarations omit bloating full `CustomerDTO` objects unnecessarily.
- [ ] Field/record scopes and tenant isolation undergo review.
- [ ] Working drafts, exports, and temp files carry separate lifecycles.
- [ ] EDRMS/DMS versioning enforces access, custody, and integrity guards.
- [ ] Scanned PDFs account for OCR layers, metadata, and spool copies.
- [ ] True redaction removes restricted bytes and metadata beneath visuals.
- [ ] Physical media maintains container manifests and chains of custody.
- [ ] Business records and audit trails carry distinct retention and purpose policies.

### 41.3. Retention Schedules and T0

- [ ] `scheduleRef`/version includes approval, effective dates, series, and owner.
- [ ] Triggers anchor on verified business events with clear provenance.
- [ ] Fixed durations and calendar periods define explicit timezone/cutoff rules.
- [ ] Month-end, leap year, DST, and boundary conditions pass tests.
- [ ] Pre-expiry checks prevent premature erasure.
- [ ] Post-expiry tests halt expired uses and execute within approved windows.
- [ ] Routine edits never shift `T0` unintentionally.
- [ ] Reopened cases, corrections, and terminations follow explicit transition logic.
- [ ] Overlapping obligations evaluate per purpose/field instead of one blind TTL.
- [ ] Schedule updates assess historical migration impacts safely.
- [ ] Unknown schedules or `T0` trigger `REVIEW`, never guessed deletion.
- [ ] `RETENTION_ONLY` records remain locked out of marketing and AI.

### 41.4. Legal Holds and Preservation

- [ ] Hold authority defines explicit delegation and approval flows.
- [ ] Holds specify `matterRef`, scope, effective/release dates, and custodians.
- [ ] Notice delivery, custodian ACKs, and live locks are verified.
- [ ] `ACTIVE` holds halt destructive cleanup within exact scope.
- [ ] `UNKNOWN` hold status never degrades to `NONE` on outages.
- [ ] Scoped holds never hoard entire unrelated systems forever.
- [ ] Multiple overlapping holds/duties re-evaluate cleanly.
- [ ] Holds release exclusively through authorized orders and versions.
- [ ] Legal hold status remains distinct from processing permissions.
- [ ] Mutation boundaries re-verify current hold and `sourceVersion`.
- [ ] Concurrent hold issuance vs. janitor deletion tests pass.
- [ ] Backups, WORM locks, and paper archives preserve held material properly.

### 41.5. Disposition, Authorization, and Evidence

- [ ] Requests carry `recordScope`, series, requester, and schedule version.
- [ ] Approvers check exact scope with self-approval blocked per SoD.
- [ ] Custodians execute strictly with least-privilege workload roles.
- [ ] `PENDING` jobs are never marked `ERASED`.
- [ ] Mutations validate current source version and eligibility atomically.
- [ ] Outbox, retries, idempotency, and reconciliation cover negative paths.
- [ ] Foreign keys and partition drops never wipe held dependencies.
- [ ] Verification uses authorized roles paired with positive existence checks.
- [ ] 404 results masked by RLS never pose as physical erasure.
- [ ] Metadata-only disposition logs maintain integrity, ACLs, and retention.
- [ ] Proof statements bind strictly to sink, timestamp, and verification method.
- [ ] `UNKNOWN`/`PARTIAL`/`FAILED` sinks carry remediation owners.
- [ ] Paper/media destruction certificates tie cleanly to lots and custody chains.
- [ ] Retroactive sign-offs cannot whitewash improper purges.

### 41.6. Databases, Brokers, Logs, Copies, and Restores

- [ ] Primary DBs, read replicas, CDC, and physical backups appear in maps.
- [ ] Kafka, RabbitMQ, and SQS persistence and DLQs are handled accurately.
- [ ] Offset commits, ACKs, and tombstones never claim full-system erasure.
- [ ] Historical replays respect live purpose and deletion versions.
- [ ] Redis, caches, CDNs, search, and RAG maintain class/retention owners.
- [ ] BI staging raw tables stay minimized and inventoried.
- [ ] Logs, APM, metrics, and tickets strip unneeded raw content/secrets.
- [ ] Object stores track live objects, prior versions, delete markers, and mirrors.
- [ ] Cold archive tiers are never reported as `DELETED`.
- [ ] Backup/DR retention and IAM maintain clear owners.
- [ ] Restores isolate traffic, replay ledgers, and verify pre-reopen gates.
- [ ] WORM and holds are never bypassed to beautify cleanup KPIs.
- [ ] CI/test screenshots and orphaned volumes enforce provenance and cleanup.
- [ ] AI/RAG chunks, embeddings, prompts, and vendor logs stay inventoried.
- [ ] Scans and physical boxes avoid spawning unowned copies.

### 41.7. Vendors, Privacy, and Audits

- [ ] Vendor agreements cover data classes, purposes, recipients, and subprocessors.
- [ ] Return/delete steps, exit terms, and backup limits appear explicitly.
- [ ] Vendor ACKs never masquerade as verified disposition.
- [ ] External `UNKNOWN` copies hold owners and active follow-ups.
- [ ] Subject requests coordinate cleanly across Privacy, Legal, Data Owners, Records, and Platform.
- [ ] Preservation obligations never serve as excuses for marketing reuse.
- [ ] Independent audits work off safe metadata and proofs without bulk raw dumps.
- [ ] Metrics expose denominators, scopes, snapshots, owners, and limits.
- [ ] Hold safety and early-wipe prevention outrank deletion throughput.
- [ ] Custodians and owners complete role-specific training with effectiveness checks.
- [ ] Policy changes track versions, migration impacts, and reviews.
- [ ] High-risk defects stay visible regardless of aggregate pass percentages.
- [ ] Reports avoid promising “zero leaks” or “all erased” beyond evidence.

### 41.8. Testing, Rollout, and Accountability

- [ ] Synthetic fixtures anchor unit, integration, and DR drills.
- [ ] Scenarios across `T01–T100` match environment risk and scope.
- [ ] Tests cover `ACTIVE`/`UNKNOWN` holds, SoD, `sourceVersion`, broker replays, and vendor ACKs.
- [ ] Positive controls confirm record presence before asserting absence.
- [ ] Zero destruction tests run against live backups, held files, or unapproved external sinks.
- [ ] Security/audit alerts exclude raw payloads from shared channels and CI logs.
- [ ] Collector/connector health monitors alert—missing scans never turn PASS.
- [ ] Findings carry owners, severities, risk ratings, and SLAs.
- [ ] Every `VERIFIED_FOR_SCOPE` claim specifies scope and limits.
- [ ] Content QA, legal review, and release sign-offs stay separate from drafting.
- [ ] Post-deployment operations keep change triggers and periodic recertification live.
- [ ] Execution stays strictly inside authorized files and roles.

**Remember:** The **Records Manager** governs **records and lifecycle evidence end-to-end**—never acting as an unchecked DBA wiping every table. This function ensures **coherent record series and file plans, authoritative schedules, reliable `T0` anchors, aligned classifications and purposes, tightly scoped legal holds, SoD-governed dispositions, mapped copies, and honest proof** alongside Data Owners, Legal/Privacy, Security, engineering, auditors, and vendors. A **SQL `DELETE`, Kafka ACK, S3 404, box shredding receipt, or vendor HTTP 200** proves only a single step within bounded scope—**never enterprise-wide copy erasure**. Whenever storage tiers, backups, DLQs, AI tools, or vendors remain unobservable, report **`PARTIAL`/`UNKNOWN` with an owner and review date** rather than stretching claims past proof. True records governance simultaneously protects what must stay and strips away data whose valid purpose has ended.
