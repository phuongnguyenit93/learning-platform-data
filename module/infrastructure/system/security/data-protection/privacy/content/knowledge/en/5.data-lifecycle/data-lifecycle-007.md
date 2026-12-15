# Deletion, Destruction, and End of Processing

A learner closes their account on a training platform. The UI immediately displays "Account deleted," yet progress records remain in the analytics warehouse, profile pictures stay in caches, email remains at the notification provider, and backups can restore old data. If the system only deletes one row in the `users` table, personal data processing has not necessarily truly ended.

This lesson belongs to the **Data Lifecycle** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. The focus is turning principles of **processing purpose, collection minimization, retention limitation, transparent notice, data subject rights, and Privacy by Design** into verifiable technical measures and workflows for **deletion, destruction, and end of data processing**. End of processing must be evaluated across all relevant stores and recipients, while respecting valid retention obligations.

> **Core principle:** End of processing is a target state for **processing activities and usage purposes**, not merely a `DELETE` statement. Organizations must know **which data**, **where it is**, **why it still exists**, **who may retain or use it**, **when it must be handled**, and **what evidence confirms the result**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish logical deletion, physical deletion, secure destruction, de-identification/anonymization, and ending a processing activity.
2. Identify events triggering end of processing: purpose fulfillment, retention expiration, valid subject request, contract termination, change of grounds, or effective choice withdrawal.
3. Design retention rules by purpose, data type, clock start milestone, and valid exceptions.
4. Trace data across primary systems, caches, logs, queues, search indexes, analytics stores, backups, exports, and third parties.
5. Design safe, repeatable deletion workflows with authorization and result verification in distributed architectures.
6. Explain how to handle partial retention obligations, immutable backups, failed deletion incidents, and audit evidence.
7. Propose technical tests, operational metrics, and privacy impact assessments for end-of-processing features.

## 2. Deletion, Destruction, and End of Processing Are Not Identical

| Concept | Action | What Is Achieved | Points of Vigilance |
| --- | --- | --- | --- |
| **Hide from UI** | Stop displaying account or record | User no longer sees data on that screen | Backend and copies may remain intact |
| **Logical deletion** (*soft delete*) | Set `deleted` status, disable account, or block access | Business system stops using record per rules | Underlying data still exists; needs deadline and follow-up handling |
| **Physical deletion** (*hard delete*) | Remove record or object from store via system mechanics | Data no longer sits in logical storage under review | Indexes, replicas, transaction logs, backups, and exports may remain |
| **Secure disposal/destruction** | Render data unrecoverable to an appropriate assurance level, potentially via key destruction, proper overwrite, or media destruction | Reduces recoverability of end-of-lifecycle data | Method depends on device, encryption, technology, and copies |
| **Anonymization** | Transform data to eliminate individual identifiability per evaluation criteria and context | Can maintain info no longer qualifying as personal data if practical standard is met | Dropping names or hashing IDs alone rarely suffices; re-identification risk must be checked |
| **End of processing** | Halt processing activities for a purpose, handle remaining data and all valid exceptions | Ended purpose has clear state and execution evidence | May require stopping collection, stopping sharing, restricting use, deleting/destroying, or limited retention |

**Example:** A learner closes an account. Soft deletion can lock login immediately to prevent new processing. Next, hard-deletion jobs handle data whose retention grounds expired; some invoices may remain within applicable obligations and be accessible strictly for valid purposes. The job finishes only when relevant stores and recipients are reconciled per plan.

One should not claim "all data permanently deleted" solely from UI state or a single API call. Communication to subjects must match actual scope and outcomes.

## 3. When Must a Processing Activity End?

A good system relies on **trigger events** rather than depending on staff remembering to delete manually.

| Scenario | Decision Question | Actions Potentially Needed |
| --- | --- | --- |
| **Purpose achieved** | Is data still needed for the original purpose? | Stop use for that purpose; evaluate deletion/anonymization/other retention |
| **Retention expired** | Is expiration milestone accurately computed per data group? | Enqueue for verifiable deletion or destruction |
| **Valid deletion request** | Are requester authority, scope, and exceptions verified? | Restrict/remove relevant data per applicable obligations |
| **Consent withdrawn or choice changed** | Which activities relied on that choice, and how does change take effect? | Stop processing within choice scope; assess stored data |
| **Service/contract terminated** | What obligations remain for controller and processor, and what data must be returned? | Stop collection/sharing, revoke access, return/delete/destroy with evidence |
| **Processing basis changed or lost** | Does any valid basis remain for this purpose? | Halt activities lacking grounds; review retention |
| **Provider/infrastructure migration** | Have copies and permissions at the old service been handled? | Controlled migration; delete/revoke keys, tokens, exports |
| **Over-collected data discovered** | Was this data ever needed for approved purposes? | Stop collection and remove surplus data; check recipients |

A deletion request **does not automatically destroy all data immediately**: depending on context, an organization may have to retain certain receipts, transaction records, or info needed for other obligations. Conversely, citing "might need later" does not replace proving grounds and retention limits.

### 3.1. Separate Purposes Before Deciding Deletion

The same email can appear across activities:

- Learner account authentication;
- Study schedule reminders;
- Marketing newsletters under appropriate choices;
- Customer support;
- Transaction record keeping.

When a learner unsubscribes from marketing, processing for the **marketing purpose** must stop per applicable conditions, without necessarily immediately deleting email from validly operated learning records. Upon account closure, **each activity** and copies spawned from them must be re-evaluated.

Do not implement a rule "stop marketing = delete all email records across all tables" if that destroys records still needed for valid business operations. Nor retain marketing data under the guise of support if actually still used for marketing.

## 4. Retention Rules: Designing to Know When Deletion Is Due

Retention periods are a **business and accountability rule**; engineering merely enforces approved rules. Every data category needs clear expiration criteria.

### 4.1. Components of a Retention Rule

| Component | What Must Be Defined | Illustration |
| --- | --- | --- |
| Data type | Which records or field groups belong to the activity? | Login sessions, support tickets, assignments, payment receipts |
| Purpose | Why keep it, and is it genuinely needed at individual level? | Session recovery, resolving inquiries, issuing certificates |
| Clock start | Which event starts the timer? | Creation time, ticket close date, contract end date |
| Duration/condition | Retained until when and under which rule? | Duration set by approved policy; avoid one universal default |
| Exceptions | Cases requiring controlled temporary hold? | Retention obligations or disputes requiring review |
| Expiration output | Delete, destroy, anonymize, or restrict processing? | Delete activity records; retain only statistics meeting valid criteria |
| Affected systems | Which copies and recipients exist? | Databases, search, caches, analytics, exports, processors |
| Owner | Who approves rules, executes, and confirms? | Data owner, privacy/legal, engineering, and ops |

Conceptual declaration template:

```yaml
dataClass: support_ticket
purpose: customer_support
retention:
  startsAt: ticket_closed_at
  duration: APPROVED_POLICY_VALUE
  expiryAction: DELETE_OR_APPROVED_ANONYMIZE
  exception:
    allowLegalHold: true
    requireReasonAndReviewDate: true
owner: support_data_owner
systems:
  - ticket_database
  - search_index
  - analytics_projection
  - approved_processors
```

Values `APPROVED_POLICY_VALUE` and `DELETE_OR_APPROVED_ANONYMIZE` are **placeholders for policies requiring approval**, not runnable configurations. Never pick arbitrary durations without knowing real obligations.

### 4.2. Expiration Milestones Are Not Always Creation Date

For example, support tickets might count from **inquiry closure date**; course records might rely on **course end date**; security login records might rely on **event log date**. Using the wrong milestone can delete too early or retain too long.

Handle state-change edge cases:

- Ticket reopened: does the expiration clock reset?
- Account inactive yet contract active: where does retention start?
- Multi-purpose profile: which fields can be deleted as individual purposes end?
- Delayed data sync: use event time or sync time?
- Store migration: does rewriting creation date accidentally extend retention indefinitely?

Rules should clearly specify **business milestone**, time zone, timestamp format, acceptable lag, and handling of erroneous/missing milestones.

## 5. Mapping Data Requiring Deletion: More Places Than One Database

An "account deletion" event may traverse multiple systems.

```mermaid
flowchart LR
    U["Learner requests account closure"] --> R["Request orchestration service"]
    R --> I[("Identity store")]
    R --> P[("Learning progress store")]
    R --> S["Search index"]
    R --> C["Cache/CDN"]
    R --> A[("Analytics / data warehouse")]
    R --> L["Logs and queues"]
    R --> E["Email provider / partners"]
    R --> B["Backup lifecycle workflow"]
    I --> V["Reconcile outcomes"]
    P --> V
    S --> V
    C --> V
    A --> V
    L --> V
    E --> V
    B --> V
```

For each data-receiving point, build a **data inventory** listing info types, lookup IDs, purpose, storage location, access permissions, deadlines, and end-of-retention handling.

| Location | Data That May Remain | Common Issue | Approach |
| --- | --- | --- | --- |
| Primary database | Account profile, scores, submissions | Deleting only `users` row, missing child tables | Relationship map, transactions, referential constraints |
| Database replicas | Copies from primary store | Lagging sync or replica restored from old snapshot | Monitor lag, replay mechanism for deletes |
| Object storage | Avatars, uploaded docs, exports | Objects lack keys linking to profiles | Attach metadata and appropriate ownership indexes |
| Search index | Indexed content | Source deleted yet search results still appear | Verified delete/reindex events |
| Cache/CDN | Images, sessions, API responses | Long TTLs, hard-to-trace cache keys | Invalidate, cap TTLs, evaluate CDN copies |
| Queues/event bus | Event payloads, queued messages | Old events replayed recreate records | Minimize PII in events, tombstones/versions, replay handling |
| Logs/tracing | IPs, IDs, emails, error payloads | Logs accidentally capture personal content | Avoid over-logging upfront; proper retention and permissions |
| Analytics/data lake | Behavioral events, pseudonyms, exports | Different IDs, many derived tables | Data lineage, mappings, and matching delete/transform jobs |
| Backups/snapshots | Point-in-time copies | Hard to modify single items in immutable copies | Lifecycle policies, restricted access, post-restore handling |
| Processors/partners | Mailing lists, support data, analytics copies | Lack deletion APIs or confirmations | Contracts, request workflows, reconciliation evidence |
| User devices | Offline data, app caches | Server lacks direct control over every device | Design expiration/sync deletes where feasible and in scope |

**Data lineage** is critical: a table without an obvious `user_id` may still hold data linked via `device_id`, `ticket_id`, or pseudonymous codes. At deletion time, one must know how to look up related IDs—or limit creating untraceable copies upfront.

## 6. End of Processing Must Include Stopping Collection and Stopping Use

Deleting historical data is pointless if the system keeps **collecting new data for the same terminated purpose**.

For example, a learner withdraws newsletter consent:

1. System updates choice with clear version/timestamp.
2. Mail service stops selecting the learner for campaigns in that scope.
3. Already-queued messages must be handled per choice-change rules (cancel or re-check prior to send).
4. Analytics/marketing services stop appending identifying events to unpermitted profiles.
5. Historical data is evaluated for deletion, restriction, or retention under remaining purposes/grounds.
6. Verification evidence confirms the change took effect across relevant channels.

Avoid **race conditions**: a mail job pulled a list before the user changed preferences. Jobs should check active status at send time, or block stale events.

### 6.1. Distinguishing Ending One Purpose from Full Account Closure

- **Stop marketing:** stop sending and using data for marketing if no valid basis remains; analyze other purposes separately.
- **End course:** stop collecting progress for that course; review retaining grades/certificates within remaining needed scope.
- **Close account:** terminate access and data processing per corresponding obligations; handle tokens, sessions, API keys, and derived data.
- **End org contract:** stop sharing, revoke tenant access, identify data to return/delete and copies held by parties.

Simply "deleting what the user sees" fails to resolve unhalted activities.

## 7. State Model for a Deletion Request

A request should track **state, accountable owner, and per-system outcomes**. Suggested model:

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Verified: Valid verification
    Received --> Rejected: Unverified / out of scope
    Verified --> Assessed: Determine purposes and exceptions
    Assessed --> Restricted: Temporarily restrict processing when appropriate
    Assessed --> Planned: Build action list
    Restricted --> Planned
    Planned --> Executing: Orchestrate per system
    Executing --> Reconciling: Collect outcomes
    Reconciling --> Completed: All required criteria met
    Reconciling --> Partial: Errors or exceptions need resolution
    Partial --> Executing: Retry / supplementary handling
    Rejected --> [*]
    Completed --> [*]
```

State labels are a reference model. Never auto-reject a request merely because a system hit a technical error; distinguish **invalid requests**, **requests with lawful exceptions**, and **failed execution**.

### 7.1. Verifiable Processing Steps

1. **Intake:** log request, intake channel, right type, and timestamp. Keep minimal info needed for tracking.
2. **Verification:** verify identity/authority proportionate to data sensitivity; avoid leaking data to imposters.
3. **Scope determination:** data subjects, purposes, tenants, data stores, recipients, identifier links, applicable laws, and exceptions.
4. **Prevent data recreation:** halt or restrict collection/sync sources no longer permitted.
5. **Planning:** assign `DELETE`, `ANONYMIZE`, `RESTRICT`, or `RETAIN_UNDER_HOLD` per group.
6. **Execution:** dispatch jobs to target systems, authenticate service permissions, use repeatable mechanisms, check responses.
7. **Reconciliation:** confirm actual outcomes per system, handle copies and third parties, track hanging items.
8. **Response:** accurately communicate outcomes and exceptions within applicable deadlines/conditions.
9. **Minimal evidence retention:** retain only data needed to prove execution, manage exceptions, and prevent out-of-scope re-ingestion.

Specific response deadlines, retention grounds, and rights **depend on applicable law**; avoid imposing a single uniform deadline across all request types.

## 8. Deletion Architecture in Distributed Systems

One cannot rely on a single SQL transaction across every service, data store, partner, and backup. Architectures typically require **job orchestration**, **idempotency**, **progress tracking**, and **final state reconciliation**.

### 8.1. Deletion Events and Recipients

```mermaid
sequenceDiagram
    participant O as Deletion Orchestrator
    participant D as Identity DB
    participant A as Analytics
    participant N as Notification Service
    participant P as External Processor
    O->>D: Delete/Restrict (requestId, subjectKey)
    D-->>O: Result + evidence reference
    O->>A: Delete/Anonymize (requestId, subjectKey)
    A-->>O: Completed / Retryable failure
    O->>N: Cancel pending work + delete eligible records
    N-->>O: Completed
    O->>P: Erasure instruction where required
    P-->>O: Acknowledgement and result
    O->>O: Reconcile and close only when criteria pass
```

`requestId` tracks a specific request, while `subjectKey` is a protected internal identifier. **Do not broadcast emails, ID card numbers, or unnecessary info on an event bus** when scoped tokens/references can be used.

Each service should publish a **deletion contract**: which keys locate data, supported operations, success signals, expected latency, error handling, replica/cache policies, and verification methods. Without this contract, orchestration struggles to prove completion.

### 8.2. Idempotency and Duplicate Messages

Deletion commands may be resent due to timeouts or worker restarts. A sound handler:

- Accepts the same `requestId` multiple times without destroying out-of-scope data.
- Treats "record already gone" as an acceptable outcome for appropriate delete operations.
- Does not treat a single HTTP 200 response as sole proof all steps finished.
- Persists state in durable storage with policy-driven retries.
- Never lets stale events accidentally **recreate deleted records**.

Illustrative TypeScript example of a handler for a **learning progress store**:

```ts
type DeletionJob = {
  requestId: string;
  subjectKey: string;
  tenantId: string;
  scope: "learning_progress";
};

type DeletionResult = {
  requestId: string;
  target: "learning_progress";
  status: "completed";
  checkedAt: string;
};

async function deleteLearningProgress(
  job: DeletionJob,
  actor: ServiceIdentity,
): Promise<DeletionResult> {
  // Real functions must be protected by service authentication
  // and authorization checks for tenant, purpose, and scope.
  await authorization.assertCanRunDeletion(actor, job);

  // requestId must have a unique key and durable storage.
  const previous = await deletionLedger.find(job.requestId, "learning_progress");
  if (previous?.status === "completed") {
    return previous.result;
  }

  // Delete only records matching subject/tenant/scope; respect
  // legal holds and exceptions decided in prior steps.
  await learningProgressRepository.deleteBySubjectAndTenant(
    job.subjectKey,
    job.tenantId,
  );

  const remaining = await learningProgressRepository.countBySubjectAndTenant(
    job.subjectKey,
    job.tenantId,
  );
  if (remaining !== 0) {
    throw new Error("Deletion verification failed");
  }

  const result: DeletionResult = {
    requestId: job.requestId,
    target: "learning_progress",
    status: "completed",
    checkedAt: new Date().toISOString(),
  };
  await deletionLedger.recordCompleted(result);
  return result;
}
```

This is **conceptual illustrative code**, not a complete production solution. Real systems must handle atomicity between deletion and ledger recording (transactions or outbox/inbox), concurrency, unique locks, replays, retries, service permissions, related copies, in-flight writes, and protecting ledger data. `remaining === 0` in one store confirms **only part of the scope**, not that all personal data system-wide is processed.

### 8.3. Preventing Recreation of Deleted Data

Sources that can "resurrect" data include:

- CDC/event replays pushing records from old logs into new stores.
- Offline client sync pushing profiles from devices after account closure.
- ETL jobs pulling data from old snapshots.
- Recipients replaying previously received CSV files.
- Backup restores rolling back to pre-deletion state.

A **tombstone** mechanism or anti-recreation state can help pipelines recognize items to exclude. However, tombstones may also contain identifiers and need **their own purpose, access permissions, and retention period**. Use appropriate pseudonymous/random keys, event versioning, and replay-filtering workflows instead of holding plain email lists forever.

## 9. Logical Deletion, Physical Deletion, and Database Issues

### 9.1. Soft Delete Is Not the Final Destination When Data Destruction Is Required

SQL example:

```sql
UPDATE student_account
SET status = 'deleted', disabled_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND student_id = :student_id;
```

This can be useful to lock an account quickly, yet the record and related data persist. If the end goal is removing deletion-eligible data, a **follow-up workflow** with processing deadlines, tracking, and verification is needed.

### 9.2. Deleting Relational Data

Conceptual example for a progress store:

```sql
BEGIN;

DELETE FROM learning_progress
WHERE tenant_id = :tenant_id
  AND student_id = :student_id;

DELETE FROM student_profile
WHERE tenant_id = :tenant_id
  AND student_id = :student_id;

COMMIT;
```

This is illustrative code **not to be run on real data without verifying scope and exceptions**. Real systems must consider foreign keys, audits, partitions, triggers, permissions, transaction boundaries, and other tables. Ordering depends on schema, and even a succeeded transaction does not cover caches, search, analytics, replicas, or backups.

### 9.3. Common Technical Pitfalls

| Issue | Risk | Resolution |
| --- | --- | --- |
| Improper cascade | Deleting another person's data or shared records still needed | Define ownership and key by tenant/subject; review schema |
| Unscoped join | Deleting wrong multi-tenant data | Check tenant, permissions, and query predicates |
| Long audit-table retention | Creating full copies of deleted data | Design minimal audits with separate retention limits |
| Triggers regenerating data | Deletes emitting events that write to other systems | Control event ordering and consumers |
| Stale search/index | Data still returned in search | Verified reindex/invalidation |
| Replica lag | Secondary stores still hold data | Reconcile replication; check reads from replicas |
| Bulk delete overload | Long locks, degraded performance, job timeouts | Batch safely by scope, checkpoint, and retry |
| Unstable identifiers | Missing data across multiple IDs | Maintain controlled mapping for rights handling |
| Merely setting `NULL` | Remaining columns still enable identification | Evaluate full dataset and linkability |

If using **cryptographic erasure** (key destruction), prove data remains only in encrypted form with a truly unrecoverable key and no plaintext copies or active keys remain. Deleting a key reference in the app alone is insufficient if keys or data persist in other backups/replicas.

## 10. Immutable Backups and Snapshots: Plan from the Start

Backups exist for system recovery. They may be immutable, compressed, or unable to delete single records without breaking integrity. Therefore, do not claim primary-DB deletion means all backups are immediately wiped.

Conditional governance depending on applicable rules and risk assessments includes:

1. **Cap backup lifecycle duration** per approved policy; never keep indefinitely.
2. **Strictly limit permissions** to access/restore backups; apply proper encryption and key management.
3. **Never use backups as daily operational stores** or for new purposes.
4. **Record processed deletions** using appropriate protected mechanisms to re-apply on restore.
5. **Controlled restore workflow:** never return an old snapshot directly to user-facing service before re-applying necessary changes/deletions.
6. **Monitor backup expiration and confirm destruction** per underlying storage technology.
7. **Evaluate specific requirements** on backup timelines and deletion depth under laws/contracts; if early erasure is mandatory yet unsupported by technology, resolve the gap in design or change storage approaches.

### 10.1. Recovery Workflow Without Resurrecting Data

```mermaid
flowchart TD
    A["Request restore from snapshot"] --> B["Restore into isolated zone"]
    B --> C["Identify snapshot timestamp and subsequent deletions"]
    C --> D["Replay required deletions/restrictions and permission changes"]
    D --> E["Reconcile that data does not reappear"]
    E --> F{"Checks passed?"}
    F -->|"Yes"| G["Allow returning service to production"]
    F -->|"No"| H["Continue remediation, keep isolated"]
```

This diagram is a control model; real implementation depends on restore capabilities, change logs, recovery points, and data integrity. Never rely solely on an unprotected deletion list as the only proof.

## 11. Destroying Data on Storage Media and Devices

When hard drives, servers, mobile devices, or storage media reach end of life, OS-level file deletion **does not guarantee unrecoverability**. Destruction methods must fit technology, sensitivity, device manageability, and applicable organizational standards/workflows.

| Method | When Appropriate | Limits to Evaluate |
| --- | --- | --- |
| OS logical delete | Removing files from daily work | Does not guarantee physical data destruction |
| Device sanitize/secure erase commands | Devices supporting reliable mechanisms with verified procedures | Must confirm successful execution per model/technology |
| Encryption key destruction | Data properly encrypted and keys are unrecoverable | Insufficient if plaintext, secondary keys, or key backups exist |
| Physical destruction | Non-reusable media or where required assurance dictates | Requires workflows, asset tracking, and proper evidence |
| Controlled destruction vendor | Organization outsources media disposal | Requires contracts, oversight, certificates/manifests, and substantive audits |

Do not apply the exact same "multi-pass overwrite" across all SSDs, cloud devices, or modern media: wear-leveling and storage abstraction layers can prevent overwrites from reaching all physical copies. Rely on device capabilities, encryption tech, approved disposal procedures, and verification methods.

### 11.1. Chain of Custody for Media Disposal

- Record **asset ID**, owner, and types of data potentially contained.
- Approve appropriate disposal method.
- Protect media during transport/handover; record recipient.
- Execute destruction and verify results per method.
- Document manifests with asset ID, timestamp, executing party, and verification method.
- Avoid putting unneeded personal data in manifests; keep limited evidence.

On cloud platforms, organizations typically do not physically destroy hardware. Instead, manage object/volume lifecycles, encryption keys, provider policies, and appropriate evidence/terms.

## 12. Retention Exceptions: Avoiding Abuse

Not all data gets deleted simultaneously. Record-keeping obligations, active disputes, or valid independent processing grounds may exist. However, an exception must be **narrowly scoped** and **re-reviewed**.

An exception record may include:

| Field | Illustrative Example |
| --- | --- |
| Record ID | `hold_case_001` |
| Data type | A transaction receipt linked to a course |
| Reason and basis | Retention obligation or verified matter; approved by authorized unit |
| Scope | Only relevant data/receipts, not the entire learning profile |
| Access permissions | Team with necessary duties, access logged |
| Review deadline | Milestone based on obligation and matter progress |
| Approver | Data owner alongside appropriate specialist unit |
| Post-exception action | Route into approved delete/anonymize/destroy workflow |

**Legal hold** is a common mechanism pausing deletion of records tied to a legal matter. It is not a license to continue using data for arbitrary purposes: held data may require **processing restriction**, isolation, and reduced access permissions.

When data serves multiple purposes, isolate what must be kept and halt processing for ended purposes instead of extending every table's retention merely because one field must stay.

## 13. Deleting Data Shared with Providers and Partners

Work does not end at systems directly managed by the organization. Review the recipient catalog and inter-party relationships:

- **Processors/subprocessors:** bound by instructions, agreements, and applicable law; require request mechanisms and processing evidence, including upon contract termination.
- **Independent controllers:** may hold separate purposes and grounds; deletion/sharing requests must be analyzed per each party's responsibilities.
- **Joint controllers:** require clear responsibility allocation agreements and coordination so subject rights are not dropped.
- **Data exports, API consumers:** maintain trails of who received what, when, and for which purpose.

### 13.1. Sample Task Record Sent to a Processor

```json
{
  "requestId": "req-example-001",
  "recipient": "notification-processor",
  "subjectReference": "scoped-pseudonymous-key",
  "action": "DELETE_ELIGIBLE_DATA",
  "scope": ["contact-list", "pending-messages"],
  "policyVersion": "approved-v3",
  "status": "requested"
}
```

This record illustrates **minimal orchestration information**. Real solutions require mutual authentication, secure channels, contractual data-scope terms, response verification, and handling when processors fail to confirm. Never dump sensitive info or personal data lists into unnecessary logs/tickets.

**Do not confuse:**
- `requested` = requested from vendor;
- `acknowledged` = request received by vendor;
- `completed` = processed per confirmed scope;
- `verified` = necessary evidence/reconciliation obtained to conclude that scope finished.

If a recipient cannot provide results, mark the record **pending/exception** with an accountable owner and impact review; never auto-promote status to completed.

## 14. Privacy Impact Assessment When Designing Deletion Workflows

Deletion may seem purely technical, yet poor design creates new risks:

- **Deleting the wrong person:** using unverified emails, tenant-unscoped IDs, or colliding keys.
- **Leakage via request flows:** disclosing that an individual holds an account/activity in the system.
- **Incomplete deletion:** missing alternate IDs, indexes, logs, caches, partners, or exported events.
- **Over-deletion:** accidentally destroying valid receipts, someone else's profile, or unrecoverable data.
- **Unintended restoration:** backups, offline syncs, or replays recreating data.
- **Overly detailed evidence:** deletion ledger holding full personal profiles, turning into a new data store.
- **Cross-region inconsistency:** differing retention/deletion rules under applicable obligations while jobs apply a single default duration.

A Privacy Impact Assessment (*PIA*) or equivalent process may be needed when systems handle sensitive/large-scale data, combine sources, share broadly, or change deletion tech and workflows. Clarify subjects, data, purposes, systems, risk sources, mitigations, residual risks, and approvers. Formal assessment mandates depend on applicable law and context.

### 14.1. Mapping Risks to Controls

| Risk | Measure | Verifiable Evidence |
| --- | --- | --- |
| Deleting wrong account | Proper verification; key by subject and tenant | Tests confirming wrong subject/tenant queries fail |
| Missing copies on deletion | Data catalog and target list in workflow | Reconciliation reports from systems |
| Data resurrection | Tombstones/versions, replay blocking, restore workflows | Restore tests on old snapshots confirming deletion re-application |
| Deleting under active retention obligation | Scope-approved hold mechanisms | Tests retaining exact records while deleting out-of-scope parts |
| Stuck jobs | Retries, timeouts, dead-letters, and alerts | Backlog dashboards, remediation logs |
| Unresponsive partners | Clauses, request IDs, confirmations, tracking | Audits by recipient and status |
| Data leakage via deletion logs | Scoped IDs, minimal metadata logs | Tests confirming logs hold no sensitive payloads |

## 15. Testing End of Processing: Pass/Fail Criteria

Testing must verify **outcomes in every system**, not merely successful API responses.

| Scenario | Expected Outcome |
| --- | --- |
| User validly closes account | Old sessions/tokens cannot log in; new collection flows blocked per scope |
| Deletion API receives another tenant's ID | Rejects and leaves out-of-tenant records untouched |
| Duplicate deletion request with same `requestId` | Idempotent handling; no out-of-scope data errors |
| DB delete job succeeds yet search index fails to update | Workflow does not mark complete; alerts/retries trigger |
| Expired data sitting in analytics store | Deleted/transformed per policy; verified |
| Backfill from old events post-deletion | Does not recreate ceased profiles |
| Backup restore containing deleted records | Restores to isolated zone; re-applies deletions before serving |
| User withdraws messaging preference | Queues and new send jobs check active status |
| Record with valid legal hold | Only hold-scoped data kept; other parts handled properly |
| Processor has not confirmed deletion | Status stays pending; does not report all parties complete |
| Unauthorized staff opens deletion ledger | Backend denies; logs reveal no personal data |
| Retention miscalculated due to timezone or ticket reopen | Boundary tests prevent premature deletion or over-retention |

### 15.1. Testing Time and Accuracy

Examine boundary conditions:

1. Records a few seconds past / before expiration.
2. Clock triggers validly shifting due to ticket reopens or contract status updates.
3. Multi-timezone systems, UTC conversions, and business calendar dates.
4. Duplicate retries, out-of-order messages, mid-execution worker crashes.
5. Large deletion volumes causing query timeouts, partial batch success.
6. Multi-location data flows with differing replication lag.
7. Subjects holding multiple IDs and profiles across tenants or purposes.

For irreversible actions, test using synthetic data in controlled environments and thoroughly review scope logic prior to deployment.

## 16. Monitoring and Evidence: When Is It Considered Complete?

A sound deletion system should measure:

| Metric | Practical Meaning |
| --- | --- |
| Requests by status | Detects pending, rejected, exception work |
| Time to completion | Tracks fulfillment capacity and operational targets |
| Failed / retried delete tasks | Identifies bottlenecks at services or partners |
| Overdue records | Detects stalled retention jobs or incorrect scope |
| Backlog age | Prioritizes long-unresolved incidents |
| Reconciliation success rate by target | Prevents premature conclusions based on one system |
| Post-deletion data recreations | Detects faulty replays, backfills, restores |
| Retention exceptions past review date | Prevents holds from becoming indefinite storage |

### 16.1. What Should Evidence Prove?

Confirmation records may include:

- Request ID and intake timestamp.
- Request processing basis and scope (without dumping full personal content into logs).
- Applicable retention/hold rules and policy version.
- Target systems, actions, outcomes, timestamps.
- Exceptions, failures, retries, and accountable owners.
- Final reconciliation status and response timestamp.
- Recipient processing evidence where obligations apply.

**Deletion evidence is also data needing protection.** If it retains person-linkable IDs, apply authorization, data reduction, retention limits, and clear purposes. Never build a "backup copy of everything deleted" merely to prove deletion.

### 16.2. Conditional Definition of Completion

A request may be marked "completed" when:

1. All actions within mandatory scope are executed and reconciled.
2. Valid exceptions are clearly documented and retain strictly minimal scoped data.
3. Unprocessed data in backups/recipients, where permitted by plan, is controlled under defined milestones/conditions and handling procedures.
4. No collection/usage flows remain active for ceased purposes absent another basis.
5. The subject received an honest response detailing processed parts, restricted parts, and appropriate follow-up channels.

Never mark "completed" while a primary store awaits deletion retry; depending on reality, a status like "partially completed / resolving exceptions" may be needed.

## 17. End-to-End Scenario: Learner Closes Account

**Context:** A learning platform stores profiles, submissions, and progress in the primary system; uses image caches, an analytics event store, an email delivery service, backups with separate lifecycles, and exports progress reports to corporate sponsors. A learner requests account closure and personal data handling under applicable rights.

### 17.1. Pre-Execution Analysis

| Data Source | Purpose | Planned Action to Evaluate | Who Decides/Confirms? |
| --- | --- | --- | --- |
| Account profile and sessions | Login, course admin | Disable immediately; delete portions lacking grounds | Profile controller + engineering |
| Submissions and progress | Manage learning outcomes | Review active purposes, retention duties, and deletion scope | Data owner/course ops unit |
| Avatars and caches | Profile display | Delete objects and invalidate caches per scope | Backend + ops |
| Analytics events | Learning analytics | Delete/anonymize linkable parts if no longer permitted to keep | Data owner + analytics team |
| Reminder emails | Operational notices | Cancel pending messages, cease sending properly | Product team + processor |
| Shared reports | Partner course tracking | Determine recipient roles and coordination obligations | Controller and partner |
| Invoices/receipts | Transaction obligations | Retain exact scope and valid duration; restrict other purposes | Finance + legal/privacy |
| Backups | System recovery | Restrict access, lifecycle, and re-apply deletion on restore | Ops + security |

**Key takeaway:** One cannot apply a single action across all data categories. One may simultaneously delete unneeded personal progress, retain a receipt within obligation scope, and prevent the email vendor from sending further notifications.

### 17.2. Proposed Workflow

1. Verify request and record scope; avoid requesting excessive ID details.
2. Lock sessions/tokens and halt collection/sync flows lacking grounds within scope.
3. Review obligations and exceptions; plan actions per data category.
4. Orchestrate deletion/anonymization/restriction across primary stores, caches, search, analytics, queues, and processors.
5. Check status of shared exports and coordinate appropriately with recipients.
6. Manage backups under controlled plans and non-resurrecting restore workflows.
7. Reconcile status, retry failures, record exceptions, and respond to the learner.
8. Monitor to detect data reappearance after backfills or delayed syncs.

### 17.3. Policy → Control → Evidence Traceability Table

| ID | Commitment/Condition | Enforcement | Evidence |
| --- | --- | --- | --- |
| LIFE-01 | Do not continue using closed account to emit new events | Lock tokens, block syncs and workers | Login/replay tests, status logs |
| LIFE-02 | Handle data accurately per purpose and exception | Retention policy, rule engine, hold authorization | Scope decision records, hold tests |
| LIFE-03 | Delete from primary store and eligible derived copies | Delete jobs, tombstone events, cache/search invalidation | Per-system reconciliation reports |
| LIFE-04 | Do not resurrect profiles after restore | Isolated restore flow, delete replay | Restore drill results |
| LIFE-05 | Processors/partners receive properly scoped requests | Contracts, APIs, or recipient workflows | Confirmations and reconciliation results |
| LIFE-06 | Notices accurately reflect outcomes | Workflow states, response owners | Response copies and actual state |
| LIFE-07 | Evidence does not become an indefinite personal store | Minimal ledger, permissions, retention limit | Access tests, ledger retention reviews |

## 18. Common Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| "Deleting in UI finishes it" | Data stays in backend and copies | Define cross-system outcomes; verify against reality |
| "Soft delete satisfies all erasure requests" | Data remains accessible and kept past deadlines | Design follow-up handling, access limits, deadlines |
| "Deleting `users` table deletes everything" | Misses analytics, objects, search, backups, processors | Data inventory and lineage |
| "Emailed partner so consider it deleted" | Unknown if recipient processed it | Track acknowledgement, completed, and verified |
| "Backups are immutable so keep forever" | Expired data remains restorable | Backup lifecycle, permissions, restore plans |
| "One deletion request wipes all data" | May violate retention duties or delete wrong party | Classify by purpose, scope, and exceptions |
| "Keep in case needed for future analytics" | Stores data lacking clear purpose | Cap retention; evaluate replacing with aggregated data |
| "Log full profiles in deletion audit" | Creates duplicate store of data meant for deletion | Store minimal evidence |
| "Succeeded once so no monitoring needed" | Event replays or restores resurrect data | Continuous reconciliation and monitoring |
| "Account deleted so old jobs won't matter" | Queues/schedulers still send notices or collect data | Check live status at processing time |
| "All data kept the same number of days" | Premature deletion or over-retention | Rules by data type, purpose, and start trigger |
| "Anonymize by dropping email column" | Other columns still identify indirectly | Assess linkability, re-identification, and proper methods |

## 19. Pre-Release Checklist for Deletion/Destruction Features

- [ ] Each processing activity has approved purpose, data type, start trigger, and retention period.
- [ ] End-of-processing triggers defined, distinguishing ceasing a purpose, closing an account, and ending a contract.
- [ ] Clear distinction among `soft delete`, `hard delete`, anonymization, media destruction, and retention exceptions.
- [ ] Data map, copies, ID relationships, recipients, and secondary systems documented.
- [ ] Collection flows, transmissions, and old jobs stop generating data once purposes end.
- [ ] Authorization and subject verification enforced; impossible to delete wrong tenant or another account.
- [ ] Delete jobs have request IDs, safe retries, idempotency, per-target states, and closure criteria.
- [ ] Caches, search, queues, logs, analytics stores, exports, and partners have scoped handling mechanisms.
- [ ] Backups have lifecycles, restricted access, and non-resurrecting restore procedures.
- [ ] Retention exceptions have grounds, scope, owners, and re-review dates.
- [ ] Deletion evidence and logs are minimized, permissioned, and carry separate retention limits.
- [ ] Tests cover partial failures, concurrency, delayed data, replays, and timezone differences.
- [ ] Owners exist for overdue/failed jobs and honest subject responses.
- [ ] Impact/risk assessments and recipient governance exist for major changes.

## 20. Self-Check Questions and Exercises

### Questions

1. Why does `status = "deleted"` in a database not prove data was destroyed?
2. Name three data sources that can recreate personal profiles after primary DB deletion.
3. When a learner stops marketing yet stays enrolled in a course, which purposes should be separated?
4. How do you determine whether a profile is eligible for deletion when invoice retention obligations also exist?
5. Why do distributed deletion jobs need `requestId`, per-target status, and repeatability?
6. A processor replies "request received." When can deletion be recorded as completed?
7. Backups do not support deleting a single record. What measures manage risk and prevent data restoration?
8. If systems use UTC timestamps while retention counts by business calendar dates, what must be tested?
9. A partner received a CSV before contract termination. How are handling and reconciliation responsibilities determined?
10. Why is destroying encryption keys insufficient if plaintext or key copies exist elsewhere?

### Practice Exercise

Suppose a platform has stores:

- `accounts`: accounts and active status;
- `learning_progress`: progress and scores;
- `support_tickets`: support requests;
- `analytics_events`: access events with pseudonymous IDs;
- `media_objects`: avatars and attachments;
- `email_provider`: mailing lists;
- `backups`: periodic snapshots.

A learner requests account closure and exercises erasure rights within valid scope. Perform:

1. Identify involved processing activities, purpose decision-makers, data fields, and potential exceptions requiring review.
2. Diagram data discovery paths to every store, including linkage via pseudonymous IDs.
3. Propose a workflow covering verification, halting processing, planning, execution, reconciliation, response, and failure handling.
4. Write **at least five pass/fail criteria**, mandatorily covering: cross-tenant access, single-store delete failure, replayed old events, backup restore, and pending emails.
5. Select three metrics for an operational dashboard and specify thresholds/handling internal policy must decide.

**Evaluation criteria:** Solutions must identify **which data, why it must be handled, where it executes, which exceptions remain valid, who is accountable, and what evidence confirms final state**.

## 21. Takeaways

- **End of processing is more than deleting one record.** Cease ungrounded purposes, block new data flows, and manage related copies.
- **Logical deletion, physical deletion, secure destruction, and anonymization differ** in outcomes and assurance levels; never swap them without evaluation.
- **Retention must follow real purposes and obligations.** Valid exceptions require data limits, access limits, and re-review dates.
- **Cross-system deletion needs verifiable workflows:** inventory, request IDs, authorization, idempotency, retries, reconciliation, monitoring, and responses.
- **Backups and third parties are part of the lifecycle.** Manage states and restoration/recreation risks rather than ignoring them due to operational difficulty.
- **Privacy by Design starts before collection.** Collecting less data, making fewer copies, and designing disposal upfront lowers end-of-processing risk and cost.

When designing or reviewing any feature, ask: **"Tomorrow, if this purpose ends or a user submits a valid request, do we know which data to stop, delete, destroy, or retain everywhere, and can we prove the outcome?"**
