# Deletion Rule: Designing Data Deletion Rules Aligned with Retention Policies

## 1. What Is a Deletion Rule?

Within the **Retention Policy Alignment** chapter, a **deletion rule** defines **when data becomes eligible for deletion, which exact targets are deleted, by what method, which valid exceptions apply, who is accountable, and how execution is proven**. Rules turn approved retention schedules into testable technical behavior rather than leaving "data will be deleted when no longer needed" as an empty promise.

Suppose an online store holds a delivery address for an order. The address is needed for home delivery and possibly during a defined support or related obligation window. Once retention bases end and no valid exceptions apply, a deletion rule can mark the in-scope record, stop serving it via APIs, delete it from the business store and controlled copies, notify derived systems, and log **minimal outcome evidence**.

A deletion rule is never simply:

- A scheduled SQL `DELETE` ignoring permissions or purposes.
- A Redis TTL or object storage lifecycle setting alone.
- A "Hide from UI" button or `soft_deleted` flag.
- Masking or pseudonymization treated as making data vanish.
- Deleting the primary record and assuming data vanished from backups, logs, caches, exports, support tools, and recipient devices.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, deletion rules connect directly to **inventory, classification, processing purposes, collection/storage/sharing limits, masking, retention, test data, logs, copies, and full-lifecycle governance**. Minimizing data at collection and usage shrinks how many places require deletion later.

> **Core message:** A deletion rule must erase **the right data, at the right time, in the right scope** after checking all active retention bases and exceptions; while **never accidentally deleting data still validly needed** and never claiming full deletion without evidence across connected systems.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **retention policy, retention schedule, deletion eligibility, deletion rule, deletion job, erasure request, and disposal evidence**.
2. Design rules with **start clocks, triggers, conditions, scope, deletion methods, exceptions, and verification outcomes**.
3. Connect rules to **purpose-to-field mappings, classification labels, data inventories, and data maps**.
4. Handle multiple retention bases, legal holds, historical records, obligations, and changing permissions cleanly.
5. Execute deletion across databases, caches, search indexes, files, events, logs, exports, backups, staging, and recipients within practical bounds.
6. Design **idempotent, retry-safe jobs with reconciliation** in distributed systems.
7. Write policy-as-data, SQL/pseudocode, and tests sufficient to prove **no premature deletion, no over-retention, and no policy-violating data resurrection**.

## 2. Related Concepts That Are Not Synonymous

| Concept | What question does it answer? | Example |
| --- | --- | --- |
| **Processing purpose** | Why is the data processed? | Fulfilling physical delivery and handling delivery issues. |
| **Retention policy** | How does the organization govern retention and expiry? | Retain only while valid purposes/conditions exist, with owners and exception controls. |
| **Retention schedule** | What are each group's purpose, start anchor, duration, and end rules? | Approved period measured from a defined business milestone. |
| **Deletion rule** | When and for which targets must deletion fire? | When a record ends all valid retention needs and holds. |
| **Deletion eligibility** | Is this specific record eligible for deletion **at evaluation time**? | Record expired, no other purposes or holds remain. |
| **Deletion job** | Which component executes batches, retries, and tracks failures? | Worker scanning eligible items and processing per policy version. |
| **Erasure request** | How are deletion requests from authorized subjects received and vetted? | User requests profile erasure; does not automatically bypass other obligations. |
| **Legal hold / approved hold** | Is there a valid reason blocking deletion of a scope? | Preserving records tied to a dispute decided by an authorized role. |
| **Tombstone/deletion marker** | How do systems represent unused/deleted state to prevent recreation? | Minimal deletion reference and version for consumer sync. |
| **Deletion evidence** | What proves decisions and executed actions? | Rule ID, timestamps, target systems, outcomes, unfinished exceptions. |

**Retention schedules are policy rules; deletion jobs are execution mechanisms.** A punctual job still fails if it uses the wrong date column, skips legal holds, or misses a copy. Conversely, an accurate schedule unconnected to verification workflows fails to deliver reliable deletion.

**A deletion request is not necessarily an unconditional wipe order.** Systems must verify identity, request authority, active purposes/conditions, and applicable obligations; specific rules depend on legal and business context. Never treat lesson examples as legal conclusions for a specific jurisdiction or dataset.

## 3. Structure of an Operational Deletion Rule

A well-formed rule reads like a testable contract:

| Attribute | Meaning | Illustrative value |
| --- | --- | --- |
| **rule_id, version** | Identifier and version for reproducibility | `DEL-DELIVERY-TEMP-001:v2` |
| **owner** | Accountable role for purpose and outcome | `delivery_operations` |
| **purpose_ref** | Processing purpose the data serves | `order.physical_delivery` |
| **asset/field scope** | Which assets, fields, copies belong to the rule | `temporary_delivery_export`, `delivery_address` |
| **subject/tenant scope** | Subject, tenant, record, partner boundaries | System-managed exports for matching orders only |
| **retention_ref** | Reference to approved schedule | `approved-delivery-export-schedule` |
| **start event/time basis** | Milestone starting the retention clock | `export_delivery_confirmed_at` |
| **duration/deadline source** | Where duration comes from; how cutoff calculates | Lookup schedule by data category and applicable rules |
| **eligibility** | Conditions that must hold simultaneously | Period elapsed; no active hold or other purpose |
| **prohibition/exception** | Conditions halting/restricting deletion | Approved legal hold on exact scope |
| **action** | How fields, records, objects, or derivatives delete | Delete managed export; invalidate cache; notify consumer |
| **dependencies** | Ordering and constraints across systems | Verify no workflow actively reads the export |
| **evidence** | Minimal metadata tracking progress and outcome | `rule_ref`, `asset_ref`, attempt, status, `system_ref` |
| **retry/failure** | Per-step failure remediation | Bounded retries, protected DLQ, escalation |
| **review triggers** | When the rule must be re-assessed | Purpose, copy types, schema, or retention changes |

**Retention spans must come from approved schedules**, rather than hardcoding different day counts inside every service. Any illustrative periods in code or exercises clarify arithmetic only, never mandatory legal limits.

### Expressing in Business Language

**Insufficient:** "Delete data older than 90 days."

**Better:** "For **system-managed temporary exports** created for shipping partners, once the period measured from confirmed export creation has elapsed per the approved schedule, no valid purpose remains, no hold applies to the exact object, and execution authority is verified, the worker must revoke download links and request deletion of related objects and caches. The worker records per-system outcomes, retries errors, and marks complete only after confirming all controllable targets; partner-side copies follow separate contractual obligations and evidence."

The improved statement defines **asset, purpose, anchor, conditions, actions, evidence, and limits**. Any sample 90-day figure must be replaced by a genuinely vetted period.

## 4. Deletion Eligibility: Necessary Checks Before Deleting

With multiple overlapping needs, "`retention_deadline` passed" is **rarely sufficient**. Verify:

1. **Exact asset and scope:** which record, fields, tenant, copies; never wipe the whole customer when deleting a temporary export.
2. **Retention window met:** based on accurate business timestamps, active schedules, and explicit calendar/time rules.
3. **Active purposes:** does another authorized purpose still require this exact data?
4. **Obligations/holds:** is there a specific approved preservation demand?
5. **Transaction state:** would deletion break active workflows or corrupt data integrity?
6. **Execution authority:** is the deletion worker authorized for that tenant/object?
7. **Copies and dependencies:** are caches/events/exports handled so deleted data cannot resurface?
8. **Current version:** did content/state change between queuing and execution?

### Illustrative Logical Formula

~~~text
eligible_for_deletion(record, rule, now) =
    record_matches_rule_scope
    AND retention_period_has_ended_as_defined_by_approved_schedule
    AND no_other_valid_retention_purpose_for_target_data
    AND no_applicable_active_hold_for_target_scope
    AND workflow_allows_selected_deletion_action
    AND authority_and_version_checks_pass
~~~

When a condition **cannot be verified**, high-impact flows generally require **`HOLD_FOR_REVIEW/UNKNOWN`** rather than defaulting to PASS and deleting. Balance "never delete by mistake" against "never retain past expiry" via **time-bounded exception handling**, rather than letting every check error freeze retention forever.

## 5. Retention Start Anchors and Expiration Timing

Many bugs stem from using **`created_at`** for everything. Across different records, start anchors can be:

- **At collection:** configs, temp artifacts, or short-lived purpose logs.
- **At transaction completion:** data tied to completed order states.
- **At relationship termination:** records eligible only after account/contract end.
- **At request resolution:** case records counted from task completion.
- **At export creation or release:** exports carrying schedules independent of source data.
- **At period close or approved events:** records governed by special recordkeeping rules.

No single anchor fits all data. Owners must record **event name, trusted event source, timezone, confirmation method, correction rules, and effective dates**.

### Five Timestamps to Separate

| Timestamp | Meaning |
| --- | --- |
| **business_event_at** | When the business event actually occurred, verified at source. |
| **record_created_at** | When the record row was inserted. |
| **retention_eligible_at** | Earliest point the schedule period ends, before checking holds. |
| **deletion_due_at / deadline** | Policy deadline to finish action per workflow/obligation; may differ from initial eligibility. |
| **deleted_at / outcome_at** | When execution was confirmed; must identify which system. |

**Eligible for deletion and deleted are separate states.** A job may pick valid records yet fail on one copy; never log "completed" merely because `retention_eligible_at` was computed.

### Unambiguous Duration Arithmetic

Suppose a **hypothetical** rule specifies "30 days after temp-file closure." Choosing **30 × 24 hours** from a UTC event uses a fixed duration. If the schedule requires **30 calendar days in a business timezone**, calculations differ across daylight saving transitions. For **calendar months/years**, define month-end and leap-year handling.

**Never blindly add fixed seconds for every schedule.** Use timezone-aware types, store schedule versions, and test boundaries. Never trust client-supplied timestamps for destructive deletions.

## 6. Multiple Purposes Sharing One Field: Neither Too Early Nor Forever

A **`contact_email`** field may serve order notifications, active support, and separate optional marketing where valid. Ending one purpose **does not prove all copies must be wiped immediately** if another valid need remains. Conversely, retaining for orders **never grants permission to continue marketing**.

### Purpose-Specific Retention Model

| Asset/field | Purpose | End condition | Actions to evaluate |
| --- | --- | --- | --- |
| Order notification email | Transaction updates | Per approved order schedule and obligations | Stop/restrict after window; delete once all linked bases end |
| Optional marketing email | Send marketing per valid conditions | When purpose/conditions end or per schedule | Halt marketing use; clean separate marketing copies |
| Home delivery address | Physical fulfillment | Delivery completion and related retention rules | Delete/reduce fields per lifecycle; keep parts with valid basis |
| Aggregated province code | Regional reporting | Derived dataset retention and inference risks | Assess whether aggregates remain linkable |
| Partner temp export | One-off data transfer for task | Access period or task completion per schedule | Revoke links, delete managed files, track downstream |

### Why "Keep Until Longest Deadline" Often Fails

Suppose email lives in a shared table for **two purposes**. Keeping one copy longer for transaction obligations **may be valid**, yet letting marketing keep querying that copy after marketing eligibility ended **breaks purpose limitation**. Restrict queries/permissions by purpose, or split tables/records per purpose where practical.

**Never split and drop a column still needed for transaction integrity.** Use purpose-to-field mappings, data maps, and owners to decide what stays, reduces, or deletes. For aggregated data, assess **linkability and small groups** rather than downgrading labels just because names disappeared.

### Representing Remaining Active Purposes

~~~text
asset: customer_contact_ref_042
purpose_links:
  - purpose: transactional_order_notification
    state: ACTIVE_UNTIL_APPROVED_CONDITION
    retention_ref: order_schedule
  - purpose: optional_marketing
    state: ENDED
    retention_ref: marketing_schedule
deletion_decision:
  marketing_use: STOP_NOW_WHEN_REQUIRED_BY_APPLICABLE_CONDITION
  transactional_copy: EVALUATE_ITS_OWN_ELIGIBILITY
~~~

Logical model only. Avoid storing real email addresses in the rule registry merely to represent links.

## 7. Classification and Deletion Rules: Complementary Goals

**Classification labels** answer what protection level data needs. **Deletion rules** answer how and when data expires. They relate, yet **neither derives directly from the other**.

| Example | Classification | Deletion implication |
| --- | --- | --- |
| Published public product catalog | May be public per version | Still needs retention/update/unpublish rules; Public ≠ keep forever |
| Delivery address | Likely Confidential per policy | Scope to exact milestones/purposes and copies; high labels never set day counts |
| Expired technical token | Likely Restricted/high impact | Revoke, clean credential stores and copies per policy; never keep just because label is high |
| User-linked log/audit | Sensitive despite few fields | Separate schedules and minimal metadata; never clone source records into logs |
| Monthly/regional summary report | Depends on small groups/linkability/recipients | Derived dataset has distinct purpose and schedule; independent of source address lifecycles |

**Restricted data is neither automatically kept longer nor shorter.** Durations come from purposes, obligations, and approved schedules; labels govern **safeguards during retention and disposal**.

### Aggregate Impact Across Accumulated Copies

A temporary export with few fields spanning millions of rows carries major impact. Logs holding only `record_ref` and timestamps can still correlate behavior. Consider **scale, joinability, and readable audiences** when prioritizing deletions and audit evidence.

## 8. Legal Holds, Disputes, and Retention Exceptions

A **hold** restricts deletion of a specific scope for a reason evaluated by authorized roles. It is never an order to "keep the whole company's data indefinitely."

### A Hold Typically Includes

- **`hold_id`**, creator, approver, and reason code/policy source.
- **Asset/subject/tenant/case scope**: exact records/fields/copies genuinely relevant.
- **Effective timestamp**, review conditions, and active status.
- **Access permissions** on held data and blocks on unrelated purposes.
- **Non-overridable constraints** per applicable policies/conditions.
- **Release workflows** re-evaluating eligibility rather than extending forever.

### Counter-Examples

**Wrong:** "There is one order dispute, so keep the entire customer database, logs, and backups forever."

**Right direction:** "Holds cover only records, documents, and windows tied to the vetted case; all other data follows normal deletion schedules. When the hold lifts, re-evaluate rules under current schedules and remaining retention reasons."

### Suggested Conflict Evaluation Order

~~~text
1. Verify object/tenant/subject and active policy version.
2. Identify all active purposes and retention obligations in that scope.
3. Check approved holds, expiration, and exact scope.
4. Determine permitted action: delete, restrict use, hold for review.
5. If waiting, record reason code and next review date.
6. Never turn one purpose's hold into permission for other purposes.
~~~

**Never hardcode one universal legal precedence across every country or industry.** Legal/privacy teams must vet bases, obligations, deletion requests, and exceptions. Technical workers implement **approved decision contracts**, never guessing from rule names.

## 9. Deletion Has Multiple Technical Forms

| Method | Description | Key distinction |
| --- | --- | --- |
| **Hard delete** | Removes objects/rows/fields from active store via DBMS operations | Command success does not prove removal from WAL, replicas, snapshots, backups, or physical disks |
| **Field-level delete** | Removes/nullifies out-of-purpose fields inside a valid record | Must preserve schemas, relations, permissions, and business invariants |
| **Soft delete** | Flags record inactive | Raw data persists, readable by admins/queries/search; not erasure by itself |
| **Logical access revocation** | Revokes view/download/use rights | Already-downloaded recipient copies may persist |
| **Anonymization** | Transforms so individuals are no longer identifiable per applicable standards/assessments | High bar; pseudonymization, masking, or ID hashing rarely suffice |
| **Pseudonymization/tokenization** | Replaces identifiers with linkable/reversible codes in context | Data stays linkable and still requires protection/retention |
| **Cryptographic erasure** | Renders encrypted data undecryptable via proper key handling in a vetted design | Fails if keys are copied, plaintext persists, keys are shared with retained data, or alternate decryption exists |
| **Object lifecycle deletion** | Configures object expiry/deletion in file stores | Object versions, delete markers, replicas, multipart uploads, and backups follow separate lifecycles |
| **Cache invalidation/expiry** | Stops serving cache entries or expires TTLs | TTL/eviction does not prove removal from persistence or backups |

**Every action needs store-specific expected outcomes.** Deleting in versioned object storage may leave only a delete marker unless old versions are purged. Foreign-key cascades can over-delete unintended objects.

### Never Equate "Delete" with "Hidden from Screen"

~~~text
User interface: record invisible
Database: row remains with deleted=true
Cache: stale payload lingers
Search index: snippet persists
Backup: old snapshot remains
External export: already downloaded
~~~

UI disappearance **never proves deletion rule completion**. However, some valid designs use **soft delete as stage one** to cut access immediately before controlled hard deletion; track both milestones.

## 10. Stateful Workflow of a Deletion Job

Rather than a one-click wipe, treat deletion as a **stateful, retry-safe workflow**.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CANDIDATE: deadline_reached
    CANDIDATE --> NOT_ELIGIBLE: other_purpose_or_hold
    NOT_ELIGIBLE --> CANDIDATE: review_at_next_checkpoint
    CANDIDATE --> APPROVED: policy_and_version_checks_pass
    CANDIDATE --> NEEDS_REVIEW: incomplete_evidence
    NEEDS_REVIEW --> CANDIDATE: authorized_review_completed
    APPROVED --> RESTRICTED: stop_new_use_when_required
    RESTRICTED --> EXECUTING: enqueue_scoped_delete
    EXECUTING --> PARTIAL: downstream_step_failed
    PARTIAL --> EXECUTING: retry_idempotently
    EXECUTING --> VERIFYING: required_steps_report_success
    VERIFYING --> PARTIAL: reconciliation_finds_remaining_copy
    VERIFYING --> COMPLETED: verified_for_defined_scope
    COMPLETED --> [*]
~~~

**Illustrative model only**—not all data needs every state. Simple stores finish fast; distributed or copy-heavy data needs multi-step orchestration and confirmations.

### Why `PARTIAL` Matters

Source DB deletion may succeed while search or object storage fails. Marking complete right after SQL lies about system state. Retrying the whole flow without idempotency fails because source rows are gone or emits bad events. **`PARTIAL` + checkpoints** lets workers resume strictly the unfinished targets.

### Outcomes Must Be Distinguished

- **`ELIGIBLE`:** qualified at evaluation time, not yet deleted.
- **`EXECUTING`:** work actively running.
- **`PARTIAL`:** at least one step succeeded, full scope incomplete.
- **`COMPLETED_FOR_MANAGED_SCOPE`:** verified across systems within defined control bounds.
- **`EXTERNAL_FOLLOW_UP`:** recipient duties or unconfirmed exceptions remain.
- **`HOLD_FOR_REVIEW`:** blocked from execution or lacking sufficient evidence.

Never mark **`COMPLETED`** while any policy-mandated step remains undone. Conversely, avoid leaving `PARTIAL` stuck forever for out-of-control external copies that **cannot be verified directly**; explicitly record obligations, evidence limits, and downstream status.

## 11. Data Inventory and Data Maps for Deletion

Deletion rules without data maps miss copies. Connect **source asset → processors → derived data → recipients → storage points → retention owners**.

~~~mermaid
flowchart TD
    A["Purpose registry + retention schedule"] --> R["Deletion rule and eligibility"]
    S[("Source DB")] --> R
    R --> W["Deletion orchestrator"]
    W --> S
    W --> C[("Cache / Redis")]
    W --> I[("Search index")]
    W --> O[("Object/file store")]
    W --> E["Events / consumers / derived stores"]
    E --> D[("Data warehouse / analytics")]
    W --> X["External recipients: revoke/contract follow-up"]
    S -. "Snapshot / restore" .-> B[("Backup")]
    O -. "Version / replica" .-> V[("Object versions / replicas")]
    W --> K[("Minimal audit / checkpoint")]
    B --> T["Restore reconciliation"]
    T --> R
    V --> T
    E --> T
~~~

### Locations to Identify

| Location | What can live there? | Deletion questions |
| --- | --- | --- |
| **Source database** | Records, fields, history, audit rows. | Hard vs. field delete; foreign keys/cascades? |
| **Redis/in-memory cache** | Full DTOs, responses, query results, tokens. | Related keys, TTL/invalidation, persistence? |
| **Search engine** | Indexes, snippets, facets, tokenized fields. | Delete doc vs. update field; could reindex recreate? |
| **Object storage** | Exports, attachments, images, docs, versions. | Current version only or all in-scope versions? |
| **Message broker** | Event bodies, retries, DLQs, replay logs. | Deletable or restricted-use + broker retention? |
| **Data warehouse** | Raw/derived tables, materialized views, data marts. | Which rows belong to subject/asset; aggregates still personal? |
| **Logs/traces** | Request bodies, keys, tokens, error payloads. | Prevent logging upfront; log-store retention/deletion? |
| **Backups/replicas** | Point-in-time snapshots. | Schedules, encryption, access, post-restore handling? |
| **Staging/test** | Source copies or fixtures. | Real data present; approver; cleanup locations? |
| **External recipients** | Downloads, partner DBs, recipient backups. | Responsibility, use/deletion terms, evidence, limits? |
| **Browser/CDN/offline** | HTTP caches, service workers, IndexedDB, downloads. | Control boundaries; which layers can revoke/purge? |

**Not every location lies within one job's reach.** A worker can wipe Redis and source DBs, yet lacks authority over customer laptops or partner backups. Document **responsible parties, contractual/sync mechanisms, and actual verification bounds**.

## 12. Deletion Ordering in Systems with Dependencies

Deleting parent rows first can leave orphaned child tables or events; uncontrolled cascades can wipe child rows serving **other valid purposes**.

### Building a Dependency Graph

~~~text
order
  |-- delivery_address_snapshot
  |-- shipment
  |     |-- shipment_status_events
  |     |-- carrier_assignment
  |-- support_case
  |-- payment_reference
  |-- temporary_partner_export
~~~

**Illustrative business hierarchy only**—deleting an order does not mean deleting all children. **Payment references, support cases, and shipment events** carry distinct purposes/schedules; inspect each asset.

### Three Strategies

1. **Field-level deletion:** wipe `delivery_address_snapshot` when its purpose ends while keeping `order_ref` and status for active purposes.
2. **Targeted group deletion:** purge temporary exports, token links, and cache indexes together when the export expires.
3. **Relational deletion:** when the whole aggregate ends all retention needs and policy permits, use controlled transactions/cascades confirming row counts and constraints.

**Avoid vague cascade assumptions** like "subject asks to delete address → cascade wipe entire account, all orders, and all vouchers." Define exact scope and impact before executing.

### Rules for Derived Data

If a reporting table holds only aggregates verified non-linkable under trustworthy assessment, output retention may differ from source. If derived datasets retain `customer_ref` or identifiable combinations, keep them in the data map as related data. Never call a dataset **anonymized** just because IDs were hashed.

## 13. Policy-as-Code: Illustrative Deletion Rule YAML

This example models **a rule for system-managed temporary exports**. All durations and policy names are **learning assumptions**; production must reference vetted schedules and conditions.

~~~yaml
rule_id: DEL-TEMP-EXPORT-001
rule_version: 2
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
business_owner: delivery_operations
technical_owner: data_lifecycle_platform
purpose_ref: assigned_delivery_fulfillment
asset:
  id: temporary_partner_delivery_export
  source_asset_ref: order_delivery_records
  classification_ref: approved_delivery_classification
  tenant_scope: from_trusted_asset_registry
  subject_scope: derived_from_export_manifest
retention:
  schedule_ref: approved_temporary_export_schedule
  start_event: export_ready_confirmed
  clock_source: trusted_server_event
  time_semantics: schedule_defined_timezone_and_calendar
  deadline_source: resolved_from_approved_schedule
eligibility:
  - schedule_deadline_reached
  - no_active_purpose_requiring_this_managed_export
  - no_approved_hold_covering_the_asset_version
  - managed_object_version_matches_evaluated_version
  - no_unresolved_prohibition_for_this_action
on_missing_evidence: hold_for_review_with_expiry
actions:
  - revoke_managed_download_grants
  - stop_new_transfer_jobs
  - delete_managed_export_object_versions_in_scope
  - invalidate_managed_cache_entries
  - reconcile_search_and_manifest_references
  - notify_approved_downstream_processors_when_required
  - verify_required_managed_scope_steps
distributed_behavior:
  idempotency_key_parts:
    - rule_id
    - asset_ref
    - asset_version
    - deletion_generation
  retry: bounded_with_backoff
  partial_failure: retain_checkpoint_and_escalate
  after_restore: reconcile_against_current_deletion_ledger
audit:
  store_raw_payload: false
  fields:
    - deletion_job_ref
    - rule_id
    - rule_version
    - asset_ref
    - scoped_target_system
    - step_outcome
    - reason_code
    - evaluated_at
    - completed_at
  retention_ref: approved_deletion_evidence_schedule
exceptions:
  require_authorized_approval: true
  require_asset_scope_and_reason: true
  review_before_expiry: true
  never_override_non_overridable_requirement: true
review_triggers:
  - purpose_changed
  - schedule_changed
  - content_or_classification_changed
  - new_cache_or_export_destination
  - backup_architecture_changed
  - new_partner
  - storage_schema_changed
~~~

**YAML is a governance model, not self-executing deletion.** Actions like `delete_managed_export_object_versions_in_scope` require concrete adapters with permissions, parameters, and verification. `hold_for_review_with_expiry` needs an owner and resolution deadline so it never turns into silent indefinite retention.

### One Rule Can Span Multiple Stores via Dedicated Adapters

One decision—"this export expired"—triggers distinct operations: object deletion in storage, grant revocation in collaboration services, Redis key invalidation, search index updates, and partner notices. **Never use one generic `DELETE` command** across systems with differing storage and deletion semantics.

## 14. SQL: Selecting Candidates Safely Before Deletion

Never run `DELETE FROM orders WHERE created_at < cutoff` across all records. Filter accurately by **asset/tenant/schedule milestone** while respecting active holds and remaining purposes.

### 14.1. Separating Candidates from Decisions

Suppose `managed_exports` holds temporary exports with `retention_due_at` calculated from an approved schedule, and `export_holds` holds verified scoped holds. Hypothetical SQL:

~~~sql
-- Candidate query: only exports whose projected due timestamp passed.
-- Does NOT assert this is the final approved deletion list.
SELECT
    e.tenant_ref,
    e.export_ref,
    e.asset_version,
    e.retention_schedule_ref,
    e.retention_due_at
FROM managed_exports AS e
WHERE e.tenant_ref = :authorized_tenant
  AND e.lifecycle_state = 'ACTIVE'
  AND e.retention_due_at <= :trusted_now
ORDER BY e.retention_due_at, e.export_ref;
~~~

This query **has not checked all purposes, holds, permissions, version changes, or dependencies**. Use it strictly to **queue candidates**, then evaluate current rules. Tenant and clock parameters must come from trusted server sources, never caller inputs or unsynchronized clocks.

### 14.2. Filtering Out Active Scoped Holds

~~~sql
-- Illustrative SQL: checks only exact scope/version verified by policy.
SELECT
    e.tenant_ref,
    e.export_ref,
    e.asset_version
FROM managed_exports AS e
WHERE e.tenant_ref = :authorized_tenant
  AND e.lifecycle_state = 'ACTIVE'
  AND e.retention_due_at <= :trusted_now
  AND NOT EXISTS (
    SELECT 1
    FROM export_holds AS h
    WHERE h.tenant_ref = e.tenant_ref
      AND h.export_ref = e.export_ref
      AND h.asset_version = e.asset_version
      AND h.active = TRUE
      AND h.effective_at <= :trusted_now
      AND (h.expires_at IS NULL OR h.expires_at > :trusted_now)
  );
~~~

**`NOT EXISTS` does not replace the full legal hold policy.** Holds may exist at subject, case, dataset, or external store levels absent from `export_holds`. Rely on a **governed hold authority**, handling edits occurring between querying and deleting.

### 14.3. Version-Checked State Transitions

~~~sql
-- Optimistic concurrency example: never select by id and wipe blindly.
UPDATE managed_exports
SET lifecycle_state = 'DELETE_PENDING',
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant
  AND export_ref = :approved_export_ref
  AND asset_version = :evaluated_asset_version
  AND state_version = :expected_state_version
  AND lifecycle_state = 'ACTIVE'
  AND retention_due_at <= :trusted_now;
~~~

Check the updated row count. **0 rows** means state shifted, missing record, wrong scope, or version conflict—never treat 0 as "already deleted." Afterward, workers execute storage adapters, check holds/purposes per transaction design, and handle rollback/recovery.

### 14.4. Never Delete from Untrusted Values

`retention_due_at` values may be miscalculated or manually tampered with. Store **`schedule_ref`, version, and `start_event`** and reconcile before large sweeps. One schedule bug can wrongly mark millions of objects due at once.

## 15. Pseudocode: Deletion Orchestrator Re-Evaluating Before Execution

Orchestration must be retry-safe, keep raw payloads out of queues, and verify current policy/holds before destructive steps.

~~~text
function runDeletionCandidate(candidateRef, jobRef, trustedNow):
    asset = assetRegistry.loadCurrentMetadata(candidateRef)
    if asset is missing:
        return reconcileAlreadyDeletedOrMissing(candidateRef, jobRef)

    if not executionIdentity.canDelete(asset.tenant, asset.assetType):
        return DENY_AND_ESCALATE("unauthorized_deletion_scope")

    rule = deletionRegistry.resolveCurrentRule(asset.type, asset.purposeLinks)
    if rule is missing or rule.hasUnresolvedConflict:
        return HOLD_FOR_REVIEW("rule_unavailable_or_ambiguous")

    schedule = retentionRegistry.resolveApprovedSchedule(rule, asset)
    if schedule is missing or not schedule.hasTrustedStartEvent:
        return HOLD_FOR_REVIEW("retention_basis_unverified")

    currentPurposes = purposeRegistry.activeRetentionPurposes(asset)
    currentHolds = holdRegistry.applicableApprovedHolds(asset, trustedNow)
    decision = eligibilityEngine.evaluate(
        asset, rule, schedule, currentPurposes, currentHolds, trustedNow
    )
    if decision is not ELIGIBLE:
        return persistMinimalDecision(jobRef, decision)

    checkpoint = deletionLedger.claimIfCurrent(
        asset.ref, asset.version, rule.version, jobRef
    )
    if checkpoint is CONFLICT:
        return REEVALUATE_LATER("asset_or_policy_changed")

    revokeAccessForApprovedScope(asset, decision)
    stopNewCopiesForApprovedScope(asset, decision)

    for each target in approvedDeletionTargets(asset, decision):
        if checkpoint.isVerified(target):
            continue
        result = deletionAdapter(target).deleteIdempotently(
            asset.ref, asset.version, decision, jobRef
        )
        checkpoint.recordSafeOutcome(target, result)

    if checkpoint.allRequiredTargetsVerified():
        return COMPLETED_FOR_DEFINED_SCOPE
    return PARTIAL_WITH_RETRY_AND_OWNER
~~~

Pseudocode illustrates **accountability structure**, not runnable code. Distributed implementations must establish **transaction boundaries, worker permissions, ledger protection, retries, and hold/event consistency**. A `for` loop does not make DB, object store, message broker, and partner calls atomic.

### Why Maintain a Deletion Ledger?

Ledgers track **`rule`/`version`/`asset reference`/`target`/`outcome`**, enabling systems to:

- Detect completed runs and **avoid redundant operations**.
- Resume unfinished targets after crashes or restarts.
- Prevent resurrecting deleted records during old snapshot restores.
- Supply audit proof without retaining deleted raw data.

Ledgers carry privacy risks if references link to individuals; enforce **scoping, permissions, retention, export limits, and no sensitive plaintext**. Never let a ledger become a long-term copy of source records.

## 16. Java/Spring Boot: Coordinating Policy-Driven Deletion

In Spring Boot, separate **eligibility evaluation**, **conditional state transition**, **transactional outbox dispatch**, and **per-store deletion adapters**. Combining everything in one method risks committing DB deletion while S3/Redis fails, or vice versa.

### 16.1. Decision Data Model

~~~java
package com.example.lifecycle;

import java.time.Instant;

public record DeletionDecision(
    String assetRef,
    long assetVersion,
    String ruleRef,
    boolean eligible,
    String reasonCode,
    Instant evaluatedAt
) {}
~~~

Production records need **tenant scopes, purposes, holds, and richer versioning**, or links to a trusted decision record; this snippet demonstrates keeping raw personal data out of decision DTOs.

### 16.2. Scheduling Deletion with Transactional Checks and Outbox

~~~java
package com.example.lifecycle;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeletionSchedulingService {

    private final ApprovedDeletionPolicy policy;
    private final ManagedExportRepository exports;
    private final DeletionOutboxRepository outbox;

    public DeletionSchedulingService(
        ApprovedDeletionPolicy policy,
        ManagedExportRepository exports,
        DeletionOutboxRepository outbox
    ) {
        this.policy = policy;
        this.exports = exports;
        this.outbox = outbox;
    }

    @Transactional
    public void scheduleIfEligible(
        TrustedDeletionWorkerIdentity worker,
        String tenantRef,
        String exportRef
    ) {
        worker.requireAuthorizedTenant(tenantRef);

        // Verify inside transaction/lock or appropriate version boundary.
        ManagedExportMeta current =
            exports.lockAndLoadMetadata(tenantRef, exportRef);

        DeletionDecision decision = policy.evaluateCurrent(current);
        if (!decision.eligible()) {
            exports.recordSafeDecision(current, decision.reasonCode());
            return;
        }

        // Transition state only if object/policy did not shift.
        exports.markDeletePendingIfVersionMatches(
            tenantRef, exportRef, decision.assetVersion()
        );

        // Outbox shares the transaction with state change, metadata only.
        outbox.insertIfAbsent(
            tenantRef,
            exportRef,
            decision.assetVersion(),
            decision.ruleRef(),
            "DELETE_MANAGED_EXPORT"
        );
    }
}
~~~

**`ApprovedDeletionPolicy`, `ManagedExportRepository`, `DeletionOutboxRepository`, `TrustedDeletionWorkerIdentity`, and `ManagedExportMeta` are hypothetical components.** The snippet **does not compile standalone** and does not implement a full retention policy. `markDeletePendingIfVersionMatches` must **check affected row counts**, and transactions must guard against holds or purposes shifting between evaluation and commit to avoid TOCTOU races.

### 16.3. Why Use an Outbox?

Suppose the DB marks `DELETE_PENDING` and then a worker calls an external object delete. Both cannot natively share one ACID transaction. If the service crashes after commit before dispatching, a **same-transaction outbox** lets another worker recover. Downstream message adapters must be **idempotent** and checkpointed against duplicate delivery.

Outboxes do not make multi-service operations atomic. Where strong consistency or error prevention is vital, use **leased claims, version checks, business freezes, or reconciliation**. Never let an outbox skip hold/purpose checks at actual deletion time.

### 16.4. Schedulers Must Not Blindly Wipe Candidates

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class DeletionCandidateScanExample {

    private final DeletionCandidateCoordinator coordinator;

    public DeletionCandidateScanExample(
        DeletionCandidateCoordinator coordinator
    ) {
        this.coordinator = coordinator;
    }

    @Scheduled(fixedDelayString = "${deletion.scan.delay.ms:60000}")
    public void scan() {
        // Bound candidate batch size; do not load full customer objects.
        coordinator.enqueueNextApprovedBatch();
    }
}
~~~

**`DeletionCandidateCoordinator`** is hypothetical; **`@Scheduled`** executes only when scheduling is enabled and properly configured. One minute is a technical placeholder, **not a general deletion SLA**. Multi-instance deployments require concurrency guards (leases, claims, idempotency, transactions, monitoring) rather than assuming one instance runs alone.

**Configuration note:** **`deletion.scan.delay.ms`** is illustrative; declare or verify defaults in application configuration. Never deploy examples to production without full protective controls.

## 17. Database Deletion: Transactions, Scope, and Integrity

**Deleting the wrong record** can be just as severe as **over-retaining expired records**. Avoid imprecise `WHERE` clauses or acting on stale candidate lists without revalidation.

### 17.1. Deleting an Approved Payload Row

~~~sql
-- Example SQL: managed_export_payloads holds payloads already
-- approved by DeletionSchedulingService in the ledger.
DELETE FROM managed_export_payloads
WHERE tenant_ref = :authorized_tenant
  AND export_ref = :approved_export_ref
  AND asset_version = :approved_asset_version
  AND lifecycle_state = 'DELETE_APPROVED';
~~~

`DELETE_APPROVED` must be set by a trusted workflow, never client input. Verify deleted row counts against expectations; **0 rows does not prove completion**. Never delete the payload and ledger simultaneously if other adapters still need the ledger for retries.

### 17.2. Deleting One Field Instead of the Entire Record

~~~sql
-- Assumes rule ended purpose only for delivery note;
-- other hold/purpose checks verified under proper locking.
UPDATE order_delivery_details
SET optional_delivery_note = NULL,
    record_version = record_version + 1
WHERE tenant_ref = :authorized_tenant
  AND order_ref = :approved_order_ref
  AND record_version = :expected_record_version
  AND lifecycle_state = 'NOTE_DELETE_APPROVED';
~~~

Setting `NULL` does not instantly erase values from database physical history, WAL/backups, or audits. If schemas require `NOT NULL` or derivatives rely on that field, coordinate schema changes with the business instead of breaking constraints for a quick wipe.

### 17.3. Cascading Deletes

**`ON DELETE CASCADE`** works cleanly when every child of an aggregate shares the exact same lifecycle, yet **fails** on audit tables, vouchers, or children with distinct purposes/retention. Before enabling:

1. Map PK/FK relationships and tenant boundaries.
2. Verify which children truly share retention periods and hold conditions.
3. Verify row counts and side effects on test fixtures.
4. Test partial holds and children with differing retention.
5. Check outbox, event, index, and downstream consumer behavior.

### 17.4. Transactions Do Not Span the Entire Ecosystem

A DB transaction guarantees consistency between **source state and an outbox row in the same DB**. It **does not commit or roll back** object storage deletes, Redis keys, BI tables, or partner records. Use **sagas/process managers, idempotent retries, and reconciliation** matched to system complexity.

## 18. Distributed Deletion: Replays, Retries, and Preventing Resurrection

In event/CDC systems, deleting a source record emits a **tombstone** so consumers clean up copies. Yet if an older event replays after the delete marker, deleted data **gets recreated**.

### Scenario

~~~text
T1: Profile event v8 written to broker.
T2: Profile reaches deletion eligibility and emits deletion marker v9.
T3: Consumer reads deletion marker, removes derived copy.
T4: A historical replay job re-emits profile event v8.
T5: Consumer skips version checks and recreates profile v8.
~~~

**This is a resurrection bug**: the deletion rule ran once, yet data failed to stay deleted. Block **older writes/replays predating an active deletion generation or processed version**.

### Controls to Consider

- Use **`asset_ref` + version/`deletion_generation`** to detect events older than an active delete.
- Consumers check ordering/versions or **deletion ledgers/tombstones** before recreating records.
- Propagate **metadata-only deletion events**, never placing raw payloads inside tombstones.
- Enforce **ACLs and retention** across brokers, retries, DLQs, and replay archives.
- Use **idempotency keys** so repeated deletion commands cause no side effects.
- Validate current permissions/purposes/record state before applying late partner callbacks.
- Under eventual consistency, define **tolerable propagation lag and completion criteria** rather than promising instant global deletion.

### Tombstones Also Have Retention Limits

Keeping tombstones holding linkable identifiers forever is itself data retention. Yet dropping markers too early lets **replays resurrect profiles**. Size marker/ledger lifetimes to **replay horizons, backup restores, obligations, and risk**, using minimal IDs, key management, and expiry. No single tombstone TTL fits every architecture.

### At-Least-Once Deletion Is Normal

In async architectures, duplicate delete commands arrive routinely. Adapters should return **`ALREADY_ABSENT` or `DONE_FOR_CURRENT_VERSION`** when the exact scope is already gone—while verifying version and tenant match. Never return success if the object was replaced by a newer version **outside that delete command**.

## 19. Caches, CDNs, Browsers, Search Indexes, and Materialized Views

DB deletion fails if **caches or indexes keep serving deleted content**.

### Application/Redis Caches

Cache keys may embed reference IDs or raw identifiers. Design scoped keys with enough mapping to invalidate cleanly without building a reverse index full of PII just to delete caches. **TTLs bound serving lifetimes**, yet do not prove payloads vanished from dumps/replicas/backups.

### Search Indexes

Indexes can store **hidden fields, snippets, and tokens**. When deleting/clearing fields, update/delete index documents accordingly; ensure reindexing never pulls from stale snapshots and revives deleted values. Test search endpoints and previews post-deletion, not just detail pages.

### CDNs and HTTP Caching

CDN purges hit provider edges/paths/keys with finite propagation time. **`Cache-Control: no-store`** directs compliant caches not to store sensitive responses, yet **cannot recall data already downloaded or copied**. Never confuse **`no-cache`** (stored, requires revalidation) with `no-store`.

### Browsers/Service Workers/Offline Storage

Data can persist in Cache API, IndexedDB, or local downloads. Logout and account deletion can clear app-managed storage where appropriate, yet **cannot guarantee wiping physical copies**, screenshots, or device backups on user devices.

### Materialized Views

Summary tables can still contain `customer_ref`, small groups, or identifiable combinations. Assess **linkability and output role** before skipping subject-level deletion. Materialized views can silently refresh stale expired data if source lineage is unmanaged.

## 20. Object Storage, Versioning, and Attachments

Object storage behaves differently from relational DBs. Deleting the **current object** in versioned buckets often inserts only a **delete marker**, leaving prior versions and replicas readable.

### Factors to Address

- **Bucket/container/namespace** and tenant isolation.
- **Object keys free of unnecessary PII** wherever feasible.
- **Object version IDs**, delete markers, and versioning rules.
- **Storage lifecycle rules**, incomplete multipart uploads, and temp uploads.
- **Cross-region/multi-region replication**, permissions, and sync lag.
- **Metadata and previews**, thumbnails, OCR text, and searchable extracts.
- **Presigned URLs/download grants**, sessions, and recipient downloads.
- **Backup and archive tiers**, access/restore procedures.

An object absent from normal listings yet still readable by explicit version ID fails deletion completeness when policy covers all in-scope versions.

### Illustrative Procedure

~~~text
1. Identify object_ref + tenant + approved version set.
2. Recheck holds/purposes and permissions; block new link issuance.
3. Revoke system-controlled grants/links.
4. Delete exact object versions in approved scope.
5. Handle previews/thumbnails/OCR/indexes and replicas per policy.
6. Verify state at storage; record per-step status.
7. Track recipient copies and backups under separate obligations.
~~~

Never run wildcard prefix deletes that sweep up data belonging to other tenants or purposes sharing similar names.

## 21. Backups and Restores: Limits of Immediate Deletion

Backups protect disaster recovery. Deleting a production object **does not automatically erase it from every snapshot**. Selective per-record deletion inside immutable backups may be impossible or break backup chain integrity.

### Reasonable Control Model

| Goal | Controls to evaluate |
| --- | --- |
| Restrict access to expired data inside backups. | Encryption, narrow permissions, monitored restores, ban routine reporting off backups. |
| Bound backup lifetime. | Dedicated schedules, version counts, lifecycles, obligations, approved owners. |
| Prevent resurrecting deleted data on restore. | **Deletion ledger/tombstones/reconciliation** post-restore before opening live access. |
| Confirm expired backups are disposed. | Evidence from backup schedules, lifecycles, and verification checks. |
| Keep deleted data out of test environments. | Never copy raw backups to staging; use synthetic fixtures or vetted workflows. |

### Restore Scenario to Test

1. Day A: record holds old delivery details.
2. Day B: details reach eligibility and are deleted from source DB.
3. Day C: backup taken before Day B is restored.
4. If the app opens immediately, users or consumers read back deleted data.

Restores must **reconcile against current policies and deletion ledgers before serving**. Reapply deletion events, clear caches/indexes, verify ACLs, and hold traffic until clean. Never wipe data currently under legal hold or other duties using stale ledgers; reconciliation must honor active versions and rules.

### Cryptographic Erasure Requires Strict Preconditions

Key deletion equals undecryptability **only if** every target copy was properly encrypted, dedicated keys were cleanly isolated, and zero plaintext or recoverable key copies survive. If one key protects multiple records, wiping it breaks data still needing retention. **Never treat "key deleted" as absolute proof** without auditing key hierarchies, HSM/KMS, replication, and plaintext exports.

## 22. Logs and Audits: Avoid Creating Data Just to Prove Deletion

To prove deletion rules ran, teams are often tempted to archive **before/after snapshots**. That defeats data minimization.

### Minimal Audit Event

~~~json
{
  "deletion_job_ref": "del-job-demo-204",
  "rule_ref": "DEL-TEMP-EXPORT-001:v2",
  "asset_ref": "managed-export-demo-042",
  "asset_version": 7,
  "tenant_scope_ref": "tenant-demo-a",
  "target_system": "managed_object_storage",
  "step": "DELETE_APPROVED_OBJECT_VERSIONS",
  "decision": "ELIGIBLE",
  "outcome": "VERIFIED_FOR_MANAGED_SCOPE",
  "attempt": 2,
  "evaluated_at": "2026-11-30T07:30:00Z",
  "completed_at": "2026-11-30T07:31:00Z",
  "reason_code": "retention_expired_no_applicable_hold",
  "correlation_ref": "corr-demo-920"
}
~~~

**Completely synthetic data.** References and timestamps can still correlate to people or transactions; audits require their own **labels, permissions, retention, and export limits**. Never record **addresses, names, tokens, raw payloads, phone numbers, or secrets** to prove deletion when metadata suffices.

### Audit Outcomes Must Be Specific

| Outcome | Meaning |
| --- | --- |
| **`NOT_ELIGIBLE`** | Fails eligibility under active rule. |
| **`HOLD_FOR_REVIEW`** | Missing evidence or exception needing evaluation. |
| **`DELETE_SCHEDULED`** | Queued, not yet deleted. |
| **`STEP_SUCCEEDED`** | Specific adapter/target reported success. |
| **`STEP_FAILED_RETRYABLE`** | Step incomplete and scheduled for retry. |
| **`PARTIAL`** | Some steps succeeded while others remain incomplete. |
| **`VERIFIED_FOR_MANAGED_SCOPE`** | Policy-defined targets within managed scope verified. |
| **`EXTERNAL_FOLLOW_UP_REQUIRED`** | Remaining recipient obligations outside direct verification. |

**Never treat `VERIFIED_FOR_MANAGED_SCOPE` as "every copy in the world vanished."** Recipient downloads or external caches sit beyond direct control; state technical limits and contractual accountability transparently.

### Retention of Deletion Evidence Itself

Accountability requires evidence, yet not **forever**. Policy must define **which metadata is kept, for how long, who reads it, and when its purpose ends**. Once evidence expires, it needs its own deletion rule to avoid storing audits indefinitely.

## 23. Right to Erasure and Data Subject Requests

Two related yet distinct flows exist: **scheduled lifecycle deletion** and **handling subject erasure requests** under applicable rules and policies.

### Scheduled Deletion Flow

Systems identify candidates via schedules and purposes, verify eligibility, execute, verify, update ledgers, and reconcile copies.

### Request Intake Flow

1. Receive request through approved channels; verify identity/authority minimally as needed.
2. Identify **subject/tenant/record scope**; avoid collecting extra ID documents just to process simple requests.
3. Map affected systems/assets via the data inventory.
4. Assess processing conditions, retention duties, holds, and valid exceptions.
5. Decide **delete, restrict use, retain with justification, request clarification**, or other approved actions.
6. Execute per scope, sync copies, and notify recipients where needed.
7. Respond to requester within applicable scope and deadlines without disclosing third-party records.
8. Log minimal metadata of decisions, states, and notices.

### Avoid Two Extremes

**Not every** erasure request executes unconditionally on the spot, as preservation duties or processing grounds may apply. **Nor** may every historical record stay forever under a vague "needed for audit" excuse. Decisions need **specific purposes, scopes, schedules, and substantiated exceptions**.

### Subject Matching Is High Risk

Matching records solely by **name or phone number** risks colliding across people. One person may also span multiple accounts, tenants, or roles. Build reliable matching so you **never delete someone else's data** while avoiding creating an unnecessary central super-identity store. Third-party data inside free text or attachments also needs handling within feasible bounds.

## 24. Multi-Tenancy, Execution Authority, and Preventing Over-Deletion

A deletion worker holding bulk delete privileges is a **high-sensitivity component**, even without human users.

### Defensive Measures

- **Least privilege:** service identities hold permissions strictly for required stores and operations; separate policy approvers from job operators where appropriate.
- **Tenant scoping:** `tenant_ref`, dataset scopes, and object keys come from trusted sources.
- **Strong authorization:** deletion trigger APIs never accept arbitrary client-supplied tenants or wildcards.
- **Batch limits:** cap records per run; monitor blast radius; support emergency kill switches.
- **Version/concurrency:** never delete a newer version created after candidate evaluation.
- **Separation of duties:** changing schedules or lifting holds requires change control and privilege separation.
- **Appropriate immutable evidence:** protect audit logs from tampering while respecting audit retention.
- **Incident response:** if over-deletion occurs, halt jobs, preserve metadata, and execute controlled recovery.

### Never Let Admin Access Override All Holds

A DBA may administer databases yet **has no authority to override legal retention decisions**. Separate configuration, approval, execution, and review rights. Any emergency override must be pre-designed with scope, approvers, audits, and post-review.

### Sanity Checks on Mass Deletion

If a batch picks 50,000 candidates instead of the usual 500 due to misconfiguration, **anomaly thresholds** should trigger verification or pause automatically per policy. No single number fits every system; calibrate to scale and impact. Never wipe everything a buggy SQL query returns just because the syntax is valid.

## 25. Measuring Deletion Rule Effectiveness

Counting **rows deleted** is insufficient. A job can delete millions of wrong rows or report success while caches and snapshots stay untouched.

| Metric | Explanation | What to avoid |
| --- | --- | --- |
| **Eligibility coverage** | % of in-scope assets evaluated on schedule | Skipping hard-to-scan stores to claim 100% coverage |
| **Past-due backlog** | Data past deadline yet incomplete per policy | Counting valid holds indiscriminately as errors |
| **Deletion completion latency** | Time from eligibility/due to scoped outcome | Using low latency to hide missing targets |
| **Partial failure rate** | Jobs with at least one unfinished step | Marking complete when only the DB succeeded |
| **Hold aging** | Age of holds/exceptions and review cadence | Leaving "pending" items indefinitely |
| **Unexpected deletion rate** | Detected out-of-scope deletions | Treating zero reported incidents as proof of zero bugs |
| **Reappearance after deletion** | Records revived via replay/restore/batches | Checking APIs only right after `DELETE` |
| **Downstream reconciliation coverage** | How many copies/systems processed/reconciled | Equating "event sent" with "consumer deleted" |
| **Data-copy inventory coverage** | % of storage paths with owners, retention, adapters | Governing main tables while ignoring exports/logs/tests |
| **Evidence privacy leakage** | Audits/tickets/logs containing unneeded raw payloads | Measuring by collecting new sensitive copies |

### Define Clear Denominators

~~~text
eligible_assets = assets meeting rule criteria at checkpoint
evaluated_assets = assets actually inspected
completed_assets = assets verified across defined scope
held_assets = assets under active valid holds
partial_assets = assets with mandatory steps unfinished

completion_rate =
    completed_assets / eligible_assets
    (when eligible_assets > 0 and cohort timing is defined)
~~~

**Never lump `held_assets` into "deleted"** to inflate completion rates. Nor flag validly held assets as violations. If cohorts shift mid-run, freeze a **cohort cutoff timestamp** so metrics do not drift unpredictably.

### Policy-Dependent SLAs/SLOs

No single deletion SLA spans every industry. Revoked credentials demand near-instant action; certain logs or backup lifecycles follow periodic schedules. Define **request response time, access revocation time, source deletion time, copy reconciliation time, and exception handling time** separately.

## 26. Testing: Proving No Erroneous Deletion and No Over-Retention

Deletion rule testing must cover **positive, negative, boundary, race, failure, and restore** cases using synthetic fixtures—never running destructive tests against production outside approved workflows.

| Test category | Synthetic fixture scenario | Expected outcome |
| --- | --- | --- |
| **Before deadline** | Asset still within active schedule. | Not marked `ELIGIBLE`; no deletion. |
| **Exactly at deadline** | Clock matches inclusive/exclusive boundary. | Exact time-semantics match, zero off-by-one drift. |
| **Calendar arithmetic** | Month-end, leap year, DST transitions. | Deadline matches approved schedule. |
| **Wrong start event** | `created_at` differs from `business_closed_at`. | Uses right business anchor, not blindly `created_at`. |
| **Other valid purpose** | Marketing expired while transactional stays active. | Stops marketing use; retains transaction data properly. |
| **Active hold** | Valid hold covers exact asset/version. | Preserves scoped data; records review checkpoint. |
| **Hold outside scope** | Hold on another case in same tenant. | Does not unnecessarily freeze whole tenant. |
| **Hold expires/released** | Hold lifted by authority. | Re-evaluates and proceeds if all checks pass. |
| **Missing rule/reference** | Rule registry or `start_event` unavailable. | Never deletes blindly; bounded hold/retry/escalation. |
| **Cross-tenant** | Two tenants share identical `export_ref`. | Touches only the verified tenant's asset. |
| **Changed version** | Asset v7 approved, bumped to v8 pre-delete. | Rejects deleting v8 under v7 decision; re-evaluates. |
| **Deletion idempotency** | Worker receives identical command twice. | Zero unintended side effects; consistent outcome. |
| **Concurrent jobs** | Two instances claim one asset. | Coordinated single logical execution; conflict-free checkpoints. |
| **Database failure** | Transaction rolls back pre-commit. | Does not record "deleted" or lose retry command. |
| **External adapter failure** | DB succeeds while object store fails. | `PARTIAL`, preserves checkpoint, retries failed target. |
| **Stale cache** | Cache keeps payload after DB wipe. | Blocked from serving; adapter clears and reconciles. |
| **Search reindex** | Index rebuilds from stale snapshot post-delete. | Deleted snippets do not reappear. |
| **Event replay** | Old v8 arrives after deletion v9. | Consumer blocks resurrection. |
| **Retry/DLQ** | Delete event redelivered or lands in DLQ. | Safe retries with dedicated permissions/retention. |
| **Versioned object** | Object holds multiple versions/delete markers. | Purges in-scope versions, not just current pointer. |
| **Backup restore** | Restoring snapshot containing deleted record. | Reconciles ledger/policy before serving traffic. |
| **Downstream partner** | Export already sent to partner. | Tracks obligations/confirmations; avoids claiming full wipe unverified. |
| **Audit minimization** | Synthetic record contains canary secret marker. | Ledgers/logs/tickets record metadata only, zero raw values. |
| **Evidence retention** | Audit event passes its own expiry. | Evidence governed by its own disposal rule, not forever. |
| **New field/schema** | Source adds sensitive column or copy path. | Contract/lineage test flags rule/data-map updates needed. |

### Measuring Real Outcomes

Do not stop at asserting **HTTP 200 or `DELETE` returned 1 row**. Inspect state across **in-scope managed systems**, search for synthetic canaries inside caches/indexes/object versions/derived tables, confirm zero resurrection after replay/restore, and reconcile audit checkpoints.

For media prohibiting byte-level inspection, rely on **provider API confirmations and backup lifecycle controls**. State test limits honestly rather than claiming absolute physical erasure everywhere.

## 27. Gherkin: Acceptance Criteria

~~~gherkin
Feature: Purpose-aligned deletion rules

  Scenario: An active purpose prevents premature deletion
    Given a contact field has an expired optional marketing purpose
    And an approved transactional purpose still requires its managed copy
    When the deletion eligibility engine evaluates the field
    Then use for the ended marketing purpose is stopped as required
    And the transactional copy is not deleted without its own eligibility
    And the decision records only necessary metadata

  Scenario: An approved hold prevents scoped deletion
    Given an export has reached its retention deadline
    And an approved hold applies to this export version
    When a scheduled deletion job runs
    Then this export is not deleted while the hold remains applicable
    And the hold is scheduled for authorized review
    And unrelated exports are not retained because of this hold

  Scenario: A deletion retry is idempotent
    Given a managed export was deleted from its object storage
    And the deletion event is delivered again
    When the deletion adapter processes the repeated command
    Then the existing completed step stays verified
    And no unrelated object version is deleted
    And the job does not duplicate sensitive payloads in logs

  Scenario: A failed cache deletion produces a partial outcome
    Given a record is eligible under the approved deletion rule
    And database deletion succeeds
    But the cache adapter fails
    When the orchestrator records the deletion outcome
    Then the job state is partial rather than completed
    And the failed target is retried under bounded recovery policy

  Scenario: Replaying old events cannot resurrect deleted data
    Given a deletion marker at version nine has been processed
    When an older create event at version eight is replayed
    Then the consumer does not recreate the deleted data
    And the replay is recorded using minimal metadata

  Scenario: Backup restore does not bypass deletion history
    Given a backup predates an approved deletion
    When the backup is restored for service recovery
    Then current deletion decisions are reconciled before data is served
    And stale permissions or exports are not silently reactivated

  Scenario: A request to erase data is evaluated by scope
    Given a verified subject requests deletion of their data
    And different records have different active purposes and holds
    When the request is evaluated
    Then the system applies each approved rule to its correct scope
    And it does not delete other subjects' records
    And it does not claim full completion while required actions remain
~~~

These scenarios are **target acceptance criteria**, not executed test results. Integration suites should run on synthetic fixtures and test mocks/adapters to avoid harming unintended assets.

## 28. Safe Rollout and Operations for Deletion Rules

**Changing a deletion rule** carries far higher blast radius than changing a read rule. Roll out in stages with validation before enabling destructive execution.

### Phase 1 — Inventory and Design

- Identify assets, owners, field/purpose mappings, labels, and copies.
- Verify retention schedules, `start_event`, obligations, and exceptions.
- Define deletion actions per store; separate managed vs. external scopes.
- Standardize reason codes and rule versions for audit/investigation.

### Phase 2 — Non-Destructive Dry Run

- Run the **eligibility engine in evaluate-only mode**, deleting nothing.
- Aggregate candidate counts per tenant/asset type/period.
- Cross-check samples with owners, especially **near-deadline and held records**.
- Verify time math, schedule versions, and dependencies.
- Keep full customer profiles out of dry-run reports; use authorized metadata/aggregates.

**Dry runs do not verify deletion adapters.** They catch mis-scoped candidate rules prior to execution.

### Phase 3 — Scoped Rollout and Enforcement

- Enable first on **pilot asset classes or synthetic test tenants**.
- Verify every adapter and ledger, testing idempotency/retries/partial failures.
- Enforce **max batch sizes, rate limits, kill switches, and anomaly alerts**.
- Expand gradually across approved assets with status dashboards.
- If dual-running rule versions, prevent **two rules from overlapping destructively**.

### Phase 4 — Continuous Reconciliation

- Monitor backlogs, hold aging, adapter success, and post-replay resurrections.
- Audit targets lacking adapters or downstream confirmations.
- Run periodic restore drills using synthetic data, verifying permissions and ledgers post-restore.
- Re-review rules whenever new SDKs, sharing channels, partners, or data types appear.

### Rollback Is Not Blindly Restoring Deleted Data

If a buggy rule runs, **halt further deletions**, patch logic, run incident response, and evaluate authorized recovery. Never bulk-restore deleted datasets just to "roll back code," as restores risk reviving records whose retention expired or that were validly erased.

## 29. End-to-End Scenario: Deleting Shipping Exports and Linked Records

### 29.1. Context

An e-commerce platform runs:

- **orders**: order IDs, timestamps, statuses, transaction details.
- **delivery_details**: delivery locations and contact details.
- **managed_partner_exports**: temporary carrier export files in object storage.
- **carrier_download_grants**: partner access/links.
- **Redis/cache and search index**: references or previews of export contents.
- **audit/deletion ledger**: metadata on grants and deletions.
- **backups and data warehouse**: copies with independent lifecycles.

When an export reaches expiry under internal schedules, engineering proposes running:

~~~sql
-- ANTI-PATTERN: trying to wipe source data using export conditions.
DELETE FROM orders
WHERE created_at < :some_cutoff;
~~~

### 29.2. Why Is This Wrong?

1. **Wrong asset:** the rule governs temporary exports yet wipes the source `orders` table.
2. **Wrong anchor:** `created_at` may not reflect the export's retention anchor.
3. **Ignores purposes:** orders may carry active obligations or valid retention bases.
4. **Ignores holds:** disputed cases may require preserving specific records.
5. **No tenant/scope bounds:** broad conditions threaten multiple parties.
6. **No versioning/approval:** records updated after cutoff calculation risk deletion.
7. **Misses copies:** files, links, caches, and partner copies persist.
8. **No evidence:** knowing DB rows deleted proves nothing about full rule execution.

### 29.3. A Better Flow

~~~mermaid
sequenceDiagram
    participant SCH as Schedule/Rule Registry
    participant W as Deletion Worker
    participant DB as Managed Export DB
    participant OBJ as Object Storage
    participant C as Cache/Search
    participant P as Partner Follow-up
    participant L as Deletion Ledger
    W->>SCH: Resolve approved retention + start event
    SCH-->>W: Versioned rule and deadline
    W->>DB: Load current export metadata and relevant holds
    DB-->>W: Asset scope, version, purpose/hold status
    W->>L: Claim eligible deletion generation
    L-->>W: Scoped claim accepted
    W->>DB: Revoke managed grant / mark DELETE_PENDING
    W->>OBJ: Delete approved object versions
    OBJ-->>W: Outcome for managed versions
    W->>C: Invalidate managed cache/index
    C-->>W: Outcome / remaining targets
    W->>P: Request downstream handling when required
    P-->>W: Ack or pending external evidence
    W->>L: Record per-target status and reconciliation
~~~

Diagram is a **conceptual model**—a simple sequential diagram alone does not resolve all races/transactions. Design permission rechecks, retries, and commit ordering per actual systems.

### 29.4. Possible Outcomes

| Scenario | Proper outcome |
| --- | --- |
| Export due, no remaining purpose/hold | Revoke links, delete managed copy per rule, reconcile caches/indexes, update ledger. |
| Export due yet hold covers exact version | Hold per scope and review schedule; never extend across the whole customer DB. |
| Export deleted, Redis fails | `PARTIAL`; never report complete. |
| Carrier already downloaded export | Follow recipient obligations; revoking links never "erases downloads." |
| New export version generated concurrently for valid purpose | Old claim never deletes new version; separate rule/retention applies. |
| Backup holds deleted export | Keep backup per approved policy; block resurrection on restore. |
| Aggregated report holds only province and counts | Assess linkability and retention of derived dataset independently of export rights. |

## 30. Practical Exercise: Building Deletion Rules for a Scheduling Platform

### 30.1. Prompt

A multi-tenant scheduling platform stores:

~~~text
appointment_ref, tenant_ref, location_code, service_type,
appointment_time, appointment_status, customer_ref,
contact_email, contact_phone, optional_note,
created_at, completed_at, cancelled_at, updated_at
~~~

Beyond **`appointments`**, the system includes:

1. **`notification_jobs`** sending reminders over selected channels.
2. **`temporary_calendar_exports`** generating ICS/CSV files shared with assigned clinics.
3. **Redis** caching schedule details and partial contacts.
4. **Search index** for scheduling intake staff.
5. **Analytics** reporting appointment counts per clinic/week.
6. **Audit logs** (access/error) and a deletion ledger.
7. **Object storage** with versioning and scheduled backups.
8. **Staging** which previously cloned production data.
9. **A dispute case** requiring a hold on specific appointments.

Business owners approved **separate retention schedules** for appointments, temp notifications, calendar exports, audits, and reports. The exercise **provides no fixed day counts**: learners must use symbolic `schedule_ref` and explicit assumptions rather than guessing legal periods.

### 30.2. Requirements

1. Draw a **data map** showing each asset, copy, recipient, owner, and practical deletability.
2. Build a **purpose-to-field mapping** for booking, reminders, calendar exports, and weekly/clinic reporting.
3. Define **three deletion rules** for `notification_jobs`, `temporary_calendar_exports`, and `optional_note`, explaining differences in start anchors.
4. For each rule specify **`rule_id`, version, `schedule_ref`, scope, `eligible` conditions, `not-eligible` conditions, actions, owner, audits, and review triggers**.
5. Explain why `status = CANCELLED` on an appointment does not automatically authorize deleting all data.
6. Handle **`contact_email`** no longer needed for reminders while validly retained for another purpose.
7. Design a **hold** covering two appointments in tenant A without freezing all of tenant A or tenant B.
8. Write candidate selection queries **by tenant/`retention_due_at`** handling rule versions and holds.
9. Describe actions across **versioned ICS/CSV files, grants, Redis, search, and backups**.
10. Define how to stop **retries from recreating `notification_jobs`** after an old job is deleted.
11. Design a **minimal deletion ledger** distinguishing managed-scope outcomes from recipient follow-up.
12. Propose at least **ten tests**: pre-due, at-due, hold, multi-purpose, cross-tenant, stale version, retry, partial failure, backup restore, log leakage, and evidence retention.
13. Build a **dry-run report** showing eligible, held, partial, and unknown counts without leaking real `contact_email`s.
14. Describe response steps if a faulty `start_event` causes a rule to select 10,000 wrong records.
15. Explain why **hiding appointments in the UI** cannot replace deletion rules and when soft-delete acts solely as an interim step.

### 30.3. Reference Solution Hints

| Asset | Purpose | Illustrative rule logic |
| --- | --- | --- |
| **`notification_jobs`** | Send scheduled reminders when permitted | Once job ends/unneeded, calculate per schedule, halt out-of-purpose retries; wipe payloads on schedule, keep minimal audit separately. |
| **`temporary_calendar_exports`** | Temporary download/sharing of assigned clinic schedules | At expiry without holds, revoke links, delete managed object versions, invalidate previews/caches, track recipients. |
| **`optional_note`** | Free-text prep note for appointment | Field-delete once purpose ends while keeping `appointment_ref`/status if obligations persist; never auto-wipe whole row. |
| **`analytics counts`** | Total appointments per clinic/week | Govern retention and inference risks on derived dataset; never keep source personal data merely to maintain summary tables. |

**Technical deadline phrasing example:** an export rule can express duration as "from export readiness until deadline in `approved_calendar_export_schedule`," rather than inventing fixed days. Dispute holds evaluate strictly the linked **assets/versions/cases**, logging reason codes, review schedules, and re-evaluating upon release.

### 30.4. Grading Rubric

| Criterion | Mastery indicators |
| --- | --- |
| **Rule correctness** | Accurate assets, anchors, versions, purposes, and exception conditions. |
| **Scope protection** | Tenant/record/field boundaries enforced; zero over-deletion. |
| **Retention alignment** | Never fabricates day counts or converts classification labels into deadlines. |
| **Deletion semantics** | Distinguishes field/hard/soft deletes and lingering copies in backups/versions. |
| **Distributed safety** | Idempotency, checkpoints, retries, zero resurrection after replay/restore. |
| **Evidence** | Per-target outcomes, minimal audits, honest claims about downstream limits. |
| **Testing** | Covers boundaries, conflicts, partial failures, unauthorized attempts, negative cases. |
| **Operational review** | Dry-runs, volume anomaly thresholds, owners, kill switches, review schedules. |

## 31. Common Deletion Rule Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Delete all records older than 90 days." | Ignores anchors, purposes, holds, scope; risks wrongful wipes. | Bind approved schedules, `start_event`, and full eligibility conditions. |
| Using `created_at` for all data types. | Deletes early or over-retains. | Define business anchors per asset. |
| Calculating deadlines from client timezones. | Shifts boundaries across offsets/DST. | Trusted server/reference timestamps, explicit semantics. |
| Treating `Restricted` label as long retention. | Violates purpose and minimization. | Labels protect data; schedules govern lifecycles. |
| Ignoring other active purposes. | Deletes needed data and corrupts transactions. | Purpose-aware eligibility per asset/field. |
| Holding all data via vague hold flags. | Broad over-retention. | Approved holds scoped by asset/case/version with review deadlines. |
| Treating holds as permanent retention. | Unprocessed backlogs linger after basis ends. | Scheduled review, release, and re-evaluation. |
| Soft-deleting and declaring "fully erased." | Raw data remains in DBs/logs/backups. | Define outcomes and execute proper physical/managed deletion. |
| Treating Redis TTL as deletion proof. | Cached data may persist in snapshots/replicas. | TTL + invalidation + persistence/backup policies. |
| Deleting current objects while ignoring versions. | Old versions remain readable. | Scope-aware versioning/replication management. |
| Deleting source while forgetting search, exports, consumers. | Data keeps leaking or gets recreated. | Data maps and adapters/reconciliation across every target. |
| Failing to block event replays. | Deleted data resurrects. | Tombstones/versions/deletion ledgers with bounded retention. |
| Non-idempotent retry jobs. | Duplicate side effects; cross-asset errors. | Operation keys, version guards, checkpoints. |
| Marking "completed" when one adapter fails. | False compliance while data remains. | `PARTIAL` + bounded retries + verification. |
| Deleting evidence alongside payloads. | Loses state for retries and proof. | Separate, minimal metadata ledger with explicit retention. |
| Copying before/after values into audits. | Spawns a new long-lived PII store. | Log references, rules, outcomes when sufficient. |
| Deleting by unverified name/phone matches. | Risks wiping another person's data. | Authoritative subject/object matching. |
| Blindly restoring backups for "service recovery." | Revives policy-deleted records. | Reconciliation before serving traffic. |
| Copying production to staging and forgetting cleanup. | Real data lingers in weaker environments. | Synthetic fixtures; data maps/retention for all environments. |
| Deploying rule changes straight to full production. | Risks mass out-of-scope wipes. | Dry-runs, approvals, canaries, batch caps, kill switches. |
| Trusting SQL `DELETE` 1 row means wiped everywhere. | Ignores replicas, backups, recipients. | Per-target verification with clear limits. |
| Keeping deletion ledgers forever. | Accumulates linkable identity metadata. | Dedicated purpose and deletion schedule for evidence. |

## 32. Deletion Rule Approval Checklist

1. **Assets and owners clear?** Does the rule name exact tables, fields, files, exports, or derived datasets?
2. **Purpose-to-field mapping complete?** Do other active purposes rely on the same fields/records?
3. **Schedule approved?** Zero invented day counts or durations derived from security labels?
4. **Start event accurate?** Creation, completion, cancellation, publication, or other trusted source event?
5. **Time semantics explicit?** UTC, calendar days, timezones, month-ends, inclusive/exclusive bounds?
6. **Eligibility complete?** Purpose, tenant, record/field, permissions, and active holds verified?
7. **Holds/exceptions bounded?** Owner, rationale, asset scope, version, review, and release defined?
8. **Deletion method chosen?** Hard, field, soft transition, anonymization, or access revocation?
9. **Derived data mapped?** DB, cache, search, events, exports, files, logs, backups, testing, partners?
10. **Child over-deletion prevented?** FKs/cascades, referential integrity, multi-purpose separation?
11. **Jobs idempotent?** Safe retries, duplicate commands, concurrent workers, deletion generations?
12. **Resurrection prevented?** CDC, replays, restores, stale snapshots, cache rehydration?
13. **Version control enforced?** Rule, schedule, source asset, hold, and target object versions?
14. **Worker privileges narrow?** No wildcard tenants or unapproved admin rights?
15. **`PARTIAL` states and retries supported?** Never marked complete when only one target succeeded?
16. **Evidence minimal?** Zero raw PII/secrets copied into audits or tickets?
17. **Deletion evidence has separate retention?** Ledgers never become permanent identity stores?
18. **Backup/restore reconciliation ready?** Prevents re-serving deleted data?
19. **Downstream follow-up owned?** Clear limits on recalling downloads/partner copies?
20. **Boundaries and negative tests included?** Pre-due, holds, differing scopes, races, errors?
21. **Dry-runs and canaries required before destructive sweeps?** Anomaly kill switches ready?
22. **Metrics use honest denominators?** Eligible, held, partial, unknown, policy-completed?
23. **Subject erasure request workflow defined?** Identity checks, retention duties, authorized responses?
24. **Reviews triggered by new copies/SDKs/partners?** Prevents data maps and rules from rotting?
25. **Managed-scope deletion separated from global claims?** Conclusions never outrun actual evidence?

## 33. Summary

**Deletion rules are the accountable execution layer of retention policy.** They connect **processing purposes, assets and fields, retention anchors, valid preservation conditions, deletion methods, copies, and evidence** into an automatable workflow still governed by owners and exception paths.

A sound rule does far more than hide records from a screen: it **deletes when valid needs end, prevents accidental deletion while obligations remain, blocks resurrection via replays/restores, handles per-target failures, and logs actual outcomes without duplicating sensitive records**. Linking deletion rules with **classification, data minimization, masking, default-deny sharing, log/backup/test protections, and per-copy purposes** enables consistent lifecycle enforcement while lowering both over-retention and wrongful-deletion risks.
