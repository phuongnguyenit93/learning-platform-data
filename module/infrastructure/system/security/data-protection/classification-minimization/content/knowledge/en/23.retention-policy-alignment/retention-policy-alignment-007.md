# Archive Rule — Designing Data Archival Rules Aligned with Lifecycle and Retention Policies

## 1. What Is an Archive Rule and Why Is It Needed?

An **archive rule** specifies **when data leaves the active processing zone** to move into a **lower-access storage zone (archive)**, which data moves, where it is stored, access permissions, protection levels, retention duration, exceptions, and end-of-lifecycle disposition.

Within the **Retention Policy Alignment** chapter, an archive rule is not a trick to move old files to another folder to save money. It must be aligned with:

- **Processing purpose:** is data access still needed for active day-to-day operations?
- **Classification:** how sensitive is the data, even while cold?
- **Obligations and retention:** is there a valid basis to keep it, for how long, and until which milestone?
- **Access controls:** who may query active data vs. who may retrieve/read archived data?
- **Data minimization:** must the full record and all fields be kept, or can it be aggregated, restricted, or stripped of excess?
- **Data maps and lineage:** do copies remain in DBs, object storage, queues, indexes, BI, logs, QA, backups, or vendors?
- **Deletion and restore:** when due, how is it deleted/restricted, and how are deleted records kept from reappearing after recovery?

For instance, a delivered order may not need to sit forever in business tables serving daily APIs. However, certain transaction details may require retention for reconciliation or dispute handling under applicable policies/obligations. The right decision may be **splitting out required data** into a restricted archive for a defined duration while deleting temporary data whose purpose ended—rather than "archiving the whole order entity" just because it is convenient.

**Archiving does not mean deleted.** If an archive still stores a readable copy of a record, that data still exists, still requires controls, and may still fall under valid deletion/restriction requests.

### Learning Objectives

After this lesson, learners can:

1. Distinguish archive, active storage, backup, replica, log, snapshot, cold tier, and deletion.
2. Define archive triggers by business state, timestamp, purpose, retention, and exceptions.
3. Design archive rules with scope, owners, labels, permissions, destinations, encryption, metadata, and execution schedules.
4. Avoid equating "old data" with "must archive" or assigning retention durations solely by classification label.
5. Implement safe archive pipelines with idempotency, integrity reconciliation, retries, and partial-failure handling.
6. Design view, search, restore, and sharing permissions for archives under least privilege.
7. Coordinate archives with legal holds, erasure/restriction requests, data minimization, and backup restores.
8. Build YAML rules, SQL/pseudocode, test suites, operational metrics, and real-world scenarios.

## 2. Distinguishing Archive, Backup, Replica, Delete, and Retain

These concepts all touch the data lifecycle yet **must never be used interchangeably**.

| Activity | Primary goal | Does data still exist? | Key reminders |
|---|---|---|---|
| **Active storage** | Serve frequent operational tasks | Yes | Enforce access by actor, row, field, purpose |
| **Archive** | Keep infrequently accessed data for a valid reason | Yes | Low-access stores still need classification, ACLs, retention |
| **Backup** | Recover from failures, ransomware, disasters | Yes, usually by version/point-in-time | Not designed for single-record lookups |
| **Replica** | Availability, failover, or read scaling | Yes, typically synchronized | Not an independent historical store for arbitrary recovery |
| **Snapshot** | Capture state at a point in time | Yes | May retain records deleted after snapshot time |
| **Cold storage** | Low-access, cost-optimized storage class | Yes | A storage property, not automatically a valid archive policy |
| **Retention** | Governs duration/scope data is kept under a basis | May span active, archive, or backup | More than a TTL config |
| **Delete/dispose** | End retention/processing appropriately | Depends on per-location verification | Deleting primary does not prove all copies vanished |
| **Restrict processing** | Limit permissions or usage when deletion cannot yet run | Yes | Must never be described as deleted |

An old CSV moved from bucket A to bucket B remains live data. If copy A is not properly cleaned up, the organization now has **two copies**, increasing risk instead of reducing it.

### 2.1. Archives Are Not Automatically Safer Than Active Storage

An archive store may see fewer reads yet suffer from:

- Less frequent patching or monitoring.
- Shared service accounts across multiple teams.
- Encryption keys and access accounts kept active too long.
- Historical data sitting under outdated labels or ACLs.
- Lacking tools to delete per subject or locate all records.
- Restores into broad-access QA environments.

Therefore, **lower access frequency** never means **lower protection obligations**.

## 3. Goals of Archive Rules in Classification and Minimization

Archive rules must balance four objectives simultaneously:

1. **Business continuity and valid obligations:** preserve data needed for lookups, reporting, reconciliation, investigations, or applicable requirements.
2. **Reduce active footprint:** strip unneeded historical data from daily APIs, search, caches, and dashboards.
3. **Shrink access and processing surface:** narrow roles permitted to read historical data instead of exposing everything to operations by default.
4. **Controlled end-of-lifecycle:** never retain archives indefinitely; maintain disposal/restriction schedules and verification evidence.

For example, a commerce platform holds:

~~~text
orders(order_id, tenant_id, customer_id, status,
       order_total, completed_at, delivery_address,
       payment_reference, internal_note)

support_tickets(ticket_id, tenant_id, customer_id,
                status, closed_at, description, attachment_ref)

analytics.order_daily_summary(report_date, tenant_group,
                              orders_count, revenue_total)
~~~

These objects have **distinct purposes, sensitivities, and retention periods**:

- Transaction IDs and payment amounts may be required for reconciliation.
- Delivery addresses and internal notes may not require the same retention window.
- Support attachments may hold free-form data far more sensitive than ticket metadata.
- Aggregated summaries carry separate obligations and risks rather than inheriting per-order rules.
- Erasure/restriction requests may need propagation across multiple systems and aliases.

**Never write a rule like "after 90 days, archive all Confidential data" and consider it complete.** Labels govern safeguards; **retention periods** must rest on purposes, obligations, business events, and applicable conditions.

## 4. Identifying Archive Triggers: Events, Age, State, and Purpose

A valid trigger typically combines **business state** with **an active-retention window**, rather than counting solely from record creation.

| Trigger | Example | Risk if used alone |
|---|---|---|
| **Creation age** | Record created long ago | Long-running open cases get archived prematurely |
| **Business completed** | Order delivered, ticket closed | May still need active access for post-service handling |
| **Last access** | Unqueried for a period | Obligated records rarely queried vs. active unused data |
| **Contract expired** | Contract ended | Reconciliation, disputes, or valid retention may remain |
| **Purpose completed** | Initial purpose ended | Decide deletion vs. separate retention basis; never auto-archive |
| **Operational handoff** | Operations done and transferred to archival mode | Must verify accurate transfer and permissions |
| **Retention milestone** | Policy-defined active-to-archive boundary | Must check exceptions and obligation shifts |
| **Legal/incident hold** | Evidentiary preservation demand | May restrict processing; never archive blindly if retrieval breaks |

### 4.1. Separate "Archive Eligible" from "Retention Eligible"

**Archive eligible** means the data no longer needs to live in active systems serving routine tasks. **Retention eligible** means a valid basis exists to keep the data further. Neither replaces the other.

Example:

~~~text
completed_order = true
active_operational_need = false
valid_retention_basis = false

=> Do not archive as a way to keep longer;
   route to deletion/restriction decision per policy.
~~~

Conversely:

~~~text
completed_order = true
active_operational_need = false
valid_retention_basis = true

=> Consider archiving with minimal field set,
   restricted access, retention window, and evidence.
~~~

If metadata is insufficient to verify the basis or a dispute exists, place in **protected review/quarantine** rather than silently downgrading or deleting.

### 4.2. Timestamps Need Explicit Semantics

- `created_at`: object creation time.
- `completed_at`: business completion time.
- `closed_at`: ticket closure time.
- `last_updated_at`: any field edit, which may not reflect purpose.
- `archived_at`: when archival completed/was verified.
- `retention_start_at`: clock start milestone per policy.
- `retain_until`: expected next handling date—**never means instant delete if valid holds apply**.

Specify timezone/UTC, calendar rules, late-arriving events, and timestamp corrections. Never apply `created_at + N days` across everything without per-type start anchors.

## 5. Linking Retention Policies with Classification, Purpose, and Assets

In practice, an archive rule is a **decision bundle**, not a single time comparison.

| Component | Role | Example questions |
|---|---|---|
| **Asset/data category** | Identifies data kind, beyond table names | Transactions, contacts, attachments, logs, or evidence? |
| **Classification** | Determines protection level | Contains PII, trade secrets, credentials, user details? |
| **Purpose** | Identifies remaining processing needs | Reconciliation, customer care, investigation, reporting? |
| **Business state** | Determines when active serving can stop | Ticket closed with no follow-up tasks open? |
| **Retention rule** | Keep basis, start anchor, deadline | Which approved policy; any exceptions? |
| **Legal/incident hold** | Temporarily hold within authorized scope | Which records, why, who granted/revokes hold? |
| **Recipient/environment** | Storage location and recipient constraints | Same-region archive store and matching role group? |
| **Lineage/copies** | Scope requiring control | What persists in caches, search, BI, vendors, QA, backups? |
| **Disposition action** | End-of-lifecycle decision | Delete, restrict, retain with review, or continue archive? |

### 5.1. One Label Can Pair with Multiple Durations

Multiple Confidential assets can carry distinct retention periods:

- Signed commercial contracts.
- System access logs.
- Aggregated analytics outputs.
- Temporary attachments on closed tickets.

Thus never use classification labels as the **sole key** for retention durations. Labels govern encryption, ACLs, audits, masking, and reviewers, while retention references specific policies tied to purposes and obligations.

### 5.2. One Record Serving Multiple Purposes

If an order record initially supported delivery while part of it remains needed for reconciliation, you need not keep the **entire intact record** until the longest deadline.

Designs can use:

- A reconciliation table/snapshot holding only fields required for the valid purpose.
- Deletion/restriction of delivery fields and notes with no remaining retention basis.
- Scoped original evidence where specific obligations require intact originals.
- Separated read permissions on archived data per purpose.
- Metadata binding sources to every derived output.

**Avoid the false rule: "one remaining purpose justifies keeping all fields."**

## 6. Structure of a Governable Archive Rule

A well-implemented rule specifies:

1. **Rule ID, version, and owner**: accountability, approvals, and change history.
2. **Source/asset scope**: tables, buckets, tenants, record types, and filters.
3. **Business trigger**: states, events, and start timestamps.
4. **Prerequisites**: jobs completed, active ops ended, metadata present.
5. **Retention basis**: policy reference, deadlines, authorized exceptions.
6. **Classification/field plan**: which fields are kept, transformed, masked, deleted, or excluded from archive.
7. **Destination**: store/region/tier matching purpose and trust boundaries.
8. **Access model**: who may search, read, restore, export, delete; break-glass if needed.
9. **Security**: encryption, key management, integrity, logging, isolation.
10. **Archive execution**: idempotency, manifests, checksums, concurrency, error handling.
11. **Source disposition**: when to drop active copies vs. keep tombstones/references.
12. **Downstream handling**: caches, indexes, BI, queues, vendors, logs, backups.
13. **Disposition endpoint**: delete/restrict/hold at expiry—never auto-extend.
14. **Monitoring and tests**: happy paths, failures, delays, retries, restores, holds.
15. **Change reviews**: triggered by new purposes, classifications, schemas, recipients, or obligations.

### 6.1. Logical Rule Expression

~~~text
archive_candidate(record) =
    within_scope(record)
    AND business_activity_completed(record)
    AND no_current_operational_need(record)
    AND approved_retention_requirement_exists(record)
    AND current_policy_version_resolved(record)
    AND archive_destination_approved(record)

archive_decision(record) =
    ARCHIVE if archive_candidate(record)
    REVIEW if metadata_missing_or_conflicting(record)
    KEEP_ACTIVE if continuing_approved_operational_need(record)
    DISPOSITION_REVIEW if no_valid_retention_basis(record)
~~~

This is a **conceptual model**, not automated legal logic. Certain hold exceptions block deletion while permitting or prohibiting physical relocation depending on evidentiary requirements. Always check holds **before irreversible steps**.

## 7. Illustrative Archive Policy YAML Example

The snippet below is a **custom learning DSL**, not directly runnable config for PostgreSQL, S3, Azure Blob, or any commercial tool.

~~~yaml
policy_set:
  id: commerce-data-lifecycle
  version: 2026-11-30-v1
  owner: data-governance
  behavior_when_metadata_missing: hold_for_review
  default_for_unclassified_data: restrict_access_and_review

rules:
  - id: ARC-ORDERS-001
    title: Archive completed order evidence with minimum fields
    source_asset: commerce.orders
    scope:
      business_state_in: [COMPLETED, CLOSED]
      active_operations_finished: true
      tenant_scope: trusted_source_context
    trigger:
      reference_event: operations_completed
      active_window_ref: policies/active-order-window
      event_time_source: business_workflow
    retention:
      basis_ref: policies/order-recordkeeping
      retain_until_from: retention_service
      exception_registry: governance/holds
      expiry_action: disposition_review
    archive_projection:
      allowed_fields:
        - order_ref
        - tenant_ref
        - financial_evidence_ref
        - completed_at
        - recordkeeping_category
      prohibited_without_separate_basis:
        - raw_support_chat
        - deprecated_delivery_debug_payload
        - payment_secret
        - unrelated_customer_profile
    classification:
      resolve_output_label: required
      preserve_source_provenance: true
    destination:
      asset_ref: archive.orders-recordkeeping
      storage_tier: approved_cold_tier
      location_ref: approved_archive_region
      encryption_at_rest: required
      encryption_in_transit: required
    access:
      default: deny
      approved_roles: [records_custodian, authorized_case_reviewer]
      purpose_scoped_access: required
      export_requires_review: true
      audited_restore: true
    execution:
      idempotency_key_fields: [rule_id, source_asset, order_ref, policy_version]
      manifest_required: true
      integrity_verification: required
      source_cleanup_only_after_verified_archive: true
      partial_failure_state: retry_or_manual_review
    lifecycle:
      deletion_verification: required
      restore_gate: reapply_current_policy_and_deletion_decisions
      downstream_copy_register: required

  - id: ARC-TICKET-002
    title: Review closed support ticket before archive
    source_asset: support.tickets
    trigger:
      business_state: CLOSED
      active_window_ref: policies/support-active-window
    prerequisites:
      outstanding_customer_request: false
      unresolved_incident_or_hold: false
      attachment_classification_review: required
    decision:
      if_retention_basis_exists: archive_minimum_approved_evidence
      if_no_retention_basis: disposition_workflow
      if_metadata_uncertain: hold_for_review
    destination:
      asset_ref: archive.support-evidence
      access_model: case_scoped
    lifecycle:
      retention_ref: policies/support-evidence
      raw_attachment_review: required
      deletion_reconciliation: required
~~~

### 7.1. Three Commonly Misunderstood Points

- `active_window_ref` is a **policy reference**, not an arbitrary made-up duration. Implement it only when the owner defines the active window by purpose.
- `expiry_action: disposition_review` requires **making a decision** at expiry; it does not prove all data auto-deletes on time. Where policy permits automated deletion, rules require explicit conditions, hold checks, execution, and verification.
- `archive_projection.allowed_fields` does not unilaterally legitimize keeping those fields. Fields must be approved by record type and purpose; if retention requires keeping intact vouchers, design restricted access rather than quietly stripping fields and corrupting evidence.

### 7.2. Rule Versions Are Part of Evidence

When archiving a record, log the **policy version and rule ID applied**, along with check outcomes. If policies change later, distinguish:

- The archival decision made at execution time.
- The policy active today.
- Conditions governing existing archive copies.
- Obligations/exceptions requiring re-evaluation.

Never rewrite history to pretend older archives followed newer rules.

## 8. Archive Architecture: Data, Metadata, and Trust Boundaries

A safe archival flow looks like:

~~~mermaid
flowchart TD
  A["Business lifecycle event / scheduled sweep"] --> B["Eligibility evaluator<br/>state, purpose, retention"]
  P["Trusted policy registry<br/>version + deadlines + holds"] --> B
  L["Classification registry + lineage"] --> B
  B --> C{"Decision"}
  C -->|"KEEP_ACTIVE"| D["Remain active under existing policy"]
  C -->|"REVIEW"| E["Quarantine / manual review<br/>without expanding access"]
  C -->|"ARCHIVE"| F["Projection or evidence package<br/>minimum approved data"]
  F --> G["Write archive staging<br/>idempotent + protected"]
  G --> H["Verify integrity, count,<br/>manifest and access"]
  H --> I{"Verification"}
  I -->|"Failed"| J["Retry / incident queue<br/>no premature source deletion"]
  I -->|"Passed"| K["Commit archive state<br/>registry + lineage"]
  K --> M["Source disposition<br/>cache/index/downstream reconciliation"]
  M --> N["Retention and hold monitoring"]
  N --> O{"Due for final disposition?"}
  O -->|"No"| N
  O -->|"Yes"| Q["Review holds / duties<br/>delete or restrict"]
  Q --> R["Verify all relevant destinations<br/>audit result"]
~~~

**Critical guardrail:** never delete the source before required archive writes succeed and are **verified**, unless real policy specifies independent deletion with no retention reason. Also prevent writing duplicate archive packages across job retries.

### 8.1. Metadata and Manifests

An archived package needs metadata for traceability and lifecycle management:

~~~yaml
archive_manifest:
  archive_id: ARC-2026-0042
  source_asset_ref: commerce.orders
  source_record_refs:
    - opaque-order-42
  source_label: confidential
  effective_output_label: confidential
  purpose_ref: order_recordkeeping
  rule_id: ARC-ORDERS-001
  policy_version: 2026-11-30-v1
  classification_version: classification-v4
  destination_ref: archive.orders-recordkeeping
  archive_state: verified
  archived_at: 2026-11-30T08:15:00Z
  integrity:
    algorithm: SHA-256
    digest_ref: protected-integrity-record-014
  retention:
    basis_ref: policies/order-recordkeeping
    retain_until_ref: retention-service/opaque-deadline-42
    hold_status: checked
  lifecycle:
    source_disposition: pending_verification
    downstream_reconciliation: pending
    deletion_status: not_yet_due
  ownership:
    data_owner: commerce-data-owner
    archive_custodian: records-operations
~~~

Values above are simulated. `digest_ref` points to a protected integrity record; **a hash does not prove business correctness**, nor should predictable data digests be published openly as fingerprints.

### 8.2. Metadata Still Requires Protection

`opaque-order-42`, retention dates, or contract names can indirectly link to customers. Manifests, indexes, and audits need classification, permissions, retention, and export checks. **Never log full records/archive payloads** just to have "proof."

### 8.3. Archive Storage Differs from Active Storage

You may use separate buckets, historical databases, records-management stores, or long-term storage services, evaluating:

- Segregated access controls, IAM, and service identities.
- Geographic region and provider boundaries.
- Key management, key backups, and rotation/revocation.
- Searchability by alias, tenant, or subject for valid requests.
- Immutability vs. update/delete capabilities per real obligations.
- Retrieval latency, SLAs, costs, and recoverability.
- Auditing of reads, exports, and restores.
- Secondary copies generated by the provider or archive service.

## 9. Minimization Before Archiving: Never Copy Everything Out of Convenience

A common mistake is dumping an entire source table into cold storage unfiltered when only a slice is needed for reconciliation.

### 9.1. Data Necessity by Retention Purpose

Suppose an order record contains:

~~~text
order_id, tenant_id, customer_id,
buyer_name, email, phone, delivery_address,
order_total, payment_reference,
created_at, completed_at, support_note,
delivery_debug_trace
~~~

An archive for financial reconciliation **might** need only:

- Transaction reference and tenant per policy.
- Amounts, currency, completion timestamp, and required status fields.
- Evidentiary or reconciliation references per obligations.
- Policy/manifest metadata ensuring authorized retrieval.

It does not automatically need:

- Full raw request/response bodies.
- Delivery debug traces.
- Phone numbers and street addresses if they serve no retention purpose.
- Secret keys, payment tokens, or authentication credentials.
- Unrelated support chats.

However, if a specific obligation requires **original voucher integrity**, editing or stripping evidence may be improper. In that case, **retain the exact mandatory artifact under tight access** rather than "minimizing" in ways that falsify or break evidence.

### 9.2. Archive Projections and Derived Data

Even a reduced-field output needs assessment for:

- Joinability via `order_ref` or `customer_ref`.
- Sensitivity of remaining fields.
- Permitted recipients and specific purposes.
- Ability to locate and delete records belonging to an individual.
- Fields needed for integrity or foreign-key relationships.
- Whether the derived dataset's retention is independent of the source.

**Masking, pseudonymization, compression, and encryption do not automatically make an archive anonymous or exempt from retention.**

### 9.3. Keep References Instead of Raw Payloads Where Feasible

If a reconciliation record only needs evidence already retained in an authorized vault, the archive can store **a reference + minimal metadata** instead of copying the full evidence again. Verify that the source survives for the required duration, remains retrievable when needed, and that references do not act as uncontrolled access bypasses.

## 10. Archive State Machine and Transitions

A state machine prevents confusing "archival started" with "archival verified."

~~~text
ACTIVE
  -> ARCHIVE_ELIGIBLE
  -> ARCHIVE_QUEUED
  -> ARCHIVE_IN_PROGRESS
  -> ARCHIVE_WRITTEN
  -> ARCHIVE_VERIFIED
  -> ACTIVE_DISPOSITION_PENDING
  -> ARCHIVED
  -> RETENTION_DUE
  -> DISPOSITION_IN_PROGRESS
  -> DISPOSED_VERIFIED

Other branches:
  -> REVIEW_REQUIRED
  -> ARCHIVE_FAILED_RETRYABLE
  -> ARCHIVE_FAILED_MANUAL
  -> HOLD_OR_RESTRICTION_ACTIVE
  -> RESTORE_PENDING_APPROVAL
~~~

### 10.1. States Must Be Honest

| State | What may be concluded | What must not be concluded |
|---|---|---|
| `ARCHIVE_QUEUED` | Processing was requested | Archive safely exists |
| `ARCHIVE_WRITTEN` | Object/record was written | Integrity, permissions, and lifecycle are verified |
| `ARCHIVE_VERIFIED` | Specified verification checks passed | Active copy has been deleted |
| `ARCHIVED` | Transition to archive met defined criteria | All other copies have been deleted |
| `RETENTION_DUE` | Reached next handling milestone | Holds/exceptions may be ignored |
| `DISPOSED_VERIFIED` | In-scope targets verified per policy | Zero unknown copies exist anywhere |
| `HOLD_OR_RESTRICTION_ACTIVE` | Authorized hold/restriction applies | Broadened read access is allowed |

### 10.2. Idempotency and Concurrency

Archive jobs can rerun after timeouts or network drops. Build idempotency keys from rule, version, asset, and business identity—never `NOW()` per run.

If a ticket reopens while an archive job runs, verify **record version/business state** before committing. A stale snapshot must never delete active data that returned to active use.

Use optimistic locking or transactional outbox patterns as appropriate:

~~~text
archive_operation_key =
    (rule_id, source_asset_ref, source_record_ref,
     qualifying_state_version, archive_policy_version)
~~~

Not every version bump warrants creating a brand-new archive copy; define how **revisions** are stored to avoid proliferation.

## 11. SQL Example: Selecting Archive Candidates

Suppose the system has a `support_tickets` table:

~~~sql
CREATE TABLE support_tickets (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL,
    closed_at TIMESTAMPTZ,
    last_business_change_at TIMESTAMPTZ NOT NULL,
    record_version BIGINT NOT NULL DEFAULT 1,
    archive_state TEXT NOT NULL DEFAULT 'ACTIVE',
    retention_policy_ref TEXT,
    archive_hold BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

Locate **candidate** closed tickets past the approved active window, using parameters supplied by the retention system:

~~~sql
SELECT
    id, tenant_id, record_version,
    closed_at, retention_policy_ref
FROM support_tickets
WHERE status = 'CLOSED'
  AND archive_state = 'ACTIVE'
  AND closed_at IS NOT NULL
  AND closed_at < :approved_active_cutoff
  AND retention_policy_ref IS NOT NULL
  AND archive_hold = FALSE
ORDER BY closed_at, id
LIMIT :batch_size;
~~~

**This is only candidate selection, not the full archive decision.** `archive_hold = FALSE` on the row does not replace authoritative hold/exception registries; holds may reside in a separate store, apply at case scope, or appear after the query. Before irreversible actions, **revalidate conditions and permissions**.

### 11.1. Why Not `created_at < cutoff`?

An old ticket could be reopened, under investigation, or awaiting follow-up. `closed_at` reflects business state far better, yet still requires checking reopens, grace periods, review statuses, and exact retention conditions.

### 11.2. Small Batches and Keyset Pagination

Scanning huge tables via `OFFSET` is expensive and risks skipping or repeating rows when data shifts mid-scan. Prefer **keyset pagination** on stable cursors, partition by tenant/asset, and audit progress.

Choose batch sizes based on performance, lock contention, and recoverability; never assume one fixed constant fits all tables.

### 11.3. Never Run Immediate `DELETE` from Candidate Queries

Never write:

~~~sql
-- DO NOT EXECUTE as an "archive policy"
DELETE FROM support_tickets
WHERE closed_at < :approved_active_cutoff;
~~~

This query proves neither that the archive was written, retention is valid, holds were checked, relationships were handled, nor other targets were verified. If active copies should be deleted, that is a **separate step after archive verification**, or a different disposition workflow when no retention is needed.

## 12. Pseudocode for a Retry-Safe Archive Worker

Application implementations can split into two phases: **prepare/write/verify** and **commit source disposition**.

~~~text
function archiveCandidate(candidateRef, actorContext):
    requireServiceIdentity(actorContext, "archive-worker")

    current = loadSourceWithVersion(candidateRef)
    policy = resolveEffectiveRetentionPolicy(current)
    label = resolveEffectiveClassification(current)
    hold = resolveCurrentHoldsAndExceptions(current)

    decision = evaluateArchiveEligibility(
        businessState=current.state,
        purpose=current.purpose,
        currentVersion=current.version,
        retention=policy,
        label=label,
        hold=hold
    )

    if decision == KEEP_ACTIVE:
        return recordDecisionMetadata("keep_active")

    if decision == REVIEW_REQUIRED:
        return enqueueRestrictedReview(candidateRef)

    if decision != ARCHIVE:
        return routeToDispositionReview(candidateRef)

    opKey = deriveStableArchiveOperationKey(
        current.assetRef, current.id, current.version,
        policy.ruleId, policy.version
    )

    plan = buildMinimumApprovedArchiveProjection(
        current, policy, label
    )

    writeResult = writeArchiveIdempotently(
        key=opKey,
        destination=policy.archiveDestination,
        encryptedContent=plan.content,
        protectedManifest=plan.manifest
    )

    if not verifyArchiveWrite(writeResult, plan):
        markRetryableFailureWithoutDeletingSource(opKey)
        return

    transaction:
        latest = reloadSourceForUpdate(candidateRef)
        require(latest.version == current.version)
        requireStillEligible(latest, resolveCurrentHoldsAndExceptions(latest))
        markArchiveVerified(latest, writeResult.manifestRef)
        recordOutboxForSourceDispositionAndReconciliation(latest)

    return "ARCHIVE_VERIFIED_PENDING_SOURCE_DISPOSITION"
~~~

### 12.1. Implementation Notes

- Never hand raw source data to clients to self-assert labels/retention.
- `writeArchiveIdempotently` must prevent duplicate writes across retries or network timeouts.
- `verifyArchiveWrite` must check **contents, record counts, integrity, access configs, destination, and manifest** within feasible bounds.
- Checksums verify byte consistency under an algorithm, not business accuracy.
- If the source changes after writing the archive yet before committing, clean up the **orphan archive artifact** per workflow; never delete a modified source version.
- When archives live in object storage and metadata in a DB, never assume **an atomic transaction spans both**. Use outboxes, reconciliation, and `pending` states.
- Never write plaintext, raw PII, or encryption keys into archive worker logs.
- Active source deletion/restriction and downstream cleanup must run **separately with verification evidence**—archiving is never deletion.

## 13. Integrity, Immutability, and Long-Term Retrievability

Archives may need to preserve unaltered evidence that remains readable long-term. Design controls for:

| Control | Purpose | Limitations |
|---|---|---|
| **Checksums/digests** | Detect byte tampering | Does not verify source business correctness; hashes themselves need protection |
| **Signatures** | Verify origin/integrity per signing scheme | Key management, algorithms, certificate lifecycles |
| **Write-once / immutability** | Prevent unauthorized edits/deletes during approved window | Can conflict with valid erasure requests if misapplied |
| **Encryption at rest/in transit** | Reduce risk of unauthorized reads | Does not replace access control or minimization |
| **Metadata/versioning** | Trace sources and applied policies | Metadata also needs classification and retention |
| **Periodic integrity checks** | Detect bit rot in long-term storage | Needs a remediation plan if corruption is found |
| **Format preservation/migration** | Keep data readable over time | Migrations can spawn extra copies requiring management |
| **Restore testing** | Prove retrieval and recovery when needed | Never restore into broad-access environments |

### 13.1. Object Lock and Legal Holds Cannot Be Enabled Blindly

WORM/Object Lock suits certain retention obligations, yet blocking all edits/deletions for fixed windows can collide with **processing or erasure requests** if data types and retention bases were misclassified. Before enabling retention locks:

- Identify which records genuinely require immutability.
- Separate unneeded data out of immutable packages where possible.
- Verify authority to place/remove holds or extend periods.
- Address subject-data reconciliation in immutable copies.
- Evaluate lifecycle actions once locks expire.
- Verify provider versioning, behavior, and technical constraints.

Never use WORM as an excuse to retain all personal data indefinitely.

### 13.2. Long-Term Archive Formats Also Have Lifecycles

If an archive uses formats or schemas future systems cannot parse, "having the file" fails evidence goals. Preserve schema versions, encodings, valid decryption keys, verification tools, and restore tests. During format migrations, protect **both old and new copies** and dispose of superseded files once verified.

## 14. Access Minimization: Who May Read, Search, Restore, or Delete Archives?

Archives serve far fewer operational needs than active storage; therefore **narrow access** rather than reusing broad database operator roles.

| Role | Permissions likely needed | Should not get by default |
|---|---|---|
| **Records custodian** | View statuses, manifests, deadlines, storage health | Decrypt all personal records |
| **Authorized case reviewer** | Read exact records in an approved matter | Download the whole archive |
| **Business user** | Request scoped reports or records | Direct unrestricted queries on the archive store |
| **Archive writer** | Write data per approved rules and destinations | Alter policies/retention |
| **Integrity verifier** | Read checksums/manifests via authorized verification flow | Export plaintext copies |
| **Retention service** | Compute deadlines, trigger disposition | Use payloads for unrelated business logic |
| **Deletion operator** | Execute authorized disposition | Bypass legal holds |
| **Security responder** | Time-bounded, case-scoped break-glass | Permanent standing read access |
| **Auditor** | View evidence metadata and policy versions | Broad raw content access when unneeded |

### 14.1. Separate Technical Permissions from Content Permissions

Define distinct actions like `archive.write`, `archive.verify`, `archive.search_metadata`, `archive.read_scoped`, `archive.restore`, `archive.export`, `archive.approve_disposition`, and `archive.execute_disposition`. Further constrain each by **tenant, record, classification, purpose, actor, and time**.

A service account writing manifests rarely needs to read plaintext. Someone permitted to view an archived contract should not automatically alter retention locks or delete records. Never use an `admin` role as a blanket answer.

### 14.2. Row/Field Scoping Still Applies to Archives

Knowing an `archive_id` does not prove read authorization. An archive API should enforce:

~~~text
authenticate(principal)
resolve_trusted_tenant_and_role(principal)
authorize_specific_record(principal, archive_ref, purpose)
resolve_current_classification_and_restrictions(archive_ref)
select_minimum_fields_for_purpose()
decrypt_or_read_only_authorized_content()
audit_access_metadata_without_raw_payload()
~~~

Never widen scope just because a bundle contains records from multiple tenants. If a bundle cannot be selectively read safely, consider **splitting packages** or enforcing an approved extraction gate.

### 14.3. Case-Scoped Break-Glass

Emergency access requires a documented reason, case/ticket, accountable owner, time limit, audit logging, and post-incident review. When the case closes, revoke elevated access and review any generated exports. Never use break-glass as a routine lookup path.

## 15. Retrieval and Restore: Never Silently Re-Activate Old Data

**Retrieval** reads archived data for an approved purpose. **Restore** typically creates a new copy or brings data back into a queryable system. Both are processing activities introducing risk.

### 15.1. Restore Gate

Before restoring, verify:

1. Requester, purpose, and authority.
2. Exact record/tenant/field scope.
3. Current labels and permissions—not just labels at archival time.
4. Active deletion/restriction requests and related deletion ledgers.
5. Current retention, holds, and exceptions at retrieval time.
6. Approved restore destination/environment.
7. Artifact integrity, decryptability, and schema.
8. TTL and cleanup of temporary restored copies once finished.

~~~mermaid
flowchart TD
  A["Request restore"] --> B["Identity + purpose + record scope"]
  B --> C["Resolve current label, ACL,<br/>hold and deletion records"]
  C --> D{"Authorized?"}
  D -->|"No"| X["Deny / review"]
  D -->|"Yes"| E["Restore minimal content<br/>to restricted zone"]
  E --> F["Verify integrity / format"]
  F --> G["Reapply current policy<br/>masking + lifecycle"]
  G --> H["Authorized use with audit"]
  H --> I["Dispose temporary restored copy<br/>verify cleanup"]
~~~

**Never** restore an entire archive into a broad QA environment just to inspect one record. For full-system DR restores, enforce a **restore gate** evaluating ACLs and post-snapshot deletion/restriction decisions.

### 15.2. Cold Tiers Have Retrieval Latency and Costs

Select cold/archive tiers based on access needs, tolerable latency, durability, and cost. Records needed quickly for open requests do not belong in ultra-slow retrieval tiers. DR RTO/RPO **does not automatically equal** the SLA for searching and extracting single archive records.

## 16. Legal Holds, Incident Holds, and Retention Exceptions

Situations arise where data must stay beyond routine schedules due to specific obligations or matters. Archive rules must check **hold scope and validity** before actions that could destroy data or alter evidence.

### 16.1. Minimal Hold Record

~~~yaml
hold:
  hold_id: HOLD-2026-014
  scope:
    asset_ref: commerce.orders
    record_refs: [opaque-order-42]
  reason_category: approved_case_investigation
  approving_authority: authorized_records_officer
  effective_at: 2026-11-30T00:00:00Z
  review_trigger: case_status_review
  release_condition: formal_hold_release
  access_restriction: case_scoped
  evidence_ref: protected-cases/HOLD-2026-014
  status: active
~~~

Illustrative metadata only, not legal advice for any country. Never hold all records because of one disputed ticket. Conversely, never let schedulers delete evidence covered by an authorized hold.

### 16.2. Holds Do Not Mean Indefinite Extensions

Holds require approvers, scope, review conditions, and release workflows. Passing `review_trigger` **does not invalidate the hold** until release is verified by workflow. Once released, recalculate disposition under active policies.

### 16.3. Handling Conflicting Rules

~~~text
if approved_hold_applies_to(record):
    preserve_required_evidence()
    apply_restricted_access()
    schedule_authorized_review()
else:
    evaluate_normal_retention_disposition(record)
~~~

Never use "longest retention of any related field" to retain fields outside hold scope. Separate evidence from unneeded fields wherever possible.

## 17. Retention Expiry: Archives Must Have an End Point

Workflows supporting only `ACTIVE → ARCHIVED` without `ARCHIVED → DISPOSED` create indefinite sensitive data stores.

### 17.1. Disposition Workflow

~~~text
retention milestone reached
  -> refresh policy, effective deadline and holds
  -> identify precise records and purposes
  -> determine delete / restrict / retain with exception
  -> apply approved action per destination
  -> verify archive and relevant downstream copies
  -> record evidence, pending cases and next review
~~~

Not every record auto-deletes via TTL at expiry: valid exceptions, backup technical limits, and verification requirements apply. Still, never use technical friction as an excuse for unscheduled indefinite storage.

### 17.2. Disposition Case State

~~~yaml
case_id: RET-2026-0054
archive_ref: archive.orders-recordkeeping
record_ref: opaque-order-54
policy_ref: policies/order-recordkeeping
policy_version: 2026-11-30-v1
candidate_action: delete_after_review
eligibility:
  retention_milestone_reached: true
  purpose_completed: true
  hold_check_at_review_time: no_active_hold_found
execution:
  approval_status: pending
  archive_object: not_yet_deleted
  noncurrent_object_versions: pending_review
  search_index: pending
  analytics_copy: pending
  external_recipient: review_required
  backup: controlled_retention_and_restore_gate
case_status: open
~~~

`no_active_hold_found` must be re-verified right before irreversible action. `controlled_retention` on backups does not mean the record vanished from all backups.

### 17.3. Deleting the Current Object Is Rarely Enough

In versioned object storage, deleting creates only a delete marker while noncurrent versions stay intact. Replicas, indexes, caches, warehouses, exports, vendors, queues, and backups may also persist. Understand **platform technical semantics** and reconcile every managed target.

## 18. Handling Data Subject Requests in Archives

Archives are not "exempt from requests" merely because they are cold or lack a search UI. Valid rectification, restriction, or erasure requests must locate in-scope records, including verified aliases.

### 18.1. Protected Traceability Index Design

Archive indexes may need source IDs, tenants, record refs, and alias mappings. Yet global identity indexes carry linkage risks. Design:

- Opaque references and tenant/purpose access controls.
- No leakage revealing existence of other tenants' records.
- Separation of verified aliases from uncertain candidate matches.
- Lineage linking active stores, archives, BI, search, and vendors.
- Storing only lookup keys needed for lifecycle—never copying full personal contents into the catalog.

### 18.2. Request Workflow

1. Verify the subject/representative and request scope.
2. Identify policies/exceptions applying to the record.
3. Locate in-scope records and verified aliases.
4. Separate items requiring deletion/restriction from items retained under obligations.
5. Execute across the archive and registered downstream targets.
6. Record `pending`/`verified`/`retained-with-reason` statuses.
7. Reconcile backups and restore gates.
8. Close only with scoped evidence, never overclaiming verification.

Never auto-delete unverified candidate duplicates that could belong to another person.

## 19. Lifecycle Copies Frequently Overlooked

| Location | Risk | Control |
|---|---|---|
| Active DB | Original lingers post-archive | Source disposition and verification |
| Cache | Stale data still served by APIs | TTL, invalidation, permissions |
| Search index | Old records remain searchable | Reindex, delete, permission filters |
| Staging/temp files | Uncommitted partial archives linger | Cleanup on fail/retry, narrow access |
| Queue/DLQ | Replays out-of-purpose data | Minimal payloads, retention, replay gates |
| BI/data mart | Detailed rows remain copied | Aggregation, data contracts, lineage |
| Audit/APM | Plaintext logged on errors | Metadata-only logging, separate evidence |
| QA | Production/archive dumps copied to test | Synthetic fixtures, controlled exceptions |
| Versioned object store | Noncurrent versions retain PII | Version lifecycles per obligations |
| Backup/replica | Old snapshots restore stale ACLs/records | DR lifecycles and policy reapplication |
| Vendor/partner | External targets hold copies | Recipient register, contracts, follow-up |

Archiving creates a new copy, so unless active copies and secondary stores have disposal plans, total data exposure **increases** rather than shrinks. Still, never delete required DR backups solely to lower copy counts.

### 19.1. Archives and Backups Serve Different Purposes

Archives retain low-access records for obligations/purposes; backups restore system state. DR snapshots should not become uncontrolled query stores, and archival evidence does not automatically replace backups meeting RPO/RTO targets.

## 20. Lifecycle Monitoring and Alerting

| Signal | Interpretation | What to avoid |
|---|---|---|
| Eligible backlog | Many eligible records unprocessed | Treating everything as errors when some carry holds |
| Archive write failures | Write errors, quotas, network drops | Deleting source before verification |
| Verification failures | Digest/count/ACL/manifest mismatch | Skipping errors to shrink backlog |
| Orphan temporary objects | Uncommitted staging files | Leaving raw staging indefinitely |
| Retention due backlog | Many records reaching disposition due date | Ignoring scoped exceptions |
| Unexpected archive reads | Anomalous actor/role reads | Declaring an incident before investigating |
| Restore to unapproved zone | Historical data entering QA/public | Alerting only after transfer instead of blocking |
| Hold review overdue | Holds lacking reviewer checks | Auto-canceling holds on missed deadlines |
| Policy/classification drift | Outdated labels or rule versions | Auto-downgrading labels |
| Downstream deletion pending | Unreconciled targets remain | Closing case as completed |
| Duplicate storage by purpose | Unjustified redundant copies | Mechanically deleting needed DR backups |

### 20.1. Minimal Audit Metadata

~~~json
{
  "eventId": "evt-archive-0054",
  "eventType": "archive.verification.completed",
  "archiveRef": "ARC-2026-0054",
  "recordRef": "opaque-order-54",
  "ruleId": "ARC-ORDERS-001",
  "policyVersion": "2026-11-30-v1",
  "actorRef": "archive-worker-service",
  "result": "verified",
  "nextState": "ACTIVE_DISPOSITION_PENDING",
  "containsRawSensitiveContent": false
}
~~~

Never push raw records, secrets, attachments, or tokenized URLs into SIEM/chat channels. Opaque references remain linkable and require access controls and retention.

## 21. Testing Archive Rules: Eligibility, Integrity, Permissions, and Deletion

| Test | Input | Expected outcome |
|---|---|---|
| Record still active | Unfinished order | Do not archive solely by record age |
| Completed yet open tasks | Ticket with open follow-up | Keep active/review |
| Eligible with retention basis | Record meets policy | Archive exact projection, ACL, destination |
| No retention basis | Purpose ended, no obligation | Disposition review; do not archive by default |
| Unknown classification | Unlabeled data | Restrict/review |
| Missing policy metadata | Lacks retention ref | Do not auto-archive |
| Active hold | Record within hold scope | Do not lose evidence |
| Hold released | Approved release | Re-evaluate disposition |
| Source reopened | Ticket reopens mid-job | Do not delete active copy using stale snapshot |
| Write timeout | Unknown archive write outcome | Idempotent retry/reconciliation |
| Integrity mismatch | Digest/count mismatch | Do not mark verified |
| ACL misconfiguration | Destination permissions too broad | Block/rollback and review |
| Cross-tenant read | Tenant A actor queries record B | Deny |
| Label upgrade | Source upgraded post-archive | Enforce current label/ACL on read/restore |
| Rule version update | Policy changed mid-archive | Record provenance; run approved migrations |
| Retention due | Reached deadline | Recheck holds/conditions before disposition |
| Partial deletion | Index or vendor still pending | Do not close case |
| Object version history | Noncurrent versions retain data | Enforced lifecycle and verification |
| DR restore | Snapshot predates deletion decisions | Reapply deletions/ACLs before serving |
| Late-arriving event | Delayed business event | Do not archive invalid state |
| Timezone boundary | Month-end/day-end cutoff | Apply policy-defined anchor and timezone |
| Logging exception | Worker fails on sensitive record | Zero raw PII in logs |
| Synthetic QA | Fake records and fake roles | Fully testable without copying production |

### 21.1. Reference Technical Invariants

~~~text
for each archive_verified:
    assert verified_manifest_exists()
    assert integrity_and_access_check_passed()
    assert rule_and_policy_version_recorded()

for each active_source_disposition:
    assert prerequisite_verification_passed()
    assert current_record_version_still_eligible()
    assert current_holds_and_exceptions_checked()

for each archive_restore:
    assert actor_purpose_and_scope_authorized()
    assert destination_approved_and_restricted()
    assert current_acl_label_and_deletion_rules_reapplied()

for each disposition_case:
    assert every_known_target_has_explicit_state()
    assert pending_target_is_not_marked_verified()
~~~

These are **desired invariants**, not directly runnable scripts. Across independent storage and DBs, manage partial failures/outboxes and reconciliation rather than assuming cross-system atomic commits.

## 22. Practical Scenario: Archive Rules for a Commerce Platform

The platform contains:

~~~text
orders(
  order_id, tenant_id, customer_id, status,
  order_total, completed_at, delivery_address,
  payment_reference, support_note
)

support_tickets(
  ticket_id, tenant_id, customer_id, status,
  closed_at, description, attachment_ref
)

customer_profiles(
  customer_id, tenant_id, email, phone, profile_status
)

audit_events(
  event_id, tenant_id, actor_ref,
  action, resource_ref, occurred_at
)

analytics_monthly(
  report_month, broad_region, orders_count, revenue_total
)
~~~

Connected systems: queues, caches, search indexes, BI warehouse, versioned object storage, backups, shipping carriers, and support SaaS.

Reference labels: contacts/addresses are Restricted; customer-linked transactions and commercial terms may be Confidential; ticket contents/attachments are classified by content; aggregates are evaluated for output and inference risk.

### 22.1. Six Scenarios

**A — Completed order:** delivery need ended, yet transaction details remain required for reconciliation. Old design archived the entire entity.

**B — Disputed ticket:** ticket closed yet dispute remains open; scheduler relied solely on `closed_at` and deleted active attachments.

**C — Restore:** investigator needs one order, yet tooling only supports restoring the entire archive bucket into QA.

**D — Retention expired:** archived object hits deadline, yet older copies remain in versioned buckets, search indexes, and warehouse.

**E — Label changed:** post-archival, a field is upgraded to higher sensitivity; old ACLs for Internal groups still apply at the archive.

**F — Erasure request:** subject has two verified aliases and one unverified candidate across archives, vendors, and backups.

### 22.2. Learner Tasks

1. Distinguish for A–F when to **archive, keep active, hold, review, or dispose**.
2. Build a table of fields to keep vs. exclude from archive for A.
3. Write triggers anchored on business states, purposes, and retention **without inventing timestamps**.
4. Design manifests carrying policy version, labels, integrity, source refs, and state.
5. Create a role matrix: writer, custodian, reviewer, restorer, deletion operator.
6. Explain why `closed_at` alone is insufficient during disputes.
7. Design a restore gate for C without copying the entire bucket into QA.
8. List all targets requiring checks before closing disposition case D.
9. For E, design label propagation, ACL reviews, and retrospective access assessment.
10. For F, handle verified aliases while avoiding blind deletion of uncertain candidates.
11. Propose at least eight tests: retries, partial failures, reopens, holds, restores, versions, cross-tenant, policy drift.
12. Propose metrics covering backlogs, overdue dispositions, integrity, orphan objects, and anomalous reads.
13. Write a short ADR explaining when data belongs in archive, backup, or deletion.
14. Identify owners approving retention, archive projections, restore rights, and deletion.

### 22.3. Guided Solution Direction

| Scenario | Recommended direction |
|---|---|
| **A** | Archive minimal evidence needed for reconciliation; excess delivery fields follow separate disposition |
| **B** | Check holds and open cases first; never delete attachments on a single timestamp alone |
| **C** | Read/restore strictly scoped records into a restricted zone; audit and clean up |
| **D** | Reconcile noncurrent versions, indexes, BI, vendors, and backups before closing |
| **E** | Upgrade labels/ACLs; review access history and downstream copies |
| **F** | Process verified aliases per scope; route unverified candidates through identity review |

A good submission **never** stops at "set 365-day TTL and move to cold storage." It proves purposes, permissions, retention, minimal fields, holds, states, integrity, controlled recovery, and end-of-lifecycle disposal.

## 23. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Old data equals immediate archive | Archives records still in active use | Check business state and purpose |
| No longer active means archive unconditionally | Retains expired-purpose data | Check retention basis first |
| Using labels as sole retention rule | Wrong retention durations | Policies by asset, purpose, and obligation |
| Copying entire entities | Retains unneeded PII/secrets | Projections/evidence packages |
| Moving to cold tier equals deletion | Data persists unprotected | Dedicated disposition workflow |
| Forgetting to delete/restrict source | Increases copy count | Source disposition post-verification |
| Deleting source before integrity checks | Destroys required data | Verify before deleting |
| Retries create new objects | Redundant archive artifacts | Stable idempotency keys |
| Jobs lack version/concurrency checks | Archives newly reopened records | Version guards and rechecks |
| Using `created_at` instead of business milestones | Wrong eligibility | State- and event-based triggers |
| Ignoring holds | Destroys evidence needing preservation | Hold registry and reviews |
| Holds without owners/reviews | Indefinite storage | Scope, authority, release workflows |
| Deleting only current object versions | Noncurrent versions retain PII | Versioned lifecycle enforcement |
| Restoring whole buckets into QA | Exposes data and spawns copies | Restricted restore gate |
| Archive role reads every record | Over-privilege | Role/action/tenant scoping |
| Treating archive metadata as Public | IDs/manifests link to individuals | Restrict access and retention |
| WORM on everything | Blocks valid erasure requests | Apply only per specific obligations |
| Treating encryption as minimization | Retains excess data | Data necessity before archival |
| Never testing retrieval | Unusable archives when needed | Restore tests, formats, SLAs |
| Forgetting indexes/BI/vendors | Incomplete data lifecycle | Copy registers and reconciliation |
| Auto-downgrading archive labels | ACLs fall behind real risk | Current classification reviews |
| Closing cases with pending targets | False deletion reporting | Per-target state tracking |
| Optimizing solely for GB saved | Breaks recoverability or compliance | Measure integrity, rights, and lifecycles |

## 24. Archive Rule Checklist

- [ ] Rules specify ID, version, owner, asset scope, purpose, and retention basis.
- [ ] Archives are clearly distinguished from backups, replicas, and deletion.
- [ ] Triggers rely on accurate business states/milestones, not just record age.
- [ ] **No longer active** and **valid retention basis** are evaluated independently.
- [ ] Classification guides permissions/safeguards rather than setting durations by default.
- [ ] Retained fields map to purposes; raw payloads are never over-archived.
- [ ] Evidence needing intact preservation is separated and protected strictly in scope.
- [ ] Destination/region/storage tier, encryption, and key lifecycles are approved.
- [ ] Separate ACLs govern write/read/search/restore/export/delete.
- [ ] Tenant, row, field, and purpose scopes are enforced on archive reads.
- [ ] Manifests include provenance, labels, rule/policy versions, owners, and checksums.
- [ ] Workers enforce stable idempotency keys, concurrency controls, and retries.
- [ ] Integrity, destination ACLs, and counts are verified prior to source disposition.
- [ ] Orphan staging, partial writes, and failed verifications are handled.
- [ ] Holds/exceptions carry authority, scope, reviews, and release workflows.
- [ ] Holds are rechecked right before irreversible actions.
- [ ] Clear retention-due/disposition processes exist; archives never live indefinitely.
- [ ] Active copies and downstream indexes/caches/BI/vendors are reconciled.
- [ ] Versioned object storage and noncurrent objects are actively governed.
- [ ] Backups/DR serve distinct purposes behind restore gates.
- [ ] Restores reapply current ACLs/labels/deletion records before serving.
- [ ] Temporary restored copies have permissions, TTLs, and cleanup evidence.
- [ ] Verified aliases and records can be located for valid lifecycle requests.
- [ ] Unverified duplicate candidates are never blindly deleted/merged.
- [ ] Audits/alerts contain only minimal metadata with restricted access and retention.
- [ ] Tests cover eligibility, holds, retries, reopens, corruption, restores, and cross-tenant boundaries.
- [ ] Monitoring tracks backlogs, overdue dispositions, integrity, orphan objects, and anomalous reads.
- [ ] Rules are reviewed whenever purposes, schemas, labels, recipients, or obligations change.

**Key takeaway:** An *archive rule* is a **substantiated lifecycle decision**, not dumping old data into cheaper storage. Archived data still requires **classification, permissions, purposes, minimization, retrievability, and retention**. Pipelines must be **idempotent, verify integrity before cleaning sources, check legal holds, safeguard restores, and reconcile all related copies**. Archival is complete only with a **valid endpoint**: keeping strictly scoped records while obligations last, restricting processing where required, and executing/verifying disposition at expiry.
