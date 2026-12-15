# Review lifecycle: Reviewing the data lifecycle from collection to verified deletion

> **Chapter:** Data lifecycle  
> **Topic:** Review lifecycle  
> **Scope:** The SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION module guides data classification and minimization policies across inventory, sensitivity labeling, purpose definition, sharing limits, masking, retention, deletion, and protection of logs, copies, and test data. This lesson focuses on **how to organize a lifecycle review with evidence, accountable owners, and executable decisions**, rather than merely drawing a data state diagram.

## Learning objectives

After completing this lesson, learners can:

1. Explain that a **lifecycle review** is a periodic or event-driven inspection to confirm that data **is still necessary, used for the right purpose, and protected and retained within the proper scope**, and then adjust or terminate processing when conditions change.
2. Distinguish **lifecycle review** from **classification assessment, access control review, retention review, inaccurate data handling, data deletion, auditing, and software review**; know how to coordinate them in a single review record.
3. Establish review scope by **dataset, field, record group, tenant, purpose, recipient, workflow, version, source system, and derived copies**.
4. Inventory the stages **collect → validate/classify → use/process → share → store/retain → archive/restrict → delete/dispose → restore/reconcile**, without overlooking exports, logs, backups, OCR, AI, analytics, tests, and recipients.
5. Build **review cadence and triggers**, assign owner/reviewer/approver permissions, and manage conflicts, exceptions, and action items with verifiable closure conditions.
6. Distinguish **retaining data on a verified basis** from **permission to continue using or sharing it**; handle retention exceptions, preservation holds, early disposal, and processing restrictions without mixing states.
7. Define a **decision matrix, evidence ledger, policy-as-code, JSON contracts, SQL, and Java/Spring Boot at the architectural level** for a repeatable, safe review workflow.
8. Write test suites, KPIs, and realistic scenarios to evaluate **whether raw data, redundant copies, stale access, overdue data, and post-restore risks are actually reduced**.

## 1. What is a lifecycle review?

A **lifecycle review** (data lifecycle review) is a structured evaluation process to answer:

- Where does this data **currently exist, in what form, and who is accountable for it**?
- Is the original purpose **still valid**, and are there any new secondary purposes that have been reviewed?
- Are individual **fields, records, and derived copies** still needed at the current level of granularity?
- Do the classification labels and sensitivity levels **accurately reflect the actual content**?
- Who currently holds **permission to view raw data, modify, download, export, or share**, and do they still need those permissions?
- To which **recipients and systems** has the data been shared, and are they still authorized to use it?
- Have **retention, hold, archive, and deletion** been defined for every copy?
- Are controls enforced at the **API, database, object storage, event, log, backup, and test** layers, or only documented on paper?
- After changes, is there evidence showing **within what scope the action has completed**, and what remains unknown?

The outcome of a review is not merely an **APPROVED** label. It is a **decision with an accountable owner, conditions, scope, actions, and evidence**. A decision may be to continue processing within a narrow scope, reduce granularity, rectify errors, restrict access, adjust retention, stop sharing, delete, or escalate to a specialized review.

### 1.1. Short example

A delivery service stores **recipientPhone, deliveryAddress, and driverNote** in its transactional database. Once a delivery trip is completed:

1. The address may no longer be needed by the courier for the completed assignment.
2. Delivery proof documents may still need to be retained under an approved retention policy.
3. Analytics may only need **trip counts by region**, without the raw street address.
4. Events, caches, logs, proof photos, and OCR outputs may hold copies.
5. Whether the **courier can still log in with an old token** to view raw data must be checked.
6. A valid review may propose **revoking courier access**, removing the field from events, aggregating analytics data, keeping proof documents in a restricted store, and purging caches per policy.

**You cannot conclude that the “lifecycle is complete” simply because column shipment_state = COMPLETED.**

## 2. Lifecycle review vs. data lifecycle state management

A record having status **ACTIVE, ARCHIVED, EXPIRED, or DELETED** describes part of its lifecycle state. A review is the activity of **verifying whether the actual state, permissions, and copies align with current policy and purpose**.

| Aspect | Lifecycle state | Lifecycle review |
| --- | --- | --- |
| Question | Which stage is the record currently in? | Should it be in that stage, and are all usage paths valid? |
| Inputs | Workflow state, timestamps | Inventory, purpose, labels, permissions, retention, copies, evidence |
| Actor | Service/job updating state | Owner, reviewer, approver, and related systems |
| Frequency | When transactions occur | Scheduled, event-triggered, incident-driven, or on major changes |
| Output | State transition update | Decision, actions, owner, due date, evidence |
| Risk if missing | Incorrect state | Excess data, stale grants, uncontrolled copies |
| Evidence | State row/event | Per-copy/PEP trace and closure conditions |

A lifecycle review program can **propose and track state transitions**, while execution still belongs to authorized services and procedures.

## 3. Scope is not just the primary database

Data can change format and storage location many times:

~~~mermaid
flowchart LR
    A[Collect / Import] --> B[Validate + Classify]
    B --> C[Use / Process]
    C --> D[Share / Export]
    C --> E[Store / Retain]
    D --> E
    E --> F[Archive / Restrict]
    F --> G[Dispose / Delete]
    E --> H[Backup / Snapshot]
    H --> I[Restore]
    I --> B
    C --> J[Logs / Metrics / Events]
    J --> E
    C --> K[OCR / Search / Analytics / AI]
    K --> E
    L[Lifecycle Review + Evidence] --> A
    L --> C
    L --> D
    L --> E
    L --> F
    L --> G
    L --> I
~~~

These branches are not a mandatory linear sequence for every asset. A file may be stored immediately before classification; an event may create a copy before source data is archived. A review must reflect **actual lineage**, not build an idealized process while ignoring existing paths.

### 3.1. Layers of a review scope

- **Business scope:** purpose, workflow, recipients, assignments.
- **Data scope:** dataset, record/field, category, label, version, derived data.
- **Technical scope:** application, DB, object store, message broker, warehouse, backups, devices.
- **Access scope:** user, role, service identity, partner, delegated grant, raw/aggregate export.
- **Time scope:** collection source, task completion time, retention, hold, review due.
- **Evidence scope:** which operations have been verified and where inspection evidence resides.

## 4. Keep review scope narrow enough to make decisions

A plan like **“review all customer data”** is usually too broad. Instead, define review units by **data product, field family, purpose, and recipient**.

| Unit | When to choose | Risk if choosing only one level |
| --- | --- | --- |
| Dataset/table | Reviewing source-wide ownership/schema/copies | Missing fields with different purposes |
| Field/category | Phone, address, identity, health note | Missing row/case-level permission differences |
| Record cohort | Completed orders or inactive profiles | May mix records with different retention bases |
| Tenant/purpose | Specific partner or business domain | One tenant may have multiple purposes |
| Consumer/recipient | Notification, Analytics, external partner | Misses internal copies created before consumer |
| Data flow/channel | Email, export, CDC, BI, AI prompt | Does not show full source retention duration |
| Storage copy | Backup, OCR index, log archive | Does not inherently indicate business purpose/meaning |

**The review unit and the execution unit can differ**: review by completed order cohort, but delete per object/version, revoke per assignment, and purge backups according to snapshot lifecycle.

### 4.1. Identification and lineage should not rely on exact column names

A **phone** field can appear as `recipientContact`, `mobile`, `payload.phone`, OCR text, or a JSON note. Inventory needs **canonical assetRef/fieldRef, parent/sourceRef, copyRef, and owner**. Never claim completeness based solely on matching an exact column-name string.

## 5. Minimum inventory before starting a review

A review needs to know where data resides and why:

| Attribute | Example | Meaning |
| --- | --- | --- |
| assetRef, dataOwnerRef | ORDER_CONTACT_DEMO, OWNER-DEMO | Establishes accountability and links multiple steps |
| tenantRef, dataSubjectGroupRef | TENANT-DEMO, ACTIVE_DELIVERY | Separates organizational/subject scope |
| sourceSystemRef, storageRefs | order-db, export-store | Locates source data and copies |
| fieldRefs/categories | recipientPhone, personal.contact | Necessity and classification |
| sensitivityLabel + provenance | Confidential, approved_by_owner | Protects according to a substantiated label |
| purposeRefs + lawful/business context | active_delivery, support_case | Determines what use/sharing remains valid |
| collectors/inputs | checkout form, partner API | Reviews over-collection |
| consumers/recipients | courier, notification, analytics | Reviews data leaving boundaries |
| allowedActions | read_masked, read_raw, export, share | Avoids confusing read access with download permission |
| retentionPolicyRef | approved_contact_lifecycle | Calculates retention window by rule |
| hold/exception refs | HOLD-DEMO-021 | Prevents improper deletion |
| derivedCopies | logs, OCR, thumbnails, embeddings | Ensures no derived data is missed |
| lastReviewAt, reviewDue | Review ledger | Tracks cadence and latest outcome |
| classificationUncertainty | review_required | Never defaults unlabeled data to Public |

### 5.1. Do not copy all data just to inventory it

Inventory should store **metadata, references, and lineage**. Running a job that pulls full raw customer records into an inventory table creates another sensitive copy, contradicting the minimization goal of the review.

### 5.2. Source data changing during review

If continuous data ingestion exists, the review must record a **snapshot/version/watermark** of the evaluated state. Avoid making decisions over an ambiguous “up to now” table and assuming all newly arriving records are automatically approved.

## 6. Purpose review

Data may be collected for purpose A and later used for B and C. A review must verify each purpose:

1. **Is the purpose specifically described** and does it have an owner?
2. Is it still necessary at the current stage?
3. Which fields are **necessary / optional / conditional / derived / do_not_collect**?
4. Are the recipients and level of detail appropriate for the purpose?
5. Are there any unapproved secondary purposes or data products?
6. When the purpose ends, **which permissions or processing activities does the system stop**?
7. If proof records must be kept for another purpose, are usage permissions separated?

For example, the purpose **active_delivery** may end upon verified trip completion, whereas **approved_reconciliation** may still require other proof fields. Do not use a single **data_active=true** flag to unlock every purpose.

### 6.1. Purpose is not self-authenticated from client input

An API request may claim **purpose=security_review**, but policy must verify that the actor holds a **real case/task/approval**; never grant raw access merely because a string matches a name.

### 6.2. When the purpose is no longer clear

If the data owner cannot verify a purpose, an appropriate decision may be **RESTRICT_USE + REVIEW**, reducing recipients and blocking new collection while checking retention obligations before deletion. Neither continue using indefinitely nor delete blindly by default.

## 7. Reviewing each field and level of granularity

| Field | Illustrative purpose | Suitable review decision | Required evidence |
| --- | --- | --- | --- |
| recipientPhone | Active delivery | Retain time-bounded, use relay/masking if sufficient | Assignment and API output |
| deliveryAddress | Locate drop-off point | Restrict raw once task finishes | State + PEP deny |
| dateOfBirth | Age threshold check | Return ageEligible instead of raw DOB when sufficient | Contract/field matrix |
| identityImage | Document verification | Raw in narrow vault, status only for consumers | OCR/file/copy inventory |
| freeTextNote | Exception support handling | Limit collection, review sensitivity, extract essentials | Form and log tests |
| eventPayload | Status notification | Remove phone/address from events | Schema and consumer evidence |
| telemetryBody | Error observability | Omit raw request/response | Logger/APM configuration |
| BI dataset | Regional reporting | Aggregate, do not retain raw address | SQL/query/output |
| testFixture | Software testing | Synthetic data, no production copy | Environment/key inventory |

An encrypted field still needs review on **whether it truly needs to be collected, stored, or shared**. Encryption does not legitimize over-collection.

### 7.1. Reviewing “optional” vs. “used in practice”

An optional UI field can still be sent silently via SDK/telemetry. A required column in a DB schema may be a **legacy artifact no longer needed by the business**. Reviews should examine **runtime collection, validations, and downstream contracts**, not just form labels.

## 8. Reviewing classification and label confidence

Classification can change when:

- a scanner detects PII content inside free text;
- a user uploads a new image/scan;
- datasets are combined, increasing re-identification risk;
- an initial label was misassigned;
- derived data such as OCR text or embeddings is generated;
- an asset moves across tenants or recipients;
- policy/taxonomy changes version.

### 8.1. Handling missing/conflicting labels

Never default **unclassified = public**. A single record may simultaneously carry different **category, sensitivity, purpose, retention, and jurisdiction/owner** attributes and should not be collapsed into a single “highest sensitivity” string for every decision.

The review should record:

- who or which engine determined the label;
- detector source and confidence level;
- conflicts with owner, schema, or lineage;
- interim safeguards while classification remains uncertain;
- approver and new version;
- which PEPs, caches, and data products must be updated.

### 8.2. Updating a label does not update every copy

Updating a label in the catalog does not automatically re-label PDFs, CSVs, object storage metadata, event backlogs, or data warehouses. **Copy propagation targets** must be listed and permissions rechecked before marking the review as applied.

## 9. Reviewing access across all stages

An **access review** is part of a lifecycle review, evaluated by actor/action/resource/purpose:

| Permission | Review question |
| --- | --- |
| read_summary | Does the actor still need to know the record exists and its status? |
| read_masked | Are the remaining visible characters truly needed? |
| read_raw | Is there a current task, valid label, and narrow scope? |
| export_detail | Is downloading multiple records or full files necessary? |
| download_document | Are file version, case, and time limit still valid? |
| share_external | Are the new recipient and purpose approved? |
| admin/query | Is there a direct DB/BI path bypassing application policy? |
| decrypt/unwrap_key | Is the workload KMS scope overly broad? |
| backup_restore | Who can restore historical data and old grants? |
| update/delete | Who can modify data or retention/hold conditions? |

### 9.1. Evaluate effective permissions, not just displayed roles

An actor may derive permissions from **roles, groups, direct grants, delegations, ReBAC assignments, API keys, or old sessions/tokens**. Revoking one source does not mean other access paths are closed.

### 9.2. Time-bound access review

When a workflow ends, raw permissions may need immediate revocation even while the original record remains within its retention window. The review must specify whether **effectiveAt, invalidation, sessions/tokens/caches, async jobs, signed URLs, and direct query paths** are in scope.

### 9.3. Evidence custodians are not business users

A preservation hold or record preservation need does not automatically grant ongoing read/share permissions to operational roles. **Keep for retention** and **allow new access** are two separate decisions.

## 10. Reviewing sharing and onward recipients

Data can leave its source via APIs, email, webhooks, file exports, object links, SaaS tools, analytics, AI providers, or partners.

Answer for each flow:

- Who is the actual recipient, identity, and owner?
- Why does the recipient need **these exact fields, rows, precision, and file versions**?
- Does sharing exceed the approved purpose and permissions?
- Does the recipient onward-share to subrecipients?
- Is an already downloaded file different from a link that can still be accessed later?
- Can raw data be replaced by **status, masking, relay, token, or aggregate**?
- Is there evidence that sharing stopped when the purpose expired?
- How do you verify **ACK vs APPLIED vs VERIFIED** at the partner system?

### 10.1. Do not equate “notified” with “deleted”

A successful webhook or notification email to a recipient does not prove every file copy, backup, and recipient device has been deleted. The review must record the **verification level and unobservable gaps**, rather than closing the entire data lineage based on a single ACK.

## 11. Reviewing storage, cache, and data protection level

A storage review checks:

- Does **unnecessary plaintext** coexist with ciphertext in the DB or search index?
- Are there **denormalized/materialized views** holding raw data outside purpose?
- Do Redis/cache/session stores have TTLs, key scopes, and access policies?
- Do object ACLs, public links, versions, and replication match the label?
- Are secrets, DEKs/KEKs, tokens, or keyRefs logged or broadly shared?
- Do KMS/IAM keys follow least privilege?
- Is archived data assumed “unused” while still open to broad queries?
- How are WAL/snapshots/replication retaining data governed across their lifecycle?
- Are workstations, offline devices, and export folders inventoried?

### 11.1. Do not rely solely on storage encryption

TDE or object store encryption protects disks/snapshots but does not restrict legitimate DB queries or service accounts on its own. Reviews must combine **field/row authorization, KMS separation, and masking/recipient projection**.

## 12. Reviewing retention policies and clock start triggers

A retention review verifies **which policy applies to each asset/copy**, which event starts the retention clock, and when disposition can occur.

| Element | Question |
| --- | --- |
| retentionPolicyRef | Does the rule have a version and owner? |
| trigger event | Is it measured from collectedAt, closedAt, contractEnd, or another verified event? |
| data category | Do originals, logs, exports, OCR, and attachments have distinct rules? |
| scope | Whole record, or specific field/file/version/cohort? |
| hold/exception | Is there an authorized hold reason with proper scope and review due? |
| disposition | Delete, restrict, aggregate, archive, or retain? |
| actual status | Has the file actually been deleted, or was a job merely scheduled? |
| copies | Have backups, replicas, and providers been considered? |
| verification | How is it verified that expired data is no longer served? |

**Do not hardcode a single global day count** for all data types. Retention durations must follow approved policy, obligations, and purpose verified in organizational context.

### 12.1. Expiry does not always mean immediate deletion

A record reaching its baseline expiry may be subject to a **valid preservation hold**, or sit in a system disposition window. Distinguish **eligibility for deletion**, **scheduled**, **executed**, and **verified**, rather than reporting deletion success merely because a timestamp has passed.

## 13. Retention exceptions and preservation holds

A review may find data whose operational need has ended but that has a separate retention requirement. Different decision types exist:

- **Preservation hold:** temporarily retains evidence within a substantiated scope without automatically opening usage permissions.
- **Early disposal:** deletes earlier if purpose, obligations, and conditions allow, with approval.
- **Technical deviation:** cannot yet be deleted on schedule due to technical dependencies; requires tracking and compensating controls.
- **Restrict processing:** stops use/sharing for prior purposes while preserving required data.
- **Conflict review:** multiple policies/holds apply to the same asset, requiring an authorized decision maker to resolve.

### 13.1. What an exception must contain

~~~yaml
exceptionRef: RET-EXC-DEMO-021
assetScopeRef: ORDER-EVIDENCE-DEMO-041
exceptionType: PRESERVATION_HOLD
purposeRef: approved_dispute_review
requestedByRef: OWNER-DEMO
approvedByRef: REVIEWER-DEMO
effectiveFromRef: approved_event_time
reviewDueRef: next_authorized_review
releaseConditionRef: verified_dispute_closure
accessScopeRef: restricted_evidence_viewer
state: ACTIVE
~~~

**This is illustrative data, not an active real-world policy.** Authority, basis, asset/version scope, and overlapping holds must be verified. Do not use a single global `held=true` flag to retain an entire tenant indefinitely.

### 13.2. When releasing a hold

Ending a hold **does not automatically authorize immediate deletion**; baseline retention, other holds, data subject/case states, and copy impacts must be recalculated. A new disposition decision is required if eligible.

## 14. Deletion, use restriction, and crypto-erasure

**Deletion** may span multiple stores and data forms. Reviews must ask **what was deleted, where, and with what evidence**.

| Action | Effect | Limitation |
| --- | --- | --- |
| Hard delete row | Removes row from active store | Replicas, logs, backups, exports may remain |
| Soft delete flag | Blocks some reads/uses | Data still exists; direct SQL readers may bypass |
| Revoke permission | Stops actor/action access | Does not delete original record or downloaded files |
| Remove from index | Prevents search queries | Source records and other caches may remain |
| Evaluated aggregate/anonymize | Reduces granularity/linkability by method | A single transformation does not guarantee anonymization |
| Crypto-erasure | Removes decryption capability if key is properly handled | Remaining key/plaintext copies, backups, or recipients |
| Retire artifact | Stops generating or serving file versions | Old objects may still persist per lifecycle |

### 14.1. A “delete” action has multiple milestones

~~~text
ELIGIBLE
 -> REVIEWED_FOR_DISPOSITION
 -> APPROVED
 -> SCHEDULED
 -> EXECUTING
 -> EXECUTED_AT_TARGET
 -> VERIFIED_AT_TARGET
 -> RECONCILED_WITH_COPIES
~~~

If one target fails, the aggregate status should be **PARTIAL/PENDING**, never VERIFIED. Never alter review records to hide failures.

### 14.2. Conditional crypto-shredding

Destroying a key only reduces readability within scope if **all necessary key copies and related plaintext are controlled**. If a DEK is shared across multiple records, destroying it could destroy records still under retention obligations. Reviews must distinguish **revoke decrypt permission** from **destroy key material**.

## 15. Derived copies: Events, logs, analytics, OCR, and AI

A common mistake is reviewing only the primary database while data has already propagated to:

~~~text
Source record
  -> API response / browser cache
  -> Event / CDC / DLQ
  -> Search index / vector index
  -> Analytics warehouse / notebook
  -> CSV / XLSX / PDF export
  -> OCR text / thumbnail / embedding
  -> Observability logs / traces / crash dumps
  -> Email / webhook / external provider
  -> Backup / snapshot / staging fixture
~~~

### 15.1. Event/CDC

Removing a field from an API response does not mean it was removed from the event schema. Consumers may retain raw payloads in brokers, retry topics, DLQs, or warehouses. Reviews require **schema version, topic retention, consumer list, replay behavior, and derived copy deletion**.

### 15.2. Log/APM

A service may mask phone numbers in the UI while logging the full request body before serialization. Reviews inspect logging interceptors, debug traces, SQL parameters, audit records, crash dumps, and provider telemetry. If data is unnecessary for diagnostics, **stop logging it at the source** rather than deleting lines post-incident.

### 15.3. OCR/document

Images/PDFs can generate **OCR text, text layers, annotations, metadata, thumbnails, and search snippets**. Deleting the original image while leaving OCR content fails the intended outcome. Reviews need **per-derivative-asset lineage**.

### 15.4. AI/RAG/embedding

Prompts, retrieval chunks, tool outputs, embeddings, provider logs, and model-generated files can all contain or allow inference of personal data. A lifecycle review must check **AI purpose/recipient, provider data retention, vector store protection, and mechanisms to delete/rectify derived artifacts**. Never feed full raw customer records into prompts merely to run lifecycle checks.

## 16. Backups and restores are part of lifecycle review

Backups can contain data already deleted from the active DB or old revoked grants. Therefore check:

- What retention/expiry applies to each snapshot/object version?
- Are backup decryption keys and key versions still permitted to be retained?
- Upon restore, does the app restore old **grants, labels, policy versions, or inaccurate data**?
- Is there a deletion/revocation/correction ledger to re-apply before opening traffic?
- Is there evidence of restore rehearsals?
- How are immutable backups handled when per-record deletion is not immediately possible?
- Is there a review due date for technical exceptions and compensating controls?

### 16.1. Restore reconciliation

~~~text
Restore database snapshot
 -> Load trusted current policy and decision ledgers
 -> Reapply revocations, corrections, deletion manifests
 -> Recompute labels and retention eligibility
 -> Rebuild caches/search indexes with allowed fields
 -> Reconcile key access and outstanding holds
 -> Verify sensitive APIs and export paths
 -> Open serving only after policy checks pass
~~~

Do not assume **encrypted backup** means retention governance is unnecessary. Also do not destroy keys needed to recover verified evidence.

## 17. Test data and non-production environments

Production snapshots, CI artifacts, and error logs can become long-lived copies outside inventory. Reviews must include:

- Fixture data sources and evidence of synthetic generation.
- Test tenant/subject refs distinct from production.
- No production keys/KMS grants used in staging.
- Developer and test environment vendor permissions.
- Artifacts stored in CI logs, screenshots, crash dumps, and issue trackers.
- TTLs and cleanup for ephemeral environments.
- Images/PDFs/OCR and free-text data used in tests.
- Procedures when real data is needed under an approved exception.

### 17.1. A “test” label is not enough

A CSV named `test-data.csv` can still contain real customer data. Reviews require **provenance, usage authorization, properly evaluated masking/anonymization, and copy cleanup conditions**, not just filename checks.

## 18. Scheduled reviews and event-driven reviews

A review schedule helps, but many risky changes cannot wait for the periodic cycle.

| Trigger | Example | Review scope |
| --- | --- | --- |
| Scheduled cadence | Risk-based data product review | Purpose, owner, labels, copies, grants |
| New field/schema | Adding recipientNote or free text | Collection necessity, label, event/log |
| New consumer/provider | New analytics or AI provider | Recipient/purpose/data minimization |
| New export/report | Creating CSV or bulk API | Row/field access, retention, and egress |
| Classification upgrade | OCR detects sensitive documents | Labels, permissions, copied artifacts |
| Incident/DLP alert | File sent to wrong recipient | Exposure scope, copies, access |
| Role/org change | Another team takes over case handling | Owner, grants, JIT, delegation |
| Case/workflow closure | Delivery, contract, or project ends | Raw access, retention trigger |
| Retention expiry | Records eligible for disposition | Holds, copies, purge status |
| Hold created/released | Substantiated investigation/dispute | Recompute eligibility, access restriction |
| Data quality correction | Information linked to wrong subject | Downstream correction/retraction |
| Restore/migration | DB move, reindex, rebuild | Stale rights/data and lineage |
| KMS/key event | Rotation/compromise | Encrypted copies, key scope |
| Vendor exit | Termination of data processing contract | Return/deletion verification |
| System decommission | Retiring legacy service | Archive, dependencies, backups, credentials |

### 18.1. Risk-based cadence instead of a fixed interval

A system holding Restricted documents with many recipients may require more frequent reviews than a low-data technical table. However, **certain events must trigger immediately** upon significant change. Do not hardcode fixed day/week counts as universal legal rules.

### 18.2. Avoid generating duplicate reviews in bulk

Multiple triggers can hit the same asset simultaneously. Design **deduplication/correlation by asset, policy version, changeRef, and review scope** to avoid analysts processing 20 identical tickets, while never merging decisions for distinct recipients or versions.

## 19. Establishing RACI and approval authority

| Role | Responsibility |
| --- | --- |
| Data owner | Confirms purpose, necessity, labels, permitted sharing scope |
| Business process owner | Confirms workflows and task completion conditions |
| Security/privacy reviewer | Evaluates risk, sensitivity level, data minimization |
| Retention/legal specialist | Verifies applicable retention/hold/notification basis |
| System/API owner | Implements schema, auth, endpoint, and masking changes |
| Storage/backup owner | Handles copies, versions, restores, and evidence |
| IAM/KMS owner | Manages grants, service identities, decrypt rights |
| Data engineering/BI owner | Manages warehouse, analytics, CDC, and exports |
| Partner/vendor owner | Manages recipient scope, onward sharing, processing confirmations |
| Independent QA/reviewer | Verifies outcomes and negative tests |
| Review coordinator | Coordinates deadlines, dependencies, state, and risk register |

### 19.1. Do not self-approve sensitive changes

An actor assigned to execute a purge or privilege expansion should not **self-approve their own request** when policy requires separation of duties. Irreversible actions such as destroying keys or deleting potentially held records require separate authority and preconditions.

### 19.2. Missing ownership is a finding

If no one claims ownership of a data product or copy store, assign **OWNER_MISSING/ESCALATE** along with appropriate usage restrictions. Never silently assign the script runner as owner and treat governance as satisfied.

## 20. A step-by-step review workflow

A lifecycle review typically progresses through:

1. **Initiate:** trigger, scope, owner, priority, and risk.
2. **Freeze context:** snapshot refs, policy version, inventory/lineage watermark.
3. **Discover:** datasets, fields, sources, copies, recipient flows.
4. **Assess:** purpose/necessity, classification, accuracy, access, retention/holds.
5. **Decide:** KEEP / MINIMIZE / RESTRICT / RECTIFY / ARCHIVE / DISPOSE / ESCALATE with concrete conditions.
6. **Approve:** authorized approver signs off on actions, priority, and limits.
7. **Plan execution:** split tasks across DB/API/warehouse/log/backup/provider.
8. **Execute:** change/cleanup/revoke/migrate/notify per system.
9. **Verify:** test live read paths, copies, and enforced policy, not just ticket status.
10. **Close/review next:** evidence, unresolved items/exceptions, next review trigger.

~~~mermaid
flowchart TD
    A[Trigger / scheduled review] --> B[Scope + snapshot + owner]
    B --> C[Inventory + purpose + lineage]
    C --> D[Classification, access, sharing, retention]
    D --> E{Conflicts or missing evidence?}
    E -->|Yes| F[Restrict / owner escalation / evidence review]
    F --> D
    E -->|No| G[Scoped decision + approval]
    G --> H[Per-target action plan]
    H --> I[Execute API, DB, storage, consumers]
    I --> J[Reconcile copies + test permissions]
    J --> K{All targets verified?}
    K -->|No| L[PARTIAL / RETRY / EXCEPTION]
    L --> I
    K -->|Yes| M[CLOSE VERIFIED + next review trigger]
~~~

## 21. Review state is not deletion state

Suggested state machine:

~~~text
CREATED
 -> CONTEXT_VALIDATED
 -> INVENTORY_IN_PROGRESS
 -> READY_FOR_DECISION
 -> DECISION_PENDING_APPROVAL
 -> APPROVED_ACTION_PLAN
 -> EXECUTING
 -> VERIFYING
 -> VERIFIED_CLOSED

Branches:
  NEEDS_OWNER
  NEEDS_POLICY_REVIEW
  NEEDS_EVIDENCE
  CONFLICTED
  PARTIAL_EXECUTION
  BLOCKED_BY_HOLD
  DEFERRED_WITH_APPROVED_EXCEPTION
  REOPENED_ON_NEW_CHANGE
~~~

**VERIFIED_CLOSED** applies only to the verified scope. A review with multiple targets can **close one target** without closing the overall review if external recipients or backups remain PENDING.

### 21.1. Four separate timestamps

| Timestamp | Meaning |
| --- | --- |
| triggeredAt | Event occurred or review became due |
| decidedAt | Decision recorded with version |
| executedAt per target | Action ran at a specific target |
| verifiedAt per target | Evidence proves outcome at target |

Do not treat `triggeredAt` as the time data was deleted; do not treat a provider ACK as `verifiedAt` for all downloaded copies.

## 22. Decision matrix: What actions should a review produce?

| Conclusion | When | Action / verification |
| --- | --- | --- |
| **KEEP_WITH_SCOPE** | Purpose remains valid and access is right-sized | Record next review condition; do not retain broader raw access |
| **MINIMIZE_COLLECTION** | Field unnecessary or overly granular | Change form/API/SDK; verify not collected |
| **MINIMIZE_OUTPUT** | Consumer only needs derived status | DTO/event projection, test raw absent |
| **RECLASSIFY** | Label wrong or missing | Owner approves, update catalog + PEP |
| **RESTRICT_ACCESS** | Actor/recipient task ended | Revoke grants, tokens/caches, test DENY |
| **RECTIFY** | Data inaccurate or linked to wrong subject | Fix source, propagate correction |
| **STOP_SHARING** | Recipient/purpose no longer valid | Block new egress, handle already-shared copies separately |
| **ARCHIVE_AND_RESTRICT** | Retention obligation remains but daily use unnecessary | Vault/narrow ACL, with restore plan |
| **DISPOSE** | Need ended and conditions met | Delete/purge across copies, verify |
| **PRESERVE_WITH_HOLD** | Verified hold exists | Restrict access, track review due/release |
| **ESCALATE/DEFER** | Missing owner, conflict, or unexecutable | Interim safeguards and owned deadline |
| **NEW_APPROVAL_REQUIRED** | New purpose/recipient | Do not automatically reuse old approval |

### 22.1. One dataset may require multiple decisions

For example, **the same order**: keep proof documents in archive per retention, revoke courier access, purge cached phone numbers, retain status for Support, and switch the data warehouse to aggregates. Therefore, **a single global reviewStatus field** cannot capture every decision.

## 23. Action plans with targets, owners, and closure criteria

A review decision must translate into **independent action items**, for example:

| ActionRef | Target | Action | Owner | Verified by |
| --- | --- | --- | --- | --- |
| ACT-01 | delivery-api | Block read_raw once assignment ends | API owner | Negative API tests |
| ACT-02 | event topic | Remove contact from new events | Producer owner | Schema + consumer test |
| ACT-03 | cache | Clear expired contact cache | Platform owner | Cache inspect/test |
| ACT-04 | BI | Switch to regional aggregate | BI owner | Query contract |
| ACT-05 | export store | Delete expired unheld files | Storage owner | Object/version inventory |
| ACT-06 | evidence vault | Retain held documents within scope | Records owner | Hold + ACL audit |
| ACT-07 | partner | Stop new shares, request confirmation for existing copies | Partner owner | ACK/APPLIED evidence |
| ACT-08 | restore | Prevent stale grants/purged records from returning | Backup owner | Restore rehearsal |

### 23.1. Execution success differs from verification success

A job returning exit code 0 may only prove the script ran; it does not guarantee **file versions disappeared across all regions** or that endpoints deny former users. **Target-specific verification** is required.

### 23.2. Decisions that cannot execute immediately

If immutable storage does not yet allow per-record deletion, record a **technical deviation**, owner, review deadline, access/key restriction measures, copy expiry, and evidence. Do not mark DISPOSED merely because an operation was scheduled.

## 24. Evidence ledger: Minimal and controlled proof

Store enough verification data without creating a new raw PII repository.

An illustrative record:

~~~json
{
  "reviewRef": "LIFECYCLE-REVIEW-DEMO-042",
  "reviewVersion": 3,
  "trigger": "SHIPMENT_VERIFIED_COMPLETE",
  "scopeRef": "SHIPMENT-COHORT-DEMO-014",
  "snapshotRef": "SNAPSHOT-DEMO-2026-11",
  "ownerRef": "DATA-OWNER-DEMO",
  "classificationRefs": ["CONFIDENTIAL_CONTACT"],
  "purposeRefs": ["active_delivery", "approved_reconciliation"],
  "decisionRefs": ["DEC-DEMO-1", "DEC-DEMO-2"],
  "policyRefs": ["retention-contact-v4", "access-delivery-v6"],
  "actionTargets": [
    {
      "targetRef": "delivery-api",
      "action": "RESTRICT_ACCESS",
      "state": "VERIFIED",
      "evidenceRef": "EVIDENCE-DEMO-101"
    },
    {
      "targetRef": "partner-copy",
      "action": "STOP_SHARING_AND_RECONCILE",
      "state": "PENDING_EXTERNAL_CONFIRMATION",
      "evidenceRef": "EVIDENCE-DEMO-102"
    }
  ],
  "state": "PARTIAL_EXECUTION",
  "nextReviewTriggerRef": "PARTNER_CONFIRMATION_OR_DEADLINE"
}
~~~

**This is an illustrative contract**, not a production library or turnkey product. It contains no raw phone numbers, addresses, files, API keys, DEKs, or full subject lists. **AssetRef and subject/tenant refs can still be personally linkable**, requiring dedicated retention, permissions, and purpose controls.

### 24.1. Evidence tiers

- **Metadata:** policy version, action type, target, count band, timestamp, result code.
- **Masked sample:** only when needed to verify classification/masking and authorized.
- **Scoped evidence link:** viewer authorized by case/field/time.
- **Raw proof in vault:** for substantiated reviews, with dedicated audit and retention.

Never paste raw snapshots into tickets, emails, chats, or general SIEMs “for verification convenience.”

### 24.2. Do not record conclusions broader than the check performed

One API call returning DENY for user A does not prove all actors were revoked. One query finding no row in the primary DB does not prove backups/providers deleted data. Evidence should record **method, target, scope, version, and limitations**.

## 25. Policy-as-code for scheduling reviews and requiring evidence

The following pseudo-YAML only describes policy semantics, not ready-made configuration for any specific engine:

~~~yaml
policy_id: data_lifecycle_review
version: 4
taxonomy_ref: approved_data_classification_v2

review_defaults:
  missing_owner: escalate_and_restrict_new_sensitive_sharing
  missing_purpose: require_necessity_review
  unknown_label: classify_before_raw_export
  expired_review: trigger_review
  action_without_authority: deny
  destructive_action_without_approved_scope: deny
  unverified_copy: record_pending_not_deleted
  raw_pii_in_review_log: forbidden

triggers:
  - scheduled_risk_based_review
  - field_or_schema_change
  - new_processor_or_external_recipient
  - classification_conflict
  - purpose_or_assignment_end
  - retention_eligibility_event
  - hold_created_or_released
  - incident_or_dlp_finding
  - restore_or_decommission

review_requirements:
  scope:
    - asset_and_field_refs
    - tenant_or_business_domain
    - purpose_and_recipient_refs
    - source_and_derived_copies
    - policy_versions
    - snapshot_or_watermark
  assessments:
    - collection_necessity
    - data_accuracy_and_classification
    - current_effective_access
    - onward_sharing
    - retention_and_exception
    - deletion_and_backup
  decisions:
    - KEEP_WITH_SCOPE
    - MINIMIZE_COLLECTION
    - MINIMIZE_OUTPUT
    - RESTRICT_ACCESS
    - RECTIFY
    - RECLASSIFY
    - ARCHIVE_AND_RESTRICT
    - DISPOSE
    - PRESERVE_WITH_HOLD
    - ESCALATE

verification:
  target_specific_evidence: true
  distinguish_executed_from_verified: true
  require_negative_access_tests_where_applicable: true
  require_restore_reconciliation: true
  require_external_status_tracking: true

governance:
  separation_of_duties_for_destructive_changes: true
  record_owner_approver_and_reason: true
  never_reactivate_stale_access_automatically: true
  audit_metadata_only: true
~~~

### 25.1. Policy-as-code must have enforcement points

Writing YAML does not delete fields or revoke tokens on its own. Each rule must map to **PAP/PDP/PEP, DB jobs, access services, object storage, event producers, backups, and provider workflows**. Reviews must verify what **is actually deployed**, rather than marking complete upon code merge.

## 26. Data contracts for the review workflow

A service can separate:

~~~text
lifecycle_review(
  review_ref, trigger_ref, scope_ref,
  snapshot_ref, policy_version,
  owner_ref, state, review_version,
  created_at, review_due_at, closed_at
)

lifecycle_review_assessments(
  assessment_ref, review_ref,
  dimension, finding_code, severity_band,
  evidence_ref, reviewer_ref
)

lifecycle_review_decisions(
  decision_ref, review_ref, asset_scope_ref,
  action_type, approval_ref, reason_code,
  decision_version, effective_at
)

lifecycle_review_targets(
  target_ref, decision_ref,
  system_ref, copy_ref, action_state,
  executed_at, verified_at, evidence_ref
)

lifecycle_review_audit(
  audit_ref, review_ref, actor_ref,
  transition, reason_code, recorded_at
)
~~~

Do not place raw customer columns or full document bytes into these governance tables.

### 26.1. Optimistic locking for decisions

~~~sql
-- Illustrative SQL. Source event, actor, tenant, and approval
-- authority must be verified in application/service policy.
UPDATE lifecycle_review
SET state = :approved_next_state,
    review_version = review_version + 1
WHERE review_ref = :trusted_review_ref
  AND review_version = :expected_version
  AND state = :expected_state;
~~~

If 0 rows are updated, the review may have changed, its state may be invalid, or `reviewRef` may not exist. Never report “approval succeeded” when the transaction changed nothing.

### 26.2. Conditional target closure

~~~sql
-- Pseudo SQL, does not replace actual verification at the target.
UPDATE lifecycle_review_targets
SET action_state = 'VERIFIED',
    verified_at = CURRENT_TIMESTAMP,
    evidence_ref = :trusted_evidence_ref
WHERE target_ref = :trusted_target_ref
  AND decision_ref = :trusted_decision_ref
  AND action_state = 'EXECUTED'
  AND :verification_checks_passed = TRUE;
~~~

The `verification_checks_passed` flag must be computed by an authoritative verification process; never accept a client-supplied `true` flag to mark VERIFIED.

## 27. Java/Spring Boot: Orchestration boundary

The Java snippet illustrates a **domain model**, not a complete Spring Boot application or standalone runnable code:

~~~java
import java.time.Instant;
import java.util.List;

public enum LifecycleDecisionType {
    KEEP_WITH_SCOPE,
    MINIMIZE_COLLECTION,
    MINIMIZE_OUTPUT,
    RECLASSIFY,
    RESTRICT_ACCESS,
    RECTIFY,
    ARCHIVE_AND_RESTRICT,
    DISPOSE,
    PRESERVE_WITH_HOLD,
    ESCALATE
}

public record LifecycleScope(
    String assetRef,
    String tenantRef,
    String purposeRef,
    String copyGraphVersion
) {}

public record LifecycleFinding(
    String dimension,
    String reasonCode,
    String evidenceRef
) {}

public record LifecycleDecision(
    String decisionRef,
    LifecycleDecisionType type,
    String policyRef,
    String approvedByRef
) {}

public record LifecycleReviewResult(
    String reviewRef,
    String snapshotRef,
    List<LifecycleFinding> findings,
    List<LifecycleDecision> proposedDecisions,
    Instant reviewedAt
) {}
~~~

### 27.1. Review service must separate proposal from execution

~~~java
// The interfaces below are design examples,
// without implementations.
public final class LifecycleReviewService {
    private final InventoryGateway inventory;
    private final LifecyclePolicyEvaluator policy;
    private final ReviewLedger ledger;

    public LifecycleReviewService(
            InventoryGateway inventory,
            LifecyclePolicyEvaluator policy,
            ReviewLedger ledger) {
        this.inventory = inventory;
        this.policy = policy;
        this.ledger = ledger;
    }

    public LifecycleReviewResult proposeReview(
            AuthenticatedReviewer reviewer,
            LifecycleScope scope) {

        // Do not trust client-asserted tenantRef/owner/approver.
        policy.requireReviewerAuthorized(reviewer, scope);

        var snapshot = inventory.loadTrustedSnapshot(scope);
        var findings = policy.evaluateCurrentContext(
                reviewer, snapshot);

        // Only propose decisions; do not delete data directly.
        var proposals = policy.proposeScopedActions(
                snapshot, findings);

        return ledger.recordProposals(
                reviewer, snapshot, findings, proposals);
    }
}
~~~

**InventoryGateway, LifecyclePolicyEvaluator, ReviewLedger, and AuthenticatedReviewer** are hypothetical interfaces/domain types. Production implementations require a dedicated approval service, authorization, transactional outbox, versioning, execution planning, KMS/storage connectors, and failure-case testing.

### 27.2. Do not give a review API permission to delete an entire tenant

A review service may propose DISPOSE, but actual deletion or key destruction should reside in an **execution service with a separate principal and authority**, narrow scope, and preconditions. Avoid a single service account that can both read all raw data and delete across every system.

## 28. Orchestration: From trigger to VERIFIED

~~~text
function reviewLifecycle(trigger, reviewerSession):
    reviewer = authenticateReviewer(reviewerSession)
    scope = resolveTrustedScope(trigger)
    requireReviewAuthorization(reviewer, scope)

    snapshot = inventory.captureVersionedMetadata(scope)
    graph = lineage.loadSourcesCopiesAndRecipients(snapshot)
    context = resolveApprovedPurposeLabelRetentionAndAccess(scope)

    if context.missingOwner or context.hasUnresolvedConflict:
        createReviewBlockerWithSafeRestrictions()
        return NEEDS_REVIEW

    findings = assessNecessityAndProtection(graph, context)
    plan = proposeActionsPerAssetAndCopy(findings)

    requireApprovalForEachSensitiveOrDestructiveAction(plan)
    writeVersionedDecisionAndOutbox(plan)

    for target in plan.targets:
        checkTargetPreconditionsAndCurrentPolicy(target)
        executeIdempotently(target)
        verification = verifyTargetUsingTrustedMethod(target)
        recordTargetStateAndEvidence(verification)

    if any(target is PENDING or FAILED or UNKNOWN):
        markReviewPartialAndScheduleEscalation()
        return PARTIAL_EXECUTION

    verifyCrossSystemDependenciesAndRestorePlan()
    closeOnlyReviewedScopeWithEvidence()
    return VERIFIED_CLOSED
~~~

### 28.1. A snapshot is not an indefinite lock

If policies, roles, or data change while a review runs, workers must verify **decision version/expected state** before acting, especially before deletion, broad revocation, or file release. Never apply an old approval to a new asset/version outside scope.

### 28.2. Event idempotency

Multiple identical triggers may fire in parallel. A mechanism can deduplicate by **triggerRef + scopeRef + snapshot/policy version**, but must not merge two actions targeting different recipients or copies simply because they belong to the same dataset. Retries must **never create unintended extra deletions or grants**.

## 29. When policies and systems disagree

Difficult scenarios:

| Conflict | Consequence | Appropriate behavior |
| --- | --- | --- |
| Catalog says Public, scanner finds contact | Possible raw exposure | Temporarily restrict use/export, review label |
| Retention expired but hold active | Deletion could destroy evidence | Do not delete held scope; review basis |
| API revoked but BI has direct SELECT | Effective permission remains | Inspect full access graph |
| DB deleted but event replay carries raw | Data resurfaces at consumer | Reconcile stream/consumers and deletion ledger |
| Key retired while backup needs restore | Cannot read records required to retain | Check key lifecycle, rollback/restore |
| Partner reports APPLIED without evidence | Processing not proven | Keep target status pending verification |
| Owner wants indefinite raw, unclear purpose | Excess data and risk | Escalate, restrict access, require basis |
| Product wants to add unclassified field | Schema drift | Do not emit to new recipients before review |
| Analytics wants fine granularity, privacy wants coarse | Competing requirements | Substantiate business necessity and minimize design |
| Backup snapshot contains old grants | Stale access after restore | Reapply revocations and test before serving |

### 29.1. Disagreements must be recorded, not hidden

A **CONFLICTED** review can be the truthful outcome at that moment. Never alter label/retention metadata just to pass validation or report COMPLETED. Record owner, explanation, interim safeguards, deadline, and resolution criteria.

## 30. Monitoring and metrics for the lifecycle review program

| Metric | Question | Limitation to note |
| --- | --- | --- |
| Review coverage | How many critical assets/flows have valid reviews? | Denominator must come from governed inventory |
| Reviews overdue by risk | Which scopes are overdue relative to policy? | Do not use one fixed deadline for all assets |
| Unknown owners | How many sources/copies lack an owner? | Reflects inventory coverage only |
| Purpose gaps | How many fields have missing/unverified purpose? | Does not automatically mean all are unlawful |
| Raw disclosures reduced | How many raw paths/fields were removed? | Measure on actual outputs, not just config |
| Stale entitlements | Grants remaining after assignment end? | Must evaluate effective permissions |
| Disposition eligible vs verified | How many targets are eligible vs executed/verified? | Do not conflate scheduled with deleted |
| Holds overdue for review | Holds lacking renewed review? | Valid holds may still remain necessary |
| Copy reconciliation | How many systems/recipients are confirmed? | ACK does not equal VERIFIED |
| Derived copy leakage | Remaining raw data in logs, OCR, exports? | Detectors have false negatives |
| False classification rates | Which labels failed review? | Depends on reference validation set |
| Data quality propagation | Do source corrections reach downstream? | Requires lineage testing |
| Restore regressions | Are there stale grants/data after restore? | Requires rehearsals and clear scope |
| Actions without evidence | Tasks marked done without verification? | Needs thresholds and escalation |
| Exception aging | Deviations remaining active too long? | Do not auto-delete under valid holds |
| Cost/operational impact | Storage/compute reduced without breaking purpose? | Do not prioritize cost over obligations |

### 30.1. Counting reviews is not enough

100 reviews closed quickly without fixing excess fields or stale grants can be worse than 10 reviews backed by real evidence. KPIs should combine **coverage, quality, verified remediation, residual risks, and impact on legitimate workflows**.

### 30.2. Transparent denominators

“98% assets reviewed” is untrustworthy if inventory only knows 50% of copies. Reviews should separate **known coverage** from **unknown lineage/copy locations** and expose blind spots to owners.

## 31. Testing lifecycle review per decision

| Test case | Expected result |
| --- | --- |
| New field added without purpose | Review triggered; not defaulted for export |
| Missing or conflicting label | Routed to review/restrict per policy |
| Dataset without owner | NEEDS_OWNER, no self-approval |
| Actor changes team | Raw access revoked for that assignment |
| Role revoked but old JWT cache exists | Sensitive API denies unauthorized raw serving |
| Courier completes task | Cannot read contact via old path |
| Another case still active | Valid access outside scope is not revoked |
| Purpose ended while retention remains | Use/sharing stopped, proof records preserved |
| Retention expiry with active hold | Held data is not deleted |
| One hold released while another remains | Not deleted before overall review |
| Disposition job succeeds on DB | Does not claim all copies deleted |
| Backup contains expired data copies | Has separate lifecycle/reconciliation |
| Restore old snapshot | Reapply corrections/deletions/revocations before serving |
| OCR text remains after PDF deletion | Do not declare deletion complete |
| DLP detects raw export | Review egress and recipient scope |
| Event producer drops field but DLQ retains raw | Backlog lifecycle follow-up |
| Analytics uses unnecessary field | Switch to projection/aggregate, verify query |
| JSON/CSV export contains raw sheet/metadata | Do not treat UI masking as sufficient |
| AI provider receives unnecessary raw prompt | Re-review input minimization and provider |
| Staging snapshot uses production PII | Enforce exception or synthetic migration |
| KMS DEK shared across assets | Do not blindly destroy key for one record |
| Reviewer grants APPROVED to self | Rejected if lacking authority |
| Job runs on old policy version | Revalidate before destructive action |
| Duplicate trigger/event | Does not execute duplicate irreversible action |
| Target fails while other targets pass | PARTIAL, not VERIFIED_CLOSED |
| Partner only ACKs deletion request | PENDING_EXTERNAL_CONFIRMATION |
| Missing audit evidence | Not automatically marked verified |
| App log leaks raw on error path | Scanner/test detects and remediates |
| Review closed then schema changes | Triggers new review rather than reusing old approval |
| Data subject requests correction | Correction applied with downstream reconciliation when applicable |

### 31.1. Given–When–Then

~~~text
Given:
  - shipment S has ended according to a trusted status source
  - policy allows courier to view raw contact only during active assignment
When:
  - review detects lingering courier permission
Then:
  - decision RESTRICT_ACCESS within exact scope
  - auth/cache/token paths updated per architecture
  - raw contact API denies courier for shipment S
  - review does not revoke access on other active shipments

Given:
  - a proof document has reached baseline retention
  - a valid preservation hold covers file version V
When:
  - disposition trigger executes
Then:
  - file V is not deleted by the baseline job
  - routine operational read access can still be restricted
  - hold has owner, review due, and release condition

Given:
  - source row is deleted and job reports success
  - OCR index/backup still holds derived copies
When:
  - review verifies deletion
Then:
  - conclusion is PARTIAL or scope-limited VERIFIED
  - do not claim all copies were deleted
  - continue action for index/backup per policy

Given:
  - review approved action for schema version 2
  - producer adds a new field in version 3
When:
  - worker prepares to apply old sharing rules
Then:
  - schema/policy version mismatch requires re-evaluation
  - new field is not automatically emitted to recipients
~~~

## 32. Case study: Lifecycle review of delivery contacts and proof documents

A commerce platform has:

~~~text
orders(
  order_ref, tenant_ref, customer_ref,
  status, recipient_phone, delivery_address,
  delivery_note, created_at
)

shipments(
  shipment_ref, order_ref, courier_ref,
  assignment_state, completed_at
)

delivery_evidence(
  document_ref, order_ref, object_ref,
  ocr_ref, classification, version
)

data_exports(
  export_ref, purpose_ref, recipient_ref,
  file_ref, state, created_at
)

lifecycle_review(
  review_ref, scope_ref, owner_ref,
  snapshot_ref, state, policy_version
)
~~~

### 32.1. Current state from inventory

1. Phone and address are encrypted at the application layer, yet Support still has a broad raw API.
2. A courier assigned to a shipment can view contact details during the trip; after completion, old tokens are sometimes still accepted.
3. Notification Service only needs status but receives the full `OrderEntity` in events.
4. Analytics stores raw addresses in the warehouse even though reports only use regions.
5. Proof-of-delivery PDFs have original images, OCR text, and thumbnails.
6. Periodic export jobs generate CSVs for partners, some of whose contracts have ended.
7. Request logs can capture raw `deliveryNote` on error paths.
8. Staging holds a production snapshot used for debugging.
9. Backups hold ciphertext and old grants; restores do not reconcile the deletion ledger.
10. Some proof documents have verified holds; not every record is held.
11. The data owner has not yet confirmed the purpose of a legacy free-text field.
12. Previous lifecycle reviews only looked at DB schemas and ignored copies.

### 32.2. Scope and review objectives

Review the **completed shipment cohort**, combining:

- Selected tenant and time window per snapshot.
- Asset/field refs: contact, address, note, evidence file.
- Purposes: `active_delivery`, `support_resolution`, `approved_reconciliation`.
- Consumers: Courier, Support, Notification, Analytics, BI, partners.
- Copies: DB, cache, event/DLQ, OCR, object versions, CSV, logs, staging, backups.
- Permissions: `read_status`, `read_masked`, `read_raw`, `export`, `download`, `share_external`.
- Retention/holds per **applicable policy for each record type and case**.

### 32.3. Findings

| FindingRef | Finding | Risk |
| --- | --- | --- |
| F-01 | Former courier retains raw permission | Purpose ended yet still readable |
| F-02 | Notification receives phone in event | Over-sharing |
| F-03 | Warehouse stores raw address | Data more granular than needed |
| F-04 | Error log captures free text | Unprotected copy |
| F-05 | OCR index has no lifecycle | Derived data overlooked |
| F-06 | Partner export to inactive recipient | Wrong recipient/time scope |
| F-07 | Staging contains real data | Unnecessary test copy |
| F-08 | Backup restore resurrects old grants | Wrong permissions post-restore |
| F-09 | Some proof documents have holds | Must not purge blindly |
| F-10 | Note field lacks owner/purpose | Review requires further decision |

### 32.4. Decisions by asset/recipient

| Asset | Decision | Completion criteria |
| --- | --- | --- |
| Courier raw contact | RESTRICT_ACCESS | API/stream/token paths deny expired assignment access |
| Notification event | MINIMIZE_OUTPUT | Only status/ref in schema and new broker messages |
| Warehouse | MINIMIZE_OUTPUT | Regional aggregate, raw access removed from BI |
| Error log | MINIMIZE_COLLECTION | Do not emit raw body/notes on error paths |
| OCR/index | REVIEW_RETENTION_AND_DISPOSE | Lineage, scope, purge, and evidence |
| Partner export | STOP_SHARING | Block new exports, reconcile received copies |
| Staging | REPLACE_WITH_SYNTHETIC | No production copies outside exceptions |
| Backup/restore | RECONCILE | Restore test does not resurrect stale grants |
| Held evidence | PRESERVE_WITH_HOLD | Retain exact file version, narrow ACL, review due |
| Free text note | ESCALATE/RESTRICT | Owner confirms purpose and field necessity |

**You cannot replace every action with DELETE.** Some values must be retained for a limited period, some need permission fixes, and some require granularity reduction or copy handling.

### 32.5. Execution plan

1. Capture a snapshot of **metadata, policy/retention versions, and lineage**; do not export full raw datasets into the review tool.
2. Verify the shipment cohort is truly complete; exclude cases with still-active workflows.
3. Review the actor/assignment graph, revoke only relevant grants, and verify caches/tokens.
4. Update event producers to emit only approved fields; verify consumers adopt the new contract.
5. Switch analytics to aggregated data per purpose; revoke unnecessary raw warehouse access.
6. Fix loggers/APM so raw `deliveryNote` is never captured.
7. Inventory OCR outputs, thumbnails, searchable text, and object versions for each proof document.
8. Compute retention eligibility per asset and actual hold, rather than purging on a single global date.
9. For files that must be retained, transition them to **ARCHIVE_AND_RESTRICT** where appropriate.
10. Disable export jobs to inactive recipients; assess downloaded files and partner confirmations.
11. Clean staging copies per policy using synthetic fixtures and test keys.
12. Run a restore rehearsal applying revocation/deletion ledgers and latest labels.
13. Execute negative tests across REST/GraphQL/BI/export/file/download using synthetic data.
14. Record action-target outcomes: VERIFIED, FAILED, PENDING, or EXCEPTION.
15. Close the review when primary targets are verified, or explicitly record **PARTIAL** and the follow-up plan.

### 32.6. Example decision ledger

~~~json
{
  "reviewRef": "LIFECYCLE-REVIEW-DEMO-042",
  "scopeRef": "COMPLETED-SHIPMENTS-DEMO",
  "policyVersion": "lifecycle-review-v4",
  "decisions": [
    {
      "type": "RESTRICT_ACCESS",
      "target": "courier-contact-api",
      "state": "VERIFIED"
    },
    {
      "type": "MINIMIZE_OUTPUT",
      "target": "notification-event",
      "state": "VERIFIED"
    },
    {
      "type": "STOP_SHARING",
      "target": "external-partner-copies",
      "state": "PENDING_EXTERNAL_CONFIRMATION"
    }
  ],
  "reviewState": "PARTIAL_EXECUTION",
  "nextActionRef": "FOLLOWUP-PARTNER-DEMO"
}
~~~

This JSON is an instructional contract only; do not embed raw addresses/contacts.

### 32.7. Acceptance criteria

- When a shipment ends, the courier’s raw access ends per policy; access to other active shipments remains valid.
- New events no longer include phone/address if the recipient does not need them.
- The warehouse no longer serves raw addresses via approved reports.
- Error logs no longer generate new raw customer notes.
- OCR, PDFs, thumbnails, and file exports have lineage and disposition.
- Held documents are not deleted during purges of other files.
- Inactive partners receive no new data.
- Files already downloaded by partners are tracked separately, not auto-marked system-wide VERIFIED.
- Staging does not use production datasets by default.
- Restores do not resurrect grants or disposed data against policy.
- Evidence is recorded per target; reviewers do not view out-of-scope raw PII.
- Reviews close with honest states without hiding PENDING targets.

### 32.8. Practice questions

1. Why is encryption alone insufficient to conclude that contact data has been minimized?
2. When `active_delivery` ends, how do courier permissions and proof-document retention differ?
3. When should `MINIMIZE_OUTPUT` be chosen over `DISPOSE`?
4. How can an archived record still be improperly exported?
5. How should OCR text be reconciled once the PDF has been deleted from the active store?
6. Why is a partner ACK insufficient to conclude VERIFIED?
7. After releasing a hold, what conditions must be checked before deletion?
8. Why is dataset-level review insufficient for fields with multiple purposes?
9. What risks does restoring an old snapshot pose regarding stale grants and deleted data?
10. Why can a COMPLETED review lacking action evidence be a false conclusion?
11. When a field lacks an owner or has an uncertain label, should raw usage be allowed by default?
12. If two triggers occur simultaneously, how do you prevent duplicate action execution?

## 33. Common mistakes

**Mistake 1 — “Review due means tick Approved.”**  
Without checking purpose, copies, and PEP results, approval is purely administrative theater.

**Mistake 2 — “Data is encrypted so we can keep it forever.”**  
Encryption does not replace necessity, retention, or decryption access controls.

**Mistake 3 — “Task finished, delete the whole record.”**  
There may be proof records required by policy or hold; data types and purposes must be separated.

**Mistake 4 — “Deleted from DB means done.”**  
OCR, warehouses, logs, exports, events, backups, and recipient copies have separate lifecycles.

**Mistake 5 — “Archived means nobody can read it.”**  
Archive storage does not automatically revoke BI/API permissions or decryption keys.

**Mistake 6 — “All data in one tenant shares one retention rule.”**  
Fields, purposes, contracts/needs, and holds can differ.

**Mistake 7 — “A client asserting purpose is good enough.”**  
Task/assignment/approval must be verified against a trusted source.

**Mistake 8 — “Grant deleted means access vanished everywhere.”**  
Tokens, caches, API keys, DB roles, and file URLs may still persist.

**Mistake 9 — “Reviewers must see raw data to review.”**  
Metadata, counts, and masked evidence are usually sufficient; raw vaults only when necessary.

**Mistake 10 — “Backup restores are unrelated to reviews.”**  
Restores can bring deleted data and old grants back to life.

**Mistake 11 — “Disabling logging for a field deletes old logs automatically.”**  
Existing log archives must still be handled per retention and authority.

**Mistake 12 — “An evidence hold opens usage for every purpose.”**  
Retention and access are two distinct decisions.

**Mistake 13 — “Job succeeded means VERIFIED.”**  
Target-specific evidence and clear limitations are required.

**Mistake 14 — “Many closed reviews means an effective program.”**  
You must measure coverage, decision quality, reduction of redundant copies, and stale permissions.

## 34. Practical checklist for lifecycle reviews

- **Scope:** Asset/dataset/field/cohort, tenant/purpose/recipient, and snapshot identified.
- **Owner:** Data owner, business owner, technical owners, and authorized reviewers assigned.
- **Inventory:** Sources, collectors, consumers, copies/lineage, and unknowns documented.
- **Necessity:** Necessary, optional, conditional, derived, and do-not-collect fields defined.
- **Classification:** Category, sensitivity, provenance, and conflicts/missing labels handled.
- **Accuracy:** Inaccurate/mislinked data has correction and downstream propagation.
- **Purpose:** Purposes still valid, with task/approval verification where required.
- **Recipients:** Internal/external recipients and onward sharing within scope.
- **Permissions:** Roles/groups/assignments/direct grants/service keys/tokens and KMS grants.
- **Output:** Masking/relay/status/aggregates used instead of raw where sufficient.
- **Storage:** DB, object store, snapshots, replicas, caches, and archived copies.
- **Log/APM:** No continued logging of unnecessary raw payloads.
- **Events:** Schema/CDC/DLQ/replay do not retain unneeded data.
- **Files/OCR:** Source documents, derived text, thumbnails, metadata, and exports have lineage.
- **AI:** Prompts, retrieved chunks, embeddings, and provider records have purpose/retention.
- **Nonprod:** CI/staging/test use synthetic data or approved exceptions.
- **Retention:** Baseline, trigger, copy policy, eligibility, and disposition defined.
- **Holds:** Scope/authority/reviewDue/release condition verified.
- **Deletion:** Distinguish scheduled/executed/verified and partial failures.
- **Keys:** Distinguish revoke decrypt from destroy key; never break required records.
- **Backup/restore:** Reconcile corrections/revocations/deletions before serving.
- **Review cadence:** Risk-based schedule and event triggers in place.
- **Decisions:** KEEP/MINIMIZE/RESTRICT/RECTIFY/ARCHIVE/DISPOSE/ESCALATE substantiated.
- **Approvals:** Separation of duties for high-risk decisions.
- **Action items:** Owner, target, precondition, deadline, and evidence tracked.
- **Tests:** Negative tests across API, BI, export, download, stream, and restore.
- **Audit:** Minimal metadata; never turn the review ledger into a raw data lake.
- **External:** ACK/APPLIED/VERIFIED distinguished by evidence.
- **Closure:** Never close VERIFIED while PENDING targets remain unaddressed.
- **Next review:** Trigger event or next review schedule recorded per scope/risk.

## 35. Summary

**Lifecycle review** is an ongoing control mechanism ensuring data **is only collected, used, shared, stored, and accessed while a purpose remains, at the right granularity, and under proper permissions**. It goes far beyond checking deletion dates or updating record status flags; it must inspect **sources, fields, derived copies, permissions, recipients, logs, analytics, backups, and test environments**.

A reliable execution chain is **define scope/owner/snapshot → inventory lineage and purpose → review classification/accuracy/access/sharing/retention → decide per field/asset/recipient → obtain authorized approval → execute with versioning/idempotency → verify every target → reconcile copies/restores → record honest outcomes and next review conditions**.

A review only delivers real value when **expired permissions are revoked, unnecessary data is minimized or disposed of per lifecycle, required records are protected within proper scope, redundant copies are tracked, and a “VERIFIED” conclusion carries commensurate evidence**. Anything not yet verifiable must be stated explicitly rather than buried under a completed checkmark.
