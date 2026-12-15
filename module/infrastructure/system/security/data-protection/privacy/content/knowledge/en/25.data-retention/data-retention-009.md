# Synchronizing Retention Policies Across Systems

## 1. The problem: deleted in the primary system, yet data remains everywhere

An online learning platform stipulates that **learning progress** may only be kept for a period appropriate to the purpose of delivering the service and applicable obligations. A learner closes their account, and data in the primary database is processed according to policy, yet:

- **The data warehouse** continues retaining old learning events.
- **The search index** still returns results from a profile that is no longer permitted to be used.
- **Cache/CDN** still holds responses tied to the account.
- **Queues and dead-letter queues** contain messages that will be processed when a worker restarts.
- **Backups/snapshots** are capable of restoring data from a point in time before deletion.
- **The email processor** still keeps recipient lists and delivery history.
- **The error tracker** has logs containing email addresses or form contents.
- **The feature store/AI** still holds labels and embeddings linked to the learner.
- **CSV reports** previously exported to the operations team have not been handled.

If a retention period is applied only to a single source database table, the retention policy will not be enforced across the lifecycle. **Synchronizing retention policies across systems** is the capability of ensuring **each data instance and processing flow** applies the duration, start milestone, purpose, valid exceptions, access level, and expiration action consistently with an **authoritative governance decision**, regardless of differing technologies and recipients.

This lesson belongs to the **Retention and Duration** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, serving the goal of protecting privacy across the entire lifecycle: purpose specification, collection minimization, transparency, data subject rights, Privacy by Design, data sharing, retention/erasure, and privacy impact assessment.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **retention policy, disposal, deletion, restriction, archival, backup, and legal hold**.
2. Determine **retention triggers** and expiration points according to purpose, data category, and law, rather than arbitrarily setting a single global TTL.
3. Design a **canonical retention policy** with versioning/ownership, mapped to each data product and system.
4. Map **copies and descendants** across databases, replicas, logs, caches, queues, BI, exports, AI, vendors, and backups.
5. Translate business policy into an **enforcement contract** for each system.
6. Design **orchestration**, event/outbox, batch reconciliation, idempotency, and multi-system outcome verification.
7. Govern **legal holds, restriction of processing, erasure rights, valid retention obligations, and policy conflicts**.
8. Verify synchronization across **restore, retry, error handling, stale caches, offline clients, and vendor acknowledgments**.
9. Build **monitoring, KPIs, incident response, policy-change reviews, and PIA/DPIA** based on risk.
10. Evaluate effectiveness using **evidence that data is no longer processed out of scope** rather than relying solely on ticket status.

> **Legal boundary:** GDPR is cited as an example of principles rather than establishing a single universal retention period applicable to every country or activity. Vietnamese law and other jurisdictions, accounting/recordkeeping, education, tax, dispute, and contractual obligations may require different conditions. A decision to delete, retain, anonymize, or restrict must be assessed based on **purpose, data category, legal basis/processing conditions, and applicable obligations**. Do not use technical examples in this lesson to independently conclude a specific legal retention period.

## 2. "Synchronized" does not mean all systems must delete at the exact same second

In a distributed system, a record can exist across many different states and lifecycles.

| System | Data copy | Retention applicability |
| --- | --- | --- |
| Primary relational DB | Business record | Can delete/update per row and policy |
| Read replica | Synchronized copy | Follows replication + lag checks |
| Cache/CDN | Response/fragment copy | TTL, invalidation, or purge |
| Search index | Document/chunk | Index delete/update and consistency checks |
| Message queue | Event containing data | TTL, consumer gate, purge/replay controls |
| Data warehouse | Raw events, facts, materialized views | Partition expiry, row-level deletion, refresh |
| Object storage | Uploaded files and versions | Lifecycle rules, delete all applicable versions |
| Backup | Snapshot/PITR | Backup expiry, access protection, restore reconciliation |
| SaaS vendor | Copy at processor | Contract, API, rights workflow, proof/limitations |
| Audit/security log | Metadata for security/accountability | Separate retention and permissions, minimization |
| AI data | Prompts, outputs, embeddings, features | Dedicated duration, lineage, and related deletion/restriction |
| Local export | Downloaded/printed/transferred files | Export control, endpoint/recipient governance |

**Policy consistency** means systems must enforce the **right obligations, right state, bounded latency, and evidence**, rather than every form of data sharing an identical deletion mechanism.

### 2.1. Example of controlled latency

A cache system has a short TTL and is invalidated when permissions change; a backup store has a snapshot rotation schedule under an approved policy and a restore reconciliation mechanism; a vendor has a deletion workflow within a defined obligation window. Three mechanisms may differ, yet all must **align with processing requirements and prevent data use after permissions/purpose have ended** outside valid conditions.

### 2.2. Avoiding two extremes

- **"Delete everything immediately"** can corrupt accounting records, backups, legal holds, or legitimate recovery capabilities.
- **"Keep it because we might need it later"** increases copies, secondary purposes, cost, and risk.

The objective is to **retain sufficiently, for valid reasons, within an accountable timeframe, and dispose when no longer needed**.

## 3. Terminology that must be kept distinct

| Term | Essence | Common mistake |
| --- | --- | --- |
| **Retention** | Rules for keeping data for a purpose/obligation within a valid window | Treating every record as having the same TTL |
| **Retention schedule** | Table of data classes, triggers, durations, disposal, and exceptions | Writing it only in a PDF and never enforcing it |
| **Expiry/expiration** | Point in time or condition when data reaches end of use/storage duration | Checking only against creation date |
| **Deletion/erasure** | Removing data within the scope required and feasible per obligations | Deleting primary and declaring everything deleted |
| **Disposal** | End-of-lifecycle processing: deletion, destruction, effective anonymization, or appropriate action | Equating all disposal with soft-delete |
| **Archival** | Moving to separate storage for a specific purpose/obligation | Calling something an "archive" while continuing marketing use |
| **Restriction** | Limiting certain processing activities under specific conditions | Assuming restriction always requires deletion |
| **Legal hold** | Temporarily preserving data under a valid obligation/request | Using an unbounded hold flag without an owner |
| **Backup retention** | Retention/schedule for snapshots and recovery data | Arbitrarily deleting backups and breaking DR capability |
| **Immutable record** | Record protected against modification/deletion within a defined scope | Assuming immutability exempts all privacy obligations |
| **Pseudonymization** | Replacing identifiers with tokens while remaining linkable | Claiming data is anonymous |
| **Anonymization** | Rendering data no longer identifiable per appropriate criteria and context | Merely hashing email and calling it anonymous |
| **Data lineage** | Source–transformation–destination relationships | Tracking only the source table |
| **Retention orchestration** | Coordinating policy execution across systems | Believing a single cron job suffices |
| **Deletion tombstone** | State marker preventing reappearance after sync/restore | Keeping tombstones containing full profiles indefinitely |
| **Reconciliation** | Comparing policy against actual state and fixing drift | Treating successful queue dispatch as completion |

### 3.1. "No longer used" differs from "does not exist"

When data must be retained for a valid obligation but must not be used for other purposes, **permissions and workflows must be restricted**, rather than arbitrarily destroying the record. Conversely, hiding a record in the UI does not mean retention has been handled if it is still replicated and queried in the warehouse.

## 4. Legal principles and Privacy by Design

Within the scope of GDPR, several articles illustrate retention governance:

- **Article 5(1)(b):** purpose limitation.
- **Article 5(1)(c):** data minimization.
- **Article 5(1)(e):** storage limitation; data is kept in a form permitting identification for no longer than necessary for the purposes, with specific rules for certain longer-term archiving under legal conditions.
- **Article 5(1)(f):** integrity and confidentiality.
- **Article 5(2):** accountability.
- **Article 6 and Article 9** where relevant: lawful basis/conditions for processing.
- **Articles 12–18, 21:** related rights and procedures; including Article 17 on the right to erasure under specific grounds and exceptions, and Article 18 on restriction of processing.
- **Article 25:** data protection by design and by default, including storage periods.
- **Article 28(3)(g):** in in-scope controller–processor relationships, governing return/deletion at the end of service provision at the controller's choice, unless applicable law requires storage.
- **Article 30:** records of processing activities, including envisaged time limits for erasure of different categories of data where possible under applicable conditions.
- **Article 32:** security measures appropriate to risk.
- **Article 35:** DPIA where processing is likely to result in high risk under applicable law.

### 4.1. There is no "GDPR requires deleting all data after 30 days"

Do not invent a fixed universal duration. Duration depends on **data category, purpose, legal basis/conditions, demonstrable need, and other obligations**. A technical event, a financial record, and a learning outcome record do not necessarily share the same duration.

### 4.2. Exceptions require basis and boundaries

A valid legal hold or retention obligation may require data to persist beyond normal duration; however, retained data must have **bounded purpose, access controls, review points, and rationale**. Do not use an ad-hoc `hold=true` flag to retain all data indefinitely.

### 4.3. Transparency must match reality

If a privacy notice describes a retention period or criteria for determining it, yet the warehouse and vendors retain data significantly longer without valid conditions, the issue is not merely a broken cron job but also **transparency, contracts, and data subject rights**.

## 5. A retention policy has multiple dimensions, not just duration

A policy should answer:

1. **What:** Which data categories/field groups?
2. **Whose:** Whose data, which tenant, what age group/role if needed?
3. **Why:** Which processing purposes and obligations?
4. **When starts:** When does the retention clock begin?
5. **How long:** Duration or determination criteria?
6. **What changes:** Conditions for renewal, withdrawal, termination, or correction?
7. **Where:** Which systems/copies are involved?
8. **What action:** Delete, retain with restriction, aggregate, effectively anonymize, or return?
9. **Exceptions:** Legal hold, retention obligation, dispute, or other lawful conditions?
10. **Who approves:** Owner and authorized decision-maker?
11. **How to verify:** What outcomes and evidence?
12. **How to notify/rights:** How are users and processors/subprocessors coordinated?

### 5.1. Do not base duration solely on creation date

Learning progress may need to be measured from **the end of the learning relationship or an approved business event**. A debug file may be measured from when the **log was created**. Rights request records may require a separate duration under accountability obligations. A record updated daily must not be kept indefinitely simply because **`updated_at` keeps changing**.

### 5.2. Multiple copies, one governing principle

A record whose purpose has ended and which has no valid reason for retention must be addressed across **primary, downstream ETL, search, vendors, and copies**. Execution methods may vary, yet a convenient copy cannot be kept for the old purpose and labeled a "technical exception."

## 6. Data classification and purpose are mandatory inputs

Retention cannot be determined accurately from table names alone. A **`users`** table may contain:

- Account contact email.
- Notification preferences.
- Account authentication factors.
- Billing-related data.
- Potentially sensitive support notes.
- Login metadata.
- Rights execution status.
- Labels inferred from behavior.

Fields may have **different purposes, subjects, obligations, and durations**. Designing a blanket schedule of "retain `users` for 5 years" across all fields is usually difficult to justify as necessary.

### 6.1. Classify where needed

| Data class | Illustrative purpose | Illustrative trigger | Notes |
| --- | --- | --- | --- |
| Account contact | Account operation | Relationship end or appropriate event | Separate obligations may remain |
| Learning progress | Resume study / issue results | Course completion / record closure per policy | Distinguish raw events from results needing retention |
| Assignment content | Submission/grading | Task completion and related obligations | May contain third-party data |
| Support ticket | Request resolution | Case closure / related conditions | Free text may be sensitive |
| Transactional email log | Delivery tracking / troubleshooting | Send timestamp / issue closure | Full body unnecessary if metadata suffices |
| Security logs | Security assurance / investigation | Event timestamp | Assess dedicated obligations and risks |
| Optional analytics | Approved measurement | Event capture / assessed condition | Do not automatically inherit core service duration |
| Billing records | Accounting/reconciliation | Statutory business milestone | Must not auto-delete on account closure |
| DSAR evidence | Demonstrating rights fulfillment | Case resolution or appropriate milestone | Minimal metadata |
| AI prompt/feature | Response/recommendation per purpose | Session/feature lifecycle | May contain inferred data |

**No fixed numbers of years/days are listed in the table** because policies must rest on the organization's specific assessment.

## 7. Determining accurate triggers and retention clocks

Several event types start the retention clock:

- **Record created:** when an event/log is generated.
- **Business transaction completed:** when a transaction concludes.
- **Course completed:** when a course finishes.
- **Account closed:** when the service relationship closes.
- **Case closed:** when a support ticket is resolved.
- **Contract terminated:** when contract-based processing ends.
- **Last necessary use:** only with clear criteria, avoiding indefinite extension.
- **Consent-related state change:** when consent-based processing changes per conditions.
- **Legal obligation event:** a milestone under applicable law.
- **Disposition approval:** upon completing review verifying processing conditions.
- **Superseded version:** when a document/object is replaced by a newer version.

### 7.1. The `updated_at` mistake

~~~text
record.created_at = 2024-01-01
record.last_user_action_at = 2024-07-01
record.last_internal_etl_at = 2026-11-30

Broken if retention trigger = updated_at while ETL continuously rewrites it
→ the record never expires even though the user stopped using the service.
~~~

Separate **business-relevant triggers** from sync, query, metadata repair, or technical backfill timestamps.

### 7.2. When the start time is unclear

Do not infer a milestone that keeps data indefinitely. Assign state **`RETENTION_TRIGGER_UNKNOWN`**, attach an owner to supply it or process under an approved safe policy. For sensitive data, avoid failing open into infinite retention.

### 7.3. Timezone changes and precision

Cross-system synchronization must standardize **timestamp normalization**, such as storing UTC timestamps with timezone context rather than an ambiguous local date to compute expiry across regions. Where rules depend on calendar dates or business events, logic must clearly represent **date, authoritative timezone, boundary, and conditions**.

## 8. Canonical retention schedule: one authoritative policy source

A **canonical retention schedule** is the assessed and versioned set of decisions per data class/use case. It does not strictly have to reside in a single database, but it must have a **recognized source of truth/owner** and a distribution mechanism to enforcement points.

~~~yaml
# Structural template; does not prescribe legal durations for a real organization.
policy_id: learning-progress-retention
policy_version: 4
data_class: learner_progress
purpose_ids:
  - resume_learning
  - course_assessment
scope:
  subject_categories:
    - enrolled_learners
  tenant_applicability: per_contract_and_law
retention:
  trigger: course_record_finalized
  duration: APPROVED_DURATION_REQUIRED
  calculation: calendar_or_instant_rule_to_be_specified
  timezone: configured_legal_business_timezone
disposition:
  primary: delete_or_permitted_anonymize_as_assessed
  downstream: propagate_and_reconcile
  backup: managed_expiry_and_restore_reconciliation
conditions:
  legal_hold: reviewable_only_when_valid
  restrictions: enforce_purpose_specific_limits
  rights_requests: evaluated_separately_under_applicable_law
systems:
  expected:
    - transactional_db
    - progress_event_stream
    - warehouse
    - search_index
    - managed_backups
accountability:
  owner: learner_data_owner
  legal_privacy_review: required
  technical_owners: per_system
  policy_approval_ref: controlled_reference
monitoring:
  drift_detection: enabled
  evidence: metadata_only
  missing_mapping: fail_as_coverage_gap
change_triggers:
  - purpose_change
  - new_dataset_or_field
  - new_vendor_or_region
  - legal_change
  - retention_trigger_change
  - new_rights_or_hold_workflow
~~~

**`APPROVED_DURATION_REQUIRED`** is a placeholder not permitted in production. The canonical schedule requires real values or criteria resulting from assessment, never "picking 90 days arbitrarily."

### 8.1. Organization-level policies and tenant exceptions

A multi-school SaaS platform may process data under multiple contracts and laws. Map **data product + purpose + jurisdiction/tenant scope**, rather than applying a single global policy to every customer when conditions differ.

### 8.2. Evaluating changes over effective time

A policy v4 replacing v3 must specify **`effective_from`**, scope over existing/new records, and transition mechanics; do not automatically extend expired durations or delete records before evaluating applicable obligations.

## 9. System × data × policy matrix

A minimum enforcement map:

| Data product | Source | Downstream | Enforcement mechanism | Owner |
| --- | --- | --- | --- | --- |
| Learning progress | Relational DB | Search, warehouse, backup | Row/partition disposal, index update, backup lifecycle | Data/platform |
| Contact info | Profile service | Email vendor, support | Case/subject-scoped deletion/retention contract | Product/vendor |
| Assignment files | Object storage | Preview, CDN, backup | Object/version lifecycle, cache purge | Storage/product |
| Support tickets | Support app | SaaS, logs, analytics | Field-specific policy, vendor coordination | Support/privacy |
| Login events | Identity service | SIEM, warehouse | Log policy, aggregation and archive | Security |
| Optional analytics | Event collector | Queue, lake, BI | Producer/consumer purpose gate, partition limits | Analytics |
| AI context | Retrieval service | Model API, prompt logs, vector | Prompt limits, data lineage, provider terms | AI/platform |
| Billing | Finance service | Accounting processor, archive | Obligation-specific retention and access | Finance/legal |

### 9.1. Missing mapping is a risk

If the canonical policy specifies end-of-lifecycle handling yet the warehouse has no way to locate related records, the program must record **`COVERAGE_GAP`** rather than treating the warehouse as "synchronized" merely because the data lake lacks a deletion interface.

### 9.2. Do not map storage locations only

Map **systems that generate new copies**, such as ETL jobs capable of reloading deleted records from snapshots. Upstream systems and consumers must ensure **they do not regenerate out-of-scope data**.

## 10. Retention topology and copy lineage

~~~mermaid
flowchart TD
    A[Canonical retention policy / versions] --> P[Policy mapping service]
    P --> O[Retention orchestrator]
    DB[(Primary data)] --> REP[(Read replica)]
    DB --> Q[Event queue / DLQ]
    DB --> SEARCH[(Search index)]
    Q --> WH[(Warehouse / BI)]
    DB --> OBJ[(Object / attachment)]
    DB --> BK[(Backup / snapshot)]
    DB --> API[External processor payload]
    API --> VEND[(Vendor copies)]
    WH --> AI[(AI features / derived data)]
    O --> DB
    O --> SEARCH
    O --> WH
    O --> OBJ
    O --> Q
    O --> VEND
    O --> BK
    O --> AI
    O --> AUD[Minimal evidence / reconciliation]
~~~

In the diagram, an arrow from the orchestrator to a system represents a **command/state evaluation**; it does not imply every system supports direct per-record deletion. For backups, the orchestrator may manage **snapshot expiry and restore procedures**, rather than immediately erasing individual bytes where inappropriate.

### 10.1. Linking via controlled identity mapping

Primary holds **`learner_ref`**, vendor holds **`contact_ref`**, and warehouse holds **`analytics_subject_ref`**. To exercise rights or enforce retention, minimal authorized mapping is needed—avoid sending entire identity tables to every recipient.

### 10.2. Derived data is a descendant requiring evaluation

A prediction or feature computed from data whose purpose has expired may still relate to an individual. When the source requires deletion/restriction, evaluate **descendants, new purposes, continuation conditions, and obligations** rather than assuming "once derived, keep forever."

## 11. Separating the policy layer and execution layer

A sound architecture has at least three layers:

1. **Policy authority:** Decides policy based on data class, purpose, law/contract, rights, and exceptions.
2. **Execution adapters:** Each system knows how to apply decisions, restrict access, delete, aggregate, or govern backups.
3. **Reconciliation/evidence:** Verifies outcomes across systems and tracks unverified locations.

~~~mermaid
flowchart TD
    A[Data owner + privacy/legal assessment] --> B[Canonical schedule]
    B --> C[Versioned policy decision]
    D[Subject rights and valid holds] --> C
    C --> E[Retention job orchestration]
    E --> F[DB / object / search adapters]
    E --> G[Warehouse / queue / AI adapters]
    E --> H[Vendor / processor workflows]
    E --> I[Backup/restore policy]
    F --> J[Per-system outcomes]
    G --> J
    H --> J
    I --> J
    J --> K[Reconciliation and risk owner]
    K --> L{Policy fulfilled?}
    L -->|Yes| M[Closed with bounded evidence]
    L -->|No| N[Retry / remediation / exception review]
    N --> E
~~~

### 11.1. The policy registry should not store raw records

Evaluating duration may require **data category, subject reference, trigger time, policy version, hold/restriction status**. Do not copy full learner data into the registry; read access to the registry itself must also be governed.

### 11.2. Execution adapters must declare real capabilities

A vendor that does not support per-record deletion in backups can specify its **retention lifecycle and recovery limits**. Adapters must explicitly report **`SUPPORTED`, `NOT_SUPPORTED`, `ASYNCHRONOUS`, `MANUAL_REVIEW`, `UNKNOWN`**, rather than returning false `SUCCESS`.

## 12. Precedence rules when multiple retention requirements apply

The same record may simultaneously fall under:

- A learning purpose that has ended.
- A statutory recordkeeping obligation requiring retention.
- An authoritative legal hold.
- A data subject erasure request.
- A restriction of processing request.
- A contract termination milestone with a processor.

A **law/contract-driven decision framework** is needed rather than mechanically taking `MAX` or `MIN` across all field durations.

### 12.1. Example of splitting records by purpose

A profile contains a **learning email address** and **billing data**. When an account closes, the learning email may need handling distinct from billing records that must be retained under statutory obligation. Systems should **separate fields/data products and access controls**, rather than keeping the entire profile simply because one purpose remains valid.

### 12.2. Do not use recordkeeping laws to retain all behavioral data

A requirement to retain transaction records does not automatically justify retaining **clickstreams, health notes, or full support chats**. Exceptions must bind strictly to **the exact dataset and purpose**.

### 12.3. Do not self-delete while a valid preservation obligation exists

A deletion decision must check **hold scope and execution authority**. However, placing a hold requires rationale, an owner, and a review schedule—avoid open-ended "keep in case of future disputes" states.

## 13. Legal hold: synchronizing exceptions without breaking privacy

A **legal hold** is a mechanism that temporarily suspends specific disposal actions when valid grounds/obligations exist, such as litigation or an authorized regulatory request within appropriate scope.

### 13.1. What a hold record should contain

| Field | Why needed |
| --- | --- |
| Hold ID | Independent reference |
| Authority/valid basis | Establishes rationale and authority |
| Scope | Data class, subject/record set, timeframe |
| Action restrictions | Which actions are paused vs still permitted |
| Start/effective time | When it takes effect |
| Review/expiry trigger | Prevents indefinite extension |
| Owner/approver | Decision accountability |
| Notice/confidentiality handling | Obligations and information protection |
| Systems to apply | Primary, archive, vendor, backup, etc. |
| Evidence | Records hold application/release |
| Release process | Verifies end of grounds, recomputes disposal |

### 13.2. A legal hold is not a role to read all data

Preserving a record does not make it eligible for analytics or marketing. Enforce **segregated access, purpose binding, and auditing**; avoid pairing hold privileges with broad export permissions.

### 13.3. When a hold is released

Do not blindly delete all related data immediately; **re-evaluate current policy, other retention grounds, and subject rights requests**, then make an appropriate disposal decision. If no retention basis remains, execute per schedule and generate evidence.

### 13.4. Disputed conditions

Engineers should not independently interpret contracts to decide how long to retain data; escalate legal/domain determinations to authorized stakeholders and represent them in controlled machine-readable policy.

## 14. Restriction of processing differs from end of retention

Certain situations require **retaining data while restricting its use**—for example, while a record's accuracy is being contested or under other legal rights/exceptions.

### 14.1. Policy must restrict actions

~~~text
record_state: RETAINED_RESTRICTED
permitted_actions: according_to_valid_legal_assessment
blocked_actions:
  - optional_marketing
  - training_ai_for_unapproved_purpose
  - unrelated_analytics
  - unrestricted_export
retention_status: separate_from_access_status
review_trigger: condition_resolved_or_legal_event
~~~

### 14.2. Do not merely hide display in the frontend

A record restricted in the API while the warehouse, ETL, or vendor continues using it for blocked purposes is a **restriction propagation failure**. Use the same policy orchestration system or a reliable coordination mechanism.

### 14.3. Access controls are an enforcement layer of retention

If a backup must be retained yet not routinely queried, **IAM/JIT/SoD and restore controls** are part of the protection. Retention is not merely a timestamp.

## 15. Designing data lifecycle states

A state machine helps prevent confusing "deletion command sent" with "processing verified complete."

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> RETAINED_RESTRICTED: valid restriction/hold
    RETAINED_RESTRICTED --> ACTIVE: reviewed legitimate return
    ACTIVE --> ELIGIBLE_FOR_DISPOSITION: trigger + policy criteria
    RETAINED_RESTRICTED --> ELIGIBLE_FOR_DISPOSITION: hold released + eligible
    ELIGIBLE_FOR_DISPOSITION --> DISPOSITION_REQUESTED: authorized action
    DISPOSITION_REQUESTED --> PARTIALLY_COMPLETED: some adapters pending
    PARTIALLY_COMPLETED --> VERIFIED_COMPLETE: all applicable outcomes reconciled
    DISPOSITION_REQUESTED --> VERIFIED_COMPLETE: all verified
    DISPOSITION_REQUESTED --> EXCEPTION_REVIEW: failure/exception
    PARTIALLY_COMPLETED --> EXCEPTION_REVIEW: unresolved gaps
    EXCEPTION_REVIEW --> DISPOSITION_REQUESTED: repaired and retried
    VERIFIED_COMPLETE --> [*]
~~~

### 15.1. Two state axes

It may be necessary to separate:

- **Legal/business state:** Usable, restricted, legally required retention, purpose ended.
- **Technical copy state:** Present in primary, index pending, vendor acknowledged, backup retained under policy, verified deleted.

A single **`deleted=true`** flag is usually insufficient to describe both.

### 15.2. State must bind to policy version

An action decided under v3 may execute when v4 is already in force. Systems must know whether **the prior decision remains valid, needs re-evaluation, or requires workflow transition**, rather than silently applying an outdated schedule.

## 16. Event-driven retention and the outbox pattern

Business events affecting retention include:

- Course completed.
- Account closure finalized.
- Support case closed.
- Contract terminated.
- Legal hold issued/released.
- Subject right request approved.
- Purpose retired.
- Policy version activated.
- Data product migrated/offboarded.

### 16.1. Why does event-driven architecture help synchronization?

Instead of every store independently guessing "has this record expired?" from internal timestamps, **verified business events** trigger services to update policy state.

~~~mermaid
sequenceDiagram
    participant APP as Business service
    participant OB as Transactional outbox
    participant BUS as Event bus
    participant RET as Retention orchestrator
    participant DB as DB/Search/Warehouse
    participant VEN as Vendor adapter
    APP->>APP: Complete business event
    APP->>OB: Write outbox in same transaction
    OB->>BUS: Publish event with id/version
    BUS->>RET: Consume, validate, dedupe
    RET->>RET: Resolve policy/holds/rights
    RET->>DB: Scoped disposal/restriction tasks
    RET->>VEN: Bounded vendor instruction
    DB-->>RET: Evidence/outcome
    VEN-->>RET: Ack/execution evidence
    RET->>RET: Reconcile, escalate gaps
~~~

### 16.2. Transactional outbox reduces one class of event loss

If a system updates the database to "account closed" yet publishing the event fails, downstream systems will not know to act. Writing **business state and the outbox record in the same transaction** where technology permits, followed by retryable publishing, reduces inconsistency. Do not assume an outbox guarantees exactly-once delivery across all systems.

### 16.3. Deduplication and idempotency

Consumers must handle repeated deliveries of the same **`event_id + policy_version + scope`** without issuing out-of-scope deletions or corrupting state. Deletion may be idempotent, yet duplicate vendor callbacks still require management.

### 16.4. Events must not carry excess raw data

A retention event typically needs only **bounded record/subject references, data class, trigger, policy version, action, and correlation ID**. Do not push full personal profiles onto the event bus just to request end-of-lifecycle processing.

## 17. Batch retention: necessary where complete events are unavailable

Not every legacy system emits events. **Scheduled scans** driven by policy may be required:

~~~text
for each data_product with retention_policy:
    select eligible records or partitions
    exclude records with valid scoped holds or other conditions
    create bounded disposition tasks
    require system-specific authorized execution
    collect result and reconcile
    alert when scan coverage or execution fails
~~~

### 17.1. Batch execution alone does not prove every record was inspected

A query scanning only **active partitions** may miss data in archives or failed shards. Track **scan coverage, unevaluated record counts, partition inventory, and inspection timestamps**.

### 17.2. Backfills must obey current policy

A job re-ingesting historical data can resurrect expired records. Enforce a **retention-aware ingestion filter** rather than assuming every backup input file is eligible for reload.

### 17.3. Rate limiting and system availability

Bulk disposal jobs can cause table locks, index loss, or DR disruption. Use **batch sizes, rate limits, conditional partition drops, and checkpoint/resume**, without citing system load as an excuse for unplanned retention of overdue data.

## 18. Multi-place retention orchestration: execution states

A coordinator can dispatch instructions to each adapter:

| Adapter | Minimum input | Possible outcomes |
| --- | --- | --- |
| Primary DB | Subject/record refs, data class, policy action | DELETED, RESTRICTED, NOT_FOUND, BLOCKED_BY_HOLD |
| Search index | Document refs/index generation | REMOVED, REINDEX_PENDING, FAILED |
| Warehouse | Partition/subject refs, scope | DELETED, AGGREGATED, PENDING_COMPACTION |
| Object storage | Object/version refs | DELETE_ISSUED, VERSION_RETAINED, VERIFIED_REMOVED |
| Cache/CDN | Key/tag scopes | INVALIDATED, TTL_PENDING, FAILURE |
| Queue | Message IDs/purpose and TTL | PURGED, EXPIRED, CONSUMER_RESTRICTED |
| AI/vector | Index/embedding/feature refs | REMOVED, REBUILD_REQUIRED, MANUAL_REVIEW |
| Vendor | Contract-scoped subject mapping | ACKNOWLEDGED, EXECUTED, EXCEPTION, UNKNOWN |
| Backup | Snapshot class, policy and restore rules | UNDER_APPROVED_LIFECYCLE, EXPIRED, RECONCILE_ON_RESTORE |

### 18.1. Result synchronization requires understanding adapter semantics

**`NOT_FOUND`** may be valid if the data genuinely does not exist, yet you must verify **the exact ID, tenant, dataset, and absence of remaining in-scope copies**. **`ACKNOWLEDGED`** only confirms receipt of the request, not proof of deletion.

### 18.2. Do not issue delete commands with unscoped IDs

A vendor ID like **`contact-123`** can collide across tenants. Retention workflows must bind **subject, tenant, recipient, purpose, and identity mapping** to avoid deleting the wrong person's data or exposing an unrelated individual.

## 19. Policy for primary DB and read replicas

The primary database is typically the **system of record**, while read replicas create physical copies subject to replication lag.

### 19.1. Sound workflow

1. Identify records eligible for disposal and check exceptions.
2. Execute with proper authority on primary.
3. Verify replication propagation/lag per underlying technology.
4. Ensure query layers do not serve stale replica copies once privacy state has changed.
5. Check whether logs/change streams could re-emit the data.
6. Record evidence and replica status per verification cycle.

### 19.2. Avoiding race conditions

A read request might pass authorization before expiry, yet return its response after the retention state is locked. Designs should apply **versioning or time-of-use checks** for sensitive operations instead of unbounded permission caching.

### 19.3. Soft delete has a narrow purpose

A **`deleted_at`** column can suppress UI visibility and initiate processing; however, if personal data remains stored long-term and queryable via internal tools, **soft delete does not itself constitute erasure**. An assessed state/window for physical disposition or equivalent measures is required.

## 20. Object storage, versions, and attachments

Files may have originals, thumbnails, previews, transcoded media, prior versions, metadata, and object replication.

### 20.1. One document can spawn many descendants

~~~mermaid
flowchart TD
    A[Uploaded assignment PDF] --> B[(Original object)]
    B --> C[Preview image]
    B --> D[OCR text index]
    B --> E[CDN cache]
    B --> F[Backup/version]
    D --> G[Search result snippet]
    D --> H[AI retrieval chunk]
~~~

Deleting only the original file while keeping previews, OCR/indexes, and AI chunks allows data to remain exposed or processed.

### 20.2. Checking object versioning

A "delete marker" may hide an object from default listings while old versions persist under policy. Understand **version IDs, replication, retention locks, object lifecycles, and restores**. Do not declare full deletion solely from a `GET` 404 response.

### 20.3. Signed URLs and download authorization

A download link may remain valid after a record is restricted; apply **TTL, revocation, or download-time authorization** according to risk. Revoking a link does not recall a file already downloaded.

## 21. Cache, CDN, and sessions: data duration differs from login duration

A cache may retain personal information until TTL expiry even after the source system has deleted or restricted it.

### 21.1. Controls to review

- Cache keys scoped by subject/tenant and data classification.
- Do not publicly cache personal data where inappropriate.
- TTL aligned with purpose and sensitivity.
- Invalidation triggered on permission/deletion/restriction events.
- CDN purge and edge propagation.
- Service worker/browser offline caches.
- Session/token revocation upon account closure.
- Testing account switching and stale permissions.
- Do not log raw cache entries into out-of-scope telemetry.

### 21.2. A 10-minute TTL is not automatically safe

If sensitive data is served to the wrong user due to a flawed cache key, even ten minutes can cause harm. Caches require **correct authorization and isolation**, not merely short durations.

### 21.3. Do not treat caches as ungoverned archives

Long-lived caches added for performance without rights/deletion support require assessment. **"Faster data"** is not by itself a valid reason to retain extra copies beyond purpose.

## 22. Queues, dead-letter queues, and event replay

Streaming systems routinely retain temporary copies:

- Kafka or event logs with dedicated retention.
- Message queues and DLQs.
- Retry tables and event archives.
- Change Data Capture.
- Consumer checkpoint states.
- Schema-registry history (usually free of raw records, still worth reviewing).
- Producer/consumer debug logs.

### 22.1. Why is retention synchronization hard for append-only logs?

A record may persist in an event log even after primary deletion, governed by segment retention/compaction. Distinguish **event log retention, permitted consumer processing, delete tombstones, query access, and downstream copies**.

### 22.2. Consumers must check privacy state

If an old event about learner A is replayed after optional processing loses its valid condition, consumers should not reconstruct a new analytics profile. Enforce **purpose/time validity and policy-aware replay**, rather than treating stored events as a perpetual license to process.

### 22.3. Tombstones must have duration and scope

A minimal deletion tombstone can prevent re-ingestion, yet if it stores email/full profiles indefinitely, it becomes a new personal copy. Define **retention rationale, field minimization, access controls, and disposal** for the tombstone itself.

## 23. Data warehouse, BI, and analytics

The warehouse is where "deleted in app but still present here" most commonly occurs because data pipelines follow append-only designs.

### 23.1. Data forms to distinguish

| Form | Example | Considerations |
| --- | --- | --- |
| Raw event | Click, lesson ID, user ID, timestamp | Subject/purpose, TTL, and access |
| Staging table | Intermediate ETL copy | Short duration, error/retry cleanup |
| Curated table | Data transformed for reporting | Often still personal data |
| Materialized view | Persisted view | Refresh after disposal |
| Aggregate | Completion rate by class | Small-group/inference risk |
| Export | Emailed or downloaded CSV/XLSX | Dedicated recipient and duration governance |
| Feature table | Individual labels/probabilities | Data lineage, secondary purpose |
| Notebook cache | Query results in analytics environment | Duration, scope, and cleanup |

### 23.2. Do not call pseudonymized data anonymous by default

A table containing only **`hashed_user_id`** can still be linked across events and mapping tables. When retention expires, assess the need for **subject-scoped deletion, appropriate aggregation, or effective anonymization** per law.

### 23.3. Partition expiry differs from user-level erasure

Monthly partitions can drop entire event batches after a period, whereas a statutory erasure request for one individual may require a **row/subject-level path**. Never claim partition TTL fulfills all rights.

### 23.4. Protecting against rebuilds

A warehouse rebuilt from archives can resurrect disposed data. Pipelines require a **deletion/restriction ledger, ingestion filters, and reconciliation**.

## 24. Logs, metrics, traces, and security purposes

Logs have dedicated purposes and may need retention to support security, operations, or accountability within an appropriate scope. However, do not extend retention for "future debugging" without a demonstrable need.

### 24.1. Log categories needing separate schedules

- Authentication and access logs.
- Security event/audit logs.
- Application error logs.
- Network/API gateway logs.
- Distributed traces.
- Product analytics events.
- Support diagnostic logs.
- Cloud platform operational logs.
- Vendor delivery histories.
- AI provider request logs.

### 24.2. Minimize data before storing

Do not log passwords, session tokens, OTPs, full form bodies, `health_note`, email addresses in metric labels, or sensitive free text by default. **Minimization at source** reduces retention debt and copies needing later rights handling.

### 24.3. Audit records of deletion also require retention

A "disposition completed" event can store **policy ID, rule, system, count, timestamp, status, and evidence reference** without keeping the disposed personal payload. Audits require **purpose, permissions, retention, and independent protection**.

## 25. Backup, PITR, and restore: the critical challenge of retention sync

Backups ensure resilience and data safety, yet can contain **snapshots of deleted or restricted records**. Backup systems vary in granularity, storage mechanisms, and per-record deletion capability.

### 25.1. Questions that must be answered

1. Backup types: snapshots, PITR, immutable archives, geo-replicas?
2. Which regions and accounts host them?
3. Creation cadence, retention, and version counts?
4. Which data categories are included?
5. Who has read/restore access, and who holds encryption keys?
6. Is the data still used for other purposes?
7. How are deleted/restricted records prevented from being restored?
8. Which valid legal holds or retention locks exist?
9. When backups expire, how is disposal performed/verified?
10. If a vendor must be offboarded, what sub-tier backups exist?
11. Does restoring into staging create out-of-scope copies?
12. Are deletion/restriction reconciliation drills conducted?

### 25.2. Restore reconciliation

~~~mermaid
flowchart TD
    A[Restore snapshot into isolated environment] --> B[Sync current policy and rights-state ledger]
    B --> C[Re-apply deletion/restriction/hold scopes]
    C --> D[Verify data classes and tenant ownership]
    D --> E{Can data be served under policy?}
    E -->|No| F[Exclude/restrict and retry]
    F --> D
    E -->|Yes| G[Open system with proper permissions]
    G --> H[Check search, queue, cache, and downstream]
~~~

### 25.3. Do not claim "instant deletion across all backups" if unsupported

**Assessed backup lifecycles, permission isolation, prohibition of routine querying, and restore-time reconciliation** may be required. Legal adequacy must be evaluated concretely; this is not a license for infinite backup retention.

### 25.4. Do not disable backups without a DR plan

A privacy request does not automatically justify wiping all backups and losing still-needed data. Select **proportionate synchronization measures**, weighing security, obligations, and necessity.

## 26. Subprocessors, vendors, and external systems

Retention policies are often weakest where **direct operational control is absent**: email systems, support SaaS, analytics providers, cloud backups, AI APIs, and their subprocessors.

### 26.1. Each recipient has its own lifecycle

| Recipient | Typical data | Retention questions |
| --- | --- | --- |
| Email service | Email, template, delivery status, sometimes message body | How long must raw content, logs, and suppression lists be kept and why? |
| Support SaaS | Tickets, attachments, customer identifiers | What stays after case closure and who can view it? |
| Cloud storage provider | Objects, versions, replicas, backups | How are lifecycle/region/restore enforced? |
| Analytics SDK/provider | Events, IDs, session metadata | Are TTLs/choices/derived segments synchronized? |
| Model provider | Prompts, outputs, logs, usage/safety signals | Inference vs training, retention/settings, subprocessors? |
| Data enrichment vendor | IDs, results/labels, linkage tables | What are the purpose and duration for sources and results? |
| Notification queue vendor | Recipient, queued payload, retry/delivery logs | Are queues, DLQs, and logs purged? |
| Identity provider | Accounts, authentication/activity logs | How does account duration differ from security evidence? |

### 26.2. Contracts must enable enforcement

In GDPR-scoped processor relationships, **Article 28** requirements and corresponding agreements must be reviewed, including processing on instructions, assisting with rights, and returning/deleting data at service termination under statutory conditions. For subprocessors, review **flow-down obligations**, contacts, evidence, retention, and tiered accountability.

### 26.3. ACK is not VERIFY

An API returning **`202 Accepted`** means the request was received; a vendor email saying "ticket closed" does not prove data was handled across **primary stores, logs, backups, subprocessors, or feature stores**. Records must show **how far execution went, inspected scope, exceptions, and evidence limitations**.

### 26.4. You cannot command every independent controller

When data has been validly shared with an **independent controller**, obligations, purposes, and erasure requests differ from an instructed processor. Policy orchestration requires **role assessment, rights/legal handling, and appropriate communication**, rather than assuming every recipient is a subprocessor exposing a delete API.

## 27. Cross-border retention and data scope synchronization

Data may be processed across borders via:

- Cross-region replication and DR.
- Cloud logs and vendor monitoring.
- Subprocessors in other jurisdictions.
- Remote support access.
- AI model APIs and processing locations.
- Partner or employee exports.
- CDNs, backups, and analytics pipelines.

### 27.1. Retention must connect to data transfer conditions

A backup copy may have undergone a transfer assessment at creation, yet the vendor later alters its storage region and retention. Implement a **change trigger** to inspect legal/contractual conditions and update the data map. Never assume an SCC/DPA automatically authorizes unlimited retention or arbitrary purposes.

### 27.2. Do not equate residency with lawfulness

A data product residing in the right country yet kept indefinitely can still violate retention principles. Conversely, an out-of-country backup operating under a valid transfer mechanism still requires **purpose/retention/security/rights governance**. Evaluate both axes independently.

### 27.3. Retention schedules by tenant/jurisdiction

A multi-tenant SaaS may face varying obligations. Systems should support **policy scoping by tenant/data category/purpose**, with owners and evidence. Prevent customer A from altering system-wide retention for customer B without basis/authority.

## 28. DSAR: the right to erasure is not merely a retention timer

A data subject request may trigger **deletion, restriction, or legally mandated processing** prior to standard retention expiry, subject to valid exceptions or retention obligations.

### 28.1. Review and execution flow

~~~mermaid
sequenceDiagram
    participant DS as Data subject
    participant C as Controller/privacy workflow
    participant R as Retention policy service
    participant O as Orchestrator
    participant S as Internal systems
    participant V as Vendor/processor
    DS->>C: Erasure/restriction request
    C->>C: Verify identity/authority and scope
    C->>R: Assess obligations/exceptions
    R-->>C: Decision per data class and purpose
    C->>O: Scoped/versioned request
    O->>S: System-specific tasks
    O->>V: Bounded instructions where appropriate
    S-->>O: Outcomes and evidence
    V-->>O: Status and limitations
    O-->>C: Reconciliation
    C-->>DS: Accurate and lawful response
~~~

### 28.2. Do not forward identity documents to every adapter

Adapters typically need only a **safely mapped `subject_ref`, policy action, scope, case ID, and business deadline**; never send scanned ID documents or medical records to vendors merely to help them locate records.

### 28.3. Do not let a system lacking an adapter lose track of the case

Record explicit statuses such as **`PENDING_VENDOR`, `MANUAL_REVIEW`, `VERIFIED_COMPLETE`, `VALID_HOLD`**. A case with three completed systems and one unhandled vendor **must not be falsely closed as fully complete**.

### 28.4. Deleting everything is not always the right decision

For data portions legally required to be retained, the controller may need to keep them under **restricted purposes/permissions**. Authorized personnel must evaluate the decision, and technical logic should separate **`retain_allowed`, `use_allowed`, and `disclose_allowed`** per action.

## 29. Pseudonymization and anonymization in end-of-lifecycle disposal

An organization may wish to retain certain insights after the purpose for storing identifiable profiles ends. **Aggregation or effective anonymization** may be considered where legally appropriate.

### 29.1. Do not equate hashed IDs with deleting personal data

~~~text
email: student041@example.invalid
hashed_email: deterministic_hash_of_email
~~~

If a hash can be matched against an email list, correlated with events, or stored alongside other attributes, it remains linkable to an individual. **Hashing does not automatically create anonymity**, and pseudonymized data generally remains within personal data protection scope under GDPR.

### 29.2. Aggregated data also requires assessment

A completion statistic for a **single-student class** reveals that student's outcome. When converting data into aggregates, assess **group sizes, cross-dataset linkability, overlapping queries, and re-identification risk**.

### 29.3. Lifecycle of mapping tables

Where pseudonymization is used, a `subject ↔ token` mapping table may remain. That table itself requires **purpose, access controls, retention, partitioning, and disposal**—do not hide it in a perpetual service.

### 29.4. Documenting the decision

If choosing anonymization over deletion for retention, produce evidence that **identifiability was evaluated appropriately for the law and context**, rather than simply running a technical function and setting `is_anonymous=true`.

## 30. AI, vector search, and inferred data

AI systems create data outside traditional tables:

- Chat histories and prompt contexts.
- Stored model requests/responses.
- Retrieval caches.
- Vector embeddings and chunks.
- Feature tables.
- Classification/risk labels.
- Evaluation sets or fine-tuning datasets.
- Model-generated summaries.
- Tool-call logs and artifacts.
- Provider safety/monitoring logs.
- Downstream AI vendor retention.

### 30.1. Why is deleting a chat message insufficient?

A summary or embedding generated from a chat may stay linked to the subject, surface in RAG retrieval, and produce new outputs. Maintain **meaningful lineage from source documents to chunks/indexes/features/outputs**, evaluating purposes and applicable adapters.

### 30.2. Inference and training may have different retention

Know whether and under what conditions the model/provider uses data for **answering requests, safety monitoring, separate analytics, or training**. Do not blindly apply chat UI retention policies across all recipient activities.

### 30.3. Do not mechanically retrain every model

When rights/deletion/retention affect data previously used in models, evaluate **specific obligations, identifiability, storage, model artifacts, remediation measures, and risk**. Neither assume every model offers a per-user delete API or forces retraining, nor ignore inferred data altogether.

### 30.4. Policy for RAG indexes

A RAG index can store **ACLs, subject/tenant, data source, lifecycle state, and data version**. When a source is deleted or restricted, the index needs a **remove/rebuild/suppress** mechanism before further retrieval occurs out of purpose.

## 31. Consent, withdrawal, and purpose changes

Data processed for purpose A may lose its condition for continued processing upon an event, such as consent withdrawal where processing relies on consent.

### 31.1. Do not collapse all activities into one retention rule

~~~text
core_learning_progress      -> purpose/condition A
optional_product_analytics  -> purpose/condition B
optional_marketing          -> purpose/condition C
security_access_logs        -> purpose/condition D
billing_records             -> purpose/condition E
~~~

Withdrawing marketing consent may require stopping processing for that purpose while other data remains retained under separate obligations. **Do not use a `consent_all` flag** to indiscriminately wipe or retain everything.

### 31.2. Queued events

An optional analytics event generated before consent withdrawal may reach a consumer afterward. Rules governing further processing must be **determined by law and purpose**, enforced at producers/consumers/replay; never treat queued events as an infinite license to store and use.

### 31.3. Do not use another legal basis as an override switch to keep everything

When the condition for one activity ends, do not arbitrarily relabel its purpose as "security" to retain data without assessing actual purpose, necessity, and obligations.

## 32. Binding policies to systems via retention contracts

A **retention contract** is the interface between the canonical schedule and execution adapters.

~~~yaml
# Sample contract for a downstream dataset.
contract_id: warehouse-progress-retention-v3
canonical_policy_ref: learning-progress-retention-v4
data_product: learner_progress
system: analytics_warehouse
data_scope:
  tenant: per_controller_contract
  categories:
    - progress_events
  copies:
    - raw_event_table
    - curated_progress_table
    - materialized_reports
trigger_source: verified_business_event
actions:
  on_expiry:
    - prohibit_new_processing_outside_valid_purpose
    - expire_or_delete_applicable_records
    - refresh_derived_views_and_index_if_needed
    - reconcile_downstream_exports_with_owner
  on_restriction:
    - apply_purpose_specific_query_controls
  on_hold:
    - protect_exact_scoped_records_from_disposition
  on_hold_release:
    - reevaluate_against_current_policy
evidence:
  - policy_version
  - execution_job_reference
  - affected_partition_or_record_count
  - failure_and_exception_codes
  - last_reconciliation_time
limits:
  backups: governed_by_separate_backup_contract
owner: data_platform_team
state: requires_approval_and_implementation
~~~

### 32.1. Every system may report non-support

If a system lacks subject-level deletion, document the **risk gap, workaround, processing schedule, whether data can be segregated by partition/subject, and permissions/restrictions**. Never report `SUPPORTED` merely because an API exposes an endpoint named `delete`.

### 32.2. Contracts must be testable

A technical contract should have **schemas, versions, test fixtures, PASS/FAIL criteria, and evidence**. Documentation does not execute itself, so integration tests are mandatory.

## 33. Policy versioning and rollout without dropping obligations

A v4 policy may differ from v3 in **triggers, data categories, time periods, exceptions, vendors, purposes, or processing regions**.

### 33.1. Fields that should be versioned

| Field | Why |
| --- | --- |
| `policy_id/version` | Identifies which decision was applied |
| `effective_from` | Prevents applying at the wrong time |
| data class/field scope | Identifies affected record groups |
| trigger semantics | Prevents migrations from resetting clocks |
| retention rule | Compares old/new conditions |
| jurisdiction/contract scope | Prevents applying tenant A's rules to B |
| disposal action | Delete, restrict, archive, anonymize |
| hold/exception evaluation | Handles exceptions |
| systems/contract versions | Ensures downstream updates |
| approval reference | Accountability |
| migration/backfill plan | Reconciles historical records |
| rollback semantics | Prevents restoring disposed data |
| monitoring/test evidence | Verifies correctness post-deploy |

### 33.2. Do not shift effective dates unilaterally without review

Shortening retention can breach preservation obligations; lengthening retention can impact necessity and privacy notices. **Both** may require risk-based review.

### 33.3. Policy version does not alter historical event timestamps

If `course_record_finalized` occurred at `t1`, deploying retention v4 to the warehouse at `t2` must not treat `t2` as the start date for all records unless backed by an authorized decision and valid methodology.

### 33.4. Version rollbacks must not resurrect data

Once a lawful disposal has executed, rolling back application code must not restore records from snapshots outside valid conditions. Separate **policy decisions, execution history, and data restore state**.

## 34. Data structures of the retention orchestrator

Commands should carry sufficient identifiers and tight scoping without embedding raw profiles:

~~~json
{
  "command_id": "disposal-command-synthetic-041",
  "policy_ref": "learning-progress-retention-v4",
  "decision_ref": "decision-synthetic-041",
  "action": "delete_scoped_records",
  "data_product": "learner_progress",
  "tenant_ref": "tenant-example-a",
  "subject_ref": "subject-pseudonymous-041",
  "trigger_ref": "course-closure-example-01",
  "effective_at": "2026-11-30T03:00:00Z",
  "hold_evaluation_ref": "hold-check-synthetic-041",
  "destination_adapter": "progress-search",
  "requested_outcome": "REMOVED_OR_VALID_EXCEPTION",
  "request_version": 1
}
~~~

### 34.1. Anti-pattern

~~~json
{
  "command": "delete",
  "full_learner_profile": {
    "email": "learner041@example.invalid",
    "health_note": "SYNTHETIC_PRIVATE_NOTE",
    "grades": [55, 72, 81]
  }
}
~~~

The second command creates additional copies of personal data across the bus, logs, and vendor integrations solely to request deletion.

### 34.2. ID mappings must be protected

A **`subject_ref`** is not inherently anonymous; it remains linkable within systems. Apply role controls, TTLs, minimal logging, and appropriate retention to command history and identity mappings.

## 35. Pseudocode for eligibility evaluation and task generation

~~~javascript
// Training pseudocode; omits many production details.
async function evaluateDisposition(recordMeta, policyVersion, context) {
  const policy = await policyRegistry.getApproved(policyVersion);

  if (!policy.appliesTo(recordMeta.dataClass, recordMeta.tenantRef)) {
    return { action: "REVIEW", reason: "POLICY_SCOPE_MISMATCH" };
  }

  const trigger = await businessEventStore.getVerifiedTrigger(
    recordMeta.subjectRef,
    policy.retention.trigger
  );

  if (!trigger) {
    return { action: "REVIEW", reason: "TRIGGER_NOT_VERIFIED" };
  }

  const scopedHolds = await holdRegistry.getCurrentApplicableHolds(
    recordMeta.dataClass,
    recordMeta.subjectRef,
    recordMeta.tenantRef
  );

  const decision = await authorizedPolicyEvaluator.decide({
    policy,
    trigger,
    scopedHolds,
    rightsState: context.verifiedRightsState,
    legalConditions: context.reviewedLegalConditions,
    now: context.trustedClock
  });

  if (!decision.actionable) {
    return { action: decision.action, reason: decision.reason };
  }

  return {
    action: decision.dispositionAction,
    policyVersion,
    scope: decision.exactScope,
    decisionRef: decision.auditRef
  };
}
~~~

### 35.1. Which inputs must come from authoritative sources?

- Authentic business events matching the exact subject/tenant.
- Approved policies.
- Assessed legal decisions/exceptions.
- Active holds/restrictions.
- Trusted timestamps.
- Subject mappings and record scopes.

Never let clients supply **`hold=false`** or **`purpose=security`** to alter evaluation outcomes.

### 35.2. Do not treat missing hold data as permission to delete

If the legal hold service fails, **pausing and escalating** may be required instead of immediately deleting. However, hold service errors cannot serve as a pretext for indefinite storage; establish recovery SLAs and auditing.

## 36. Execution plan with idempotency and retries

~~~javascript
// Illustrative pseudocode; do not copy verbatim to production.
async function executeDisposition(task, adapter) {
  const key = [
    task.decisionRef,
    task.adapterId,
    task.scopeHash,
    task.policyVersion
  ].join(":");

  if (await completedTaskStore.hasVerifiedOutcome(key)) {
    return completedTaskStore.getOutcome(key);
  }

  const freshDecision = await policyEngine.revalidateAtExecution(task);

  if (!freshDecision.canExecute) {
    return outcome("PAUSED", freshDecision.reason);
  }

  const result = await adapter.applyScopedDisposition({
    action: freshDecision.action,
    dataProduct: freshDecision.dataProduct,
    subjectRef: freshDecision.subjectRef,
    tenantRef: freshDecision.tenantRef,
    scopeVersion: freshDecision.version
  });

  await outcomeStore.recordWithoutRawPersonalData({
    key,
    adapter: adapter.name,
    status: result.status,
    evidenceRef: result.sanitizedEvidenceRef
  });

  return result;
}
~~~

### 36.1. Idempotency does not equal exactly-once

Queues may redeliver events. If an adapter deletes a record yet its ACK is lost, a retry may receive **`NOT_FOUND`**. Verify semantically that **the exact target record was handled** rather than treating any `NOT_FOUND` regardless of scope as success.

### 36.2. Revalidate before high-impact actions

Between command creation and execution, a legal hold may be issued or policy updated. For irreversible deletions, design **time-of-check/time-of-use** checks, state/version checks, and risk-tiered approval.

### 36.3. Partial failures are a normal state

One system may succeed while a vendor times out and the warehouse awaits compaction. The coordinator must **record per-adapter outcomes, perform controlled retries, route to dead-letter queues, and escalate**, rather than returning a global `DONE` flag while scopes remain outstanding.

### 36.4. Do not corrupt data on colliding IDs

Idempotency keys should bind **tenant, data product, action/decision, and version** appropriately, preventing a deletion command for subject A from colliding with B over matching numeric IDs.

## 37. Periodic reconciliation: why event-driven alone is not enough

Events can drop, subscribers can crash, SDKs/vendors can process data outside orchestration, or new clone systems can be spun up.

### 37.1. Two-way reconciliation

- **Policy → Systems:** For data class X, which adapters/copies are required to exist?
- **Systems → Policy:** Does every existing dataset/copy have a policy ID, owner, trigger, and duration?

If a newly created table or bucket holds PII without retention mapping, it is an **unmapped copy**—do not wait for the first DSAR to discover it.

### 37.2. Sample reconciliation state

~~~yaml
reconciliation_run: synthetic-2026-11-30
policy_registry_version: snapshot-ref-v4
scope:
  environments: [test_synthetic_environment]
  data_products: [learner_progress]
observed_adapters:
  - transactional_db
  - search_index
  - analytics_warehouse
  - email_processor
  - managed_backup
results:
  transactional_db: VERIFIED
  search_index: VERIFIED
  analytics_warehouse: FAILED_STALE_PARTITION
  email_processor: ACKNOWLEDGED_NOT_VERIFIED
  managed_backup: UNDER_APPROVED_RETENTION_WITH_RESTORE_RECONCILIATION
coverage:
  missing_adapters:
    - legacy_export_bucket
overall: NOT_FULLY_VERIFIED
owners:
  - data_platform
  - vendor_management
next_actions:
  - fix_stale_warehouse_partition
  - verify_processor_deletion
  - inventory_legacy_export_bucket
~~~

### 37.3. Remaining record counts must be interpreted carefully

A count dropping from 100 to 0 may be encouraging, yet still requires checking **correct tenant/partition, derived copies, caches, replicas, and valid retention conditions**. Never treat `COUNT(*)` on a single table as full verification.

## 38. "Tombstones" and preventing data resurrection

A disposed record can reappear due to:

- Reprocessing an event log.
- Rebuilding a warehouse from old snapshots.
- Restoring backups.
- Vendor resynchronization.
- Offline mobile uploads.
- Late CDC events.
- Data science notebook backfills.
- Search reindexing from raw archives.

### 38.1. Privacy state ledger

A **privacy state ledger** can record verified actions for a subject/data scope so consumers recognize current conditions.

~~~text
decision_ref: DISP-EXAMPLE-041
scope: subject_ref + data_product + tenant_ref
state: DISPOSED_OR_RESTRICTED_PER_DECISION
policy_version: 4
effective_time: verified_event_time
allowed_replay: according_to_policy
retention_of_ledger: separately_assessed
~~~

### 38.2. The ledger itself may be personal data

Even containing only `subject_ref` and an action, a ledger remains linkable to an individual. Apply **purpose, access controls, retention, and minimization** to the ledger itself—do not expose an unbounded list of "people who requested deletion" across all services.

### 38.3. When backup sources are restored

Never expose a restored copy to public queries prior to reconciliation. Execute **quarantine restore → apply privacy state → verify → authorize reopening**.

## 39. Multi-tenant: never cross-apply one customer's policy to another

A SaaS platform may serve:

- School A with specific accounting durations and contracts.
- School B in another jurisdiction under different conditions.
- Child learners and adult learners.
- Data where the school acts as controller vs data where the platform determines distinct purposes.

### 39.1. Decision key structure

~~~text
(data_product,
 purpose,
 controller_scope,
 tenant_ref,
 data_subject_category,
 applicable_rule_set,
 valid_exception_set,
 policy_effective_version)
~~~

This is a conceptual structure; not every school requires distinct policies. Use only necessary and reliable attributes.

### 39.2. Do not take the "longest duration" across the entire system

A special preservation obligation for one tenant does not authorize extending retention for another tenant. Conversely, deleting under tenant A's policy must never accidentally erase records B is validly obligated to keep.

### 39.3. Policy segmentation must extend downstream

Multi-tenant warehouses pose a challenge: when tenant A expires, shared partitions cannot simply be dropped if B still has preservation obligations. **Subject/tenant partitioning, row-level deletion, re-aggregation, or separated storage from the outset** may be required.

## 40. Children, vulnerable individuals, and special category data

Extended retention of sensitive data increases risks of disclosure, discrimination, or mission creep. Evaluate necessity and data minimization.

### 40.1. Education sector example

An indicator stating **"requires classroom captions"** can serve accommodation setup; keeping **diagnoses and medical correspondence** across all teaching systems is not necessarily required. When the accommodation purpose ends or changes, policy may demand tighter limits than academic results retained for a valid obligation.

### 40.2. Children transition across permission tiers over time

Age and representative authority change; retention and access must reflect **data category, purpose, authority, and law**. Do not indefinitely maintain parental access lists across all data due to a past relationship.

### 40.3. Free-text copies are hard to govern

Support notes, assignment texts, chats, or AI prompts may contain sensitive data about multiple people. **Field-level TTL** on a message column may be inadequate; evaluate **content, source, and third parties** based on risk.

## 41. Access control while data awaits disposal

A record past its purpose but not yet deleted in a system may still exist. Restrict **use while pending**.

### 41.1. Compensating controls to consider

- Block queries outside disposal/legal hold workflows.
- JIT access for remediation.
- Remove from search indexing/visibility.
- Restrict exports/partner sharing.
- Block pipeline reuse.
- Encrypt and restrict key access.
- Quarantine datasets or partitions where appropriate.
- Monitor and audit exercised permissions.
- Reduce backlog latency and establish escalation.

### 41.2. Do not call "quarantine" deletion

Quarantine reduces accessibility, yet the data still exists. Require an **owner, duration, valid purpose, end-state plan, and evidence**.

### 41.3. Security operations do not replace retention grounds

Once data lacks a valid basis for retention, encrypting it alone does not replace lawful disposal. Conversely, when retention is validly required, encryption and access restriction reduce impact while still requiring a retention policy.

## 42. Synchronizing SLAs and SLOs: what should be measured?

A policy may specify **processing timeframes aligned with specific obligations**, yet arbitrary thresholds must not be invented and claimed as "legally mandated."

### 42.1. Milestones to separate

| Milestone | Meaning |
| --- | --- |
| Business trigger timestamp | Event starting the clock |
| Eligibility timestamp | When data meets end-of-lifecycle criteria |
| Decision approved timestamp | When scope and exceptions are resolved |
| Job queued timestamp | When instructions are dispatched |
| Adapter started/acknowledged | System received and started work |
| Adapter executed | Action executed |
| Verification timestamp | Proven within scope |
| Backup expiry milestone | Related snapshot lifecycle reached |
| Rights response milestone | Subject response timing under law |
| Case closed timestamp | Completed or explicit exceptions documented |

### 42.2. Examples of customizable internal SLOs

- Detecting retention mismatches on critical data products.
- Ratio of adapters with verified outcomes vs acknowledged only.
- Latency from eligibility to execution per data class.
- Overdue records/copies lacking valid exemptions.
- Vendor backlog resolution time.
- Restore test pass rate confirming no reintroduction of disposed data.
- Share of policies with owner/effective version/mapping.
- Share of unknown copies classified.
- Permissions still allowing access to pending-disposal data.

**Do not treat illustrative numbers as legal SLAs**. Deadlines stem from law, contracts, and assessed policies.

## 43. Drift monitoring: policy is accurate, yet infrastructure changed

Changes that should trigger review:

- Creating new tables/columns storing personal data.
- Changing collection purposes or data types.
- Altering retention triggers or TTLs.
- Adding topics, queues, DLQs, or event archives.
- Changing backup policies, snapshots, or cloud regions.
- Adding vendors/subprocessors.
- Updating SDKs with auto-capture capabilities.
- Creating new search/vector indexes.
- Adding AI prompt logs or training use cases.
- Adding BI reports/export targets.
- Changing legal hold policies.
- Changing DSAR rights or account closure workflows.
- Altering timezones/calculation engines.
- Changing data sources, migrations, or restore architectures.
- Changing access scopes for long-retained data.
- Changing anonymization policies.
- Detecting third-party personal data in free text.
- Onboarding new tenants/controllers.

### 43.1. Runtime detection must cover manual changes

CI/CD can block faulty PRs, yet administrators can still take manual snapshots or vendors can alter retention remotely. Rely on **runtime policy reconciliation, inventory events, vendor notifications, and access logs**.

### 43.2. Do not conclude "no drift" if the scanner lacks permissions

A scan finding zero resources can result from **lacking access to a new account, API timeouts, network failures, or stopped collectors**. Report **`COVERAGE_GAP`** instead of equating zero findings with a pass.

## 44. CI/CD gates for retention-aware systems

~~~mermaid
flowchart TD
    A[PR: schema/API/vendor/infra change] --> B[Detect data lifecycle impact]
    B --> C[Map new data class / purpose / copies]
    C --> D[Resolve approved policy/version]
    D --> E[Assess retention and rights controls]
    E --> F[Generate adapter contracts/tests]
    F --> G{Mandatory tests and review pass?}
    G -->|No| H[Block release / remediation]
    G -->|Yes| I[Deploy policy-bound config]
    I --> J[Runtime reconciliation + evidence]
    J --> K[Review on drift/incident]
~~~

### 44.1. Key tests when adding a data source

- Does it have a canonical policy ID?
- Does it have an owner?
- Does it have a verified business trigger?
- Does it have tenant/subject scoping?
- Does it specify disposal actions and rights/hold handling?
- Does it define primary and copy retention?
- Does it have consumer/warehouse/AI adapters?
- Does it have backup/restore reconciliation?
- Does it have vendor flow-down/retention contracts if receiving data?
- Are there tests ensuring disposed records are not recreated?
- Are monitoring and coverage configured?

### 44.2. Do not use "we'll add it later" for uncontrolled sensitive data

Depending on risk and law, a new source lacking retention mapping may require **blocking release** or applying clearly bounded, authorized interim controls. Never let a `PENDING` status linger while live data continues replicating.

## 45. Cross-system retention integration test matrix

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| RET-01 | Valid course completion event | Computes trigger accurately per policy |
| RET-02 | `updated_at` modified by ETL | Does not reset retention clock |
| RET-03 | Missing business trigger | `REVIEW`/`COVERAGE_GAP`, not infinite default retention |
| RET-04 | Policy v4 replaces v3 | Follows migration/effective date per decision |
| RET-05 | Tenant A/B have different policies | No cross-application error |
| RET-06 | Record under valid legal hold | Does not dispose violating hold |
| RET-07 | Hold released | Re-evaluates current policy |
| RET-08 | Duplicate deletion command delivered | Idempotent and properly scoped |
| RET-09 | Vendor times out after executing | Retry does not delete wrong record |
| RET-10 | Warehouse adapter fails | Overall status must not report `VERIFIED_COMPLETE` |
| RET-11 | Search index retains stale document | Blocks retrieval violating policy |
| RET-12 | Cache not invalidated | Does not serve stale personal response |
| RET-13 | CDN cache mixes tenants | Enforces isolation and proper TTL |
| RET-14 | Event replay after disposal | Does not resurrect data violating conditions |
| RET-15 | Dead-letter queue holds personal payload | Lifecycle/TTL enforced |
| RET-16 | Primary deleted, replica lags | Reconciles against actual state |
| RET-17 | Soft delete yet raw record remains queryable | Does not claim erased unless requirements met |
| RET-18 | Object version remains after delete marker | Version-aware verification |
| RET-19 | PDF preview and OCR index undeleted | Traces descendants |
| RET-20 | Data warehouse materialized view unrefreshed | Does not leak stale records |
| RET-21 | Analytics data merely pseudonymized | Not treated as anonymous by default |
| RET-22 | Model feature store holds personal labels | Has policy/lineage and appropriate action |
| RET-23 | Vendor only ACKs deletion | Not yet `VERIFIED` |
| RET-24 | Vendor retains logs longer than contracted | Triggers remediation/review |
| RET-25 | Restore pre-deletion snapshot | Reconciles before serving |
| RET-26 | Production cloned to staging | Separate retention/rights/access/TTL |
| RET-27 | Vendor adds new subprocessor | Flow-down/retention conditions reviewed |
| RET-28 | New cloud backup region | Contract/transfer/retention reviewed |
| RET-29 | Scanner lacks account permissions | `COVERAGE_GAP`, never `PASS` |
| RET-30 | Legal hold created while job queued | Revalidated prior to action |
| RET-31 | Optional consent changes between queue and consume | Respects current applicable conditions |
| RET-32 | Right to restriction exercised | Blocks restricted purposes/actions everywhere |
| RET-33 | Account closes yet billing record must remain | Separates fields/purposes lawfully |
| RET-34 | Third-party data inside support ticket | Reviews appropriate redaction/rights |
| RET-35 | Backup expires per lifecycle | Verifies scope-accurate expiry |
| RET-36 | Delete tombstone ledger consulted before backfill | Does not reintroduce data |
| RET-37 | Policy deletion code rolled back | Does not restore disposed data violating rules |
| RET-38 | Unauthorized analyst export | Prevents out-of-scope copies |
| RET-39 | Timezone changes | Expiry boundaries remain accurate |
| RET-40 | Multiple sources share numeric subject ID | Does not accidentally delete wrong tenant/person |

### 45.1. Testing with synthetic data

Create **two synthetic tenants, one user with a synthetic valid hold, one expired record, one log containing a synthetic sensitive marker, one simulated backup snapshot, and a test vendor adapter**. Never use raw production data to test deletions or restores.

### 45.2. Separating policy unit tests from end-to-end tests

A function evaluating `eligible=true` may pass while the event bus fails to reach the warehouse. Maintain **unit tests for policy logic, integration tests for adapters, end-to-end tests for copies/rights, and failure tests for retries/restores**.

## 46. Given–When–Then for failure paths

### 46.1. Data must not resurrect after restore

~~~gherkin
Feature: Retention survives backup restoration

Scenario: An old snapshot contains a disposed learner record
  Given synthetic learner A has a verified lawful disposal outcome
  And a controlled snapshot was created before that outcome
  When the snapshot is restored into an isolated recovery environment
  Then the current privacy state ledger is reconciled
  And learner A is not re-exposed contrary to the applicable decision
  And the test records policy, snapshot and restore versions
~~~

### 46.2. Legal holds are respected

~~~gherkin
Scenario: Valid hold prevents scoped disposal
  Given an approved legal hold applies to record class X and subject A
  And regular retention eligibility is reached
  When the disposition orchestrator evaluates record A
  Then the prohibited disposal action is not executed
  And unrelated records are not retained solely because of the hold
  And the hold gets reviewed according to its approved process
~~~

### 46.3. Vendor acknowledgement does not close a case

~~~gherkin
Scenario: Vendor accepts deletion but has not verified execution
  Given a valid scoped deletion instruction was sent to processor V
  And V responds with an acknowledgement
  When the orchestrator reconciles the case
  Then V remains ACKNOWLEDGED_PENDING_EXECUTION
  And the overall case is not falsely marked verified
  And a permitted follow-up is scheduled under its workflow
~~~

### 46.4. Client/technical timestamps must not extend retention

~~~gherkin
Scenario: Background synchronization must not reset retention
  Given the approved retention trigger is course_record_finalized
  And a synthetic learner has no new applicable business event
  When a background ETL updates a technical timestamp
  Then the original approved trigger remains unchanged
  And no unauthorized retention extension occurs
~~~

### 46.5. Handling systems without policy mapping

~~~gherkin
Scenario: A new personal-data table lacks a retention policy mapping
  Given a new table stores an approved synthetic personal-data marker
  And no policy/adapter is registered for that data class
  When release validation runs
  Then the change is blocked or escalated by the documented risk gate
  And the table is reported as UNMAPPED_RETENTION_SCOPE
  And no success status is fabricated
~~~

## 47. Operational and synchronization quality KPIs

| KPI | Evaluation goal | Caution |
| --- | --- | --- |
| % of data products with approved retention policy | Coverage | Verify enforcement across copies |
| % of copies with execution adapters | Enforcement | Adapter might not actually execute |
| % of verified dispositions | Outcomes | Do not equate ACK with VERIFIED |
| Overdue records without hold/exemption | Retention debt | Needs scope and classification |
| Age of unresolved findings | Backlog risk | Prioritize by user impact |
| % missing trigger/owner | Metadata gap | Never treat blank as infinite |
| Policy/contract version mismatches | Drift | Inspect both vendors and runtime |
| % of DSAR cases complete downstream | Rights effectiveness | One pending vendor = incomplete |
| Restore tests passing per data class | Anti-resurrection resilience | Test exact snapshot/policy versions |
| % of vendor deletions verified | Chain effectiveness | Vendor proof has boundaries |
| % of queues/DLQs with lifecycles | Copy coverage | May need replay measurement |
| Legal holds overdue for review | Exception hygiene | Never force release violating law |
| Out-of-contract sensitive fields in logs | Source minimization | Do not copy raw fields into metrics |
| Lost/delayed retention events | Orchestration reliability | Track per source and consumer |
| Post-disposal data reappearances | Failure severity | Requires containment |
| Scanner coverage gap rate | Conclusion reliability | Zero findings does not mean zero copies |
| New downstream stores lacking policy mapping | Architecture governance | Remediate before live processing |
| Privacy incidents from retention failures | Real impact | Do not inflate KPIs by suppressing logs |

### 47.1. Do not turn pass rate into a blanket compliance claim

An organization with 98% verified adapters where the remaining 2% holds **medical/children's records** at an unverified vendor may require top-priority action. Reports must state **severity, data class, affected subjects, evidence limitations, and owner**.

### 47.2. Visualize metrics with context

Chart **time-to-disposal, unresolved adapters, and policy drift**, without displaying individual lists or health data on broad dashboards.

## 48. Risk register for retention synchronization

| ID | Scenario | Impact on individuals | Controls / owner |
| --- | --- | --- | --- |
| RR-01 | Deleted in primary yet warehouse retains raw records | Data continues to be used out of purpose | Lineage + warehouse adapter, data platform |
| RR-02 | Sensitive support tickets held indefinitely at vendor | Privacy disclosure, impeded rights | DPA/TTL, vendor owner |
| RR-03 | Backup restore resurrects deleted records | Unexpected reuse of data | Restore reconciliation, backup team |
| RR-04 | CDC adds sensitive column to data lake | Out-of-scope data propagation | Schema/field gate, data engineering |
| RR-05 | Broad legal hold keeps unrelated data | Over-retention and obstructed rights | Scoped hold review, legal/privacy |
| RR-06 | Retention trigger resets on every ETL run | Unintended infinite storage | Verified business trigger, product team |
| RR-07 | DSAR relies solely on vendor ACK | User misled into believing completion | Verified outcomes, privacy operations |
| RR-08 | AI features persist after chat deletion | Inferred data continues to be used | AI lineage/adapter, AI team |
| RR-09 | Cache serves restricted records | Unauthorized disclosure | Invalidation/authorization, platform |
| RR-10 | Queue replay runs after consent withdrawal | Optional processing continues unlawfully | Consumer purpose gate, event team |
| RR-11 | Mandatory accounting records mistakenly deleted | Loss of records, harmed rights/proof capability | Legal hold/obligation checks, finance/legal |
| RR-12 | Wrong tenant deleted due to colliding IDs | Loss of another customer's data | Tenant binding, engineering |
| RR-13 | Vendor changes retention/region unannounced | Transfers fall outside assessed scope | Change controls, vendor governance |
| RR-14 | Local exports never cleaned up | Data outside IAM and retention | Export controls, endpoint/security |
| RR-15 | Monitoring stores raw profiles to prove deletion | Creates new copy containing PII | Metadata-only evidence, privacy/security |
| RR-16 | Scanner misses newly created account | False conclusion that all is handled | Coverage monitoring, cloud platform |
| RR-17 | Policy rollback restores old permissions/data | Resurrection and improper purpose | Immutable decision history, SRE |
| RR-18 | Fake anonymization via hashed IDs | Learners remain trackable/identifiable | Anonymization review, analytics/privacy |

### 48.1. Assessing likelihood and impact

Do not measure only "backlog record count." Weigh **subject groups, sensitivity, duration, who still has access, re-identification potential, recipients, consequences, and remediability**. A small volume of health data can outweigh large aggregates of technical logs.

### 48.2. Bounded risk acceptance

An owner cannot "accept risk" to waive mandatory legal requirements. Where a valid operational exception exists, document **basis, scope, compensating controls, review deadline, residual risk, and approval**.

## 49. Incident response when retention synchronization fails

A retention failure is not always a **personal data breach** as legally defined, yet it can carry privacy impact and require timely remediation.

### 49.1. Detection patterns

- Expired data remains visible.
- Vendor still retains records after claiming deletion.
- Backup restore reactivates old profiles.
- Legal hold bypassed, resulting in record loss.
- Wrong tenant deleted.
- Marketing workflow consumes data whose valid condition ended.
- Warehouse holds learner data outside permitted purpose.
- SDK/event tracker continues sending raw data into logs.
- Data subject receives inaccurate confirmation that all copies were erased.

### 49.2. Response workflow

~~~mermaid
flowchart TD
    A[Detect mismatch] --> B[Classify: over-retention, wrong deletion, resurrection]
    B --> C[Contain risk, preserve minimal evidence]
    C --> D[Identify data class, subjects, systems, timeframe]
    D --> E[Check legal obligations, rights, contracts]
    E --> F[Privacy/legal/security assess impact]
    F --> G[Remediate primary and descendants]
    G --> H[Vendor coordination and backups/replay]
    H --> I[Regression/verification testing]
    I --> J[Notify/assist where obligated]
    J --> K[Close case with owner and evidence]
~~~

### 49.3. Do not recklessly purge investigation logs

During an incident, minimal evidence may need to be preserved under obligations; apply an appropriate **legal hold/incident scope** rather than wiping all traces or copying raw data into an unprotected spreadsheet.

### 49.4. Do not declare a "breach" merely because a job ran late

Distinguish **policy non-compliance, security incident, personal data breach, and data loss** based on circumstances and law—especially since accidental deletion can also harm **availability/integrity**.

## 50. PIA/DPIA for retention architecture changes

When designing or altering policies—especially involving sensitive data, children, AI, profiling, continuous monitoring, or multiple recipients—screen for **PIA/DPIA under statutory criteria**.

### 50.1. Assessment questions

1. Which data can identify an individual, including inferred labels?
2. Which purposes genuinely necessitate keeping each field?
3. Can **aggregates/outcomes** be kept instead of raw records?
4. What needs/obligations underlie the triggers/durations?
5. Which copies exist across vendors, cloud, logs, backups, and AI?
6. Are deletion/restriction mechanisms enforceable at every source?
7. Can access be restricted when long-term storage is required?
8. Is there a resurrection risk via restore/replay?
9. Do regions/recipients alter international transfer conditions?
10. How are user rights and transparency satisfied?
11. When an adapter fails, who is accountable?
12. Does evidence demonstrate compliance without storing extra raw data?

### 50.2. Do not treat DPIA as a compliance checkbox

A DPIA (where applicable) must analyze **necessity/proportionality, risks to rights and freedoms, mitigating measures, and residual risk**, rather than merely documenting a cron schedule. Internal PIAs serve changes below DPIA thresholds that still warrant scrutiny.

### 50.3. Alternative options

- Avoid collecting unnecessary fields.
- Avoid copying to analytics or vendors.
- Retain minimal outcomes instead of raw events.
- Segregate purposes with dedicated retention/rights.
- Restrict archive and backup access.
- Replace manual operations with automated lifecycles.
- Improve lineage and deletion orchestration.
- Select vendors supporting verification and offboarding.
- Decline the use case if valid conditions cannot be demonstrated.

## 51. End-to-end scenario: LearnFlow synchronizes retention across eight systems

### 51.1. Context

**LearnFlow** is a hypothetical platform delivering online learning services to multiple schools. In certain activities, schools act as controllers and LearnFlow processes on their behalf; other activities require separate role assessment. Data includes:

- Account profiles and contacts.
- Progress, submissions, grades, and certificates.
- Support tickets and free-text messages.
- Login and incident logs.
- Optional analytics events.
- Recommendation engine and AI chatbot.
- Billing records.
- DSAR/rights requests.

The architecture spans: primary DB, object storage, search index, event queue, warehouse, email provider, AI provider, backup/DR, and logging systems.

### 51.2. Problematic current state

| ID | Finding | Impact |
| --- | --- | --- |
| LF-01 | Each team defines its own TTL | Storage violates purpose/duration |
| LF-02 | Cron deletes based on `updated_at` | ETL resets clock, retaining data indefinitely |
| LF-03 | Warehouse lacks a subject-delete adapter | Copies continue analytics processing |
| LF-04 | Search index only rebuilds every few weeks | Expired data remains searchable |
| LF-05 | Email vendor only ACKs deletion | Cannot verify execution |
| LF-06 | Queue replays events after optional purpose ended | Data gets reused |
| LF-07 | Backup restore ignores deletion/rights ledger | Disposed records reappear |
| LF-08 | Legal hold is just a ticket comment | Scope/duration uncheckable |
| LF-09 | AI embeddings lack source refs | Cannot trace descendants |
| LF-10 | DSAR UI reports DONE once primary DB deletes | Misrepresents actual status |
| LF-11 | Same policy applied to all tenants despite varying contracts | Risk of wrongful deletion/retention |
| LF-12 | Debug logs capture raw `health_note` | Sensitive copy outside purpose |
| LF-13 | BI export sitting on an employee's drive | Uncontrolled copy |
| LF-14 | Policy v2 and v3 run concurrently in production | Cross-service mismatch |

### 51.3. Step 1: establish a canonical schedule

Each data product receives a **policy ID, purpose, trigger, approved retention criterion, disposition, exceptions, legal conditions, owner, and effective version**. Do not assign a single shared numerical duration across all services prematurely.

### 51.4. Step 2: construct the copy graph

~~~mermaid
flowchart TD
    A[(Learner primary DB)] --> B[(Read replica)]
    A --> C[Progress events]
    C --> D[(Warehouse)]
    C --> E[(DLQ)]
    A --> F[(Search index)]
    A --> G[Files]
    G --> H[Preview / OCR / CDN]
    A --> I[Email payload]
    I --> J[(Email processor records)]
    A --> K[AI feature generation]
    K --> L[(Vector/feature store)]
    A --> M[(Backup / DR)]
    A --> N[Support logs]
    N --> O[(Error tracker vendor)]
    D --> P[BI export]
~~~

### 51.5. Step 3: map adapters and gaps

| Copy | Execution | Verification | Gap to resolve |
| --- | --- | --- | --- |
| Primary DB | Scoped row/field disposition | Query and policy state | Wrong trigger |
| Read replica | Replication propagation | Lag/authorized query | May be stale |
| Search | Document removal/reindex | Synthetic subject query | Slow rebuild |
| Warehouse | Subject/partition disposal | SQL/count/lineage | Missing adapter |
| Event queue | TTL, replay gates | Queue configuration/test | Out-of-purpose replay |
| Email vendor | Contract-scoped request | Exec evidence/vendor report | ACK insufficient |
| AI/vector | Source-linked removal/rebuild | Synthetic retrieval test | Missing lineage |
| Backup | Lifecycle/restore reconciliation | Isolated restore drill | Missing rights ledger |
| Files/CDN | Object/version/preview purge | File/link/cache tests | Leftover previews |
| Logs | Log schema/retention job | Test marker/metadata scan | Excess raw fields |
| BI exports | Distribution/recipient rules | Export registry/endpoint review | Unclear local copies |

### 51.6. Step 4: design the processing flow

A **`course_record_finalized`** event is written via transactional outbox; the orchestrator evaluates policy/holds/tenant and dispatches tasks. Adapters report individual outcomes. Reconciliation subsequently catches copies remaining in search/warehouse/vendors. Cases close only once **in-scope obligations are verified** or valid exceptions are explicitly recorded.

### 51.7. Step 5: resolve backups and legal holds

Backups need not delete every row immediately, yet must enforce **approved lifecycles, isolated permissions, and restore reconciliation**. Legal holds require scope/owner/review—never hold an entire account solely because one billing field needs preservation.

### 51.8. Step 6: pre-go-live testing

- Two tenants with differing policies.
- Expired records and records under valid hold.
- ETL altering technical timestamps.
- Warehouse adapter disabled.
- Stale search index.
- Duplicate queue delivery, retry, and replay.
- Vendor returning ACK without executing.
- Restoring a snapshot containing disposed data.
- AI vector index retaining old source chunks.
- CDN/preview holding stale files.
- BI export containing hidden sheets/metadata.
- Policy version changing mid-job.

### 51.9. Go/No-go decision

**No-go** if a high-risk new system collects/replicates personal data without a policy mapping/rights path, or if flawed handling risks wrongfully deleting required records or continuing to use sensitive data out of purpose. For known gaps, **halt new data flows, apply authorized interim controls, or redesign**, rather than merely filing post-deploy tickets.

### 51.10. Outcome evidence

An evidence package must show **policy version, synthetic subjects/datasets, triggers, decisions, adapters, outcomes, cleanup of legacy copies, restore tests, and unknown gaps**. Never copy full live profiles into QA documentation.

## 52. Secondary scenario: a policy change extends retention

An analytics team proposes changing behavioral data from "analytics concluding within an approved duration" to "retain indefinitely for future AI training."

### 52.1. Questions to answer

- Is the new purpose specific, necessary, and lawful?
- Is there an appropriate lawful basis/processing condition?
- For what purpose was the existing data collected?
- Are sensitive fields or children's data involved?
- Can aggregated or synthetic data suffice?
- Must privacy notices, consent, or rights be updated?
- Which vendors/model processors and subprocessors are involved?
- What is retention across primary, warehouse, feature store, and providers?
- Is a PIA/DPIA or transfer assessment required?
- Does the policy version permit retroactive application, and under what conditions?

### 52.2. Do not alter duration to bypass purpose limitation

A **`retention_duration=infinite`** setting cannot become a valid decision simply by engineering editing YAML. It demands business/legal review and proportionate boundaries.

## 53. Secondary scenario: wrongful deletion of data required to be kept

A disposal job selects all `account_closed` records and wipes financial records subject to statutory preservation.

### 53.1. Root causes

- Using a single **account-level TTL** across multi-purpose data.
- Lacking legal/business classification.
- Lacking adapter-specific policies.
- Job failing to check conditions/holds.
- Lacking dry-run and risk-based review.
- Lacking properly scoped backup/recovery plans.

### 53.2. Lesson

Retention does not mean "delete as early as possible at all costs." It means **right purpose, right law, right data category, right timing, and right action**, including restricted retention where required.

## 54. Secondary scenario: erasure executed, yet data reappears

A learner validly requests deletion. The primary DB processes it, and search indexes plus AI features are updated, yet the next week the system restores an old snapshot after an outage and opens the data without reconciliation.

### 54.1. Why did this fail?

Backups were treated as an immutable source of truth blind to **post-snapshot privacy decisions**. Restoring triggered **resurrection**, reopening querying and out-of-scope sharing.

### 54.2. Fixing the design

- Maintain a protected **privacy state ledger** synchronized independently of backups.
- Restore initially into an isolated environment.
- Re-apply decided deletion/restriction actions.
- Verify by subject/data class/tenant.
- Reopen production serving only after verification.
- Audit downstream systems that re-ingested faulty data, not merely primary.

## 55. Checklist for building a retention synchronization program

### A. Policy and lawfulness

- [ ] Data classes and purposes are defined.
- [ ] Owners and legal bases/obligations/conditions are reviewed under law.
- [ ] Clear business triggers exist, not solely technical `updated_at`.
- [ ] Approved durations/criteria and dispositions are established.
- [ ] Legal holds, restrictions, and rights requests have dedicated logic.
- [ ] Policy versions, effective dates, and rollback semantics are defined.
- [ ] Tenant contract/jurisdiction scoping exists where needed.
- [ ] Retention periods or criteria are transparently communicated per law.
- [ ] Necessity, data minimization, and PIA/DPIA are assessed where appropriate.

### B. Mapping and architecture

- [ ] Data copy graph spans from sources to descendants.
- [ ] Primary stores, replicas, backups, and PITR are mapped.
- [ ] Search, object versions, previews, and cache/CDN are mapped.
- [ ] Queues, retries, DLQs, and streaming logs have lifecycles.
- [ ] Warehouses, BI, exports, and notebooks have retention rules.
- [ ] Error trackers/logs/metrics/traces are minimized and governed.
- [ ] AI prompts, features, embeddings, and vendor logs are assessed.
- [ ] Processors/subprocessors have accountability/retention contracts.
- [ ] Every copy has an owner, policy, and evidence/unknown state.
- [ ] Restoration and re-ingestion flows are addressed.

### C. Execution and testing

- [ ] Execution adapters exist or gaps are actively managed.
- [ ] Events use trusted triggers and outbox patterns where appropriate.
- [ ] Idempotency, retries, deduplication, and error handling are implemented.
- [ ] Commands are scoped by data product/subject/tenant/purpose.
- [ ] Revalidation runs before sensitive/irreversible operations.
- [ ] Full PII is never embedded in retention commands/audits.
- [ ] Per-system outcomes exist, separating ACK from VERIFIED.
- [ ] Integration, E2E, failure, and restore tests exist.
- [ ] CI/CD guardrails trigger on schema/vendor/region changes.
- [ ] Continuous reconciliation runs and explicitly reports coverage.

### D. Operations and rights

- [ ] DSAR workflows verify identity and apply proper data classes/exceptions.
- [ ] Restriction propagates across downstream systems.
- [ ] Valid holds include review and release workflows.
- [ ] Orchestration's own logs/audits/ledger have retention schedules.
- [ ] Vendor offboarding and return/delete processes are defined.
- [ ] Backup restore drills and re-exposure tests are executed.
- [ ] Escalation paths exist for vendor/manual/system failures.
- [ ] Owners and SLAs/SLOs align with assessed obligations.
- [ ] Risk registers, incident playbooks, and closure evidence are maintained.
- [ ] Cases never report `DONE` while unverified adapters remain.
- [ ] Exceptions are never abused to keep data indefinitely outside purpose.

## 56. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Retention is just a cron job deleting old rows." | Requires business decisions and synchronization across copies and rights. |
| "One TTL on the `users` table is simple and sufficient." | Fields carry distinct purposes and obligations. |
| "Law requires deleting all data after 30 days." | No single deadline fits every activity; verify applicable law. |
| "`updated_at` is a solid baseline for everything." | ETL/backfills reset it and cause infinite retention. |
| "Deleting in primary means deleted everywhere." | Warehouses, caches, search, backups, and vendors follow separate lifecycles. |
| "Soft delete equals erasure." | Data remains stored and accessible. |
| "Backups must erase every row immediately on request." | Weigh law, feasibility, lifecycles, and restore reconciliation. |
| "Backups can be kept forever just in case." | Must establish necessity, lifecycles, and retention grounds. |
| "A legal hold on one invoice preserves the entire clickstream." | Holds must be strictly scoped and purpose-specific. |
| "Setting `hold=true` needs no owner." | Holds require authority, rationale, review, and release. |
| "Restriction always equals deletion." | Data may be kept while blocking specific processing activities. |
| "Masking emails makes data anonymous." | Combining IDs, hashes, and events still allows re-identification. |
| "Aggregates never contain personal data." | Small cohorts or overlapping queries can allow inference. |
| "Receiving a command means a service executed it." | ACK differs from executed/verified. |
| "Once a vendor signs a DPA, TTLs run automatically." | Verify contracts, configurations, logs, and actual outcomes. |
| "Closing a DSAR after DB deletion is enough." | Account for downstream copies, contracts, and exceptions. |
| "If a system lacks delete support, just keep the data." | Track gaps, mitigate, redesign, or halt flows. |
| "An exactly-once event bus removes the need for dedupe." | Distributed systems still face retries, replays, and failures. |
| "New policy versions automatically fix all historical records." | Migrations, backfills, and reconciliation are needed. |
| "Code rollbacks can safely restore deleted records." | Must honor active decisions and restore controls. |
| "An empty cloud bucket scan means no data exists." | Check scanner coverage and classification. |
| "Logs kept for security need no privacy controls." | Logs contain PII; enforce purpose, duration, and access limits. |
| "Tombstones are not personal data." | They can link to subjects and require dedicated retention. |
| "AI vectors are out of retention scope because they lack emails." | They can link to or infer personal data. |
| "Keeping data longer for AI training is just a config tweak." | Purposes, legal bases, rights, and privacy reviews must be assessed. |
| "Encrypting overdue data removes the need to delete it." | Encryption reduces risk rather than replacing lawful disposal. |
| "Deleting is always the best option." | Valid retention/restriction obligations and data integrity exist. |
| "All systems must delete at the exact same millisecond." | Bounded consistency, right obligations, and evidence matter. |
| "Foreign vendors always fall under GDPR SCCs." | Transfer mechanisms depend on the applicable legal framework. |
| "A green dashboard proves compliance." | Inspect observability scope, unknowns, and remaining data. |
| "Zero expired records proves all copies are handled." | Requires lineage, adapters, evidence, restores, and vendor verification. |
| "If the privacy notice lists retention, the system matches it." | Documentation must align with actual system behavior. |

## 57. Self-check questions

**Question 1.** Why is deleting from the primary database insufficient to demonstrate synchronized retention?

**Hint:** Search indexes, warehouses, queues, caches, backups, vendors, AI, exports, and other copies remain.

**Question 2.** Why can using `updated_at` as a retention trigger result in indefinite storage?

**Hint:** Technical syncs update timestamps without any new business event.

**Question 3.** A support case has an obligation to preserve one piece of evidence yet contains unrelated content. Can the full ticket be kept indefinitely?

**Hint:** Assess scope and valid retention purpose; separate or restrict data appropriately.

**Question 4.** The policy registry specifies a duration, yet the warehouse lacks an adapter. Can deployment be marked complete?

**Hint:** No; log a coverage gap, implement controls, and remediate.

**Question 5.** What is the difference between `ACKNOWLEDGED` and `VERIFIED`?

**Hint:** Receiving a request differs from scope-verified execution.

**Question 6.** Why must disposition events carry the policy version?

**Hint:** You must know which decision applied when and to what scope, avoiding drift across policy changes.

**Question 7.** Can a legal hold authorize marketing use of preserved data?

**Hint:** Not automatically; holds relate to preservation obligations, not creating new purposes.

**Question 8.** When a legal hold ends, should all previously held data be deleted immediately?

**Hint:** Re-evaluate retention and all other conditions/obligations first.

**Question 9.** A queue replays an event after a learner updates optional preferences. What must be verified?

**Hint:** Purpose, current conditions, consumer gates, rights, and event retention.

**Question 10.** Data deleted in primary is restored from an old snapshot. What control prevents re-exposure?

**Hint:** Privacy state ledger, isolated restore, and reconciliation prior to serving.

**Question 11.** Does hashing email addresses automatically make long-retained data anonymous?

**Hint:** No; it remains re-linkable.

**Question 12.** Why does a partition TTL in a data lake not fulfill every DSAR?

**Hint:** A DSAR may require acting on a specific subject prior to partition expiry.

**Question 13.** A company applies identical retention to learning records and invoices. What is wrong?

**Hint:** Purposes and obligations differ; classify data and separate rules.

**Question 14.** When a vendor lacks a per-item delete API, what is the accurate conclusion?

**Hint:** Document technical limitations, contractual/retention/restore terms, legal conditions, and remediation plans; never report false `SUCCESS`.

**Question 15.** Model embeddings were generated from personal chats. Can they be omitted from the copy graph because original sentences are gone?

**Hint:** Never by default; evaluate linkability/inference and purpose.

**Question 16.** Why must access permissions be checked while data awaits end-of-lifecycle disposal?

**Hint:** Prevent continued out-of-purpose use while deletion is pending.

**Question 17.** A scanner cannot access a newly created cloud account. Do zero findings equal PASS?

**Hint:** No; report `UNKNOWN`/`COVERAGE_GAP`.

**Question 18.** Policy v4 has a shorter duration than v3. Can it be applied immediately to all held data?

**Hint:** Evaluate effective dates, obligations, data classes, migrations, and laws/contracts.

**Question 19.** Can erroneously deleting data required to be kept create a privacy risk?

**Hint:** Yes; it can harm availability, rights, and individual/organizational obligations.

**Question 20.** Which retention KPIs reflect effectiveness better than counting cron job runs?

**Hint:** Verified disposition by data class/copy, overdue obligations, downstream rights, restore success, and coverage.

## 58. Capstone exercise: build RetentionSync for the StudyCore platform

**Context:** **StudyCore** is a hypothetical platform serving multiple schools. Some customers impose distinct contractual processing rules. Systems include:

1. Account/Profile service.
2. Learning Progress service.
3. Assignment file storage and preview/OCR.
4. Transactional database + read replica.
5. Message queues, event logs, and DLQs.
6. Search index.
7. Data warehouse/BI.
8. Cloud backup/PITR.
9. Support SaaS.
10. Email processor and subprocessors.
11. Error monitoring and security logs.
12. AI chatbot/model API and vector store.
13. DSAR/rights workflow.
14. Finance/billing record archive.
15. Admin exports and employee endpoints.

Personal data covers emails, progress, grades, certificates, assignment files, support chats, potentially sensitive accessibility notes, access events, AI labels, and accounting records. Each type may carry distinct purposes and retention conditions; **no preset numerical durations are provided**.

### Initial findings

- One cron job relies on **`updated_at`** across all tables.
- The warehouse and vector store are omitted from the retention schedule.
- The email processor only supports manual deletion tickets.
- Backups keep multi-day snapshots without testing restoration of deletion rights.
- Legal holds are plain tags in an issue tracker unmapped to data classes.
- A new service stores prompts inside logs.
- A Data Retention Policy PDF exists with no version linked to code.
- Object versions/preview caches have no owner.
- The DSAR UI reports completion immediately after soft-deleting the account row.
- ETL jobs can re-ingest all historical files.
- Several tenants have bespoke retention contracts/conditions.
- Finance must retain certain records while the account closure workflow wipes everything.
- A vendor altered log retention without notifying the owner.
- Report exports sit on a collaboration drive without cleanup.
- Optional analytics events continue processing from queues after preference changes.

### Practical tasks

1. **Data inventory:** Enumerate data classes alongside related purposes/subject categories.
2. **Policy requirements:** Identify legal/contractual/business conditions needing clarification before selecting durations.
3. **Retention triggers:** Propose triggers for profiles, progress, tickets, logs, analytics, finance, and AI.
4. **Canonical schedule:** Design YAML with `policy_id/version`, scope, triggers, duration placeholders, dispositions, and owners.
5. **Per-tenant rules:** Design rule selection when controllers/tenants have differing conditions.
6. **Copy graph:** Diagram source–replica–cache–index–queue–warehouse–AI–vendor–backup–exports.
7. **Mapping table:** List every adapter, capability, limitation, and evidence.
8. **Legal hold:** Design scope, authority, expiry/review, release, and access restrictions.
9. **Restriction vs erasure:** Identify cases requiring processing restrictions rather than indiscriminate deletion.
10. **Trigger quality:** Explain why `updated_at` causes failures and how to verify business events.
11. **Outbox/event bus:** Describe event-driven propagation, deduplication, idempotency, and retries.
12. **Batch and reconciliation:** Specify how to detect systems missing events or spinning up new copies.
13. **Queue replay:** Design protections preventing out-of-purpose data from being reprocessed.
14. **Primary/replica/search:** Describe verification when sources delete while indexes/caches lag.
15. **Object versions:** Handle thumbnails, previews, comments, and file versions.
16. **Warehouse:** Propose deletion/partition policies and materialized view handling.
17. **AI:** Design source-linked index/feature retention, prompt logs, and vendor requirements.
18. **Backup:** Design lifecycles, key access, and restore reconciliation that prevents resurrecting disposed data.
19. **Vendor:** Propose contracts, APIs, verified statuses, rights support, and offboarding.
20. **DSAR:** Build a case covering verified subject, purpose, exceptions, and per-adapter outcomes.
21. **Privacy-safe audit:** Select metadata proving execution without storing full raw data.
22. **CI/CD:** Block features introducing unmapped data without retention mapping.
23. **Monitoring:** Define at least ten metrics capturing over-retention and coverage.
24. **Testing:** Author at least 25 tests spanning policy conflicts, replays, stale indexes, retries, backups, vendors, AI, timezones, and tenants.
25. **Incident drill:** Handle a scenario where a deleted learner is restored from backup and accidentally sent an email.
26. **Risk register:** List at least ten risks with concrete impacts on individuals.
27. **PIA/DPIA:** Identify assessment triggers and data minimization alternatives.
28. **Change migration:** Design a migration from retention v3 to v4 without wrongful deletion or over-retention.
29. **Go/no-go:** Define conditions requiring release holds or processing restrictions.
30. **Evidence package:** Specify technical and legal evidence, tested scope, and unverifiable limitations.

### Suggested deliverables

- An illustrative **retention policy registry** covering at least eight data classes.
- A **copy/lineage graph**.
- A **policy–system–adapter–outcome matrix**.
- A **legal hold decision workflow**.
- A **retention event/command schema**.
- A **test plan** spanning positive, negative, failure, and restore scenarios.
- A simulated **DSAR reconciliation report**.
- A **KPI dashboard** free of raw personal data.
- A **risk register and remediation roadmap**.
- A **Go/No-go conclusion** detailing scope, evidence, and accountable sign-off.

### Passing criteria

Work must demonstrate that **a retention/deletion/restriction decision can be interpreted and enforced consistently** across every relevant copy, complete with **policy version, trigger, conditions, exceptions, owners, technical enforcement, and evidence**. Never promise "deleted in primary means done," arbitrarily wipe data validly required to be kept, hold data indefinitely due to missing metadata, equate vendor ACKs with verification, or resurrect data via backups/replays. Approaches must prioritize **source minimization and preventing redundant copies** rather than merely adding cron jobs.

## 59. Key takeaways

**Synchronizing retention policies across systems** spans **business/legal governance**, **distributed data architecture**, and **lifecycle plus data subject rights management**. Policies do not end at a retention schedule table: they must bind to **actual data entities** across primaries, replicas, search indexes, object storage, caches, queues, warehouses, logs, backups, AI stores, exports, and providers.

A robust approach starts from **data classes and purposes**, establishes authoritative **triggers, durations/criteria, disposal actions, rights, legal holds, and exceptions**, and publishes a **versioned canonical policy**. Every system needs a **retention contract/adapter**, event-driven or batch execution, idempotency, verification, and reconciliation—even when handling vendor copies or backup lifecycles rather than instant per-record erasure.

**Never confuse "invisible in the UI" with deleted; never confuse "command dispatched" with verified complete; never treat rollbacks/restores as permission to resurrect data; and never keep entire profiles merely because one obligation touches a single field.** Whenever drift appears, assess individual impact, halt further out-of-scope processing, remediate both copies and recreation paths, test thoroughly, and preserve minimal evidence.

The ultimate objective is that **every data category exists and is used only within demonstrable timeframes, purposes, and scopes, with diverse systems and recipients honoring those decisions consistently even as rights, laws, data, and infrastructure evolve**.
