# Retention Trigger – Identifying the Event That Starts the Data Retention Clock

A **retention trigger** is a **business event or condition designated by an approved policy as the starting point for calculating a retention period**. When a policy specifies retaining a record for a period after the end of a service relationship, the trigger can be the **effective service-relationship termination event**, rather than when the record was created, updated, exported to an archive, or scanned by a cleanup job.

For example, suppose a support ticket is created on Nov 2, temporarily closed on Nov 5, reopened on Nov 6, and officially closed on Nov 9. If the retention policy for this record class measures from **final closure under defined business conditions**, using `createdAt`, `archivedAt`, or the first closure as the trigger can delete data prematurely or retain it longer than policy permits. To decide accurately, the system must store **trigger type, authoritative source, effective timestamp, version, applicable policy, and reconciliation evidence**.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module under the **Retention Policy Alignment** chapter, retention triggers bridge **data inventory and classification, processing purposes, and sharing scopes** with storage limitation, masking, retention, deletion, and controls over logs, copies, and test environments. Identifying the right trigger must go hand-in-hand with deciding **which data must be retained**, why it is kept, and **when it truly becomes eligible for processing**.

> **Core principle:** Never apply one blanket trigger across all tables or buckets. Select an **event meaningful to the record class and purpose**, verify it from a trusted source, never let copy/migrate/restore operations automatically restart the retention clock, and never treat "due" as "safe to delete immediately."

## 1. What Is a Retention Trigger?

In data lifecycle design, a trigger answers: **"From which milestone does the retention clock start?"** It differs from the retention duration, calculated due date, deletion eligibility conditions, or the moment a deletion command actually completes.

| Component | Meaning | Example |
| --- | --- | --- |
| **Record class** | Category of records with distinct purpose and retention rules | `SUPPORT_TICKET`, `ORDER_RECORD`, `TRANSIENT_UPLOAD`. |
| **Purpose** | Reason for processing/retaining data | Support resolution, reconciliation, recordkeeping obligations. |
| **Trigger type** | Event starting the clock | `TICKET_FINAL_CLOSED`, `CONTRACT_ENDED`. |
| **Trigger occurrence** | Specific event instance with ID, timestamp, and evidence | Final ticket-closure event per policy. |
| **Retention duration/rule** | Approved retention period or rule | Per `retentionPolicyRef` and applicable conditions. |
| **Calculated due time** | Expected due timestamp from trigger + rule | Milestone computed from the verified event. |
| **Disposition eligibility** | Is it eligible for deletion/minimization/anonymization/archival? | Due date reached, no blocking purpose or hold remains. |
| **Disposition execution** | Processing task executed at source and relevant targets | Purge, redaction, revoke, archive transform. |
| **Verification** | Evidence proving completion and within what scope? | SoR, caches/indexes, exports, and copies reconciled. |

A record may be due under one policy yet **not eligible for deletion** because a valid preservation obligation or legal hold remains. Conversely, a temporary processing copy may need cleanup immediately upon task completion even while the source record must still be retained.

## 2. Why Choosing the Wrong Trigger Causes Severe Consequences

| Error | Example | Consequence |
| --- | --- | --- |
| **Premature deletion** | Using first ticket closure when the ticket reopened | Loss of data needed for complaints, follow-up, or obligations. |
| **Over-retention** | Using `archivedAt` instead of contract end date | Changing storage tiers extends retention without basis. |
| **Indefinite retention** | Using only `updatedAt` while every job touches `updatedAt` | Clock never reaches due date. |
| **Wrong scope** | Using order end date to delete all account records | Other record classes/purposes may still be active. |
| **Timezone mismatch** | Calculating by local calendar date while comparing UTC arbitrarily | Processing too early or too late at day boundaries. |
| **Resurrecting stale data** | Snapshot restore brings back superseded triggers/expiries | Deleted or corrected records may reappear. |
| **Multi-purpose error** | One policy expires while another remains active | Deleting obligated parts early or over-retaining all data. |
| **Missing evidence** | Scheduler infers triggers from file creation time | Unable to explain why a record was kept or deleted. |
| **Missed recipients** | Deleted at SoR while vendor keeps exported files | False completion and continued use of stale data. |

Evaluating retention triggers is **both a data and a business activity**, requiring confirmation from data owners, operations, and obligation-review roles. Job authors must not unilaterally decide `createdAt` is always right simply because it is easy to query.

## 3. Triggers Differ from Collection, Update, Archive, and Delete Timestamps

An asset carries many timestamps. They may be related, yet **they cannot be used interchangeably**.

| Timestamp | What it describes | Default valid trigger? |
| --- | --- | --- |
| **createdAt** | Record created in a specific system | No; valid only when policy selects creation. |
| **collectedAt** | Data ingested/collected | No; valid for some transient data, many records use later events. |
| **updatedAt** | Record/metadata modified | No; audits, migrations, and technical updates alter it. |
| **businessEventAt** | Business event occurred | Possibly, if defined and verified. |
| **effectiveAt** | Time the event took effect | May differ from when the event entered a queue. |
| **closedAt/completedAt** | Workflow ended per business logic | Possibly a trigger if terminal state qualifies. |
| **archivedAt** | Data moved to archive | No by default; archiving does not restart retention. |
| **copiedAt/exportedAt** | A copy was generated | No by default for source records; copies may have separate TTLs. |
| **lastAccessedAt** | Most recent read | No by default to extend retention; easily abused for indefinite storage. |
| **policyAppliedAt** | Policy attached/enforced | Does not replace the underlying business event. |
| **dueAt** | Calculated due timestamp | An output, not the initial trigger. |
| **deletedAt** | Deletion task or step occurred | Not proof all copies were erased without verification. |

**Two timestamps having the same value in a test case does not mean they share the same semantics.** When records move tiers months later, `archivedAt` is typically much later than `triggerAt`; picking the later timestamp "to be safe" retains data beyond the necessary window.

## 4. Common Types of Retention Triggers

The examples below illustrate the mindset and **do not prescribe legal retention durations for any data group or jurisdiction**.

| Data/record type | Potentially appropriate trigger | What must be clarified |
| --- | --- | --- |
| **Support records** | Final ticket closure per business rules | Does reopening recalculate or emit a distinct terminal event? |
| **Contract records** | Effective contract termination | How do renewals, addenda, and disputes affect it? |
| **Order records** | Transaction completed, settlement closed, or policy-chosen milestone | Do cancelled, refunded, or disputed orders follow separate lifecycles? |
| **Account records** | Account relationship ended or valid request processed | Do linked transaction records carry independent obligations? |
| **Sessions and temp tokens** | Issuance, expiration, or session termination | How to revoke immediately and clean caches/refresh tokens? |
| **Form drafts/temp uploads** | Upload succeeded, cancelled, or draft expired | Clean up staging on crashes/errors; never hold drafts indefinitely. |
| **Operational logs** | Event generated or session/incident closed per policy | Security logs and debug logs serve different purposes. |
| **Security incident records** | Incident closed per verified workflow | Holds or other obligations may still apply. |
| **Activity-specific marketing data** | Purpose/channel no longer active, or approved milestone | Do not confuse contact preferences with all customer records. |
| **Aggregated reports** | Reporting period finalized or officially published | Do corrections create new revisions or alter retention clocks? |
| **Test datasets** | Test/dev campaign ended or license period expired | Never let CI reruns auto-extend production copies. |
| **Partner-shared data** | Task/assignment completed or approved agreement conditions | What independent obligations and copies does the recipient hold? |
| **Dedicated archives** | Source record lifecycle events, not storage transfer date | Must track record class and holds per object/version. |

A single case can produce multiple data items with **different triggers**. For example, a support request has ticket contents retained per the case record, while OCR staging files for processing need only survive until job completion or an approved temporary processing window.

## 5. Deriving Triggers from Purpose and Record Class

Retention trigger design should start from **why the data is retained**, not which columns happen to exist in the database.

### Necessity and Trigger Selection Process

1. **Identify what data is retained:** fields, records, attachments, export files, indexes, or backups.
2. **List active valid purposes:** operations, reconciliation, recordkeeping obligations, complaint handling, auditing, or other approved purposes.
3. **Select record classes:** records with distinct semantics and periods should not be merged.
4. **Identify meaningful start/end events:** why does that event begin the retention clock?
5. **Separate business triggers from technical events:** transaction completion differs from an archive job running.
6. **Identify owners and authoritative sources:** which service determines the event truly occurred?
7. **Define exceptions:** reopens, rollbacks, corrections, holds, disputes, separately obligated data.
8. **Define actions on due date:** delete, redact, aggregate, revoke, archive transform, or review.
9. **Define copy reconciliation:** caches, indexes, logs, exports, partners, backups, tests.
10. **Record evidence and versioning:** trigger type, event reference, policy version, conditions, and approver.

### Sample Statement Describing a Retention Trigger

"For record class **SUPPORT_RESOLUTION_RECORD**, when a ticket transitions to **FINAL_CLOSED** under the approved workflow with no pending reopen state, the **TICKET_FINAL_CLOSED** event emitted by the support SoR—carrying `effectiveAt` and `sourceRevision`—serves as the trigger for this record's `retentionPolicyRef`. Temporary processing attachments and export copies follow separate lifecycles; valid holds are checked when deciding disposition."

Such a description is far easier to review than "keep from `closedAt`," because a `closedAt` column does not specify **which closure is final and who confirms it**.

## 6. Single, Conditional, and Compound Triggers

Not every workflow event forms a valid anchor.

| Type | Meaning | Example |
| --- | --- | --- |
| **Event-based** | A single authoritative event starts the clock | `ContractTerminatedEffective`. |
| **Condition-based** | Multiple conditions must simultaneously hold | Order delivered AND reconciliation closed. |
| **Terminal-state trigger** | Only when state machine reaches a valid terminal state | Ticket `FINAL_CLOSED`, not `WAITING_FOR_CUSTOMER`. |
| **Period-close trigger** | A reporting/recordkeeping period closes | `AnnualReportApproved`. |
| **Time-bound transient trigger** | Temporary artifacts cleaned by TTL or task end | `UploadCancelled`, `DraftExpired`. |
| **Review trigger** | Event prompting re-evaluation without auto-shifting the clock | `LegalHoldReleased`, `NewRetentionPolicyApproved`. |
| **Derived/child trigger** | Derivative follows source lifecycle or its own purpose | Ticket search index, attachment OCR output. |

**Reopening** can invalidate an earlier trigger as the final milestone. However, never build a rule where "any update resets retention"; specify strictly **which business events may supersede a trigger occurrence**.

When multiple conditions form a trigger, avoid vague expressions like "take the max date" without proving its meaning. The latest of two conditions sometimes marks when retention truly starts, yet can also cause invalid extensions if one condition gets continuously updated by technical jobs.

## 7. Authoritative Trigger Sources and Event Evidence

Critical triggers must not rely solely on client-supplied timestamps or file metadata.

### Minimal Trigger Record

| Field | Meaning |
| --- | --- |
| **triggerOccurrenceRef** | Immutable ID or verified reference for the event instance. |
| **triggerType** | Event name per approved vocabulary. |
| **sourceSystemRef** | System of Record or authorized source confirming the event. |
| **recordRef/recordClass** | Applicable object and record class. |
| **effectiveAt** | Effective business timestamp with explicit timezone rules. |
| **observedAt/committedAt** | When the source recorded/committed it, aiding late-event handling. |
| **sourceRevision** | Monotonic version within defined namespace, preventing backward overwrites. |
| **processingPurposeRef** | Specific purpose causing the trigger to apply. |
| **retentionPolicyRef/version** | Rule used to calculate due dates and disposition decisions. |
| **evidenceRef** | Event/approval proof reference, avoiding copying full payloads. |
| **supersedesRef/reason** | Whether a prior trigger was validly superseded and why. |
| **verifiedState** | `VERIFIED`, `PENDING_REVIEW`, `INVALIDATED`, or `CONFLICTED`. |

An event from an authenticated producer **is not guaranteed business-correct** if a logic bug exists or another system owns that state. For high-impact data, verify against SoR state, authorization, and policy prior to disposition.

**Never store raw customer records in the retention registry merely as proof.** Reference metadata, revisions, decisions, and verification outcomes are more appropriate; the registry itself requires access controls, classification, and retention.

## 8. Time, Timezones, and Due-Date Calculation Rules

Calculating due dates looks simple yet easily fails:

| Scenario | Must be explicitly defined |
| --- | --- |
| **UTC instant** | Store system instants with verified effective timestamps. |
| **Local calendar days** | Which timezone, and how are start/end days counted? |
| **Calendar months/years** | Handle months lacking matching day numbers and leap years. |
| **Daylight saving time** | "One calendar day" differs from "24 hours" in some regions. |
| **End-of-day** | Eligible at the start or end of the due date? |
| **Late-arriving events** | Trigger `effectiveAt` precedes system ingestion; never swap blindly to `receivedAt`. |
| **Clock skew** | Never use client or consumer clocks as primary trigger authority. |
| **Timezone on migration** | Never reset or reinterpret triggers solely due to storage region moves. |
| **Policy version changes** | Does it apply to legacy records? Must follow approved effective-date decisions. |

### Conceptual Formula

~~~text
verifiedTrigger = trustedBusinessEvent.effectiveAt
retentionRule = approvedPolicy.resolve(recordClass, purpose, context)
calculatedDueAt = retentionRule.calendarAwareAdd(verifiedTrigger)

eligibleForDisposition =
    calculatedDueAt <= trustedNow
    AND allRequiredPurposesResolved
    AND noActiveApplicableHold
    AND scopeAndEvidenceVerified
~~~

**Do not treat the formula above as a universal legal definition.** A policy might compute "after fiscal year end," "relationship termination + recordkeeping period," or rules not expressible by simple timestamp addition.

Use vetted date/time libraries and boundary test suites; avoid converting months to 30 days or years to fixed seconds when the rule specifies calendar dates.

## 9. Policy Decision: When Does the Clock Start, Pause, or Require Review?

Do not collapse **retention clock**, **legal holds**, and **job scheduling** into one timestamp.

~~~mermaid
stateDiagram-v2
    [*] --> AWAITING_TRIGGER
    AWAITING_TRIGGER --> TRIGGER_RECORDED: Authoritative event
    TRIGGER_RECORDED --> TRIGGER_REVIEW: Missing evidence or conflict
    TRIGGER_REVIEW --> TRIGGER_RECORDED: Verified
    TRIGGER_RECORDED --> RETENTION_ACTIVE: Calculate dueAt per policy
    RETENTION_ACTIVE --> TRIGGER_REVIEW: Valid reopen/correction
    RETENTION_ACTIVE --> DUE_FOR_REVIEW: dueAt reached
    DUE_FOR_REVIEW --> RETAINED_UNDER_HOLD: Scoped hold applies
    RETAINED_UNDER_HOLD --> DUE_FOR_REVIEW: Hold released, re-evaluate
    DUE_FOR_REVIEW --> DISPOSITION_APPROVED: No blocking purpose/hold
    DISPOSITION_APPROVED --> DISPOSITION_RUNNING: Authorized job
    DISPOSITION_RUNNING --> PARTIAL: Unprocessed copies remain
    PARTIAL --> DISPOSITION_RUNNING: Retry and reconcile
    DISPOSITION_RUNNING --> VERIFIED_DISPOSED: Required targets verified
    VERIFIED_DISPOSED --> [*]
~~~

The diagram illustrates **holds suspending disposition once due**. It does not assert every hold "pauses the clock" and adds hold duration onto `dueAt`. How holds adjust timelines depends on **applicable obligations and approved rules**; often the clock passes `dueAt` while disposition remains blocked.

Unverified triggers belong in **PENDING_REVIEW** with an owner, resolution deadline, and safe access restrictions—never indefinite unreviewed storage or arbitrary deletion.

## 10. Reopening, Corrections, and Superseding Triggers

A record's trigger may need re-evaluation due to a new business event.

### Ticket Closed Then Reopened

~~~text
2026-11-02: TICKET_CREATED          (revision 1)
2026-11-05: TICKET_CLOSED           (revision 8)
2026-11-06: TICKET_REOPENED         (revision 9)
2026-11-09: TICKET_FINAL_CLOSED     (revision 15)

If policy selects final closure:
  - Closure revision 8 is no longer the active trigger.
  - Final closure revision 15 becomes the new trigger candidate upon verification.
  - Never reset due to a comment or indexing on 11/10.
~~~

**Reopening does not automatically reset every deadline.** Sometimes a record reopens to fix a technical typo while historical obligations follow a separate rule. Define behavior by record class and purpose; never treat an "OPEN" status in an auxiliary system as unilateral override authority.

### Trigger Correction

If the authoritative source confirms contract termination actually occurred on Nov 20 rather than Nov 18:

1. Record a **correction event** with reason, `sourceRevision`, and authority.
2. Verify which records belong to the same trigger occurrence and policy.
3. Recalculate `dueAt` from the corrected effective timestamp.
4. Propagate changes to schedulers/indexes/partners within scope.
5. Reconcile pending tasks, including jobs that already selected the record under the old date.
6. Retain historical audit entries as needed to explain the correction, without letting stale entries act as active triggers.

A correction arriving after a purge may not allow restoring deleted content. That is why source data/triggers must be verified against authoritative sources and **rechecked right before irreversible actions**.

## 11. Late, Out-of-Order, and Replayed Events

Retention triggers traveling over event buses, CDC, batches, or APIs can be delayed, duplicated, or lost. If the scheduler looks only at when the consumer received an event, `dueAt` will drift.

| Stream flaw | Example | Control |
| --- | --- | --- |
| **Late event** | Contract-end event arrives days late | Use verified `effectiveAt`, not `receivedAt`. |
| **Duplicate** | Ticket-close event emitted twice | Idempotency by `eventId`/`occurrenceRef`. |
| **Out-of-order** | Reopen rev 9 arrives before close rev 8 | Check source revision/state machine; block reverting to old trigger. |
| **Missing event** | CDC drops `FINAL_CLOSED` | Gap detection and SoR reconciler. |
| **Old snapshot replay** | Restore re-emits superseded triggers | Versioned state/tombstones and restore reconciliation. |
| **Schema drift** | Producer redefines `closedAt` | Schema contracts, versioning, and migration reviews. |
| **Cross-system timestamps** | Two sources report different dates | Authority registry and conflict-resolution rules. |

### Illustrative Event Envelope

~~~json
{
  "eventId": "evt-ticket-final-15",
  "eventType": "TICKET_FINAL_CLOSED",
  "schemaVersion": 2,
  "recordRef": "T-508",
  "recordClass": "SUPPORT_RESOLUTION_RECORD",
  "sourceSystemRef": "support-service",
  "sourceRevision": 15,
  "effectiveAt": "2026-11-09T10:00:00Z",
  "committedAt": "2026-11-09T10:00:05Z",
  "purposeRef": "SUPPORT_RESOLUTION_RECORDKEEPING",
  "evidenceRef": "support-state-transition-15",
  "previousTriggerRef": "ticket-closure-revision-8"
}
~~~

No email, phone, or raw `customerMessage` appears in the event because retention schedulers normally only need **record ID, event type, revision, and effective timestamp**. If an event includes sensitive fields, justify each field by purpose and recipient.

## 12. One Record with Multiple Purposes and Retention Rules

A record can serve multiple purposes with distinct durations/triggers. Never enforce one single rule just because all fields reside in one row or one PDF.

### Example

| Data segment | Purpose | Illustrative trigger | Action when need ends |
| --- | --- | --- | --- |
| Ticket handling details | Resolution and support QA | `TICKET_FINAL_CLOSED` | Keep per record rule, then review/dispose. |
| Temp OCR attachment | Extract text for processing | `OCR_JOB_COMPLETED` or `UPLOAD_CANCELLED` | Clean temporary files under separate policy. |
| Contact channel snapshot | Respond to active ticket | `RESPONSE_TASK_COMPLETED` | Delete snapshot if no other purpose remains. |
| Transaction proof metadata | Reconciliation/obligations | `RECORD_OBLIGATION_TRIGGER` per approved rule | Keep strictly needed fields; separate excess. |
| Minimal audit metadata | Operation traceability | `AUDIT_EVENT_OCCURRED` or policy-selected event | Store bounded metadata, no raw input. |
| Aggregated reporting metrics | Operational statistics | `REPORT_PERIOD_APPROVED` | Retain metrics per policy; avoid raw records. |

### Avoiding Two Opposite Errors

**Error A – Deleting everything when one purpose ends:** risks prematurely destroying fields/records required for an independent obligation. **Error B – Keeping everything intact because one obligation remains:** over-retains unneeded attachments, contacts, free text, and tokens.

Good design separates **retention obligations by record class/field/derived asset**, minimizes kept content, and restricts usage rights to active valid purposes. Where assets cannot be split physically, review suitable controls rather than blindly applying "longest duration for everything."

## 13. Legal Holds and Valid Exceptions

A **legal hold** or valid preservation order can suspend deletion of a record set that reached normal policy expiry. However, holds must remain scoped and must never excuse indefinite retention of everything.

| Hold attribute | What to record |
| --- | --- |
| **holdRef/authority** | Decision and authorized person/body. |
| **scope** | Which records, individuals, cases, timeframes, and data types? |
| **reason/legal basis review** | Substantiated basis and description per workflow. |
| **effectiveFrom/status** | Is the hold active, pending, or released? |
| **reviewOwner/nextReview** | Reviewer and re-evaluation milestone. |
| **allowedAccess** | Who may access/query during the hold? |
| **releaseDecisionRef** | Proof of hold termination and resumed policy. |

**Never delete to bypass a valid hold.** Nor treat a hold as license to use data for marketing, AI training, or unrelated purposes. During preservation, data still requires authorization, security, minimization on non-held copies, and access monitoring.

When a hold is released, **re-evaluate disposition conditions**, never auto-deleting without checking remaining purposes/obligations. Whether additional retention time is added depends on specific policy/law, with no single universal formula.

## 14. Retention Triggers and Data Labels

A **classification label** describes sensitivity or disclosure impact, while a **retention trigger** describes a lifecycle event. They work together during enforcement without replacing one another.

| Data category/sensitivity | Impact on handling | Trigger needing independent evaluation |
| --- | --- | --- |
| `CONTACT_DATA` / `CONFIDENTIAL` | Viewing rights, masking, limited sharing | Contact snapshot ends need; do not derive days from label. |
| `AUTH_SECRET` / `RESTRICTED` | Restrict logging/display, revoke/rotate | Token/session expires; exposed secrets need immediate remediation. |
| `TRANSACTION_DATA` / `CONFIDENTIAL` | Access by record and purpose | Transaction complete or approved recordkeeping event. |
| `DOCUMENT_ATTACHMENT` / `RESTRICTED` | Security scanning, strict access, derivative control | Related task/recordkeeping conditions. |
| `AGGREGATE_METRICS` / `INTERNAL` | Control publication and small-group linkage | Reporting period closed; statistical purpose ended. |
| `FREE_TEXT` / sensitivity by content | May contain unexpected data or secrets | Business workflow and separate retention for raw/derived content. |

There is no universal rule that "RESTRICTED stays longer than CONFIDENTIAL." A highly sensitive token may need to expire and be purged rapidly; a less sensitive transaction record may require retention under a defined obligation.

**Label changes** may require updating permissions, masking, or storage policies, yet do not automatically reset retention triggers. If a change introduces a new obligation or purpose, conduct a substantiated review and version the decision.

## 15. Policy-as-Data Design for Triggers and Disposition

A policy can express **record classes, source events, verification criteria, due calculation methods, actions, and targets requiring reconciliation**. The YAML below is a logical learning sample, **not a ready-to-run config or legal retention standard**.

~~~yaml
retentionGovernance:
  registryRef: RETENTION_POLICY_REGISTRY
  version: "2.0"
  ownerRole: data_governance
  requireApprovedPurpose: true
  requireAuthoritativeTrigger: true
  defaultUnknownAction: PENDING_REVIEW_AND_RESTRICT_USE

  rules:
    - ruleId: SUPPORT_RESOLUTION_RECORD
      recordClass: SUPPORT_RESOLUTION_RECORD
      purposeRef: SUPPORT_RESOLUTION_RECORDKEEPING
      authoritativeSourceRef: support-service
      triggerType: TICKET_FINAL_CLOSED
      triggerVerificationRef: VERIFIED_TERMINAL_TRANSITION
      reopenHandling: REQUIRE_TRIGGER_REASSESSMENT
      durationPolicyRef: APPROVED_SUPPORT_RETENTION
      calendarRuleRef: RETENTION_CALENDAR_RULES
      dispositionAction: REVIEW_THEN_DISPOSE
      copyLineageRef: SUPPORT_RECORD_COPIES

    - ruleId: TEMP_OCR_ARTIFACT
      recordClass: OCR_STAGING_DATA
      purposeRef: DOCUMENT_PROCESSING
      authoritativeSourceRef: document-processing-service
      triggerType: OCR_JOB_COMPLETED_OR_ABORTED
      durationPolicyRef: APPROVED_TEMP_ARTIFACT_TTL
      dispositionAction: DELETE_IF_ELIGIBLE
      copyLineageRef: OCR_TEMP_COPIES

    - ruleId: APPROVED_WEEKLY_METRICS
      recordClass: AGGREGATE_REPORT
      purposeRef: OPERATIONAL_REPORTING
      authoritativeSourceRef: reporting-service
      triggerType: REPORT_PERIOD_APPROVED
      durationPolicyRef: APPROVED_METRICS_RETENTION
      dispositionAction: REVIEW_THEN_DISPOSE
      copyLineageRef: APPROVED_METRIC_COPIES

  protection:
    labelVocabularyRef: DATA_LABELS@2.0
    accessPolicyRef: RETENTION_WORKER_ACCESS
    auditPolicyRef: RETENTION_AUDIT_METADATA_ONLY
    noRawPayloadLogging: true
    legalHoldRegistryRef: APPROVED_HOLD_REGISTRY

  execution:
    dryRunBeforeBulkDisposition: true
    verifyTriggerAgainstSoR: true
    recheckHoldImmediatelyBeforeAction: true
    useIdempotentJobs: true
    reconcileCopiesBeforeCompletion: true
    failOnUnknownPolicyVersion: true

  reviewTriggers:
    - new_record_class
    - changed_processing_purpose
    - new_retention_obligation
    - source_event_semantics_changed
    - new_downstream_copy
    - legal_hold_change
    - backup_restore
~~~

**`durationPolicyRef`** replaces sample day counts to emphasize that periods must come from authoritative decisions. A YAML policy invented by a product team cannot substitute for legal obligation assessments and approval records.

If a real engine cannot enforce multiple policies on one record, model separate **asset segments/derived records** or review workflows. Never quietly pick the longest rule and claim all fields remain necessary.

## 16. Trigger Occurrence Records and Due Decisions

Triggers should retain **historical evidence**, whereas `dueAt` is a **value that may need recalculation** if the trigger or policy validly changes.

~~~yaml
retentionTriggerOccurrence:
  triggerRef: ticket-final-close-15
  recordRef: ticket-T508
  recordClass: SUPPORT_RESOLUTION_RECORD
  triggerType: TICKET_FINAL_CLOSED
  sourceRef: support-service
  sourceRevision: 15
  effectiveAt: "2026-11-09T10:00:00Z"
  committedAt: "2026-11-09T10:00:05Z"
  verifiedState: VERIFIED
  evidenceRef: support-state-transition-15
  supersedesRef: ticket-close-8

retentionDecision:
  decisionRef: ticket-T508-retention-2
  recordRef: ticket-T508
  purposeRef: SUPPORT_RESOLUTION_RECORDKEEPING
  ruleRef: SUPPORT_RESOLUTION_RECORD
  retentionPolicyRef: APPROVED_SUPPORT_RETENTION
  policyVersion: "2.0"
  triggerRef: ticket-final-close-15
  dueAtRef: CALCULATED_BY_APPROVED_POLICY
  holdEvaluationRef: HOLD_REVIEW_CURRENT
  dispositionState: NOT_DUE
  copyLineageRef: SUPPORT_RECORD_COPIES
~~~

IDs and dates in the example are hypothetical. In practice, `VERIFIED` is used only after reconciling evidence; `dueAt` must be computed from real durations and calendar rules rather than storing descriptive strings in timestamp columns.

### Separating Immutable Facts from Current Decisions

- **Trigger occurrence:** proof an event occurred and was verified.
- **Trigger correction/supersession:** proof explaining why an occurrence no longer sets the clock.
- **Current retention decision:** active rule, `dueAt`, holds, disposition state.
- **Execution evidence:** which job ran, which scopes/targets were verified, which exceptions remain.

This structure explains why `dueAt` changed without erasing audit history.

## 17. Illustrative SQL Finding Due Records

The PostgreSQL example below takes an internal **retention_interval approved by the policy system**; never read client-supplied intervals. This example covers only rules expressible via `timestamp + interval`; rules anchored to calendar dates, fiscal year ends, or other conditions require an appropriate calculation engine.

~~~sql
CREATE TABLE retention_decision (
    record_ref          text NOT NULL,
    purpose_ref         text NOT NULL,
    trigger_ref         text NOT NULL,
    trigger_at          timestamptz NOT NULL,
    policy_ref          text NOT NULL,
    policy_version      text NOT NULL,
    retention_interval  interval NOT NULL,
    due_at              timestamptz NOT NULL,
    decision_state      text NOT NULL,
    source_revision     bigint NOT NULL,
    PRIMARY KEY (record_ref, purpose_ref)
);

-- Due candidates only; this is NOT a deletion command.
SELECT
    d.record_ref,
    d.purpose_ref,
    d.trigger_ref,
    d.policy_ref,
    d.policy_version,
    d.due_at
FROM retention_decision AS d
WHERE d.decision_state = 'NOT_DUE'
  AND d.due_at <= CURRENT_TIMESTAMP;
~~~

### Why That Query Is Not Enough to Delete

It has not verified **source state, policy validity, multiple purposes, legal holds, worker permissions, record class, copies, newer revisions, or arriving corrections**. A production system must never run `DELETE FROM source WHERE due_at <= now()` directly from this summary table.

Use **candidate selection** in the scheduler, then hand off to a **decision evaluator** verifying authority and scope. Job selection and deletion are two separate steps because data can change in between.

### Mistakes Calculating `dueAt` in SQL

~~~sql
-- ANTI-PATTERN: counting from last update, not necessarily a business trigger.
SELECT id
FROM support_ticket
WHERE updated_at < CURRENT_TIMESTAMP - INTERVAL '1 year';
~~~

This anti-pattern query illustrates misusing `updatedAt` without knowing policy; **"1 year" here is in no way a recommended duration**. It can delete reopened tickets early or keep tickets repeatedly touched by indexing jobs far too long.

## 18. Pseudocode: Checking Eligibility Immediately Before Disposition

~~~text
function evaluateRetentionDisposition(recordRef, purposeRef, worker):
    assertAuthorizedRetentionWorker(worker)

    record = trustedSoR.getMetadataAndCurrentRevision(recordRef)
    if record is null:
        return recordSafeOutcome("SOURCE_NOT_FOUND_RECONCILE")

    policy = approvedRetentionRegistry.resolve(
        record.classification, record.recordClass, purposeRef
    )
    if policy is null or not policy.isApproved:
        markReview(recordRef, "UNKNOWN_RETENTION_POLICY")
        return

    trigger = trustedTriggerRegistry.getCurrentVerifiedOccurrence(
        recordRef, policy.triggerType, policy.sourceRef
    )
    if trigger is null or trigger.state != "VERIFIED":
        markReview(recordRef, "UNVERIFIED_TRIGGER")
        return

    if not trustedSoR.confirmsTriggerStillApplicable(
        recordRef, trigger.sourceRevision, policy.triggerCondition
    ):
        markReview(recordRef, "TRIGGER_STATE_CHANGED")
        return

    dueAt = trustedPolicyClock.calculateDueAt(
        trigger.effectiveAt, policy.calendarRuleRef, policy.durationRuleRef
    )
    if trustedClock.now() < dueAt:
        return recordSafeOutcome("NOT_DUE")

    applicableHolds = trustedHoldRegistry.getApplicableActiveHolds(recordRef)
    requiredPurposes = trustedPurposeRegistry.getValidRequirements(recordRef)
    decision = trustedDispositionPolicy.evaluate(
        record = record,
        purpose = purposeRef,
        dueAt = dueAt,
        holds = applicableHolds,
        remainingPurposes = requiredPurposes
    )

    if decision.status != "ELIGIBLE":
        recordSafeOutcome(decision.status)
        return

    authorization = requireApprovedDispositionDecision(decision)
    assertSourceRevisionPolicyAndHoldUnchanged(
        recordRef, record.revision, policy.version, authorization
    )

    operation = trustedDispositionService.runIdempotently(
        recordRef = recordRef,
        action = authorization.action,
        scope = authorization.scope,
        expectedRevision = record.revision
    )

    copies = trustedCopyReconciler.applyAndVerify(
        recordRef, authorization.action, policy.copyLineageRef
    )
    safeAuditWithoutPayload(
        recordRef, trigger.reference, policy.reference,
        operation.status, copies.status
    )
    if not copies.allRequiredTargetsVerified:
        markIncompleteAndScheduleReview(recordRef)
~~~

**Pseudocode is a thinking framework**, not complete production code. Address race conditions, concurrency/transaction boundaries, object locks, immutable backups, tenant permissions, rate limits, retries, partial failures, and concurrent events. Most importantly, **never decide deletion from `dueAt` alone**—re-evaluate source/holds/other purposes right before the action.

## 19. From Trigger to Disposition: Reconciled Pipeline

~~~mermaid
flowchart TD
    A["SoR emits versioned business event"] --> B["Trigger registry verifies occurrence"]
    B --> C["Retention policy resolver by recordClass/purpose"]
    C --> D["Calculate versioned dueAt with time rules"]
    D --> E["Candidate scheduler / dry-run"]
    E --> F["Recheck SoR, policy, holds, and purposes"]
    F --> G{"Eligible within scope?"}
    G -->|No or unclear| H["NOT_DUE / HOLD / PENDING_REVIEW"]
    G -->|Yes| I["Approval + idempotent disposition"]
    I --> J["SoR and object versions"]
    I --> K["Cache, index, temporary copies"]
    I --> L["Exports, partners, analytics/test"]
    I --> M["Backup/restore lifecycle review"]
    J --> N["Reconciliation"]
    K --> N
    L --> N
    M --> N
    N --> O{"Sufficient evidence across scope?"}
    O -->|No| P["PARTIAL / FAILED + owner + retry"]
    O -->|Yes| Q["VERIFIED_DISPOSED + audit metadata"]
~~~

**Permissions and data can change between candidate selection and disposition execution.** Therefore, schedulers must not send deletion commands carrying full payloads, and workers must verify **conditions still hold**. Idempotency ensures reruns cause no corruption when queues redeliver late or jobs crash.

For bulk operations, dry-runs require reference lists, counts, record classes, and `policyRefs`, scope approvals, rate limits, canary execution where appropriate, and circuit breakers when anomalies appear.

## 20. Triggers and Copies: Source, Archive, Cache, Logs, Testing

A single trigger may relate to many assets, yet **never blindly broadcast one expiry date as a deletion rule** to every destination.

| Data copy | Relationship to source trigger | What to verify |
| --- | --- | --- |
| **SoR** | Holds authoritative record and business state | Correct trigger; remaining active purposes/holds. |
| **Archive** | May be archived per record's business events | `archivedAt` never resets clock; check object versions. |
| **Operational cache** | Short-lived task copy | Separate TTL/invalidation; never keep plaintext as long as source. |
| **Search index/OCR text** | Derived from records/files | Delete/minimize when source ends purpose; prevent stale snippets. |
| **Event queue/DLQ** | Messages holding references or data | TTL/replay rules; prevent resurrecting deleted objects. |
| **Analytics extract** | Raw/aggregate copies for reporting | Keep only needed fields; evaluate separate trigger if purpose differs. |
| **Partner CSV/export** | Shared per recipient/purpose | Contractual disposition/correction workflow and obligations. |
| **Logs/audits** | Event metadata and minimal proof | Never log raw payloads to prove deletion; separate duration. |
| **Backup/snapshot** | Point-in-time recovery state | Rotation schedule, selective-delete limits, restore reconciliation. |
| **Test/training data** | Sample or derived data | Prefer synthetic; real data requires separate purpose/trigger/retention. |

For example, a support record uses trigger `FINAL_CLOSED` while **OCR staging** uses `OCR_JOB_COMPLETED`. Retaining both on the long-term rule keeps excess data too long; deleting both right after OCR completes destroys information the support record needs. Separate **assets and purposes**.

### Propagation and Proof

A disposition event can carry `recordRef`, `decisionRef`, `action`, and `sourceRevision`; consumers confirm handling or log exceptions. When third parties still hold received copies, distinguish **request sent**, **acknowledgment received**, and **sufficient evidence verified**.

## 21. Restores and the Risk of Restarting Clocks

A database restore, data migration, or object storage class change can leave `createdAt`/`updatedAt` newer than the original values. **Never let recovery generate new triggers**, except where business logic and policy explicitly specify.

### Safe Restore Procedure

1. Identify which records, trigger occurrences, policy versions, and hold states the snapshot/backup holds.
2. Restore into an access-restricted zone matching content sensitivity.
3. Load **authoritative correction, revocation, and deletion decisions** occurring after the snapshot timestamp.
4. Synchronize the trigger registry and current decisions by version; never trust all restored state as current.
5. Block indexes/APIs/exports from returning validly processed records to live traffic.
6. Check completed or `PARTIAL` disposition jobs to avoid rerunning out-of-scope operations.
7. Verify active holds/permissions/retention before opening access.
8. Record recovery, verification, and temporary-data cleanup evidence.

**Immutable backups** may not support immediate per-record purging. Document the limitation, access restrictions, snapshot lifecycle expiry, and post-restore checks rather than falsely claiming every byte vanished.

## 22. Distinguishing Retention Triggers from Deletion-Request Triggers

When an individual requests deletion, restriction, or rectification, that is an **event requiring procedural assessment**, not necessarily an automatic trigger to delete all linked records.

### Illustrative Distinctions

| Event | Do not do | Must do |
| --- | --- | --- |
| User submits deletion request | Immediately delete everything ignoring obligations | Verify requester, scope, basis, and valid exceptions. |
| User withdraws contact permission for a channel | Keep sending because logs still hold data | Block channel use outside permitted purposes; review copies. |
| User updates contact info | Reset retention across all records | Update active SoR, propagate corrections, distinguish historical records. |
| Order completes | Delete all account records | Classify record class, purpose, and corresponding trigger. |
| Legal hold released | Auto-delete without further checks | Review remaining rules/obligations prior to disposition. |

**A request may open a deletion/remediation workflow with its own SLA**, yet request-handling deadlines must not be mixed with per-record-class retention clocks. Specific rights and obligations depend on applicable legal/operational frameworks; never fabricate a universal deadline.

## 23. Controlling Triggers in APIs, Events, and Access Control

An actor could spoof a closed status or timestamp to force premature deletion. Retention triggers must therefore be **authorized business events**, never arbitrary client request fields.

| Entry point | Recommended control |
| --- | --- |
| **User API** | Users execute only authorized actions; never accept client-supplied `finalClosedAt` or `policyRef` to forge triggers. |
| **Service event** | Authenticate producer, validate schema/version, trust boundaries, and record ownership. |
| **Admin action** | Dedicated permissions, rationale, approval, and audit; never use admin overrides as a routine bypass. |
| **Migration/backfill** | Verify source of truth, plans, and replay semantics; never silently extend retention. |
| **Partner callback** | Treat callbacks as signals, not automatically final authority for a record class. |
| **Scheduler** | Selects candidates only; cannot authorize deletion without evaluator approval. |
| **Data pipeline/BI** | Never let analysts alter `triggerAt` in the SoR to lengthen or shorten durations. |
| **Restore job** | Never bring back old snapshots as current policy state without reconciliation. |

**Received events must carry exact semantics:** a partner webhook `deliveryStatus=COMPLETED` is a partner signal, yet the SoR must confirm whether the transaction actually finished, whether return or reconciliation windows remain, and which trigger retention policy uses.

## 24. Monitoring, Testing, and Trigger Quality

Do not measure success solely by how many deletion jobs ran on schedule. Prove **triggers were accurately chosen, events hold sufficient evidence, and copies were handled within required scope**.

### Monitoring Metrics

| Metric | Meaning |
| --- | --- |
| **Trigger coverage** | % of assets/record classes with valid trigger type, source, owner, purpose, and policy. |
| **Unverified trigger count** | Records lacking verifiable event/ref/`effectiveAt`. |
| **Trigger source conflict rate** | Records with conflicting sources or versions. |
| **Late/missing trigger events** | Delayed, dropped, duplicate, or out-of-order events. |
| **Due calculation accuracy** | Compliance with approved calendar rules and policy versions. |
| **Reopen/correction processing lag** | Time to update due decisions after state-changing events. |
| **Due backlog** | Records past due yet unprocessed, with reasons/owners. |
| **Hold scope review** | Holds past review dates or with ambiguous scopes. |
| **Disposition eligibility mismatch** | Candidates mis-selected because policy/hold/purpose shifted. |
| **Copy reconciliation coverage** | % of SoR/index/export/partner/backup targets with clear outcomes. |
| **Resurrection events** | Deleted records reappearing after replay/migration/restore. |
| **Data minimization outcome** | Unneeded raw/attachment/cache items removed on time. |

### Recommended Test Suite

1. **Initial ticket closure:** trigger recorded strictly per approved terminal-state policy.
2. **Ticket reopen:** prior trigger superseded/reviewed per rules; no premature deletion.
3. **Technical comment after closure:** `updatedAt` shifts without resetting the trigger.
4. **Late archival:** `archivedAt` does not extend the source record's clock.
5. **Late event:** `effectiveAt` and revision verified; never blindly replaced with `receivedAt`.
6. **Out-of-order/duplicate events:** stale version does not revert `dueAt`.
7. **Trigger lacking evidence:** routes to review; neither auto-deletes nor grants new access.
8. **Two purposes with differing periods:** required portion retained properly; excess minimized if policy permits.
9. **Scoped hold:** blocks only assets in scope, without extending the whole dataset.
10. **Hold released:** disposition eligibility re-evaluated, not mechanically concluded.
11. **Local time vs. UTC:** test day/month boundaries, leap years, and DST where applicable.
12. **Policy version change:** recalculated where permitted per effective rules; no arbitrary retroactivity.
13. **Source correction:** new event replaces trigger after review; scheduler rechecks before purge.
14. **Versioned deletion:** noncurrent object versions not missed when required.
15. **Candidate query racing with reopen:** no deletion if source conditions changed.
16. **Mid-job failure:** records `PARTIAL`, retries idempotently, never reports `VERIFIED_DISPOSED`.
17. **Partner exports:** track recipient status and unverified exceptions.
18. **Backup restore:** neither resets triggers nor resurrects validly processed records.
19. **OCR staging files:** cleaned by their own trigger job rather than kept alongside source records.
20. **Logs/test data:** never copy raw payloads for testing; use synthetic fixtures and safe metadata.

Testing hypothetical dates and synthetic data should use **fake clocks, synthetic records, and policy fixtures**. Never use real records to test leap years or late events.

## 25. Case Study: Reopened Support Records and Over-Retained Archives

An enterprise runs:

~~~text
support-service:
  ticketRef, accountRef, customerMessage, status
  createdAt, updatedAt, closedAt, statusRevision

document-service:
  attachments, OCR staging, previews, thumbnail, search index

archive-service:
  copies entire closed ticket + attachments
  stores archivedAt, originalClosedAt
  objectVersioning = enabled

analytics:
  monthly raw CSV export, weekly aggregate report

partner:
  receives attachment for authorized review

backup-test:
  snapshots source/archive; test has last-month copy

retention-job:
  selects WHERE archivedAt + configuredDuration <= now()

timeline:
  2026-11-02 TICKET_CREATED
  2026-11-05 TICKET_CLOSED
  2026-11-06 TICKET_REOPENED
  2026-11-09 TICKET_FINAL_CLOSED
  2026-11-20 ARCHIVED
  2026-11-22 metadata indexed again

special condition:
  one attachment belongs to a separately approved hold
  some ticket data remains needed for approved recordkeeping
  OCR temp files have no business reason to remain long-term
~~~

Operations wants to switch the retention query from `archivedAt` to `updatedAt` because `updatedAt` is "always the latest." Security requires reviewing triggers, copies, and obligations before approving the deletion job.

### Tasks

1. Explain why **`archivedAt`, `updatedAt`, and first closure** are not automatically valid triggers.
2. Propose **trigger type, source of authority, `occurrenceRef`, and event/versioning** for the ticket record.
3. Distinguish **main ticket lifecycle, held attachment, OCR staging, and aggregate reporting**.
4. Design handling for **reopening, corrections, and late events** without arbitrarily resetting retention.
5. Describe handling for a **scoped hold**, including after the hold is lifted.
6. Build a **dry-run decision table** covering `NOT_DUE`, `DUE`, `HOLD`, `REVIEW_REQUIRED`, and `PARTIAL`.
7. Design propagation across archive versions, search indexes, CSVs, partners, backups, and testing.
8. Select **tests/metrics/evidence** proving neither premature deletion nor excess retention.

### Guided Solution Hints

**Task 1 – Pick the right event.** `archivedAt` is the storage-move date, `updatedAt` changed during metadata indexing, and the first closure was reopened. If policy picks final closure, the Nov 9 occurrence is the candidate trigger, though record conditions/obligations still require verification.

**Task 2 – Contract.** Emit `TICKET_FINAL_CLOSED` from the support SoR with `recordRef`, `eventId`, `sourceRevision`, `effectiveAt`, `evidenceRef`, and `retentionPolicyRef`. Consumers track versions, ignore stale events, and route unverified events to `PENDING_REVIEW`.

**Task 3 – Separate scopes.** The ticket record follows its retention class; the held attachment stays within scope; OCR staging cleans up on job completion/cancellation; aggregate reports follow reporting-period triggers rather than raw ticket schedules.

**Task 4 – Reopening.** New event revisions trigger re-evaluation. Do not treat every update as a reopen or reset. Late events rely on verified `effectiveAt`/`sourceRevision`; schedulers recheck immediately before disposition.

**Task 5 – Holds.** Block deletion strictly on items covered by the valid hold, restrict access, and schedule reviews; once lifted, evaluate remaining purposes before applying policy. Never bypass preservation or use a hold to retain unrelated attachments.

**Task 6 – Dry-run.** Output `recordRef`, `triggerRef`, `policyRef`, `dueAt`, `holdRef`, `remainingPurposeRefs`, `dispositionCandidate`, and `decisionReason`. Never generate report files containing full `customerMessage` or document images.

**Task 7 – Copies.** Archives must address noncurrent versions; indexes/OCR/previews carry separate TTLs; CSV exports and partners track recipients and evidence; backups note selective-delete limits and restore gates; tests default to synthetic data.

**Task 8 – Verification.** Test out-of-order events, reopens, metadata edits, DST/calendar boundaries, hold/release, record corrections, cross-purpose records, object versioning, partial deletions, restores, and job retries. Monitor trigger coverage, due backlogs, copy reconciliation, resurrections, and overdue temporary raw copies.

## 26. Common Mistakes

| Mistake | Why wrong | Remediation |
| --- | --- | --- |
| Using `createdAt` for all records | Many periods begin after a relationship/task ends | Triggers per record class and purpose. |
| Using `updatedAt` because it always exists | Technical updates prolong retention | Verify business events and `sourceRevision`. |
| Using `archivedAt` because data is archived | Storage moves create no new retention basis | Preserve original trigger and policy version. |
| Picking the max date of multiple events blindly | Condition semantics may differ | Define approved terminal/compound triggers. |
| Deleting as soon as trigger hits | Purposes, holds, versions, or corrections remain | Eligibility evaluator and pre-purge recheck. |
| Assuming holds pause clocks and auto-add time | Not every law/policy works that way | Separate `dueAt` from disposition-blocking holds. |
| One period for all fields/files | Temp data and primary records serve different purposes | Separate record classes and derived assets. |
| Using `RESTRICTED` label to pick years | Labels measure protection, not duration | Purpose/obligation/trigger-based retention. |
| Trusting client-supplied `finalClosedAt` | Triggers could be spoofed or forced early | SoR-authoritative events and permission checks. |
| Using `receivedAt` for late events | Distorts or extends retention clocks | Use verified `effectiveAt`. |
| Letting replayed v11 overwrite v12 | Reverts active trigger backward | Monotonic revisions and idempotency. |
| Querying `dueAt` and running `DELETE` directly | Races with reopens/holds and multi-purposes | Re-evaluate + approval + expected revision. |
| Assuming object delete removes all versions | Noncurrent versions, indexes, and exports persist | Copy lineage and version-aware verification. |
| Assuming partner receiving delete notice equals deleted | Processing may lag or exceptions exist | Track receipts/evidence per recipient. |
| Letting backup restores reset clocks | Keeps old data alive too long or resurrects it | Trigger registry and restore reconciliation. |
| Treating UNKNOWN trigger as keep forever | Ownerless backlog retaining excess data | Time-bounded `PENDING_REVIEW` and access limits. |
| Logging raw data to prove disposition | Creates new sensitive copies | Metadata audit references and outcomes. |
| Changing policy version without checking retroactivity | Premature deletion or unjustified extension | Effective-date/versioned decisions and reviews. |

## 27. Self-Assessment Checklist

- Do I distinguish **trigger, retention duration, `dueAt`, eligibility, execution, and verification**?
- Do I know which **record class and purpose** applies to each data type and copy?
- Are triggers anchored to **authoritative business events**, not defaulting to `createdAt`/`updatedAt`/`archivedAt`?
- Are **terminal states, reopens, corrections, and compound trigger conditions** explicitly defined?
- Do trigger occurrences capture **`eventId`, `sourceRef`, revision, `effectiveAt`, `evidenceRef`, and `policyRef`**?
- Do I reject **client-supplied timestamps and `purposeRef`** when deciding deletion?
- Are policy calendar rules, timezones, period ends, DST, and leap years defined?
- Do I distinguish **`effectiveAt`, `committedAt`, `receivedAt`, and `dueAt`**?
- Are **late, duplicate, out-of-order, missing, and replayed events** handled?
- Are multi-purpose assets evaluated **per data segment and per obligation**, avoiding blanket keep/delete?
- Do legal holds carry **scope, owner, review, and release workflows** rather than indefinite flags?
- Do I recognize that **reaching `dueAt` does not grant deletion authority**, and holds do not automatically reset clocks?
- Do disposition workers enforce **expected revisions, policy versions, source/hold rechecks, and authorization**?
- Are dry-runs, approvals, idempotency, retries, `PARTIAL` states, and reconciliation implemented?
- Does the data map include **SoR, archives/versions, caches, indexes, OCR, queues, exports, partners, backups, and testing**?
- Do derived/temporary copies have **distinct triggers and TTLs** when their purposes differ from the source?
- Do restores prevent **resetting triggers or resurrecting validly processed data**?
- Do metadata/audits record **reasons and outcomes** without copying raw customer payloads?
- Does monitoring track **trigger coverage, due backlog, correction lag, hold scope, and copy reconciliation**?
- Do tests cover **reopens, corrections, DST, policy drift, multi-purpose, races, partial failures, and restores**?
- When obligations are unclear, do I escalate to **privacy/legal/data owner review** rather than picking durations myself?
- Once purpose ends, can I prove **unneeded data was handled across all in-scope targets**?

**Expected learning outcome:** Learners can select and verify retention triggers aligned with business events, purposes, and record classes; calculate `dueAt` using versioned policies and appropriate time rules; handle reopens, late events, legal holds, and parallel obligations; implement approved disposition with rechecks, audits, and idempotency; and minimize redundant data across SoR, archives, logs, caches, exports, partners, backups, and test environments without deleting prematurely or retaining beyond approved bases.
