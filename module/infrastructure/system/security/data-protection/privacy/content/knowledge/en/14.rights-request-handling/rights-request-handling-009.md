# Recording Evidence of Request Handling

> **Chapter:** Request Intake and Handling  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparency, data subject rights, Privacy by Design, sharing governance, retention, deletion, and impact assessments.  
> **Focus:** Establishing, retaining, reconciling, and using **evidence of data subject rights request handling** to prove real actions occurred. Distinguishing received, assessed, dispatched to targets, completed per store, and communicated to the subject.

## Learning Objectives

After this lesson, learners can:

1. Explain why **a ticket ID or “Processed” status never by itself proves a data rights request was fulfilled**.
2. Identify **required evidence** across intake, standing verification, rights/exception review, decisioning, task dispatch, outcome confirmation, and response.
3. Design linkable `rights_request`, `decision_record`, `execution_task`, `evidence_manifest`, and `communication_record` artifacts without over-copying personal data.
4. Distinguish accurately among **received — dispatched — target accepted — target applied — verified complete**, including async APIs, queues, and vendors.
5. Design evidence tailored to distinct request types: access, rectification, erasure, consent withdrawal, objection/restriction, and information/portability requests where applicable.
6. Explain how to store evidence with dedicated **purpose, basis, access control, integrity, and retention limits**, avoiding using rights logs for behavioral tracking.
7. Reconcile results across services, warehouses, caches, logs, backups, and vendors; set up monitoring, failure handling, and scenarios warranting privacy impact assessments.

## 1. Why Record Evidence of Request Handling?

A learner on a training platform submits a request: “Delete data about my learning activities within the scope I am entitled to request.”

Support opens ticket `PRIV-241` and clicks **Close** after emailing Engineering. Next day, the dashboard displays **Completed**.

Behind the scenes:

- `Account Service` received the ticket but ran no task.
- `Learning Service` deleted some events from the primary DB.
- `Analytics Warehouse` still holds detailed tables containing `learner_id`.
- `Search Index` still exposes searchable entries via API.
- Support vendor returned HTTP `202 Accepted` without confirming execution.
- An older backup snapshot still retains pre-request state.
- An email sent to the learner reads “All data has been successfully deleted.”

**What is missing is evidence.** Closing a ticket proves nothing about downstream execution; `DELETE 1 row` at source proves nothing about copies; a vendor’s HTTP response proves nothing about third-party deletion.

> **Principle:** Claim completion strictly within **provable scope**. Records and events must establish *who requested, what was asked, which conditions applied, who decided, which systems acted, what outcomes were verified, and what the user was told*.

The goal of evidence is not “maximum possible logs.” Archiving ID photos, emails, study histories, and request texts indefinitely introduces fresh privacy risks inside privacy operations themselves.

## 2. How Does “Evidence” Differ from “Ticket Status History”?

Distinguish four layers:

| Layer | Question | Example | Limitation |
| --- | --- | --- | --- |
| **Intake record** | Which request, received when, via which channel? | `request_id=PRIV-241`, `received_at` | Does not prove right requester or valid standing. |
| **Decision record** | What scope, basis, exceptions, and resolution were approved? | `decision_id=DEC-19`, partial erasure ruling | Does not prove services executed the decision. |
| **Execution evidence** | What did each system/recipient do and what resulted? | `task_id=T-03`, `APPLIED`, `evidence_ref` | Does not prove all other systems finished. |
| **Response record** | What reply reached the requester and via what channel? | `response_id=RES-09`, `sent_at` | Successful email send does not prove accurate content without reconciliation. |

An **audit trail** logs chronological events and changes; an **evidence manifest** maps proof to every claim; a **workflow tracker** reflects task progress. These three can live together or separately, provided each layer’s accountability stays distinct.

### 2.1. Claims Must Be Bounded Accurately

- “Request received” applies only once the intake channel persists receipt.
- “Verified” applies only after appropriate verification truly completes.
- “Request approved” is a decision on right and scope—**not execution**.
- “Forwarded to processor” describes transmission only.
- “Processor received” differs from “processor completed.”
- “Deleted from primary DB” excludes warehouse, caches, backups, and vendors lacking separate confirmation.
- “Completed” requires **mandatory tasks within approved scope** to have verified results and remaining exceptions explained properly.

### 2.2. Prove Outcomes, Not Button Clicks

If staff click `Approve` and the transaction fails to commit, logs prove only a UI click, not a persisted decision.

If a consumer emits `task.completed` lacking results tied to the exact subject and scope, coordinators must still verify completeness before replying.

## 3. Scoping the Request Before Gathering Evidence

No single evidence bundle suits all requests. Classify the request and determine rights under applicable law.

| Request Category | What User Wants to Know or Achieve | Core Evidence |
| --- | --- | --- |
| **Information / explanation** | Purposes, recipients, processing details | Notice/processing record version, approved explanation, reply. |
| **Data access** | View or receive in-scope data | Verified scope, discovered datasets, filtering/redaction, secure delivery proof. |
| **Rectification** | Fix inaccurate details | Authoritative source edited, fields/scope, commit proof, sync targets. |
| **Erasure** | Remove eligible data or apply lawful equivalent | Decision/exceptions, per-store/copy tasks, outcomes, backup policy. |
| **Consent withdrawal** | Halt processing relying on withdrawn consent | Withdrawal event, effective timestamp, policy checks, stopped pipelines. |
| **Objection / restriction** | Stop or restrict processing under right conditions | Basis review, decision, processing blocks, state sync. |
| **Data portability** | Receive usable format or transfer where eligible | Scope check, format, recipient check, secure transfer, confirmation. |
| **Complaint on prior handling** | Why prior request was unfulfilled or wrong | Timeline, owners, step-by-step proof, investigation & remediation results. |

Not every right applies everywhere or under identical legal mechanics. For example, where GDPR applies, Articles 12–22 govern depending on the right; deployments in Vietnam must cross-check local rules and exceptions. **Never use a generic rights list to auto-approve or auto-refuse every request.**

## 4. Evidence Lifecycle from Intake to Closure

A request file typically moves through these steps:

1. **Intake:** capture request ID, server timestamp, channel, issue type.
2. **Triage:** separate rights requests, general questions, and security incidents.
3. **Verification:** where needed, confirm sender is subject or authorized agent.
4. **Scoping:** clarify data types, services, timeframe, purposes, recipients, specifics.
5. **Assessment:** review legal basis, right, exceptions, deadlines, suitable actions.
6. **Decision:** full approval, partial approval, clarification where fit, or reasoned refusal.
7. **Execution planning:** consult data map to list stores, copies, processors, task owners.
8. **Execution:** dispatch tasks, track outcomes, retries, exceptions per target.
9. **Reconciliation:** compare decided scope against per-target completion proof.
10. **Response:** deliver accurate results to the right person over a safe channel.
11. **Bounded retention:** govern accountability proof under defined purpose, limits, and access controls.
12. **Closure:** close solely under defined statuses without hiding open duties or incidents.

~~~mermaid
flowchart TD
    A["User submits request"] --> B["Intake, request ID,<br/>server timestamp"]
    B --> C["Triage + verify<br/>as needed"]
    C --> D["Rights scope, governing law,<br/>exceptions & purposes"]
    D --> E["Decision record<br/>with owner & version"]
    E --> F["Data map: stores,<br/>services, processors"]
    F --> G["Per-target tasks<br/>with task IDs"]
    G --> H["Execution evidence:<br/>outcomes, errors, exceptions"]
    H --> I{"Sufficient evidence<br/>across scope?"}
    I -->|"Not yet"| J["Retry / reconcile /<br/>escalate"]
    J --> H
    I -->|"Sufficient"| K["Review response content"]
    K --> L["Deliver to right person<br/>via secure channel"]
    L --> M["Retain minimal record<br/>& close with verification"]
~~~

Every step records **status** and **appropriate evidence** without archiving raw personal contents inside audit events. Outcomes include complete, partially complete, reasoned refusal, or governed open dependency—never just a boolean.

## 5. Evidence Matrix by Stage

| Stage | Recommended Record | What It Proves | What Must Not Be Inferred |
| --- | --- | --- | --- |
| Intake | `request_id`, `received_at`, channel, type | Organization received a request via a channel | Request is valid or resolved |
| Verification | Method/category, status, time, actor | Proportionate standing check occurred | Sender owns all data or all accounts |
| Assessment | Right, scope, law/basis, exceptions, memo ref | Why scope was approved/refused | Systems executed the decision |
| Task creation | `task_id`, owner, target, action, deadline rule | Required work was identified | Work was executed |
| Task dispatch | Dispatch/outbox ID, timestamp, transport state | Dispatched or accepted by intermediary | Target applied and committed |
| Target execution | Operation ID, outcome, record scope, evidence ref | Part executed per target semantics | All other copies and vendors finished |
| Reconciliation | Coverage, task outcomes, open exceptions | Overall state matches decision & target list | Zero data exists outside checked scope |
| Response | `response_id`, version, channel, `sent_at`, delivery status | What response the organization sent | Recipient read or agreed with outcome |
| Closure / retention | Closure reason, retention policy, next review | Workflow concluded under clear rules | Zero follow-up duties if dependencies remain |

This matrix is a **governance template**, not a rigid legal standard. Select evidence proportionate to request type, risk, and real obligations.

## 6. Intake and Verification: Sufficient Evidence Without Excess

Privacy systems risk two opposite errors:

- Demanding ID copies from **everyone**, even someone asking “Where is your privacy notice?”
- Sending an entire study dossier to an email address just because the sender knew an account name.

### 6.1. Risk-Matched Verification

| Request | Error Risk | Appropriate Verification Direction |
| --- | --- | --- |
| Asking public privacy notice content | Low | No ID documents or personal-record lookup needed. |
| Asking general retention policy | Low if answering general policy | Supply published info; don’t trigger unnecessary checks. |
| Exporting personal study progress | High (private disclosure) | Account-level or appropriate verification plus secure delivery. |
| Changing login email or deleting sensitive data | High (lockout or exposure) | Stronger checks matched to risk, authority, and policy. |
| Unsubscribing marketing email | Often needs less than full export | Proportionate rights mechanism with anti-abuse controls. |

### 6.2. What to Log on Verification?

Instead of storing ID scans in every ticket, log:

~~~yaml
verification:
  status: verified
  method: authenticated_portal_session
  verified_at: "2026-11-30T03:17:00Z"
  assurance_level: approved_for_access_request
  verifier_role: privacy_operations
  evidence_ref: restricted-verification-record/example-24
  raw_identity_document_stored: false
~~~

Values are illustrative; methods and assurance tiers require organizational assessment. Where identity or authority documents must be received, protect them, limit viewers, set retention, and delete once purpose ends.

### 6.3. Separate “Verified” from “Entitled to Full Fulfillment”

Someone verified as account owner may still request records involving others, statutory retention, or exceptions. Confirming **who asks** never replaces analyzing **which rights apply to which data**.

## 7. Decision Records and Processing Grounds

Execution evidence only makes sense when tied to **which decision was executed**.

A `decision_record` should answer:

- Which right category applies?
- Which data scope and timeframe were reviewed?
- Which processing role does the organization/recipient hold?
- Which rules, grounds, and exceptions actually apply?
- Outcome: full approval, partial approval, refusal, or extra verification?
- Who approved and when?
- If exceptions apply, what stays retained and **why**?
- Which policy, retention schedule, or legal memo versions were referenced?
- Can the decision be revisited if the user supplies new info?

### 7.1. Sample Decision Record

~~~yaml
decision_id: DEC-EXAMPLE-024
privacy_request_id: PRIV-EXAMPLE-241
right_type: erasure
evaluated_scope:
  categories:
    - optional_learning_activity
    - optional_recommendation_profile
  subject_ref: learner-example-24
decision: partially_approved
approved_actions:
  - stop_optional_recommendation_processing
  - remove_eligible_recommendation_profile
review_required_for:
  - transaction_records_with_retention_obligations
legal_review:
  jurisdiction: determine_for_actual_context
  applicable_rule_ref: approved_case_assessment_required
  exception_ref: documented_if_applicable
decision_owner: privacy_data_controller
approved_at: "2026-11-30T03:30:00Z"
policy_version: "RIGHTS-POLICY-2026-11"
evidence_ref: restricted-decisions/DEC-EXAMPLE-024
~~~

This is an educational template, **not legal approval**. You cannot infer a transaction-retention exception solely from table names; grounds and conditions must verify under applicable law.

### 7.2. Record Enough Rationale to Explain

`decision=DENIED` alone fails without denied scope and rationale. Yet never dump legal memos containing third-party details into broad app logs.

Keep **decision outcomes and reason codes** in ops records, pointing to **access-restricted assessment memos** when needed.

### 7.3. Consent Withdrawal Differs from Erasure

Withdrawing consent may mandate halting processing for that purpose at an effective timestamp, while erasure assesses stored records, bases, and exceptions. One ticket can cover both, yet should spawn **distinct actions** to capture accurate evidence for each duty.

## 8. Data Map: Evidence Must Cover Where Data Actually Lives

Before declaring done, know where relevant data sits. An online learning platform might span:

| Store / Processor | Potential Data | Task / Evidence Type |
| --- | --- | --- |
| `Account Service` | Profiles, email, account status | Edit/delete/restriction proof per decision |
| `Learning Service` | Progress, lesson logs, scores | Per-record/scope outcome, transaction reference |
| `Notification Service` | Addresses, mailing lists, send logs | Preference updates, job blocks, eligible deletions |
| `Analytics Warehouse` | Detailed events, derived data, summaries | Linkability assessment, retention/deletion proof |
| `Search Index / Cache` | Lookup copies or cached results | Invalidation/object-removal proof |
| `Event Broker / DLQ` | Messages holding data or keys | Processing stops, TTLs, backlog handling |
| `Log / Trace / APM` | Metadata, IDs, errors; occasional payloads | Valid retention scope, redaction/deletion policy, access control |
| `Backup / Snapshot` | Pre/post-request copies | Retention rules, restore & rights-replay rules |
| `Vendor / Processor` | Contractually shared data | Sent task ID, receipt/execution confirmations, exceptions, reconciliation |

**A target list is an inspection hypothesis, not proof of execution.** Verify the data map against code, schemas, event consumers, observability tools, permissions, and live vendors.

### 8.1. Data Lineage and Derived Data

If `learning_activity_summary` holds `learner_ref` or can link back to an account, derived data may still remain in personal-data scope. Inspect sources, transformations, and recipients.

Summary tables **truly incapable of reasonable re-identification** may be assessed differently, yet never claim anonymization merely for dropping emails or grouping monthly.

### 8.2. Task Graphs from the Data Map

Not every request hits every service. Target tasks by **decision scope**:

- `T-ACCOUNT` touches only relevant profile records.
- `T-LEARNING` handles only eligible progress.
- `T-ANALYTICS` assesses and processes still-identifiable records.
- `T-VENDOR` coordinates processors within scope and duties.
- `T-BACKUP` confirms restore/retention safeguards rather than claiming instant wipe of all backups if untrue.

Out-of-scope tasks should log `NOT_APPLICABLE` **with a reason**, rather than silently vanishing before declaring completion.

## 9. From Ticket to Task: Identifiers and Correlation

Avoid using raw emails or national IDs as keys across all logs. Give each layer clean IDs:

| ID | Bound To | Example |
| --- | --- | --- |
| `privacy_request_id` | Overall user request | `PRIV-241` |
| `decision_id` | Scope and handling ruling | `DEC-024` |
| `task_id` | Action at one target | `TASK-WH-07` |
| `operation_id` | Execution across APIs | `OP-712` |
| `event_id` | State/execution message | `EVT-991` |
| `vendor_request_id` | Vendor-side ticket/job | `VEND-18` |
| `evidence_id` | Discrete evidence artifact | `EVID-054` |
| `response_id` | Approved/sent reply | `RESP-017` |

`subject_ref` can live in a permissioned fulfillment store. Task targets should see only what they need to execute accurately. **Never dump full names, emails, or ticket texts into message brokers** when a governed subject token suffices.

### 9.1. Causal Traceability

~~~text
PRIV-241
  -> DEC-024  (scope: erase eligible recommendation data)
      -> TASK-REC-01  (Recommendation Store)
          -> OP-712  (delete approved profile)
              -> EVID-054  (transaction committed)
      -> TASK-WH-07   (Analytics Warehouse)
          -> EVID-055  (in progress; must not mark done)
      -> TASK-VEND-03 (vendor)
          -> VEND-18  (accepted; awaiting execution proof)
  -> RESP-017 (released only against verified outcomes)
~~~

Every arrow must be traceable. Merely seeing tasks run at 09:00 **does not prove** they belong to the same request.

## 10. Task Statuses Must Carry Verifiable Semantics

Avoid one blanket `SUCCESS` enum across the lifecycle. Define distinct meanings:

| Status | Proves | Does Not Prove |
| --- | --- | --- |
| `CREATED` | Task created per decision scope | Target received or executed |
| `QUEUED` | Task enqueued per system semantics | Consumer processed it |
| `DISPATCHED` | Task transmitted | Recipient committed |
| `ACCEPTED` | Target accepted intake | Actual operation completed |
| `IN_PROGRESS` | Target executing | Final outcome reached |
| `APPLIED` | Target action committed per contract | All other targets finished |
| `VERIFIED` | Coordinator/reconciler verified outcome against request | Zero data exists anywhere globally |
| `SKIPPED_NOT_APPLICABLE` | Excluded with documented rationale | Excuse to skip gaps |
| `EXCEPTION_APPROVED` | Exception approved with scope & reason | Data free to reuse across all purposes |
| `FAILED_RETRYABLE` | Transient failure with retry path | Completion |
| `FAILED_PERMANENT` | Cannot complete via current method | Safe closure without follow-up decision |
| `AWAITING_VENDOR_CONFIRMATION` | Dispatched/received; awaiting target proof | Vendor applied change |
| `ESCALATED` | Incident or exception owner assigned | Execution completed |

### 10.1. “Delete” Tasks Must Clarify What Was Deleted

`DELETE 4 rows` is meaningful only when you know:

- Which table/dataset ran?
- Which predicates selected the exact subject and eligible rows?
- Did any rows require exception retention?
- Did the transaction **commit** or roll back?
- Must triggers, indexes, caches, or downstream copies run?
- Does `0 rows` mean “no data,” “already deleted,” or “wrong query/insufficient permissions”?

When verified empty, record `NO_MATCH_VERIFIED` with check logic rather than blindly calling `0 rows` a win.

## 11. Architecture for Recording and Reconciling Evidence

Organize workflows across **Privacy Intake**, **Rights Coordinator**, **Task Executors**, **Evidence Store**, and **Response Review**.

~~~mermaid
flowchart LR
    U["User<br/>submits request"] --> IN["Privacy Intake<br/>log / verify"]
    IN --> DEC["Decision & Scope Review"]
    DEC --> CO["Rights Coordinator"]
    CO --> MAP[("Data Map /<br/>Processing Registry")]
    CO --> TASK["Task Dispatch / Outbox"]
    TASK --> A["Account / Learning"]
    TASK --> W["Warehouse / Cache"]
    TASK --> V["Vendor Workflow"]
    A --> E[("Evidence Store<br/>minimal metadata")]
    W --> E
    V --> E
    DEC --> E
    IN --> E
    E --> REC["Reconciliation<br/>scope & outcomes"]
    CO --> REC
    REC --> R["Response Review"]
    R --> U
    R --> E
    E --> RET["Access Control +<br/>Retention Policy"]
~~~

You need not deploy a separate microservice per box. The point is separating **data and responsibilities**:

- Intake cannot read every personal table by default.
- Decision Review never assumes services deleted data.
- Executors never expand purposes or exceptions unilaterally.
- Evidence Store never duplicates user dossiers.
- Response Review never claims completion while mandatory tasks stay open.

### 11.1. Transactional Outbox and Evidence Sources

Transitioning `CREATED` → `QUEUED` can use a transactional outbox so DB writes and task queuing don’t diverge.

Still, outboxes prove only **scheduling/dispatch**. Proving outcomes requires **executor confirmations and live target verification**.

### 11.2. Never Trust Callbacks Blindly

A vendor `completed=true` webhook is an operational signal to validate, not a reason to skip contract, scope, task-ID, or signature/auth checks. High-impact work may require supplemental reconciliation.

## 12. Sample Execution Evidence at a Service

A task receives minimal inputs:

~~~json
{
  "task_id": "TASK-LEARNING-052",
  "privacy_request_id": "PRIV-241",
  "decision_id": "DEC-024",
  "target_service": "learning-service",
  "action": "ERASE_ELIGIBLE_ACTIVITY",
  "subject_ref": "learner-example-24",
  "scope_ref": "SCOPE-011",
  "idempotency_key": "PRIV-241:learning:erase:v1",
  "requested_at": "2026-11-30T03:45:00Z"
}
~~~

Executors must never infer from `ERASE_ELIGIBLE_ACTIVITY` permission to wipe all transaction records. `scope_ref` must bind to reviewed decisions and datasets; services still enforce auth, actions, and processing conditions.

Outcome record:

~~~json
{
  "evidence_id": "EVID-LEARNING-004",
  "task_id": "TASK-LEARNING-052",
  "target_service": "learning-service",
  "action": "ERASE_ELIGIBLE_ACTIVITY",
  "result": "APPLIED",
  "execution_ref": "OP-712",
  "scope_ref": "SCOPE-011",
  "data_categories": [
    "eligible_learning_activity"
  ],
  "schema_version": "rights-execution.v2",
  "committed_at": "2026-11-30T03:46:02Z",
  "policy_version": "RIGHTS-POLICY-2026-11",
  "implementation_evidence_ref": "restricted-audit/OP-712",
  "processor_identity": "learning-service-rights-worker",
  "next_step": "verify_downstream_copies"
}
~~~

**What this proves:** the service committed an action for the defined scope. It **does not prove** caches, analytics, and backups cleared. `next_step` flags further reconciliation.

## 13. Time and Version Consistency in Evidence

### 13.1. Timestamps to Distinguish

| Field | Description |
| --- | --- |
| `received_at` | First receipt via a governed intake channel |
| `classified_at` | Request triaged and workflow chosen |
| `verification_requested_at` | Extra verification requested when genuinely needed |
| `verified_at` | Verification completed |
| `decision_at` | Scope and exception decision approved |
| `task_queued_at` | Task queued |
| `task_started_at` | Executor started |
| `task_committed_at` | Target outcome persisted durably |
| `vendor_acknowledged_at` | Vendor confirmed receipt/execution per message type |
| `reconciled_at` | Full-scope outcomes reconciled |
| `responded_at` | Reply sent via appropriate channel |
| `closed_at` | Case closed under defined workflow and status |

Store timestamps in UTC or timezone-explicit formats like `2026-11-30T03:46:02Z`. Separate **event occurrence time** from **evidence ingestion time** across delayed distributed pipelines.

### 13.2. Never Rely Solely on Client Timestamps

Client devices go offline or carry skewed clocks. Use server time and source validation for critical milestones. For emailed requests, capture both mail-server receipt time and ticket creation time to expose lag.

### 13.3. Never Impose One Universal SLA

Processing deadlines and extensions depend on **right type, applicable law, context, complexity, and concrete conditions**. For example, GDPR Article 12 sets deadlines within its framework, yet a single figure from one jurisdiction must never be forced onto every system in Vietnam.

Where rules permit supplemental requests or extensions, log **valid decision, sent notice, and effective date**—never treat every verification email as halting the statutory clock.

### 13.4. Versioning and Reconstructing Context

Link evidence to:

- Privacy notice or purpose-doc versions relevant to explanations.
- Decision-rule versions governing rights/exceptions.
- Data-map versions or target snapshots active at that time.
- Executor schema and contract versions.
- Active retention/deletion rule versions.

Never use today’s updated policy to retroactively justify a decision made months earlier under older rules.

## 14. Retries, Idempotency, and Concurrent Updates

Tasks can redeliver upon network timeouts or broker faults. Non-idempotent handlers risk re-applying edits over wrong states or spamming duplicate replies.

### 14.1. Preserving “One Business Request” Semantics

- Issue stable `task_id` values per approved unit of work.
- Key `idempotency_key` on request + target + action + scope version.
- Log per-attempt `attempt_id` outcomes without multiplying completed states.
- Use versioning/optimistic locking when two rights requests touch the same data.
- Re-validate conditions before replaying tasks if rules changed.
- Assign owners to `FAILED_RETRYABLE`, `FAILED_PERMANENT`, and DLQs.

### 14.2. Executor Pseudocode

~~~text
function executeRightsTask(task):
    requireServiceAuthentication()
    requireAuthorizedTaskCaller(task)
    requireValidApprovedDecision(task.decisionId)
    requireScopeMatchesTask(task.scopeRef, task.action)

    previous = lookupIdempotentOutcome(task.idempotencyKey)
    if previous exists:
        return previous

    within_transaction:
        selected = resolveEligibleRecords(task.scopeRef)
        outcome = applyActionAccordingToApprovedPolicy(selected, task.action)
        persistOutcome(task.taskId, outcome, serverTimeUTC())
        enqueueTaskResultForCoordinator(task.taskId, outcome)

    return outcome
~~~

This is **pseudocode**, offering no automatic security or legal assurance. Production systems must handle cases where tasks committed locally yet failed to reach the coordinator—never blindly re-run destructive steps without understanding impact.

### 14.3. Conflicting Concurrent Requests

Suppose a learner requests fixing an email and closing their account simultaneously. Determine precedence, valid records, and reply structure cleanly—never let two workflows overwrite each other or act on stale maps.

## 15. Third Parties and Processors: What Confirmation Suffices?

When data was shared with a processor, a user request often triggers an **external workflow**.

### 15.1. Vendor Sync Flow Example

~~~mermaid
sequenceDiagram
    participant P as Privacy Coordinator
    participant O as Outbox / Task Dispatcher
    participant V as Vendor API
    participant C as Vendor Callback / Check
    participant E as Evidence Store
    P->>O: Create task with scope & request ID
    O->>V: Dispatch contractual request
    V-->>O: ACCEPTED + vendor_request_id
    O->>E: Save dispatched/accepted evidence
    V-->>C: Completed or error notice
    C->>C: Authenticate callback, match task & scope
    C->>E: Record APPLIED / EXCEPTION / FAILED
    E-->>P: Outcome for reconciliation
    P->>P: Check remaining targets & open duties
~~~

If a vendor supports only manual email or a web portal, evidence can be official ticket IDs, verified replies, and appropriate check steps. Webhooks aren’t mandatory, yet **never equate silence or HTTP 202 with completed work**.

### 15.2. What to Log per Recipient

- Recipient and processing role.
- Purpose/scope of previously shared data.
- `vendor_request_id` or equivalent reference.
- Proof of dispatch and target acceptance.
- Requested action, deadlines, processing conditions.
- Confirmation of **applied**, **not applicable**, or **exception**, with clear scope.
- Errors, retries, escalations, pending items, and owners.
- Subprocessor or secondary-store handling per contract and law.

Never attach full user profiles to every vendor ticket when governed subject IDs and scoped instructions suffice.

## 16. Evidence Across Multiple Storage Layers

Evidence must match the technical nature of each store.

### 16.1. Active Databases

Verify commits, processed record scope, and retention rules. Never dump sensitive before/after values into public logs just to prove edits. For rectifications, prove the change occurred without mirroring legacy values everywhere.

### 16.2. Caches and Search Indexes

Database edits/deletions can still leave stale cache or search hits. Record invalidation/reindex proof and test live queryability post-effective time where appropriate.

### 16.3. Event Brokers, Retries, and Dead-Letter Queues

Messages may carry personal data or pointers. Log processing stops, TTLs, access limits, and backlog states. Replaying old events must never override active stop-processing decisions.

### 16.4. Warehouses and Derived Data

If source records delete while derived datasets still bind to `learner_id`, evaluate rights and handling of derived rows. Never call a table “anonymous” merely because fields are hashed or columns avoid the word `email`.

### 16.5. Logs, Audits, and Observability

Some logs require retention for separate purposes or assessed duties. Separate unnecessary personal-data logs from **bounded rights-handling evidence**, setting retention per class.

### 16.6. Backups and Restores

Never claim backups wiped instantly if untrue. Document instead:

1. Where backups reside and valid retention policies.
2. How backups are protected and barred from unrelated uses.
3. Upon restore, how systems **reapply active erasure/restriction/withdrawal decisions**.
4. Whether restore drills verify no out-of-scope processing restarts.
5. How practical exceptions and limits were evaluated and explained.

`backup_policy_applied` differs fundamentally from “every byte vanished.”

## 17. Evidence Manifest: A Consolidated View Without Hiding Sources

For auditing, Privacy can assemble an **evidence manifest**: a summary referencing protected evidence without copying raw personal data.

~~~yaml
evidence_manifest:
  request_id: PRIV-EXAMPLE-241
  subject_ref: learner-example-24
  request_type: erasure
  received_at: "2026-11-30T03:15:00Z"

  verification:
    result: verified
    evidence_ref: RESTRICTED-VERIFY-01

  decision:
    decision_id: DEC-EXAMPLE-024
    result: partially_approved
    decision_evidence_ref: RESTRICTED-DEC-01

  execution:
    - task_id: TASK-ACCOUNT-01
      target: account_service
      action: ERASE_APPROVED_FIELDS
      status: VERIFIED
      evidence_ref: RESTRICTED-EVID-01
    - task_id: TASK-LEARNING-02
      target: learning_service
      action: ERASE_ELIGIBLE_ACTIVITY
      status: VERIFIED
      evidence_ref: RESTRICTED-EVID-02
    - task_id: TASK-ANALYTICS-03
      target: analytics_warehouse
      action: ASSESS_AND_ERASE_LINKABLE_DERIVED_DATA
      status: IN_PROGRESS
      evidence_ref: RESTRICTED-EVID-03
    - task_id: TASK-VENDOR-04
      target: external_processor
      action: REQUEST_APPLICABLE_ACTION
      status: AWAITING_VENDOR_CONFIRMATION
      evidence_ref: RESTRICTED-EVID-04

  reconciliation:
    status: INCOMPLETE
    unresolved_tasks:
      - TASK-ANALYTICS-03
      - TASK-VENDOR-04

  response:
    status: PENDING_FINAL_REVIEW
    response_ref: null

  retention:
    policy_ref: APPROVED_RIGHTS_RECORD_POLICY_REQUIRED
    owner: privacy_operations
~~~

**Manifest conclusion:** cannot claim “fully completed.” Pending tasks may trigger updates or responses within applicable deadlines without falsely flipping them to `VERIFIED` just to close tickets.

### 17.1. Why Use References Instead of Attaching Every Artifact?

- Reduces duplicating personal dossiers across tables.
- Enables distinct read permissions for identity checks, decisions, tech logs, and replies.
- Supports per-data-type retention schedules.
- Keeps sensitive files out of webhooks and dashboards.
- Lets authorized auditors inspect details without exposing them to every support agent.

**References must stay valid**: an `evidence_ref` pointing to a file already purged by retention cannot stand as inspectable proof unless the record captures an appropriate attestation upfront.

## 18. Integrity, Authenticity, and Completeness of Evidence

Saving an event does not make it trustworthy. Check at least these properties:

### 18.1. Trusted Recording Sources

- Was the evidence written by an authenticated backend/server or executor?
- Could a client forge or misstate the event?
- Was the caller authorized for that exact task?
- Are vendor webhooks authenticated and bound to the exact `vendor_request_id`?
- Who holds write, delete, or approval permissions on records?

### 18.2. Integrity and Tamper Detection

Use narrow write rights, separation of duties, change audits, digital signatures or hashes for artifacts, and controlled storage where warranted.

Yet keep in mind:

- A hash **never proves the initial content was truthful**.
- A signature **never proves execution succeeded** if the signed record says only `REQUEST_ACCEPTED`.
- “Append-only” never mandates keeping personal data forever; enforce retention and expiry rules.
- If corrections update evidence, log **who changed, why, and which version** without obscuring critical trails.

### 18.3. Scope Completeness

Reconciling a manifest against known systems is essential, yet you also need ways to catch **unlisted systems**: new consumers, CSV exports, test boxes, new vendors, or payload-dumping logs.

Good evidence is **accurate within the inspected scope and controls**, never a blanket claim that zero data exists anywhere else.

## 19. Privacy by Design for the Evidence Store

Rights-handling records are themselves **personal data**. They reveal what users asked, which preferences they revoked, and disputes or sensitive-data contexts.

### 19.1. Layered Information Separation

| Layer | Data | Access Controls to Consider |
| --- | --- | --- |
| **Ops dashboard** | Request ID, right type, status, owner, deadlines | Assigned coordinators; hide raw personal text |
| **Subject info** | Account refs, contact channel, representative capacity | Privacy/Identity staff verifying and replying |
| **Decision record** | Scope analysis, exceptions, appropriate rationale | Decision makers and relevant legal/privacy teams |
| **Service evidence** | Task ID, op ID, outcomes, schemas, metadata | Executors, auditors, needed reconcilers |
| **Sensitive verification docs** | Files/IDs only when truly required | Isolated store, tightest permissions, brief retention |
| **Response contents** | Approved findings and send history | Assigned handlers and verified release channels |

### 19.2. Exclude from General Audit Logs

- Passwords, tokens, OTP codes, secrets.
- Identity document scans, health info, unneeded private request text.
- Full copies of study history, payments, or personal emails.
- Third-party data accidentally caught in exports.
- Download URLs holding file tokens or non-expiring profile links.
- Model scores or sensitive notes unneeded to verify tasks.

Never log full request bodies into APM just to debug rights APIs. Use allowlisted log schemas, sensitive-field scrubbing, and tight permissions.

### 19.3. Evidence Retention Schedules

Keep evidence long enough for accountability under defined duties and purposes; periods vary by request type, disputes, statutory obligations, or rules. Never impose one global period everywhere or **retain forever because “audits never delete.”**

Verification files often purge sooner than summary conclusions; conclusions can keep minimal metadata without ID scans. Apply retention across DBs, object storage, helpdesks, logs, and backups.

## 20. Evidence When Replying to Requesters

A good response is **accurate in scope and calibrated in certainty**.

### 20.1. Elements to Consider Including

- When and via which channel the request arrived.
- Which rights were evaluated and within what scope.
- Executed results: access, edits, erasure, restriction, purpose stop, or info provided.
- Unfulfilled portions and grounded reasons/exceptions safely stated.
- Pending tasks requiring follow-up or resolution under obligations.
- How to reply, request clarification, or lodge complaints under law.
- Secure channel to access results, especially exported data files.

### 20.2. Three Ways to Reply

**Inadequate:** “We have deleted all your data.”

Flaw: if only the primary DB cleared, this misstates warehouses, vendors, and retained exceptions.

**Scope-accurate for partial completion:**

> “We have completed processing eligible data within the approved scope across our account and learning-progress systems. Outcome verification at our analytics warehouse and relevant vendor continues per our workflow. We will update you on remaining items within applicable timelines.”

**When fully verified within scope:**

> “We have completed all tasks within your approved request scope and reconciled results across relevant systems per our workflow. Any records retained under applicable grounds or obligations, if present, are explained separately in the outcome summary.”

These are phrasing examples, not ready-made legal replies. Live text must match verified decisions, outcomes, and exceptions.

### 20.3. Proof of Sending Differs from Proof of Reading

`email_sent_at` proves attempted or accepted dispatch per service semantics. `provider_accepted` never proves the recipient read it. For personal files, authenticated portal downloads with expiring links record delivery within needed bounds.

## 21. Testing Evidence Workflows

Never test only “click Complete → ticket turns green.” Test both success and failure paths:

| Scenario | Required Check |
| --- | --- |
| User submits request while ticketing fails | Never return receipt confirmation without persisted record; recovery catches drops. |
| Public inquiry needing no verification | No unnecessary ID upload demanded. |
| Personal data export request | Standing verified, scoped cleanly, delivered via safe channel. |
| Partial erasure decision | Scope, exceptions, reasons, owner logged; tasks never over-delete. |
| Executor returns `ACCEPTED` | Coordinator never flips it to `VERIFIED`. |
| Duplicate events from retries | Tasks execute idempotently; no fake/out-of-order outcomes. |
| Consumer gets task yet fails to commit | Never reports done; retries/escalates with error proof. |
| Warehouse lags behind Account DB | Manifest and replies show distinct per-target states. |
| Vendor returns HTTP 202 and sends no callback | Task remains pending with reconciliation and owner tracking. |
| Search index still holds data post-DB delete | Drift caught and follow-up task triggered. |
| Old backup restored | Deleted/restricted data not reused against active status. |
| Consent withdrawal | Proof shows purpose halted, without claiming full record wipe. |
| Two concurrent requests from same user | Scopes/results don’t overwrite; clear ordering/linkage kept. |
| Export contains another person’s data | Caught by filtering/auth checks; withheld and escalated as incident. |
| Unauthorized access to audit records | Blocked, security event logged, exposure assessed. |
| Evidence past retention deadline | Purged/restricted per policy; no infinite hoarding. |

### 21.1. Consistency Invariants Between Evidence and Status

Enforce invariants such as:

~~~text
if request.status == COMPLETED:
    assert all mandatory tasks are VERIFIED or have approved exceptions
    assert reconciliation.status == PASSED
    assert final response content matches verified outcomes

if task.status == VERIFIED:
    assert evidence_ref exists
    assert evidence refers to same task, action, scope and target
    assert verification method/result is recorded

if vendor.status == ACCEPTED:
    assert vendor is not silently treated as APPLIED

if request.status == CLOSED_WITH_OPEN_DEPENDENCY:
    assert owner, next_action and notification obligation are recorded
~~~

These are governance pseudocode checks; adapt states to your actual workflow. Never use `CLOSED_WITH_OPEN_DEPENDENCY` to dodge deadlines or individual rights—unfulfilled duties still require active tracking and action.

## 22. Metrics for Evaluating Evidence Systems

Useful metrics:

| Metric | Target | Warning |
| --- | --- | --- |
| % requests with trusted `received_at` & `request_id` | Prevent dropped intake | Don’t count UI tickets alone. |
| % decisions with scope, grounds, & owner | Avoid unaccountable rulings | Populated fields alone don’t prove legality. |
| % tasks with semantically accurate proof | Prevent fake `DONE` | Verify refs point to real targets & tasks. |
| Count of `AWAITING_VENDOR_CONFIRMATION` | Track external dependencies | Never merge with finished tasks. |
| Overdue requests under applicable rules | Spot delayed obligations | Rules vary by right & law; no single threshold. |
| Requests closed with mandatory tasks open | Catch reconciliation defects | Fix root causes in workflows. |
| Restore drills preserving rights state | Prevent disallowed resurrection | Test against proper synthetic fixtures. |
| Evidence/sensitive files past retention | Bound exposure surface | Never hoard forever citing “audit.” |
| Replies requiring later correction | Assess user info accuracy | Never punish staff for honest bug reports. |

Dashboards should aggregate by status, right type, service, and deadlines—limiting exposure of individual names, emails, or request texts to roles lacking need.

## 23. When Does an Evidence System Need a PIA/DPIA?

Collecting metadata, ID images, exports, identifiers, or multiple copies “as proof” can heighten privacy risk. Consider an impact assessment when:

- Deploying a centralized ticketing/evidence hub holding sensitive multi-service data.
- Linking identity, access logs, devices, and rights histories to profile behavior.
- Using AI to triage requests, summarize files, or assist decisions with sensitive inputs.
- Sending verification docs, user files, or evidence to new vendors or regions.
- Operating immutable logs lacking valid retention termination controls.
- Reusing rights records to evaluate users/staff for secondary purposes.
- Handling requests involving children or specially protected groups.
- Granting broad organization-wide access to individual disputes and complaints.

### Illustrative Risk Table

| Risk | Consequence | Safeguard to Consider |
| --- | --- | --- |
| Storing ID scans in all tickets | Sensitive exposure & rights barriers | Risk-based verification; keep outcome instead of scans where fit. |
| Ticket `DONE` on vendor `ACCEPTED` | False replies; unhalted processing | Strict status semantics; await execution confirmation. |
| Central DB stores all request bodies | High-value target broadly accessible | Minimal metadata, isolated store, strict access & retention. |
| Decision records unversioned | Cannot prove which rules applied then | Bind policy, scope, and trusted timestamps. |
| Primary DB deleted; index untouched | Data stays searchable | Data maps, per-target tasks, live checks. |
| Backup restore resurrects data | Undoes erasure/restriction | Post-restore rights replay/reconciliation, testing. |
| Unauthenticated vendor callbacks | Spoofers can mark tasks done | Authenticate origin, match IDs, protect integrity. |

**PIA/DPIA** evaluates necessity, proportionality, and impact; legal compulsion depends on governing law and concrete processing. Evidence archives **never substitute** for establishing valid rights, legal bases, and statutory compliance.

## 24. End-to-End Scenario: Study Data Rectification and Erasure

**Fictional context:** `LearningHub` runs Account Service, Learning Service, Recommendation Service, Analytics Warehouse, Notification Service, an email vendor, and backups. Learner N sends two requests in one week:

- **REQ-1:** fix a course completion status wrongly marked incomplete.
- **REQ-2:** erase personalized recommendation profiles and stop using progress for that purpose within applicable rights scope.

### 24.1. Flawed Design

- Support logs “Received and processed” immediately upon creating the ticket.
- An engineer sets `completed=true` in Learning DB, leaving certificate caches stale.
- Recommendation Service stops ingesting new events yet keeps serving the cached legacy profile.
- Analytics Warehouse holds derived data still linked to N, scope undetermined.
- Email vendor only gets a stop-notification request with zero confirmation.
- Nothing links REQ-1 or REQ-2 to commits, permission updates, and replies.

### 24.2. Evidence-Backed Design

**Step 1 — Separate two decisions:** Issue distinct `decision_id` records for fixing completion and stopping/erasing recommendation profiles. Classify REQ-2 accurately: consent withdrawal, erasure, or other rights may interact without being identical.

**Step 2 — Verification & scope:** Use only verified account references. Check progress sources, derived schemas, and retention policies. Keep grades and emails out of broad audit events.

**Step 3 — Tasks for REQ-1:** Learning Service updates approved scope and returns `COMMITTED`; enqueue cache invalidation or certificate regeneration tasks for sync.

**Step 4 — Tasks for REQ-2:** Update active purpose preference/restriction, block Recommendation Service ingestion/serving, process eligible N-linked profiles, review Analytics and vendor scope.

**Step 5 — Reconciliation:** Never equate “task created” with “done.” For the vendor, separate `ACCEPTED` from `APPLIED`; for backups, document restore and usage policies rather than claiming instant wipe of snapshots.

**Step 6 — Response:** Learner receives clear explanations of corrected completion, erased/restricted data, items pending confirmation, and validly retained exceptions.

### 24.3. Illustrative Coordination Table

| Task | Request | Target | Status at Check Time |
| --- | --- | --- | --- |
| `T1` | REQ-1 | Learning DB | `VERIFIED` — source fixed |
| `T2` | REQ-1 | Certificate Cache | `IN_PROGRESS` — cannot claim all UIs updated yet |
| `T3` | REQ-2 | Preference Service | `VERIFIED` — purpose stop saved |
| `T4` | REQ-2 | Recommendation Store | `VERIFIED` — eligible data processed |
| `T5` | REQ-2 | Analytics Warehouse | `REVIEW_REQUIRED` — scope derived data |
| `T6` | REQ-2 | Email Vendor | `AWAITING_VENDOR_CONFIRMATION` |
| `T7` | REQ-2 | Backup | `CONTROLLED_BY_APPROVED_POLICY` — restore rule verified |

From this table:

- REQ-1 **cannot** yet claim every UI shows the corrected grade while `T2` stays open.
- REQ-2 shows partial results while `T5/T6` lack proof for full-scope completion.
- Replies truthfully report achieved items, pending checks, and schedules under duties—never fabricating green dashboards.

### 24.4. Practice Questions

1. Why does `T1=VERIFIED` not prove `T2` finished?
2. When does a vendor’s `HTTP 202 Accepted` suffice, and when does it not?
3. Which fields belong in service-level delete/edit evidence?
4. Why avoid forwarding full tickets with ID scans to every executor?
5. For derived analytics outputs, what must be checked regarding re-linkability to N?
6. When someone withdraws consent, how do you separate halting new processing from erasing historical data?
7. If restoring an old backup post-erasure, what evidence proves rights remain enforced?
8. What defines an honest response while tasks remain unverified?
9. When applicable law sets a deadline for this right, which timestamps must the file track?
10. When can generating extra evidence create higher privacy risk than evidential value?

### Suggested Answers

- Each task has its own **target, action, outcome, and proof source**.
- Vendor responses must be read via **API/contract semantics**; “received” is not “processed.”
- Evidence needs scope, commit outcome, task ID, timestamp, policy, and evidence ref—not raw personal values.
- Derived outputs remain personal data if linkable to N.
- Withdrawal and erasure are related yet distinct obligations.
- Restores must reconcile active rights decisions dated after the snapshot.
- Honest replies state **what was done and what remains unconfirmed**, hiding nothing.

## 25. Implementation Checklist for Recording Handling Evidence

### Intake & Assessment

- [ ] Official channels exist for submitting rights requests.
- [ ] Every request has an ID, trusted intake timestamp, channel, and type.
- [ ] Standing verification is risk-proportionate without excessive document collection.
- [ ] Scope, grounds, exceptions, owner, and decision are recorded.
- [ ] Deadlines and reply conditions reflect the right and governing law.

### Execution & Reconciliation

- [ ] Data map spans services, derived data, caches, logs, backups, and processors.
- [ ] Each target holds `task_id`, action, owner, scope, and clear status.
- [ ] Statuses separate `QUEUED`, `ACCEPTED`, `APPLIED`, `VERIFIED`, and errors.
- [ ] Cases never close complete while mandatory tasks wait without valid resolution.
- [ ] Idempotency, retries, dedupe, and ordering controls implemented.
- [ ] Vendor proof matches exact request and reflects true execution depth.
- [ ] Backup/restore rules block resurrecting data or stopped processing.

### Evidence & Data Protection

- [ ] Evidence records hold minimal metadata, avoiding raw personal payloads.
- [ ] Valid `evidence_ref` pointers link to protected, inspectable records.
- [ ] Access separated across intake, decision, executor, audit, and response roles.
- [ ] Integrity, write controls, and edit trails enforced as needed.
- [ ] Retention and deletion/anonymization govern tickets, verification files, logs, audits, copies.
- [ ] Rights-request data never repurposed for marketing or new analytics without valid conditions.

### Response & Improvement

- [ ] Replies accurately reflect verified scope, open items, and applied exceptions.
- [ ] Delivery channels protect exact recipients and exclude third-party data.
- [ ] Unconfirmed targets hold owners, tracking plans, and escalation paths.
- [ ] Tests cover failures, retries, vendors, caches, and restores.
- [ ] Metrics track premature closures, missing evidence, slow tasks, overdue retention.
- [ ] PIA/DPIA evaluated where evidence systems introduce high risk or statutory triggers.

## Directional References

- **GDPR — Regulation (EU) 2016/679:** [Official Text](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), notably provisions on transparency, data subject rights, accountability, and demonstrating compliance where applicable.
- **European Data Protection Board (EDPB):** [Guidelines on Right of Access under GDPR](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-012022-data-subject-rights-right-access_en) for interpreting and fulfilling one specific right within GDPR scope.
- **Vietnam:** Personal Data Protection Law No. **91/2025/QH15**, together with implementing decrees and active legislation at processing time. Cross-check concrete right conditions, duties, and exceptions under actual applicable scope.

Sources serve as educational orientation only. No single **deadline, evidence schema, or backup-deletion mechanism** fits all rights, services, and jurisdictions universally.

## Key Takeaways

**Recording request-handling evidence means building a verifiable accountability chain from intake to live outcomes.** Link **request → verification → scope/decision → per-target tasks → outcomes/exceptions → reconciliation → response**, backed by trustworthy IDs and timestamps. Distinguish **received, dispatched, target accepted, committed, and verified**—never substituting ticket statuses for execution proof. Privacy by Design demands evidence that is **proportionate, access-controlled, tamper-evident, retention-bounded, and strictly purpose-bound**, enabling organizations both to uphold individual rights and to give a truthful account of their actions.
