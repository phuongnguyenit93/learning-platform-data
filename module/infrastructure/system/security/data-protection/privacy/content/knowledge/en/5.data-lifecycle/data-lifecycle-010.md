# Tracking Data State Changes

**Chapter:** Data Lifecycle  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from defining purpose, minimizing collection, and transparent notice to exercising subject rights, managing sharing, retention, data deletion, and privacy impact assessments.

A learner requests data deletion after closing an account. The app displays "Deleted," yet progress records stay in the analytics warehouse, a support tool keeps attachments, and the email provider has not received a stop-processing command. **A status displayed on one screen is insufficient to conclude all data reached the corresponding state.**

Tracking data state changes means identifying **current state**, recording the **event and reason causing state change**, verifying **who or which system is authorized to make changes**, and retaining **evidence that copies were processed within requested scope**. This is an essential part of Privacy by Design: every piece of personal data must have a processing purpose, access controls, retention limits, and a clear path to modification, restriction, deletion, or anonymization when appropriate.

> **Legal boundary:** This lesson provides a reference technical and governance model. Specific rights, restriction conditions, deletion exceptions, retention obligations, response deadlines, and execution proof requirements must be checked against actual laws, contracts, and policies. Never treat a status label in software as proof that all legal obligations are met.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data state**, **change event**, **processing operation**, and **completion evidence**.
2. Design an appropriate state model for personal data with transition conditions and checkpoints.
3. Record change history via metadata, audit logs, and activity correlation IDs without excessively duplicating personal data.
4. Track states across **individual processing purposes, systems, and copies**, including analytics stores, caches, backups, and partners.
5. Apply the model to data subject requests, consent changes, retention policies, data deletion, and privacy risk assessments.

## 2. State Is Not Synonymous with Event

Systems must answer four separate questions:

| Concept | Question Answered | Example |
|---|---|---|
| **State** | What governance or processing condition is the data currently in? | `ACTIVE`, `RESTRICTED`, `ARCHIVED`, `PENDING_DELETION`. |
| **Event** | What happened requiring us to evaluate or change state? | User withdrew marketing consent; retention expired; admin locked account. |
| **Operation** | What task must the system or human execute? | Stop sending emails, revoke access, delete records, recall exported copies. |
| **Evidence** | What basis proves the change was verified and completed within defined scope? | Request ID, policy version, job result, vendor confirmation, audit log. |

For example, when a user clicks "Delete account," the system emits the **event** `ACCOUNT_DELETION_REQUESTED`. That is not yet proof records were deleted. After verifying and assessing the request, records in valid scope may move to **state** `PENDING_DELETION`; workers execute the deletion **operation**; state `DELETED` is recorded only upon appropriate **confirmation** for the exact dataset and system.

One state change can result from multiple events; one event can also trigger different changes across different data types. Never equate "request exists" with "executed," or "account locked" with "data deleted."

### Point-in-Time State

A record may be `ACTIVE` at 08:00, `RESTRICTED` at 09:00, and `ARCHIVED` at 11:00. To investigate a data-usage action at 09:30, knowing only the current state is insufficient: one must trace the **effective state at the time of the action**, along with the event, policy, and access permissions then in force.

Therefore, store both **current state** for fast system enforcement and **state transition history** reliable enough for auditing, handling requests, and investigating incidents.

## 3. Identifying the Right Object to Track

The question "has this data been deleted?" is only meaningful when defining **which data, whose it is, what purpose it serves, and in which system**.

| Tracking Unit | Example | Risk If Tracking Only at That Level |
|---|---|---|
| **Data subject** | Learner with ID `learner_84`. | One person can have multiple relationships and purposes; deleting all may violate scope. |
| **Account or identifier** | B2C account and B2B account of the same learner. | Locking one account leaves data in other accounts/contexts untouched. |
| **Data category** | Email, learning scores, access logs, invoices. | Each type has its own grounds and retention limit; one global state cannot fit all. |
| **Processing activity/purpose** | Using email to log in; using email for marketing. | Withdrawing marketing consent creates no basis to delete data for another valid active activity. |
| **Record or record set** | Course PRIV-101 results for one learner. | Primary copy may be deleted while BI or external service copies persist. |
| **Copy per system** | Transactional DB, cache, data lake, exports, backups, providers. | "Deleted" state in the primary system does not prove state in copies. |

**Practical design:** use a stable reference ID for the governed object, bound to context and processing activity; track related copies or retention points using a data catalog and flow diagram. Random reference IDs can still be personal data if linkable back to subjects; protect metadata too.

One does not need a separate state record for every byte of data. The right level is where systems can **define scope, apply rules, and confirm state transitions**: by dataset, partition, record, subject, purpose, or copy, depending on architecture.

## 4. Reference State Model for Personal Data

There is no single standard state set for every product. The model below teaches design principles; implementations must select names, conditions, and granularity suited to business needs.

| State | Operational Meaning | Typical Conditions and Controls |
|---|---|---|
| **`REGISTERED`** — recorded | System ingested a record or registered a dataset; usage conditions require verification. | Define purpose, source, data type, basis, and access permissions before expanding processing. |
| **`ACTIVE`** — in use | Data is processed for one or more defined purposes within permitted scope. | Control access, limit purpose, monitor, maintain accuracy and retention schedule. |
| **`RESTRICTED`** — processing restricted | Certain processing actions must pause or narrow due to requests, accuracy disputes, compliance reviews, or other conditions. | Policies must state which actions remain allowed; restriction does not always ban storage. |
| **`ARCHIVED`** — low-activity storage | Data is no longer used in daily workflows yet has valid reasons to be kept per policy. | Separate access permissions, restrict queries/analytics, define duration and end trigger. |
| **`PENDING_DELETION`** — awaiting deletion | Data is identified within deletion scope and deletion steps are being orchestrated. | Stop uses outside necessary actions, block spawning new copies, monitor jobs and exceptions. |
| **`DELETED`** — deleted within confirmed scope | Deletion/destruction actions confirmed for the specified record or copy. | Retain minimal evidence; do not claim all systems deleted if places remain pending. |
| **`ANONYMIZED`** — anonymized per appropriate review | Data transformed so individuals cannot be re-identified by reasonably usable means in the applicable context. | Assess linkability/re-identification risk; dropping names or pseudonymizing alone is insufficient. |

### State Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> REGISTERED: Data intake
    REGISTERED --> ACTIVE: Processing conditions met
    REGISTERED --> PENDING_DELETION: No valid retention reason
    ACTIVE --> RESTRICTED: Request or restriction condition arises
    RESTRICTED --> ACTIVE: Permitted to resume per review outcome
    ACTIVE --> ARCHIVED: Daily operational need ends
    RESTRICTED --> ARCHIVED: Retained strictly within appropriate scope
    ARCHIVED --> ACTIVE: Valid reuse basis reviewed
    ACTIVE --> PENDING_DELETION: Retention due or valid request
    RESTRICTED --> PENDING_DELETION: Eligible for deletion
    ARCHIVED --> PENDING_DELETION: Valid retention period expires
    PENDING_DELETION --> DELETED: Deleted and confirmed in scope
    PENDING_DELETION --> ANONYMIZED: Anonymized and confirmed appropriately
    DELETED --> [*]
    ANONYMIZED --> [*]
~~~

**Note:** arrows represent design options, not unrestricted transition rights. For example, `ARCHIVED → ACTIVE` must check purpose, basis, and scope; `RESTRICTED → ACTIVE` must confirm the restriction reason no longer applies. When a deletion request exists alongside remaining retention duties or disputes requiring review, never flip to `DELETED` merely to finish a UI flow.

### Orthogonal States Requiring Separate Management

A single state machine is usually **insufficient** to capture full reality. Independent attributes may be needed:

- **Per-purpose consent status:** `GRANTED`, `WITHDRAWN`, `NOT_APPLICABLE`… Never treat marketing consent status as the overall state of the whole profile.
- **Individual request status:** `RECEIVED`, `VERIFYING`, `UNDER_REVIEW`, `IN_PROGRESS`, `COMPLETED`, `PARTIALLY_COMPLETED`, `CLOSED_WITH_REASON`… These are **workflow** states, not data states.
- **Valid retention exception flags (legal hold / retention exception):** condition restricting deletion on a specific record set for an appropriate period; requires permissions to set, review, and lift.
- **Technical status of sync/delete jobs:** `QUEUED`, `RUNNING`, `FAILED_RETRYABLE`, `VERIFIED`. Job success does not automatically prove every copy finished.

These items link together, yet should not be crammed into one `status` column with dozens of hard-to-interpret values.

## 5. When Must State Change?

Events commonly triggering review and state transitions:

| Trigger Event | Scope to Define | Potential Transition | Who Needs to Coordinate? |
|---|---|---|---|
| **Account creation** | Registration info, service purpose, notices. | `REGISTERED → ACTIVE` if conditions met. | Product, Identity, Privacy as needed. |
| **Withdraw marketing consent** | Marketing data, mailing lists, email provider. | Halt marketing processing; change state of this purpose without auto-deleting service info. | Marketing, CRM, email vendor, Privacy. |
| **Rectification request** | Source record and active copies. | Record corrected version and change history; may temporarily restrict processing if appropriate. | Data Owner, Support, syncing systems. |
| **Restriction request** | Activities and fields touched by the right/condition. | `ACTIVE → RESTRICTED` for exact scope once confirmed. | Privacy, business, engineering. |
| **Deletion request** | Requester, datasets, retention duties, and recipients. | Assess, then `PENDING_DELETION → DELETED` per location when valid. | Privacy, Data Owner, Backend/SRE, partners. |
| **Retention expiration** | Data group, clock trigger, exceptions. | `ACTIVE/ARCHIVED → PENDING_DELETION` when no valid retention reason remains. | Data Owner, Legal/Privacy, engineering. |
| **Contract termination** | Transaction records, accounts, provider copies. | Disable access, archive under control, or delete per data category. | Account Owner, Legal, Security, involved parties. |
| **Out-of-purpose processing detected** | Affected data and flows. | Temporarily restrict processing, isolate data, assess incident; do not erase evidence recklessly. | Security, Privacy, Incident Response, business. |
| **Valid hold starts/ends** | Record scope and retention reason. | Block or allow resuming deletion workflow after reviewing conditions. | Legal/Privacy, Records Management, Data Owner. |

**Rule:** emitted events are **inputs for evaluation**, not always immediate transition commands. A deletion request may need requester verification and exception checks; a consent withdrawal may affect one specific purpose without deleting mandatorily retained records.

## 6. Logging Changes: What Must Be Stored?

To investigate and prove a state transition, at minimum answer: **which object, from which state to which state, when, why, by whom or which component, under which rule, and with what outcome?**

| Attribute | Meaning | Data Protection Note |
|---|---|---|
| `event_id` | Unique event ID for deduplication. | Avoid using direct identifiers as IDs if unneeded. |
| `object_ref`, `scope` | Object and scope: record/dataset, context, system, purpose. | Pseudonymous keys can still be personal data; restrict access. |
| `from_state`, `to_state` | Previous state and next state. | Must match established state transition rules. |
| `reason_code` | Standardized reason: retention expired, valid request, error fix, purpose change… | Enables search without dumping full private contents. |
| `policy_ref`, `policy_version` | Policy and version grounding the decision. | Must trace the rule in effect at change time. |
| `actor` / `service_ref` | Person or service executing, plus approver if needed. | Authorize and limit log retention; avoid exposing operational identities. |
| `recorded_at`, `effective_at` | Recording timestamp and effective timestamp, typically UTC. | Both timestamps may differ; avoid silently rewriting history. |
| `correlation_id` | Links multiple events of one request/workflow. | Do not put sensitive request contents directly into IDs. |
| `result`, `evidence_ref` | Success, failure, pending; reference to manifest/job/confirmation. | Logs suffice as proof without holding copies of all deleted data. |

Example of a **state transition event** logged after checking conditions:

~~~json
{
  "event_id": "evt_a21f0",
  "object_ref": "learning_progress_ref_84",
  "purpose": "assigned_training",
  "system": "learning_service",
  "from_state": "ARCHIVED",
  "to_state": "PENDING_DELETION",
  "reason_code": "RETENTION_PERIOD_EXPIRED",
  "policy_ref": "TRAINING_RETENTION",
  "policy_version": "v3",
  "actor_type": "service",
  "actor_ref": "retention_scheduler",
  "correlation_id": "workflow_2ab9",
  "recorded_at": "2026-11-30T02:00:00Z",
  "effective_at": "2026-11-30T02:00:00Z",
  "result": "APPLIED",
  "evidence_ref": "decision_9c8e"
}
~~~

Values above illustrate structure only. Never use `object_ref` to deduce identity without controls. When deleting personal data, keeping **minimal processing trails** on valid grounds may be needed to avoid accidental deletion or improper reactivation; keeping trails still requires appropriate purpose, security, and retention limits.

### Immutable Logs and Error Corrections

State transition logs must resist unauthorized tampering. A common approach is **appending new events** rather than overwriting old rows; supplement with authorization, access logging, integrity checks, and log lifecycle management. If an old event has wrong info, log a corrective/rectification event with linkage markers; never silently erase history while keeping it remains valid.

Yet "immutable" does not mean **store forever**. Logs can still contain personal data and must be governed by purpose, retention limits, subject rights, and real obligations.

## 7. Transition Conditions and Execution Permissions

Not every service with write permissions to a data table should freely alter governance states. Define **transition rules** specifying source state, target state, valid reasons, execution authority, preconditions, and required evidence.

| State Transition | Conditions to Verify | Typical Control |
|---|---|---|
| `REGISTERED → ACTIVE` | Valid purpose, basis, and processing conditions exist. | Business/policy confirmation, least privilege grants. |
| `ACTIVE → RESTRICTED` | Event or decision restricts processing within defined scope. | Block disallowed tasks, propagate to consumers. |
| `RESTRICTED → ACTIVE` | Restriction reason resolved; resuming has valid basis. | Record approval or review outcome and policy version. |
| `ACTIVE → ARCHIVED` | Daily operational purpose ended yet valid storage reason remains. | Separate system/access permissions, update retention duration. |
| `ARCHIVED → ACTIVE` | Reuse purpose evaluated; grounds and notices met when needed. | Do not auto-reopen merely because a system wants historical queries. |
| `ACTIVE/ARCHIVED → PENDING_DELETION` | Data due or in valid deletion request; check retention exceptions. | Lock spawning new copies, create tracked jobs with clear permissions. |
| `PENDING_DELETION → DELETED` | Executed and verified deletion for **exact scope and system**. | Confirm results, failures, pending copies; do not mark overall completion prematurely. |
| `PENDING_DELETION → ANONYMIZED` | Suitable anonymization method; re-identification risk and conditions assessed. | Test reasonable unlinkability; delete or protect auxiliary data per design. |

### Pseudocode Rule Example

~~~text
function transition(objectRef, expectedVersion, targetState, reason, actor):
    current = loadState(objectRef)
    assert current.version == expectedVersion
    assert actor.isAuthorized(current.scope, targetState)
    assert transitionAllowed(current.state, targetState)
    assert reasonIsValid(current.scope, reason)

    decision = evaluatePolicy(
        purpose = current.purpose,
        retention = current.retentionRule,
        restrictions = current.restrictions,
        holds = current.applicableHolds,
        targetState = targetState
    )
    assert decision.allowsTransition

    atomic:
        saveState(objectRef, targetState, version = current.version + 1)
        appendAuditEvent(objectRef, current.state, targetState, reason, actor, decision)
        enqueueOutboxEvent(objectRef, targetState, current.version + 1)

    return transitionResultWithScopeAndEvidence()
~~~

This pseudocode illustrates **control concepts**, not ready-to-run functions. Notable requirements:

- **Authentication and authorization:** only assigned roles or services execute sensitive transitions.
- **Guard checks:** prevent invalid flow jumps or bypassing exception review steps.
- **Data versioning / optimistic concurrency:** prevent two processes from overwriting each other's states.
- **Atomic changes or equivalent guarantees:** new state and audit info must not diverge due to mid-step crashes.
- **Outbox / reliable event emission:** changed states must reach relevant systems despite network failures.
- **Idempotency:** receiving the same command twice must not delete extra out-of-scope data or corrupt state.

For practically irreversible transitions like deletion, verify and record scope before execution. Restoring from backups post-deletion must never silently recreate data in the `ACTIVE` state.

## 8. Tracking Multiple Copies and Systems

A learning record can exist in the transactional database, analytics store, caches, exported files, and backups. Systems do not transition state simultaneously, especially across partner integrations or queues.

**A useful two-layer model:**

1. **Desired state** for an object or processing activity, e.g., `PENDING_DELETION`.
2. **Observed state** at each system/copy, e.g., `DELETED`, `WAITING_FOR_VENDOR`, `FAILED_RETRYABLE`.

Only when components **within scope** produce passing evidence can the overall workflow conclude complete within that scope.

~~~mermaid
flowchart TD
    A["Request or policy changes state"] --> B["Lifecycle orchestrator: desired state"]
    B --> C["Transactional DB"]
    B --> D["Analytics warehouse"]
    B --> E["Cache / search index"]
    B --> F["Processing partners"]
    B --> G["Backup handling policy"]
    C --> H["Outcomes / evidence per location"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"Sufficient evidence for request scope?"}
    I -->|"Yes"| J["Confirm completion within scope"]
    I -->|"Not yet"| K["Keep in-progress state, resolve failures and exceptions"]
    K --> B
~~~

### Per-Copy State Matrix

| Data Holder | What to Track | Meaningful Verification |
|---|---|---|
| **Primary database** | Do records and foreign-key links remain; soft or hard deleted? | Operation outcome, proper verification queries, version and scope logged. |
| **Analytics / data lake** | Person-linked copies, derived tables, training data, or stats? | Key/subject jobs, derived data needing updates, affected partitions checked. |
| **Cache / search index** | Do stale values continue being served or searched? | Clear/expire caches, sync indexes; verify restricted/deleted data is not returned. |
| **Export files / reports** | Downloaded files, ticket attachments, internal or partner shares? | Inventory locations, recipients, and handling measures per capability/conditions. |
| **Providers** | Did the provider receive and execute instructions within contract scope? | Request status, execution confirmation, verification results, and completion time. |
| **Backups** | Backups have separate retention; is deleted data at risk of restoration? | Expiration rules, non-recovery use limits, and post-restore re-application workflows. |

**Do not promise "deleted everywhere" without evidence.** Explain exact scope and pending statuses accurately per applicable policies and rules. A provider confirming deletion is worthwhile evidence; extra verification depth depends on risk, contracts, technical capability, and real requirements.

### Asynchronous Sync and Partial Processing States

Suppose the database deleted records while the email vendor has not replied. The overall workflow state can be `PARTIALLY_COMPLETED`; DB copy state is `DELETED`; email vendor state is `WAITING_FOR_VENDOR`. Store this **distinction** to avoid sending false user notices or closing requests prematurely.

In eventual-consistency environments, maintain queues, bounded retries, alerts, dead-letter handling, and periodic reconciliation jobs. Also block **copy recreation** from old event streams or ETLs once a deletion request takes effect.

## 9. Data Subject Rights and Processing Purpose Changes

Exercising privacy rights often alters **workflow**, **purpose**, and **data** states to differing degrees:

| Request / Event | What to Record | What Not to Infer |
|---|---|---|
| **Data access** | Request, verification, search scope, provided results per applicable conditions. | Does not mean data transitions to `ARCHIVED` or `DELETED`. |
| **Data rectification** | New version values and cross-system sync; sufficient correction logs for traceability. | Do not auto-wipe all history if valid retention reasons remain. |
| **Withdraw marketing consent** | Halt activities relying on withdrawn consent; sync preference to relevant parties. | Do not automatically delete account data or records processed on other grounds. |
| **Restrict processing** | Purpose scope, effective time, permitted actions, and affected systems. | Does not mean data is deleted or all storage must stop in every case. |
| **Data deletion** | Identity check, request scope, exceptions, per-system tasks, confirmation outcomes. | Never mark `DELETED` immediately upon intake. |
| **End contract / lock account** | Terminate access, determine each data group's remaining retention grounds vs. deletion. | Does not mean all data deletes immediately or stays forever. |

**Example:** the same email serves login and marketing newsletters. After a user withdraws newsletter consent, the **marketing purpose** state must update and propagate to the email delivery provider per applicable conditions. The email can still serve the active account if appropriate grounds exist. Designing one shared column `user_status = DELETE` for this breaks login and fails to handle the marketing request cleanly.

### Legal Hold and Retention Exceptions

A record may be due for deletion on normal schedules yet require keeping within specific scope due to valid obligations. Record **basis, target, scope, decider, review date, and lift conditions**; never default to "keep everything" indefinitely. Once the exception ends, the workflow must re-evaluate retention periods and next actions.

Recording an exception does not mean every field in that profile must stay. Minimization still applies when pinning down exact records and retention reasons.

## 10. Tracking Retention Periods and End-of-Lifecycle Conditions

**Retention period** is not merely a day count from record creation. Practical rules require knowing:

- **Record type and purpose:** technical logs, course progress, transaction records, support tickets, or HR files.
- **Clock start milestone:** creation date, course completion, ticket closure, contract termination, or policy-defined milestone.
- **Duration or end criteria:** decided by approved policy, aligned with applicable laws and agreements.
- **Exceptions and precedence:** valid retention obligations, pending requests, disputes, processing restrictions.
- **Systems and copies:** stores, recipients, exports, caches, backups.
- **Execution and confirmation owners:** data owner team, engineering team, legal/privacy units when needed.

Never assign "90 days" or "7 years" as a legal default across all datasets without confirmed policies and grounds.

### Expiration Workflow

~~~mermaid
flowchart LR
    A["Read retention schedule by data type"] --> B["Identify due milestone"]
    B --> C{"Permitted conditions for extended retention?"}
    C -->|"Yes"| D["Log exception, restrict processing, set review schedule"]
    D --> C
    C -->|"No"| E["Transition to pending deletion/appropriate anonymization"]
    E --> F["Execute across each system/copy"]
    F --> G["Reconcile evidence and confirm"]
~~~

Jobs must avoid race conditions: an analytics pipeline might recreate copies right as a deletion job runs. Before concluding completion, maintain signals or states preventing downstream systems from re-ingesting deletion/restriction-scoped data.

## 11. Technical Example: State Table and History Table

This is an **illustrative** data model, not a complete schema for a specific DBMS.

~~~sql
-- Current state of an object within a purpose and scope.
CREATE TABLE data_lifecycle_state (
    object_ref        VARCHAR(128) NOT NULL,
    purpose_code      VARCHAR(80)  NOT NULL,
    scope_code        VARCHAR(100) NOT NULL,
    state             VARCHAR(40)  NOT NULL,
    version           INTEGER      NOT NULL,
    policy_ref        VARCHAR(120) NOT NULL,
    changed_at_utc    TIMESTAMP    NOT NULL,
    PRIMARY KEY (object_ref, purpose_code, scope_code)
);

-- Append-only state transition history.
CREATE TABLE data_lifecycle_event (
    event_id          VARCHAR(128) PRIMARY KEY,
    object_ref        VARCHAR(128) NOT NULL,
    purpose_code      VARCHAR(80)  NOT NULL,
    scope_code        VARCHAR(100) NOT NULL,
    from_state        VARCHAR(40)  NOT NULL,
    to_state          VARCHAR(40)  NOT NULL,
    reason_code       VARCHAR(100) NOT NULL,
    actor_ref         VARCHAR(128) NOT NULL,
    policy_version    VARCHAR(40)  NOT NULL,
    correlation_id    VARCHAR(128) NOT NULL,
    occurred_at_utc   TIMESTAMP    NOT NULL,
    result_code       VARCHAR(40)  NOT NULL
);
~~~

Columns and data types must adapt to real databases, including foreign keys where fitting, state value constraints, authorization policies, indexes, and log protections. The schema above does not yet hold all info on copies, exceptions, evidence, retries, and retention deadlines.

### Conditional Updates to Prevent Overwrites

In real systems, updates can check `version = expectedVersion` and `state = expectedState` inside a transaction. If zero rows update, the process must re-read state and resolve conflicts, **never blindly retry the command**.

Queue events should carry `event_id` or idempotency keys so duplicate deliveries do not corrupt state. When persisting state and emitting messages across two systems, use a **transactional outbox** or equivalent guarantee to prevent DB updates succeeding without sync signals.

### Personal Data in Audit Logs

Logs should store reference IDs, reason codes, and proof metadata instead of copying names, emails, request texts, or attachments into every event. Control who can query mapping tables, history retention limits, and how valid rights requests affect logs themselves.

## 12. Full Scenario: Deleting Learner Data Across Multiple Systems

**Hypothetical scenario:** Learner Linh holds a personal study account, receives marketing newsletters, previously submitted a support ticket, and has progress replicated to a BI system. On 2026-11-30, Linh requests stopping newsletters and deleting eligible data, while the organization still must evaluate retention duties for certain transaction receipts.

### Step 1 — Intake, Verification, and Classification

Create workflow ID `DSR-2026-011` and verify identity to the needed extent. Scope items:

- Marketing email and newsletter settings.
- Account profile, learning progress, and inferred data tied to Linh.
- Support tickets and attachments.
- Payment or transaction receipts.
- Copies in BI, caches, email systems, backups, and other recipients if any.

Avoid rushing to assign one uniform outcome across all data types; note which activities fall under deletion, where retention grounds remain, and which items need specialist review.

### Step 2 — Separate States by Purpose and Copy

| Data / Purpose | Initial State | Event and Decision | Expected Post-Processing State |
|---|---|---|---|
| **Email used for newsletters** | Used for marketing. | Linh withdrew newsletter consent; sync choice with provider. | Stop marketing processing and handle data for this purpose per applicable conditions. |
| **Account and learning progress** | `ACTIVE`. | Evaluate deletion request and valid retention conditions. | `PENDING_DELETION`, then `DELETED` at each confirmed location. |
| **Ticket records** | `ARCHIVED` or still used for support. | Check whether tickets hold needed retention data and third-party info. | Delete, restrict, or keep justified portions depending on assessment. |
| **Transaction receipts** | `ARCHIVED`. | Check retention obligations or valid grounds. | Continue restricted retention if justified; set review and expiration milestones. |
| **BI copies** | Previously synced records exist. | Receive deletion/anonymization request within valid scope. | Await job execution, verify, update state of each derived dataset. |
| **Backups** | Hold prior point-in-time snapshots. | Apply backup retention cycle policy and block improper recovery. | Track expiration milestone and post-restore deletion re-application workflow. |

The **overall state diagram** is marked complete only after in-scope systems execute with proper evidence. If BI fails, never let the user screen assert all data was deleted.

### Step 3 — Sample Verification Progress Table

| System | Desired State | Observed State | Evidence / Next Step |
|---|---|---|---|
| Identity DB | `DELETED` | `DELETED` | Job output and reference check present. |
| Learning DB | `DELETED` | `DELETED` | In-scope records and primary references verified. |
| Analytics / BI | `DELETED` or appropriate anonymization | `FAILED_RETRYABLE` | Must retry and verify derived data. |
| Email provider | Stop marketing, handle data properly | `WAITING_FOR_VENDOR` | Await confirmation and check against extra sends. |
| Backups | Per defined policy | `RETENTION_SCHEDULED` | Track expiration milestone; post-restore workflow exists. |

**Conclusion at the table's point in time:** the request is **not yet fully completed** within evaluated scope, even though some copies are deleted. Operations must track failures and respond honestly per applicable workflows and timelines.

### Step 4 — Verifying Data Restoration

After an operational incident, SRE restores the system from an old backup. Without an active list of effective deletion/restriction requests and reconciliation mechanisms, Linh's data could reappear. Recovery plans must incorporate **state re-application rules**, blocking old data from active processing prior to reconciliation, and post-restore confirmation responsibilities.

This clearly demonstrates why **governance state** must exist as control information across processing flows, rather than just a `deleted = true` flag in an application table.

## 13. Monitoring and Detecting State Drift

Having schemas and history tables is insufficient; failed or invalid transitions must be observable.

| Metric / Signal | What to Measure | Action on Anomaly |
|---|---|---|
| **Overdue state transitions** | Count of objects/jobs exceeding policy/workflow SLAs. | Pinpoint slow systems, prioritize execution, update owners. |
| **Desired/observed drift** | Copies remain active while desired state is restricted/deleted. | Block further processing when appropriate, reconcile, remediate. |
| **Unauthorized transition attempts** | Services or staff attempting unpermissioned/invalid state changes. | Investigate authorization configs, bad access attempts, logic bugs, or abuse. |
| **Duplicate events or version conflicts** | One request processed repeatedly or two workers writing conflicting updates. | Check idempotency, versioning, event ordering, and retry mechanics. |
| **Data reappearance** | Records previously confirmed deleted re-emerge in systems. | Inspect restores, ETLs, caches, syncs, and replication flows. |
| **Changes lacking reason/evidence** | Missing `reason_code`, policy version, workflow ID, or confirmation. | Review audit design and control write paths. |
| **Unreviewed retention exceptions** | Legal holds or other retention conditions dragging on without reviewers. | Assign Owner, check scope and next review milestone. |

Log counts, states, and processing times by data group or system for monitoring; minimize displaying individual identifiers in dashboards when unneeded. Dashboards, alerts, and monitoring logs themselves require authorization and retention policies.

### Incident Handling

If data is detected wrongly deleted, restored contrary to prior decisions, or still shared after processing restriction, identify scope, systems, subjects, and timestamps; isolate flows when needed, preserve appropriate evidence, and investigate root cause. Evaluate whether this constitutes a security incident or personal data breach under applicable definitions, along with notification duties and remediation steps. Never auto-delete logs before evaluation, as vital incident-response evidence could be lost.

## 14. Common Design Mistakes

1. **Storing only `deleted = true` on user profiles.** Cannot tell reason, scope, actor, timestamp, copy status, or failed jobs.
2. **Writing `DELETED` immediately on request intake.** Mixes workflow state with data state, creates false notices, and loses job tracking.
3. **Using one global `status` for all purposes.** Withdrawing marketing consent can accidentally lock active accounts or fail to block vendor newsletters.
4. **Ignoring analytics stores and export files.** Source gets handled while copies keep getting used and shared.
5. **Treating `ARCHIVED` as deleted.** Archived data still exists and needs purpose limits, access controls, and deadlines.
6. **Treating pseudonymization or encryption as anonymization.** Data remains linkable or decryptable; evaluate reasonable re-identification means.
7. **Skipping retention exception checks.** Automated jobs accidentally wipe mandatory records or keep all data too long over a narrow exception.
8. **Writing raw source data into audit logs.** Creates extra copies of sensitive data, expanding risk surface and deletion difficulty.
9. **Lacking versions or idempotency keys.** Workers double-process, reorder, or overwrite newer decisions.
10. **Ignoring restores.** Deleted data reappears after backup recovery.
11. **No owner for pending states.** `FAILED_RETRYABLE` or `WAITING_FOR_VENDOR` tasks linger unresolved.
12. **Blindly trusting `200 OK` responses.** API results may merely mean request receipt; distinguish received, completed, and verified per contract/system.

## 15. Privacy by Design Implementation Checklist

When designing or reviewing personal data state-change flows, check:

- [ ] **Tracked objects** defined: subject groups, record types, purposes, systems, and copies?
- [ ] Clear **current state** and **event history** model, avoiding mixing request state with data state?
- [ ] Every transition has **trigger, conditions, execution permissions, reason, policy version, and evidence**?
- [ ] Ways to represent **processing restrictions, retention exceptions, consent statuses** per purpose instead of one global flag?
- [ ] **Retention periods, start triggers, end criteria, and deletion contacts** defined appropriately per data type?
- [ ] Downstream systems, caches, derived data, backups, and providers have mechanisms to **receive, execute, and report state**?
- [ ] Controls for **concurrency, idempotency, retries, reconciliation, and preventing recreation of deleted/restricted data**?
- [ ] Logs contain only needed metadata, are permissioned, integrity-protected, and have separate retention lifecycles?
- [ ] Workflows exist for fulfilling data subject rights, verifying scope, handling exceptions, and responding per rules?
- [ ] Metrics detect drift, owners handle failures, and post-recovery checks exist?
- [ ] Changes in purpose, analytics tools, or new recipients reviewed for risks and **PIA/DPIA** needs where appropriate?

**Takeaway:** Tracking data state means governing **a cross-system chain of decisions and evidence**, not merely updating one `status` column. A trustworthy design must show **whom** data relates to, **for which purpose** it is used, **why** its state changed, **who** executed it, **which copies** updated, and **what remains pending**. Only then can an organization verifiably enforce collection minimization, transparency, retention limitation, data deletion, and data subject rights across the entire lifecycle.
