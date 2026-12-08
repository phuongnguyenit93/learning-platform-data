# Transition audit event — Audit trail for state transitions

## 1. What does auditing a state transition answer?

In a business workflow, a `status` field only tells where an object currently stands. It does not explain who brought the object there, under what authority, with what data, or whether mandatory steps were skipped.

A **transition audit event** is a structured record of a business object's state transition, including the acting identity, before/after states, and decision context. In this lesson, the name `TRANSITION_COMMITTED` denotes an event for a state transition persisted successfully alongside the business transaction. Rejected requests and technical errors have separate event types.

This lesson belongs to the **State Transitions** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is protecting business rules against approval bypasses, price tampering, unauthorized actions, and duplicate requests; audits support detecting, investigating, and reconciling those behaviors.

The running example is a purchase order approval workflow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: SUBMIT
    PENDING_APPROVAL --> APPROVED: APPROVE
    PENDING_APPROVAL --> REJECTED: REJECT
    APPROVED --> CANCELLED: CANCEL_WITH_POLICY
```

Assumed rules for the example:

- Only orders in `PENDING_APPROVAL` may be approved.
- The approver must hold permissions on the exact order and exact tenant, i.e., the organizational scope owning the data.
- The order creator must not self-approve.
- The server-computed and stored total amount must lie within the approver's authorized limit.
- Any change affecting the approval decision must increment the order's version. After submission, editing prices must go through a clearly defined revision and re-approval workflow.
- A valid approval must produce exactly one canonical audit event; resending an HTTP request or redelivering a message must not create another approval.

Audits do not replace those checks. If the backend allows an unlawful `DRAFT → APPROVED` transition, a fully descriptive log entry still fails to prevent the violation.

After this lesson, learners should be able to design the event contract, place audit writes inside the proper transaction, handle retries, and distinguish state transition evidence from attack attempt evidence.

## 2. Distinguishing intent, decision, and occurred event

A single request can pass through multiple milestones. Do not lump them all into one vague event named `APPROVE_SUCCESS`.

| Milestone | Meaning | Does it prove state changed? |
| --- | --- | --- |
| `TRANSITION_ATTEMPTED` | System received intent to execute an action | No |
| `TRANSITION_DENIED` | Permissions or business rules do not allow it | No; state must remain unchanged |
| `TRANSITION_FAILED` | Processing hit a technical error and was confirmed uncommitted | No |
| `TRANSITION_COMMITTED` | Transaction containing the state change and audit committed | Yes, within the guarantees of the canonical store |
| `IDEMPOTENT_REPLAY` | Request is receiving the stored result of an already completed operation | Not a new state transition |

If connection drops right at commit time, the application may face an **unknown outcome**. Do not immediately conclude the operation failed and retry with a new key; look up or retry with the same idempotency key to determine the stored outcome.

For rejected state transitions, use fields such as `requested_action`, `requested_to_state`, `observed_state`, and `reason_code`. Do not set `to_state = APPROVED` in a way that misleads investigation tools into thinking the order was approved. Record `observed_state` only when the system actually read the object within permitted scope.

HTTP access logs answer which request reached an endpoint. Technical logs explain execution errors. Transition audits explain business changes. Domain events serve other business components. These record types can share a `correlation_id`, yet do not inherently share the same data, read permissions, or retention periods.

A domain event such as `PurchaseApproved` can also serve as an audit if its contract meets audit requirements and it is stored durably in the proper manner. Conversely, having an audit history does not turn a system into event sourcing: there may not be enough events and rules to reconstruct full state from scratch.

## 3. Four core properties of trustworthy audits

### 3.1. Bound to committed truth

In a design using a single relational database for this example, establish two invariants:

```text
State change committed
    => corresponding audit event committed in the same transaction.

Transaction rolled back
    => no TRANSITION_COMMITTED audit event exists for that operation.
```

For a single state transition of an object at a new version:

```text
Count of canonical audit events for (tenant, object type, object id, new version) = 1.
```

This invariant speaks to the canonical record, not that a message is delivered only once.

### 3.2. Obtaining identity and state from authoritative sources

The backend takes the actor from a verified authentication context; takes the tenant from a verified access scope; and takes the prior state and pricing data from server data read inside the transaction. Requests must never self-declare `actor_id`, `from_state`, `policy_version`, or an `ALLOW` outcome.

For background jobs, record the service identity and the initiating actor if delegation evidence exists. Never turn a client-set header into proof that an administrator acted. `correlation_id` aids tracing and carries no authorization value.

### 3.3. Explaining past decisions

An event containing only `actor_id` and `to_state` is hard to explain later because permissions, limits, and policies can change afterward. Store the policy version along with selected decision facts, such as total amount and the limit applied at approval time.

This context snapshot supports investigation; it does not replace actually checking permissions. A `decision = ALLOW` field written by an application does not by itself prove the authorization mechanism was correct.

### 3.4. Capable of detecting tampering and gaps

Audits must have controlled read/write permissions, reconciliation capabilities, and protections fitting the threat model. A table that the application account can arbitrarily update or delete is not independent evidence against an attacker who compromised the application.

An audit inside the same database protects transactional consistency. To prevent privileged administrators or a compromised application from altering evidence, add independent storage and controls presented in later sections.

## 4. Designing the transition audit event contract

### 4.1. Required field groups

| Group | Suggested fields | Purpose |
| --- | --- | --- |
| Event identity | `event_id`, `event_type`, `schema_version` | Identification, deduplication, and schema evolution |
| Object | `tenant_id`, `aggregate_type`, `aggregate_id` | Identifies the modified business object |
| Transition | `action`, `from_state`, `to_state` | Distinguishes business command from target state |
| Ordering | `from_version`, `to_version` | Binds the event to the data version actually changed |
| Actor | `actor_id`, `actor_type`, `executor_id` | Distinguishes accountable human/service from executing component |
| Decision | `policy_version`, `reason_code`, `decision_context` | Explains the basis for permitting the operation |
| Linkage | `command_id`, `correlation_id` | Connects operation to requests, retries, and related steps |
| Timestamps | `occurred_at`, `recorded_at` | Distinguishes server event creation time from persistence time |

Here, `aggregate` is a consistently managed business object such as a purchase order. `aggregate_id` is a stable key; display codes like `PO-2026-0042` may be included as supplements but should not replace that key.

An illustrative event:

```json
{
  "event_id": "58b5cc72-6125-41c0-8992-0d70730ae130",
  "event_type": "TRANSITION_COMMITTED",
  "schema_version": 1,
  "tenant_id": "fe05ae07-c146-484f-837a-52638ad5ada1",
  "aggregate_type": "PURCHASE_ORDER",
  "aggregate_id": "8b950f3e-d810-4db6-b7b3-8b18c730f910",
  "action": "APPROVE",
  "from_state": "PENDING_APPROVAL",
  "to_state": "APPROVED",
  "from_version": 7,
  "to_version": 8,
  "actor_id": "bb7004c9-d62c-46af-aa41-e99c45c23476",
  "actor_type": "USER",
  "executor_id": "procurement-api",
  "command_id": "218d5ed3-fc87-4861-85ac-c777027cfde2",
  "correlation_id": "req-77c818",
  "policy_version": "purchase-approval-v3",
  "reason_code": "APPROVAL_RULES_SATISFIED",
  "decision_context": {
    "amount_minor_units": 275000000,
    "currency": "VND",
    "approver_limit_minor_units": 500000000,
    "independent_approver": true
  },
  "occurred_at": "2026-11-22T03:15:12.305Z",
  "recorded_at": "2026-11-22T03:15:12.309Z"
}
```

The identifiers and timestamps above are sample data. `decision_context` uses integers in minor units of the selected currency, avoiding floating-point precision errors and unit ambiguity. Include only essential decision facts in context; never serialize the entire entity or request.

`reason_code` is a stable server-selected code. Free-form user comments, if needed, belong in a separate field with length limits and are treated as untrusted input.

### 4.2. Do not conflate different ID types

| ID | Lifecycle |
| --- | --- |
| `event_id` | One stored event; preserved across republishing |
| `command_id` | One logical operation recognized by the system; valid retries resolve to it |
| Idempotency key | Client-sent key, bound by the server to identity, action, and command content |
| Request/interaction ID | One invocation; each retry may get a new ID |
| `correlation_id` | Groups multiple processing hops belonging to the same trace flow |
| `causation_id` if present | The event or command that directly caused the current event |

One approval can have one `command_id`, one `event_id`, three retry requests, and two message deliveries. Do not count seven approvals from those numbers.

You do not have to store raw idempotency keys inside audits. You can link via `command_id` in the idempotency store; this avoids propagating a client-controlled key across multiple systems.

### 4.3. Version and timestamps serve different purposes

In the example, every modification to order data increments `version` by one. Transition events record the version immediately before and after the state change. If editing an attribute without changing state also increments version, transition history can have valid version gaps. Do not conclude an audit is missing just because you see version 8 then 10.

If you need to verify a contiguous sequence number dedicated to state transitions, design a `transition_sequence` incremented in the same transaction with a reconciliation checkpoint. Each aggregate has its own sequence; versions of two different orders do not establish a global order.

Timestamps aid chronological investigation and do not replace versions. Clocks across machines can skew; event creation time is not necessarily commit time either. In PostgreSQL, `CURRENT_TIMESTAMP` captures transaction start time, whereas `clock_timestamp()` captures wall-clock time at invocation. Neither is automatically the commit timestamp. [PostgreSQL documentation on date/time functions](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

When exchanging events, use timestamp formats with explicit time zones, such as UTC with the `Z` suffix. If adding collector receipt time, name it separately such as `ingested_at` so original timestamps are not overwritten.

## 5. Persisting state and audit in the same transaction

### 5.1. Two write patterns prone to false or missing evidence

```java
// Wrong persistence boundary if these are two independent operations.
purchaseRepository.approveAndCommit(id);
remoteAuditClient.send(approvedEvent);
```

If the process crashes after the first line, the order is approved while remote audit never received it. Reversing the order has problems too: audit reports approved while the database might roll back. `try/catch` and in-memory retries do not eliminate the process-termination window.

Simply adding an `afterCommit` callback is still insufficient to guarantee durable delivery: the process can stop after commit yet before or during the callback. A callback can wake a relay, while data to send must exist durably.

### 5.2. Canonical audit table and outbox

The PostgreSQL schema below is dedicated to successful state transitions. Never use this table to stuff rejected events using fabricated before/after states.

```sql
CREATE TABLE transition_audit_event (
    event_id          uuid PRIMARY KEY,
    schema_version    integer NOT NULL CHECK (schema_version > 0),
    tenant_id         uuid NOT NULL,
    aggregate_type    varchar(64) NOT NULL,
    aggregate_id      uuid NOT NULL,
    action            varchar(64) NOT NULL,
    from_state        varchar(64) NOT NULL,
    to_state          varchar(64) NOT NULL,
    from_version      bigint NOT NULL CHECK (from_version >= 0),
    to_version        bigint NOT NULL,
    actor_id          uuid NOT NULL,
    actor_type        varchar(16) NOT NULL,
    executor_id       varchar(128) NOT NULL,
    command_id        uuid NOT NULL,
    correlation_id    varchar(128) NOT NULL,
    policy_version    varchar(128) NOT NULL,
    reason_code       varchar(64) NOT NULL,
    decision_context  jsonb NOT NULL,
    occurred_at       timestamptz NOT NULL,
    recorded_at       timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (from_state <> to_state),
    CHECK (to_version = from_version + 1),
    UNIQUE (tenant_id, aggregate_type, aggregate_id, to_version)
);

CREATE TABLE audit_delivery_outbox (
    event_id      uuid PRIMARY KEY
                  REFERENCES transition_audit_event(event_id),
    published_at  timestamptz
);
```

The serialization contract specifies that events from the first table have `event_type = TRANSITION_COMMITTED`. Here, the outbox stores a reference to the immutable canonical record; the relay reads that event to construct the outgoing payload. Thus there are no two independent payloads that could drift apart. If storing a prebuilt payload in the outbox, build it from the same event and keep the frozen payload stable on retries.

The unique constraint prevents two audit events for the same target version in this model. It does not automatically check whether the approver held proper permissions, nor force the database to reject a state update that completely bypasses the audit table. Every write path, including batch, admin, and operational data fixes, must go through the corresponding controlled mechanism.

For data existing prior to audit deployment, define a start cutoff or approved baseline. Do not fabricate fake historical records with unverified actors and timestamps.

### 5.3. Recommended transaction flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application service
    participant D as Database
    participant R as Audit relay
    participant K as Central audit store
    C->>A: APPROVE + expectedVersion + idempotency key
    A->>D: BEGIN, read and lock order by tenant
    A->>A: Check object-level permissions
    A->>D: Claim or look up idempotency key
    alt Operation already completed
        D-->>A: Prior result and prior event_id
    else Valid new command
        A->>A: Check state, version, approver, limit
        A->>D: UPDATE order + INSERT audit + INSERT outbox
        A->>D: Save idempotency result
    end
    A->>D: COMMIT
    A-->>C: Result after transaction completes
    R->>D: Read committed outbox
    R->>K: Send event with stable event_id
    K-->>R: Acknowledge receipt
    R->>D: Mark as published
```

This applies the transactional outbox pattern: business data and event emission intent are written atomically in one place; the relay delivers after commit. The relay can still send duplicates if it sends without saving the acknowledgment. Consumers must deduplicate by event ID. [AWS Prescriptive Guidance: Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Do not call a broker or remote audit service while holding an order lock unless it belongs to a dedicated transaction protocol. An ordinary database transaction does not automatically span HTTP or brokers.

## 6. Java example: approval with auditing

The snippet below is an application service skeleton using Spring's `TransactionTemplate`; repositories and policies are illustrative contracts, not copy-pasteable complete code.

Assume `TrustedActor` is constructed from verified authentication. All repositories inside the callback share the same database and transaction manager. `PurchaseOrder` is read with a row lock; policy checks return the policy version and selected facts.

```java
public ApprovalResult approve(ApproveCommand cmd, TrustedActor actor) {
    return transactions.execute(tx -> {
        // SELECT ... WHERE tenant_id = ? AND id = ? FOR UPDATE
        PurchaseOrder order = purchases.lockByTenant(
            actor.tenantId(), cmd.orderId());

        // Current permissions on object; source state not checked yet.
        authorization.requireApprovalScope(actor, order);

        String fingerprint = fingerprints.forApproval(
            cmd.orderId(), cmd.expectedVersion());

        IdempotencyClaim claim = idempotency.claim(
            actor.tenantId(),
            actor.subjectId(),
            "APPROVE_PURCHASE",
            cmd.idempotencyKey(),
            fingerprint);

        if (claim.isCompleted()) {
            return claim.originalResult();
        }

        if (order.version() != cmd.expectedVersion()) {
            throw new StaleVersionException();
        }
        if (order.state() != PurchaseState.PENDING_APPROVAL) {
            throw new InvalidTransitionException();
        }

        // Verify creator differs from approver and server-stored amount limit.
        ApprovalDecision decision = approvalPolicy.requireAllowed(actor, order);

        long fromVersion = order.version();
        long toVersion = Math.addExact(fromVersion, 1);
        UUID eventId = UUID.randomUUID();
        Instant occurredAt = clock.instant();

        int changed = purchases.approveWhereVersionMatches(
            actor.tenantId(), order.id(), fromVersion,
            actor.subjectId(), occurredAt);

        if (changed != 1) {
            throw new ConcurrentTransitionException();
        }

        TransitionAuditEvent event = TransitionAuditEvent.approved(
            eventId,
            actor,
            order.id(),
            order.state(),
            fromVersion,
            toVersion,
            claim.commandId(),
            cmd.correlationId(),
            decision,
            occurredAt);

        auditEvents.insert(event);
        auditOutbox.enqueue(eventId);

        ApprovalResult result = new ApprovalResult(
            order.id(), PurchaseState.APPROVED, toVersion, eventId);

        idempotency.complete(claim, result);
        return result;
    });
}
```

Key contracts behind the example:

1. `lockByTenant` queries by both tenant and ID rather than loading another tenant's order and filtering in the UI. Not-found or unauthorized responses must map to replies that do not leak object existence.
2. `requireApprovalScope` checks permission to act on the order at call time, even when returning a stored result. Source-state checks sit after the replay branch so a valid retry is not rejected just because the prior execution already moved the order to `APPROVED`.
3. `claim` binds the key to tenant, actor, command type, and the fingerprint of all business-meaningful content. It enforces a unique constraint, handles cross-transaction contention, and rejects the same key with a different fingerprint. This is not an in-memory `get` then `put`.
4. When extending commands with meaningful fields such as an exception reason, the fingerprint must include that field. Never put a per-request changing correlation ID into the business fingerprint.
5. `approveWhereVersionMatches` increments version once, sets approver/timestamp, and succeeds only if state, tenant, ID, and version all match. Updated row count must be checked.
6. `TransitionAuditEvent.approved` takes the actor from `TrustedActor`, fixes target `APPROVED` and action `APPROVE`, and pulls policy/context from `ApprovalDecision`. It never uses request-supplied `from_state` or `actor_id`. `order` in the example is the snapshot prior to the SQL update.
7. Failures in updating, writing audit, writing outbox, or completing idempotency must roll back everything. Exceptions in the example are runtime exceptions and are not swallowed inside the callback. `execute` returns results externally only after the transaction completes.

The corresponding SQL update can look like:

```sql
UPDATE purchase_order
SET state = 'APPROVED',
    version = version + 1,
    approved_by = :actor_id,
    approved_at = :occurred_at
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version;
```

Row locking serializes processing on the same order; the version predicate also detects clients approving a stale view. Do not keep transactions open while waiting for users on screen.

Locking the order does not lock limits or permissions stored in other tables. The example assumes the policy is evaluated from verified permission context per consistency rules accepted by the system. If invariants require shared limits, quotas, or permission revocations to take effect atomically with approval, locks/conditional updates on those data sources or an equivalent protocol are required. Recording a policy version in an audit does not resolve data races.

## 7. Auditing rejected requests and transaction rollbacks

Suppose an order creator tries to self-approve. The backend detects the violation and throws an exception. If `TRANSITION_DENIED` were inserted in the same transaction and then rolled back, evidence of the attempt would vanish too.

Design two durable paths with distinct purposes:

- **Success path:** state, canonical audit, outbox, and idempotency result share the business transaction.
- **Rejected path:** after the business transaction finishes rolling back, an outer component records the security attempt via a separate short transaction or a pre-designed durable collection channel.

A rejected event may contain:

```json
{
  "event_type": "TRANSITION_DENIED",
  "requested_action": "APPROVE",
  "requested_to_state": "APPROVED",
  "observed_state": "PENDING_APPROVAL",
  "reason_code": "SELF_APPROVAL_FORBIDDEN",
  "correlation_id": "req-denied-01"
}
```

This only illustrates rejection content; the actual envelope still needs event ID, known identity, safe object scope, and timestamp. When a caller lacks permission on an object, do not add another tenant's state or data into logs accessible to the caller or lower-privilege systems.

Do not use an independent transaction for `TRANSITION_COMMITTED` before the business transaction commits: that record could survive even when the change is cancelled. Separate transactions fit evidence of failed attempts because the fact being recorded is **an attempt occurred**, not **state changed**.

If the rejection logging channel also fails, alert and handle per chosen availability policy. Under no circumstances may a rejected request become allowed merely because logging broke. Client responses must also never leak stack traces or errors containing collection-system secrets.

## 8. Retries, concurrency, and duplicate message delivery

### 8.1. Three distinct deduplication layers

| Layer | Problem solved | Mechanism |
| --- | --- | --- |
| HTTP/command | Client misses response and resends | Scoped idempotency key and fingerprint; return stored result |
| Aggregate/database | Two distinct commands act on the same version | Locking or optimistic concurrency; check state/version on write |
| Message/consumer | Relay or broker redelivers the same event | Preserve `event_id`; durable consumer deduplication |

A unique constraint on `event_id` does not prevent two approvals if code generates a new ID each time. Conversely, HTTP idempotency does not stop messages from being redelivered after business execution already finished.

### 8.2. Two users approving concurrently

Suppose A and B both submit commands with `expectedVersion = 7`, each using a different key:

1. A locks the order, passes checks, writes version 8 and audit event E1, and commits.
2. B waits for the lock. Reading next, B sees version 8 instead of 7 and receives a conflict.
3. Only E1 describes an effective state transition. B's attempt may have a separate conflict event.

Do not take `from_state` from an old read outside the transaction and write the audit after the update. Doing so can cause audits to narrate a state sequence that never existed.

### 8.3. Retrying after commit with lost response

The server saved version 8, E1, and the idempotency result, but the response was lost. The client retries with the same key and same content. The server checks appropriate current permissions, reads the stored result, and returns E1. It does not create E2 or increment version to 9 just to serve the retry.

If the key is reused with a different order or content, reject with a conflict. Retention for keys and results must match the business retry/replay window; key expiration must not remove the duty to check state and version.

### 8.4. Relay crashes after sending an event

The relay sends E1 to the audit store, the store accepts it, and the relay crashes before marking `published_at`. Next run, the relay resends E1. The destination store must recognize the same event ID instead of counting another approval.

If a consumer updates a projection and marks processed, put both operations inside the same consumer transaction. Marking first then updating risks losing effects; updating first then marking separately risks duplicating effects. For side effects in other systems, additional idempotency or an appropriate protocol is needed at the receiving system.

Publish ordering also needs design: multiple relays can deliver version 9 before version 8. Partition by aggregate to preserve order or have consumers detect, buffer, and recover out-of-order events. Never rely solely on timestamps to infer causal order.

An outbox solves atomicity between data writes and send-intent writes at the source; it does not automatically deliver "exactly once" semantics across every database, broker, and service.

## 9. Protecting audits against tampering and data exposure

### 9.1. Storage role-based permissions

Design permissions for specific functions:

- Business runtime accounts have permission to insert required events, without arbitrary update/delete permissions on history. Such accounts must not own the table or inherit elevated privileges via other roles.
- The relay only reads events and updates delivery status in the outbox; it never edits canonical audit content.
- Audit viewers are restricted by tenant, business scope, and investigation purpose. Being able to approve orders does not automatically grant permission to export an entire organization's audit log.
- Administrative operations, exports, collection config changes, and sensitive audit accesses have separate monitoring trails.

Restricting `UPDATE/DELETE` supports an append-only model for regular accounts. It does not stop owners, superusers, or attackers controlling the storage tier. For high risk, ship copies to a store controlled by an independent administrative domain, with immutable or write-once retention per approved policy.

If a misrecorded business event is discovered, append a corrective record referencing the old event and reason rather than silently rewriting history. Revoking an approval is a new action with its own permission checks and audit; never delete traces of the initial approval.

### 9.2. Limits of hash chains and signatures

Hash chaining can be used conceptually, for example:

```text
h[i] = SHA-256(h[i-1] || canonical_event_bytes[i])
```

Implementation requires defining canonical serialization, chain position, and writer coordination. If an attacker can alter the entire chain and recompute hashes, the chain ceases to be independent evidence. Truncating the tail of the chain can also be hard to detect without checkpoints stored outside the compromised boundary.

Signatures or MACs require independent key management and key rotation processes. They help detect content tampering under a chosen threat model; they do not prove the initial input data was truthful or that all events were logged.

### 9.3. Minimizing sensitive data and preventing log injection

Apply allowlists to payloads; strip tokens, passwords, and secrets. Bound the size of user-supplied inputs, use serializers with proper format escaping, and enforce read, edit, and delete access controls on logs. These principles are covered in the [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

In the purchase order example, store amounts only when needed to explain decisions and when the audit store has adequate protection for that data. Notes containing newline characters must not turn into forged log lines. Audit viewing UIs must also encode data before display so notes never become executable content.

Define retention periods, expiration mechanisms, export rights, and personal data handling workflows per system requirements. Audit history is not an excuse to retain all data forever.

## 10. When the audit channel encounters failures

Distinguish losing canonical evidence from delayed replica delivery:

| Incident | Handling in this lesson's design |
| --- | --- |
| Canonical audit insert fails | Roll back state change; do not report approval success |
| Outbox insert fails | Roll back due to missing durable delivery intent |
| Broker or central audit store temporarily down | Committed transaction still retains local audit and outbox; relay retries |
| Outbox backlog exceeds threshold | Alert, investigate, and apply defined capacity/backpressure policy |
| Client does not know whether commit succeeded | Look up result with same idempotency key; do not guess and create a new command |
| Audit record found tampered or missing | Preserve copies, reconcile, and run incident response; never "fill gaps" with fabricated facts |

Rolling back when canonical audit fails to persist is a choice derived from this approval workflow's invariants. Do not overgeneralize this into requiring every debug log failure to block business operations when a logger fails.

An outbox aids recovery only if data remains durable, the relay actually runs, and send errors are not ignored. Monitor at least the age of the oldest unsent record, backlog count, retry counts, and serialization errors. For critical state transition events, never sample away canonical events; auxiliary telemetry sampling can be tuned under a separate policy.

For workflows spanning multiple services, each service records state transitions of aggregates it owns in local transactions. Use correlation/causation IDs to link flows. Never assume a database transaction in the approval service spans payment execution in another service; compensating steps are also actions with their own audits.

## 11. Reconciliation and detecting logic abuse

### 11.1. Signals audits can provide

- The same actor repeatedly attempting to approve orders they created.
- Multiple requests jumping from `DRAFT` to `APPROVED`, especially right after prior rejections.
- One user attempting actions across multiple objects or tenants outside assigned scope.
- Values modified after submission while approvals are not tied to new versions.
- Surging conflict rates or multiple distinct keys targeting an already approved order.
- Canonical state changes lacking audits within a data range expected to be covered.

Any single conflict can simply be legitimate concurrent work by two employees. Combine frequency, actor, object, and behavioral sequences for evaluation rather than treating an isolated signal as definitive proof of an attack.

### 11.2. Querying an object's history

```sql
SELECT to_version, action, from_state, to_state,
       actor_id, policy_version, event_id, occurred_at
FROM transition_audit_event
WHERE tenant_id = :tenant_id
  AND aggregate_type = 'PURCHASE_ORDER'
  AND aggregate_id = :order_id
ORDER BY to_version;
```

An endpoint exposing this query still needs object- and tenant-level permission checks. Having `tenant_id` in the table does not create data isolation if the query or API skips it.

You can verify continuity of recorded states:

```sql
WITH history AS (
    SELECT event_id, aggregate_id, from_state, to_state, to_version,
           lag(to_state) OVER (
               PARTITION BY tenant_id, aggregate_type, aggregate_id
               ORDER BY to_version
           ) AS previous_to_state
    FROM transition_audit_event
    WHERE tenant_id = :tenant_id
      AND aggregate_type = 'PURCHASE_ORDER'
)
SELECT event_id, aggregate_id, previous_to_state, from_state, to_version
FROM history
WHERE previous_to_state IS NOT NULL
  AND previous_to_state <> from_state;
```

The query detects certain contradictory sequences, without proving history is complete. It may miss deletions of the first/last events or deletion of an entire transition cycle returning to the starting state. Cross-check current state, transition sequences if present, baselines, independent change logs, or checkpoints.

When comparing multiple tables, use a consistent snapshot or checkpoint mechanism to avoid false alarms from reading at two different times. When reconciling a central store against source databases, account for delivery lag and retention windows.

## 12. Test scenarios to design

Tests must observe state, version, audit, and outbox after the transaction completes. Asserting only that a mock logger was called does not prove data committed atomically.

| Scenario | Business outcome | Expected audit outcome |
| --- | --- | --- |
| Valid approval at version 7 | Moves to `APPROVED`, version 8 | One canonical event and one outbox record with the same event ID |
| Creator self-approves | Unchanged | No committed event; denial evidence per design |
| Direct approval from `DRAFT` | Unchanged | Denied `INVALID_SOURCE_STATE`; not recorded as approved |
| Spoofed `actor_id` or `from_state` in request | Forged values ignored as basis | Actor/state in audit originate from server context |
| Sending order ID from another tenant | Cannot access or alter that order | No leakage of order state, amount, or content via exposed responses/logs |
| Sending lower price in body during approval | Authoritative price unchanged | Policy evaluates server-stored amount; audit reflects that amount |
| Same key, same content after commit | Returns old result | Preserves old event ID, no version bump or extra transition event |
| Same key, different business content | Conflict rejected | No new state transition |
| Two commands with same expected version | Only one takes effect | One committed event; losing command writes no success record |
| Error inserting audit or outbox | Rollback | No lingering new state or success event |
| Error before commit after inserting audit | Full rollback | Uncommitted audit and outbox do not appear as completed truth |
| Lost response after commit | Retry looks up stored result | Creates no new business event |
| Relay stops after send but before marking | May redeliver | Consumer produces only one effect for the same event ID |
| Permission revoked prior to retry | Applies defined current permission policy | Does not disclose sensitive data merely due to holding old key |
| Note containing newlines or markup | Does not break pipeline or UI | Payload bounded, escaped, and displayed safely |
| Application account tries to edit/delete history | Blocked by database permissions | Out-of-policy admin actions detectable on independent channel |

For concurrency, use two real connections/transactions contending for the same row; never call twice sequentially and call it a race-condition test. For durability, inject faults at update, audit insert, outbox insert, and commit boundaries, then re-read committed data via a separate connection.

These are scenarios for building tests on real systems. This lesson does not claim the illustrative Java skeleton has been executed or that these guarantees exist merely from a transaction annotation.

## 13. Practice exercise

Design auditing for the `CANCEL_WITH_POLICY` action from `APPROVED` to `CANCELLED`:

1. Identify who is authorized to cancel, time conditions, and the impact of whether payment has occurred.
2. Select decision facts to store; specify the authoritative server source for each fact.
3. Write the success event and rejected event; keep the meaning of the actual `to_state` distinct from the requested target state.
4. Show how results are returned when the client retries with the same key after a successful cancellation.
5. Describe the race between cancelling an order and processing the next step. State the mechanism protecting the invariant, not just how to log the race.
6. If cancellation triggers a refund in another service, separate the audit of requesting the refund from the actual refund completion; link them using appropriate causation IDs.

A satisfactory design must explain why the action was allowed at that moment, why state cannot commit without the canonical audit, and why retries produce no extra business effects.

A transition audit event is valuable when it accurately recounts a change protected by the state machine, object-level permissions, and transactions. Versions identify the data revision, idempotency identifies the logical operation, and storage controls plus reconciliation keep evidence usable over the long term.
