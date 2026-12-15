# Lifecycle owner: The accountable role for governing the data lifecycle from creation to end-of-life disposal

A booking platform stores customer contact details to confirm appointments, create support tickets, emit events to analytics, write logs, and take backups. After the product is handed over to a new team, the retention policy still says “90 days after ticket closure,” yet nobody knows **who is responsible for confirming the ticket’s purpose has ended, who tracks vendor copies, who approves exceptions, who verifies deletion jobs, or who answers when an audit finds overdue data**.

Having many automated jobs does not mean a system is governed. A **lifecycle owner** is the role responsible for coordinating and being accountable for ensuring data in scope is **collected, processed, shared, retained, archived, and disposed of according to approved purpose and policy**, backed by evidence and handover mechanisms when systems or teams change. This role **does not mean one person personally runs every delete command**, nor **does it grant automatic access** to view all personal data or override retention obligations.

This lesson belongs to the **Data lifecycle** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on data classification and minimization from inventory, sensitivity labeling, purpose definition, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the lifecycle. The lifecycle owner role connects these controls into an **operable and verifiable chain of accountability**.

> **Academic note:** “Lifecycle owner” is not a standardized title defined identically across every organization, law, or framework. An organization might call this role a data lifecycle steward, data product owner, or information asset owner, or assign these duties to a data owner. This lesson uses **an illustrative organizational model**: each defined asset/data product has an accountable lifecycle coordinator; decision authority must align with applicable organizational structure and legal requirements.

After this lesson, learners can:

- Explain **ownership, accountability, stewardship, technical custody, execution, and approval** across the entire lifecycle.
- Distinguish the **lifecycle owner** from data owner, system owner, privacy/legal, security, processor/vendor, DBA, SRE, and retention executor.
- Identify **units of data requiring an owner**, including records, datasets, data products, logs, exports, search indexes, AI/RAG artifacts, backups, and vendor copies.
- Build a **lifecycle inventory**, purpose/label registry, lineage, retention triggers, derived data, record scope, and recipients.
- Design **lifecycle states** from collection/active through retention-only, archive, hold, pending deletion, and deletion verified.
- Build a **RACI**, ownership transfer, exception/hold workflow, deletion failure runbooks, YAML policies, and SQL, JSON, Mermaid, and pseudocode/Java examples.
- Measure ownership quality through **SLOs, access tests, and deletion evidence completeness**.
- Avoid situations where every team is “responsible” yet **no one is finally accountable** when data is retained or shared beyond purpose.

## 1. Real-world problem: data persists even when nobody uses it anymore

Consider a booking system with the following components:

| Storage/processing location | Data | Primary purpose | Risk without an owner |
|---|---|---|---|
| Booking DB | Email, appointment time, status | Booking/confirmation | Retention not updated when purpose changes |
| Support DB | Ticket, free text | Issue resolution | Ticket closed yet notes remain broadly accessible |
| Event broker | Booking events | Business synchronization | Messages/DLQs persist past expiry |
| Logs/traces | Error codes, correlation metadata | Diagnostics | Raw PII leaks into logs and goes unaddressed |
| BI warehouse | Copies and aggregates | Statistics | New dataset contains email with no steward |
| Search/RAG | OCR, chunks, embeddings | Search/support | Source deleted yet index never reprocessed |
| Object storage | Attachments, exports | Support documents | Temporary files lack expiry |
| Backup/DR | Multi-system snapshots | Recovery | Restores reintroduce previously deleted data |
| Notification vendor | Recipient and delivery events | Sending notifications | Unknown downstream retention |
| Test/staging | Fixtures and possible prod copies | Testing | Real data persists long-term without controls |

When every team assumes “the database team will handle deletion,” **policy enforcement breaks at every point where data leaves the database**. A lifecycle owner must know **where data has gone, who owns each copy, and what evidence can be obtained**, even when copies are managed by another team or vendor.

### 1.1. Distinguishing ownership from operations

The lifecycle owner **is accountable for ensuring decisions, executors, and verification exist**, yet:

- Does not necessarily manage the database directly.
- Does not automatically get permission to query sensitive plaintext.
- Cannot unilaterally set a new retention duration against agreements or obligations.
- Must not destroy backups or legal-hold records just to “hit a KPI.”
- Cannot guarantee deletion of third-party copies without verification mechanisms.
- Does not replace privacy/legal counsel in interpreting specific laws.

**Accountability does not mean unrestricted technical privilege.**

## 2. The data lifecycle and decision points

A conceptual model:

~~~mermaid
flowchart LR
    A["Proposed collection: purpose + scope"] --> B["Collect / Create"]
    B --> C["Classify + label + catalog"]
    C --> D["Use / Process"]
    D --> E["Share / Derive"]
    D --> F["Retain active"]
    E --> F
    F --> G{"Purpose and retention review"}
    G -- "Still validly needed" --> D
    G -- "Keep only for obligation" --> H["Retention-only / restricted archive"]
    G -- "Retention condition ended" --> I["Pending disposal"]
    H --> J{"Hold or requirement?"}
    J -- "Present" --> H
    J -- "Ended" --> I
    I --> K["Delete / anonymize per approved method"]
    K --> L["Verify source + copies + evidence"]
    L --> M["Closed / verified or partial review"]
~~~

This is a **governance cycle**, not a mandatory state model for every product. An organization may add **quarantine, restore, correction, suspension, legal hold, incident, or migration**.

### 2.1. Questions the lifecycle owner must answer at each stage

| Stage | Decision question | Type of evidence |
|---|---|---|
| Pre-collection | Which fields are necessary and which purposes are allowed? | Data specification, review |
| Collection | Is out-of-scope data or automatic SDK/log data being collected? | API schema, sampling/contract tests |
| Classification | Do labels match actual categories and sensitivity levels? | Label policy, catalog |
| Active processing | Who may read/edit/export under each purpose? | RBAC/ABAC decisions, tests |
| Sharing | Who are recipients, what is the data schedule, and what are usage limits? | Recipient register, DSA, transfer record |
| Derived data | Are new AI/RAG/BI/cache/log copies created? | Data lineage, DAG, inventory |
| Retention | Which event triggers the retention clock? | Policy version, source event |
| Archive | Who can access data during retention-only? | Restricted access rules |
| Hold | Who has authority to place/lift holds and in what scope? | Hold case/approval |
| Disposal | Where and by what method will data be deleted/anonymized? | Execution manifest |
| Verification | To what extent were copies/backups/vendors processed? | Reconciliation, restore tests, attestations |
| Closure | Are exceptions or unverified dependencies still open? | Evidence report, owner sign-off |

**A single successful job run does not prove the entire lifecycle is compliant.** For instance, the primary DB may delete rows while full-text indexes, attachments, exports, and vendor copies remain untouched.

## 3. Who is the lifecycle owner vs. other roles?

There is no single universal job title, so enterprises must write a clear **role charter**.

| Role | Typical responsibility | Should not be expected by default to |
|---|---|---|
| **Data owner** | Decides data purpose, business value, data access, and usage terms within authority | Configure every deletion cron job manually |
| **Lifecycle owner** | Coordinates decisions and evidence across collect–use–share–retain–delete; ensures executors exist | Act as privacy counsel or DBA |
| **Data steward** | Maintains catalog, data quality, labels, lineage, and metadata | Change retention unilaterally without approval |
| **System/service owner** | Ensures application components adhere to contracts/lifecycle | Authorize data use outside approved purpose |
| **Technical custodian/DBA** | Stores, backs up, restores, and runs approved runbooks | Decide on their own that retention obligations have ended |
| **Security owner** | Handles classification, least privilege, encryption, DLP, incidents | Alone decide legal retention bases |
| **Privacy/legal/compliance** | Advises on and reviews legal/contractual/hold obligations per authority | Directly modify storage systems or data pipelines |
| **Retention/policy owner** | Maintains approved rules, triggers, and policy versions | Self-certify that every system deleted data |
| **Deletion executor** | Runs deletion/anonymization/cleanup per manifests and guardrails | Delete arbitrary data of their own choosing |
| **Auditor** | Independently inspects evidence and exceptions | Be the sole executor of operational jobs |
| **Vendor/processor owner** | Governs contractual commitments, recipients, and external processing evidence | Declare vendor deletion without evidence |
| **Incident lead** | Coordinates containment, assessment, and remediation | Bypass retention/holds during investigations |

### 3.1. Example of decision boundaries

The **Data owner** determines that tickets are needed for support and approves business rules. **Privacy/legal** verifies applicable retention/hold conditions. The **Lifecycle owner** ensures rules are registered, mapped to all copies, assigned an executor, tested, and backed by evidence. **DBA/SRE** deploy jobs under proper permissions. The **Auditor** verifies whether outcomes and exceptions are substantiated.

One person may wear multiple “hats” on small teams, but **execution duties and approval authority** must stay separated to avoid self-granting and self-certification in high-risk scenarios.

### 3.2. Accountability does not mean a single person for the entire company

Organizations can assign lifecycle owners per **data product/dataset**, with technical owners for individual systems/sinks. What matters is that **within any defined scope and decision type, it is unmistakable who holds final accountability**, leaving no gap where “Team A thought Team B was handling it.”

## 4. RACI and approval mechanisms

An illustrative RACI matrix:

- **R – Responsible:** executes the work directly.
- **A – Accountable:** accountable for the decision/outcome within scope.
- **C – Consulted:** must be consulted.
- **I – Informed:** kept informed.

| Activity | Lifecycle owner | Data owner | Eng/SRE | Security | Privacy/legal | Vendor owner |
|---|---|---|---|---|---|---|
| Inventory data copies | **A** | C | **R** | C | I | R for vendor copies |
| Set valid purpose | C | **A/R** | C | C | C | I |
| Label/classify data | **A** coordinates | C | R | C | C | I |
| Propose retention trigger | **R** coordinates | **A** business | C | C | C | C |
| Approve legal retention/hold | C | A per policy | I | C | **C/A per authority** | I |
| Apply retention-only restriction | **A** coordinates | C | **R** | C | C | I |
| Run deletion/cleanup jobs | **A** for workflow | C | **R** | C | C | R for vendor part |
| Verify derived data | **A** | I | **R** | C | C | R for external part |
| Request vendor copy disposal | **A** coordinates | C | I | C | C | **R** |
| Review exceptions/coverage gaps | **A** | C | R | C | C | C |
| Close asset lifecycle | **A** per charter | C | R evidence | C | C | C |

**Note on RACI:** This illustrative table intentionally separates **A for lifecycle workflow outcomes** from **A for business/legal decisions**. When adapting to a real organization, assign a **single final A per decision in scope**, avoiding ambiguous dual approvals in the same cell. Some organizations place retention A under Records Management instead of the data owner.

### 4.1. When conflicts arise

If a product team wants to keep logs longer for debugging convenience while policy mandates a shorter window, the lifecycle owner must not unilaterally rewrite the policy to satisfy the request. Instead:

1. Document the request and proposed new purpose.
2. Assess the minimum granularity truly required; aggregated metrics may suffice.
3. Consult the data owner, security/privacy, and records/legal per authority.
4. Update policy/version/expiry only if approved.
5. Update executors and downstream dependencies accordingly.
6. Retain evidence; never permit unlogged “private email exceptions.”

## 5. Which units need a lifecycle owner?

You do not need an individual owner per row, but every **governance unit** needs clear ownership:

- **Domain/data product:** booking events, support tickets, customer contacts.
- **Dataset/table/collection:** primary contacts, support records, analytics views.
- **Object class:** attachments, exports, reports, OCR sources.
- **Data pipeline:** ETL, CDC, event streams, queues, DLQs, BI transformations.
- **Derived copies:** search indexes, RAG chunks, embeddings, materialized views.
- **Operational copies:** logs, traces, snapshots, caches, backups, staging.
- **External transfers:** vendor exports, processor/subprocessor datasets.
- **Policy exceptions:** legal holds, retention overrides, incident preservation.
- **Decommissioned systems:** migrated or archived data.

### 5.1. Data copies and data assets are not the same thing

A single **data asset** can exist across many systems as a **source of truth**, temporary copy, replica, and derived artifact. An overall owner holds holistic accountability, while **execution owners** govern individual sinks.

Example:

~~~text
Booking Contact Data Product -- Lifecycle owner: Data Governance A
├── Primary PostgreSQL          -- Technical custodian: Booking Team
├── Notification work queue     -- Custodian: Messaging Team
├── Audit/telemetry projection  -- Custodian: Platform Team
├── BI aggregate                 -- Custodian: Analytics Team
├── Search/RAG index             -- Custodian: Search/AI Team
├── Backup/DR snapshots          -- Custodian: Infrastructure Team
└── Vendor delivery copies       -- Contract owner: Vendor Team
~~~

**Holistic ownership does not grant root privileges across every system.** Coordination requires **contracts, events, APIs, and evidence**.

### 5.2. The primary source is not the only lineage origin

A generated PDF or multi-domain aggregate can have **co-ownership** over its contents. Assign one accountable owner for the **output data product**, while upstream owners confirm usage rights and dependent processing.

## 6. Role charter for the lifecycle owner

A **role charter** should define:

| Attribute | What to specify |
|---|---|
| Role identifier | E.g., `lifecycle-owner/booking-contact` |
| Scope | Dataset, tenant, region, purpose, data categories |
| Named accountable person/team | Reachable on-duty group contact, not just an ex-employee’s name |
| Reporting line | Sponsor and escalation mechanism |
| Mandate | Coordinate inventory, state transitions, retention/deletion evidence |
| Decision rights | Approved changes vs. decisions requiring other approvers |
| Exclusions | Cannot lift legal holds or decrypt all data unilaterally |
| Dependencies | Data owner, privacy, security, SRE, vendors, backup owners |
| Cadence | Risk-based periodic reviews and event-driven triggers |
| Required evidence | Asset register, lineage, jobs, outcomes, exceptions |
| On-call/incident | Who responds when deletion fails or a leak occurs |
| Handover procedure | Transition process when owner/team changes |
| Success criteria | Coverage, compliance evidence, remediation backlog |

### 6.1. Never record only a person’s name with no contact path

Writing **owner = Nguyen** on an asset is fragile. Maintain stable team/role references, deputies/escalation paths, valid organizational links, and mandatory handover upon staff changes. Because individual holders change, ownership records need **effective timestamps/versions**.

### 6.2. When an owner is absent

Define backup owners or escalation paths. If no authorized owner exists, apply appropriate restrictive defaults rather than extending retention indefinitely or deleting obligated data by guesswork.

## 7. Lifecycle inventory: minimal yet useful metadata

An asset governance table may track:

| Field | Meaning | Illustrative example |
|---|---|---|
| `asset_ref` | Stable ID of data asset | `booking/contact-records` |
| `parent_source_ref` | Lineage parent | `booking/appointments` |
| `lifecycle_owner_ref` | Accountable person/function | `team/data-governance` |
| `technical_custodian_ref` | System operating team | `team/booking-platform` |
| `data_owner_ref` | Purpose approver | `team/booking-business` |
| `purpose_refs` | Approved purposes | `BOOKING_CONFIRMATION` |
| `classification_ref` | Label/sensitivity tier | `CONFIDENTIAL` |
| `data_categories` | Content type | `PERSONAL_CONTACT_EMAIL` |
| `retention_policy_ref` | Rule reference, not arbitrary days | `BOOKING_CONTACT_RETENTION_V2` |
| `retention_trigger_ref` | Clock start event | `CASE_CLOSED_VERIFIED` |
| `state` | Current state | `ACTIVE` |
| `hold_refs` | Authorized holds | `hold-case-demo-8` |
| `copy_location_refs` | Copy locations | `booking-db,backup,index` |
| `vendor_recipient_refs` | Governed recipients | `approved-notification-vendor` |
| `deletion_executor_ref` | Technical execution owner | `team/retention-jobs` |
| `last_reviewed_at` | Last review timestamp | Per actual system |
| `policy_version` | Revision | `3` |
| `evidence_manifest_ref` | Processing outcome | `lifecycle-job-demo-20` |

**This metadata can itself be sensitive:** customer IDs, service maps, copy locations, vendors, and hold states reveal business architecture. Never dump raw PII into an inventory spreadsheet for review convenience.

### 7.1. Inventory is more than a list of DB tables

Tracked copies can reside in:

- Redis caches and session stores.
- Kafka/event brokers, topic retention, and dead-letter queues.
- CDN/object versions.
- Observability logs, traces, and replays.
- Data warehouses/BI.
- Search indexes and embedding/vector stores.
- Files in CI, test reports, and crash dumps.
- Email attachments and vendor exports.
- Backup sets/snapshots/restore staging.
- Organizational offsite/offline media in scope.

The lifecycle owner must distinguish **inventoried scope** from **unverified blind spots**, rather than claiming full coverage simply because primary databases were cataloged.

## 8. Processing purpose and collection limits apply end-to-end

A common failure: inviting the lifecycle owner only when deletion is needed. By then, dozens of uncontrolled copies already exist.

### 8.1. Review before creating a field

When product proposes adding `secondaryEmail`, ask:

1. Which services actually need it?
2. Which approved purpose covers it?
3. Can a reference ID or assertion replace the raw address?
4. Does it need persistent storage or only session scope?
5. Does another source already contain this value?
6. Will SDKs, logs, BI, and event payloads auto-copy the new field?
7. What labels and access controls must change?
8. Which retention trigger binds to this field?
9. Is there deletion/correction propagation when the field updates?
10. Who owns derived copies and external recipients?

**Preventing redundant copies** is usually cheaper and safer than building dozens of cleanup jobs afterward.

### 8.2. Defining a field–purpose matrix

| Data | Send confirmation | BI monthly count | SRE troubleshooting | Vendor diagnostics |
|---|---|---|---|---|
| Email | Needed at approved delivery boundary | Not needed | Not needed | Not needed for technical bug fixes |
| Appointment time | May be needed | Bucketed by month | Window may suffice | Unnecessary in many cases |
| Error code | Only for error handling | Aggregatable | Needed | May be needed |
| Free-text notes | Only when workflow requires and authorized | Not needed | Not needed | Not included by default |
| Tenant reference | Internal enforcement | Approved aggregate/segmentation | Safe ref only | Per data schedule |
| Raw auth token | Should not be included in payloads | No | No | No |

If a sink does not need email, **field omission at the source** is better than waiting for a downstream consumer to mask it. The lifecycle owner must coordinate contract updates and impact testing.

## 9. Data classification, labeling, and sensitivity review

The lifecycle owner must ensure data categories/classifications are not lost across transformations:

~~~mermaid
flowchart TD
    A["Source dataset + labels + purpose"] --> B["CDC/event"]
    B --> C["Analytics projection"]
    B --> D["Search / OCR"]
    B --> E["Notification payload"]
    C --> F["Derived output classification review"]
    D --> F
    E --> G["Recipient/contract constraints"]
    F --> H["Retention + ACL + deletion lineage"]
    G --> H
    H --> I["Owner review + evidence"]
~~~

### 9.1. When data is transformed

- A **masked email** does not automatically become anonymous.
- **HMAC/tokens** can remain linkable.
- **Aggregates** still carry small-group re-identification risks.
- **Embeddings** can retain source traces or inferable attributes.
- **PDFs/scans** carry hidden metadata or OCR text.
- **Encrypted ciphertext** still has a lifecycle and does not replace purpose/minimization.

Reclassifying outputs must evaluate **remaining content and linkability**, not filenames or naive filters.

### 9.2. Unknown labels

If data sensitivity is unknown, do not default to broad export or extended retention. Mark it **RESTRICT_AND_REVIEW** or an equivalent policy control, assign an owner, and set a deadline to resolve the ambiguity.

## 10. Retention: rules, clock triggers, and states

**Retention** is not just a day count. A minimal rule includes:

- Target data and purpose.
- Trigger event or effective date from a trusted source.
- Approved policy duration/condition.
- Clock/timezone/cutoff semantics.
- Hold/exception precedence.
- End-of-retention action: archive, anonymize, delete, review.
- Scope of copies and processors.
- Change approver.
- Verification and evidence mechanisms.
- Handling errors, missing triggers, and orphan records.

### 10.1. Example failure from choosing the wrong trigger

If policy states “after ticket closure” yet the application uses **ticket creation** time, data can be deleted while a case is still open or kept longer than intended.

A logical rule:

~~~text
retention_eligibility =
    source_record.isClosedVerified
    AND ageSinceApprovedTrigger >= approvedRetentionWindow
    AND noActiveHold
    AND noOtherCurrentRetentionObligation
    AND allPolicyInputsAreVerified
~~~

This snippet expresses conditions only; it does not set a specific duration. **Never guess retention when the trigger is unclear.** Legal/business conditions must be established by authorized roles.

### 10.2. State transition table

| State | Permitted processing purpose | What the lifecycle owner must do |
|---|---|---|
| **DRAFT/PROPOSED** | Usage not yet authorized | Check purpose, fields, and accountable owner |
| **ACTIVE** | Approved business purpose | Monitor labels, access, sharing, and copies |
| **CLOSED_PENDING_RETENTION** | Business workflow ended, verifying clock | Confirm trigger/source event |
| **RETENTION_ONLY** | Retention purpose only | Ensure ACLs/purposes are restricted |
| **ARCHIVED_RESTRICTED** | Conditional long-term storage | Govern access, encryption, restore, metadata |
| **ON_HOLD** | Preserved under valid decision | Track scope, approver, review/expiry |
| **ELIGIBLE_FOR_DISPOSAL** | Eligible for disposal review | Confirm no remaining obligations |
| **PENDING_DELETION** | Disposal manifest issued | Assign executor and monitor |
| **DELETION_PARTIAL** | Processed in some sinks, failed/unknown elsewhere | Track backlog; do not close |
| **DELETION_VERIFIED** | Evidence sufficient within defined scope | Record evidence and closure |
| **UNKNOWN/QUARANTINED** | Cannot determine clearly | Restrict, review, and escalate |

**Never declare deletion complete just because a DB returns “0 rows affected”;** verify record scope, policy validity, and downstream propagation.

## 11. Legal holds and retention exceptions

A **legal hold / preservation requirement** can mandate retaining data slated for deletion. Application depends on record type, scope, and authorized direction. A lifecycle owner must **coordinate**, never invent or ignore holds.

### 11.1. Controlled hold workflow

~~~mermaid
flowchart TD
    A["Data approaching disposal"] --> B["Check verified hold registry"]
    B --> C{"Active hold/obligation?"}
    C -- "Yes" --> D["Restrict to preservation purpose"]
    D --> E["Record scope + owner + review date"]
    E --> F["Periodic hold review"]
    F --> B
    C -- "No" --> G["Confirm disposal eligibility"]
    G --> H["Approved deletion manifest"]
    H --> I["Execution + copy verification"]
~~~

### 11.2. Minimum hold metadata

- Hold case reference.
- Authorized issuer/authority per policy.
- Asset/record scope, tenant/time period.
- Permitted reason category; no need to quote sensitive case files in full.
- Start/effective time and review cadence.
- Restrictions on use/access.
- Copies or vendors requiring preservation.
- Release condition.
- Release approver.
- Audit events and evidence.

### 11.3. What must not be done

- Do not lift a hold prematurely just to meet deletion SLAs.
- Do not turn a hold into broad data access for everyone.
- Do not extend holds indefinitely without review.
- Do not delete data before checking obligations.
- Do not use a hold as justification to reuse data for marketing/AI outside purpose.

When applicable obligations are uncertain, the lifecycle owner must place data under **REVIEW/RESTRICTED** with an accountable owner and authorized review, rather than guessing.

## 12. Archive does not mean “keep quietly where few people look”

**Archival** is a governed storage state. Archives must never become unmanaged folders.

An archive requires:

- Clear purpose and retention policy.
- Assigned owner/custodian and storage location.
- Classification and encryption/key lifecycle policy.
- Tighter access controls than active systems if held only for obligations.
- Sufficient indexing/cataloging to locate and dispose at expiry.
- Integrity and recovery testing.
- Controls over exports, restores, and copies.
- Dedicated deletion/hold semantics.
- Periodic review of whether retained data is still necessary.

### 12.1. Do not “archive” simply by dumping a DB to a bucket

Moving data to object storage **without TTL, holds, ownership, or tracking** merely extends existence in a harder-to-audit form. If the lifecycle owner lacks visibility into bucket structure, object versions, or backups, archiving can worsen data minimization.

### 12.2. Retention-only must restrict purpose

A support record whose customer care task has ended but must remain as evidence **is not automatically authorized for behavioral analytics or AI training**. ACLs and processing contracts must reflect the updated state.

## 13. Deletion: accountability from decision to evidence

Deletion spans multiple layers:

1. **Determine eligibility:** have purpose and retention obligations ended?
2. **Scope:** which assets/records/versions and which copies?
3. **Approve:** who approves the decision per policy?
4. **Execute:** who runs deletion/crypto-erasure/anonymization?
5. **Propagate:** index, cache, DLQ, export, vendor, backup?
6. **Verify:** what did each sink report, and has it been reconciled?
7. **Close/review:** complete, partial, or blocked?
8. **Monitor relapse:** could restore/CDC/ETL recreate the data?

### 13.1. Coordinated deletion flow

~~~mermaid
flowchart TD
    A["Approved deletion request / retention event"] --> B["Lifecycle owner validates scope and policy"]
    B --> C{"Hold/obligation conflict?"}
    C -- "Yes / unclear" --> D["BLOCK + review"]
    C -- "No" --> E["Versioned deletion manifest"]
    E --> F["Primary store executor"]
    E --> G["Cache/events/search executor"]
    E --> H["BI/RAG derived executor"]
    E --> I["Vendor/data sharing owner"]
    E --> J["Backup/restore safeguards"]
    F --> K["Collect outcomes"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L{"Evidence sufficient for scope?"}
    L -- "No" --> M["PARTIAL + retry/escalate"]
    M --> K
    L -- "Yes" --> N["Owner sign-off + verified closure"]
~~~

### 13.2. Why a deletion manifest is necessary

A manifest should capture **scope, policy/trigger versions, affected systems, actions, idempotency, expected counts/checks, execution owners, and per-location status**. It does not need to hold raw PII for every affected record.

### 13.3. Do not dilute evidence states

- `REQUEST_ACCEPTED`: request logged.
- `ELIGIBLE`: eligibility criteria met based on current information.
- `EXECUTED_PRIMARY`: primary store reported deletion success.
- `PROPAGATION_PENDING`: derived copies awaiting processing.
- `VENDOR_ACKNOWLEDGED`: recipient confirmed receipt of request, not necessarily deletion.
- `VERIFIED`: sufficient evidence collected within the defined scope.
- `PARTIAL/UNKNOWN`: incomplete or failed at one or more targets.

**Never promote `vendor_acknowledged` to `vendor_deleted_verified`** on the basis of a simple “request received” email.

## 14. Backups, snapshots, and data recovery

Backups serve disaster recovery but also retain records deleted from primary stores. A lifecycle owner must work with the DR owner to establish a **recovery policy that does not reopen expired access or deleted data**.

### 14.1. Mandatory questions

- Which regions, storage systems, or vendors hold backups?
- What backup retention and access policies are approved?
- Is per-record deletion supported, or only backup-set expiration?
- Are there key dependencies and legal holds?
- Do restore tests verify that backups remain readable when needed?
- During restore, are **tombstones/deletion ledgers** or current decisions reapplied?
- Do snapshots contain logs, raw exports, or temporary files?
- Who verifies expiration when a backup set reaches end-of-life?

### 14.2. Do not destroy snapshots to fake compliance

Depending on architecture, backups may not support immediate per-record deletion. Document **technical limitations, narrow access controls, backup retention policies, restore reconciliation controls, and authorized basis**. Never claim all copies were deleted immediately without actual evidence.

### 14.3. Policy-aware restore runbook

A restore may require:

1. Isolating the recovery environment.
2. Reading deletion/correction/revocation decisions newer than the snapshot.
3. Reapplying them from authoritative sources of truth.
4. Verifying current data authorization.
5. Disabling legacy pipelines whose purpose has ended.
6. Opening traffic only after validation and approval.
7. Recording evidence of the restore scope.

**Successfully restoring infrastructure does not mean data policies have been restored accurately.**

## 15. Data lineage and derived data

A single contact datum can spawn many copies and forms:

~~~mermaid
flowchart TD
    A["Booking DB: contact email"] --> B["Notification queue"]
    A --> C["Analytics ETL"]
    A --> D["Support ticket reference"]
    A --> E["Operational log context"]
    C --> F["Warehouse raw staging"]
    C --> G["Aggregate data product"]
    D --> H["Attachments and OCR"]
    H --> I["Search chunks/index"]
    I --> J["RAG context / AI cache"]
    A --> K["Backup / snapshots"]
    B --> L["Approved vendor"]
    F --> M["Export / BI materialization"]
    G --> N["Aggregated output review"]
    L --> O["Recipient/subprocessor copies"]
~~~

### 15.1. Upstream deletion does not auto-propagate

If a contact is deleted in primary storage while **ETL still holds raw email**, propagation must handle the warehouse. If an index was built from tickets, reindex/purge must follow source lineage. If a vendor received plaintext, upstream key rotation does not erase the vendor’s copy.

### 15.2. Lifecycle owner needs downstream contracts

Each consumer should define:

- Permitted inputs, fields, and purposes.
- Source/asset references and versioning.
- How classification/categories are inherited or re-evaluated.
- Retention rules and trigger calculations.
- Correction/deletion handling procedures.
- Error/retry/DLQ semantics.
- Copies, backups, and vendors.
- Accountable owner and evidence callbacks.

### 15.3. Specific concerns for AI/RAG

OCR text, chunks, embeddings, prompt caches, and model responses can all be derived copies. The lifecycle owner must coordinate with the AI team to:

- Avoid feeding unnecessary raw data into ingestion/prompts.
- Preserve source references, ACLs, and classifications.
- Delete/reprocess by source and purpose.
- Constrain model/provider recipients.
- Govern retention/logging/training modes under applicable agreements.
- Enforce access control prior to retrieval and output.
- Assess portions where deletion cannot be verified.

**Never assume embeddings are always anonymous or that deleting the source deletes all derived traces.**

## 16. Sharing and external accountability

When data leaves organizational boundaries, ownership does not disappear. Coordination requires:

| Topic | Question |
|---|---|
| Recipient/purpose | Who receives the data and for what purpose? |
| Fields/records | What minimal subset is transferred? |
| DSA/contract | Are usage limits, onward sharing, retention, and return/delete defined? |
| Subprocessors | Is data passed onward to further third parties? |
| Security | Encryption, access control, incident contact, and audit? |
| Lifecycle | Are corrections, deletions, and expiries communicated? |
| Evidence | What evidence proves the recipient processed the instruction? |
| Change | When a contract ends or vendor changes, who checks copies? |

### 16.1. Vendor processing does not replace internal accountability

A vendor may act as executor/custodian for a copy, yet the internal lifecycle owner must still know **the contract owner, request workflow, and processing status** within organizational accountability boundaries.

### 16.2. Do not send broad payloads to vendors for convenience

If a vendor only needs an error code, forwarding the entire ticket/email and asking them “not to look” is insufficient. The owner must coordinate **vendor-safe projections**, export gateway policies, and recipient evidence.

### 16.3. Contract termination

Evaluate lingering exports, backups, subprocessor copies, and access tokens. **Revoking a download link does not delete already downloaded files.** Resolve each item against actual evidence and contractual rights.

## 17. Ownership transfer when teams or products change

Ownership breakdowns frequently occur during team reorganizations, system mergers, or staff departures. Many organizations update a dashboard’s service owner without transferring **retention rules, holds, vendor obligations, and deletion backlogs**.

### 17.1. Handover checklist

1. Asset/data product inventory, purposes, and classifications.
2. Retention rules, triggers, and effective versions.
3. Active holds and access restrictions.
4. Lineage, systems, copies, and vendors.
5. Deletion jobs, schedules, failures, and open exceptions.
6. Backup/restore dependencies and DR owner.
7. Access controls, key management, and secrets/credentials ownership.
8. Runbooks, SLOs, dashboards, alerting, and escalation.
9. Incident history affecting lifecycle state.
10. Approval/authority boundaries.
11. Evidence manifests and audit contacts.
12. Start/end dates for old and new owner permissions.

### 17.2. Avoid unowned gaps

Design **effective-dated ownership** or confirmed handovers:

~~~text
ASSET booking/contact:
  lifecycle_owner_old = team-a
  lifecycle_owner_new = team-b
  handover_status = ACCEPTED
  effective_from = approved_time
  open_exceptions = [tracked refs]
  old_owner_access_revocation = scheduled_and_verified
~~~

Never update the owner field first and look for someone willing to accept accountability afterward. **Ownership acceptance** must be explicit, with escalation if stalled.

### 17.3. Decommissioning does not erase accountability

When retiring a legacy system, decide what data to migrate, archive, or delete, how backups are retained, who retains decryption capability, and what happens to vendor copies. Shutting down an application deployment is not enough to close the data lifecycle.

## 18. Lifecycle owner policy in YAML

A policy **does more than specify retention periods**—it connects accountability, data scope, triggers, obligations/holds, copies, and verification. The YAML below is an **illustrative learning schema**, not default configuration for Spring Boot or any specific data governance platform.

~~~yaml
policy_id: BOOKING_CONTACT_LIFECYCLE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
state: APPROVED_EXAMPLE
policy_version: 1

asset:
  ref: booking/contact-records
  source_of_truth_ref: booking/appointments
  classification_ref: BOOKING_DATA_LABELS_V3
  categories:
    - PERSONAL_CONTACT_EMAIL
    - CUSTOMER_CONTACT_METADATA
  purpose_refs:
    - BOOKING_CONFIRMATION
    - VERIFIED_SUPPORT_CONTACT

ownership:
  accountable_lifecycle_owner_ref: team/data-governance
  business_data_owner_ref: team/booking-business
  technical_custodian_ref: team/booking-platform
  retention_approver_ref: role/retention-authority
  legal_hold_approver_ref: role/preservation-authority
  deletion_executor_ref: service/retention-executor
  backup_owner_ref: team/infrastructure
  external_copy_owner_ref: team/vendor-management
  escalation_owner_ref: team/security-governance
  on_missing_owner: RESTRICT_AND_ESCALATE
  ownership_transfer_requires_acceptance: true

retention:
  rule_ref: BOOKING_CONTACT_RETENTION_APPROVED_V2
  trigger_ref: VERIFIED_PURPOSE_END_EVENT
  require_verified_trigger: true
  require_current_policy: true
  require_hold_and_obligation_check: true
  on_ambiguous_trigger: BLOCK_DISPOSAL_AND_REVIEW
  on_other_approved_purpose: RETAIN_FOR_THAT_PURPOSE_ONLY
  after_business_use: RETENTION_ONLY

copy_registry:
  required: true
  copy_owners:
    - ref: booking-primary-db
      owner_ref: team/booking-platform
    - ref: notification-queue
      owner_ref: team/messaging
    - ref: analytics-staging
      owner_ref: team/analytics
    - ref: search-rag-index
      owner_ref: team/search-ai
    - ref: backup-snapshots
      owner_ref: team/infrastructure
    - ref: approved-notification-vendor
      owner_ref: team/vendor-management
  unknown_copy: REGISTER_RESTRICT_AND_REVIEW

disposal:
  approval_required_by_policy: true
  versioned_manifest_required: true
  current_state_recheck_before_execute: true
  idempotent_execution: true
  per_copy_result_required: true
  on_partial_failure: RETRY_AND_ESCALATE
  on_unknown_dependency: DO_NOT_DECLARE_VERIFIED
  audit_payloads: FORBIDDEN
  verification_required: true

backup_restore:
  backup_policy_ref: BOOKING_BACKUP_LIFECYCLE_V3
  restore_requires_current_deletion_ledger: true
  restore_requires_current_authorization: true
  preserve_valid_hold: true
  uncontrolled_backup_destruction: FORBIDDEN

sharing:
  recipient_registry_ref: APPROVED_RECIPIENTS_V2
  data_schedule_required: true
  vendor_deletion_followup_required: true
  unknown_subprocessor_copy: ESCALATE

audit:
  store_raw_personal_data: false
  store_raw_secrets: false
  store_asset_scope_ref: true
  store_policy_and_ownership_version: true
  store_outcomes_and_evidence_refs: true
  retention_policy_ref: LIFECYCLE_AUDIT_V2

review_triggers:
  - new_sensitive_field
  - new_processing_purpose
  - new_pipeline_or_copy
  - new_vendor_or_recipient
  - retention_or_hold_change
  - ownership_transfer
  - backup_restore_change
  - incident_or_policy_violation
~~~

### 18.1. What YAML does not prove on its own

Even when declarations are complete, runtime verification is still needed:

- Owners and approvers actively acknowledge accountability.
- Retention triggers are emitted and consumed accurately.
- Active permissions are restricted upon entering RETENTION_ONLY.
- Both primary and downstream copies have functioning executors.
- Backup/restore workflows reapply recent decisions.
- Vendors confirm/process previously received copies.
- Jobs complete within defined scope, beyond mere cron success exit codes.
- New assets/fields stay governed within the registry.

**Policy-as-code must connect to enforcement, monitoring, and evidence**, not sit as unexecuted documentation.

### 18.2. Versions that must be kept distinct

| Version | Purpose |
|---|---|
| Policy version | Rules for purpose, retention, and disposal |
| Ownership version | Who was accountable at decision time |
| Source version | Actual record/dataset state |
| Copy manifest version | Which copies/destinations were in scope |
| Deletion execution version | Executed runs and retries |
| Evidence version | Reconciliation/verification outcomes |

Never rely on one generic `version=3` for everything and guess during failure analysis.

## 19. SQL: metadata registry and governance queries

A simple metadata model in PostgreSQL:

~~~sql
CREATE TABLE governed_data_asset (
    asset_ref TEXT PRIMARY KEY,
    domain_ref TEXT NOT NULL,
    lifecycle_owner_ref TEXT NOT NULL,
    data_owner_ref TEXT NOT NULL,
    technical_custodian_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    state TEXT NOT NULL,
    asset_version BIGINT NOT NULL,
    policy_version INTEGER NOT NULL,
    last_reviewed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE asset_copy_dependency (
    asset_ref TEXT NOT NULL REFERENCES governed_data_asset(asset_ref),
    copy_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    technical_owner_ref TEXT NOT NULL,
    verification_state TEXT NOT NULL,
    last_verified_at TIMESTAMPTZ,
    PRIMARY KEY (asset_ref, copy_ref)
);

CREATE TABLE lifecycle_evidence_event (
    event_ref TEXT PRIMARY KEY,
    asset_ref TEXT NOT NULL REFERENCES governed_data_asset(asset_ref),
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    source_version BIGINT NOT NULL,
    manifest_ref TEXT,
    approval_ref TEXT,
    decision_code TEXT NOT NULL,
    verification_state TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

These tables are **schema sketches**, omitting full constraints, audit controls, encryption/partitioning, per-record hold policies, or transactional outboxes. They must never store plaintext DEKs, raw emails, or file contents inside event logs.

### 19.1. Finding assets overdue for policy review

~~~sql
SELECT
    asset_ref,
    lifecycle_owner_ref,
    state,
    last_reviewed_at
FROM governed_data_asset
WHERE last_reviewed_at IS NULL
   OR last_reviewed_at < :approved_review_cutoff
ORDER BY last_reviewed_at NULLS FIRST;
~~~

The `:approved_review_cutoff` parameter must come from policy. The result is a **review worklist**, not a list automatically eligible for deletion.

### 19.2. Copies lacking sufficient verification evidence

~~~sql
SELECT
    asset_ref,
    copy_ref,
    copy_kind,
    technical_owner_ref,
    verification_state
FROM asset_copy_dependency
WHERE verification_state IN ('UNKNOWN', 'PARTIAL', 'OWNER_MISSING')
ORDER BY asset_ref, copy_ref;
~~~

This covers only **inventoried copies**. If a pipeline creates an unregistered copy, this query will miss it; the lifecycle owner must inspect data catalogs, deployment changes, and actual sinks.

### 19.3. Backlog report by owner

~~~sql
SELECT
    lifecycle_owner_ref,
    state,
    COUNT(*) AS asset_count
FROM governed_data_asset
GROUP BY lifecycle_owner_ref, state
ORDER BY lifecycle_owner_ref, state;
~~~

An owner holding many `RETENTION_ONLY` assets is not necessarily wrong—retention obligations may apply. Always inspect **conditions and evidence**, rather than scoring purely by raw state counts.

### 19.4. Incorrect deletion SQL

~~~sql
-- ANTI-PATTERN: do not run this to enforce retention.
DELETE FROM appointments
WHERE created_at < :arbitrary_cutoff;
~~~

Problems: `created_at` may not be the approved trigger, records may still be ACTIVE or under hold, and the query ignores tenant/scope/dependencies and produces no evidence. **Approved manifests, verified triggers, hold checks, source versions, and execution owners** are required prior to deletion.

## 20. Pseudocode: reviewing lifecycle transition conditions

~~~text
reviewLifecycle(assetRef, recordScope, targetState):
    actor = trustedServiceIdentity()
    asset = catalog.requireVerifiedAsset(assetRef)
    owner = ownershipRegistry.requireEffectiveOwner(assetRef)
    policy = retentionRegistry.requireApprovedPolicy(asset.retentionRef)

    if not authorization.canReview(actor, asset, recordScope):
        return DENY("UNAUTHORIZED_REVIEW")

    if owner is missing or policy is missing:
        return REVIEW("MISSING_OWNER_OR_POLICY")

    source = sourceRegistry.getVerifiedState(assetRef, recordScope)
    if source is missing or source.retentionTriggerUnknown:
        return REVIEW("UNVERIFIED_TRIGGER")

    if purposeRegistry.hasCurrentApprovedPurpose(asset, recordScope):
        return KEEP_ACCORDING_TO_PURPOSE

    hold = holdRegistry.checkCurrentScope(assetRef, recordScope)
    if hold.active or hold.unknown:
        return RESTRICT_AND_REVIEW("HOLD_OR_OBLIGATION")

    eligibility = policyEngine.evaluateCurrent(
        policy, source, recordScope, trustedClock.now()
    )
    if eligibility != ELIGIBLE:
        return eligibility

    copies = lineageRegistry.requireCompleteDependencies(
        assetRef, recordScope
    )
    if copies.incomplete:
        return REVIEW("COPY_COVERAGE_GAP")

    manifest = createVersionedDisposalManifest(
        assetRef,
        recordScope,
        sourceVersion = source.version,
        policyVersion = policy.version,
        ownershipVersion = owner.version,
        dependencyRefs = copies.refs
    )

    auditMetadataOnly(manifest)
    return submitForAuthorizedExecution(manifest)
~~~

**Pseudocode is not production code.** It intentionally refrains from deleting data during the review step; approvals, execution authorization, concurrency guards, and verification remain required.

### 20.1. Why never trust client-supplied flags?

A user could send `retentionExpired=true` or `classification=PUBLIC`. Client inputs **must never replace authoritative sources of truth** from the policy registry, hold registry, and verified business state. Never allow clients to specify arbitrary tenant/record scopes and delete via executor privileges.

### 20.2. Triggers vary across records

- Failed bookings, completed bookings, and disputed bookings may follow different rules.
- A closed ticket may not end every obligation; holds or follow-up support may exist.
- Source events may arrive late or be replayed.
- Policy changes may require re-evaluating older records rather than shifting timestamps blindly.

The lifecycle owner must govern **trigger semantics**, not just cron schedules.

## 21. Pseudocode: idempotent disposal coordinator

~~~text
executeDisposal(manifestRef):
    manifest = manifestRegistry.requireApproved(manifestRef)
    assertTrustedExecutorAndAuthorizedScope(manifest)

    if manifest.status == VERIFIED:
        return ALREADY_VERIFIED

    currentSource = sourceRegistry.getCurrentVersion(
        manifest.assetRef, manifest.recordScope
    )
    if currentSource != manifest.expectedSourceVersion:
        return BLOCK_AND_REEVALUATE("SOURCE_CHANGED")

    currentHold = holdRegistry.checkCurrentScope(
        manifest.assetRef, manifest.recordScope
    )
    if currentHold.active or currentHold.unknown:
        return BLOCK_AND_REVIEW("HOLD_STATUS_CHANGED")

    results = []
    for copy in manifest.approvedCopyDependencies:
        if copy.executorMissing:
            results.add(UNKNOWN_OWNER)
            continue

        response = sendScopedIdempotentCommand(
            copy.executorRef,
            manifest.scope,
            manifest.action,
            manifest.idempotencyKeyFor(copy)
        )
        results.add(verifyCopyOutcome(copy, response))

    evidenceStore.recordMetadataOnly(manifestRef, results)

    if results.allVerifiedForApprovedScope:
        ownerReview.signOff(manifestRef)
        return VERIFIED

    if results.anyFailed:
        scheduleBoundedRetryAndEscalation(manifestRef)
        return PARTIAL

    return UNKNOWN_PENDING_RECONCILIATION
~~~

### 21.1. Retries must not broaden scope

Retry commands need **idempotency keys bound to manifest, operation, and copy** to avoid:

- Deleting a new record reusing the same ID.
- Re-running jobs against outdated policy.
- Expanding recipients via replayed events.
- Double-counting a single outcome.
- Generating duplicate export artifacts as evidence.

A job returning HTTP 200 or “accepted” does not prove backups, indexes, or vendors have completed disposal.

### 21.2. Separating accountability from execution rights

The lifecycle owner can view status, request reviews, coordinate, and sign off on evidence per role; **only limited-authority executors** run actual disposal. Irreversible actions may also require independent approval based on data class and risk.

## 22. Java/Spring Boot: separating review from execution

This Java example focuses on **permissions, scope, and state** using illustrative interfaces, not a complete application.

~~~java
@Service
public final class LifecycleReviewService {
    private final AssetCatalog assets;
    private final OwnershipRegistry owners;
    private final HoldRegistry holds;
    private final RetentionPolicyRegistry policies;
    private final ReviewRequestRepository requests;

    public LifecycleReviewService(
            AssetCatalog assets,
            OwnershipRegistry owners,
            HoldRegistry holds,
            RetentionPolicyRegistry policies,
            ReviewRequestRepository requests) {
        this.assets = assets;
        this.owners = owners;
        this.holds = holds;
        this.policies = policies;
        this.requests = requests;
    }

    @PreAuthorize("hasAuthority('lifecycle:review:request')")
    public ReviewResult requestReview(
            Authentication principal,
            String assetRef,
            String approvedScopeRef) {

        VerifiedActor actor = VerifiedActor.from(principal);
        VerifiedAsset asset = assets.requireVisibleInScope(
                actor, assetRef, approvedScopeRef);

        EffectiveOwner owner = owners.requireCurrent(assetRef);
        if (!owner.canCoordinate(actor)) {
            throw new AccessDeniedException("WRONG_LIFECYCLE_OWNER");
        }

        ApprovedRetentionPolicy rule =
                policies.requireCurrent(asset.retentionPolicyRef());

        HoldCheck hold = holds.checkVerified(
                assetRef, approvedScopeRef);

        if (!hold.isVerified() || hold.isActive()) {
            return ReviewResult.pending("HOLD_REVIEW_REQUIRED");
        }

        // Do not delete data inside the review endpoint.
        return requests.createVersionedReview(
                actor.safeRef(),
                asset.safeRef(),
                approvedScopeRef,
                asset.currentVersion(),
                owner.assignmentVersion(),
                rule.version()
        );
    }
}
~~~

All dependencies are **illustrative interfaces**. Production systems require real authentication/authorization, hold rechecks at execution, data/tenant scoping, transactional outbox or equivalent, retries, approvals, and evidence. `owner.canCoordinate` **is not permission to self-delete**.

### 22.1. Designing APIs by distinct permissions

~~~text
POST /lifecycle/assets/{assetRef}/reviews
  -> owner/reviewer creates review request

POST /lifecycle/reviews/{reviewRef}/approve
  -> authority approves scope per policy

POST /lifecycle/manifests/{manifestRef}/execute
  -> trusted executor; not granted to every owner

GET /lifecycle/manifests/{manifestRef}
  -> authorized owner/auditor reads metadata

POST /lifecycle/assets/{assetRef}/handover
  -> new owner accepts handover
~~~

Never rely on user-supplied `ownerRef` or `tenantId` to authorize access. APIs must validate versions and current policy server-side.

## 23. Audit/evidence: never turn events into a sensitive data store

An event can log:

~~~json
{
  "eventName": "lifecycle_disposal_review",
  "eventTime": "2026-11-30T08:30:00Z",
  "assetRef": "booking/contact-records",
  "scopeRef": "closed-bookings-demo-batch",
  "ownerRef": "team/data-governance",
  "policyRef": "BOOKING_CONTACT_RETENTION_APPROVED_V2",
  "policyVersion": 3,
  "sourceVersion": 12,
  "holdCheck": "VERIFIED_NO_ACTIVE_HOLD",
  "manifestRef": "manifest-demo-42",
  "copyCoverage": {
    "expected": 6,
    "verified": 4,
    "partial": 1,
    "unknown": 1
  },
  "result": "PARTIAL",
  "nextAction": "RECONCILE_MISSING_COPIES"
}
~~~

If only **4/6 dependencies are verified**, never mark **VERIFIED** solely because primary deletion succeeded. Because references themselves may be sensitive or linkable, protect them with dedicated access controls and retention.

### 23.1. Evidence states to distinguish

- **REQUESTED:** requested.
- **APPROVED:** decision approved for scope.
- **EXECUTED_PRIMARY:** primary operation completed.
- **COPY_PENDING:** awaiting downstream processing.
- **VENDOR_ACKNOWLEDGED:** recipient acknowledged receipt of request, not proof of deletion.
- **VERIFIED:** sufficient evidence within the defined scope.
- **PARTIAL/FAILED/UNKNOWN:** incomplete, failed, or unverifiable.
- **BLOCKED_BY_HOLD:** active preservation obligation.
- **EXCEPTION_REVIEW:** requires authorized decision.

Never place raw emails, full documents, access tokens, or key material into audit events “as proof.”

## 24. KPIs and SLOs for the lifecycle owner

| Metric | Meaning | Interpretation caveat |
|---|---|---|
| Assets with accountable owner | Eliminates “ownerless” data products | Owner must remain active and accountable |
| Retention/purpose policy coverage | Rule coverage | Configuration does not prove runtime execution |
| Classification completeness | Accurate labels/categories | Unknown never defaults to PUBLIC |
| Source lineage coverage | Visibility into sources and downstream | Uninventoried copies may still be missed |
| Unverified retention triggers | Reliability of start timestamps | Never auto-delete by `created_at` |
| Eligible deletion backlog | Truly eligible items awaiting disposal | Exclude valid active holds |
| Verified disposal rate | Completed with evidence in scope | Primary-only does not equal complete |
| Partial/unknown copy backlog | Gaps needing resolution | Must have assigned owners/escalation |
| Hold review freshness | Holds remain authorized and reviewed | Never drop holds to hit KPIs |
| Backup restore policy tests | Ability to reapply deletions/ACLs | Tested in practice, not just documented |
| Vendor copy evidence | Downstream accountability | Attestations carry distinct evidence strength |
| Handover completeness | Team transitions retain obligations | Requires acceptance and pending-item tracking |
| Exceptions with expiry/reviewer | Eliminates forgotten exceptions | Weight by risk level |
| Retention-only access violations | Data used outside allowed scope | Do not confuse decrypt ability with use right |
| Data field minimization adoption | Unneeded fields omitted at producer | Watch for schema drift |
| Audit data minimization | No excess PII in evidence | Verify logs contain no raw payloads |
| Restore recontamination events | Snapshots resurrecting expired data | Reapply ledgers/policies |

### 24.1. Do not chase raw deletion counts

A KPI to “delete all records older than N days” creates risk if N is not actual policy, or if holds or secondary purposes apply. **Deletion volume does not validate decision accuracy.** Measure metrics by eligible cohorts and evidence states.

### 24.2. Review by risk

A SECRET dataset spanning multiple vendors and long-lived backups demands different attention than a de-identified aggregate. Evaluate ownership quality by risk and complexity rather than ranking individuals on raw counts.

## 25. Lifecycle owner permissions: sufficient to govern, not super-admin

| Illustrative permission | Role/scope | Principle |
|---|---|---|
| `lifecycle:asset:read_metadata` | Owner/steward/auditor | Does not grant plaintext read access |
| `lifecycle:review:request` | Asset owner | Requests review only, cannot delete |
| `lifecycle:policy:propose` | Data owner/lifecycle owner | Requires charter-designated approver |
| `lifecycle:retention:approve` | Designated authority | Decides per policy |
| `lifecycle:hold:manage` | Preservation authority | Bound to specific cases and record scopes |
| `lifecycle:deletion:execute` | Workload executor | Only valid, active manifests |
| `lifecycle:deletion:verify` | Reviewer/custodian | Sufficient evidence, prevents self-certification |
| `lifecycle:handover:accept` | New owner | Effective-dated/versioned |
| `lifecycle:exception:review` | Authorized role | Has expiry/escalation |
| `lifecycle:evidence:read` | Owner/auditor | Audit metadata with its own retention |

Holding accountability **is not grounds to decrypt all data or delete across every source**.

## 26. Multi-tenant: owners must enforce per-tenant scope boundaries

A multi-tenant retention job requires:

- Server-side verification of source tenant/record association.
- Ownership/policy per asset and any tenant-specific obligations.
- Current holds and states evaluated per scope.
- Executor permissions constrained strictly to the manifest.
- Logs and evidence isolated so one tenant never learns about another.
- Dedicated lifecycles for shared aggregated data.
- Ensuring a tenant deletion request does not wipe security audit records governed by separate obligations.
- Preventing retries from applying Tenant A’s policy to Tenant B.

### 26.1. Bulk SQL anti-pattern

~~~sql
-- DO NOT USE for deletion; status=CLOSED is insufficient for retention eligibility.
DELETE FROM support_tickets
WHERE status = 'CLOSED';
~~~

Beyond omitting triggers/holds, this query ignores tenant, purpose, source version, downstream systems, and evidence. The lifecycle owner must drive **scope-bound and versioned decisions** rather than just adding a date predicate.

## 27. Runbooks: common lifecycle incidents

### 27.1. Primary deleted yet RAG/search still returns emails

1. Restrict queries against the misbehaving derived copy.
2. Identify source asset/version and chunk/index IDs via lineage.
3. Inspect deletion events, consumer lag, DLQ, and caches.
4. Task the search/AI owner to reprocess/purge per manifest.
5. Run negative retrieval checks using safe canary fixtures.
6. Verify whether restores/reindexing could reintroduce old data.
7. Keep status as `PARTIAL` until scoped derived copies are verified.
8. Update runbooks and detection alerts.

### 27.2. Owner leaves the team, nobody reviews retention

1. Record `OWNER_MISSING` and restrict risk-expanding operations.
2. Escalate to sponsor/data owner.
3. Appoint a new owner and require formal handover acceptance.
4. Transfer policies, holds, vendor/backup dependencies, and open incidents.
5. Update alert routing and review cadence.
6. Revoke stale permissions of the departing owner.
7. Neither delete nor retain indefinitely simply because ownership lapsed.

### 27.3. DR restore resurrects deleted data

1. Isolate the restored environment; keep public/API traffic closed.
2. Load current deletion/correction/permission ledgers.
3. Reapply decisions per authoritative sources of truth and policies.
4. Rebuild/reconcile caches, search indexes, and BI where required.
5. Verify permissions, retention-only restrictions, and canaries.
6. Verify backup/key/restore consistency.
7. Open serving only after approval.
8. Update DR procedures and audit logs.

### 27.4. Vendor fails to confirm copy deletion

1. Record `VENDOR_PENDING/UNKNOWN`, never VERIFIED.
2. Identify transfer IDs, scope, data schedules, and subprocessors.
3. Have the contract owner follow up under contractual terms.
4. Restrict new transfers if risk and authority allow.
5. Have privacy/legal evaluate obligations and impact in context.
6. Request evidence/attestations and record assurance strength.
7. Track in exception backlog if still unverifiable.
8. Review vendor lifecycle controls when closing the issue.

### 27.5. Wrong retention trigger causes premature deletion

1. Halt jobs and retries immediately.
2. Preserve audit metadata and isolate affected cohorts.
3. Assess recovery obligations/feasibility per authority.
4. Restore if permitted, necessary, and safely executable.
5. Fix trigger semantics and eligibility checks.
6. Test active cases, active holds, and purpose transitions.
7. Update approvals, code, policy, and canary tests.
8. Document postmortem and accurate closure evidence.

**General principle:** the lifecycle owner coordinates verification of **actual outcomes and dependencies**, neither usurping technical permissions of every system owner nor falsifying UNKNOWN into VERIFIED to close reports.

## 28. Lifecycle owner test suite for real-world lifecycles

Proper tests ask more than **did the job run?**—they verify **authorized ownership, valid lifecycle state, accurate policy/holds, and proper per-copy handling in scope**.

| ID | Scenario | Expected result |
|---|---|---|
| T01 | New asset without owner | RESTRICT/REVIEW, not treated as valid |
| T02 | Owner reference points to former employee | Escalate and require reassignment |
| T03 | Old and new owners act during handover | Enforce effective version and scope |
| T04 | Ownership transfer lacks acceptance | Transfer does not finalize |
| T05 | Non-team employee requests asset review | Deny |
| T06 | Owner has metadata access and attempts raw PII read | Not automatically permitted |
| T07 | Lifecycle owner calls deletion executor without manifest | Deny |
| T08 | User sends forged `lifecycleOwnerRef` | Untrusted client input rejected |
| T09 | Unapproved policy | Cannot be used for production deletion |
| T10 | Unreviewed processing purpose | Does not grant access/retention |
| T11 | API adds `alternateEmail` field | Inventory/category/purpose review triggered |
| T12 | New pipeline creates BI raw copy | Copy owner/retention/lineage must be registered |
| T13 | Data labeled UNKNOWN | Does not default to PUBLIC |
| T14 | Partially masked email | Not automatically marked anonymous |
| T15 | HMAC token generated | Governed by key/purpose/retention/lineage policy |
| T16 | Aggregate group too small | Inference risk assessed before sharing |
| T17 | Ticket CLOSED yet another purpose remains | Not eligible for disposal |
| T18 | Retention trigger misuses `created_at` | Test fails; verified event required |
| T19 | Record lacks trigger event | Do not guess deadline |
| T20 | Late or replayed trigger event | Idempotent and state-consistent |
| T21 | Closed case reopened | Prior disposal decision re-evaluated |
| T22 | Retention policy changes mid-job | Executor rechecks version |
| T23 | Active per-record legal hold | Blocks disposal and protects access |
| T24 | Hold status UNKNOWN due to registry outage | Do not auto-delete |
| T25 | Hold released while another obligation remains | Still not deleted until all criteria met |
| T26 | Narrowly scoped hold | Does not unlock broad access across records |
| T27 | Data enters RETENTION_ONLY | Restricts processing purposes |
| T28 | Former actor uses archive data for marketing | Deny |
| T29 | Archive stores files without TTL/owner | Review/exception, not counted verified |
| T30 | Eligibility checked solely by age | Test catches missing policy/state |
| T31 | Bulk job uses client-sent tenant | Blocks cross-tenant action |
| T32 | Manifest record scope invalid | Deny and abort deletion |
| T33 | Manifest holds stale source version | Block/re-evaluate |
| T34 | Deletion job retried after timeout | Idempotent, no out-of-scope deletion |
| T35 | Concurrent deletion jobs | No duplication or state corruption |
| T36 | Primary DB deleted | Logs primary outcome only, not auto-complete |
| T37 | Record remains in cache | PARTIAL until properly handled |
| T38 | Kafka DLQ still holds payload | Processed per event/retention policy |
| T39 | CDC replays record post-deletion | Does not unlawfully resurrect data |
| T40 | Search index retains chunks | Reindex/purge and verify |
| T41 | OCR/embeddings exist | Covered by lineage and disposal evaluation |
| T42 | AI provider cache lacks evidence | UNKNOWN/REVIEW, do not claim deleted |
| T43 | BI raw staging retains unneeded email | Review and remediate per policy |
| T44 | Vendor receives deletion request | `ACKNOWLEDGED`, not yet VERIFIED |
| T45 | Vendor omits subprocessor copies | GAP requiring review |
| T46 | Previously downloaded export file | Revoking link ≠ revoking downloaded file |
| T47 | Backup holds old copies | Check backup policy and restore safeguards |
| T48 | Key deleted before obligated backup recovery | Blocked by dependency review |
| T49 | Snapshot from pre-deletion restored | Reapply deletions/current ACLs before serving |
| T50 | Restore resurrects deleted documents | Test fails and requires remediation |
| T51 | Test/staging uses unapproved prod copies | Detected and escalated |
| T52 | Logs still hold raw PII post-primary delete | Dedicated remediation/retention |
| T53 | One copy lacks an owner | Do not mark full coverage |
| T54 | Executor returns 200 yet verify fails | PARTIAL/FAILED |
| T55 | Audit table stores raw email | Test fails; minimize audit payload |
| T56 | Policy engine unavailable | Never fail-open for sensitive disposal |
| T57 | New owner lacks runbooks/backlog | Handover incomplete |
| T58 | Handover drops alert routes | Monitoring test catches gap |
| T59 | App decommissioned yet object storage holds data | Lifecycle not closed |
| T60 | Vendor or DSA changes | Review recipient/retention/return obligations |
| T61 | User requests deletion during active obligation | Review scope/obligations; do not wipe blindly |
| T62 | One purpose ends while another continues | Block usage under ended purpose |
| T63 | Forged owner role in request | Verified IdP/ownership registry rejects |
| T64 | Deletion logs leak sensitive record ID lists | Audit minimization catches leak |
| T65 | Copy outside production unverified | UNKNOWN rather than VERIFIED |
| T66 | Classification update not propagated to events | Downstream contract test fails |
| T67 | New owner can delete any tenant | Least privilege review fails |
| T68 | Data quality fix creates new ETL copy | Data map/retention updated |
| T69 | Deletion SLO breached due to pending vendor | Alert/escalation with root cause |
| T70 | Backup job recreates deleted copies | Recontamination test catches issue |
| T71 | Password/key lifecycle changes | Verify ability to decrypt retained obligations |
| T72 | Approval/hold release expired | Do not rely on cached authorization |
| T73 | Evidence only lists rows affected | Insufficient for end-to-end proof |
| T74 | Anonymized output still linkable via context | Do not auto-downgrade classification |
| T75 | No purpose left yet data remains in retry queue | Review queue/TTL/deletion |
| T76 | Data asset split/merged across teams | Map owners/policies for output and upstream |
| T77 | Emergency incident preservation | Separate incident hold from operational processing |
| T78 | Bulk review involves subject identifiers | Do not log raw list out of scope |
| T79 | DB test passes while vendor untested | PASS scoped strictly, not system-wide |
| T80 | New SDK source not inventoried | Do not assign default owner/retention silently |

### 28.1. Distinguishing test tiers

**Unit tests:** state machine, eligibility rules, hold precedence, policy/version resolution.

**Integration tests:** source event → manifest → executor → status/evidence, and identity/record-scope authorization.

**End-to-end tests:** real checks across primary, cache, index, queue, BI, backup restore, and vendor test sinks where possible.

**Governance tests:** active lifecycle owner, handover, approval chain, exception reviews, evidence retention.

**Negative tests:** attempts to delete wrong tenant, reuse stale approvals, bypass holds, exceed manifests, or claim completion from ambiguous statuses.

### 28.2. Use synthetic fixtures

Never export real customer lists into test files or tickets merely to verify deletion. Use **synthetic IDs, example-domain emails, mock subjects, and downstream test endpoints**. If production verification is mandated by audit, enforce proper authorization, scope, and safeguards; prefer metadata, aggregates, and safe canaries.

### 28.3. PASS results must state their scope

Example:

~~~text
Test: T40
Asset: booking/support-ticket-demo
Scope: search-index test tenant
Policy version: 3
Action: source deletion event -> remove index chunks
Evidence: source reference no longer retrievable by authorized test query
Status: VERIFIED_FOR_TEST_INDEX_ONLY
Limitations: vendor copies and backups not tested
~~~

Never convert **VERIFIED_FOR_TEST_INDEX_ONLY** into **VERIFIED_ALL_COPIES** in summary reports.

## 29. End-to-end scenario: Lifecycle owner for booking contact data

**Hypothetical scenario:** A platform runs Spring Boot APIs, PostgreSQL, Redis, Kafka, BI, object storage, a notification vendor, full-text search, a RAG chatbot, and backup/DR. The **booking/contact** dataset stores emails for appointment confirmations and support tickets. Its label is **CONFIDENTIAL / PERSONAL_CONTACT_EMAIL** under a hypothetical taxonomy.

### 29.1. Ownership existed on paper, yet gaps remained

Before improvement:

- The booking business team was data owner.
- Engineering was service owner.
- Privacy had reviewed retention.
- A cron job deleted some old DB rows.
- Kafka DLQ had no retention owner.
- The RAG index did not subscribe to source deletion events.
- BI raw staging retained emails when only counts were needed.
- The vendor contract lacked mechanisms to delete exported copies.
- Backup restores did not reapply the deletion ledger.
- When the responsible engineer left, nobody picked up the backlog.

**Root problem:** local owners existed, yet no single accountable lifecycle owner coordinated **the state chain and all copies**.

### 29.2. Redesigning ownership

| Component | Accountable / Responsible in model |
|---|---|
| Data product booking/contact | Lifecycle owner accountable for workflow |
| Purpose, allowed uses | Data owner decides within authority |
| Classification | Data owner + security + steward review |
| Retention rule | Approved by retention/legal authority per org |
| Primary deletion | Booking team executor |
| Redis/Kafka | Platform/messaging executors |
| BI staging/aggregate | Analytics custodian |
| Search/RAG | Search/AI team executor |
| Backup/restore | Infrastructure/DR owner |
| Vendor copies | Vendor contract owner |
| Evidence and escalation | Lifecycle owner coordinates, auditor checks independently |

### 29.3. Classifying copies by purpose

| Data copy | What it should contain | Lifecycle state |
|---|---|---|
| Notification delivery payload | Correct recipient email + delivery details | Short-lived per workflow |
| Appointment summary | Reference ID, timestamp, status | Per approved display purpose |
| BI monthly count | Month and count | Aggregate, review inference risk |
| SRE telemetry | Error code, route template, latency | No raw email |
| Vendor diagnostic report | Error code/service version | Only data-schedule fields |
| Support case | Content needed to resolve case | Retention per trigger/hold |
| RAG searchable chunk | PII-minimized content, ACL/lineage | Reindex on source change/delete |
| Backup snapshot | Data per DR policy | Restore safeguards and separate expiry |

### 29.4. A complete deletion cycle

Suppose a case closes and reaches eligibility review:

1. Lifecycle owner confirms asset ownership and scope.
2. Data owner/policy authority confirms purpose/retention rule.
3. Source state carries a verified event/trigger.
4. Hold/obligation checks find no blocker.
5. System generates a manifest covering primary, Redis, Kafka, BI, search, vendor, and backup policy.
6. Executors process within their privileges; no raw payload enters audit logs.
7. Sinks emit per-copy outcomes.
8. Search reports purged; BI reports raw staging deleted; primary reports completed.
9. Vendor only acknowledged receipt without full evidence.
10. Manifest stays **PARTIAL**; lifecycle owner escalates under contract.
11. Once scoped conditions/evidence are complete, the reviewer closes as VERIFIED.
12. Restore tests continue verifying old snapshots do not reopen expired data.

**Step 10 is critical:** the owner never flips status just to make a dashboard green.

### 29.5. Ownership transfer scenario between two teams

A product moves from Team A to Team B. The handover packet includes asset inventory, copy map, retention/hold policies, pending manifests, vendor contracts, DR plan, and alerts. Team B **accepts** in the registry; Team A’s obsolete permissions are revoked; audit logs effective ownership. Without acceptance, escalate instead of writing a nominal new owner.

## 30. Common mistakes made by Lifecycle owners

1. **Naming an owner on paper with no scope or escalation.**
2. **Confusing data owner with DBA and dumping all deletion onto the DBA.**
3. **Treating accountability as permission to read all plaintext.**
4. **Setting a single numeric retention period across all data.**
5. **Failing to define the retention start event.**
6. **Using creation date when policy specifies closure date.**
7. **Failing to check other active purposes before deletion.**
8. **Ignoring legal holds because a scheduled job ran.**
9. **Keeping retention-only data open to marketing/AI reuse.**
10. **Leaving queues, DLQs, and caches unowned.**
11. **Inventorying only the primary DB while ignoring logs/BI/exports.**
12. **Forgetting OCR/chunks/embeddings and AI caches.**
13. **Equating encryption or key rotation with deletion.**
14. **Assuming partial masking makes data anonymous.**
15. **Failing to reclassify derived data by actual content.**
16. **Letting downstream teams guess retention from source without contracts.**
17. **Ignoring snapshot/backup key dependencies.**
18. **Retiring an app while leaving object storage/archives unowned.**
19. **Disabling backups/keys without checking DR or holds.**
20. **Believing job SUCCESS = all copies processed.**
21. **Counting rows affected = VERIFIED end-to-end.**
22. **Overlooking vendors/subprocessors and downloaded files.**
23. **Assuming link revocation deletes recipient copies.**
24. **Failing to record PARTIAL/UNKNOWN when evidence is missing.**
25. **Writing raw emails/record dumps into audit logs “as proof.”**
26. **Lacking idempotency on executor retries.**
27. **Not rechecking source version before irreversible operations.**
28. **Running bulk DELETEs from client-asserted tenant IDs.**
29. **Failing to separate review, approve, execute, and verify permissions.**
30. **Using one service account authorized to delete every asset.**
31. **Never testing restores for resurrected data.**
32. **Dropping holds, backlogs, or alerts during owner handovers.**
33. **Owner leaves yet registry and automated jobs continue under their name.**
34. **Lacking an owner for multi-source aggregate data products.**
35. **Adding fields/SDKs/BI exports without lifecycle review.**
36. **Tracking KPIs on deleted row counts while ignoring over-retained data.**
37. **Comparing owners by volume without considering data risk.**
38. **Allowing retention exceptions without expiry or reviewer.**
39. **Assuming vendor completed deletion upon acknowledgement.**
40. **Declaring full completion when only a test DB was verified.**
41. **Leaving metadata inventories and evidence unprotected.**
42. **Deleting prematurely due to wrong timezone/cutoff/trigger.**
43. **Allowing deletion replays/CDC to resurrect old records.**
44. **Failing to update policies when laws/contracts change.**
45. **Placing all duties on one individual with no team/backup.**

## 31. Hands-on exercise: designing end-to-end Lifecycle ownership

**Prompt:** A multi-tenant system spans booking, support, notifications, analytics, logs, backups, and AI/RAG. The organization currently has overdue data, an active legal hold, multiple vendor exports, and a pending ownership change. Design lifecycle governance for **booking/contact** data without inventing unapproved retention durations.

### Task 1 — Define roles

Draft a lifecycle owner role charter: scope, authority, exclusions, backup owner, cadence, review triggers, and KPIs. Distinguish it from data owner, retention approver, SRE, vendor owner, and auditor.

### Task 2 — RACI matrix

Build a RACI for collection approval, classification, purpose, retention trigger, legal hold, archive, deletion, search-index purge, backup restore, vendor closure, and handover. Ensure no decision has ambiguous multiple A’s.

### Task 3 — Asset/copy inventory

Map primary DB → queue → logs → BI raw/aggregate → PDF exports → vendor → OCR/index/chunks/embeddings → backup. Mark `KNOWN`, `UNKNOWN`, `UNVERIFIED` with an owner for each sink.

### Task 4 — Field-purpose matrix

Specify to what extent contact email, appointment time, status, free-text notes, and error codes are needed for booking confirmation, support, analytics, SRE, and vendor diagnostics.

### Task 5 — Lifecycle states

Design state transitions from ACTIVE → RETENTION_ONLY/ARCHIVED → ELIGIBLE_FOR_DISPOSAL → PENDING_DELETION → VERIFIED, handling ON_HOLD and PARTIAL.

### Task 6 — Retention rules

Write rules using `trigger_ref`, `approved_policy_ref`, `hold`, `purpose`, and `copy_scope`; do not invent N days. Explain how to handle late or erroneous triggers.

### Task 7 — YAML policy

Draft an illustrative policy mapping owners, categories, purposes, copy registry, deletion manifest, backup restore, and review triggers. Explain why YAML alone does not prove runtime enforcement.

### Task 8 — SQL metadata

Write schemas or queries reporting assets missing an owner, copies lacking a custodian, and PARTIAL deletions. Explain how to protect metadata against tenant/customer leakage.

### Task 9 — Deletion orchestrator

Write pseudocode incorporating trusted owner/policy checks, record scope, holds, source version, idempotency, per-copy outcomes, and owner sign-off.

### Task 10 — Backup/restore

Design a test restoring a snapshot from prior to a record deletion: applying the deletion ledger, current ACLs, and preconditions before opening the API.

### Task 11 — AI/RAG derived data

Design source lineage, ACLs, and deletion propagation for OCR, chunks, embeddings, and prompt caches. Never assume embeddings are anonymous.

### Task 12 — Vendor

A vendor received files containing emails and the contract ended. Create a checklist covering scope, permissions, subprocessors, return/delete requests, evidence, and UNKNOWN/PARTIAL tracking when confirmation is missing.

### Task 13 — Ownership handover

Assume the lifecycle owner leaves. Design the handover packet, transfer timing, recipient, revocation, dashboard, and escalation if the new owner has not accepted.

### Task 14 — Incident

Pick one of three incidents: index still returning data, backup resurrecting records, or premature deletion from a bad trigger. Write a runbook for containment → assessment → authorized remediation → verify → prevent recurrence.

### Task 15 — Test cases

Write at least **18 test cases**, covering cross-tenant, active hold, unknown trigger, changed source version, new field, unknown copy, vendor ACK, backup restore, retry, owner transfer, and audit minimization.

### Task 16 — KPIs

Propose measurements for asset ownership coverage, copy coverage, verified disposal, hold freshness, partial backlog, restore tests, and policy drift; explain how to prevent deletion KPIs from violating obligations.

### Evaluation guide

- Clear **single accountable owner per scope**, alongside executors/custodians for every copy.
- Purposes and retention rules are **approved**, not guessed from table names.
- Deletion is evaluated **after** checking holds and other obligations.
- Vendor/AI/backup copies have **trackable lineage and reconcilable states**.
- Outputs report **PARTIAL** when incomplete, rather than auto-closing on cron success.
- Ownership handovers include **acceptance** without losing alerts or pending items.
- Audit records store only minimal required metadata.
- Restores never reopen restricted or deleted data.

## 32. Lifecycle owner acceptance checklist

- [ ] Every data asset/product has an assigned, active lifecycle owner.
- [ ] Role charter, scope, and authorities are clearly documented.
- [ ] Sponsor/escalation path and backup owner exist.
- [ ] Lifecycle owner role is separated from global system delete/admin rights.
- [ ] Data owner, privacy/legal, security, SRE, and vendor owner have clear RACI boundaries.
- [ ] Ownership carries versions/effective dates and a handover process.
- [ ] Sources, derived copies, caches, logs, queues, BI, backups, and vendors are inventoried.
- [ ] Each copy has a custodian/recipient and retention contract where needed.
- [ ] Purposes, data categories, and classifications are documented and reviewed.
- [ ] Unnecessary fields are removed from downstream flows.
- [ ] New fields, SDKs, vendors, or AI pipelines trigger reviews.
- [ ] Retention rules carry approved triggers and effective timestamps.
- [ ] Retention durations are never invented without authoritative basis.
- [ ] State transitions distinguish ACTIVE, RETENTION_ONLY, ON_HOLD, and disposal.
- [ ] Retention-only data does not re-enable expired processing purposes.
- [ ] Hold scopes, authorities, reviews, and releases are verified.
- [ ] Archives have owners, ACLs, encryption, and deletion semantics.
- [ ] Deletion eligibility checks source version, purpose, holds, and scope.
- [ ] Executors use approved manifests, least privilege, and idempotency.
- [ ] Review, approve, execute, and verify permissions are properly separated.
- [ ] Individual outcomes are tracked across primary, cache, events, BI, search, AI, and vendor.
- [ ] PARTIAL/UNKNOWN outcomes are never auto-promoted to VERIFIED.
- [ ] Controls address backups and post-snapshot decisions upon restore.
- [ ] Legal holds are never bypassed to satisfy KPIs.
- [ ] AI/RAG derived copies carry lineage and access/deletion policies.
- [ ] Vendors/subprocessors have owners, contracts, and processing evidence.
- [ ] Audit records omit raw PII, tokens, secrets, and full data dumps.
- [ ] Evidence is stored with proper scope and retention.
- [ ] KPIs measure ownership quality, coverage, and verified outcomes.
- [ ] Monitoring tracks deletion failures, orphan assets, stale owners, and overdue exceptions.
- [ ] Incident runbooks exist for failed deletion, premature deletion, and faulty restores.
- [ ] Handovers transfer policies, holds, backlogs, alerts, and permissions.
- [ ] Application decommissioning includes data and copy decommissioning.
- [ ] Test suites include positive, negative, integration, and end-to-end coverage.
- [ ] Verification distinguishes test-scope PASS from production-wide verification.
- [ ] Domain QA, legal, and contractual terms are handled in dedicated review steps.

**Key takeaway:** A *Lifecycle owner* is the **accountable person or team coordinating and verifying the full data lifecycle within a defined scope**—from minimal collection, classification, purpose, sharing, and use through retention-only, archival, holds, deletion, and copy handling. They do not gain automatic rights to read or delete all data, nor do they replace the data owner, security, privacy/legal, DBA, or vendor. A sound model establishes **RACI, per-asset owners/custodians, approved retention triggers, complete lineage, deletion manifests with per-copy evidence, backup restore safeguards, and formal ownership handovers**. Declare a lifecycle complete only when outcomes within the **verified scope** are truly satisfied, recording any remaining gaps as **PARTIAL/UNKNOWN** with an owner and follow-up action.
