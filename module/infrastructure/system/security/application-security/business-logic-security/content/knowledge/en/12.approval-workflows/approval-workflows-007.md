# Approval workflow audit

An approval workflow must prove more than the current status field holding the value `APPROVED`. When disputes or signs of abuse arise, the system must help answer: who requested, who decided, which content the decision applied to, what authority allowed them to act, and what business action actually happened afterward.

If only `approvedBy` and `approvedAt` are stored on the object, a later update can overwrite history. If only HTTP logs are recorded, an endpoint returning success does not prove the transaction committed or funds were disbursed. An audit record lacking context can also cause a valid decision on an old version to be mistaken for approval of new content.

This lesson belongs to the **Approval Workflows** chapter in business logic security. The focus is designing audit trails that support reconstruction, abuse detection, and decision explainability, while protecting audit data itself from tampering or unauthorized access.

## 1. Distinguishing audit records, operational logs, and decision data

These data types are related but do not substitute for one another.

| Data type | Primary purpose | Example |
|---|---|---|
| Business data | Determine current state and effective decisions | Approval record, per-person decisions, content versions |
| Business audit | Record meaningful actions and changes for verification | Who submitted, who approved, which policy applied, what changes committed |
| Operational logs | Diagnose technical behavior | Timeouts, stack traces, processing latency, connection errors |
| Integration events | Communicate outcomes or commands between components | Request approved, disbursement execution needed |

For example, a log `POST /approve -> 200` does not by itself prove:

- The caller held permission on the exact record.
- The decision bound to the exact content revision.
- Enough independent approvers had voted.
- Post-approval events were processed.
- No direct data edits occurred afterward.

Conversely, audits need not hold every technical request detail. They need sufficient business facts and references to correlate with operational logs when required.

### 1.1. Questions history must answer

A useful history should support:

1. Who actually performed the action, and did they act on someone else's behalf?
2. Which object, tenant, and review round were affected?
3. Which content, amount, beneficiary, and version were reviewed?
4. Which policy, authority, and separation-of-duties checks applied?
5. How did one person's decision change the step and overall workflow?
6. Did the change commit, get rejected, remain pending, or have an unknown outcome?
7. Were post-approval actions requested or confirmed executed?
8. Were there content edits, cancellations, reassignments, or administrative exceptions?

Not every answer sits in one single record. Identifiers and references must allow joining them without guessing from log message strings.

## 2. Threat model for approval trails

Auditing is not merely for routine history viewing. It must account for users and even operational accounts attempting to conceal actions.

| Behavior | Trail needed or control to protect |
|---|---|
| Self-approval via proxy account | Real identity, represented subject, and delegation basis |
| Editing price or payee post-approval | Revisions, snapshots, and decision-invalidation history |
| Approving out-of-scope objects | Rejection outcome and safely recordable access context |
| Retrying to manufacture multiple decisions | Command, decision, and replay identifiers |
| Using admin roles to alter state | Exception action with dedicated basis and authority |
| Deleting or editing history | Write permissions, append-only storage, and tamper detection |
| Injecting fake content into logs | Structured events, bounded user-controlled fields |
| Reading or exporting another tenant's history | Query authorization and auditing of sensitive view/export actions |

An application account permitted to append events should not automatically hold permission to modify or delete history. Similarly, read access to audit logs does not imply authority to approve transactions or edit policies.

## 3. Choosing which events to record

Audits should follow meaningful lifecycle actions, not just record final state.

| Event group | Key facts |
|---|---|
| Request creation and submission | Submitter, source object, review round, snapshot, plan, and policy |
| Decision recording | Decider, step, outcome, authority basis, reviewed content |
| Content or round changes | Old and new revisions, which decisions were invalidated, reason |
| Assignment and escalation | Previous and new assignees/groups, basis, acting subject |
| Cancellation, rejection, expiration | Before and after states, triggering actor or rule |
| Administrative exceptions | Exception authority, reason, authorizing reference if any |
| Post-approval actions | Operation ID, linked decision, whether requested or confirmed executed |
| Blocked attempts | Action type, safe reason code, actor, and permitted scope to log |
| Sensitive history view or export | Accessor, data scope, purpose or basis per policy |

Event names should reflect accurately what occurred. Examples:

```text
APPROVAL_REQUEST_SUBMITTED
APPROVAL_DECISION_RECORDED
APPROVAL_CONTENT_SUPERSEDED
APPROVAL_ASSIGNMENT_CHANGED
APPROVAL_REQUEST_CANCELLED
APPROVAL_EXECUTION_REQUESTED
APPROVAL_EXECUTION_CONFIRMED
APPROVAL_ACTION_REJECTED
APPROVAL_HISTORY_EXPORTED
```

### 3.1. One decision does not always complete the workflow

In workflows requiring two approvers or multiple tiers, one person's `APPROVE` may simply increment valid decisions at one step. The request remains `OPEN`.

Audits must distinguish:

```text
Person A accepted a version of content
    ≠ step reached quorum
    ≠ entire request was approved
    ≠ post-approval action executed
```

If a command produces multiple meaningful changes, multiple events linked to the same command and business transaction can be recorded. Never infer that all tiers approved merely by finding one positive decision event.

### 3.2. Never turn every read into a business decision

Opening a record page does not mean someone reviewed or accepted the content. If access tracking is required, use dedicated access events.

Likewise, the system sending an approval invitation email does not prove the recipient read it and does not replace a decision carrying clear identity, authority, and content.

## 4. Designing structured audit records

A record typically needs these field groups:

| Group | Illustrative fields | Meaning |
|---|---|---|
| Identity | `eventId`, `eventType`, `schemaVersion` | Identify and decode event |
| Scope | `tenantId`, `approvalRequestId`, `subjectId` | Bind to exact object and organization |
| Versioning | `approvalRound`, `contentRevision`, `policyVersion` | Establish decision context |
| Subject | `actorId`, `actorType`, `onBehalfOf`, `delegationRef` | Separate real caller from represented party |
| Change | `action`, `outcome`, `before`, `after` | Describe what occurred |
| Authority | `authorizationContextRef`, `assignmentRef` | Reference basis permitting the action |
| Linkage | `commandId`, `decisionId`, `correlationId`, `causationId` | Connect events and processing attempts |
| Ordering | `aggregateSequence`, `aggregateVersion` | Reconstruct within object scope |
| Time | `occurredAt`, `recordedAt` | Distinguish meaningful occurrence time from intake time |

Not every field is mandatory for every event type. Schemas must specify required fields per type, preventing acceptance of a decision record lacking revision or identity.

### 4.1. Example of a decision short of quorum

The example below records the first decision in a step requiring two independent people:

```json
{
  "schemaVersion": 1,
  "eventId": "AE-9018",
  "eventType": "APPROVAL_DECISION_RECORDED",
  "tenantId": "tenant-A",
  "approvalRequestId": "APR-907",
  "subjectId": "PO-410",
  "approvalRound": 3,
  "contentRevision": 12,
  "snapshotRef": "SNAP-PO410-R12",
  "policyVersion": "purchase-policy-7",
  "actor": {
    "actorId": "user-42",
    "actorType": "HUMAN",
    "onBehalfOf": null,
    "delegationRef": null
  },
  "action": {
    "stageId": "finance-review",
    "decisionId": "DEC-660",
    "decision": "APPROVE"
  },
  "before": {
    "requestState": "OPEN",
    "validApprovalsAtStage": 0
  },
  "after": {
    "requestState": "OPEN",
    "validApprovalsAtStage": 1
  },
  "authorizationContextRef": "AUTHZ-771",
  "commandId": "CMD-553",
  "correlationId": "CORR-18",
  "aggregateSequence": 18,
  "aggregateVersion": 11,
  "occurredAt": "2026-11-22T03:00:00Z"
}
```

Approval counts help explain the transition but do not replace individual decision identities. Quorum verification must rely on eligible decisions, exact revisions, and independence rules.

Identifiers in this example are server-side data. Clients must never submit a similar JSON payload to manufacture proof of approval.

### 4.2. Distinguishing identifiers

- `eventId` identifies an audit event, used for deduplication during transport.
- `commandId` identifies one meaningful command execution.
- `decisionId` identifies the business decision.
- `correlationId` links activities for tracing; it does not prove business relationships.
- `causationId` may point to the event or command that directly triggered the current event.

Never use a client-supplied correlation ID as caller identity or a decision's uniqueness key. Tracing aids and authority evidence serve different purposes.

## 5. Sourcing facts from authoritative places

Audits are trustworthy only when critical fields reflect the actual data the system used to decide.

| Fact | Source to use |
|---|---|
| Real identity | Verified authentication context |
| Tenant and object scope | Authorized context paired with scoped query data |
| Approved content | Snapshot or revision evaluated by policy |
| Applicable policy | Authoritative policy version at defined checkpoint |
| Before and after states | Data inside the change-handling transaction |
| Accepted decision | Result of handler and business policy |
| Recorded timestamp | Server clock per system convention |

Never copy `actorId`, `approvedBy`, `tenantId`, `policyPassed`, or `newState` directly from request bodies into success records.

Content like comments and reasons may still be user-entered. Separate them from system-verified facts, enforce size limits, and handle safely on display or export.

### 5.1. Proxy and service identities

If a service account acts on behalf of a person, logging only the service name may hide self-approval. Conversely, logging only the represented person obscures the account that actually called.

Retain the real identity, represented subject, meaningful delegation chain or reference, and actor type. Never log auth tokens or secret keys in place of identity evidence.

Administrative accounts also need individual identities. Avoid shared "admin" accounts that make it impossible to determine who executed an exception.

### 5.2. Persist authority basis, not just current role names

Roles and limits can change after a decision. During investigation, looking only at current configuration can yield false conclusions about past authority.

Store policy versions, authorization-decision references, and relevant attributes used. Detail should suffice for explanation without copying full directories or HR profiles into every event.

If permissions come from external sources, specify which data is pinned and which evidence is retained. A string saying "permission checked" does not reconstruct what limit someone held on which object.

## 6. Persisting success audits inside the business transaction

When backed by the same database, a common design is:

```text
Transaction:
    check permissions, state, revision, and guards
    write business decision
    update request or approval step
    write success audit
    write outbox if event propagation needed
    save idempotency result
Commit
```

If success auditing is a mandatory part of the transaction, audit write errors must roll back business changes in that transaction. Never succeed an approval while silently ignoring trail-persistence errors.

A log line written prior to commit can survive even if the transaction later rolls back. Therefore, never treat pre-commit log output as proof that a decision was accepted.

### 6.1. Shipping to a centralized audit store

Never assume concurrent writes to the business database and an external logging system are automatically atomic.

Local audits and outbox entries can be written inside the transaction, then forwarded to the central store:

```mermaid
sequenceDiagram
    participant H as Approval handler
    participant D as Business database
    participant W as Audit relay
    participant A as Audit repository

    H->>D: Begin transaction
    H->>D: Write decision and state
    H->>D: Write local audit, outbox, command result
    H->>D: Commit
    D-->>H: Commit succeeded
    W->>D: Read committed outbox
    W->>A: Send event with stable eventId
    A-->>W: Acknowledge received or already exists
```

When the central store is disrupted, the system still retains durable local trails and unsent queue items. Monitor lag, backlog, storage capacity, and rules for halting intake if operational requirements can no longer be met.

Local audits and centralized replicas carry different protection levels. If both business data and local audits are controlled by the same privileged account, independent replicas or verification anchors become important for tamper detection.

### 6.2. Blocked attempts cannot use the same rollback path

If a command is blocked and a rejection audit is inserted inside a transaction that rolls back, the rejection record disappears too.

Use an appropriate post-transaction persistence path or an explicitly designed independent mechanism:

```text
Command blocked due to invalid state or permission
    → roll back any business changes
    → record attempt trail via chosen observability path
    → return error per contract
```

Never log an out-of-scope object as if the caller had permission to view it. For unauthorized access attempts, recorded target details may need restriction, protection, or different representation from valid-action audits.

If writing the rejection trail fails, the action must still be blocked. Define policies for write failures, fallbacks, and alerts; never turn telemetry errors into reasons to allow operations.

### 6.3. Never label unknown outcomes as rejected

If connection drops at commit time, the application may not know whether the transaction committed. Never automatically record "rejected" merely because the client hit a technical error.

Reconcile using command identifiers or idempotency. Distinguish known blocks, pre-write errors, and ambiguous commit states to avoid contradictory history.

## 7. Java example: decision and audit within the same boundary

This is pseudocode in Java syntax illustrating contracts. Transaction, repository, audit, and idempotency ports require real implementations; the snippet is not a standalone runnable application.

```java
DecisionResult decide(DecisionCommand command, ActorContext actor) {
    return transactions.required(() -> {
        ApprovalRequest request = approvalRequests
                .findForUpdate(actor.tenantId(), command.requestId())
                .orElseThrow(ResourceNotFound::new);

        authorizer.requireDecisionAccess(actor, request);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "RECORD_APPROVAL_DECISION",
                command.idempotencyKey(), fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            return claim.savedDecisionResult();
        }

        request.requireVersion(command.expectedVersion());

        // View must be immutable data, holding no mutable references.
        AuditView before = request.immutableAuditView();
        long previousVersion = request.version();
        long nextSequence = request.lastAuditSequence() + 1;

        DecisionChange change = decisionPolicy.evaluate(
                request, actor, command.decision(), command.comment());

        request.apply(
                change, previousVersion + 1, nextSequence);

        decisions.insert(change.decision());

        int changed = approvalRequests.saveIfVersion(
                request, previousVersion);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        AuditEvent event = auditFactory.decisionRecorded(
                eventIds.newId(),
                claim.commandId(),
                actor,
                before,
                request.immutableAuditView(),
                change.authorizationContextRef(),
                clock.instant());

        auditRows.insert(event);
        outbox.appendAuditEvent(event.id());

        DecisionResult result = DecisionResult.from(request, change);
        commandLog.complete(claim, result);
        return result;
    });
}
```

Critical implementation conditions:

- `actor` comes from the authentication context; permissions on the exact object are verified even before the replay branch.
- `decisionPolicy` checks content, review round, permissions, limits, step, and separation of duties; never just role names.
- `AuditView` is an immutable snapshot of the exact revision and state. If it holds references to a mutating entity, "before" data can accidentally turn into "after" data.
- `saveIfVersion` executes a conditional update and returns affected row count; decision, root update, audit, outbox, and command log share the transaction.
- `auditFactory` constructs critical facts from server-side sources and actual changes; user comments are stored strictly as comments.
- `transactions.required` returns results externally only after successful commit; failures roll back transaction changes.
- All related write paths obey the same locking or concurrency-control rules. If one command emits multiple events, allocate distinct sequences under a consistent protocol.

Rejection-handling paths sit outside the transaction as designed above. Never wrap everything in one catch-all block emitting `APPROVAL_ACTION_REJECTED`, because post-commit errors or ambiguous commit states carry different meanings.

### 7.1. Replays do not create new decisions

Retrying an already completed command returns the saved result. It must never mint a new `decisionId` or write an audit claiming a second business decision.

If replays must be tracked for operations or abuse detection, emit a separate event linked to the original command. Never let "approval count" metrics climb with client retries.

Idempotency must pair with business constraints on effective decisions. Two commands using two different keys remain bound by rules on reviewers, steps, revisions, and rounds.

## 8. Event ordering and timestamps

Sorting purely by timestamp may be insufficient to reconstruct decision order. Clocks across machines can drift, two events can share timestamp resolution, or an external notice can arrive late.

Distinguish:

| Field | Meaning |
|---|---|
| `occurredAt` | Instant when an action or outcome was recorded by the authoritative source per convention |
| `recordedAt` | Instant when the system received or persisted the event |
| `aggregateSequence` | Order within the stream of a defined request or aggregate |
| `aggregateVersion` | Related business data version |
| `sourceEventTime` | Time supplied by an external source, if stored separately |

In a single-root design, the sequence counter updates alongside the root row and audit within the same transaction. All writers must follow this protocol to avoid duplicate allocations or ordering errors.

Version and sequence need not be equal. One business update may emit multiple events, while a technical change may follow different audit rules. Document scope and semantics explicitly rather than guessing from column names.

### 8.1. Late or out-of-order events

A central audit store may receive event 21 before event 20 due to relays or retries. History views should order by the defined sequence and indicate incomplete data when lag is evident.

Late external results must keep links to their execution attempt and review round. Never alter timestamps or splice them into history as if the system knew the outcome earlier.

Per-workflow sequences do not establish a global total order across all workflows system-wide. Cross-service analysis requires combining causal links, operation IDs, and clock-synchronization bounds.

### 8.2. Interpreting gaps accurately

Gaps may arise from undelivered events, query filters, pagination, retention policies, or number allocation methods. Database sequence generators can also leave gaps upon transaction rollback depending on implementation.

If a system guarantees a gapless contiguous sequence per transaction, unexplained gaps signal a need for investigation. Never conclude data was deleted solely because two non-adjacent IDs appear on a result page.

## 9. Protecting history against tampering

"Having an audit table" does not equal "audit cannot be edited".

Protective layers may include:

- Write service accounts granted only necessary operations; separate append rights from update or delete rights.
- Application update paths offering no arbitrary editing of successful history.
- Separate management of operational, read, export, and storage-admin privileges.
- Replicas or verification anchors independent of the business database when required by the threat model.
- Recording and monitoring config changes, admin actions, policy-driven purges, or data restores.
- Backups and recovery drills to avoid losing both evidence and verifiability.

Tamper resistance also depends on database, OS, and infrastructure admin privileges. State realistic guarantees rather than claiming a table is "immutable" merely because the application lacks an edit button.

### 9.1. Correcting mistakes with supplemental events

If an audit misclassifies something or a business action is legitimately reversed, append a corrective or compensating event referencing the original record.

```text
AE-100: person A records APPROVE decision for revision 12
AE-130: decision DEC-55 invalidated per workflow, referencing AE-100
AE-141: new review round opened for revision 13
```

History must distinguish "was once approved", "decision is no longer effective", and "was never approved". Never edit AE-100 into a different event to erase what occurred.

Current decision state can be computed from effective statuses of records, while source history preserves relationships across actions.

### 9.2. Hash chains alone do not create absolute proof

A hash chain can link events:

```text
digest[n] = Hash(
    deterministicEncode(event[n])
    + digest[n - 1]
)
```

If an attacker alters an event, subsequent digests no longer match trusted stored values.

However, if they can rewrite the entire history and every digest, a self-contained hash chain stored in the same location can be recomputed. Truncating the tail is also hard to detect without an independent anchor showing how far history had progressed.

Independent verification anchors, append/WORM-restricted storage, MACs, or signatures with proper key management can be used. Choice depends on threat model and operational requirements.

Requirements to define if implementing cryptographic verification:

1. Canonical data serialization before hashing or signing.
2. Chain scope: per tenant, workflow, or specific partition.
3. Ordering and handling of concurrent writes.
4. Genesis anchor, checkpoints, and where they are stored independently.
5. Key usage permissions, rotation, and historical verification.
6. Detecting missing events, tail truncation, or full-partition swaps.
7. Procedures when verification mismatches occur.

Never invent a custom signature protocol by arbitrarily concatenating strings. A valid hash or signature proves certain integrity and signing-origin properties; it does not prove the user held business authority or that recorded content was truthful.

## 10. Protecting audit data and access permissions

Audits can contain identities, transaction amounts, authorization bases, and sensitive content. An audit store easily becomes a data-exfiltration path bypassing primary app controls if guarded solely by a broad "view logs" role.

Enforce authorization by tenant, object, and data category. Someone allowed to view history for their own team's requests is not automatically allowed to view company-wide history.

Queries can be scoped:

```sql
SELECT event_id,
       event_type,
       aggregate_sequence,
       occurred_at,
       actor_id,
       outcome
FROM approval_audit
WHERE tenant_id = :authorized_tenant_id
  AND approval_request_id = :authorized_request_id
  AND aggregate_sequence > :after_sequence
ORDER BY aggregate_sequence;
```

Values prefixed with `authorized_` indicate server-verified scope. The query itself does not replace checking permission to view that specific object's history.

### 10.1. Retaining sufficient evidence while limiting data duplication

References to protected snapshots can avoid repeating full beneficiary details in every event. However, references are useful only while snapshots remain accessible under retention policies and cannot be silently mutated.

A design must coordinate retention periods across audits, decisions, snapshots, policy versions, and delegation bases. Keeping events long-term while purging all data needed to interpret them strips history of investigative value.

Never log tokens, passwords, secret keys, or full auth headers. For network addresses, devices, and personal data, collect only what serves defined purposes and protect it under applicable policies.

Retention durations are a system data-design choice driven by organizational requirements and applicability scope, not a single universal number across all workflows.

### 10.2. User content and data exports

Comments or reasons may contain newlines, delimiters, or content misleading readers into seeing a fake event. Use structured fields and safe rendering; never build log lines by concatenating unbounded raw input.

When exporting history, enforce the same permission scope and output-format safety controls. Read API access does not automatically permit bulk exports or retrieving every sensitive field.

For asynchronous export jobs, distinguish export request, successful file generation, and file download. Never log "history downloaded" merely because a user clicked generate report.

## 11. Reconciliation and abuse-signal detection

Audits must be inspected and used, not merely stored.

Reconciliation checks include:

| Check | Anomalies detectable |
|---|---|
| Current state vs. effective decisions | Objects marked approved lacking sufficient qualifying decisions |
| Approved revision vs. executed content | Applying old decisions to edited prices or payees |
| Decisions vs. authority and policy bases | Wrong limits, improper delegations, broken separation of duties |
| Local audit vs. central replica | Missing events, delivery lag, or mismatched records |
| Execution-requested events vs. execution outcomes | Commands sent without outcomes, or outcomes lacking authorization basis |
| Admin history vs. state changes | Direct edits or untracked exception usage |

Reconciliation must account for transport latency and valid flows. An event not yet appearing in a central store within a brief window does not itself prove fraud.

### 11.1. Signals worth reviewing

- One person repeatedly attempting to approve records they created.
- Frequent changes to payee or amount right around approval time.
- Creating, canceling, then resubmitting to swap assignees.
- Multiple near-simultaneous decisions through a shared account.
- Permissions or limits raised right before a decision and restored afterward.
- Frequent administrative exceptions on the same group of objects.
- Execution actions lacking a matching approval basis chain.
- Accessing or exporting large history volumes outside normal usage patterns.

These are investigative signals, not automated verdicts. Weigh them against job roles, batch operations, and permitted context.

### 11.2. Reconstruction does not mean re-execution

History reconstruction tools may read events to display timelines or compare states. Never re-send payment commands, grant permissions, or send notifications merely because history is being read or replayed for investigation.

If the system uses events to rebuild projections, isolate replay paths from consumers that execute business side effects. Audit data is an analytical basis; permission to execute a new action must still pass through its own workflow.

## 12. Testing audit correctness

### 12.1. Scenario matrix

| Scenario | Outcome to verify |
|---|---|
| Eligible person records a decision | Decision and audit share context, exact revision, and state |
| Single decision short of quorum | Never records that the whole request was approved |
| Creator attempts self-approval against policy | No success decision; rejection trail recorded per design |
| Client spoofs `actorId` or `approvedBy` | Audit still captures identity from authoritative auth source |
| Approving via delegation | Distinguishes actual actor, represented party, and basis |
| Content edited post-approval via valid flow | New revision and decision invalidation/supersession link recorded |
| Two people decide concurrently | No lost events, no duplicate sequences within promised scope |
| Retry exact command after lost response | Does not create extra decision or duplicate business audit |
| Same key with altered command content | Not mistaken for a successful replay |
| Error writing mandatory audit in transaction | Rolls back corresponding business changes |
| Transaction rolls back after preparing event | No success audit appears as a committed transaction |
| Central store temporarily unavailable | Local trails and queue remain intact, trackable and retryable |
| Relay redelivers same event | Receiver handles by eventId, never duplicates meaningful history |
| Another tenant queries or exports history | Receives no out-of-scope data |
| User injects newlines into comment | Cannot forge fake events or corrupt structured history views |
| Only disbursement-requested event exists | Not displayed as disbursement confirmed |

### 12.2. Injecting faults at critical boundaries

Run integration tests at these points:

1. After writing decision but before writing audit.
2. After writing audit but before updating outbox or idempotency result.
3. After commit but before returning response.
4. After central store receives event but before relay marks delivered.
5. When rejection-trail persistence fails.
6. When external callbacks arrive late or replay.
7. When an export job is interrupted after being requested before finishing.

Expected outcomes must cover business data, local audit, central replica, and API responses. Merely asserting a log line contains "approve" is insufficient verification.

Transaction and concurrency tests require storage environments with matching behavior. Mocks may help check event formatting, but usually cannot prove atomicity or ordering across concurrent transactions.

### 12.3. Testing tamper detection

If the design includes integrity verification, test the exact scope of claimed guarantees:

- Modifying content of a checkpointed event.
- Altering tenant, requestId, revision, or actor in an event.
- Deleting an event mid-stream.
- Truncating the tail past a recorded independent checkpoint.
- Replaying old events into another stream.
- Recomputing hashes after editing data without rights to update independent anchors or protected keys.
- Rotating keys and verifying older history per policy.
- Restoring from backup and verifying links against retained checkpoints.

A hash-chain test proves only the tested scope. If an attacker can alter both data and all trust anchors, acknowledge that limitation in the threat model.

### 12.4. Testing reconstruction

Pick a multi-round record and have the history tool explain:

```text
Round 1:
    revision 4 submitted
    person A approved
    person B rejected
    round closed

Round 2:
    revision 5 submitted per defined policy
    person A and person C approved with valid eligibility
    request transitioned to APPROVED
    post-approval action requested
    execution outcome confirmed
```

The tool must not pull round 1's decision to satisfy round 2's headcount. Nor may it conflate "execution requested" with "execution confirmed".

Opening history or re-running reports must never trigger additional business side effects.

## 13. Applied exercise

Design auditing for a two-tier payment approval workflow supporting delegation and resubmission after content edits.

1. List required events from request creation through execution confirmation.
2. Design minimal schemas for a decision, a blocked attempt, and a reassignment.
3. Identify fields that must come from the server versus user-supplied content.
4. Show how content, review rounds, policies, decisions, and post-approval actions link together.
5. Draw transaction boundaries for success audits and paths for rejection trails.
6. Define retry handling, ordering within a workflow, and relay event redelivery.
7. Choose permissions for reading, writing, exporting, and administering audit data.
8. Identify tamper-detection mechanisms along with privileges an attacker could still abuse to bypass them.
9. Write one test case for response loss after commit and one case detecting approval against a stale revision.

A valuable approval audit must verify both valid decisions and blocked abuse paths. It must bind the exact actor, content, and authority to the recorded outcome while preserving consistency and explainability across retries, policy updates, and asynchronous processing.
