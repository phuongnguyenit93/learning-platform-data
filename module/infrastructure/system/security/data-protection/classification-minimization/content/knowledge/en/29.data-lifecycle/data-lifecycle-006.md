# Archive data

Within the **Data lifecycle** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **archive data** is the activity of **moving infrequently accessed data from active operational processing zones into a governed storage location**, to retain **the exact necessary information, for the exact permitted duration and scope**, with retrievability, protection, verification, expiration, and deletion that are operational and auditable. An archive is not "a dumping ground where old data stays forever": without purpose and lifecycle bounds, an archive can grow into a larger sensitive copy than active operational data.

In a delivery system, a completed order may no longer need to appear on daily operations screens. However, the organization may need to retain certain receipts, statuses, and reconciliation records for an approved purpose. That **does not automatically imply** saving full phone numbers, detailed street addresses, support notes, session tokens, or all logs/debug traces into the archive. Conversely, if some data must be preserved for a valid obligation or case, deleting too early breaks auditability/reconciliation. Archive design must balance **data minimization, classification, confidentiality/integrity/availability (C/I/A), obligations, retention, recoverability, and cost**.

This lesson uses illustrative labels, fields, and durations. **There is no default retention duration applicable to every enterprise, country, or data type.** Specific regulations, contracts, processing bases, rights, and obligations must be verified by authoritative stakeholders for real cases.

> **Principle:** Archiving is **a state in the data lifecycle**, not a reason to collect more or keep indefinitely. Every archived object must have a **purpose, owner, label, field scope, state-transition trigger, retention clock, retrieval conditions, provenance, deletion rules, and execution evidence**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **archive, backup, snapshot, cold storage, retention, legal hold, deletion, and records management**.
2. Define **lifecycle states**: active, inactive, eligible, archived, on-hold, retrieval, expired, and disposed.
3. Design **archive eligibility** from business events, data owners, purposes, labels, and obligations, not merely "old age".
4. Build an **archive inventory and data map** holding asset IDs, field labels, sources, recipients, copies, and lineage.
5. Select a **minimal projection** prior to archiving, avoiding copying whole tables or full payloads unnecessarily.
6. Establish **retention triggers, expiration, holds, reviews, and deletion** per approved policies.
7. Explain archive security: IAM/ABAC, tenant scope, encryption/KMS, immutability, metadata, and logging.
8. Design **archive manifests, checksums, integrity verification, schema versions, and provenance**.
9. Handle **restores, temporary retrieval, replays, and rehydration**, including re-checking labels, permissions, retention, and deletion state.
10. Distinguish hot/warm/cold storage options from **sensitivity classification**; a cheap tier is not automatically secure.
11. Build illustrative flows using **SQL, YAML, Java/Spring Boot, and Mermaid**, with authorization and idempotency.
12. Design tests for failures, disaster recovery, legal holds, data subject requests, cost, performance, monitoring, and audits.

## 2. What is Archive?

**Archive** is organizing and moving data into a repository/process **infrequently used in daily operations** yet still having a clear reason to store, locate, recover, or prove integrity within an approved duration.

An archive system typically includes:

- **Eligibility rule:** conditions for records/files to transition.
- **Selection/projection:** data genuinely requiring retention.
- **Archive storage:** storage and protection layer.
- **Catalog/index:** metadata sufficient to locate records without reading all raw payloads.
- **Access policy:** who may request reading or restoring.
- **Integrity evidence:** checksums, versions, record counts, and appropriate chain of custody.
- **Retention/hold engine:** durations, pause/delete conditions, and authorized exceptions.
- **Retrieval workflow:** purpose-bound, time-bounded, audited retrieval.
- **Disposition workflow:** deleting/destroying or transitioning next, with verification.

### 2.1. Archive is not an intact raw copy by default

Many records can be archived as a **minimal voucher pack**, reduced-data export, or controlled record/document pack. If the purpose requires preserving evidentiary form, define required data/preservation methods and limit recipients. Never turn every raw field into "mandatory to keep".

### 2.2. Archive is not a second data warehouse

Analytics needs frequent aggregation/mining, whereas archives are usually designed for rare lookups, approved retrievals, reconciliation, or obligations. If analysts query the archive freely every day, the architecture may have misplaced tiers or permissions.

### 2.3. Archived data is still stored/processed data

Being inactive does not mean non-sensitive. Old copies can hold invalidated passwords, changed phone numbers, old addresses, user documents requested for deletion, or still-valid secrets. Every archived asset needs classification, controls, and a lifecycle.

## 3. Comparing archive, backup, snapshot, retention, legal hold

| Term | Primary purpose | Search/retrieval | Retention and deletion | What not to infer |
|---|---|---|---|---|
| **Archive** | Keep rarely used data for an approved purpose | Has catalog and retrieval workflow | Per asset's retention/hold | Not automatically a full copy of source |
| **Backup** | Recover systems/data after failure | Restore per backup scope/capability | Per backup/rotation and applicable obligations | Does not replace easily searchable archive records |
| **Snapshot** | Capture point-in-time state | Platform-dependent | Snapshot lifecycle | Does not guarantee immutability or legal retention |
| **Cold storage** | Optimize cost for rare access | May be slower/costlier than hot tier | Storage tier does not define retention | "Cold" does not mean permitted to keep |
| **Retention policy** | Decides how long/why to keep | Applies across stores | Clocks/triggers/exceptions/deletion | Not a storage mechanism |
| **Legal/approved hold** | Pause disposition within justified scope | Restricted by case/permissions | Authoritative review and release | Does not open read access to all admins |
| **Deletion/disposition** | End retention/processing per policy | Unusable once processed | Per workflow and evidence | Not merely hiding from UI |
| **Records management** | Govern records, evidence, history, destruction | By record class | Bound to obligations and ownership | Does not mean dumping every database |

### 3.1. Backup cannot act as archive by default

A backup image may make finding one record hard, holds full raw data, carries stale ACLs/labels, rotates by RPO/RTO, and requires restoring the whole system to inspect. Archives may need exact voucher lookup, lineage, hold status, and policy-driven deletion.

### 3.2. Archive does not replace backup

An archive store can lose keys, suffer accidental deletion, corruption, or region loss. If recovery is required, you still need a recovery/backup strategy for the archive itself, rather than claiming "files on object storage" proves DR exists.

### 3.3. Retention differs from storage lifecycle rules

A tiering rule moving files from hot to cold after a period is **storage lifecycle**, not legal/business justification of retention. Map separately to record categories, triggers, and obligations.

### 3.4. Legal holds must not be used indiscriminately

A valid hold pauses deletion for specific records. Freezing an entire repository permanently without review breaks data minimization. It requires owner, scope, basis, start/release events, and audit.

## 4. Lifecycle states of a record

Illustrative state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Inactive: business task ends
    Inactive --> Eligible: meets criteria and policy
    Eligible --> ArchivePending: approved job created
    ArchivePending --> Archived: write, verify, catalog
    ArchivePending --> Inactive: validation failed / retry
    Archived --> TemporarilyRetrieved: valid lookup permission
    TemporarilyRetrieved --> Archived: session ends, clean temp copy
    Archived --> Hold: approved hold
    Hold --> Archived: release and reevaluate retention
    Archived --> Expired: retention clock completes
    Expired --> DispositionReview: check obligations/holds/copies
    DispositionReview --> Disposed: purge + evidence
    DispositionReview --> Archived: conditions not yet met
    Disposed --> [*]
~~~

### 4.1. Business state differs from storage state

A DELIVERED order may not have closed all processing: refunds, disputes, or reconciliation may remain. Archived records must inspect **record families and triggers**, not just one status flag.

### 4.2. "Archived" does not mean "deleted from source"

It may require copying, verifying, committing the catalog, and only then purging operational copies per policy. During co-existence, both raw copies need permissions and temporary retention.

### 4.3. "Expired" is not yet "deleted"

A record reaching its expiry date may still be under legal hold or have copies to handle. The Expired state signals disposition evaluation; mark Disposed only after execution and verification complete per workflow.

### 4.4. Temporary retrieval creates new data

If an operator downloads a file from cold archive and opens it in BI/desktop, a working copy emerges with its own TTL and permissions. A valid retrieval does not mean that copy may be kept forever.

## 5. Defining archive retention purposes

A sound archive policy starts with the **retention purpose**; storing "in case needed later" is usually overbroad unless evaluated.

Examples of approvable purposes:

- Reconciling transaction vouchers or order fulfillment.
- Resolving disputes/complaints within specific bounds.
- Retaining defined operational records/evidence.
- Fulfilling retention obligations under applicable regulations/contracts.
- Preserving approved release/source artifacts for permitted audits.
- Keeping trails of approved policy/label changes.
- Supporting incident investigations within scoped cases/holds.

### 5.1. Purpose must be specific enough

"Compliance", "security", or "business needs" are overly broad labels if assets, data scopes, triggers, retention, recipients, and authority are unspecified. A policy to "keep all logs for security" can contradict minimization.

### 5.2. Purpose does not arise from technology

Object storage being cheap or offering cold tiers does not create authority to keep customer data for extra years. Pick technology after defining purpose and lifetime.

### 5.3. Grouping record families

An order can contain:
- Operational contacts for delivery.
- Status/reconciliation vouchers.
- Payment references.
- Support notes.
- Raw debug traces.
- Fraud/security case evidence.

These groups **do not necessarily share the same retention clock, permissions, labels, or archive needs**. Never treat one orders table as a single unit keeping every field together when purposes differ.

## 6. Archive eligibility: when does a record transition?

Eligibility must combine **business rules + retention + scope + integrity**, not a cron job for "records older than 90 days".

### 6.1. Common signals

- Transaction completed and required reconciliation steps closed.
- No active workflow depends on raw fields.
- Data owner approved the record class for archiving.
- Source vouchers reached an appropriate final state.
- Record has valid labels/provenance/schema.
- No unresolved critical migration or data quality issues.
- Target tier meets classification, security, recovery, and purpose needs.
- Retention clock and legal hold status are determined.

### 6.2. Sample decision table

| Condition | Example | Outcome |
|---|---|---|
| Order still in active delivery | Undelivered | Not eligible in this flow |
| Delivered yet dispute open | Investigation requested | Hold/route to case policy |
| Closed + reconciliation vouchers complete | Operational duty fulfilled | Evaluate eligible |
| Attachment missing label | Unknown | Review before transition/release |
| Valid temporary legal hold | Data in case scope | Transition/store per approved hold mechanism |
| No purpose to keep raw contact | Only status/receipt needed | Omit/purge raw per policy |
| Record already deleted | No longer permitted to keep | Do not resurrect in archive |

### 6.3. Eligibility does not grant permission

A job running with admin credentials does not automatically gain rights to query/copy every record. Archive services need workload identities, scopes, field projections, and audits.

### 6.4. Job idempotency

Cron jobs can rerun or lose network mid-flight. Use stable recordRefs/versions, manifest IDs, staging states, and pre-commit verification to avoid duplicating records or deleting sources before durable archiving.

## 7. Selecting minimal fields before archiving

Data minimization matters most **before creating long-term copies**.

Simulated dataset:

| Source field | Example label | Operational need | Needed in voucher archive? |
|---|---|---|---|
| order_ref | Internal | Locate order | Possibly needed |
| delivery_status_final | Internal | Final state | Possibly needed |
| completed_at | Internal | Timestamp | Possibly needed |
| settlement_ref | Confidential per rubric | Reconciliation | Per purpose |
| recipient_phone | Confidential | Communication | Usually unneeded post-delivery, depends on obligations |
| full_shipping_address | Confidential | Delivery | Possibly only region or approved voucher |
| support_free_text | Unknown/mixed | Support | Do not carry automatically into general archive |
| payment_credential | Restricted | Isolated secure handling | Exclude from ordinary voucher archive |
| raw_http_payload | Potentially sensitive | Temp debugging | Usually unneeded |
| final_receipt_ref | Per record class | Proof of completion | Needed if policy requires |

### 7.1. Projection instead of SELECT *

An archive package for reconciliation may only need orderRef, final state, timestamp, authorized settlement reference, and evidenceRef. Do not copy raw contacts from operational tables unnecessarily.

### 7.2. Separate files with differing obligations

If a support case needs investigation notes retained for an approved period, place them in a case archive with separate access/holds. Do not mix them into every order archive opened to Finance staff.

### 7.3. Hashed/masked is not automatically anonymous

An orderRef, masked phone, or HMAC reference can still link to individuals via other sources. Assess labels and retention separately; never assume Public.

### 7.4. Retention rules must apply across fields, documents, and copies

A single table-level policy can keep fields long after their purpose ends. If the system cannot delete individual fields inside an archive, consider **packaging record families separately** so they can dispose on schedule.

## 8. Data classification and labels in the archive

Archives must preserve **effective labels or metadata sufficient to enforce current policies**, not just raw bytes.

### 8.1. Protection across C/I/A

- **Confidentiality:** who can view raw records/vouchers, sharing limits, and encryption.
- **Integrity:** stored data verified via checksums/provenance, preventing silent alteration.
- **Availability:** data available when retrieval is authorized; cold tiers carry retrieval delays and recovery policies.

### 8.2. Compartments and purpose

A Restricted record in a fraud compartment does not automatically open to anyone with "high clearance". Need-to-know, case assignment, purpose, and legal constraints still apply.

### 8.3. Label inheritance and label changes

When a source upgrades labels, archive copies and exports may need re-review. When an output has reduced data, evaluate a fresh label for the output without downgrading the source just because a field was dropped.

### 8.4. Unknown labels

An unclassified attachment must not move into broad-access storage merely because it is old. Mark Unknown/Review and apply conservative baseline controls per policy.

### 8.5. Archive read rights differ from storage admin rights

An operator can manage buckets, jobs, and recovery without having a duty to read customer plaintext. Separate roles/keys and use appropriate break-glass when content access is required.

## 9. Archive package and catalog structure

A good archive is not arbitrarily named files, but has a **catalog and manifest** supporting lookup, verification, expiration, and deletion.

Example logical structure:

~~~text
archive-domain/
  objectRef: opaque-id
  category: completed-order-evidence
  sourceAssetRef: orders
  recordRef: opaque-order-reference
  sourceVersion: 17
  schemaVersion: archive-order-v2
  policyVersion: archive-policy-v4
  classification: CONFIDENTIAL
  retentionTrigger: event:case-closed
  retentionRuleRef: approved-rule-id
  holdRefs: []
  payloadRef: controlled-object-location
  checksum: approved-digest-algorithm-and-value
  createdAt: timestamp-with-timezone
  expiresAt: derived-by-approved-policy
  accessProfile: restricted-evidence-review
  deletionState: active
~~~

### 9.1. Catalogs avoid opening raw data to search

A reviewer may need to locate records by controlled business keys. Catalogs should store **minimal references or protected indexes**, avoiding copying full phone numbers/names into broadly searchable tables.

### 9.2. Manifests and payloads must link securely

Manifests should record payload hash/checksum, version, size, format, record count where appropriate, and location ref. Never put raw secrets/PII in object keys or widely logged metadata.

### 9.3. Metadata also has classification

Object keys named customer-fullname-phone-... or tags holding emails can leak data through storage consoles and audits. Use opaque IDs and access controls for catalogs.

### 9.4. Referential integrity

If archiving multiple files in one case, maintain a manifest listing relationships and completion status. A single payload is not considered fully archived if mandatory vouchers are missing.

## 10. Secure archive flow architecture

~~~mermaid
flowchart TD
    A["Operational source / verified data contract"] --> B["Eligibility service"]
    C["Retention policy, labels, legal hold"] --> B
    D["Data owner approved projection"] --> B
    B --> E{"Eligible and authorized?"}
    E -->|No / Unknown| F["Keep in controlled source / review"]
    E -->|Yes| G["Scoped extract / transform / minimize"]
    G --> H["Stage protected archive package"]
    H --> I["Checksum, schema, completeness validation"]
    I --> J{"Verified?"}
    J -->|No| K["Retry / quarantine with audit"]
    J -->|Yes| L["Commit immutable/versioned object"]
    L --> M["Write catalog + manifest + retention state"]
    M --> N["Verify readable authorized retrieval"]
    N --> O{"Source purge allowed?"}
    O -->|No| P["Track two copies and separate expiry"]
    O -->|Yes| Q["Purge operational copy per approved policy"]
    M --> R["Controlled retrieval and audit"]
    R --> S["Temporary scoped release"]
    M --> T["Hold / retention / disposition process"]
    T --> U["Delete or resolve hold with evidence"]
~~~

### 10.1. Commit does not mean successful transition until verified

Before deleting the source, obtain **evidence of write, valid checksum, complete manifest, scope-matching metadata, and corresponding readability/recoverability**. Never delete solely after an HTTP 200 upload response without checking completeness.

### 10.2. Do not keep two raw copies longer than necessary

Once archiving succeeds and source purge is permitted, execute the purge per policy rather than leaving both operational and archive copies alive indefinitely. Co-existence windows must be explicit.

### 10.3. Transactions spanning two stores are non-trivial

SQL DBs and object storage generally lack a shared transaction. Use workflow state/idempotent steps and reconciliation rather than assuming atomic moves across systems.

### 10.4. Reconciliation is mandatory

Periodically compare eligible, staged, archived, cataloged, verified, source-purged, and expired records. Records stuck "staging forever" are unmanaged copies.

## 11. Selecting storage: hot, warm, cold, and offline

Storage tiers typically differ by **access frequency, latency, throughput, cost, and technical limits**; they do not equate to classification.

| Tier | General characteristics | Suitable problems | Risks/metrics to watch |
|---|---|---|---|
| Hot | Fast access, frequent serving | Operational or active records | Keeping raw too long |
| Warm | Infrequent yet moderately fast access | Periodic cases/reconciliation | Permission creep |
| Cold | Rare access; may carry restore delays/fees | Rarely read archives | Fails urgent business deadlines |
| Offline/air-gapped | Isolated from certain access paths | Special recovery/protection cases | Complex media/key/retrieval management |
| Immutable/WORM-capable | Restricts edits/deletes for configured duration | Tamper-resistant evidence/records | Can conflict with deletion needs if misdesigned |

### 11.1. Storage tier is not retention

Moving files to a cold tier does not prevent unauthorized access if ACLs are wide. Nor does it justify keeping files for 5 more years.

### 11.2. Parameters to measure

Retrieval lead time, access frequency, restore fees, minimum storage durations if platform-enforced, egress, redundancy, region/location, durability and availability commitments, media refresh, and key lifecycle.

### 11.3. Do not hardcode service pricing

Pricing changes over time/regions/providers. Model costs using real environmental parameters; avoid treating one price or tier name as permanent.

### 11.4. Cold does not mean backup

If an archive corrupts or loses its object key without recovery mechanisms, being in a cold tier will not save the data. DR/restore tests for the archive store are required.

## 12. Retention model for archived data

Retention should be specified by **record category + purpose + trigger + duration + exceptions/holds + disposition action**, mapped to where data actually lives.

Illustrative example:

~~~text
Record category: completed-order-evidence
Purpose: approved financial reconciliation
Trigger: reconciliation case formally closed
Duration: configured in approved retention schedule
Exceptions: authorized hold, correction, active dispute
Disposition: delete payload + indexes/copies as applicable
Evidence: job state, verification, approval references
~~~

### 12.1. Do not invent numbers from labels

CONFIDENTIAL or RESTRICTED are protection labels; **they do not determine 30 days, 1 year, or 7 years**. Retention may differ across business records, support notes, and logs by purpose/obligation.

### 12.2. Business event triggers differ from creation date

If a record must be kept from dispute closure date, counting from order creation risks premature deletion. Pick triggers per approved record class.

### 12.3. Retention clocks must be consistent

Store timestamps with timezones, define event sources, and handle backfills, clock skew, late events, status corrections, and policy versions. Avoid off-by-one-day drift from timezones or daylight saving across regions.

### 12.4. Holding for multiple reasons

An object may fall under multiple retention obligations. Define conflict resolution policies by appropriate authority rather than mechanically taking max(duration) when complex deletion requests or holds exist.

### 12.5. Expiration does not trigger instant deletion in every case

Grace/review workflows may exist per policy, yet every delay needs a reason, owner, and clear limit, preventing indefinite "pending deletion".

## 13. Legal holds, investigations, and eDiscovery

A **hold** is an approved exception preserving relevant records for a required period under a specific basis/proceeding.

### 13.1. What a hold record needs

~~~yaml
hold_ref: HOLD-SYNTHETIC-2048
status: REQUESTED_NOT_EFFECTIVE
case_ref: controlled-case-reference
requesting_authority_role: authorized_case_counsel
scope:
  asset_categories: [completed_order_evidence]
  record_refs: [opaque-record-ref]
  include_derived_copies: review_required
effective_from: null
expires_or_review_at: null
approval_ref: pending
release_requires_independent_review: true
access_profile: scoped_evidence_team
audit: required
~~~

An unapproved hold request is not grounds for indefinite retention/reading; in real cases, legal/investigative workflows are assessed under proper authority.

### 13.2. Holds do not grant blanket read permissions

A hold pauses disposition yet only case-relevant personnel gain retrieval rights. Storage admins still require separate mechanisms if content reading is needed.

### 13.3. Releasing holds requires re-evaluating retention

When a hold expires, do not return all records to Active automatically. Reassess expiration/deletion states and other obligations; some records may already be overdue for disposition.

### 13.4. Immutability does not equal legal compliance

WORM/Object Lock aids preservation yet does not record scope, justification, approvers, or hold end. Policy governance and execution evidence remain necessary.

## 14. WORM, object locks, and immutability

**Write Once Read Many (WORM)** and object retention/immutability mechanisms restrict modifying/deleting a version for a configured interval. They help preserve integrity for certain records, yet **can complicate deleting erroneous or expired data**.

### 14.1. Distinguish platform features

- **Versioning** keeps object versions; does not block authorized deletion.
- **Immutability/Object Lock** can block edits/deletes by duration/mode.
- **Legal hold flags** in some systems retain objects indefinitely regardless of calendar until removed.
- **Replication** adds copies; does not automatically sync delete or hold states as assumed.
- **Encryption** protects content; does not prevent deletion/overwrites.

Exact semantics, authority to alter retention/holds, and bypass capabilities depend on product/mode/version; test real tooling.

### 14.2. Do not use immutable tiers for all data by default

Locking raw contact fields immutably for years when policy only needs final receipts creates conflicts with deletion/minimization. Split data packages by retention and apply immutability only where justified.

### 14.3. Retention changes require approval

Extending retention, placing legal holds, or disabling guardrails are high-risk actions; enforce separation of duties, approvals, and audits. Never let an archive job self-set indefinite holds.

### 14.4. When correction is needed

Never silently alter preserved evidence if policy demands immutable originals. Record a correction record/version linked by provenance, ensuring readers see current versions and authorized history. Never assume overwrites are always valid.

## 15. Encryption, keys, and crypto-erasure

Archived data can be encrypted at rest and in transit, yet encryption only protects when keys and access are governed properly.

### 15.1. Dimensions to consider

- Encryption in transit and at rest.
- Key ownership, KMS/HSM/secret management per requirements.
- Separation of duties between storage operators and key operators.
- Key scopes by domain/tenant/record family where appropriate.
- Key rotation and testing reading old data post-rotation.
- Backup/recovery of keys per policy.
- KMS access logs and alerts.
- Provider/region constraints.
- Key state when legal holds, retention, or deletion execute.

### 15.2. Losing keys = losing retrievability

If documents must be kept as evidence yet encryption keys are lost, archive bytes become useless. Payload durability must pair with controlled key recoverability.

### 15.3. Conditional crypto-erasure

Destroying encryption keys can render data unreadable if **all copies can only be decrypted by the destroyed keys and no plaintext/other keys remain**. Practically, inspect shared keys, backups, cached plaintext, replication, key escrow, and verification requirements; never claim deletion completed just by disabling a key.

### 15.4. Do not mix credentials into archive packages

Access tokens, private keys, and passwords are not ordinary order vouchers. If they appear, strip/route them per secrets policy and evaluate rotation/revocation on exposure risk, rather than just encrypting and keeping them.

## 16. Integrity, checksums, and provenance

Being able to retrieve a file does not prove it is the **right version, right content, and unaltered**.

### 16.1. Verification layers

1. **Source selection:** exact records/versions/scope.
2. **Manifest completeness:** exact required file/field/attachment count.
3. **Checksum/content digest:** byte-level integrity using approved algorithms.
4. **Schema/serialization:** parseable under schema version.
5. **Catalog consistency:** metadata matches payload.
6. **Access/retrieval test:** authorized principals read; unauthorized denied.
7. **Restore/rehydration test:** when needed, usable per contract.
8. **Periodic verification:** detect corruption/missing objects throughout lifecycle.

### 16.2. Checksums do not prove valid content

A file exported missing a column still has a valid checksum for that flawed file. Validate **business completeness and field projection** before commit.

### 16.3. Do not self-claim tamper-proof

If a checksum sits beside the object with shared edit permissions, both can be altered. Immutability/evidence requires trust boundaries, independent logs, approvals, and proper key/metadata governance.

### 16.4. Provenance must preserve true sources

Record source asset, eventRef/transactionRef, schema version, transformation/projection version, actor/workload, and policy version (per scope). Retrievers must know where data came from and under what conditions.

## 17. Schema evolution, formats, and long-term readability

A package valid today may become unreadable years later if schemas, codecs, libraries, or keys vanish.

### 17.1. Store schema/contract versions

For example, archive-order-v2 may differ from v3 in currencies, timestamps, enums, or nullable fields. Manifests and parsers must know the version rather than assuming current columns fit historical data.

### 17.2. Choose maintainable formats

JSON/CSV/Parquet/PDF/A depending on purpose, scale, tooling, and record requirements. No single format fits all cases. Assess long-term readability, metadata, encoding, schemas, compression, and access.

### 17.3. Migrations must not lose provenance

When converting archive formats, record conversion lineage, source checksum, result checksum, parser version, quality checks, and approvers. Whether originals stay or dispose must follow their own purpose/retention.

### 17.4. Time and currency units

Historical data can carry currencies/locales/timezones. During schema migration, do not reinterpret amounts or timestamps using the current locale. Check typed fields, scales, offsets, and business semantics.

### 17.5. Periodic compatibility tests

Periodically decrypt/parse a synthetic or authorized set of records across schemas/versions under controlled conditions. Do not merely check object existence with HEAD; objects may be unreadable due to keys or codecs.

## 18. Retrieval: controlled access from the archive

Retrieving from an archive is a **new authorization event**, not reopening every ACL from when the record was Active.

### 18.1. Retrieval flow

~~~mermaid
flowchart TD
    A["Request archive retrieval"] --> B["Verify principal and current purpose"]
    B --> C["Resolve record category, label, tenant, holds"]
    C --> D["Evaluate row/field/action/recipient policy"]
    D --> E{"Authorized?"}
    E -->|No / Unknown| F["Deny / request review"]
    E -->|Yes| G["Fetch object through controlled service"]
    G --> H["Verify integrity and schema"]
    H --> I["Apply approved projection / masking"]
    I --> J["Deliver via time-limited view/reference"]
    J --> K["Audit metadata + register temporary copy"]
    K --> L["Expire session; clean working copies"]
~~~

### 18.2. Retrieval by record/field and purpose

An analyst may need monthly order counts, not permission to download full archived order profiles. A finance reviewer needs case-scoped vouchers; a security investigator needs case evidence per hold.

### 18.3. Signed URLs do not replace ABAC

A pre-signed/bearer URL can be forwarded; it does not recheck the current user after issuance. If used, bound scope/TTL/content, channels, and recipients per policy; never treat long-lived URLs as safe permissions.

### 18.4. Temporary workspaces have lifecycles

Cold restores can spawn temp copies in hot buckets, temp tables, or local files. Require TTL, permissions, logging, and verified cleanup; closing a UI session does not delete working copies.

### 18.5. Do not treat old archive data as current source of truth

Archived addresses/phones may be outdated. When using them for active operations, verify data quality, corrections, and purpose; never overwrite the source of truth with stale archive data.

## 19. Search/indexing on archives and data minimization

Archives need findability, yet a searchable index holding raw contacts across all history can be easier to mine than payloads themselves.

### 19.1. Minimal indexing

Index opaque objectRefs, record categories, event types, retention states, approved business key references, createdAt, labels, and controlled caseRefs. Avoid indexing full phones/addresses/free text unnecessarily.

### 19.2. Full-text search requires matching permissions

If content search is needed, the index must apply tenant/record/field labels and context at query time. Search snippets/highlights can leak raw data even when main payloads are blocked.

### 19.3. Search ACL drift

When users/groups/labels/holds change, index/document permissions must update too; never rely permanently on snapshot ACLs from archive time.

### 19.4. Delete indexes alongside payloads

Deleting objects while leaving search previews, thumbnails, or OCR text does not satisfy end-to-end disposition. Track derived assets and deletion propagation.

## 20. Access control, audit, and break-glass

Archives can hold years of history and sensitive fields, so permissions may be **narrower** than in active systems.

### 20.1. Role model

| Role | Duty | Should not automatically have |
|---|---|---|
| Data owner | Decides purpose, retention/field scope | Technical permission to bypass logs anytime |
| Data steward | Metadata/catalog/quality | Raw access outside duties |
| Archive operator | Job health, storage lifecycle | Raw view of all customers |
| Authorized reviewer | Views records for right case | Domain-wide bulk exports |
| Security responder | Contains/investigates incidents | Declassifying or keeping indefinitely |
| Privacy/Legal authority | Reviews obligations/holds where applicable | Retrieving arbitrary records without purpose |
| Key custodian | Manages keys within scope | Auto-reading payloads unaudited |
| Deletion service | Executes permitted disposition | Deleting held records or self-releasing holds |

### 20.2. Label- and scope-based ABAC

Decisions may evaluate verified principal, tenant, case/assignment, labels/compartments, action (VIEW/REHYDRATE/EXPORT/DELETE/CHANGE_HOLD), purpose, recipient, and session context. High clearance alone does not justify reading every record.

### 20.3. Minimal audits

Log opaque operationRef, actor/workload, opaque objectRef, asset category, policy version, outcome, and timestamp; never log raw payloads, secrets, full contacts, or complete attachments.

### 20.4. Break-glass

Emergency workflows need case references, approvals/authority, resource/action scope, TTL, enhanced audits, and retrospective reviews. Never accept client-declared "emergency=true".

## 21. Archiving at scale: batch, incremental, and CDC

A system with millions of records cannot archive via one full-table SELECT and single giant transaction. Volume strategy and resumability are essential.

### 21.1. Partitioned and cursor-based batching

Common techniques:

- Time/state partitioning with proper query indexes.
- Keyset/cursor pagination by stably ordered ID/version.
- Batch sizing tuned to throughput and resources.
- Splitting by tenant or domain to preserve isolation.
- Tracking high-watermarks and late events.
- Rate limiting to avoid degrading online traffic.
- Re-reading scope/holds if records change before commit/purge.

### 21.2. Snapshot consistency

A job reading headers at 09:00 and line items at 09:05 while transactions edit them risks inconsistent archive packages. Design snapshots, transaction isolation, or event-sourced versions matching preservation needs, rather than copying tables arbitrarily over time.

### 21.3. CDC alone is not an archive

Change Data Capture streams events to another store, yet often carries multiple versions, raw fields, and unhandled deletes/retention. CDC is a **signal source or transport**, not a complete archive policy.

### 21.4. Late-arriving records and corrections

Supplementary vouchers may arrive after archiving. Support append/correction/versioning workflows with reviewed lineage and retention. Never silently mutate immutable payloads or erase valid history.

### 21.5. Throttling and backpressure

Cap concurrent jobs, object writes, DB read load, and queue depths. If storage slows down, jobs should pause/retry rather than writing incomplete records and claiming archive success.

## 22. Managing transition states: prepare, stage, verify, commit, purge

Because DBs and object storage lack shared distributed transactions, every archive unit needs a **state machine and idempotency key**.

~~~text
DISCOVERED
   |
   v
ELIGIBILITY_APPROVED
   |
   v
EXPORTING
   |
   v
STAGED
   |
   v
VALIDATED
   |
   v
COMMITTED_AND_CATALOGED
   |
   v
SOURCE_PURGE_ELIGIBLE
   |
   v
SOURCE_PURGED

Any step failure -> RETRYABLE_ERROR / MANUAL_REVIEW
No source purge before verified archive commit.
~~~

### 22.1. Idempotency key

A job key can be (assetRef, recordRef, sourceVersion, archivePolicyVersion), computed in a trusted zone. Never use raw phone/email as job keys. On retry, check committed manifests/objects before creating extra copies.

### 22.2. Staged is not completed archive

A file uploaded to staging may lack metadata or checksums. Staging needs narrow permissions and TTL; do not publish to searchable catalogs as official records until validation passes.

### 22.3. Committing catalog and object

If the object write succeeds yet catalog fails, reconciliation must locate orphan objects, finish cataloging, or clean up per policy. If catalog writes before object and object fails, catalog must stay NOT_READY without issuing broken links or faking completeness.

### 22.4. Separating source purge

Purge operational records only when policy permits, archive is verified, no active relationships/holds block it, and the job holds authority. If the source is still needed for another use case, mark clearly why it remains.

### 22.5. State-event auditing

Record jobRef, opaque recordRef, step, version, outcome, retry count, validation ref, and timestamp. Never put raw payloads into failure logs.

## 23. Archive manifest: proposed schema

A manifest **should not duplicate the payload**. It describes what is stored and how it is controlled, minimally for operations.

~~~json
{
  "archiveRef": "ARC-DEMO-2048",
  "assetRef": "orders.completed_evidence",
  "recordCategory": "COMPLETED_ORDER_EVIDENCE",
  "source": {
    "datasetRef": "orders",
    "recordRef": "OPAQUE-ORDER-REF",
    "sourceVersion": "17"
  },
  "archiveFormat": {
    "name": "JSON",
    "schemaVersion": "archive-order-v2",
    "projectionVersion": "minimized-evidence-v3"
  },
  "classification": {
    "effectiveLevel": "CONFIDENTIAL",
    "compartments": ["APPROVED_ORDER_RECONCILIATION"],
    "policyVersion": "class-policy-v4"
  },
  "lifecycle": {
    "retentionRuleRef": "RETENTION-APPROVED-DEMO",
    "triggerRef": "RECONCILIATION-CLOSED",
    "triggerTime": "2026-11-30T08:00:00Z",
    "expiresAt": null,
    "holdRefs": [],
    "deletionState": "ACTIVE"
  },
  "integrity": {
    "algorithm": "SHA-256",
    "digestRef": "CONTROLLED-VERIFIED-DIGEST",
    "recordCount": 1,
    "payloadBytes": 2350
  },
  "storage": {
    "objectRef": "OPAQUE-STORAGE-REFERENCE",
    "tier": "APPROVED_COLD_TIER",
    "encryptionKeyRef": "MANAGED-KEY-REF"
  },
  "audit": {
    "jobRef": "JOB-SYNTHETIC-2048",
    "verificationState": "VERIFIED",
    "createdByWorkload": "archive-service"
  }
}
~~~

Dates, sizes, and codes here are fictitious. expiresAt=null in the illustration **does not mean indefinite retention**: real systems must resolve retention rules, flag uncomputable policy states if triggers/durations are missing, and **refuse committing as valid records** when mandatory conditions lack.

### 23.1. Where does the digest live?

Never embed sensitive data bytes into manifests. Hashes compute over payloads with clear canonical/byte representation rules. To guard against tampering with both manifest and payload, apply protection/independent audits fitting the trust model.

### 23.2. Metadata stored beside the object is insufficient

If object storage metadata is altered or lost, an external catalog must reconcile. Conversely, never turn the catalog into a raw contact store unnecessarily.

### 23.3. Manifest versioning

Manifest schemas can evolve. Define backward compatibility/migrations; never assume every client understands the same properties.

## 24. YAML policy-as-code: lifecycle archive illustration

The template below is a **learning-oriented design config**, not a lesson metadata YAML file and not standard syntax for any specific object storage or platform.

~~~yaml
policy_id: ARCHIVE-DATA-LIFECYCLE-EXAMPLE
version: 4
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

governance:
  accountable_owner_role: order_data_owner
  technical_operator_role: archival_platform_team
  steward_role: order_data_steward
  privacy_legal_review: where_applicable
  separation_of_duties:
    - retention_rule_changes
    - legal_hold_override
    - manual_disposition
    - bulk_export_from_archive

record_families:
  - id: completed_order_evidence
    purpose: approved_reconciliation
    source_asset: orders
    eligibility:
      required_business_state: CLOSED_AND_RECONCILED
      active_dispute: must_be_false_or_route_to_case_policy
      current_label: required
      retention_trigger: reconciliation_closed_at
    approved_projection:
      - order_ref
      - delivery_status_final
      - completed_at
      - reconciliation_ref
      - approved_evidence_ref
    exclude_by_default:
      - recipient_phone
      - raw_shipping_address
      - support_free_text
      - payment_secret
      - raw_http_body
      - debug_trace
    classification:
      effective_label: derived_from_approved_catalog
      compartments: preserve_when_applicable
      unknown_label: HOLD_FOR_REVIEW
    retention:
      schedule_ref: APPROVED_RETENTION_SCHEDULE
      clock_start: reconciliation_closed_at
      duration: RESOLVED_FROM_APPROVED_SCHEDULE
      unresolvable: BLOCK_COMMIT_AND_REVIEW
    legal_hold:
      allowed_only_when_authorized: true
      scope: record_family_and_case_refs
      release_requires_review: true
    access:
      normal: restricted_authorized_reconciliation
      temporary_retrieval: case_and_purpose_scoped
      bulk_export: separately_authorized
      service_read_raw: approved_workload_only
    disposition:
      on_expiry: review_holds_and_affected_copies
      approved_action: purge_payload_and_derivatives
      proof: required

storage:
  approved_tier: controlled_cold_storage
  region: selected_by_governance_and_business_requirements
  encryption:
    in_transit: required
    at_rest: required
    key_ref: managed_by_approved_key_policy
  versioning: reviewed
  immutability:
    enabled_only_for_approved_record_families: true
    retention_compatibility_review: required
  object_names:
    must_not_contain_raw_personal_data: true
  metadata_catalog:
    enforce_authorization: true
    no_raw_contact_in_index: true

workflow:
  idempotency_key:
    - asset_ref
    - record_ref
    - source_version
    - policy_version
  states:
    - ELIGIBLE
    - STAGED
    - VALIDATED
    - COMMITTED
    - SOURCE_PURGE_ELIGIBLE
    - SOURCE_PURGED
    - DISPOSITION_PENDING
    - DISPOSED
  stage_ttl: approved_short_duration
  checksum_validation: required
  schema_validation: required
  source_purge_requires_verified_commit: true
  reconciliation_required: true

retrieval:
  requires_current_actor_and_tenant_scope: true
  purpose_and_case_check: true
  field_projection_or_masking: required_when_applicable
  temporary_copy_ttl: approved_by_purpose
  prevent_raw_payload_logging: true
  export_requires_separate_permission: true

recoverability:
  key_recovery_review: required
  periodic_restore_test: synthetic_or_approved_scope
  replay_must_check_current_deletion_state: true
  check_current_labels_and_authorization: true

monitoring:
  - eligible_but_not_archived
  - staged_objects_over_ttl
  - manifest_or_checksum_mismatch
  - orphan_object_or_catalog_record
  - expired_but_not_disposed
  - holds_without_review
  - unauthorized_retrieval_attempts
  - raw_sensitive_data_in_archive_logs
  - archive_restore_failure

review_triggers:
  - source_schema_or_business_trigger_changed
  - new_field_or_data_type
  - new_legal_or_contractual_obligation
  - classification_or_access_policy_change
  - new_storage_vendor_or_region
  - key_rotation_or_kms_change
  - hold_created_or_released
  - deletion_or_correction_request
  - incident_or_integrity_failure
~~~

### 24.1. Why is exclude_by_default important?

Tables can gain new fields after policies are authored. If an archive job runs SELECT * or serializes domain entities, new fields silently leak into long-term copies. Archive only fields in the **approved projection allowlist**; unknown fields need review.

### 24.2. Do not use non-existent scheduleRefs

"RESOLVED_FROM_APPROVED_SCHEDULE" illustrates policy dependency. Production must validate duration/clock start/exceptions; if missing, jobs must never invent an arbitrary default.

### 24.3. Holds and immutability must be separated

Holds are justified decisions under authority; WORM is a technical mechanism. Locking an object does not record hold justification, and a case hold does not inherently require locking every object forever.

## 25. SQL: determining eligibility within controlled scope

SQL examples assume orders, reconciliations, and disputes tables. Adapt table names, transaction isolation, query plans, and indexing for real databases.

### 25.1. Select only eligible candidates

~~~sql
SELECT
    o.id,
    o.tenant_id,
    o.order_ref,
    o.version,
    r.closed_at AS retention_trigger_at
FROM orders o
JOIN reconciliations r
  ON r.order_id = o.id
WHERE o.tenant_id = :verified_tenant_id
  AND o.business_state = 'CLOSED'
  AND r.state = 'CLOSED'
  AND r.closed_at < :approved_archive_cutoff
  AND NOT EXISTS (
      SELECT 1
      FROM active_disputes d
      WHERE d.order_id = o.id
        AND d.state = 'OPEN'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM deletion_registry x
      WHERE x.record_ref = o.order_ref
        AND x.state IN ('DISPOSED', 'DELETION_PENDING')
  )
ORDER BY o.id
LIMIT :approved_batch_size;
~~~

This is only a **candidate query**; it does not verify data labels, holds, retention obligations, fields, or business consistency. Remaining checks must execute before extract/commit/purge.

### 25.2. Avoid offset pagination on mutating tables

Large OFFSETs are costly and records can be skipped/duplicated as rows change/delete. Keyset/cursor pagination with stable ordering or approved snapshots usually fits long batches better.

### 25.3. Do not rely on client tenant IDs

:verified_tenant_id must come from approved workload identity/job scope, not merely inbound query inputs. If a job handles multiple tenants, use explicit partitions/credentials and audits.

### 25.4. Do not automatically archive every CLOSED record

CLOSED is only a business signal. Case holds, pending refunds, data subject requests, Unknown labels, or corrections may exist. Eligibility needs all conditions met, never turning one SQL query into the entirety of governance.

## 26. SQL: minimal projection and state tracking

For eligible records, select **exact fields to archive**:

~~~sql
SELECT
    o.order_ref,
    o.delivery_status_final,
    o.completed_at,
    r.reconciliation_ref,
    r.evidence_ref
FROM orders o
JOIN reconciliations r
  ON r.order_id = o.id
WHERE o.tenant_id = :verified_tenant_id
  AND o.id = :approved_order_id
  AND o.version = :verified_source_version
  AND o.business_state = 'CLOSED'
  AND r.state = 'CLOSED';
~~~

### 26.1. Do not SELECT * only to strip on frontend

Raw sources and archive jobs usually run in backends, yet raw phones still risk entering buffers, logs, error reports, or staging. Projection at source shrinks exposure surface.

### 26.2. State updates using compare-and-set

A job table can track state alongside sourceVersion so two workers cannot commit the same record:

~~~sql
UPDATE archive_jobs
SET state = 'VALIDATED',
    verified_at = :verification_time,
    manifest_ref = :controlled_manifest_ref
WHERE job_ref = :job_ref
  AND state = 'STAGED'
  AND source_version = :expected_source_version;
~~~

Applications must check updated row counts, transaction boundaries, and optimistic locking; never assume an error-free UPDATE actually transitioned state.

### 26.3. Do not purge source via a single time condition

Never run DELETE FROM orders WHERE created_at < cutoff lacking owner/purpose/hold/catalog verification and retention. When purging source, check **verified commit + current eligibility + holds/deletions/relationships** right at execution.

### 26.4. Deleting in DB vs object storage differs

If an archive workflow copies then purges operational rows, ensure foreign keys, caches, search indexes, CDC, and backup state follow lifecycle rules. Successful DB DELETE does not mean every copy is governed.

## 27. Java/Spring Boot: archive contracts

Design should decouple **eligibility/authorization**, **approved projection**, **archive writing**, **verification/cataloging**, and **source disposition**.

The Java snippets below are architectural simulations, not complete production projects; they use interfaces to avoid assuming specific SDKs/cloud providers.

### 27.1. Data types

~~~java
import java.time.Instant;
import java.util.List;

public record ArchiveWorkload(
    String workloadId,
    String approvedTenantScope,
    String purposeRef
) {}

public record ArchiveCandidate(
    String sourceAssetRef,
    String recordRef,
    String tenantRef,
    long sourceVersion,
    Instant retentionTriggerAt
) {}

public record MinimalOrderEvidence(
    String orderRef,
    String finalStatus,
    Instant completedAt,
    String reconciliationRef,
    String evidenceRef
) {}

public record ArchiveDecision(
    boolean eligible,
    String classification,
    String recordFamily,
    String policyVersion,
    String approvedProjectionVersion,
    String approvedRetentionRuleRef,
    List<String> activeHoldRefs
) {}

public record ArchiveCommit(
    String archiveRef,
    String manifestRef,
    String objectRef,
    String verifiedDigestRef,
    boolean fullyVerified
) {}
~~~

### 27.2. Do not pass raw entities into archive functions

MinimalOrderEvidence intentionally omits recipient_phone, full_shipping_address, payment_secret, and free text. In production, field projection must derive from data owners/purposes and be enforced in repositories, not merely by type declarations.

### 27.3. Decisions must satisfy prerequisites

ArchiveDecision.eligible must never be a client-provided boolean. Decisions require authoritative policy sources and checks across tenant/record/hold, labels, retention, and schemas. A record lacking a retention rule must not commit normally merely because a job payload sets "eligible=true".

## 28. Java/Spring Boot: archive service verifying before purge

~~~java
import org.springframework.stereotype.Service;

@Service
public final class OrderEvidenceArchiveService {
    private final ArchiveEligibilityPolicy eligibility;
    private final ApprovedEvidenceReader reader;
    private final VerifiedArchiveWriter writer;
    private final ArchiveCatalog catalog;
    private final OperationalDisposition disposition;
    private final SafeArchiveAudit audit;

    public OrderEvidenceArchiveService(
        ArchiveEligibilityPolicy eligibility,
        ApprovedEvidenceReader reader,
        VerifiedArchiveWriter writer,
        ArchiveCatalog catalog,
        OperationalDisposition disposition,
        SafeArchiveAudit audit
    ) {
        this.eligibility = eligibility;
        this.reader = reader;
        this.writer = writer;
        this.catalog = catalog;
        this.disposition = disposition;
        this.audit = audit;
    }

    public ArchiveCommit archive(
        ArchiveWorkload actor,
        ArchiveCandidate candidate
    ) {
        ArchiveDecision decision =
            eligibility.evaluate(actor, candidate);

        if (!decision.eligible()
            || decision.approvedRetentionRuleRef() == null
            || decision.approvedProjectionVersion() == null) {
            throw new SecurityException("ARCHIVE_NOT_ELIGIBLE");
        }

        MinimalOrderEvidence evidence =
            reader.readWithinApprovedScope(
                actor, candidate,
                decision.approvedProjectionVersion()
            );

        if (evidence == null) {
            throw new IllegalStateException("SOURCE_NOT_AVAILABLE");
        }

        // Writer is responsible for serialization, staging,
        // schema validation, checksum verification and commit.
        ArchiveCommit commit = writer.writeAndVerify(
            candidate, decision, evidence
        );

        if (!commit.fullyVerified()) {
            throw new IllegalStateException("ARCHIVE_NOT_VERIFIED");
        }

        catalog.registerVerified(
            actor, candidate, decision, commit
        );

        audit.recordMetadataOnly(
            actor.workloadId(),
            candidate.recordRef(),
            commit.archiveRef(),
            decision.policyVersion(),
            "ARCHIVE_VERIFIED_AND_CATALOGED"
        );

        // Intentionally separate: source purge requires its own
        // current authorization/hold/retention/relation checks.
        // Do NOT delete source here unconditionally.
        disposition.markPurgeCandidateForSeparateReview(
            actor, candidate, commit
        );

        return commit;
    }
}

interface ArchiveEligibilityPolicy {
    ArchiveDecision evaluate(
        ArchiveWorkload actor,
        ArchiveCandidate candidate
    );
}

interface ApprovedEvidenceReader {
    MinimalOrderEvidence readWithinApprovedScope(
        ArchiveWorkload actor,
        ArchiveCandidate candidate,
        String approvedProjectionVersion
    );
}

interface VerifiedArchiveWriter {
    ArchiveCommit writeAndVerify(
        ArchiveCandidate source,
        ArchiveDecision decision,
        MinimalOrderEvidence evidence
    );
}

interface ArchiveCatalog {
    void registerVerified(
        ArchiveWorkload actor,
        ArchiveCandidate source,
        ArchiveDecision decision,
        ArchiveCommit commit
    );
}

interface OperationalDisposition {
    void markPurgeCandidateForSeparateReview(
        ArchiveWorkload actor,
        ArchiveCandidate source,
        ArchiveCommit commit
    );
}

interface SafeArchiveAudit {
    void recordMetadataOnly(
        String workloadId,
        String sourceRecordRef,
        String archiveRef,
        String policyVersion,
        String outcome
    );
}
~~~

### 28.1. Why not delete the source directly?

The writer may verify while catalog commit fails; a legal hold may arise; business relationships may change. Purging needs a **separate step and revalidation right before deletion**, never equating successful archive with delete permission.

### 28.2. Additional production concerns

- Workload authentication via infrastructure identity.
- Transaction isolation/snapshot consistency.
- Idempotency keys and version checks.
- Authoritative retention/hold policy resolution.
- Blob streaming and memory bounds.
- Retry/saga state, orphan cleanup, and monitoring.
- Encryption/key management, schema compatibility.
- Raw-data-free logs, tracing, exception mapping.
- Catalog reconciliation and periodic checksum verification.
- Tenant isolation and access audits.
- Proper disposal/correction/deletion propagation.

### 28.3. Do not assume @Service annotation provides security

Spring annotations only wire components. Field-level/row-level authorization, secure storage, policy/hold enforcement, restricted raw access, and incident handling still require explicit design and enforcement.

## 29. Pseudocode: disposition after retention expires

~~~text
function disposeArchive(dispositionJob):
    actor = verifyApprovedDispositionWorkload(dispositionJob.actor)
    entry = catalog.load(dispositionJob.archiveRef)
    currentPolicy = retentionRegistry.loadEffectivePolicy(entry.category)

    if not actor.authorizedFor(entry, DELETE):
        return DENY

    if entry.state == DISPOSED:
        return ALREADY_COMPLETED_WITH_EVIDENCE

    if currentPolicy.unresolved() or entry.holdStateUnknown():
        return HOLD_FOR_REVIEW

    if legalHoldRegistry.hasEffectiveHold(entry):
        return RETAIN_WITH_HOLD_REFERENCE

    if not currentPolicy.isExpired(entry.triggerTime):
        return NOT_EXPIRED

    dependencies = lineage.findManagedCopies(entry)
    if dependencies.incomplete() or dependencies.hasPendingExceptions():
        return REVIEW_COPY_SCOPE

    plan = dispositionPlanner.createApprovedPlan({
        payloadObject,
        manifestAndCatalog,
        searchIndexAndOCRCache,
        retrievalWorkingCopies,
        approvedReplicaAndBackupHandling,
        evidenceRetention
    })

    if not plan.hasRequiredApprovals():
        return PENDING_APPROVAL

    result = dispositionExecutor.executeIdempotently(plan)
    verification = dispositionVerifier.verify(result, plan)

    if not verification.passes():
        return DISPOSITION_PARTIAL_WITH_INCIDENT

    catalog.recordDisposedWithMinimalProof(verification)
    return DISPOSED
~~~

### 29.1. Do not delete before knowing scope

A DELETE on object storage may remove only the current version while leaving prior versions intact. Understand versioning, replication, locked versions, retention/holds, and derivative objects per platform.

### 29.2. Disposition evidence does not mean keeping raw indefinitely

Record jobRef, opaque archiveRef, policy version, approvals, actions/outcomes/timestamps without retaining expired payloads. Evidence retention has its own schedule and permissions.

### 29.3. Some copies cannot be deleted immediately

Backups/immutable versions can be handled via rotation/restore restrictions per evaluated policies and obligations; never claim instant physical deletion without evidence.

### 29.4. Revalidation must prevent races

A hold placed mid-disposition or changing permissions can invalidate the action. Design transaction/lock/version rechecks for high-risk states and handle partial failures transparently.

## 30. Disposition: object versioning, indexes, and copies

An archived object can appear in multiple places post-creation:

| Copy/derivative | May contain | At disposition |
|---|---|---|
| Current object version | Archive payload | Delete exact version per policy |
| Previous object versions | Older copies after corrections | Review/version-specific disposition |
| Cross-region replicas | Payloads and metadata | Propagate deletes/verify as feasible |
| Search index | Metadata, tokens, snippets | Delete index documents/entries |
| OCR/preview cache | Extracted text/images | Clean up and check TTL |
| Analytics/export copies | Data read from archive | Track recipients, scope, retention |
| Retrieval temp tables | Raw working copies | Expire/revoke/verify cleanup |
| Logs/APM | May hold raw if mis-instrumented | Fix source and handle copies |
| Backups/archive backups | Historical snapshots | Rotation/restore policies and evidence |
| AI/vector index | Embeddings and document refs | Data lineage/delete pipelines |

### 30.1. Delete markers do not erase bytes

In versioned object storage, a delete marker or hiding an object from listings does not delete all versions. Know platform APIs and disposition evidence.

### 30.2. Rehydration spawns a new lifecycle

If a user restores an archive into a temp data mart for analysis, track that copy and its TTL separately. Do not treat it as "unrelated" to the archive.

### 30.3. External recipients

If archive evidence was exported to partners or authorized investigators, deleting at source does not auto-delete recipient-held copies. Track scope, contractual/obligation terms, deletion confirmations where appropriate, and verification limits.

### 30.4. Disposition is a conditional state

Do not mark all copies Disposed if only the primary payload was deleted. States like Partial, PendingExternalConfirmation, Held, or BackupRotationPending may be required.

## 31. Restore, replay, and rehydration must not resurrect deleted data

Archive stores may be read for retrieval, DR, or index rebuilds. This is risky because **old data carries stale permissions/labels/deletion states**.

### 31.1. Pre-publish checks after restore

1. Verify restore purpose and executor.
2. Verify checksums, schemas, and keys.
3. Load current classifications, approved obligations, and tenant scope.
4. Load deletion registry/tombstones and corrections.
5. Exclude records no longer permitted to be served.
6. Apply current field projections and masking.
7. Never restore old ACLs/group assignments as current rights.
8. Rebuild indexes under current permissions and labels.
9. Track temporary/derived copies and TTLs.
10. Test outputs before opening access.

### 31.2. Deletion registry must be trustworthy

If a record was deleted at source yet archive backups were not updated, replay cannot rely on stale snapshots. Maintain a current deletion status source and reconciliation mechanism.

### 31.3. DR differs from user-level retrieval

Recovering a system to restore availability may need broad reads inside a trusted zone; that does not let every user read all records post-restore. Separate disaster recovery operator rights from business access.

### 31.4. Measure archive RTO/RPO

Cold tiers can take time for rehydration and key recovery. Define RTO/RPO for real needs (audits, cases, DR) and test them rather than guessing from brochures.

## 32. Monitoring archive reliability

An archive system may remain "untouched" for years and fail only when needed for reconciliation. Monitor both technical and governance health.

| Metric | Question |
|---|---|
| Eligible records unarchived | What is the pipeline backlog? |
| Staged objects past TTL | Are there stray raw copies? |
| % successful verified commits | Do archives have complete checksums/catalogs? |
| Source purge lag post-commit | Are two copies kept too long? |
| Orphan objects/catalog entries | Are metadata and payloads synced? |
| % passing integrity checks | Are there corrupt/missing objects? |
| Keys inaccessible per policy | Have we lost archive readability? |
| Retrieval success/latency by tier | Does it meet business needs? |
| Unauthorized retrieval attempts | Are access controls working? |
| Pending/expired legal holds | Are holds reviewed and released on time? |
| Expired not disposed | Does retention execution have a backlog? |
| Uninventoried copies | Is lineage broken? |
| Backup restore revalidation failures | Risk of resurrecting data? |
| Archive cost by record family | Over-retention or wrong tier design? |
| Raw sensitive content in logs | Is archive tooling itself leaking? |
| Untested policy/schema versions | Risk failing to read historical data? |

### 32.1. "0 retrievals" is not automatically success

Records might not be needed, authorized users might not know how to search, or retrieval might be broken. Combine availability tests, obligations, and business usability.

### 32.2. "0 deletion events" may signal stalled retention

If many records expired without disposition, clocks/holds/engines may be broken. Track expiration cohorts, pending decisions, and execution evidence.

### 32.3. Measure by record family and policy

Do not mix orders, debug logs, investigation evidence, and regulated records into one average; retention and access differ.

## 33. Protecting archives against threats and misconfigurations

An archive can concentrate years of records in one place, making it attractive for unauthorized access and human error.

### 33.1. Threat scenarios to evaluate

- Storage bucket/listing made public or anonymously shared.
- Archive service account has unrestricted domain-wide read/delete rights.
- Pre-signed retrieval URL has overly long expiry or gets forwarded.
- Keys shared across tenants/record families, widening blast radius.
- Administrator disables versioning/immutability unreviewed.
- Object keys contain emails/phones and get logged.
- SELECT * jobs copy raw payment_secrets, contacts, and free text.
- Staging/quarantine retains orphan objects indefinitely.
- Search index holds previews/OCR text without ACLs.
- Replication fails to propagate labels/retention/deletion states properly.
- Backup restore reopens old permissions or resurrects deleted records.
- High-clearance internal user without a case retrieves in bulk.
- Ransomware or operator error alters/deletes payloads/manifests.
- Residual access remains after offboarding.
- Cold tier recovery delay exceeds voucher production deadlines.

### 33.2. Defense in depth

Apply private-by-default, workload identities, scoped policies, key management, immutable controls where justified, checksums, independent audits, retention/hold governance, network egress restrictions where appropriate, and controlled retrieval. Never treat one mechanism like encryption or WORM as replacing every other layer.

### 33.3. DLP does not replace source minimization

DLP can spot archive CSVs holding out-of-scope contacts, yet if the pipeline already ran SELECT * and uploaded raw data, an unnecessary copy was created. Fix field projections at extract; DLP is a supplemental channel safeguard.

### 33.4. Backup archive stores and copy lifecycles

If the archive has replicas/DR backups, apply matching security, ownership, and key management; never copy raw archives into test environments or new providers unreviewed.

## 34. Archive costs and optimizing without sacrificing safety

Moving to cold tiers lowers storage costs yet increases retrieval, request, egress, metadata, and operational charges; over-archiving can raise total costs.

### 34.1. Cost components

~~~text
Total archive cost over period =
    stored_bytes * applicable_storage_rate
  + write/transition/request charges
  + retrieval and rehydration charges
  + data transfer/egress
  + replication/redundancy costs
  + indexing/catalog/metadata costs
  + encryption/key management costs
  + validation/restoration test costs
  + labor: governance, incident, disposition
~~~

Structural formula; some providers enforce minimum storage durations or distinct fees. Use current pricing and model per actual region/provider.

### 34.2. Reduce data before archiving

Dropping raw request payloads, surplus contacts, duplicate attachments, unneeded debug logs, and purposeless derived copies lowers both cost and risk. **Compression does not replace minimization**: compressed data is still retained data.

### 34.3. Hot vs cold by real demand

If records need daily lookups, cold tiers incur latency and high retrieval fees. If rarely touched, hot tiers waste money. Choose from verified access patterns and preservation duties.

### 34.4. Do not optimize cost via improper deletion

Records required under active obligations must not be deleted merely because cold storage is expensive. Likewise, cheap storage creates no authority to retain data past expiry.

### 34.5. Assess disposal costs

Once data expires, versioning/replicas/locked objects can keep generating charges. Monitor expired-not-disposed and understand platform constraints before choosing immutable modes.

## 35. Connecting archives with data subject requests and corrections

Personal data requests may require lookup, correction, restriction, or deletion depending on basis and applicable scope. An archive must provide **locators, ownership, and lifecycle** adequate to handle verified requests.

### 35.1. Locate data without over-broadening access

Do not build a searchable table of all personal identifiers open to every support agent. Request cases can use a narrowly permissioned service, controlled identifier matching, and results returning only approved asset/object refs.

### 35.2. Handling corrections

If archived info is wrong, record corrections/addendums with provenance without silently altering evidentiary history. Exact mechanics depend on records policies and real obligations.

### 35.3. Delete or retain under exceptions

A deletion request may intersect active obligations/holds. Workflows must verify authority, scope, and basis, document reasons when disposition is deferred, restrict usage while waiting, and **never blindly default to always delete or always retain**.

### 35.4. Copy discovery and lineage

When locating copies, check sources, archives, search indexes, exports, BI, tests, caches, backups, and recipients. Process all within governance scope, remaining transparent about unverified areas.

### 35.5. Who can access request records

Requests and lookup outputs can hold sensitive identifiers; audits/tickets need permissions, retention, and minimal data, never forwarding full dossiers into general chat.

## 36. Data quality, completeness, and archive accuracy

An archived package with a valid checksum yet missing vouchers or inconsistent data still fails its purpose.

### 36.1. Quality dimensions

| Dimension | Question |
|---|---|
| **Completeness** | Are all approved fields/vouchers present? |
| **Accuracy** | Do values match the authoritative source at snapshot time? |
| **Consistency** | Are headers/line items/statuses/currencies/times consistent? |
| **Validity** | Do formats/schemas/parsers meet contracts? |
| **Uniqueness** | Was a record-version archived twice? |
| **Timeliness** | Transitioned at the right time, neither premature nor overly late? |
| **Provenance** | Are source, version, and transformation evidence present? |
| **Retrievability** | Can it be read/decrypted/retrieved within scope? |
| **Integrity** | Payloads/manifests unaltered outside processes? |

### 36.2. Do not mask source bugs by archiving

If receipts are missing or statuses conflict, quarantine/review before commit; never "archive first and fix later" if it creates flawed vouchers.

### 36.3. Do not silently alter historical originals

Corrected historical records should use versions/addendums per policy, especially when evidentiary value exists. Data quality is never an excuse for untraceable history tampering.

### 36.4. Check counts and completeness per record family

An invoice package may require 1 header and N detail lines; do not compare byte lengths alone. Define contract fields, relationships, and mandatory references; test with synthetic data.

## 37. Safe testing for archive workflows

A test suite must cover **happy paths, denied permissions, missing data, system failures, and state-change races**.

### 37.1. Unit tests

- Eligibility by business state and triggers.
- Retention clocks, timezones, leap days, late events.
- Field projection allowlists stripping raw phones/secrets.
- Label/Unknown/compartment handling.
- Hold lookups and releases.
- Idempotency keys/dedup state.
- Payload schemas and digest calculations.
- Policy version validation.
- Disposition conditions and copy references.

### 37.2. Integration tests

- Object write succeeds yet catalog fails.
- Catalog succeeds yet object checksum mismatches.
- Retries with same archiveRef/sourceVersion.
- Concurrent workers processing the same record.
- Source version changing between extract and commit.
- User offboarded/assignment revoked before retrieval.
- KMS key unavailable/rotated.
- Staging object past TTL.
- Search index missing updated label.
- Backup restore carrying stale ACLs/deletion state.
- WORM/hold blocking delete; job must not falsely report Disposed.

### 37.3. E2E tests

Starting from synthetic source data: move right records/fields, verify catalog/payload, test retrieval rights, field masking, source purge post-approved event, expiry/disposition, search index cleanup, temp copy TTL, and restore revalidation. Never use real records for demos.

### 37.4. Do not test via arbitrary production deletes

Prove disposition using synthetic fixtures or topology-matched test environments; destructive production steps require separate authorization/change controls.

## 38. Test matrix for archive, hold, restore, and deletion

| Scenario | Expected outcome |
|---|---|
| Order still in delivery | Not eligible |
| Order closed yet reconciliation incomplete | Not yet archived under this rule |
| Order closed yet dispute active | Route to case/hold policy, do not purge |
| Record validly deleted | Not resurrected during archive/replay |
| Attachment missing label | Unknown/Review, no broad release |
| New field emergency_contact appears | Excluded from archive projection automatically |
| payment_secret in raw entity | Absent from archive evidence package |
| support_note has out-of-purpose phone | Excluded from default package |
| Incomplete staging upload | Not committed as verified |
| Checksum mismatch after copy | Reject/retry, do not purge source |
| Incompatible schema | Hold/migrate with provenance |
| Catalog write fails after object commit | Reconcile orphan, do not report complete |
| Object write fails after pending catalog state | Do not issue retrieval links |
| Two concurrent jobs on same record | Idempotent, no unmanaged duplicates |
| Source version changes post-extract | Re-evaluate/retry per contract |
| Job crashes between stage and verify | Resume/clean up per TTL |
| Data owner has not approved retention | Do not assume arbitrary defaults |
| Lacks trusted trigger time | Hold/review |
| Timezone-skewed timestamps | Clock policy handles accurately |
| Retention unexpired | Do not dispose |
| Legal hold active | Do not dispose in scope |
| Legal hold released, retention expired | Reevaluate then disposition |
| Hold placed while purge runs | Recheck/concurrency control |
| Current object version deleted yet previous remains | Do not auto-report fully disposed |
| Search index holds OCR text of deleted object | Cleanup needed |
| Retrieval user in wrong tenant | Deny record |
| Storage admin lacks business purpose | Cannot download raw automatically |
| Pre-signed URL forwarded | Scope/TTL/recipient risk evaluated |
| Raw retrieval copied to temp analytics | Track copy/TTL, field controls |
| KMS key inaccessible | Retrieval fails and alerts; do not assume recoverable |
| Post-key rotation fails reading old archive | Recovery test fails |
| Restored backup has stale ACLs | Reapply current |
| Restored backup has deleted records | Tombstones/deletion state block serving |
| Search index rebuilt after retention expiry | Do not index expired/disposed records |
| Cold-tier archive object needs rehydration | Latency/cost within approved targets |
| Unreviewed WORM lock longer than retention | Design/policy risk |
| Job log prints raw phone | Sentinel security test fails |
| Archive CSV export has out-of-scope fields | Deny/field projection test fails |
| BI reader views aggregates | No unauthorized raw drill-down |
| External vendor receives archive package | Recipient/purpose/contract controls |
| Partial disposition due to replica error | Do not report fully disposed |
| Evidence log contains raw attachment | Test fails; minimize evidence |
| Synthetic export with valid checksum, complete fields | PASS archive verified |

### 38.1. Positive path tests

A system that always denies archiving/retrieval looks secure yet fails its mission. Test authorized users retrieving scoped records, within duration, exact fields, and recovering when needed.

### 38.2. Negative path tests

Include cross-tenant, missing clearance/compartment, no-purpose, expired assignments, denied exports, legal hold scopes, and unknown classifications. Never test login roles alone.

### 38.3. Test actual generated payloads

A unit test computing checksums does not prove export files have right fields. Test schemas, serialized payloads, manifests, object versions, temporary copies, and log sinks.

## 39. Archive observability, alerts, and runbooks

Operations must separate **technical failures** from **policy failures**.

### 39.1. Alert groups

| Type | Example | Handling |
|---|---|---|
| Eligibility drift | Unexplained backlog growth | Review job/data states |
| Integrity failure | Digest mismatch | Quarantine, verify source/replica |
| Retention gap | Expired not disposed | Owner/hold review |
| Access violation | Cross-tenant retrieval attempt | Security triage |
| Key outage | Cannot decrypt archive | KMS/recovery procedure |
| Orphan object | Blob without catalog | Reconcile/cleanup |
| Policy conflict | Hold and disposition trigger together | Halt destructive steps, review |
| Recovery gap | Restore test fails | DR remediation |
| Data leak | Raw phone enters logs/metadata | Contain and fix source |
| Cost anomaly | Spike in retrievals/replicas | Investigate usage; do not weaken controls arbitrarily |

### 39.2. Urgent retrieval runbook

1. Verify request, actor, purpose/case, and scope.
2. Locate exact archiveRef via authorized catalog.
3. Verify label, holds, retention/deletion state.
4. Check minimum necessary data level.
5. Perform retrieval under appropriate role; write metadata audit.
6. Verify integrity/schema; do not export extra raw data beyond request.
7. Grant time-bounded access or temporary workspace.
8. Clean up temp copies and verify post-action.
9. Record outcomes and limits.

### 39.3. Unreadable data runbook

Distinguish missing object, key unavailable, policy deny, archive corruption, parser incompatibility, and unrehydrated cold tier. Never seek permission bypasses just to "check if the file opens".

### 39.4. Reports free of raw data

Dashboards should use counts, states, policy versions, record families, and controlled tenant categories/refs. Never put customer phones/emails/notes in time-series labels or alerts.

## 40. Incident: mis-shared archive or undeletable data

Suppose an archive voucher bucket was granted broad read access; inside it sits an old file containing unstripped raw contacts.

### 40.1. Response process

1. **Contain:** tighten IAM/ACLs/links, pause exports/retrievals if needed.
2. **Verify facts:** effective policies, principals, groups/guests, object versions, timeframe.
3. **Assess data:** labels, raw fields, record counts, linkability, and C/I/A impact.
4. **Inspect access logs:** who could access, actual downloads per available evidence.
5. **Locate copies:** replicas, exports, screenshots, search indexes, logs, backups, partner copies.
6. **Coordinate stakeholders:** Data owner, Security, Privacy/Legal, and platform custodians.
7. **Remediate:** projections, ACLs, key/secret reviews, retention/hold reconciliation, cleanup/copy handling.
8. **If real secrets exposed:** evaluate revocation/rotation per incident procedures.
9. **Verify:** test deny/allow, metadata free of raw, restore/retention intact.
10. **Postmortem:** add CI checks, policy guardrails, drift monitoring, data map updates.

### 40.2. Do not mistake ACL revocation for deleting downloads

Downloaded files can continue existing outside the system. Track requests and verification limits within scope. Reports must not declare all copies gone without evidence.

### 40.3. When objects are WORM-locked

If unauthorized data sits inside an immutable object, evaluate lock type, expiry, obligations, authoritative parties, and platform-supported options. **Never recommend bypassing a retention lock illegally**; restrict access/processing and handle per approved policy/authority.

### 40.4. Incident evidence also needs retention

Logs, forensic snapshots, and incident tickets can hold the very data exposed. Do not let evidence collection spawn a new unowned, indefinite raw store.

## 41. Case study: archiving order data after delivery

### 41.1. Context

An enterprise runs Order Service, Support Portal, Delivery App, Finance Reconciliation, Search, Logs/APM, BI, and cold archive. Operational table holds:

~~~text
order_ref                  INTERNAL
final_delivery_status      INTERNAL
completed_at               INTERNAL
reconciliation_ref         CONFIDENTIAL by local rubric
recipient_phone            CONFIDENTIAL
shipping_address           CONFIDENTIAL
payment_credential         RESTRICTED
customer_note              UNKNOWN / mixed unstructured
raw_http_debug             POTENTIALLY SENSITIVE
receipt_evidence_ref       classification per content
~~~

Labels here are simulated.

### 41.2. Flawed design

A nightly cron runs:

~~~text
SELECT *
FROM orders
WHERE created_at < cutoff

Serialize whole entity into JSON,
upload to public-indexed cold bucket,
then delete source rows immediately.
~~~

Potential consequences:

- Creates unnecessary copies of raw contacts, secrets, and debug data.
- Uses created_at instead of business retention triggers.
- Deletes source while transactions/disputes are unfinished.
- Unverified archive readability, checksums/schemas.
- Bucket/index permissions overbroad or metadata has PII.
- Every record family shares the same retention.
- Missing legal holds/corrections/deletion states.
- Future restores can resurrect deleted data.
- Archive lacks owners/disposition plans.

### 41.3. Improved design

1. **Governance:** data owner approves record family "completed-order-evidence" and reconciliation purpose, required fields, triggers, and retention schedule.
2. **Eligibility:** only closed/reconciled records with no active workflow affecting scope; check holds, corrections, deletions, and labels.
3. **Projection:** select final status, timestamp, reconciliationRef, and approved receiptRef; omit raw phone/address/credentials/debug unless needed.
4. **Archive write:** restricted staging, manifest/checksum/schema validation, commit, and catalog.
5. **Source cleanup:** after verified commit and current policy checks, purge permitted operational fields/records; track co-existing copies.
6. **Access:** Finance reviewers read exact vouchers by case; support lacks tenant-wide raw archive reads.
7. **Lifecycle:** expiration clocks/hold reviews, disposal across object versions/derived copies, and deletion registry.
8. **Recovery:** synthetic restore tests, verify KMS/schemas/labels, and prevent reintroducing deleted records.

### 41.4. Design outcomes table

| Goal | Mechanism | Must verify |
|---|---|---|
| Minimize long-term data | Approved field projection | No raw phones/secrets/debug |
| Transition at right time | Eligibility + business event trigger | Active records not archived |
| Protect records | Labels/ABAC/encryption | Wrong tenant/purpose denied |
| Avoid losing vouchers | Checksums, manifests, retrieval tests | Exact version readable |
| Avoid indefinite keeping | Retention clocks, disposition | Expired records processed |
| Avoid accidental deletion | Hold/current state checks | Held cases not purged |
| Avoid data resurrection | Deletion registry before replay | Restores exclude deleted records |
| Operability | Job states, metrics, runbooks | Retries and orphan cleanup |

### 41.5. Lesson

Good archiving is not moving as much data as possible. It builds a **minimal, accountable record pack** that is retrievable, verifiable, protected, and expirable.

## 42. Anti-patterns to avoid

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| Treating archive as backup | Lacks searchability/records governance | Distinguish goals and design separately |
| Treating cold tier as retention | Over-retention or wrong deletion | Approved retention schedules |
| Moving all records "over 90 days" | Wrong triggers, open cases | Business eligibility |
| SELECT * as archive package | Copies surplus data and secrets | Approved field projections |
| Archiving full customer profiles | Exceeds purpose | Separate record families |
| Keeping raw logs/debug with vouchers | Unneeded data exposure | Debug minimization + log lifecycles |
| Leaving attachments unclassified | Unknowns enter broad shares | Label/review first |
| Deleting source right after copy | Data lost on incomplete objects | Verify + catalog before purge |
| Missing state/idempotency | Duplicates or skipped records | Saga/state machines |
| Manifests holding phones/emails | Metadata leaks | Opaque refs |
| Hashes used as anonymization | Linkability/brute force | Output risk assessments |
| Checksums without field checks | Flawed files still match hash | Schema/business validation |
| Omitting schema versions | Long-term unreadability | Version/compatibility tests |
| Storage operators read all raw data | Overbroad privileges | Separation of duties |
| Overlong signed URLs | Shareable bearer links | Short TTL + scoped access |
| Indefinite WORM for all data | Conflicts with deletion/minimization | Record family/retention reviews |
| Domain-wide holds without expiry/review | Over-retention | Scoped hold governance |
| Releasing holds without checking expired | Surplus records linger | Reevaluate disposition |
| Losing KMS keys | Bytes exist yet useless | Key recovery controls |
| Deleting one object version as sufficient | Previous versions remain | Version-specific disposition |
| Deleting payloads while leaving indexes | Snippets/OCR persist | Lineage/deletion propagation |
| Rehydrating then leaving temp forever | Growing raw copies | TTL + cleanup verification |
| Snapshot replay ignoring tombstones | Resurrects deleted records | Current deletion registry |
| Restoring old ACLs | Offboarded users regain reads | Reapply current IAM/ABAC |
| Skipping retrieval tests | False confidence in unusable archives | Periodic restore tests |
| Not logging actual state | Cannot prove archive/deletion | Metadata audits |
| Dashboard indexes all contacts | Spawns new PII store | Minimal catalogs |
| Encrypted yet public bucket | Access/key risks | Layered IAM/encryption |
| Keeping "just in case needed later" | Indefinite retention | Specific purposes/owners |
| Counting storage cost only | Misses fees, keys, DR, compliance | TCO and data reduction |

## 43. Case scenarios

### Scenario A — Delivered yet under dispute

Order was DELIVERED 120 days ago, yet the customer has an open dispute; cron tries to archive and delete the whole record.

**Question:** Is eligibility met?

**Hint:** Not yet. Check business state, dispute/case policies, legal holds if applicable, exact retention triggers, projected fields, and source deletion authority.

### Scenario B — Cold bucket holds credentials

Archive service ran SELECT * and copied payment_credential into JSON. Files sit in encrypted cold storage.

**Question:** Did encryption solve minimization?

**Hint:** No. Surplus data is still stored; fix projections, handle spawned copies, and address credential risks per incident workflows.

### Scenario C — Object storage reports upload success

HTTP 200 returned yet detail lines are missing; job deletes operational data immediately.

**Question:** What must be verified?

**Hint:** Manifest completeness, record counts/relations, schemas, checksums, catalog retrieval/commit; never purge after a bare upload response.

### Scenario D — Hold and retention expiry

An object reached deletion due date yet carries an approved hold; the disposition job deletes it anyway.

**Question:** Which step failed?

**Hint:** Current hold check/authorization, concurrency controls, and policy exceptions. Expired differs from Disposed; holds do not grant reads automatically.

### Scenario E — Searching archive by phone number

Support wants to index all raw phones in the catalog for fast lookup, even though they only need case vouchers.

**Question:** Is there a safer option?

**Hint:** Opaque references/controlled lookups, scope-checked search, reduced raw indexes, and purpose-based permissions; avoid building a new contact warehouse.

### Scenario F — Lost keys

Objects and manifests remain intact yet the KMS key was deleted by a mistaken rotation script.

**Question:** Does the archive still meet availability?

**Hint:** Uncertain. Test key recovery, approved rotation/escrow methods, and restores, not just byte checksums.

### Scenario G — Uncleaned rehydration

A reviewer pulls a Restricted record from cold storage into a temp analytics bucket. Months later it still sits in hot tier.

**Question:** Is that a compliant archive lifecycle?

**Hint:** Temporary retrieval spawns a copy needing owner, TTL, permissions, cleanup, and tracking.

### Scenario H — Object deleted yet search index remains

Deletion service deleted the current object, yet previous versions and OCR text remain searchable.

**Question:** May we report DISPOSED?

**Hint:** No; inspect versioning and derived copies, record partial status, and handle per policy.

### Scenario I — Copying archive to AI model

An analyst may view order summaries, yet a retrieval tool feeds full archived customer JSON to an external AI to draft reports.

**Question:** Which boundaries were crossed?

**Hint:** Field-level/purpose/recipient policies; data entered the model before output masking. Require minimal projection, ACLs, and provider reviews.

### Scenario J — Storage is cheap so keep forever

Platform argues cold storage is so cheap that old data never needs deletion.

**Question:** What is missing?

**Hint:** Purpose/retention obligations, data minimization, copy lifecycles, security costs, and deletion governance.

### Scenario K — Restoring from an old snapshot

Backup holds customers deleted at source and ACLs of departed employees. Post-restore, BI indexes everything.

**Question:** What steps are needed before opening access?

**Hint:** Reconcile deletions/tombstones, current labels, IAM/ABAC, retention/holds, field scopes, and search indexes.

### Scenario L — Archiving files labeled Unknown

An unclassified PDF attachment is auto-moved into a shared Internal store after ticket closure.

**Question:** Which condition was violated?

**Hint:** Unknown does not default to Internal/Public; needs review/conditional holding per policy and narrow access.

### Scenario M — Metadata identifying specific subjects

Archive catalog holds no payloads, yet object keys use customer emails/phones.

**Question:** Is there exposure?

**Hint:** Possibly. Object metadata/indexes/logs are widely read, requiring opaque IDs and catalog access controls.

### Scenario N — Format conversion loses precision

A decimal monetary amount at source serializes as float, causing reconciliation drift while checksums match the new file.

**Question:** Why are checksums insufficient?

**Hint:** Byte integrity does not prove data accuracy; source comparisons/schema/precision checks and versioning are needed.

## 44. Checklist for building and operating Archive data

### 44.1. Purpose and scope

- [ ] Asset inventory, owner, steward, custodian, and business purpose exist.
- [ ] Distinguishes archive, backup, snapshot, retention, and legal holds.
- [ ] Record families and fields to keep defined by purpose.
- [ ] Classifications/C/I/A, compartments, and obligation tags applied appropriately.
- [ ] Retention rules/triggers approved; durations never invented from labels.
- [ ] Handling defined for Unknown, disputes, corrections, and pending deletions.
- [ ] No SELECT * or raw entity serialization unnecessarily.
- [ ] Support notes, logs, contacts, and secrets separated by lifecycle.

### 44.2. Archive workflow

- [ ] Eligibility checks current business state and policies.
- [ ] Archive jobs have workload identities and tenant/asset scopes.
- [ ] Idempotency keys, retry/reconciliation, and batch controls present.
- [ ] Approved projections defined by field/version.
- [ ] Staging has permissions, TTL, and cleanup.
- [ ] Payloads + manifests carry schema/version, checksums, and provenance.
- [ ] Content, business completeness, and manifests verified before commit.
- [ ] Catalog accurately reflects object/verified states.
- [ ] Operational copies purged only after verified commits and current permissions.
- [ ] Orphan objects, duplicate versions, and source purge backlogs monitored.

### 44.3. Storage and permissions

- [ ] Tiers chosen per retrieval targets, cost, and availability.
- [ ] Buckets/objects private by default; no raw PII in object keys.
- [ ] Key management enforces role separation, rotation, and recovery tests.
- [ ] WORM/immutability used only when compatible with retention/deletion reviews.
- [ ] Legal holds applied with scope, authority, review/release.
- [ ] Catalogs/search indexes enforce ABAC and minimized metadata.
- [ ] Retrievals check principal, purpose, label, tenant/case, and action.
- [ ] Bulk exports and break-glass require separate permissions/approvals.
- [ ] No long-lived bearer URLs or default raw copies into external tools.

### 44.4. Lifecycle, deletion, and restore

- [ ] Expiration clocks have clear triggers/timezones/versions.
- [ ] Disposition checks current holds, copy registries, and obligations.
- [ ] Object versions, replicas, indexes, caches, and working copies handled.
- [ ] Disposition evidence minimal, avoiding keeping expired raw data.
- [ ] Restored/replayed archives checked against current deletions/tombstones.
- [ ] Current classifications, IAM/ABAC, and output field profiles reapplied.
- [ ] Search indexes and derivatives support delete propagation.
- [ ] Backups/immutable versions handled per policy and real constraints.
- [ ] Retention/deletion and data subject requests have owners and audits.
- [ ] Temporary rehydrations have TTLs and cleanup validation.

### 44.5. QA and operations

- [ ] Synthetic tests exist for archiving, retrieval, holds, and deletion.
- [ ] Tests cover checksums/schemas/business completeness and parser compatibility.
- [ ] Tests cover key rotation/unavailability and restore success/latency.
- [ ] Tests cover cross-tenant, label/compartment, and no-purpose denials.
- [ ] Tests cover concurrent jobs, staging crashes, orphan cleanup, and retries.
- [ ] Tests verify no raw contacts/secrets in logs, metadata, or exports.
- [ ] Metrics track integrity, backlogs, expired-not-disposed, and copy coverage.
- [ ] Runbooks exist for unreadable objects, improper retention, or access leaks.
- [ ] Cost reviews exist without letting cost override retention/deletion duties.
- [ ] Readback, operational evidence, and reviews triggered when policies/schemas/vendors change.
- [ ] STEP 4 technical documentation clearly distinguished from expert QA and production rollout.

---

**Key takeaways:** **Archive data** is not stuffing old data into cheap or immutable storage forever. It is a **purposeful, lifecycle-governed process**: identifying records needing retention, selecting exact fields, verifying eligibility, writing/verifying payloads and manifests, applying classification/ABAC, governing keys, retention, and holds, permitting scoped retrieval, and disposing with evidence. **Archive differs from backup, storage tier differs from retention, expired differs from disposed, deleting current objects differs from deleting all copies.** Trustworthy archives preserve **provenance, schemas, checksums, and usable recovery**, while ensuring restores/replays never resurrect deleted records or reopen stale permissions. **Minimization, retention, deletion, log protection, test data, and downstream copies** must accompany archiving from start to finish.
