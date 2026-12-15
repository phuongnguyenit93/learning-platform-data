# Retention Exception: Governing Exceptions to Data Retention Schedules

> **Chapter:** Retention Policy Alignment  
> **Topic:** Retention Exception  
> **Scope:** Designing controlled exceptions when standard retention schedules cannot apply unchanged, tied to processing purposes, data classification, minimal necessary storage, access permissions, masking, deletion, copies, logs, backups, test data, and recipients across the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Explain **retention exceptions** and distinguish them from **retention schedules**, **legal/preservation holds**, **early disposal**, **technical delays**, **access exceptions**, and **processing purpose exceptions**.
2. Identify when an exception is necessary, who holds verification authority, and why **all data must never be kept indefinitely** under a single hold label.
3. Design an **exception record** carrying purpose, asset/record/field scope, verified basis, owner, approver, effective milestone, termination conditions, review schedule, and evidence.
4. Compute retention state after factoring **baseline schedules, multiple exceptions, disputes, preservation duties, erasure requests, early disposal, and copies with distinct lifecycles**, avoiding naive date comparisons when requirements conflict.
5. Distinguish **retaining data** from **continued permission to use or share data**; protect data held under exceptions via masking, narrow access, and purpose limits.
6. Implement exceptions across databases, caches, events, queues/DLQs, logs, search, exports, archives, backups, unstructured data, external providers, and test environments.
7. Apply **policy-as-code**, workflow states, event versioning, outboxes, idempotency, auditing, and reconciliation to enforce, conclude exceptions, and prevent expired data from resurrecting via backups.
8. Design test suites, alerting metrics, practical scenarios, and acceptance criteria ensuring exceptions never turn into a mechanism legitimizing over-retention.

## 1. What Is a Retention Exception?

**Retention** defines **for which purpose data is kept, from which event counting starts, until when, and what happens when no longer needed**. A **retention exception** is a **scoped, authorized decision** adjusting or temporarily altering part of a standard retention rule due to defined circumstances—such as a verified evidence preservation duty, dispute handling, incident investigation, early disposal of an unneeded copy, or a technical delay requiring compensating controls.

An exception does not mean **data must always stay longer**. It can:

- **Temporarily suspend a scheduled deletion step** strictly for objects requiring preservation.
- **Shorten retention** when purpose ends early and no retention obligations apply.
- **Retain a minimal evidentiary record** while deleting or restricting operational copies.
- **Move data into a narrowly restricted holding zone** excluded from routine business operations.
- **Document a temporary operational deviation** when immediate physical deletion is infeasible, paired with risk tracking, remediation, and review milestones—never turning technical limits into indefinite retention.

A credible exception answers: **Exception to which rule? For which assets/records/copies? Why needed? Who authorized it? Are usage rights still active? When is it reviewed? What happens when the exception ends?**

### 1.1. Short Example

A delivery order completed; routine delivery notes would normally be deleted under the approved lifecycle. Later, a verified dispute arises requiring **preserving certain proof-of-delivery items** during resolution. If operations places a "hold" across **the entire CustomerProfile** and lets every staff member keep viewing phone numbers, addresses, notes, and ID photos, the scope exceeds genuine need.

A better design **identifies the exact documents or events relevant to the dispute**, places what must stay inside an authorized preservation scope with clear review criteria, and continues deleting/restricting unrelated fields, files, and copies.

### 1.2. Dual Objective

Retention exceptions must simultaneously ensure:

1. **No wrongful deletion** of assets requiring retention for obligations, disputes, or approved purposes.
2. **No over-retention** of data and copies outside the exception.

These goals never conflict when policies are modeled **by scope and purpose**, rather than toggling one global flag per user.

## 2. Standard Retention Schedules Are the Starting Point

Before handling exceptions, establish each data type's **baseline retention rule**. A typical rule includes:

| Component | Question |
| --- | --- |
| Asset/category | What data: orders, images, logs, notes, OCR text, exports? |
| Purpose | Why is retention still required? |
| Trigger event | Which event starts or ends the cycle? |
| Duration/rule | Approved schedule; never guessed from file type |
| Owner | Who is accountable for the policy? |
| Action at expiry | Delete, reduce granularity, hide, isolate archive, or review? |
| Copies | Which copies fall inside scope? |
| Classifications | How sensitive is the data; provenance? |
| Legal/policy basis | Obligation source or basis verified by specialized roles |
| Evidence | How is execution proven? |

Structural example, **without assuming hypothetical legal durations**:

~~~yaml
retention_policy:
  id: delivery-note-lifecycle
  version: 3
  asset_category: personal.delivery_instructions
  purpose: active_delivery_support
  trigger: verified_delivery_task_completed
  duration_ref: approved_delivery_note_duration
  expiry_action: delete_active_value
  owner: delivery_data_owner
  copy_review_required: true
~~~

`duration_ref` must resolve from an organizationally approved decision. This lesson sets no fixed day counts; actual durations depend on purpose, data, obligations, and applicable scope.

### 2.1. Retention Aligned Across Multiple Policies

An asset may serve two approved purposes with differing lifecycles, yet that **does not automatically allow keeping and using the entire asset until the later milestone**. Check:

- Which purposes remain active;
- Which fields/records each purpose needs;
- Whether a restricted voucher record can be separated instead of holding the full profile;
- Which fields are no longer needed by any approved purpose;
- Which access and sharing permissions must halt immediately even while data remains stored.

## 3. Types of Retention Exceptions to Distinguish

| Exception type | Situation | Primary handling direction |
| --- | --- | --- |
| **Preservation/legal hold** | Preservation demand verified per workflow/authority | Pause deletion on scoped data; preserve evidence |
| **Investigation hold** | Security incident or substantiated investigation | Keep minimal evidence, restrict access, periodic review |
| **Dispute/case preservation** | Specific complaint/dispute | Keep case-relevant records/events; not whole datasets |
| **Operational recovery exception** | Recovery from major outage needs temporary restored copy | Isolate copy, clear TTL/cleanup, strict permissions |
| **Early disposal exception** | Purpose ended early or copy no longer needed | Shorten retention absent applicable preservation duties |
| **Accuracy correction** | Wrong record must leave service; audit of fix may be separate | Fix/delete active; keep narrow evidence if justified |
| **Technical deletion delay** | Immutable backups or legacy stores lack row-level deletes | Record deviation, limit access, remediate; never call fully deleted |
| **Regulatory/contractual conflict review** | Two keep/delete demands appear to conflict | Specialist review; never pick a rule blindly by name |
| **Export-copy lifecycle exception** | File needed for a matter instead of normal expiry | Keep exact needed file/version; do not open broad downloads |

**Not all of these are "legal holds."** Legal preservation holds require verification by authorized roles; a support ticket, a "critical" label, or an `investigation=true` flag never turns into a legal duty on its own.

### 3.1. Permissions and Retention Are Two Dimensions

Preserved data does not stay open for marketing, analytics, webhooks, or routine employee views. `RETAIN_FOR_EVIDENCE` generally pairs with `RESTRICT_ORDINARY_USE` once the original operational purpose ends.

## 4. What Is Not a Valid Retention Exception?

Commonly insufficient justifications:

- "Keep it in case we need it later."
- "It's encrypted, so keeping it forever is fine."
- "Backups can't delete rows, so treat retention as exempt."
- "Our data warehouse has plenty of space."
- "One employee agreed we could keep it."
- "Every field of CustomerProfile is relevant."
- "A ticket is open, so no review date is needed."
- "Just set `legal_hold=true` in the database."
- "Keep it in staging for easier debugging."
- "The user hasn't asked to delete it, so keep forever."

Exceptions need **demonstrable necessity, proper approvers, minimal scope, safeguards, and review/closure mechanisms**. When lacking, use **`NEEDS_REVIEW`**, never automatic retention extension.

## 5. Decision Model: Baselines, Exceptions, and Real Data

A common mistake is writing **`retentionUntil = MAX(baseDeadline, exceptionDeadline)`**. That works only for some fixed-date rules and breaks whenever:

- Holds apply to **specific records/fields**, not whole assets.
- Holds carry **release conditions** without fixed end dates.
- Early disposal requests conflict with separate document retention duties.
- Usage permissions expire before storage retention ends.
- Copies carry distinct policies.
- Inaccurate data must leave active service even while evidence remains.
- Two authoritative obligation sources conflict and require review rather than taking the farthest date.

### 5.1. Separating Four Decisions

For each **asset + version + field/record scope + copy + purpose**, evaluate:

1. **May retain?** Is there a valid retention basis?
2. **Must preserve?** Does an obligation or hold block deletion within a scope?
3. **May use/disclose?** Which purposes remain allowed for reading, processing, or sharing?
4. **Eligible to delete now?** Can this copy be deleted right now?

For example, a document photo may be **`must preserve`** for a case while **`may use for marketing = false`** and **`may expose to support = false`**. Mixing these dimensions lets a preservation exception accidentally widen access.

### 5.2. Decisions Compute per Copy

~~~text
Primary DB / document object
  -> baseline policy A
  -> exception E (if in scope)

Operational cache
  -> short independent lifecycle
  -> does not auto-inherit E if cache isn't required evidence

Audit/evidence vault
  -> separate purpose and permissions
  -> holds only approved evidentiary portion

Export file / recipient copy
  -> separate policy and recipients
  -> review E independently; never auto-hold every file
~~~

A hold requiring preservation of originals does not automatically force keeping **every cache, log, and analytics snapshot** under the hold.

## 6. Granularity of Exceptions: Asset, Record, Field, Version, and Copy

Exceptions become overly broad when bound only to a user or tenant.

| Scope | Example | Risk if overly broad |
| --- | --- | --- |
| Whole dataset | Log store for an approved event | Accidentally freezes logs of unrelated people |
| Tenant | Asset group for a business unit | Holds unrelated lines of business |
| Subject | One person's profile | Holds all fields/copies when one voucher suffices |
| Record/case | One disputed order | Narrower, yet still holds excess fields |
| Field/category | Delivery proof only, excluding marketing | Requires accurate mapping |
| File/document | Exact file and version needing preservation | May contain unneeded metadata/attachments needing review |
| Event/time range | Events inside verified investigation window | Wide windows capture unrelated logs |
| Derived copy | Feature table or report containing relevant data | Requires lineage to scope precisely |
| Storage location | Objects in a bucket/partition | Not every object in a bucket shares one obligation |

**Exception identifiers** must bind to a **verifiable scope selector**, not free-text descriptions. When IDs change or records merge, maintain lineage so holds neither miss records nor hit the wrong person.

### 6.1. Minimal Scope

A dispute over **shipment A** does not automatically require retaining **every shipment, all customer contacts, unrelated health records, and all support feedback**. Owners and specialists must choose **the documents/fields with actual evidentiary value**.

## 7. Linking Exceptions to Purposes and Data Categories

An exception typically requires metadata:

| Attribute | Explanation |
| --- | --- |
| `exception_id` | Stable identifier free of personal names |
| `baseline_policy_ref/version` | Standard schedule being adjusted |
| `exception_type` | Preservation, shorten, technical delay... |
| `authoritative_basis_ref` | Verified decision/basis |
| `approved_purpose` | Specific purpose of the exception |
| `owner / approver` | Accountable owner and approver roles |
| `asset_selector` | Dataset, record, field, version, timeframe |
| `copy_selector` | Exactly which stores/copies are affected |
| `data_category / label` | Category and sensitivity, provenance |
| `effective_from` | When the exception takes effect |
| `review_due` | When reassessment is required; not auto-delete date |
| `release_condition` | Termination criteria, confirming role |
| `retention_action` | Pause, restrict, shorten, preserve subset... |
| `access_obligations` | Masking, vault isolation, block uses/sharing |
| `downstream_obligations` | Recipient/copy notices and reconciliation |
| `approval_evidence_ref` | Reference only; avoid broad copies of original documents |
| `change_history` | Who, when, policy version, reason |

Do not copy full vouchers or subject data into exception records. Metadata like `caseRef`/`assetRef` remains linkable to individuals and needs classification, access restrictions, and retention.

## 8. Exception Approval Workflow

Workflow structure:

~~~mermaid
flowchart TD
    A[Propose exception] --> B[Identify baseline + assets/copies]
    B --> C[Substantiate purpose and basis]
    C --> D[Narrow scope and pick action]
    D --> E[Assess impact/labels/recipients]
    E --> F{Authorized and evidenced?}
    F -->|No| G[NEEDS_REVIEW or reject]
    F -->|Yes| H[Conditional approval]
    H --> I[Bind rule/version and enforce]
    I --> J[Verify source, copies, and ACLs]
    J --> K[Review by triggers and schedule]
    K --> L{Retention condition still active?}
    L -->|Yes| M[Evidenced renewal, narrow if feasible]
    M --> K
    L -->|No| N[Release exception]
    N --> O[Recalculate baseline and other exceptions]
    O --> P[Delete/restrict per policy, reconcile copies]
    P --> Q[Audit and verify outcomes]
~~~

### 8.1. Who Decides?

- **Data owner** confirms business necessity of the asset.
- **Authorized legal/compliance specialists** verify preservation demands, disputes, or special conditions where applicable.
- **Security/privacy** assesses permissions, impact, labels, and disclosure risks.
- **System owner/SRE** confirms storage locations, technical controls, and feasibility.
- **Recipient owner** confirms partner copies and partner timelines.

Not every exception needs a large committee. Approval rigor should scale with **impact and organizational governance**, while blocking any actor from granting **holds on other people's data** simply by toggling a field.

### 8.2. Emergencies Do Not Mean Indefinite Automatic Validity

During live incidents, **interim protective steps** per approved playbooks may run before full review finishes. They still require **defined scope, access limits, accountable owners, and prompt follow-up reviews**, never substituting for formal retention decisions.

## 9. Exception States

A state machine keeps **retention proposals** distinct from **active holds**:

~~~text
DRAFT
  -> REQUESTED
  -> UNDER_REVIEW
  -> APPROVED
  -> ACTIVE
  -> REVIEW_DUE
  -> RELEASE_PENDING
  -> RELEASED
  -> CLOSED

Other branches:
REQUESTED -> REJECTED
UNDER_REVIEW -> NEEDS_EVIDENCE
ACTIVE -> SUPERSEDED_BY_SCOPED_EXCEPTION
ACTIVE -> ESCALATED_CONFLICT
RELEASE_PENDING -> RECONCILIATION_FAILED -> RETRY_OR_ESCALATE
~~~

**`REVIEW_DUE` never automatically erases an active preservation duty.** It signals a required human check. Where explicit end dates were decided, automated transitions may fire **if procedures and authority permit**, yet review dates must never replace termination criteria for preservation obligations.

### 9.1. Preventing Evergreen Exceptions

An `ACTIVE` exception must never drop off radar if an owner leaves or a ticket lingers open. Track:

- Primary and backup owners;
- `review_due`/reminders;
- Exception age;
- Status of new evidence;
- Justification on each continuation;
- Scope reduction achieved per review;
- Alerts when approvers or release conditions are missing.

The goal is not **deleting at review dates at all costs**, but **preventing uncontrolled over-retention with no oversight**.

## 10. Conflicting Retention Rules

An asset may simultaneously face:

- Baseline transaction record policy;
- Preservation exception for select vouchers;
- Erasure/restriction request under applicable rules;
- Separate operational log policy;
- Export file retention;
- Security incident policies;
- Revoked processing permissions.

### 10.1. Never Rely on "Latest Date Always Wins"

Suppose transaction record A needs partial retention while **raw delivery addresses** ended purpose and a staging file lacks any retention basis. Keeping every copy until the farthest date expands data past scope.

Instead of a single timestamp, evaluate **obligation sets and states per data unit**:

~~~text
Decision for asset/copy/purpose:
    preserve_obligations: [...]
    applicable_baseline_policies: [...]
    permitted_uses: [...]
    deletion_requests_or_early_disposal: [...]
    unresolved_conflicts: [...]
    effective_action: RETAIN_RESTRICTED | RETAIN_ACTIVE |
                      DELETE_ELIGIBLE | REVIEW_REQUIRED
~~~

### 10.2. Suggested Evaluation Order

1. Verify asset, version, subject, and copy identity.
2. Identify all policies and exceptions **truly inside scope**.
3. Verify active status, authority, and release records.
4. Where verified preservation duties exist, **never auto-delete the preserved scope**.
5. Split unrelated fields/copies to continue baseline schedules.
6. Check allowed purposes: holds **never permit broad operational serving**.
7. Where erasure requests conflict with obligations, route to authorized review with interim restrictions.
8. When no retention basis remains and milestones pass, schedule deletion/reduction/correction per policy.
9. Record decision/evidence and follow-up checks.

This is an **engineering decision sequence**, not an assertion of legal hierarchy in any jurisdiction.

## 11. Retention Exceptions and Data Deletion Requests

When an individual requests deletion, outcomes vary:

| Context | Option to evaluate | Notes |
| --- | --- | --- |
| Unneeded data with no active retention demand | Delete at source/valid copies | Verify subject and scope |
| Part of record required for verified obligation | Keep that part narrowly restricted; delete the rest | Never keep entire profile |
| Disputed authority or scope | Review and restrict use appropriately | Neither wipe nor deny blindly |
| Erroneous data linked to wrong person | Unlink/correct to avoid wiping someone else's asset | Verify both subjects |
| Export already downloaded by recipient | Stop new shares; notify/reconcile per authority | Never promise instant client-side deletion |
| Backup lacks immediate per-item delete | Record scope and backup schedule; protect and reconcile restores | Never report "deleted everywhere" unverified |

Exact rights and obligations **depend on applicable regulations and policies**. An exception does not automatically dismiss all subject requests, and a deletion request does not automatically void all preservation duties.

### 11.1. Early Disposal Can Be the Better Outcome

A single-use delivery note with no remaining purpose may require **early disposal** while the core order record remains retained. Model **early disposal** as a properly scoped decision without shortening obligated assets.

## 12. Separating Retention from Read, Sharing, and Exploitation Rights

When a file sits under a preservation hold, **"who may read it?"** must be decoupled from **"must it be kept?"**

| Action | Case where retained for evidence |
| --- | --- |
| Keep original file in restricted vault | Often needed within verified scope |
| Daily support staff viewing raw file | Not automatically needed |
| Re-sending via partner webhook | Not automatically permitted |
| Using file for analytics/AI training | Not automatically permitted |
| Copying to staging for debugging | Not automatically permitted |
| Sharing an excerpt with a reviewer | Strictly exact person, purpose, timing |
| Masking on display | Useful to minimize exposure if task allows |
| Logging each read | Minimal metadata only; avoid cloning raw evidence |
| Revoking rights when case closes | Evaluate immediately, independent of file purge schedule |

### 12.1. Evidence Vaults

For sensitive exceptions, consider an **isolated evidence vault**:

- Asset catalog and checksums/versions;
- Narrow ACLs separated from business UIs;
- Encryption, key protection, and threat-modeled audits;
- Exclude raw content from broad search indexes;
- Reads gated strictly by approved case/purpose;
- Periodic hold/retention status reviews;
- Block reading raw files merely by guessing paths.

A separate commercial vault product is optional; what matters is **enforceable permission and purpose isolation**.

## 13. Data Minimization Inside Exceptions

Exceptions themselves must follow **necessity and sufficiency**.

### 13.1. Narrowing by Information Type

A dispute over delivery timing might need:

- Order ID;
- Recorded status timestamps;
- Specific proof-of-delivery;
- Relevant actors and metadata.

It does not automatically need:

- Full payment details;
- Entire customer support history;
- Unrelated health data;
- Raw access tokens;
- Photos or attachments from other orders;
- Copies of all customer emails.

### 13.2. Isolating Minimal Evidence

Where permitted, store a **controlled extract** instead of holding whole operational datasets. Yet where evidentiary validity demands **originals**, never redact or mutate immutable originals in ways destroying integrity. Keep originals tightly locked and produce redacted copies for separate review tasks.

### 13.3. Never Automatically Downgrade Labels

A file held under a legal hold may remain `Restricted`; moving to archives or backups does not lower sensitivity. Masking/pseudonymization can protect released views, yet lineage and linkability must be assessed before changing classifications.

## 14. Review Schedules and Release Conditions

**Review date** differs from **release date**, and **release** differs from **delete**.

| Concept | Meaning |
| --- | --- |
| `effective_from` | Exception starts applying |
| `review_due` | Checkpoint for authorized reassessment |
| `release_condition` | Condition terminating hold/exception |
| `released_at` | Timestamp of valid release decision |
| `deletion_eligible_at` | Point when deletion may execute after checking all rules |
| `actual_deleted_at` | Proof of processing at a specific store |
| `verified_at` | Verification across copies/read paths within scope |

### 14.1. Never Auto-Delete on Release Without Re-Evaluating

When a hold ends:

1. Check if other holds, exceptions, or baseline rules remain active.
2. Recompute actions per copy and purpose.
3. If expired with no retention duties left, begin deletion/reduction.
4. If baseline retention still holds, continue strictly for approved purposes without extending via the old hold.
5. Revoke reviewer access no longer needed.
6. Emit release/correction events to consumers and reconcile copies.
7. Record closure evidence and updated policy enforcement outcomes.

**Ending a hold does not automatically void other retention schedules**, nor confirm all copies vanished.

## 15. Temporary Exceptions Due to Technical Limitations

A system might lack row-level deletes in immutable backups, append-only data lakes, or legacy decommissioned services. That is an **implementation gap** requiring governance, not a license for indefinite storage.

### 15.1. Deviation Template

~~~yaml
deviation_id: RET-TECH-DEMO-014
affected_store: backup_snapshot_archive
issue: fine_grained_delete_not_supported
data_scope_ref: scoped_deletion_request_set
baseline_policy_ref: approved_customer_data_retention
owner_role: backup_platform_owner
risk_owner_role: data_protection_owner
compensating_controls:
  - isolate_backup_access
  - prohibit_non_recovery_use
  - reconcile_deletions_before_restore_go_live
  - follow_approved_backup_lifecycle
review_due_ref: approved_technical_remediation_review
remediation_plan_ref: BACKUP-CAPABILITY-DEMO
status: TRACKED_DEVIATION
~~~

Never place raw personal data inside deviations. Review milestones must be set by owners, never infinite schedules. Update statuses and verify real copies when capabilities change.

### 15.2. Compensating Controls Do Not Replace Deletion

Encryption and access limits lower interim risk, yet **never equal deletion**. Report honestly:

- Deleted from active databases.
- Not yet physically erased inside immutable backups until lifecycle expiry.
- Access restricted and post-restore reconciliation active.
- Remediation plan, owner, and verification steps open.

## 16. Distinguishing Legal Holds, Security Incidents, and Business Cases

Case labels do not establish hold validity. Distinguish:

**Preservation/legal hold:** verified preservation basis confirmed by an authorized body/role, with clear scope and release conditions. While active, never auto-drop via timers.

**Security incident evidence:** keeps sufficient evidence for investigation or verified duties. Never hold all logs containing unrelated users' data when only a slice of events matters. Once closed, reassess needs and disposition.

**Business dispute:** a commercial complaint may require holding specific events/vouchers to resolve; it does not automatically carry the same legal weight as a formal legal hold.

**Product debugging:** usually needs only synthetic data, log metadata, and diagnostic refs; never turn "unfixed bug" into an excuse to hold real records indefinitely.

### 16.1. When Cases Conflict

If security wants to keep, product wants to delete, and privacy holds a subject request, route through **authorized conflict resolution**, applying interim usage limits and scoped preservation while waiting. Never treat Jira ticket statuses or incident severities as legal authority.

## 17. Connecting to Data Inventory and Lineage

You cannot scope an exception without knowing where data lives.

~~~mermaid
flowchart TD
    A[Asset and field inventory] --> B[Baseline retention policy]
    B --> C[Scoped exception registry]
    C --> D[Policy decision per asset/copy]
    D --> E[Active database]
    D --> F[Cache, search, materialized views]
    D --> G[Events, DLQ, analytics]
    D --> H[Exports, objects, attachments]
    D --> I[Backups, restores]
    D --> J[External recipients]
    E --> K[Evidence and execution state]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L[Review, release, and reconciliation]
~~~

### 17.1. Minimal Lineage Metadata

For source assets, track:

- Which source/actor provided the data;
- Schema versions and labels;
- Transformations creating derived data;
- Dispatched exports and recipients;
- Storage locations across caches, indexes, temp files, logs, events, backups;
- Effective retention policies and exceptions per location;
- Verification evidence confirming presence/absence.

**Never clone source payloads into the inventory just for traceability.** Use `assetRef`/manifests/locators under proper permissions.

## 18. Databases: Modeling Scope and Safe Execution

Separate logical tables/records:

~~~text
retention_policy(
  policy_ref, version, asset_category, purpose,
  trigger_ref, duration_ref, expiry_action, owner
)

retention_exception(
  exception_ref, baseline_policy_ref, type, state,
  basis_ref, purpose_ref, effective_from,
  review_due, release_condition_ref,
  approval_ref, policy_version
)

exception_scope(
  exception_ref, asset_ref, record_selector_ref,
  field_selector_ref, version_selector_ref,
  copy_selector_ref
)

retention_decision(
  asset_ref, copy_ref, decision_version,
  effective_action, policy_refs, evaluated_at
)

retention_execution(
  execution_ref, decision_version, target_ref,
  action, state, verified_at, evidence_ref
)
~~~

Reference model only. Specific table structures are optional; what matters is **separating baseline rules, exceptions, effective decisions, and execution results**.

### 18.1. Illustrative SQL Blocking Deletion Under Active Holds

~~~sql
-- Illustrates basic scope logic.
-- Production must check owners, copies, field selectors, time windows,
-- approvals, and other policies.
SELECT r.record_ref
FROM candidate_retention_deletes AS r
WHERE r.deletion_eligible = TRUE
  AND NOT EXISTS (
    SELECT 1
    FROM approved_exception_scopes AS s
    JOIN retention_exceptions AS e
      ON e.exception_ref = s.exception_ref
    WHERE s.record_ref = r.record_ref
      AND s.copy_ref = r.copy_ref
      AND e.state = 'ACTIVE'
      AND e.exception_type = 'PRESERVE'
  );
~~~

This query cannot replace legal/policy decisions; dynamic predicates, field scopes, or version scopes require full logic evaluation. Above all, **never base deletion rights solely on a client flag**.

### 18.2. Consistency Between Placing Holds and Running Deletions

If a deletion job scans files while a hold gets approved concurrently, race conditions occur. Enforce **version preconditions, transactions, or coordination locks** at selection and execution alongside decision audits. Stale policy snapshots can wipe data under an already-active exception.

## 19. Policy-as-Code for Retention Exceptions

Illustrative pseudo-YAML policy; **not native syntax for a specific engine**:

~~~yaml
policy_id: retention_exception_governance
version: 3

defaults:
  unknown_asset_or_owner: review_required
  unapproved_new_exception: no_override
  unverified_preservation_basis: specialist_review
  expired_review_date: escalate_owner
  retention_exception_grants_access: false
  disclose_raw_data_in_audit: false

exception_types:
  PRESERVATION_HOLD:
    require:
      - verified_basis_ref
      - authorized_approver
      - scoped_asset_selector
      - review_due
      - release_condition
      - restricted_access_policy
    on_apply:
      - pause_eligible_disposal_within_scope
      - block_unapproved_ordinary_use
      - record_minimal_evidence
    on_release:
      - recalculate_all_applicable_retention
      - reconcile_copies_and_acl

  EARLY_DISPOSAL:
    require:
      - confirmed_purpose_end
      - no_conflicting_preservation_obligation
      - owner_approval
      - scoped_copy_selector
    on_apply:
      - schedule_authorized_deletion
      - verify_active_and_secondary_copies

  TECHNICAL_DEVIATION:
    require:
      - limitation_and_affected_store
      - compensating_controls
      - remediation_owner
      - review_due
    on_apply:
      - prevent_unauthorized_use
      - track_unresolved_delete_scope
      - reconcile_after_restore
    never_claim_fully_deleted_until_verified: true

enforcement:
  bind_to_policy_version: true
  verify_scope_before_disposition: true
  idempotent_execution: true
  copy_level_result_tracking: true
  minimize_audit_payload: true
  require_recheck_on_restore: true
  deny_unreviewed_scope_expansion: true
~~~

### 19.1. Preservation Policy Does Not Create Usage Rights

`retention_exception_grants_access=false` encodes a vital principle: exceptions modify **disposition** strictly in scope; `read_raw`, `export`, `share_external`, and `model_training` still require independent authorization.

## 20. Decision Algorithm with Multiple Exceptions

The pseudocode below illustrates evaluation logic without replacing legal workflows or production engines:

~~~text
function evaluateRetention(assetRef, copyRef, timeNow):
    asset = resolveTrustedAssetAndVersion(assetRef)
    copy = resolveManagedCopy(copyRef, asset)
    baselines = loadApplicableApprovedRetentionRules(asset, copy)
    exceptions = loadApplicableApprovedExceptions(
        asset, copy, timeNow
    )

    if asset unknown or owner missing or policy conflict:
        return REVIEW_REQUIRED_WITH_RESTRICTED_USE

    validated = []
    for exception in exceptions:
        if not verifiedAuthorityScopeAndState(exception):
            raiseReviewFinding(exception)
            continue
        validated.add(exception)

    obligations = derivePreservationObligations(validated, asset, copy)
    permittedUses = intersectAuthorizedPurposesAndRecipients(
        asset, copy, baselines, validated
    )

    if conflictingVerifiedRequirements(baselines, validated):
        return REVIEW_REQUIRED_WITH_NO_UNAPPROVED_DELETION

    if obligations require preservation:
        return RETAIN_RESTRICTED(
            preserveOnly = obligations.scopedData,
            access = permittedUses,
            nextReview = obligations.reviewEvents
        )

    disposition = evaluateBaselineAndEarlyDisposal(
        baselines, validated, asset, copy, timeNow
    )

    if disposition eligible for deletion:
        return DELETE_ELIGIBLE_WITH_COPY_RECONCILIATION

    return RETAIN_UNTIL_REVIEWED_RULE_APPLIES

# Production workflows must handle:
# - authoritative conflicts, field/record scopes,
# - concurrency, immutable stores, trigger timestamps,
# - subject rights and applicable legal exceptions.
~~~

### 20.1. Why Not Simply Use `MAX(deadline)`?

Open-ended holds often carry **release conditions and review schedules** instead of end dates. Turning them into fake dates causes **premature deletion** or **permanent retention**. Where multiple numeric schedules are verified, dates inform calculation, yet final decisions depend on scope, conditions, and authority.

### 20.2. Fail-Safe Does Not Mean Indefinite

When registries fail, systems may **temporarily defer irreversible destruction** to avoid wrongful deletion. Never let degraded mode turn into a permanent exception; attach alerts, owners, retries, and resume evaluation promptly. Restrict uses on expired-purpose data while unresolved.

## 21. Events and Distributed Systems: Applying and Releasing Holds

Multi-service systems emit retention changes so downstream services know **which copies to preserve, restrict, or clean after release**.

Minimal example event:

~~~json
{
  "eventType": "RetentionExceptionActivated",
  "exceptionRef": "RET-EX-DEMO-021",
  "assetScopeRef": "SCOPE-DEMO-ORDER-09",
  "decisionVersion": 7,
  "action": "PRESERVE_SCOPED_EVIDENCE",
  "policyRef": "retention-exception-governance-v3"
}
~~~

Never ship original documents or personal values inside events. `assetScopeRef` remains linkable to sensitive data and needs broker permissions, retention, and explicit recipients.

### 21.1. Outbox and Idempotency

- Commit exception state and outbox together inside appropriate transactions.
- Consumers deduplicate by **`exceptionRef` + `decisionVersion`/`eventRef`**.
- Duplicates neither multiply holds nor duplicate copies.
- Stale release events must never drop newer holds.
- Failing consumers keep targets **`PENDING`** with bounded retries.
- Reconcile actual states between producers and targets.

### 21.2. Event Ordering

~~~text
ExceptionActivated(v7)
ExceptionScopeNarrowed(v8)
ExceptionReleased(v9)

Consumer receives v7, v9, then v8.
v8 must NEVER reactivate a hold already released at v9.
~~~

Versioning is safe only when **event sources are trusted** and state machines enforce monotonic rules. Never trust high version numbers sent by unauthorized clients.

### 21.3. Release Does Not Mean "Delete Everything"

A release event instructs consumers to **recalculate retention**. If baselines or other holds remain valid, consumers must not wipe blindly. Only when expired with zero retention obligations left does disposition proceed per approved rules.

## 22. Caches, Search Indexes, and Materialized Views

Preservation exceptions do not force caches to keep serving data in UIs.

| Store | Issue | Control |
| --- | --- | --- |
| Application cache | Raw data accessible after business purpose ends | Invalidate/enforce short TTL immediately per purpose |
| Search index | Index holds raw text of preserved vouchers | Exclude or partition results by ACLs; review index retention |
| Materialized view | Stale dataset keeps populating reports | Recompute/narrow scope when purpose ends |
| Client offline cache | Copies on user devices | Task-scoped policies, sync, cleanup |
| Session store | Temp values holding sensitive fields | Separate TTLs; never extend due to source legal holds |
| CDN | Cached files remain downloadable | Purge/cache-control and authorized distribution |

Where originals must stay, hold them inside the evidence store while **purging operational caches**, unless caches carry their own evaluated obligations.

## 23. Logs, Traces, Audits, and Security Incidents

Logs carry separate retention and unexpected fields: raw requests, tokens, addresses, phones, file payloads, stack traces, and third-party data.

### 23.1. Preserving Evidence Does Not Mean Keeping Unrelated Logs

When investigating incidents, determine:

- Relevant event time windows;
- Systems, actors, resources, correlation IDs;
- Which log lines/metadata prove what;
- Sensitive data types appearing in logs;
- Whether a chain-of-custody extract suffices instead of all logs;
- Reviewer permissions, review schedules, release criteria;
- Whether pipelines are still emitting raw payloads.

If raw logs must stay intact per verified obligations, keep them under strict storage/ACLs while **stopping unnecessary raw collection going forward**.

### 23.2. Example Exception Audit

~~~json
{
  "event": "retention.exception.approved",
  "exceptionRef": "RET-EX-DEMO-021",
  "exceptionType": "PRESERVATION_HOLD",
  "scopeRef": "SCOPE-DEMO-ORDER-09",
  "basisRef": "APPROVAL-DEMO-015",
  "policyVersion": "v3",
  "reviewState": "ACTIVE",
  "copyCountReviewed": 4
}
~~~

Never log held documents, customer lists, or record values. Even IDs and counts convey info, requiring restricted audit permissions and bounded retention.

## 24. Exports, Files, Images, PDFs, and Unstructured Data

An exception may target exactly **one file version**:

- Document PDFs, text layers, annotations;
- Original images and EXIF/thumbnails;
- OCR text, bounding boxes, crops;
- CSV/XLSX exports, hidden sheets, metadata;
- Email/helpdesk attachments;
- Multi-file ZIP archives;
- Copies saved on laptops or partners.

### 24.1. Originals vs. Released Copies

If an original PDF stays for a dispute while support needs only a **sensitive-field-stripped copy** to explain status, keep the original in the vault and issue a verified redacted copy with separate access. Never draw black overlays and assume text layers vanished; verify redactions.

### 24.2. Exports Do Not Automatically Inherit Source Holds

An order under a preservation hold does not automatically require keeping **every exported CSV** or temp reporting file. Decide **which files are evidence**, which are unneeded derivatives, and which recipients hold retention authority.

### 24.3. Downloaded Files Are Not Auto-Recalled

Expiring signed URLs or deleting objects stops only certain new downloads; recipient copies persist. At release or deletion, maintain **recipient notification/reconciliation workflows** within practical bounds rather than claiming external files vanished.

## 25. Backups and Restores: Keep Properly Without Resurrecting Expired Data

Backups follow snapshot retention and resist row-level deletion inside immutable archives. Exceptions must never turn backups into a second business database.

### 25.1. States to Separate

- **Active data:** served for current operations.
- **Preserved evidence:** tightly restricted records held for obligations.
- **Recoverable backup:** lifecycle-bound recovery copies, excluded from routine use.
- **Deleted from active:** removed from live stores.
- **Deletion pending in backup:** backup has not reached expiry or selective cleanup.
- **Deletion reconciled after restore:** expired values blocked from re-serving post-recovery.

### 25.2. Restore Workflow

~~~text
Restore into controlled zone
    -> Restore retention policy + exception registry
    -> Sync latest release, deletion, and correction decisions
    -> Apply required scope restrictions and tombstones
    -> Rebuild caches/indexes/read models at accurate state
    -> Verify expired data is not re-served
    -> Open traffic to recovered system only afterward
~~~

If an exception was released after the snapshot, restores must not reactivate it. Conversely, if a new hold was approved after the snapshot, recovered systems must know before running disposals. Control registries/evidence must not live solely inside outdated backups.

### 25.3. Never Promise Absolute Deletion Unverified

Where immutable backups cannot be edited immediately, report clearly **active deletion scope, backup expiry schedule, compensating controls, and restore reconciliation**. Procedures alone resolve no legal conflicts; engage authorized roles where duties collide.

## 26. Data Warehouses, Analytics, AI, and Derived Data

An exception preserving vouchers never grants license to use them for:

- Training AI models;
- Customer profiling;
- Testing new systems;
- Cloning into feature stores;
- Workshop demo datasets;
- Raw exports to unrelated dashboards.

### 26.1. Retention on Derivatives

Aggregates, tokens, embeddings, and feature vectors can remain linkable. When sources stay held yet derivatives lack purpose, delete/minimize/restrict derivatives under separate policy.

If an analytics output itself serves as approved case evidence, **verify necessity and scope for that specific output** rather than freezing the whole warehouse.

### 26.2. When Retention Requires Deleting Training Data

Deleting source rows does not guarantee model influences vanished. Evaluate lineage, training sets, model handling feasibility, provider accountability, and technically/legally viable paths. **Never promise complete machine unlearning without evidence.**

### 26.3. Test Data

Staging/CI must never inherit production preservation exceptions as excuses to hold real snapshots. Default to **synthetic fixtures**. Where exceptions compel real test data, require approved scope, owner, permissions, masking, expiry, and cleanup.

## 27. Recipients and Partners: How Exceptions Propagate

Recipients holding source data may manage separate lifecycles. When scopes shift:

| Situation | What to evaluate |
| --- | --- |
| Preservation hold created at source | Does the recipient share preservation duties? Verify per terms |
| Hold narrowed | Can the recipient release part of the data? |
| Hold released | How should the recipient resume their baseline/exception rules? |
| Early disposal of unneeded data | Must consumer deletion or processing stops be requested? |
| Provider switched | What files, backups, or logs remain at the old provider? |
| Recipient uses subprocessors | Where do obligations and evidence flow? |
| Recipient returns 200 on webhook | ACK does not prove all copies processed |
| Recipient carries independent retention duty | Do not blindly order deletion if conflicts remain unverified |

### 27.1. Minimal Messages

~~~json
{
  "eventType": "RetentionScopeDecisionChanged",
  "decisionRef": "RET-DEC-DEMO-104",
  "assetScopeRef": "SCOPE-DEMO-ORDER-09",
  "decisionVersion": 9,
  "action": "RECALCULATE_RETENTION",
  "policyRef": "retention-exception-governance-v3"
}
~~~

Never bundle raw files or sensitive data when recipients only need decision updates. Recipients must validate authority, action, scope, and version before acting.

### 27.2. Reconciliation States

~~~text
NOTIFIED -> ACKNOWLEDGED -> APPLIED -> VERIFIED
                 |
                 +-> REVIEW_REQUIRED / EXCEPTION_CONFLICT
NOTIFIED -> UNREACHABLE -> RETRY_OR_ESCALATE
~~~

**`VERIFIED`** holds strictly within available evidence bounds. Never assert full erasure if partners have not confirmed or downloaded copies cannot be inspected.

## 28. Governance: Roles and Separation of Duties

| Role | Primary responsibilities |
| --- | --- |
| Data owner | Confirms necessity, scope, and minimization |
| Retention policy owner | Maintains baselines and covered data categories |
| Legal/compliance specialists | Verifies special preservation bases/conditions when needed |
| Security/privacy | Evaluates impact, permissions, labels, sharing limits |
| System owner | Implements race/restore safeguards and copy verification |
| Backup owner | Manages backup lifecycles and post-restore reconciliation |
| Recipient owner | Manages downstream copies and confirms handling |
| Requester | Supplies rationale/evidence; never self-approves past authority |
| Independent reviewer | Audits scope and overdue exceptions on high-risk items |
| Audit function | Verifies decisions and outcomes via appropriate metadata |

### 28.1. Avoiding Conflicts of Interest

Personnel wanting data retained for operational convenience must never self-grant **broad indefinite holds** and renew them unreviewed. Depending on impact, enforce **separation of duties** or independent reviewers. No single approver count fits every organization.

## 29. Test Matrix: Is the Exception Validly Enforced?

| Test case | Expected outcome |
| --- | --- |
| Baseline due, no exception | Starts disposition per rule |
| Newly `REQUESTED` exception | Does not activate `ACTIVE` legal/preservation hold automatically |
| Approved `ACTIVE` hold on specific record | Preserves in-scope record/version |
| Hold for case A | Never freezes all data for case B |
| Field-scoped hold | Other fields still follow baseline where appropriate |
| Hold past `review_due` | Alerts/escalates; never auto-drops while obligations remain |
| Hold released | Recalculates baseline and remaining holds |
| Two holds on one asset | Releasing one never deletes data bound by the other |
| Early disposal asks to wipe held data | Routes to conflict/review; never deletes blindly |
| Cache outside hold scope | Expires/cleans per cache policy |
| Old export not designated as evidence | Does not auto-extend due to source hold |
| New field added to schema | Does not auto-inherit holds unreviewed |
| Unauthorized actor toggles hold flag | API/worker rejects |
| Duplicate exception ID delivered | Idempotent; never spawns duplicate holds |
| Scope shifts mid-deletion job | Version/precondition blocks stale decision |
| Release arrives before stale activate event | Consumer never wrongly reactivates |
| Provider only ACKs webhook | Does not record `VERIFIED` |
| Backup restored from old snapshot | Syncs registry/decisions before serving |
| Long-lived technical deviation | Alerts review and remediation owner |
| Test fixture holds production data | Never legalized simply by source exception |
| Logs store held raw files | No excess copies created during audits/retries |
| Redacted PDF keeps text layer | Released copy validation rejects |
| Read rights ended while hold remains | Blocks routine operational access |
| Purpose shifts to AI/analytics | Never auto-authorized from hold status |
| Missing owner or basis | Routes to review; never expands scope unapproved |

### 29.1. Given–When–Then

~~~text
Given:
  - order ORDER-DEMO-09 has one disputed voucher
  - approved exception covers only that voucher
  - operational cache and deliveryNote lie outside hold
When:
  - baseline retention reaches expiry
Then:
  - voucher is preserved strictly in scope with restricted access
  - cache and deliveryNote proceed per their own policies
  - operational roles gain no raw read rights on the voucher
  - audit logs exceptionRef, scopeRef, and disposition

Given:
  - two preservation exceptions E1 and E2 overlap in scope
  - E1 is released
When:
  - system recalculates retention
Then:
  - data still required by E2 is not deleted
  - permissions and scopes re-evaluate under new state
  - only eligible items enter the deletion queue

Given:
  - old backup holds data deleted when hold released
When:
  - restored into recovery zone
Then:
  - latest decision registry, restrictions, and tombstones apply
  - no read paths open to expired data pre-reconciliation
  - evidence records every checked target
~~~

Tests must traverse **policy registry → PDP/PEP → DB deletion jobs → events/outboxes → caches/search → archives/files → backup/restore → recipients**; unit tests comparing timestamps alone cannot prove proper retention.

## 30. Monitoring: Catching Lingering Exceptions and Over-Retention Risks

| Metric | Question | Caution |
| --- | --- | --- |
| `ACTIVE` exception count by type/category | Where are exceptions clustering? | Higher counts may reflect better inventory |
| % exceptions with owner/basis/approver | Are decisions fully accountable? | Metadata alone never verifies authority |
| Overdue `review_due` count | Are holds sitting unreviewed? | Never auto-drop holds past due date |
| Exception age by risk tier | Which exceptions linger unusually long? | Long obligations can still be legitimate |
| Scope rows/fields/bytes under exceptions | Is scope broader than needed? | Tiny records can be highly sensitive |
| Exceptions narrowed post-review | Are teams actively minimizing? | Never optimize purely by rows deleted |
| Unresolved conflict count | Are retention demands colliding? | Prioritize by impact |
| Copies pending disposition | Where are deletions stuck? | Separate backup/partner statuses |
| % releases triggering recalculation | Are baselines/other holds skipped? | Needs runtime testing |
| Restores reviving expired data | Is recovery pipeline flawed? | Run safe drills regularly |
| Technical deviations lacking plans | Are risks dragging unaddressed? | Require owners and remediation steps |
| Out-of-scope raw evidence logs | Is evidence duplicating? | Monitors themselves must avoid logging raw values |
| % `VERIFIED` per copy | Is execution proven? | Never equate ACK with `VERIFIED` |

**Never optimize by closing as many exceptions as possible** if doing so destroys required evidence. The goal is **every exception having a basis, scope, permissions, and governed lifecycle without over-retaining out-of-scope data**.

## 31. Practical Scenario: Delivery Dispute and Immutable Backups

A commerce platform manages:

~~~text
orders(
  order_ref, tenant_id, customer_ref,
  status, amount, created_at, completed_at
)

delivery_details(
  order_ref, delivery_address, recipient_phone,
  delivery_note, updated_at
)

delivery_evidence(
  evidence_ref, order_ref, document_object_ref,
  captured_at, verification_state
)

support_cases(
  case_ref, order_ref, category, status, owner_ref
)
~~~

Other copies:

- **Primary DB** stores orders, contacts, notes;
- **Shipping cache** holds addresses and contact numbers for delivered trips;
- **Object storage** holds a delivery-confirmation PDF;
- **Data warehouse** holds order and regional summaries;
- **CSV export** previously downloaded by Operations;
- **Audit/trace** logs event codes, sometimes logging extra fields;
- **Immutable backups** hold snapshots predating updates;
- **Shipping partner** received a data subset.

Scenario:

1. Order **`ORDER-DEMO-09`** was delivered; `deliveryNote` nears normal expiry.
2. A dispute arises over **delivery time and signature**, warranting review of a delivery document.
3. Support suggests putting a **hold on the entire `CustomerProfile`** "just to be safe."
4. Backups currently lack row-level deletion inside old snapshots.
5. An erasure request for unneeded contact details is also pending.
6. Approvers worry expired data could return after restores.

### 31.1. Necessity Analysis

| Asset/copy | Directly tied to dispute? | Reference decision |
| --- | --- | --- |
| Order ref and delivery timestamp | Likely needed | Retain exact approved portion |
| Exact-version delivery PDF | Likely primary evidence | Scoped preservation hold with narrow ACL |
| Free-text `delivery_note` | No apparent relevance | Follow baseline if no retention basis exists |
| Recipient phone | Only needed during active delivery | Do not automatically add to hold |
| Entire `CustomerProfile` | Overly broad | Reject blanket hold over a single case |
| Post-delivery shipping cache | Not an evidence vault | Clean up per cache policy |
| Data warehouse aggregates | Unrelated to vouchers | Never extend whole warehouse retention |
| CSV downloaded by Operations | Separate copy | Assess if actual evidence or stale export |
| Backup snapshots | Recovery copies with own lifecycle | Technical controls + restore reconciliation |
| Partner copies | Received for fulfillment | Verify sharing/retention terms separately |

Conclusions cannot rely on field names alone; owners/specialists must verify **which documents genuinely matter** and applicable retention sources.

### 31.2. Sample Exception Record

~~~yaml
exception_ref: RET-EX-DEMO-021
type: PRESERVATION_HOLD
state: ACTIVE
baseline_policy_ref: approved_delivery_evidence_lifecycle
basis_ref: VERIFIED-CASE-DECISION-DEMO
case_ref: CASE-DEMO-035
purpose_ref: scoped_dispute_evidence_preservation
scope:
  tenant_ref: TENANT-DEMO
  order_ref: ORDER-DEMO-09
  evidence_refs:
    - EVIDENCE-DEMO-007
  document_versions:
    - VERSION-DEMO-3
  excluded_categories:
    - marketing_profile
    - unrelated_support_history
approval:
  owner_role: delivery_data_owner
  reviewer_role: authorized_dispute_reviewer
  record_ref: APPROVAL-DEMO-015
lifecycle:
  review_due_ref: approved_dispute_review_checkpoint
  release_condition_ref: verified_case_preservation_end
  after_release: recalculate_all_applicable_rules
controls:
  ordinary_business_use: restricted
  evidence_access: case_authorized_only
  export_raw: separate_authorization_required
  audit_payload: metadata_only
~~~

References and states are educational placeholders, not proof of a real legal hold. Production sets `ACTIVE` only after authority and basis verification.

### 31.3. Recommended Handling Steps

1. Reject holding the entire `CustomerProfile` absent specific basis and scope.
2. Verify the case, document/version, and authoritative preservation decision.
3. Place the exact voucher into a controlled zone or tight scope, keeping hashes/provenance as needed.
4. Separate evidence permissions from routine operational viewing rights.
5. Let unrelated `deliveryNote` and caches continue their approved lifecycles.
6. Independently evaluate the contact deletion request; execute per policy if purpose ended without obligations.
7. Log a technical deviation for immutable backups: access limits, lifecycle, post-restore safeguards, owner.
8. Emit scoped metadata events solely to needed consumers, never raw vouchers everywhere.
9. Verify whether exports/partner copies fall under the exception without expanding scope blindly.
10. Set `review_due`, release conditions, and authorized reviewers.
11. At case closure, release per decision; recalculate baselines and remaining holds without wiping everything at once.
12. Reconcile source/caches/files/backups/recipients, reporting `VERIFIED`/`PENDING` per actual evidence.

### 31.4. Deliberate Failure Cases to Test

- Support toggles `legal_hold=true` via a normal API.
- One file hold accidentally blocks deletion across the entire tenant.
- Deletion job acts on a stale snapshot right after hold activation.
- Release reaches a consumer before a delayed activate event.
- Backup restore resurrects a deleted `deliveryNote`.
- Held document gets ingested by an AI training job.
- Cache expiry accidentally wipes preserved evidence due to shared TTL.
- Exception past `review_due` auto-releases despite remaining obligations.
- A second hold remains active yet cleanup after releasing the first hold deletes the record.
- Audits log full PDFs/phone numbers instead of metadata.
- Partner returns webhook ACK while dashboard marks `VERIFIED`.
- Technical deviation lacks a remediation plan and self-renews endlessly.

### 31.5. Acceptance Criteria

- Holds bind strictly to approved assets/versions and scope.
- Out-of-scope data continues minimization/deletion per policy.
- Read/export/share rights never broaden under holds.
- `review_due` alerts and reviews rather than defaulting to auto-release.
- On release, all rules recalculate without deleting items under other holds.
- Backup restores block re-serving expired data prior to reconciliation.
- Files, caches, logs, archives, tests, and recipients hold explicit disposition statuses.
- Audits record approvers, reasons, scopes, policy versions, and outcomes without cloning raw evidence.
- Case reports distinguish `VERIFIED` targets from `PENDING` ones.
- Regression tests guard against scope creep, stale decisions, and indefinite exceptions.

### 31.6. Self-Check Questions

1. How do retention exceptions differ from baseline retention schedules?
2. Why does a preservation hold not permit marketing use?
3. How do `review_due` and `release_condition` differ?
4. Why not take the `MAX` of all deadlines to hold an entire profile?
5. How do you determine whether a field/cache belongs inside hold scope?
6. Does a case needing one proof PDF automatically force keeping all old CSVs?
7. When E1 releases while E2 stays active, what must the system do?
8. For immutable backups, how must deletion status be reported honestly?
9. Why is an ACK from a partner insufficient to record `VERIFIED`?
10. What controls stop exceptions from persisting forever with no owner?
11. If a case is open yet the requester lacks legal hold authority, how should it be handled?
12. Once operational purpose ends, can you keep the original as evidence while purging caches?
13. Why do tokens/aggregates or log metadata also need classification and retention?
14. Which test proves holds do not widen raw read access?

## 32. Retention Exception Review Checklist

Before activating or renewing an exception, verify:

- **Baseline:** Active retention rule and version identified.
- **Purpose:** Serves a concrete purpose, not "just in case."
- **Basis/authority:** Decision source verified by authorized roles.
- **Type:** Preservation, early disposal, or technical deviation clearly distinguished.
- **Owner:** Accountable owner and backup assigned.
- **Scope:** Exact record/field/version/copy/timeframe scoped; never whole datasets by default.
- **Sensitivity:** Data categories, classification, and lineage reviewed.
- **Approval:** Approver matches impact, separated from requester where needed.
- **Access:** Hold never grants read, export, or sharing permissions.
- **Minimization:** Can minimal evidence be separated from unneeded operational data?
- **Effective state:** `REQUESTED`, `ACTIVE`, `REVIEW_DUE`, and `RELEASED` separated.
- **Review:** `review_due` and escalation on overdue reviews configured.
- **Release:** Release conditions and authorized confirmers defined.
- **Conflicts:** Competing keep/delete demands reviewed rather than resolved by blind max dates.
- **Enforcement:** APIs/DBs/jobs enforce versions/preconditions and block scope creep.
- **Downstream:** Events, warehouses, search, caches, providers, and files reconciled.
- **Backups:** Lifecycles and restore reconciliation defined.
- **Technical gaps:** Compensating controls, remediation owners, reviews, and honest reporting active.
- **Non-production:** Staging/QA never auto-retains real data because of source holds.
- **Audit:** Necessary metadata only; no raw evidence copied into logs.
- **Verification:** Per-copy execution evidence and `PENDING`/`VERIFIED` states tracked.
- **Change control:** Extensions, narrowing, owner transfers, and closures are versioned.
- **Exit action:** Post-release recalculates baselines/other holds and cleans up strictly in scope.

## 33. Summary

**Retention exceptions** govern departures from **standard retention schedules**, never acting as blank checks for indefinite data hoarding. They preserve required evidence, enable early disposal of unneeded copies, or document technical limitations paired with compensating controls. Every exception demands **a verified basis, accountable owner, minimal scope, restricted permissions, review/release rules, and execution evidence**.

The operational chain is **establish baseline → verify rationale and authority → narrow asset/field/record/copy scope → approve → enforce with policies and versions → restrict usage/sharing → track copies/logs/backups/recipients → review and release → recalculate all active rules → delete or retain exact portions → verify outcomes**.

A sound system **never deletes data requiring preservation**, **never over-retains or misuses out-of-scope data**, and reports outcomes across every store and copy truthfully and verifiably—uniting **retention, classification, minimization, security, and privacy** across the full data lifecycle.
