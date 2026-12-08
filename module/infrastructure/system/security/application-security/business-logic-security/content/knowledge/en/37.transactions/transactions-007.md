# Transaction auditability

## 1. What is transaction auditability?

Transaction auditability is the ability to reconstruct and verify a business change: who initiated it, who executed it, which object it affected, based on which permissions and approvals, what changed, and what evidence proves the result was durably recorded.

In a refund system, the question is not merely "is there a refund log line?". You must determine:

- Which tenant and principal did the request come from?
- Was the refund intent approved for the exact amount and exact version?
- Which state did the transaction transition from and to?
- Was that accepting an execution request or did the provider actually complete the refund?
- Did retries create additional effects or merely return the old result?
- If an incident occurred, do business data, audit records, and external systems match?

Auditability helps detect bypassed approvals, unauthorized price tampering, unauthorized operations, and duplicate requests. However, auditing does not replace prevention: a complete history of two erroneous refunds is still a business violation.

## 2. Distinguishing operational logs, audits, and commit evidence

| Data type | Primary purpose | Limitations |
|---|---|---|
| Operational logs | Diagnose exceptions, latency, connectivity, and deployment errors | Can be sampled, dropped, or written before transaction completion |
| Traces | Link processing steps across a distributed flow | Do not prove business commit or unmutated data |
| Business audit | Record meaningful actions, decisions, and changes | Must be properly tied to real data, access-controlled, and lifecycle-managed |
| Business data / transaction ledger | Source of truth for state and effects per design | Does not necessarily hold full context of who, why, and on what evidence |
| Database transaction info | Assist analyzing commits, rollbacks, or change streams | Product-dependent; does not replace authorization context and business intent |

Example:

```text
10:00:01 application: refund succeeded
10:00:02 database: transaction aborted due to constraint error
```

If the log line was written before commit, that message does not prove the internal refund succeeded. Conversely, a transaction may have committed yet post-commit logs were lost due to a process crash.

The design must specify what evidence proves a change committed, what only records an attempt, and when an outcome remains uncertain.

## 3. Deriving audit questions from business invariants

Start from the rules needing protection and determine verification data, rather than collecting entire requests out of habit.

| Invariant | Evidence to link |
|---|---|
| Never exceed allowed refund amount | Intent, amount, currency, applicable limit, and recorded transactions |
| Never bypass approvals | Approval identifier, approved intent version, approver, and active validity conditions |
| No cross-tenant or unauthorized actions | Tenant, effective principal, target object, and authorization decision |
| No out-of-order state transitions | Before/after state, object version, and action name |
| No duplicate effects | Stable operation, business intent, attempts, and corresponding outcomes |
| No false success reporting | Audit committed alongside data or explicit external outcome evidence |

Not every piece of evidence has to be copied in full into one audit row. References to versioned approval records or policies can be stored instead, provided those references remain accessible and verifiable for the required retention window.

An approval ID pointing to a mutable record without history is insufficient to prove what content was approved earlier. Store versions or a minimal snapshot of meaningful information.

## 4. Identifier model for connecting pieces of evidence

### 4.1. Never use one ID for every concept

| Identifier | Scope and meaning |
|---|---|
| `request_id` or `attempt_id` | One receipt or processing attempt of a request |
| `operation_id` | One stable execution intent across retries of the same business action |
| `event_id` | One specific audit event or business event |
| `transaction_group_id` | Group of changes the application expects to commit in one transaction |
| `aggregate_id`, `aggregate_version` | Business object and version tied to the state transition |
| `causation_id` | Direct event or command causing the current event |
| `correlation_id` | Broader linkage, e.g., multiple operations of an order workflow |
| `provider_reference` | Identifier for querying outcomes at an external system |

One operation can have multiple attempts and multiple events. Therefore, do not place a unique constraint on `operation_id` in the audit table if the business needs to record acceptance, execution, and outcome confirmation for the same operation.

Internal database transaction IDs can help during investigations, but never assume they are globally unique business identifiers, permanent, or unique across all restores. Their semantics depend on the database and operations.

An application-assigned `transaction_group_id` also only expresses the grouping linked by the application. On its own, it does not prove statements truly shared a connection or committed together; real proof lies in the actual transaction boundary.

### 4.2. Preserving trusted principal identities

Audits must distinguish the initiator from the executing actor. An employee creating a command executed later by a worker must not be recorded simply as "worker decided to refund".

Fields that may be needed:

```text
tenant_id
initiated_by_actor_id
effective_actor_type / effective_actor_id
service_identity
delegation or impersonation reference if applicable
authorization_decision_id
policy_version
approval_reference and approval_version
```

These values must come from trusted authentication, authorization, and server data contexts. Never take `actor_id` or `approved_by` from a client request as evidence of executor or approver.

IP and User-Agent can assist investigation but are not reliable identities. Behind reverse proxies, trust forwarding headers only per trusted proxy source configuration.

## 5. Audits of applied changes must share the transaction

When business changes and audits live in the same database, a straightforward design is writing both in the same transaction:

```text
BEGIN
  claim rights for operation
  lock/verify object, permissions, and approval
  perform conditional state transition
  INSERT audit describing that exact state transition
  record idempotency outcome or operation linkage
COMMIT
```

If inserting a mandatory audit fails, the transaction must abort per that action's policy. If the business change rolls back, the event describing the applied change rolls back too.

The record is inserted before `COMMIT`, yet only becomes durable proof of the change when the shared transaction commits. Thus, never record "commit happened at this moment" using a timestamp taken before commit.

Conditions for this guarantee must be verified:

- Both audit and business data use the exact same actual transaction.
- No unexpected autocommit connections or independent transactions exist.
- Exceptions while writing audit are never swallowed to allow committing without audit.
- Audits describe outcomes from real mutations, not merely echoing client requests.

### 5.1. Why not write success audits in an independent transaction?

```text
Transaction A: mutates business data, uncommitted
Transaction B: writes "succeeded" and commits independently
Transaction A: fails and rolls back
```

The audit remains while the state it claims does not exist. Conversely, committing business data and then opening a transaction to write the audit leaves a gap if the process crashes between the two steps.

For critical actions, atomic auditing or a guaranteed change-capture mechanism paired with proper reconciliation workflows is required. Simple post-commit logging does not close this gap.

## 6. Rejected attempts and rolled-back transactions need a separate evidence channel

If audits are written inside the same transaction, rollback cancels those audits as well. That is right for "applied change" events, yet insufficient for preserving every unauthorized attempt.

Distinguish evidence types:

| Event | What it asserts |
|---|---|
| `REQUEST_RECEIVED` | The system observed a request submission |
| `AUTHORIZATION_DENIED` | Authorization decision denied per recorded context |
| `TRANSACTION_ABORT_OBSERVED` | Evidence exists that the transaction aborted, with defined scope |
| `TRANSACTION_OUTCOME_UNCERTAIN` | Uncertain whether the original transaction committed |
| State transition events, e.g., `REFUND_EXECUTION_REQUESTED` | Corresponding change was durably applied when stored in the same transaction |
| `PROVIDER_RESULT_CONFIRMED` | Outcome evidence received from recipient, with linked identifier |

Rejected attempts can be recorded via a security channel or separate transaction because there are no business mutations to commit together. Content must accurately reflect rejection or observation, never claiming a business change succeeded.

If a request mutates data first and then discovers missing permissions, writing a rejection audit does not replace rolling back those mutations. Design permission checks and transaction boundaries properly from the start.

With process crashes or network outages, the application will not always observe every final outcome. Database data, operations, and reconciliation workflows may be needed to supplement evidence. Never claim a log line alone proves every transaction was covered.

## 7. Minimal audit schema for state transitions

The PostgreSQL example below illustrates an audit table for business changes applied within a shared transaction:

```sql
CREATE TABLE business_audit_events (
    event_id                UUID         PRIMARY KEY,
    tenant_id               UUID         NOT NULL,
    operation_id            UUID         NOT NULL,
    attempt_id              UUID         NOT NULL,
    transaction_group_id    UUID         NOT NULL,
    event_type              VARCHAR(100) NOT NULL,
    schema_version          SMALLINT     NOT NULL,
    aggregate_type          VARCHAR(64)  NOT NULL,
    aggregate_id            UUID         NOT NULL,
    aggregate_version       BIGINT       NOT NULL,
    effective_actor_type    VARCHAR(20)  NOT NULL,
    effective_actor_id      UUID         NOT NULL,
    initiated_by_actor_id   UUID,
    authorization_context   JSONB        NOT NULL,
    reason_code             VARCHAR(100),
    before_snapshot         JSONB,
    after_snapshot          JSONB        NOT NULL,
    recorded_at             TIMESTAMPTZ  NOT NULL DEFAULT clock_timestamp(),

    CHECK (schema_version > 0),
    CHECK (aggregate_version >= 0),
    CHECK (effective_actor_type IN ('USER', 'SERVICE')),
    CHECK (jsonb_typeof(authorization_context) = 'object'),
    CHECK (
        before_snapshot IS NULL
        OR jsonb_typeof(before_snapshot) = 'object'
    ),
    CHECK (jsonb_typeof(after_snapshot) = 'object'),

    UNIQUE (
        tenant_id,
        aggregate_type,
        aggregate_id,
        aggregate_version,
        event_type
    )
);

CREATE INDEX business_audit_operation_idx
    ON business_audit_events (tenant_id, operation_id);

CREATE INDEX business_audit_aggregate_idx
    ON business_audit_events (
        tenant_id, aggregate_type, aggregate_id, aggregate_version
    );
```

The unique constraint in the example expresses the policy "one event of the same type per object version". If a version requires multiple events of the same type, adjust identifiers and constraints to match the real model; do not force this example onto every business domain.

`recorded_at` is when the audit insert statement evaluated the database clock, not when commit was confirmed. Do not use it to prove absolute commit ordering across concurrent transactions.

`before_snapshot` and `after_snapshot` are intentionally selected fields, not entire entities. Never place passwords, tokens, payment secrets, or unnecessary personal data into the JSON.

The example avoids cascading-delete foreign keys from business objects to audits. If deleting an order wipes all related evidence, audit retention periods can be violated. Design explicit references and deletion policies rather than relying on ORM defaults.

Schema alone does not guarantee data is immutable, accurate, or well-authorized. Those guarantees require corresponding write mechanics, database permissions, and operations.

## 8. Recording before/after from real data, not guesses

An event recording only "order modified" is usually insufficient for auditing. Conversely, dumping whole objects can leak data and create brittle dependencies.

Select changes tied to invariants, for instance:

```json
{
  "event_type": "REFUND_EXECUTION_REQUESTED",
  "aggregate_version": 8,
  "before": {
    "state": "APPROVED",
    "intent_version": 7
  },
  "after": {
    "state": "EXECUTION_PENDING",
    "intent_version": 8,
    "amount_minor": 150000,
    "currency": "VND"
  },
  "authorization": {
    "decision_reference": "decision-52",
    "approval_reference": "approval-18",
    "approved_intent_version": 7
  }
}
```

This is an abbreviated representation of event content, not every column in the schema. It describes accepting the refund execution intent, not yet claiming the provider completed the refund.

Before-values must come from a locked or properly concurrency-controlled data version. After-values must reflect actual update outcomes, such as from `UPDATE ... RETURNING` or data confirmed within the same transaction.

Do not read before-state from cache while updating a different database version and log both as a verified before/after pair. If optimistic locking reports zero updated rows, never write an audit as if the state transition occurred.

For creation events, a before-snapshot can be omitted. For large payloads, store a change set or immutable version reference, provided auditors can understand what changed and retrieve required evidence.

## 9. Java pseudocode: audit and outbox in the same transaction

```java
AcceptedOperation requestRefundExecution(Command command, AuthContext auth) {
    return transactions.runAndCommit(() -> {
        TrustedScope scope = scopes.fromAuthenticatedContext(auth);
        Claim claim = idempotency.claimOrFind(scope, command);

        if (claim.hasCompletedResult()) {
            authorization.requireCanReadOperation(auth, claim.operationId());
            return claim.acceptedOperation();
        }

        RefundIntent before = intents.findForUpdate(
            scope.tenantId(), command.intentId()
        );
        authorization.requireCanExecute(auth, before);
        ApprovalEvidence approval = approvals.requireMatching(before);
        refunds.requireBusinessInvariants(before);

        OperationId operationId = claim.operationId();
        RefundIntent after = intents.moveToExecutionPending(
            before, operationId
        );

        AuditEvent event = auditFactory.refundExecutionRequested(
            operationId, claim.attemptId(), auth, approval, before, after
        );
        audit.insertInSameTransaction(event);
        outbox.insertInSameTransaction(event.toExecutionMessage());

        AcceptedOperation accepted = AcceptedOperation.of(operationId);
        idempotency.completeAcceptance(claim, accepted);
        return accepted;
    });
}
```

This is pseudocode illustrating boundaries. `claimOrFind` must check scope, fingerprint, claiming permissions, and in-progress states per contract; never return a result merely because a key matched. Write operations must share the same real transaction.

`runAndCommit` returns results to the HTTP layer only after successful commit. If it is unknown whether commit succeeded, query the operation rather than creating a new execution intent.

Audit here proves transitioning to `EXECUTION_PENDING` upon transaction commit. Execution workers and external outcome confirmations will produce separate events, such as transitioning to `SUCCEEDED` with a reconciled `provider_reference`.

Do not catch audit insertion errors and continue committing a change requiring mandatory auditing. Also do not blindly use `ON CONFLICT DO NOTHING` to mask duplicate event errors: a duplicate caused by wrong identity or stale version may be a bug requiring transaction abort and investigation.

## 10. Retries, replays, and duplicate events

### 10.1. One business action, multiple attempts

Suppose an operation committed yet the client missed the response:

```text
attempt-1 -> operation-42 -> commits transition + audit event-81
attempt-2 -> operation-42 -> reads old result, no new transition
```

The retry may warrant an observability trace like "replayed result", without creating another event claiming the same business change happened again.

If every retry emits a new `REFUND_EXECUTION_REQUESTED` without distinguishing replays, auditors can miscount execution frequency. Conversely, counting only HTTP requests to infer transaction counts is equally inaccurate.

When a transaction genuinely rolls back before commit, events created in that transaction do not durably exist. A later execution can create a new event; what must stay stable is the operation identity and meaning of the committed transition, not forcing a never-committed event ID at all costs.

### 10.2. Event transport can routinely repeat

An outbox worker can send an event and crash before marking it sent. Redelivery next time is expected recovery behavior, not necessarily two business occurrences.

When exporting to a search store or centralized audit system:

- Preserve the source `event_id` across redeliveries.
- Consumers deduplicate using event identity and appropriate source.
- If a consumer updates a projection in its own database, tie the received marker with that update in the same transaction when possible.
- Store source and schema version so old payloads are never misinterpreted under newer structures.

"Received two copies of an event" differs from "two refund transactions occurred". Likewise, a consumer keeping only one copy does not prove the producer did not create duplicate external effects. Reconcile both business data and recipient-side identifiers.

### 10.3. Ordering cannot be inferred from timestamps alone

Delayed events, clock skew across services, or transactions holding locks for long periods can make timestamp order differ from receipt or commit order.

Use `aggregate_version` to trace state transitions of the same object when the model ensures monotonic version increments. Use causal relationships and message identifiers to link cross-service steps. Never impose a global total order based solely on application clocks.

If using database commit metadata or change-data-capture to supplement ordering, understand its scope and semantics. It does not automatically supply approval reasons or business identities omitted at the source.

## 11. Protecting audits from tampering and forgery

### 11.1. Append-only is a policy that must be enforced

A table named `audit_events` can still be modified or deleted if the application account holds those privileges. Protective layers can include:

- Separating insert privileges from read and administrative privileges.
- Restricting update/delete for routine audit-writing roles.
- Separately controlling retention and migration jobs.
- Storing copies or checkpoints in another privilege domain when tamper-resistance requires it.
- Auditing changes to configuration, database permissions, and related administrative actions.

Application-level append-only permissions do not stop a database administrator with full database privileges from altering data. Clearly specify which actors are trusted and which classes of tampering the design can detect.

Database audit triggers can cover update paths missed by applications, yet usually lack full end-user identity, approvals, or business reasons. Context passed into the database must be set and cleared cleanly, especially with connection pools.

Never assume triggers or ORM listeners automatically capture full business semantics. One flush can emit multiple SQL statements for a single action, while one action can also mutate multiple objects; design the appropriate event granularity.

### 11.2. Hash chains and signatures have bounded guarantees

A hash chain can link events together:

```text
hash_n = H(hash_(n-1) || canonical(event_n))
```

The design must specify canonical serialization, algorithm versioning, chain scope, and synchronization when multiple writers append concurrently. Identifiers, tenants, changed content, and critical context must be covered accurately, not just hashing an easily replaceable message string.

If an attacker can alter the whole chain and recompute every hash, a chain residing entirely within the same privilege domain is insufficient for detection. Truncating the tail of the chain can also go undetected without count verification markers or external checkpoints.

Signatures or independently stored checkpoints increase tamper detection, yet require key protection, key versioning, and sufficient evidence retention. They do not prove initial input data was truthful if the writer is permitted to sign a false event.

Hashes and signatures protect integrity under a trust model; they do not encrypt sensitive data and do not replace business authorization checks.

## 12. Sensitive data and audit read access

Audits can contain financial histories, staff identities, customer objects, and security context. Audit read access must be protected as a sensitive function, not a support endpoint accessible to any authenticated user.

Common requirements:

- Tenant isolation across all queries and export paths.
- Role-based and object/scope-based permission checks.
- Limiting returned fields to the intended purpose.
- Parameterized queries, pagination, and volume limits.
- Recording access or exports of sensitive data per policy.
- Controlling retention periods and who can execute deletions per workflow.

Never store raw `Authorization` headers, cookies, passwords, API keys, raw nonces, or secret payment data in audits. When request linkage is needed, use internal identifiers or appropriate derivations instead of retaining full transport secrets.

User-entered reasons or notes must be treated as untrusted data. Enforce length limits, store structurally, and render safely to avoid corrupting log structure or injecting dangerous content into audit viewers.

Masking data in the UI does not erase stored raw data. Minimize at the source and review search replicas, exports, backups, and observability systems as well.

## 13. Reconciling audits with business data

### 13.1. Finding critical changes missing audits

For example, if the system has a `refund_operations` table with durable acceptance states, you can check for missing acceptance events:

```sql
SELECT operation.tenant_id,
       operation.operation_id
FROM refund_operations AS operation
WHERE operation.acceptance_state = 'ACCEPTED'
  AND NOT EXISTS (
      SELECT 1
      FROM business_audit_events AS audit
      WHERE audit.tenant_id = operation.tenant_id
        AND audit.operation_id = operation.operation_id
        AND audit.event_type = 'REFUND_EXECUTION_REQUESTED'
  );
```

The operations table here is an illustrative model, not fully defined by the audit schema above. This query only detects one missing type of evidence, without verifying content, permissions, versions, or external effects.

Reconciliation predicates must account for retention periods, cold-archived data, and deletion rules. Never flag an audit legitimately moved to cold storage as "data loss" merely because it was absent from the active table.

### 13.2. Finding audits inconsistent with real data

Also check for cases such as:

- Audit claims a state transition without a corresponding operation or business history.
- Amount/currency in audit differs from transaction data tied to the same intent.
- Approved intent version mismatches the applied version.
- One operation has multiple conflicting terminal outcomes.
- Provider reference points to an outcome with a different amount or recipient.
- Object version sequence has gaps or invalid transitions per the state machine.

Do not use current state to claim all past audit states must match it. An intent moving from `EXECUTION_PENDING` to `SUCCEEDED` is normal. Reconcile using history, versions, and causality.

Audits should also not be treated as a financial ledger merely because they carry an amount field. Actual monetary totals must reconcile against transaction sources designated as authoritative; audit projections may lag or require rebuilding.

### 13.3. Never fix discrepancies by deleting evidence

When inconsistencies surface, retain the original event and append an adjustment/reconciliation event with proper reasoning and references. If business data needs correcting, apply permissions, approvals, and compensating commands per rules.

Never delete an event just to make a discrepancy report clean. Administrative changes must leave a trail of actor, evidence, and conclusion; never pretend the original transaction happened differently.

## 14. Uncertain commits, rollbacks, and incident recovery

### 14.1. Lost commit confirmation

If the application loses connection at commit, an error log line does not suffice to assert rollback. Query the operation, business data, and committed audit on an authoritative source.

If audit and business data were written in the same transaction, their committed presence is evidence for that corresponding internal change. Never infer from an "accepted" audit that the external provider already completed the refund.

Do not read a lagging replica and conclude both business data and audit do not exist. While outcomes remain unknown, keep the operation in a status-resolution workflow; never authorize new execution solely because logs are missing.

### 14.2. Audit sink temporarily unavailable

If the internal audit table committed with business data and the outbox retains the event, the system can re-forward when the centralized store recovers, within capacity limits and operational policies.

If mandatory auditing fails to write at an atomic boundary, the action must abort or defer per policy. Never apply a blanket "ignore all logging errors" rule to mandatory business evidence.

Conversely, a non-essential telemetry failure does not automatically mean the transaction must roll back. Clearly distinguish mandatory evidence from observational telemetry to avoid arbitrary decisions in catch blocks.

### 14.3. Multi-store backup and restore

Restoring a database to an earlier point can drop newer audits and operations, while an exported audit store or external provider still retains events/outcomes past that point.

Reconcile using stable identifiers and recovery points. Never treat an event in an external store as fake merely because a newly restored database lacks the corresponding record; also never blindly replay every external event into new effects.

Recovery procedures must establish which source holds authoritative freshness for each type of evidence. Preserve schemas, policy versions, verification keys, and references needed to read historical records post-restore.

## 15. Covering every business mutation path

A well-audited single endpoint does not ensure system-wide auditability. The same data can be mutated by:

- User APIs and admin APIs.
- Workers, scheduled jobs, and message consumers.
- Customer support tools.
- Data imports and bulk edit features.
- Migration scripts or operational SQL commands.

Identify every path allowed to mutate sensitive objects and how principal, reason, version, and outcome are recorded on each path. Never allow support tools to bypass approval requirements merely because they avoid the public API.

For bulk changes, a single "updated 10,000 records" event may be insufficient to find effects on a specific object. Use a batch record linked to lists or detailed per-item events depending on scale and verification needs.

Operational script audits require trusted execution identities and change references. An arbitrary `reason` like "fix data" fails to explain why the operation was authorized and what it altered.

## 16. Testing atomicity and fidelity

### 16.1. Testing failures at transaction boundaries

| Fault injection point | Result to verify |
|---|---|
| After business mutation, before audit insert | If transaction aborts, no partial durable business change remains |
| Audit insert fails | Action requiring mandatory audit does not commit without evidence |
| After audit insert, before commit | On rollback, the applied-change event does not durably persist either |
| After commit, before response | Retry does not create extra state transitions or phantom business events |
| After commit, before outbox dispatch | Can be forwarded from outbox when process recovers |
| After sending event, before marking sent | Consumer handles duplicates without doubling business meaning |

Read results via an independent connection or context after the transaction completes. An entity remaining in memory does not prove data committed or rolled back.

### 16.2. Testing content and context

Attempt requests altering `tenant_id`, `actor_id`, approver, amount, and currency in client-controllable fields. Audits must reflect authenticated identities, server decisions, and real mutations; never copy forged values verbatim into trusted evidence fields.

Test optimistic locking failures, stale cache data, and concurrent permission/approval changes. Never emit a success audit for a state transition that updated zero rows or relied on an intent differing from the approved version.

### 16.3. Testing concurrency and retries

Send the same request over multiple connections with one idempotency key, then send a different key for the same business intent. Verify actual effect counts, state transition events, attempts, and operation linkages.

Expectations are not merely "no duplicate event IDs". A system can generate two distinct event IDs for two invalid effects; tests must catch this via business invariants.

### 16.4. Testing evidence protection

Attempt updating/deleting audits using application accounts, cross-tenant reads/exports, submitting notes with special characters, and using accounts lacking permission to view sensitive fields.

If hash chains or signatures exist, attempt altering content, reordering, deleting from the middle, and truncating the tail. Verify detection using actually deployed checkpoints, not merely asserting the hash function outputs a digest.

Also test retention, cold-storage archiving, backup restoration, and reading events with older schemas. Evidence must remain usable across its entire lifecycle, not just right after creation.

## 17. Metrics and investigation workflow

Useful signals include mandatory audit write failures, outbox dispatch latency, duplicate event counts at consumers, reconciliation discrepancies, and duration of operations with unresolved outcomes. Track audit coverage across critical state transitions rather than merely counting total log volume.

Never use event IDs, operation IDs, or user IDs as unbounded metric labels. Keep detailed identifiers in search channels protected by appropriate access controls.

When investigating a transaction:

1. Identify tenant, business intent, and operation from trusted sources.
2. Gather attempts and separate new executions from result replays.
3. Reconstruct the state sequence via versions and causality.
4. Check effective principal, delegation, applicable policies, and approvals.
5. Reconcile audits against business data, outbox/inbox, and recipient outcomes.
6. Classify what is proven, what conflicts, and what remains uncertain.
7. If adjustments are needed, record decisions and execute authorized correction/compensation operations.

Never conclude "no activity occurred" from a single empty log search. Logs may be sampled, events may await forwarding, data may have moved to archival storage, or queries may lack scope.

## 18. Self-check questions

1. Which events prove a change committed, and which only record an attempt?
2. Do the audit and business data genuinely share a transaction, or are they merely called inside the same method?
3. When a mandatory audit fails to write, can the business action still commit?
4. How are multiple attempts and multiple events linked to a single operation?
5. Does the audit distinguish accepting a refund from a refund confirmed by the provider?
6. From which sources do principal, approval, version, and before/after data originate?
7. Who can read, edit, delete, or export evidence, and which classes of tampering does the design detect?
8. After retries, duplicate event emissions, retention, or backup restores, can business invariants still be verified?

Transaction auditability requires evidence with accurate semantics, trusted identities, and alignment with real commit boundaries. When audits are written atomically, linked across processing steps, and protected throughout their entire lifecycle, the system can verify permissions, approvals, states, and business effects rather than relying on fragmented log messages.
