# Retention Label Synchronization

## Learning Objectives

After this lesson, learners can:

- Explain **retention labels** and why they must be synchronized with **processing purposes, classification levels, data categories, storage locations, copies, and business states**, rather than setting one fixed period across an entire database.
- Distinguish **retention labels**, **sensitivity/classification labels**, **access labels**, **legal holds**, **retention schedules**, **TTLs**, **deletion states**, and **policy versions**; understand how these concepts relate without replacing one another.
- Determine **labeling granularity** at dataset, document, record, field, event, export, or copy levels; inheritance/override rules; authoritative policy sources; and detection of missing, wrong, or conflicting labels.
- Design synchronization flows from **policy registry → source of record → API/event/CDC → target stores → retention jobs → deletion/restore**, complete with versioning and execution evidence.
- Specify **clock start anchors**, purpose termination conditions, substantiated retention exceptions, pending states, event ordering, and failure-handling rules.
- Enforce labels and retention across **databases, caches, logs, traces, queues, DLQs, data lakes, object storage, exports, partners, backups, staging/test, and derived data**.
- Build **mapping matrices, YAML metadata, illustrative Java/Spring Boot code, verification SQL, Mermaid diagrams, test matrices, case studies, and checklists** for safe deployment.
- Distinguish **labeled**, **policy-applied**, **expired**, **deleted per location**, and **outcome-verified**; never declare completion just because the source table updated.

## 1. What Is Retention Label Synchronization?

A **retention label** is a label or policy reference defining **rules for retaining data and handling it once duration or purpose expires**—such as start anchors, duration windows, exception evaluation, expiry actions, owners, and policy versions. A label need not embed raw day counts directly; in complex systems, it usually **points to a governed policy**.

**Retention label synchronization** ensures that assets and copies governed by the same retention decision **receive the right label, policy version, and lifecycle state**, while each location executes actions within its scope and reports results back.

For example, an order may flow through:

```text
Order DB
  → Event bus
  → Shipping Worker
  → Carrier Export
  → Data Warehouse
  → Application Log / Trace
  → Backup / Snapshot
```

If the Order DB carries `retention_label=ORDER_ACTIVE` while third-party exports or raw-payload logs remain kept forever, labeling **is not effectively synchronized**. If the warehouse only needs aggregated metrics yet ingests entire profiles inheriting source retention, the system likewise fails **storage minimization**.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, this bridges **data classification** and **lifecycle minimization**: knowing what data is, who needs it, why it is kept, until when, where copies live, and what can be proven once data is no longer needed.

> **Principle:** **Labels are policy signals, not deletion actions.** Successful synchronization must prove accurate scoping alongside enforcement, exception handling, and verification across all holding locations.

### 1.1. What Gets Synchronized?

Systems typically synchronize **four layers**:

1. **Decisions:** approved purposes, policies, labels, exceptions, and retention bases.
2. **Metadata:** asset/record identifiers, labels, policy versions, start anchors, states, decision sources.
3. **Enforcement:** TTLs, partition expiries, object lifecycles, deletion jobs, access limits, holds, downstream handling.
4. **Evidence:** job logs, per-asset outcomes, retries, exceptions, acknowledgments, verification results.

Syncing only the string `RET-30D` without syncing start anchors or consumer enforcement still causes premature deletion, late deletion, or missed deletion.

### 1.2. Synchronization Does Not Mean Identical Periods Everywhere

De-identified aggregated metrics can follow separate purposes and retention; technical diagnostic logs need different windows from order records; recovery backups follow different lifecycles from online databases.

What gets synchronized is **decisions consistent with each asset's purpose and obligations** alongside lineage back to the source—**not forcing every copy onto one deletion timestamp**. Where differences exist, record **rationales, policy owners, permissions, and verifiability**.

## 2. Distinguishing Retention Labels from Related Labels

| Concept | Question it answers | Illustrative example | Does not replace |
|---|---|---|---|
| **Classification/sensitivity label** | How sensitive is the data and how must it be protected? | `CONFIDENTIAL`, `RESTRICTED` | Purpose-based retention periods |
| **Retention label** | Which retention/disposal rule applies to this asset? | `ORDER_LIFECYCLE_V2` | Proof specific data was deleted |
| **Purpose label/reference** | For what purpose is the data used? | `P-DELIVERY`, `P-SETTLEMENT` | Legal basis or access permissions |
| **Access label/policy** | Who may read, edit, export, or decrypt? | `shipping-worker.read_assigned` | Expiry rules or legal holds |
| **Retention schedule** | When does clock start, under what conditions kept, how does it end? | From case closure, per approved policy | Storage-engine execution capability |
| **TTL (time-to-live)** | How long does a specific key/object/copy live? | Cache expires from key creation | Full lifecycle and secondary copies |
| **Legal/regulatory hold** | Is there a substantiated demand pausing deletion in a scope? | Case/matter-scoped hold | Permission to collect/share anew |
| **Deletion state** | Where is deletion execution right now? | `PENDING`, `IN_PROGRESS`, `VERIFIED` | Approved retention policy |
| **Policy version** | Which rule set applied during evaluation? | `retention-order-v3` | Execution timestamps and evidence |
| **Archive tier** | Which storage class holds this copy? | Hot, cold, archive | Valid justification to retain data |
| **Data owner** | Who is accountable for asset decisions? | Order Business Owner | Storage operator running deletion |

### 2.1. Classification Cannot Determine One Unique Duration

`RESTRICTED` data may require long-term storage in one context and rapid deletion in another. `INTERNAL` data still requires deletion once its purpose ends. Sensitivity guides **encryption, permissions, masking, audits, and control priority**, never a blanket day count.

Never set rules like "delete all `RESTRICTED` data after 30 days" without evaluating specific purposes, obligations, and asset types. Any figures in this lesson are **technical illustrations**, not universal legal periods.

### 2.2. "Retainable" Differs from "Usable"

A record may require retention for an obligation or approved exception yet **must not be reused for marketing, profiling, or sharing with new partners**. Therefore separate **retention permission** from **processing/access/sharing permission**.

For example, held data may need routine access locked down, leaving only authorized investigation workflows open. Holds never grant license to reuse data arbitrarily.

### 2.3. One Label Must Not Overload Too Many Meanings

If `VIP_SENSITIVE_KEEP_LONG` simultaneously governs classification, VIP permissions, and long retention, changing one dimension creates unintended side effects in the others.

Use distinct attributes coordinated by a policy registry:

```yaml
data_category: order_contact_data
classification_label: CONFIDENTIAL
purpose_ref: P-DELIVERY
retention_label: SHIPMENT_FULFILLMENT_LIFECYCLE
access_policy_ref: SHIPPING_ASSIGNED_ONLY
policy_version: 3
```

This YAML describes **metadata only**; it grants no permissions and deletes no data on its own.

## 3. Why Retention Labels Drift Out of Sync

Systems span multiple stores and teams, easily leaving "the same data" with **divergent lifecycle descriptions**.

| Cause | Example | Consequence |
|---|---|---|
| **No policy owner** | Each team picks its own retention | Copies stay beyond purpose or delete inconsistently |
| **Labeled only at source** | Order DB labeled, CSV export unlabeled | Expired copies go undetected |
| **Schema drift** | New field appears in event serializer | Consumers receive data lacking policies |
| **Metadata dropped on copy** | ETL runs `SELECT *` into a new table | Data lineage and retention context lost |
| **Same label, differing anchors** | One team counts from order creation, another from closure | Premature or delayed deletion |
| **Misclassified derivatives** | BI aggregate treated as raw personal data, or vice versa | Retention mismatched to real data |
| **Indefinite defaults** | Log indexes, DLQs, object stores lack TTLs | Unbounded out-of-purpose copies |
| **Unversioned policy edits** | Days edited directly in config | Old/new data handled inconsistently |
| **Out-of-order replay/CDC** | Old label overwrites newer label | Wrong retention/deletion behavior |
| **External recipients** | Carrier keeps data post-contract | Offboarding overlooks received copies |
| **Backup/restore** | Old snapshot revives deleted records | Out of sync with deletion state |
| **Unscoped holds** | Whole dataset frozen for one matter | Widespread over-retention |
| **Fail-open policy fallback** | Registry error assigns `NO_EXPIRY` | Data stays indefinitely |
| **Deletion without ack** | Source emits delete event and closes task | Unclear which consumers processed it |

### 3.1. Premature Deletion Risks

Minimization never means "faster deletion is always better." Purging reconciliation records early or destroying shared decryption keys prematurely disrupts business operations, recovery, and obligations.

Whenever adjusting durations, check **start milestones, policy sources, exceptions, recoverability, and still-permitted data**.

### 3.2. Over-Retention Risks

Keeping raw event streams after aggregation or archiving user-laden logs indefinitely expands breach exposure, linkability, and rights-request effort.

**Retention alignment** catches both **under-retention** and **over-retention**, not only expired backlogs.

## 4. Selecting the Right Labeling Granularity

No single granularity suits every store.

| Target | Pros | Risks/limits |
|---|---|---|
| **Dataset/table** | Easy governance for uniform-purpose rows | May mix differing dates/purposes/exceptions |
| **Partition** | Clean period-based expiry and batch drops | Partition key must match actual retention anchor |
| **Row/record** | Per-object expiration | Complex jobs/indexes; metadata may carry PII |
| **Field** | Ideal when one record holds differing-period fields | Selective removal hard if schemas/backups resist |
| **Document/object** | Fits object storage lifecycles | One file may mix subjects/purposes |
| **Event/message** | Policy per event type | Retries/DLQs/snapshots carry separate lifecycles |
| **File export** | Bounds links, objects, recipient copies | Downloaders can spawn untracked local copies |
| **Cache key** | Direct TTLs for temp copies | TTLs never replace source or backup rules |
| **Log stream** | Policies by observability purpose | One stream may mix sensitivity levels |
| **Backup/snapshot** | Policies by recovery needs | Rarely supports immediate per-record wipes |
| **Derived aggregate** | Keeps non-identifying metrics | Must assess small groups and inference |

### 4.1. Pick Granularity by Actual Divergence

If every row in a partition shares one anchor and obligation, partition expiry works cleanly and verifiably. If a customer profile mixes delivery, marketing, and incident fields with distinct purposes, one entity-level label falls short.

Do not duplicate entire profiles per label just to simplify code. Use **field projections, purpose-specific datasets, or state machines** to minimize copies.

### 4.2. Mixed-Purpose Objects

A CSV holding 10,000 customers across mixed purposes must not default to "keep longest" just because a subset needs retention. Check whether to **split by purpose/scope, aggregate, strip fields, or avoid exporting**.

When un-splittable, manage total-asset risk, tighten permissions, and plan remediation—never turn it into a permanent exception.

## 5. Bases for Determining Retention: Purpose, Obligations, and Data Types

When crafting retention policies, distinguish **reasons for keeping** from **technical durations**.

### 5.1. Decision Inputs to Collect

1. **Purpose statement:** which exact function or obligation needs the data?
2. **Business events:** when does the purpose start and end?
3. **Applicable rules or obligations:** specific retention duties, caps, or exceptions?
4. **Recipient contracts and workflows:** who owns keeping/deleting copies?
5. **Security, operations, investigations, recovery:** what data or audit metadata is genuinely needed?
6. **Data categories and classification:** how does risk scale with granularity and identifiability?
7. **Technical capabilities:** does storage support TTLs, lifecycles, partition expiry, or per-record deletion?
8. **Verifiability:** what proves usage stopped, retention expired, and copies were handled?

No universal deadline spans personal records, logs, and backups. **Legal conclusions require evaluation in context**, never guessed from labels or lesson examples.

### 5.2. Multiple Parallel Purposes

One transaction record can serve:

- Order fulfillment.
- Post-delivery support within defined windows.
- Reconciliation or recordkeeping obligations.
- Minimized operational analytics.

When purpose A ends while B keeps a retention basis, neither **delete the whole record blindly** nor **let marketing or analytics keep reading raw records under B**. Separate **purpose permissions, access tiers, and retention conditions**.

Designs can keep a **smaller derived record** for remaining purposes or move to restricted archives when genuinely required—all backed by owners and policies.

### 5.3. Start With "What Need Not Be Kept?"

At design time, ask:

- Can we **skip collecting** this field?
- Can we **keep only status/aggregates** instead of raw values?
- Can we avoid copying into exports/logs/DLQs?
- Can we **ask again when genuinely needed** instead of storing forever?
- Once purpose ends, do we need personal records or only minimal audit metadata?

Synchronizing labels helps, yet **source minimization** remains far stronger than managing labels across sprawling copies.

## 6. Retention Triggers: Sync Anchors Before Day Counts

A duration label lacking a **start anchor** cannot execute properly.

| Trigger | When potentially suitable? | Pitfalls to avoid |
|---|---|---|
| `created_at` | Transient data with creation-based lifespan | Wrong when retention runs post-completion |
| `last_access_at` | Certain caches/sessions with sliding TTLs | Log/backup scans accidentally prolonging data |
| `order_closed_at` | Order-lifecycle data | Multiple meanings of "closed" or order reopens |
| `shipment_delivered_at` | Active delivery data | Failed deliveries or returns altering states |
| `case_resolved_at` | Support case data | Reopened tickets or linked cases |
| `account_closed_at` | Account-lifecycle data | Records carrying independent post-closure duties |
| `contract_ended_at` | Partner-shared copies | Deleting records still under contract obligations |
| `event_time` | Events timed from occurrence | Clock skew, delayed/out-of-order events |
| `ingested_at` | Temp records timed from receipt | Wrong when rules count from origin event |
| `policy_effective_at` | New rules starting from a cutover | Applying retroactively without migration plans |

### 6.1. Example Requiring Distinction

A delivery event occurs at 09:00, hits the broker at 09:01, and processes at 09:30. "One hour from event" differs from "one hour from ingestion." Under long broker backlogs, the two formulas expire records at different times.

**Contracts must specify exact anchors**, trusted timestamp sources, timezones, versions, and handling for missing or validly corrected timestamps.

### 6.2. Never Use `updated_at` as a Blanket Anchor

Labeling jobs, retries, or format cleanups modify `updated_at` even when retention needs do not change. Counting retention from `updated_at` lets technical touches extend data forever.

Separate **business triggers** from **metadata/system update timestamps**.

### 6.3. When Triggers Never Fire

Keeping records until case closure fails if cases stall open forever. Never assume "no `case_resolved_at` means indefinite unreviewed storage."

Track **aging/overdue states**, detect stalled cases, assign owner reviews, and document exceptions. Missing anchors belong in `NEEDS_REVIEW` with restricted uses, never fabricated deletion dates.

## 7. Policy Registries and Authoritative Sources

A **retention policy registry** decouples **label meaning** from hardcoded logic scattered across services.

### 7.1. What a Retention Policy Must Specify

- `policy_id` and `policy_version`.
- `label_id` and clear scope.
- `data_category`, `asset_type`, `purpose_ref`, applicability rules.
- `retention_trigger` and event definitions.
- `retention_rule`: duration, condition, or expiry workflow.
- `processing_restrictions` upon purpose completion.
- `expiry_action`: delete, minimize, archive, review, or custom workflow.
- `hold_policy_ref` and valid exception evaluation.
- `downstream_scope`/recipients and propagation rules.
- `owner`, reviewers, effective dates, approval status.
- `validation`, audit/evidence, migration strategy.

### 7.2. Illustrative Policy Metadata YAML

```yaml
policy_id: RET-SHIPMENT-CONTACT
policy_version: 3
status: example_only

scope:
  asset_types:
    - shipment_contact_record
    - shipping_contact_export
  data_categories:
    - personal_contact
    - delivery_address
  purpose_ref: P-DELIVERY
  classification_reference: organization-data-classification

label:
  id: SHIPMENT_CONTACT_LIFECYCLE
  meaning: shipment_contact_for_active_fulfillment
  applied_by: trusted_shipping_lifecycle_service

retention:
  start_event: shipment_workflow_closed
  start_event_source: approved_shipping_workflow
  period_ref: approved_shipping_contact_schedule
  period_unit: policy_defined
  expiry_action: delete_or_restrict_as_approved
  missing_trigger_action: needs_review
  evaluation_timezone: UTC

exceptions:
  hold_registry_ref: approved_hold_registry
  hold_scoped_to: identified_case_or_record
  hold_state_must_be_verified: true
  bulk_hold_without_review: prohibited_by_default

propagation:
  targets:
    - shipping_db
    - carrier_export_register
    - shipping_cache
    - shipping_event_store
  log_policy_ref: shipping_operational_logs
  backup_policy_ref: shipping_backup_lifecycle
  vendor_acknowledgement: required_when_applicable

governance:
  business_owner: logistics
  technical_owner: data-platform
  privacy_security_review: required_by_risk
  change_requires_version: true
  legacy_migration_decision: required
  verification_state: not_yet_verified
```

This YAML is a **learning model**, not self-executing deletion. Names like `approved_*` are placeholder references, not real proof of approval. Never insert arbitrary day counts without vetted retention decisions.

### 7.3. Policy Sources Must Be Trusted

A client-sent `X-Retention-Label: DELETE_NEVER` header cannot control policies. APIs resolve labels from **verified actor/workload identities, source data, purposes, and the approved registry**.

Likewise, consumers must reject `legal_hold=true` sent by arbitrary producers without verification.

### 7.4. Registry Unavailability

When the registry fails, never turn `RESTRICTED` into `PUBLIC` or `UNKNOWN` into "never delete." Safe degradation depends on the action:

- **New collection/sharing:** block or restrict when required policies are missing.
- **Existing data:** never execute irreversible deletion under unresolved policies.
- **Retention jobs:** defer unresolved items, raise findings and alerts.
- **Critical operations:** use valid signed/verified cached policies where approved.

Avoid rigid `fail-closed` rules that take down entire platforms, yet never convert lookup errors into unlimited keep/share rights.

## 8. Classification – Purpose – Retention Mapping Matrix

Classification governs **control strength**, while retention relies on purpose-and-asset matrices.

| Asset/data group | Reference classification | Purpose | Retention label to review | End handling |
|---|---|---|---|---|
| Active shipping contact | Confidential / Personal | Order delivery | `SHIPMENT_CONTACT_LIFECYCLE` | Trigger workflow close; handle needed parts/exceptions |
| Payments/reconciliation | Restricted by context | Execute/reconcile transactions | `TRANSACTION_RECORD_LIFECYCLE` | Per approved schedule/obligations |
| Marketing preferences | Personal data | Manage choices | `PREFERENCE_STATE_LIFECYCLE` | Per state and applicable rules |
| Raw web clickstream | Behavioral / linkable | Funnel measurement | `RAW_ANALYTICS_EVENT` | Aggregate and purge raw once unneeded |
| Aggregated metrics | Depends on re-id risk | Operational reporting | `AGGREGATE_METRICS_LIFECYCLE` | Evaluate inference/purpose independently |
| Operational logs | Internal or Confidential | Debug/SRE | `OPS_LOG_LIFECYCLE` | Event/index/archive limits per policy |
| Security audits | Sensitive internal | Investigation/audit | `SECURITY_AUDIT_LIFECYCLE` | Keep per security/obligations; protect integrity |
| Delivery cache | Matches contained data risk | Speed up reads | `TEMPORARY_CACHE_LIFECYCLE` | TTLs and invalidation on updates |
| Vendor exports | Per content and recipient | Specific delivery/integration | `PARTNER_EXPORT_LIFECYCLE` | Expiry of rights/purpose and recipient copy cleanup |
| Synthetic test fixtures | Verified provenance | Testing | `TEST_FIXTURE_LIFECYCLE` | Environment cleanup; avoid raw prod copies |
| Backups/snapshots | Matches contained data | Recovery | `RECOVERY_COPY_LIFECYCLE` | Backup retention and restore reconciliation |

Labels and categories here are **sample names**. Never infer rules like "Confidential → 90 days" or "Restricted → keep long."

### 8.1. One Record Carries Multi-Dimensional Labels

One record can hold simultaneously:

```text
classification       = CONFIDENTIAL
purpose              = P-DELIVERY
retention_label      = SHIPMENT_CONTACT_LIFECYCLE
access_policy        = ASSIGNED_SHIPPING_ONLY
deletion_state       = NOT_DUE
hold_state           = NO_ACTIVE_HOLD
policy_version       = 3
```

These attributes complement one another. When the purpose ends, `access_policy` can **tighten even before physical deletion completes**.

### 8.2. Never Default to "Longest Duration" Across All Purposes

If one asset serves two purposes, keeping plaintext until the longest date risks out-of-purpose reuse once the shorter purpose ends.

Distinguish:

- **Retention conditions:** does a valid reason to exist remain?
- **Usage conditions:** who may use which fields for which purpose?
- **Storage form:** hot plaintext, restricted archive, aggregate, or minimized data?
- **Expiration timing:** when does each component end purpose?

Conflicting rules require **explicit resolution and review**, never `MAX(expiry_date)`.

## 9. Label Inheritance Across Copies and Derived Data

### 9.1. Conservative, Conditional Inheritance

When copying personal records, **do not strip classification/retention metadata** in transit. Yet inheritance is not blindly copying labels when **data is genuinely transformed** or destinations serve distinct purposes.

Guidelines:

1. **Raw copy for same purpose:** inherit policy/source links, source deadlines, or tighter bounds where appropriate.
2. **Subset/field projection:** bind policy to retained fields and recipient purpose; never discard governance metadata.
3. **Aggregates:** assess residual identifiability and distinct purpose before assigning labels.
4. **Pseudonymized data:** never upgrade to anonymous; mappings/keys keep separate lifecycles.
5. **Verified anonymized data:** outputs may follow new policies only after re-identification assessments and evidence.
6. **External exports:** specify target policy, permitted uses, onward sharing, and copy lifecycles.

### 9.2. Never Auto-Extend Retention on Copy

If the source expires on an approved date, exporting on the final day must not grant recipients a fresh full retention cycle **just because the export was newly created**. Target retention follows independent purposes/bases and contracts.

Similarly, refreshing a cache entry must never erase **expired-purpose or delete-pending** states.

### 9.3. Records Mixing Fields with Different Retention

An order mixes:

- Delivery contact details.
- Reconciliation transaction IDs.
- Customer free-text notes.
- Delivery completion status.
- Security control metadata.

Use **field/dataset splitting or masking and selective deletion** rather than holding the whole object because one field carries an obligation. Preserve referential integrity and needed traceability.

## 10. Syncing Labels Across APIs, Event Buses, and CDC

### 10.1. Data Flow with Policy Context

```mermaid
flowchart TD
    P[(Retention Policy Registry)] --> S[Policy Resolution Service]
    A[Business API] --> S
    A --> D[(Source DB)]
    S -->|Label + policy version + trigger| D
    D --> E[Outbox / CDC / Event Projection]
    E --> Q[(Message Broker)]
    Q --> C[Authorized Consumer]
    C --> T[(Target Data Store)]
    S --> G[Lifecycle Orchestrator]
    G --> D
    G --> T
    G --> X[Export/Vendor Registry]
    G --> L[(Retention Audit Metadata)]
    D --> B[(Backup / Snapshot)]
    T --> B
```

Conceptual DFD only. Real systems may rely on storage lifecycle rules instead of a central orchestrator; what matters is **inventorying every copy and enforcing/verifying outcomes**.

### 10.2. Minimal Label-Change Event Metadata

A label change event can emit:

```json
{
  "event_name": "retention_label_assigned",
  "schema_version": 2,
  "asset_ref": "shipping.shipment_contact",
  "record_ref": "SHIP-TEST-007",
  "purpose_ref": "P-DELIVERY",
  "retention_label": "SHIPMENT_CONTACT_LIFECYCLE",
  "policy_version": 3,
  "source_version": 12,
  "trigger_ref": "SHIPMENT-WORKFLOW-CLOSE",
  "effective_at": "2026-11-30T08:00:00Z"
}
```

Completely **synthetic data**. Events omit names, phones, and addresses; still, `record_ref` can link to individuals and needs classification/access/retention. Never treat an event from an arbitrary producer as a **valid policy decision** without verifying origin and scope.

### 10.3. Sources of Authority

- **Policy Registry:** governs labels, scopes, versions.
- **Business Source:** emits authoritative state and business milestones.
- **Lifecycle Service:** computes/coordinates deadlines from verified policies.
- **Recipient/Storage Adapters:** execute at targets and return acknowledgments.
- **Audit/Verification:** verifies exact subjects and outcomes.

Never let an Analytics Worker alter the Order DB's retention label to keep data for BI convenience.

### 10.4. Out-of-Order and Duplicate Events

Messages retry or arrive out of order:

```text
Source version 12: shipment_closed
Source version 13: shipment_reopened
Source version 12: retry of shipment_closed
```

Consumers trusting `ingested_at` let stale events overwrite current states. Verify **source version, event identity, purpose, authority, and valid transitions**, handling duplicates idempotently without backward policy rollbacks.

### 10.5. Outboxes, CDC, and Backfills

Pair record updates and events via **transactional outbox** or equivalents so DB updates do not occur without events. CDC streams changes yet guarantees neither global ordering nor copy deletion everywhere.

When onboarding consumers or backfilling history, apply active policies **under tight controls**, never replaying unneeded raw personal records outside purpose.

## 11. Policy Resolution When Labels Conflict

An asset may receive conflicting claims:

- `retention_label=A` from Order Service.
- `retention_label=B` from BI pipeline.
- `legal_hold=true` from an unauthenticated system.
- Conflicting `expiry_date`s from two jobs.

Never blindly pick **longest label**, **latest label**, or **what sounds safest**. Investigate root causes and consult authoritative sources.

### 11.1. Reconciliation Steps

1. Identify exact asset, record, tenant, subject/purpose, and data branch.
2. Verify claim origin, emission authority, and policy version.
3. Normalize semantics, triggers, timezones, units, and states.
4. Check if two rules target **the exact same asset/purpose/time** or separate copies.
5. Check substantiated holds/exceptions and scope.
6. Apply policy decisions from the registry/owner, not label strings.
7. Log resolution state, reason code, owner, and minimal evidence.
8. Propagate versioned updates and verify consumers.

### 11.2. Explicit Conflict States

| State | Meaning | Action to evaluate |
|---|---|---|
| `CONSISTENT` | Labels/policies align across scope | Normal execution |
| `MISSING_LABEL` | Asset lacks a valid label | Block arbitrary keeping/sharing; assign owner |
| `STALE_VERSION` | Target holds outdated policy/version | Schedule migration/re-evaluation |
| `CONFLICTING_CLAIMS` | Two incompatible decisions | Pause irreversible actions until resolved |
| `PENDING_TRIGGER` | Clock start event not yet occurred | Monitor aging and triggers |
| `HOLD_PENDING_REVIEW` | Unverified hold request | Authorized workflow; never auto-keep forever |
| `READY_FOR_EXPIRY` | Meets expiry workflow criteria | Verify dependencies/holds and scope |
| `EXCEPTION_APPROVED` | Bounded exception approved | Restrict access/expiry and review |
| `RECONCILED` | Policy/version unified | Propagate updates and verify targets |

### 11.3. Distinguish Premature Deletion from Over-Retention

When one policy shows data expired while another claims a remaining obligation, **pause physical deletion** during valid review, yet **halt routine exploitation** while waiting. Lock normal access and expedite verification proportional to impact.

"Don't delete to be safe" turned permanent is also a retention failure. Pending states need **owners, SLAs/review checkpoints, alerts, and final resolution**.

## 12. Lifecycle from Labeling to Verified Deletion

Workflows should clearly separate **evaluation**, **stopping use**, **executing deletion**, and **verification**.

### 12.1. Sample State Machine

```mermaid
stateDiagram-v2
    [*] --> UNCLASSIFIED
    UNCLASSIFIED --> ACTIVE: Resolve label + purpose
    ACTIVE --> PENDING_TRIGGER: Waiting business event
    PENDING_TRIGGER --> ELIGIBLE: Trigger + retention rule met
    ACTIVE --> ELIGIBLE: Time-based policy met
    ELIGIBLE --> HOLD_REVIEW: Candidate hold / exception
    HOLD_REVIEW --> ON_HOLD: Approved scoped hold
    HOLD_REVIEW --> DELETE_PENDING: No valid hold
    ELIGIBLE --> DELETE_PENDING: No valid hold
    ON_HOLD --> ELIGIBLE: Hold released and reevaluated
    DELETE_PENDING --> DELETING: Authorized workflow
    DELETING --> PARTIAL: Some downstream pending
    PARTIAL --> DELETING: Retry / reconcile
    DELETING --> VERIFIED: Required targets confirmed
    VERIFIED --> [*]
```

State names are illustrative; production systems must never leave `UNCLASSIFIED` sitting indefinitely without governance action.

### 12.2. Useful Invariants

- **Never delete** without verifying targets, policy versions, triggers, exceptions, and execution authority.
- **Never extend** retention simply because copies were created or pipelines retried.
- **Never permit out-of-purpose access/processing** merely because a record sits on hold.
- **Never treat expired as deleted**; expiration merely opens processing eligibility.
- **Never treat delete event emitted as deletion verified**.
- **Never resurrect processed data** during snapshot restores, event replays, or index rebuilds.
- **Never use unscoped global deletion flags** when requests/obligations target specific records/types.
- **Never retain raw payloads in audits** to prove deletion.

### 12.3. Soft Delete vs. Physical Delete

Soft delete stops UIs or business workflows from reading data, yet rows, indexes, backups, logs, and admin tools keep plaintext. It is **a state**, not proof of physical deletion.

Physical deletion must still account for storage engines, replicas, backups, and vendors; never claim wiped everywhere simply because `DELETE FROM` succeeded.

### 12.4. De-Identification and Aggregation

For some purposes, raw data can convert to aggregates or reduced-identifiability forms instead of keeping plaintext. However, pseudonymization **never makes data anonymous**; if linkability or small groups remain, datasets still need retention and protection.

## 13. Holds and Exceptions: Substantiated Retention Only

### 13.1. Holds Must Be Scoped

Proper hold requests capture:

- `hold_id` and type/basis verified by authorized roles.
- Exact asset/record, tenant, subject, or case scope.
- Preservation purpose and restricted operations.
- Approver, effective time, review trigger, status.
- Release conditions and post-hold retention re-evaluation.
- Minimal evidence and read/decryption controls.

Never use `hold_all=true` across an entire lake for one disputed record unless backed by a properly governed decision.

### 13.2. Holds Differ from Blanket Policy Extensions

**Holds** are scoped exceptions handled by dedicated workflows. Adding a hold does not alter retention policies for **every other record of that type**.

Once a hold lifts, data does not automatically gain a new full retention cycle. **Re-evaluate** against active policies, real triggers, and remaining obligations.

### 13.3. Authenticating Hold Sources

Never let arbitrary callers send `legal_hold=true` in events to block deletion. Holds must originate from **approved workflows and authorities**, carrying proper signing/authentication, versioning, and audits. Specific legal determinations require review under applicable rules.

### 13.4. Risk of Indefinite Holds

Even valid holds need **owners and review checkpoints** inspecting affected records, access permissions, and ongoing purpose. Never assert a single universal hold expiry across all matters.

## 14. Technical Design: Java/Spring Boot and Policy Services

The snippets below **illustrate architecture**, not complete production implementations. Add authentication, authorization, transactions, retries, monitoring, and auditing matching your stack.

### 14.1. Retention Decision DTO

```java
public enum RetentionDecisionState {
    ACTIVE,
    PENDING_TRIGGER,
    ELIGIBLE_FOR_EXPIRY,
    PENDING_REVIEW,
    ON_HOLD,
    DELETE_PENDING
}

public record RetentionDecision(
    String assetRef,
    String recordRef,
    String purposeRef,
    String retentionLabel,
    int policyVersion,
    java.time.Instant effectiveAt,
    java.time.Instant expiryAt,
    RetentionDecisionState state
) {}
```

`expiryAt` may be absent before triggers occur or under conditional policies; real designs must explicitly model **absence/unknown** rather than writing fake timestamps.

### 14.2. Separating Policy Decision from Enforcement

```java
public interface RetentionPolicyService {
    RetentionDecision resolve(
        AuthenticatedWorkload caller,
        String assetRef,
        String recordRef,
        String purposeRef
    );
}

public interface RetentionEnforcementService {
    void requestExpiry(
        AuthenticatedWorkload caller,
        RetentionDecision decision
    );
}
```

`AuthenticatedWorkload` and these interfaces are illustrative. Policy resolvers must check **trusted data sources, authority, labels, versions, triggers, holds, and caller permissions**. Enforcement must never accept self-crafted `decision` objects from external clients.

### 14.3. Batch Expiration Pseudocode

```java
public void evaluateRetentionCandidate(
        AuthenticatedWorkload lifecycleJob,
        String assetRef,
        String recordRef) {

    authorization.requireLifecycleRole(lifecycleJob, assetRef);

    RetentionDecision decision = policyService.resolve(
        lifecycleJob, assetRef, recordRef, "APPROVED_ASSET_PURPOSE"
    );

    if (decision.state() == RetentionDecisionState.PENDING_REVIEW
            || decision.state() == RetentionDecisionState.ON_HOLD
            || decision.state() == RetentionDecisionState.PENDING_TRIGGER) {
        auditMetadata.writeReviewRequired(
            assetRef, recordRef, decision.policyVersion());
        return;
    }

    if (decision.state() != RetentionDecisionState.ELIGIBLE_FOR_EXPIRY) {
        return;
    }

    // Production must enforce compare-and-set/versioning
    // and re-evaluate holds, events, and permissions right before deletion.
    lifecycleOrchestrator.requestScopedDeletion(
        assetRef, recordRef, decision.policyVersion());
}
```

Conceptual code only; dependencies/helpers are not built-in Spring APIs. Address **TOCTOU** (holds placed after resolution), idempotency, transaction boundaries, retries, deletion criteria, and referenced objects.

### 14.4. Never Let Exceptions Leak Records

Avoid:

```java
// Avoid: objects or raw exceptions may carry PII/secrets.
log.error("Retention failed for {}", fullCustomerRecord);
```

Prefer:

```java
log.warn(
    "event=retention_job_failed asset_ref={} job_ref={} error_code={}",
    safeAssetRef,
    safeJobRef,
    controlledErrorCode
);
```

Reference IDs can still link to individuals and require dedicated permissions/retention. Audit logs emitted by HTTP filters, gateways, SQL loggers, retries/DLQs, APMs, and collectors—not just `log.warn` in services.

## 15. SQL and Relational Stores: Policy Versioning, Optimistic Locking, Batches

### 15.1. Suggested Schema

```sql
-- Illustrative schema; not a runnable migration for every DBMS.
CREATE TABLE retention_assignment (
    asset_ref        VARCHAR(128) NOT NULL,
    record_ref       VARCHAR(128) NOT NULL,
    purpose_ref      VARCHAR(128) NOT NULL,
    retention_label  VARCHAR(128) NOT NULL,
    policy_version   INTEGER NOT NULL,
    source_version   BIGINT NOT NULL,
    trigger_at       TIMESTAMP NULL,
    expires_at       TIMESTAMP NULL,
    lifecycle_state  VARCHAR(40) NOT NULL,
    PRIMARY KEY (asset_ref, record_ref, purpose_ref)
);
```

Such tables require **ACLs, proper encryption, and retention/deletion of metadata itself**. `record_ref` can be an indirect identifier. Never embed raw emails/phones or secrets into keys for lookup convenience.

### 15.2. Never Execute Deletion Solely from `expires_at`

A query like:

```sql
SELECT asset_ref, record_ref, purpose_ref
FROM retention_assignment
WHERE expires_at <= :now_utc
  AND lifecycle_state = 'ACTIVE';
```

identifies **candidates only**, never full deletion authorization. Verify **versions, holds, triggers, object existence, purpose dependencies, recent edits/deletes, job permissions, and approved policies**. Use bounded batches, pagination/partitioning, and idempotency.

### 15.3. Optimistic Locking for Label Updates

```sql
-- Update only when source_version matches; inspect affected row count.
UPDATE retention_assignment
SET retention_label = :next_label,
    policy_version = :next_policy_version,
    source_version = :next_source_version,
    lifecycle_state = :next_state
WHERE asset_ref = :asset_ref
  AND record_ref = :record_ref
  AND purpose_ref = :purpose_ref
  AND source_version = :expected_source_version;
```

Zero updated rows signals **version changes, deleted records, wrong scope, or race conditions**. Never treat zero as success; reload state and reconcile inside authorized flows.

### 15.4. Partition Drops and Foreign Keys

Partition-level expiry is fast yet safe only when **every row in the partition is eligible** with zero held/exempt records. Never drop an entire partition if only part of the data reached expiry.

Foreign keys, materialized views, replicas, search indexes, and object attachments can cause asynchronous partial deletes. Maintain runbooks, safe rollback plans, and remaining-data checks.

## 16. Syncing to Logs, Caches, Queues, and DLQs

### 16.1. Application Logs

Debug logs have their own purpose/retention rather than inheriting order labels. Yet if logs capture **raw addresses or tokens**, those become copies requiring inventory and handling—never cite "technical log" to exempt retention.

Prioritize **source payload reduction**: event names, error codes, durations, controlled request refs; omit raw requests/responses. Enforce TTLs/retention across collectors, indexes, archives, and log exports.

### 16.2. Caches

Cache TTLs bound transient lifetimes, yet caches need immediate invalidation when records update, stop use, or delete. Self-refreshing caches can resurrect unauthorized data unless they check lifecycle state.

Where cached fields differ by permissions, avoid shared keys leaking data across tenants/roles.

### 16.3. Queues and Retries

Messages travel through brokers, retries, and worker local disks. Producers must emit **minimal fields**, as messages persist across multiple copies before consumption.

Broker retention is not business data retention; once records end purpose or delete, consumers must **block replaying stale personal data** from old messages per workflow.

### 16.4. Dead-Letter Queues

DLQs get overlooked because teams inspect them only on failures. Payloads with personal fields can sit there indefinitely; assign owners, TTLs/reviews, IAM, monitoring, cleanup, and policies for expired-permission events.

**Never treat raw DLQs as permanent archives** or widen debug access broadly.

### 16.5. Search Indexes and Materialized Views

Records deleted in DBs can linger in search indexes, result caches, or materialized views. Propagate deletions/corrections and verify indexes after jobs finish.

## 17. Data Lakes, Warehouses, and Derived Data

### 17.1. Raw Ingestion Differs from Curated/Aggregated Zones

Typical pipeline:

```text
Raw zone → Clean/Curated zone → Analytics mart → Dashboard/Export
```

Tiers hold **varying degrees of identifiability**. Raw zones carry detailed personal data; marts may keep only aggregates. Never share one retention label when purposes and data traits differ.

### 17.2. Label Transitions on Transformation

- Raw → **narrow field projection**: record provenance and updated policy matching kept fields/purpose.
- Raw → **pseudonymized dataset**: remains linkable; govern retention and mapping lifecycles.
- Raw → **aggregate**: check small-group/filter/drill-down inference risks.
- Raw → **ML outputs/features**: check whether models/features retain or infer personal info; never assume independence from source data.
- Raw → **file export**: creates a new asset with explicit recipients, purposes, TTLs, onward-use rules.

When unsure whether a transform stripped identifiability, hold in `NEEDS_REVIEW` with protections rather than downgrading labels.

### 17.3. Never Blindly Sync Full Originals

A dashboard needing weekly order counts has no need for emails, addresses, and click histories. **Minimization in data-product design** eliminates most label-sync overhead across copies.

### 17.4. Data Lineage Supporting Deletion

Track which raw records/subjects fed which datasets/exports without storing **full personal identifiers in every lineage table**. Use controlled references, permissions, and minimal metadata—never creating a super-identifier joining every purpose.

## 18. Exports and Third Parties: Syncing Policies Beyond the Sender

Files or API responses sent to recipients have **independent copies and usage paths**. Senders can attach retention metadata, yet sending headers proves nothing about recipient enforcement.

### 18.1. Factors to Verify Before Sharing

- Recipient **purpose and permitted uses**.
- Exact fields/records transferred, identifiability, and classification.
- Start/end anchors and recipient-side retention/exceptions.
- Permitted subprocessors or **onward recipients**.
- Support for handling corrections/deletions/expiry with appropriate acknowledgments.
- Partner access controls, exports/downloads, backups, testing, and environments.
- Contractual/legal obligations per roles and regulations.
- Offboarding workflows when purposes or contracts terminate.

### 18.2. Illustrative Contract Metadata

```json
{
  "transfer_ref": "TRANSFER-TEST-008",
  "recipient_ref": "APPROVED-CARRIER-A",
  "purpose_ref": "P-DELIVERY",
  "field_contract_version": 2,
  "record_scope": "ASSIGNED_ACTIVE_SHIPMENT",
  "retention_policy_ref": "PARTNER_SHIPMENT_LIFECYCLE",
  "retention_policy_version": 3,
  "lifecycle_reference": "SHIP-TEST-007"
}
```

Simulated metadata only—not a standard protocol or proof of partner agreement. Sensitive channels still require transport protection and auth. Recipients must map policies per **real contracts and systems**, rejecting arbitrary client-proposed durations.

### 18.3. Offboarding Differs from Disabling APIs

Revoking an API key halts new transfers yet leaves past CSVs, caches, DBs, archives, backups, and onward shares intact.

Offboarding needs **recipient inventories, old-copy handling requests, valid exceptions, execution tracking, and appropriate evidence**. Never promise instant global wipe when verification limits or valid exceptions exist.

### 18.4. Separate Viewing Rights from Export Rights

Dashboard viewers do not automatically get raw dataset downloads; file exports create **new copies** requiring recipient, purpose, TTL, and audit tracking.

## 19. Backups and Restores: The Hard Case of Retention Alignment

Backups serve **availability and integrity recovery**, not active processing across arbitrary purposes. Backups can hold separate approved retention, yet must prevent expired data from re-emerging after restores.

### 19.1. Mandatory Questions

- Which snapshots contain which data categories/labels?
- Who can read, create, restore, and decrypt backups?
- Does retention count from snapshot creation or another approved event?
- Do replicas live in other regions/partners?
- Does the system support per-record deletion or only full-snapshot expiry?
- When records update/delete at primary, how do backup workflows track them?
- On restore, can **expired/corrected/deleted states reapply** before data serves live traffic?
- Could key lifecycles render still-permitted records unrecoverable?

### 19.2. Never Equate Key Destruction with Record Deletion

Destroying a shared encryption key can render vast amounts of data unreadable, including records still carrying valid obligations. Cryptographic erasure requires evaluating **key scopes, key copies, recoverability, technical assurance, and impact on retained data**.

Never report "all backups erased" merely because an API stopped or source DB references disappeared.

### 19.3. Sample Restore Reconciliation

```mermaid
flowchart TD
    A[Restore snapshot into isolated zone] --> B[Verify versions and permissions]
    B --> C[Read authorized lifecycle journal / deletion ledger]
    C --> D[Reapply corrections, expiry, deletions/hard restrictions]
    D --> E[Check active scoped policies/holds]
    E --> F[Assess index/cache/event replays]
    F --> G[Test integrity and privacy]
    G --> H{Passed?}
    H -->|No| I[Stay isolated + remediate]
    H -->|Yes| J[Open serving per permissions]
```

**Deletion ledgers** must not retain raw personal data past purpose. Store only references/metadata needed to stop unlawful resurrection, protected with dedicated permissions and retention.

## 20. Staging, Test, and Debug Copies

### 20.1. "Test" Never Makes Data Non-Sensitive

A production dump with masked emails can still identify people via addresses, transaction histories, locations, free text, or rare traits. Staging often exposes broader teams and tools than production.

**Prefer synthetic data** simulating realistic relationships and lifecycle states rather than relying on real data for retention tests.

### 20.2. Test Fixtures Must Cover Hard Cases

Build fixtures for:

- Newly created records lacking triggers.
- Records expired for one purpose yet active for another.
- Mismatched old and new labels.
- Valid vs. spoofed holds.
- Deleted records lingering in older snapshots.
- Out-of-order and duplicate events.
- Datasets mixing differing field-level retention.
- Exports with expired download grants.
- Caches/queues/DLQs holding expired-permission records.
- Delayed vendor acknowledgments.

### 20.3. When Production-Derived Test Data Is Unavoidable

Treat as an exception evaluating purpose, field reduction, re-identification risk, permissions, duration, copy locations, and post-test disposal. Never let test environments justify prolonging raw source data.

## 21. Migrations When Policies or Labels Change

### 21.1. Why Policy Changes Are Harder Than Config Edits

Suppose `ORDER_LIFECYCLE_V1` anchored on "creation date," while V2 anchors on "order closure." Editing config directly causes legacy records to recalculate incorrectly or **delete unexpectedly**.

A safe migration requires:

1. Defining V1/V2 semantics and scope.
2. Listing affected assets/records via metadata without unnecessary raw exports.
3. Confirming rules for applying changes to historical data and effective dates.
4. Analyzing records **risking early or late deletion** post-migration.
5. Checking holds, parallel purposes, and dependencies.
6. Testing with synthetic/representative fixtures and dry-runs.
7. Rolling out in batches/phases, tracking conflicts and pausing **before irreversible actions**.
8. Reconciling sources, consumers, exports, backup lifecycles, and audits.
9. Approving residual risks, recording versions and outcomes.

### 21.2. Never "Roll Back Deletions" Like Code Rollbacks

Once physically deleted, flipping config back to V1 cannot restore data reliably. Migrations therefore need **dry-runs, approval gates, and kill switches**, especially ahead of mass purges.

If premature deletion occurs, incident recovery must assess **obligations, valid surviving copies, integrity, and risks of reviving data no longer permitted**.

### 21.3. Policy Versions and Effective Dates

Changes may apply **from a forward effective date** or cover legacy records under approved assessments. Never assume all new policies act retroactively, nor assume old policies govern legacy records forever.

### 21.4. Backward Compatibility with Old Consumers

An old consumer unfamiliar with V2 labels might ignore expiry or default to `NO_EXPIRY`. Enforce **schema compatibility checks**, phased rollout ordering, and alerts on unsupported versions—never silently "best-effort."

## 22. End-to-End Verification: Accurate Labels Are Insufficient

### 22.1. Four Distinct Evidence Levels

| Level | State proven | Example |
|---|---|---|
| **ASSIGNED** | Label attached | Record carries `retention_label` |
| **RESOLVED** | Policy and trigger properly interpreted | Job calculates candidate expiry using V3 |
| **ENFORCED** | One store executed action | Source DB deleted/restricted per command |
| **VERIFIED** | In-scope stores evidenced | Source, indexes, vendors, exports, backup flows reconciled |

Never report "deleted everywhere" after merely emitting an event, running one job, or dropping one source row.

### 22.2. Test Matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| **Policy lookup** | Valid asset/purpose | Resolves exact label/version/trigger from registry |
| **Missing label** | Producer omitted label | Never keeps forever; raises finding/applies safe rule |
| **Wrong actor** | Client attaches `NO_DELETE` | Cannot bypass authority |
| **Classification vs. retention** | Two `CONFIDENTIAL` records with different purposes | Retention decided independently |
| **Multi-purpose** | Purpose A ends, B stays valid | No blind wipe; stops using for A |
| **Trigger semantics** | Event time differs from ingest time | Deadline follows approved trigger |
| **Missing trigger** | Case still open | `PENDING_TRIGGER/REVIEW`; never invents date |
| **Backdated event** | Trigger recorded late | Evaluates by version/authority, not blindly |
| **Out-of-order** | V13 arrives, then V12 retries | Never rolls back lifecycle state |
| **Duplicate event** | Same event re-sent | Idempotent handling |
| **Policy migration** | V1 → V2 | Dry-run, record classification, legacy decisions |
| **Field-level retention** | Only one field ends purpose | Minimizes/deletes field cleanly; keeps obligated portion |
| **Approved hold** | Scoped hold | Blocks specified action, tightens permissions |
| **Spoofed hold** | Unauthorized service emits hold | Rejected and audited |
| **Released hold** | Hold terminates | Re-evaluates without auto-granting fresh cycle |
| **Deletion request** | Valid scoped request | Verifies and handles in-scope targets |
| **Search/cache** | Source record processed | Indexes/caches stop serving stale data |
| **Queue/DLQ** | Old event replays | Does not resurrect expired/deleted data |
| **Log/trace** | Error payload carries synthetic marker | Zero raw PII in observability |
| **Exports** | Expired file/stale link | Downloads denied per policy |
| **Partner recipients** | Vendor processes lifecycle request | Ack/exceptions recorded per contract |
| **Backup restore** | Snapshot holds deleted record | Reconciles before serving |
| **Staging/test** | QA retention job runs | Synthetic data, zero production keys |
| **Bulk job failure** | One target times out | Retries, `PARTIAL` status, never false verified |
| **Unauthorized export** | Viewer hits raw download API | Field/row/purpose authorization holds |
| **Audit integrity** | User attempts altering deletion outcomes | Audit permissions/integrity block or detect |
| **Metrics privacy** | Failed job reports metrics | Metric labels exclude emails/phones/customer IDs |

### 22.3. Evidence to Record

Execution records should capture:

- `job_ref`, `asset_ref`, `policy_id`, `policy_version`.
- `trigger_ref`, time/partition scope, and appropriate record counts.
- `action`, `target_asset_ref`, `outcome`, `error_code`.
- `attempt`, `started_at`, `completed_at`.
- `hold/review reference` if any, owner, authority.
- `verification_state` and pending targets.
- `schema_version`, runbook, environment.

Never log full user lists, addresses, or payloads as "proof" when safe metadata/fixtures suffice.

## 23. Operational Metrics and Alerts

| Metric | Question answered | Notes |
|---|---|---|
| `label_coverage` | % mandatory assets carrying valid labels? | Labels alone do not guarantee enforcement |
| `policy_version_skew` | Which consumers still run outdated versions? | Track by schema/asset scope |
| `missing_trigger_age` | Records stuck lacking anchors too long? | Never put raw PII in metric labels |
| `expiry_backlog` | Unprocessed due candidates? | Separate holds, reviews, technical failures |
| `deletion_completion_rate` | Mandatory targets confirmed? | Never count emitted events as finished |
| `partial_deletion_age` | Which copies remain pending? | Track owners, retries, escalations |
| `vendor_ack_latency` | How fast do partners respond to lifecycles? | ACKs alone do not prove erasure unverified |
| `stale_copy_findings` | Copies sitting outside inventory/retention? | Weigh impact, not just raw counts |
| `hold_scope_size` | How many assets sit under exceptions? | Prevent oversized blanket holds |
| `restore_reappearance_findings` | Did expired records return post-restore? | Test regularly in isolated zones |
| `retention_change_risk` | Could policy migration delete early/late? | Require dry-runs and approvals |
| `log_raw_payload_findings` | Sensitive payloads leaking into logs? | Keep raw values out of reports |

### 23.1. Never Optimize Metrics to Mask Problems

100% `label_coverage` while DLQs and archives lack retention means **no substantive synchronization**. A "99% deletion completed" metric still requires checking **what data makes up the remaining 1%, where it lives, why it stalled, and whom it impacts**.

### 23.2. Prioritize Findings by Impact

Copies holding bulk personal addresses/locations, token mappings, or secrets pose far greater risk than minor metadata summaries. Prioritize by **classification, identifiability, recipients, copy count, age, accessibility, and remediability**.

## 24. Case Study: Delivery Data and Reporting Lifecycle

### 24.1. Hypothetical System

An e-commerce platform operates:

- **Order DB:** order ID, customer, status, delivery contact.
- **Shipping Worker:** creates shipments, pushes events to Carrier A.
- **Carrier A:** holds data needed for delivery.
- **Analytics Warehouse:** computes delivery success rates.
- **Support System:** handles post-delivery cases.
- **Logs/APM:** monitors errors.
- **Cache, Queue, DLQ:** operational support.
- **Object Storage:** CSV exports and backups.
- **Staging:** integration testing.

Figures and durations below are **illustrative lesson rules**, not real policies or laws.

### 24.2. Multiple Purposes, Multiple Lifecycles

| Purpose | Needed fields/dataset | Sample label | Trigger and handling |
|---|---|---|---|
| **Fulfillment** | Name/address/contact for active orders | `SHIPMENT_CONTACT_LIFECYCLE` | Per delivery workflow and approved schedule |
| **Operations metrics** | Carrier ID, period, counts, statuses | `DELIVERY_AGGREGATE_LIFECYCLE` | Per reporting needs, minimizing identifiability |
| **Support cases** | Specific case data and needed evidence | `SUPPORT_CASE_LIFECYCLE` | Per case states/conditions |
| **Debug/observability** | Error codes, durations, minimal request refs | `OPS_LOG_LIFECYCLE` | Log event triggers and observability duration |
| **Backup/recovery** | Snapshots needed for recovery | `RECOVERY_COPY_LIFECYCLE` | Per recovery plan and restore reconciliation |

There is no rule requiring all labels above to share one duration; what matters is knowing **which data remains permitted where and why**.

### 24.3. Hypothetical Incident

An order finished delivery and operational contact data reached expiry under active policy. The main system sets `READY_FOR_EXPIRY`, yet:

1. Shipping Cache retains old copies.
2. Retry queues hold messages with raw phones/addresses.
3. Log collectors indexed raw requests from an earlier app release.
4. Carrier A exported CSVs and kept downloaded copies.
5. Warehouse dashboards use only aggregates while the raw zone keeps full profiles.
6. Backups retain recovery snapshots.
7. Staging holds a production dump taken prior to the policy update.

Deleting the row in Shipping DB and marking `VERIFIED` **misrepresents the true copy footprint**.

### 24.4. Minimization-Aligned Redesign

- **Source:** calculate retention from authoritative events and policy versions, never `updated_at`.
- **Cache/queues:** separate temp TTLs plus invalidation/replay guards on expired records.
- **Logs:** reduce payloads at origin so collectors never receive contact details.
- **Warehouse:** use projections/aggregates; raw zones carry dedicated purposes, owners, and limits.
- **Carrier:** contractual/endpoint lifecycles and metadata acknowledgments; limit onward uses.
- **Exports:** expiring links, field/row limits, managed objects and downloaded-copy tracking.
- **Backups:** recovery policies and restore reconciliation reapplying corrections/deletions.
- **Staging:** switch to synthetic data; govern cleanup of legacy copies.
- **Audits:** log target counts and outcomes, never lists of addresses/phones.

### 24.5. Map of Processing Points

```mermaid
flowchart TD
    O[(Order DB)] --> S[Shipping Projection]
    S --> C[Carrier API]
    S --> Q[(Queue / DLQ)]
    O --> W[Analytics Aggregator]
    W --> A[(Warehouse Metrics)]
    O --> P[(Support Case Store)]
    O --> B[(Backup Snapshot)]
    O --> T[Synthetic Test Generation]
    S --> L[(Operational Logs)]
    R[(Retention Policy Registry)] --> J[Lifecycle Orchestrator]
    J --> O
    J --> Q
    J --> C
    J --> A
    J --> P
    J --> B
    J --> L
    J --> X[(Export Register)]
```

This diagram does not imply the orchestrator has automatic rights to **delete everything**. Every adapter validates scope, authority, holds, actions, and contracts; some targets support only **notices/acknowledgments or reconciliation** rather than direct wipes.

### 24.6. Illustrative Operational Statuses

| Target | Initial state | Action | Required evidence |
|---|---|---|---|
| Shipping DB | `READY_FOR_EXPIRY` | Policy check and delete eligible items | Version, job result, authorized sample verification |
| Cache | `STALE_COPY` | Invalidate in-scope keys | Key absence/expiry check |
| Queue/DLQ | `PENDING_REPLAY` | TTL, purge, or replay guard | Broker/consumer verification |
| Raw event warehouse | `OVER_RETENTION_REVIEW` | Assess raw necessity and lifecycle | Dataset policy/version, storage check |
| Carrier export | `REQUEST_SENT` | Process per contract/exceptions | Ack + feasible verification steps |
| Operational logs | `RAW_FINDING` | Fix logger; clean old backlog | Collector/index/archive check |
| Backup | `SNAPSHOT_CONTAINS_OLD_DATA` | Follow schedule and restore reconciliation | Backup policy and restore test |
| Staging | `UNAPPROVED_COPY` | Quarantine/handle per policy | Environment/asset verification |

### 24.7. Target Outcome

Not just "source record deleted," but a **per-target lifecycle picture**:

```json
{
  "lifecycle_job_ref": "JOB-TEST-021",
  "policy_ref": "RET-SHIPMENT-CONTACT",
  "policy_version": 3,
  "asset_ref": "shipping.shipment_contact",
  "record_scope": "AUTHORIZED_TEST_SCOPE",
  "completed_targets": 4,
  "pending_targets": 2,
  "exception_targets": 1,
  "overall_state": "PARTIAL_VERIFICATION"
}
```

**Simulated numbers.** While pending/exception targets remain, never report completion everywhere.

## 25. Practical Exercise: Syncing Retention Labels Across Four Systems

**Scenario:** A Spring Boot app collects delivery contacts, emits events to Kafka, builds BI aggregates, and sends minimal payloads to Carrier B. Log collectors occasionally capture raw error requests. Test data periodically clones production. A new Policy Registry defines labels for contacts and metrics, yet some services run legacy labels while backups keep historical snapshots.

### 25.1. Tasks

1. Write separate **purpose statements** for fulfillment, BI analytics, operational logs, and backup/restore.
2. Build an **inventory** spanning tables/fields/events/consumers/logs/indexes/exports/backups/testing, flagging direct/indirect identifiers.
3. Distinguish **classification labels** from **retention labels**, explaining why `RESTRICTED` alone cannot set one duration.
4. Propose a **policy registry schema** with ID, version, data category, scope, trigger, rule, expiry action, holds, owner, and verification.
5. Select proper label granularity (table/partition/row/field/event/object) and explain trade-offs.
6. Define exact triggers for delivery data, raw analytics, and logs, plus handling when triggers are missing.
7. Draw a **DFD** marking label propagation across APIs, CDC/events, queues/DLQs, BI, exports, vendors, backups, and staging.
8. Design **conflict resolution between V1/V2** without "latest write wins" or silent extension.
9. Describe a **hypothetical legal hold** on a specific shipment: scope, permissions, deletion pause, and release.
10. Design a **state machine** from active to verified including partial/pending/exception.
11. Write job pseudocode selecting candidates, checking holds, and requesting narrow-scoped deletion—never deleting straight from `expires_at`.
12. Propose **legacy backlog handling** across logs, raw warehouses, exports, vendors, and staging.
13. Write at least **twelve test cases** covering missing triggers, spoofed labels, multi-purpose, out-of-order CDC, legal holds, retries, restores, and schema migrations.
14. Propose operational metrics catching unsynchronized copies without creating PII metric labels.
15. Write a sample report stating verified targets, pending targets, owners, and residual risks.

### 25.2. Guided Hints

**Purposes:** Fulfillment needs contact fields for assigned orders; BI likely needs only counts/stats without raw contacts; logs need only error codes and request refs; backups serve recovery per dedicated policies.

**Condensed matrix:**

| Asset | Proposed label/anchor needing vetting | Action |
|---|---|---|
| Shipping contact | Delivery-workflow label and approved trigger | Stop use/delete unneeded data per policy |
| Kafka messages | Temporary TTLs and replay guards | Never replay expired-permission raw data |
| BI raw zone | Analytics purpose and identifiable scope | Minimize raw/aggregate and enforce expiry |
| BI aggregates | Separate policy if criteria met | Check re-identification, permissions, lifecycles |
| App logs | Operational log policy | Zero raw payloads; clean historical indexes/archives |
| Carrier exports | Recipient-specific lifecycle | Onward-use limits, acks, offboarding |
| Backups | Recovery policy | Retention/restore reconciliation |
| Staging | Synthetic fixture policy | Avoid production copies; clean legacy exceptions |

**No "correct day count" exists to fill in** without vetted purposes and obligations. The exercise focuses on **semantic precision and per-asset policy enforcement**.

### 25.3. Key Scenario Test

```text
Given:
  A synthetic shipment SHIP-TEST-007.
  Contact data carries policy V3.
  Shipping workflow emits terminal trigger at source version 12.
  An old consumer understands only policy V2.
  Carrier holds an export and backups contain earlier snapshots.
  A hold request arrives from an unauthorized service.

When:
  V12 processes and a V11 retry arrives afterward;
  lifecycle job evaluates due states across targets.

Then:
  V11 never rolls back policy/triggers;
  spoofed hold is rejected;
  V2 consumer flags STALE_VERSION/NEEDS_REVIEW;
  no physical deletion runs on unverified metadata;
  no automatic retention extension occurs from creating a new export;
  logs and metrics contain zero raw contact values;
  job marks VERIFIED solely for genuinely verified targets;
  backup restores never bring expired data into normal serving.
```

### 25.4. Self-Assessment Criteria

A strong solution:

- Clearly separates **labels, policies, triggers, states, holds, and deletion execution**.
- Enforces **authority, versioning, and conflict resolution** to block drift/overwrites.
- Gives every copy an **owner, purpose, retention/deletion path, and verification**.
- Chooses not to collect/store/aggregate instead of just adding more labels.
- Tests across **sources, consumers, error/retry paths, logs, vendors, backups, and staging**.
- Never injects fabricated laws or unverified day counts into designs.

## 26. Common Mistakes

| Mistake | Why risky? | Proper handling |
|---|---|---|
| "`RESTRICTED` means keep 30 days." | Confuses classification with retention | Map by purpose/asset and authoritative schedules |
| "Labeled means properly deleted." | Metadata does not self-enforce | Track execution/verification state |
| "All copies keep the same days." | Purposes and asset types differ | Sync decisions/lifecycles, not identical durations |
| "New copies get a fresh full cycle." | Auto-extends unneeded data | Preserve policy context unless independent purpose exists |
| "Latest write always wins." | Stale retries or unauthorized producers | Enforce source/version/purpose authority |
| "Client sent `hold=true`, so hold." | Bypasses workflow; indefinite keep | Authoritative hold registry, scope, and reviews |
| "Missing trigger means keep forever." | Leaves records stranded | Aging alerts on pending triggers and owners |
| "Keep longest to be safe." | Over-retention and purpose creep | Separate access, purposes, and conflict reviews |
| "Delete immediately at `expires_at`." | Holds, obligations, or stale policies may apply | Eligibility checks and approved enforcement |
| "Soft delete equals physical delete." | Data persists in DBs/indexes/backups | Explicit states and verification |
| "Delete event emitted means all wiped." | Retries, DLQs, vendors, backups remain | Acks + per-target verification |
| "Encrypted backups can stay forever." | Expands copy surface and stale restores | Recovery policies and retention |
| "Delete by wiping shared keys." | Destroys still-obligated records | Key scoping and crypto-erasure vetting |
| "Pseudonymized equals anonymous." | Re-identifiable via mappings/events | Classify and retain per real linkability |
| "Aggregates are always public." | Small groups and joins leak identity | Privacy review prior to downgrading |
| "One raw lake serves every purpose." | Over-collects, over-keeps, over-shares | Projections and purpose-specific datasets |
| "Vendor got header so vendor will delete." | Zero downstream proof | Contracts, owners, lifecycle acks |
| "Revoking API key clears vendor copies." | Files/caches/backups remain | Offboarding and legacy-copy checks |
| "DEBUG logs with contacts are fine." | Creates sensitive copies in collectors | Structured logging, field allowlists |
| "Policy edits spare old records." | Triggers/versions shift and risk mis-deletion | Migration dry-runs and legacy rules |
| "Test staging with email-masked prod dumps." | Remaining fields still link people | Synthetic data and vetted exceptions |
| "Backup restores skip deletion checks." | Resurrects expired data | Restore reconciliation |
| "Shorter retention is always better." | Destroys obligated/needed records | Vet purposes and obligations |
| "100% label coverage equals full compliance." | Unproven enforcement/verification on copies | Track lifecycle outcomes |
| "Can't delete single rows in backup so ignore." | Leaves recovery exposure unmanaged | Governed exceptions/retention/restore controls |
| "Global rules need no owners." | Nobody resolves conflicts | Clear business/technical/security governance |

## 27. Retention Label Synchronization Checklist

- [ ] Purposes, data categories, classifications, and retention rationales documented per asset.
- [ ] Retention labels, sensitivity labels, access policies, holds, and deletion states separated.
- [ ] Policy registry tracks ID/version, owner, effective date, trigger, and expiry action.
- [ ] Durations never derived solely from classification or source names.
- [ ] Appropriate label granularity selected across tables/partitions/rows/fields/events/objects.
- [ ] Triggers, timezones, effective timestamps, and missing-trigger states defined.
- [ ] Multi-purpose records analyzed to prevent wrong deletion or out-of-purpose reuse.
- [ ] Label inheritance/transformation rules defined for projections, aggregates, pseudonymization, exports.
- [ ] Retention never extends just from ETL runs, retries, cache refreshes, or new copies.
- [ ] Policy/hold/expiry claims verify origin and authority; client claims distrusted.
- [ ] Versioning, source ordering, idempotency, and V1/V2/consumer conflict resolution enforced.
- [ ] Safe degradation when policy registries fail or metadata is missing/unknown.
- [ ] Holds carry clear scope, authorized approvers, reviews, and release/re-evaluation workflows.
- [ ] State machines separate eligible, held, deletion requested, partial, and verified.
- [ ] Concurrency/TOCTOU checks run right before irreversible deletion.
- [ ] SQL/batch/partition expiries bound scope, cap volume, and verify outcomes.
- [ ] APIs/events/CDC carry minimal metadata without raw PII/secrets outside purpose.
- [ ] Logs, traces, collectors, SDKs, queues/DLQs, caches, and search indexes carry dedicated lifecycles/owners.
- [ ] Raw zones/warehouses, aggregates, and pseudonymized sets evaluated independently.
- [ ] Exports/vendors enforce purpose, recipients, permitted uses, retention, onward sharing, and offboarding.
- [ ] Backups enforce permissions, schedules, key lifecycles, and restore reconciliation.
- [ ] Staging/testing defaults to synthetic data instead of routine production clones.
- [ ] Historical data and policy migrations undergo dry-runs, approvals, legacy rules, and testing.
- [ ] Rectification/deletion requests align with applicable conditions and exceptions.
- [ ] Acknowledgments and verification track mandatory targets; emitted jobs never count as done.
- [ ] Audits/evidence capture minimal metadata without cloning raw customer data.
- [ ] Monitoring tracks label coverage, policy skew, pending triggers, backlogs, partials, vendor acks, restore findings.
- [ ] Tests cover happy paths, wrong authority, missing metadata, spoofed holds, out-of-order events, retries, restores.
- [ ] Risk owners, control owners, reviewers, finding states, and change-review triggers defined.
- [ ] Never claim academic perfection, universal legal compliance, or erased backups without verification.

**Remember:** **Retention label synchronization means syncing retention decisions and lifecycle states everywhere data actually lives—not copying a label string across systems.** Labels must bind **purpose, data category/classification, policy version, triggers, permissions, exceptions, and end actions**. Good designs **avoid creating unneeded copies**, avoid keeping too long or deleting too soon, and enforce **per-location verification** across databases, caches, events, logs, exports, vendors, backups/restores, and staging/testing.
