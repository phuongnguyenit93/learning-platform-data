# Impersonation Audit

## 1. What Must Impersonation Audit Answer?

Impersonation is a mechanism that allows an authenticated person to operate within the context of another user. For example, a support agent opens a session to reproduce a bug encountered by a customer. **Impersonation audit** is a structured trail that helps explain who initiated the session, on whose behalf they are acting, what they were permitted to do, and what outcome each operation actually produced.

In business logic security, knowing only that "the customer account changed the delivery address" is not enough. It is necessary to know whether that change was performed by the customer themselves or by a support agent during an impersonation session. Attributing all actions to the customer can conceal price tampering, bypassing approval steps, reading out-of-scope data, or resending requests that cause duplicate effects.

An adequate trail must answer these questions:

- **Who actually acted?** The authenticated identity of the responsible employee or service.
- **On whose behalf?** The user selected as the effective context.
- **Why and under what authority?** The purpose, support request, policy, granted scope, and approval information if required by workflow.
- **On what object?** Tenant, resource type, resource ID, and business action.
- **What happened?** Rejected, accepted for processing, committed, rolled back, or pending asynchronous processing.
- **What evidence links the steps?** The impersonation session, authorization decision, business operation, and corresponding transaction.

Audit serves investigation and verification of business rules. It must accompany access controls and transaction mechanisms; logging alone does not prevent privilege abuse.

## 2. Identity Model: Keeping Operator and Impersonated User Separate

### 2.1. Identities to Distinguish

| Component | Meaning | Example |
| --- | --- | --- |
| Actor | The real operator, authenticated | Support agent `support-42` |
| Effective subject | The user whose context is being used | Customer `customer-891` |
| Execution principal | The technical component executing the operation | Support API or command-processing worker |
| Approver | The person approving the request, if any | Team lead `lead-12` |
| Target resource | The business object affected | Order `order-581` |

A normal login session has the actor equal to the effective subject. In an impersonation session, the two values differ and must both appear in both the security context and the audit trail.

The execution principal does not replace the actor. When a worker processes a request initiated by an employee, both the employee's identity and the worker's identity must be preserved. Similarly, never populate approver with the actor just to fill a field.

### 2.2. Do Not Source Audit Identities from Client-Controlled Inputs

A request like the following does not prove the real operator:

~~~http
POST /orders/order-581/change-delivery-address
X-Actor-Id: support-42
X-Impersonated-User: customer-891
Content-Type: application/json

{
  "newAddressId": "address-204"
}
~~~

Those headers can be freely modified by the caller. The actor must come from server-verified authentication credentials. The effective subject and impersonation scope must be looked up or verified from a server-managed session, then bound to the actor, tenant, and current session state.

In systems where a gateway propagates identity context, authenticate the gateway, verify context integrity, and prevent clients from bypassing the gateway or injecting internal headers. A value labeled "internal" does not automatically become trustworthy data.

Do not convert an impersonation context into a regular customer login session that loses the original actor. Dedicated impersonation credentials may be designed, but they must preserve the actor–subject relationship and must not escalate into regular login flows.

### 2.3. Effective Permission Is Not Permission Union

An illustrative rule:

~~~text
Allow action when all hold simultaneously:
  actor is authorized to support this tenant;
  impersonation session is ACTIVE and not expired;
  actor, subject, and tenant match session bindings;
  action belongs to the scope granted to the session;
  subject has permission on the object per the operation's policy;
  object state permits the action;
  no business rule prohibits the action during impersonation.
~~~

Do not add the actor's administrative permissions to the subject's permissions to create a "superuser." For special support operations not belonging to the subject's permissions, there should be a dedicated capability or administrative flow with clear policy and corresponding audit; never implicitly allow them merely because impersonation is active.

For example, support may be allowed to view order status but prohibited from changing payout accounts, editing finalized prices, or self-approving refund requests. Audit logs must record check outcomes and reason codes like `IMPERSONATION_SCOPE_DENIED`, rather than a hard-to-explain "access denied" line.

## 3. Audit Invariants That Must Be Maintained

An invariant is a condition that must hold across all execution paths, including retries, mid-flight failures, and asynchronous processing.

| Invariant | Design Implication |
| --- | --- |
| Every impersonated operation traces back to the real actor | Do not write the subject into the actor field just because the UI shows the customer account |
| Session and operation share the valid tenant | Do not rely solely on the tenant sent in the request |
| Every committed change has durable audit evidence | Write the audit/outbox record in the same transaction as the business change |
| Do not report success before the transaction completes | Distinguish `REQUESTED`, `COMMITTED`, `ROLLED_BACK`, and asynchronous task states |
| Retries do not create duplicate business effects | Bind idempotency keys, payloads, and results to the right authorized context |
| Scope changes, expirations, and revocations are explainable | Record lifecycle events and policy enforcement decisions |
| Audit does not become a data leak channel | Do not store credentials, sensitive contents, or full payloads by default |

For example, a committed refund request with no trace of who performed it violates the audit invariant. A "refund succeeded" event emitted before commit, followed by a transaction rollback, also destroys evidence reliability.

Audit does not replace order or payment invariants: no refunding past the remaining amount, no self-approval, no editing locked orders, no acting on another tenant's orders. Check these conditions at the point where data changes are decided.

## 4. Tracking the Full Impersonation Session Lifecycle

### 4.1. Session State and Audit Events Are Distinct Concepts

An illustrative model for a system with approvals:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Approval criteria met
    REQUESTED --> REJECTED: Rejected
    REQUESTED --> CANCELLED: Request cancelled
    REQUESTED --> EXPIRED: Request expired
    APPROVED --> ACTIVE: Step-up auth and activation
    APPROVED --> CANCELLED: Cancelled before activation
    APPROVED --> REVOKED: Granted access revoked
    APPROVED --> EXPIRED: Activation expired
    ACTIVE --> ENDED: Manually ended
    ACTIVE --> EXPIRED: Session expired
    ACTIVE --> REVOKED: Revoked
~~~

Not every product requires manual approval. Access may be granted by automated policy, yet it must still record which policy allowed it, which scope was granted, the duration, and related constraints. Do not fabricate an "approver" for automated decisions.

Expiration status can be derived from server time even before a background task records the `EXPIRED` event. Permission checks must not keep accepting a session merely because the status column has not been updated yet.

### 4.2. Recommended Events

| Event | What Needs Explaining |
| --- | --- |
| `impersonation.requested` | Actor, subject, tenant, purpose, ticket, and requested scope |
| `impersonation.approved` or `impersonation.rejected` | Deciding person or policy, actual granted scope, reason, and duration |
| `impersonation.started` | Which session was activated, which actor, timestamp, and step-up auth method if any |
| `impersonation.action.allowed` | Allow decision at a point in time; does not yet assert transaction commit |
| `impersonation.action.denied` | Blocked action, object, and appropriate reason code |
| Business event like `order.delivery_address.changed` | Committed change outcome linked to session, actor, and authorization decision |
| `impersonation.ended`, `impersonation.expired`, `impersonation.revoked` | How the session ended, and who initiated the end/revocation if applicable |

If switching subjects or expanding scope is permitted, create a new session or perform an explicitly authorized and audited state transition. Do not silently mutate old bindings, as operations before and after the change will become hard to distinguish.

### 4.3. Handling Revocation While Requests Are In-Flight

The effective boundary of revocation must be clearly defined. For example:

- If business operations and revocation both lock the session record, whichever acquires the lock first establishes the order. A business transaction that already acquired the lock and passed validation may commit before revocation completes.
- If policy requires a check boundary close to commit, corresponding transaction, locking, or fencing mechanisms are needed to avoid a gap between "check" and "use of privilege."
- A previously checked authorization decision must not be used to initiate a new operation after revocation has taken effect.

Do not promise that "clicking revoke cancels all in-flight effects" if the system only checks session status at the beginning of a request. Audit logs should show the ordering of decisions, commits, and revocations so behavior can be accurately evaluated.

## 5. Designing Traceable Audit Records

### 5.1. Key Data Fields

| Group | Illustrative Fields | Purpose |
| --- | --- | --- |
| Event identification | `event_id`, `event_type`, `schema_version` | Deduplication during delivery, classification, and reading older schemas |
| Timestamps | `occurred_at`, `recorded_at`, `ingested_at` | Distinguishes source occurrence, durable write, and central store ingestion |
| Source | `source_service`, `execution_principal_id` | Identifies which component emitted and executed |
| Identity | `actor_id`, `effective_subject_id`, `tenant_id` | Preserves accountability of the real operator and data scope |
| Session | `impersonation_session_id`, `session_version` | Links lifecycle, scope, and permission version at evaluation time |
| Basis | `purpose_code`, `ticket_ref`, `approval_ref` if any | Explains reason and authorization decision |
| Authorization | `policy_version`, `authorization_decision_id`, `reason_code` | Reconstructs basis for allow or deny |
| Business | `action`, `resource_type`, `resource_id`, `resource_version` | Identifies affected object and version |
| Correlation | `request_id`, `trace_id`, `operation_id`, `causation_id` | Connects requests, multi-step workflows, and emitted events |
| Outcome | `outcome`, `changed_fields`, `error_code` as appropriate | Distinguishes authorization decision, committed change, and errors |

This is a reference model, not a requirement to store every field on every event. For instance, an event for a request rejected before locating a session has no valid `impersonation_session_id`. Unauthenticated actor values must be represented honestly, never taking self-asserted IDs from the request to populate verified identity fields.

`request_id` and `trace_id` aid technical correlation, but do not replace identity or business keys. Traces may be sampled or missing segments. A client-supplied trace header must also never be treated as proof of authorization.

### 5.2. Example Event for a Committed Change

~~~json
{
  "schema_version": 1,
  "event_id": "evt-8e3f",
  "event_type": "order.delivery_address.changed",
  "occurred_at": "2026-11-22T03:10:15.120Z",
  "recorded_at": "2026-11-22T03:10:15.125Z",
  "source_service": "order-service",
  "execution_principal_id": "svc-order-api",
  "actor_id": "support-42",
  "effective_subject_id": "customer-891",
  "tenant_id": "tenant-a",
  "impersonation_session_id": "imp-73",
  "session_version": 3,
  "purpose_code": "RESOLVE_DELIVERY_ISSUE",
  "ticket_ref": "SUP-1042",
  "approval_ref": "approval-25",
  "policy_version": "support-policy-18",
  "authorization_decision_id": "decision-77",
  "action": "ORDER_CHANGE_DELIVERY_ADDRESS",
  "resource_type": "order",
  "resource_id": "order-581",
  "resource_version": 8,
  "operation_id": "op-902",
  "request_id": "req-501",
  "trace_id": "trace-101",
  "causation_id": "command-204",
  "outcome": "COMMITTED",
  "changed_fields": ["delivery_address_id"],
  "change_ref": "change-603"
}
~~~

In the example, the record is inserted in the same transaction as the order change. The `COMMITTED` value is only observed through reading committed transactions; if the transaction rolls back, neither the change nor this record exists.

The write timestamp inside a transaction is not necessarily the exact commit time. Do not assign `committed_at` from the application clock before committing and interpret it as the database commit timestamp.

`changed_fields` indicates which type of data changed. `change_ref` can point to an access-controlled change history. Restoring old values requires an appropriate storage model; storing only hashes does not allow content recovery and does not inherently hide data from small value domains.

### 5.3. Restricting Sensitive Data

Do not log directly into audit:

- Passwords, access tokens, refresh tokens, session cookies, OTP codes, or signing keys.
- Full headers, request/response bodies, or payment details.
- Addresses, identity documents, or private communications unless required by the audit purpose.
- Unbounded and unsanitized free-text support reasons.

Prefer reference IDs, changed field names, enumerated reason codes, and minimized values. If before/after values must be stored for investigation, isolate them in a protected data store with appropriate read permissions and retention periods.

Network metadata such as IP, device, or user agent is only secondary context. IPs behind proxies must be processed according to a trusted proxy chain; never use an arbitrary header as conclusive proof of access origin.

Use structured events, enforce string length limits, and escape properly on display. Tickets or user agents containing newline characters must not turn into forged log lines; data rendered in audit viewer pages must also be contextually encoded to prevent content injection.

## 6. Coupling Audit with Business Transactions

### 6.1. Common Flaws of Direct Logging

~~~text
1. Update order.
2. Commit transaction.
3. Send audit via HTTP to the log system.
4. Process stops before step 3 finishes.
~~~

Result: the order changed, but the audit trail is missing.

Reversing the order is also problematic:

~~~text
1. Emit "address change succeeded" event.
2. Update order.
3. Transaction fails and rolls back.
~~~

Result: audit asserts a change that never committed. Swapping HTTP for a message broker does not resolve the gap between two writes to two independent systems.

### 6.2. Durable Recording via Transaction and Outbox

For changes within a single database, the audit record or audit outbox entry can be written in the same transaction as the business data:

~~~mermaid
sequenceDiagram
    participant A as Support Actor
    participant API as Business API
    participant DB as Database
    participant R as Outbox Relay
    participant L as Audit Store

    A->>API: Command in impersonation session
    API->>API: Authenticate actor and rate-limit request
    API->>DB: BEGIN, lock and read session
    API->>DB: Verify session, tenant, permissions, object state
    API->>DB: Apply business change
    API->>DB: Write idempotency and audit outbox
    API->>DB: COMMIT
    DB-->>API: Committed
    API-->>A: Business result
    R->>DB: Read committed outbox
    R->>L: Deliver event with event_id
    L-->>R: Confirm durable receipt
    R->>DB: Mark delivered
~~~

If inserting the audit/outbox record fails, the business transaction must roll back. Temporary unavailability of the central audit store can still be handled by relay retries, provided the durable outbox remains operational and within capacity, latency, and retention policies.

Relays can typically redeliver an event after a failure. The receiving store must deduplicate by `event_id` within a well-defined ID scope. Do not claim system-wide "exactly once" just because each outbox row has a unique ID.

An event delivered multiple times and a business operation executed multiple times are two different problems. `event_id` deduplication handles delivery duplicates; idempotency and data constraints protect business side effects.

### 6.3. Java Pseudocode: Changing Address in a Support Session

Below is pseudocode illustrating processing order, independent of any specific framework API. It assumes the session, order, change history, idempotency table, and outbox share the same database and transaction. The rule in the example only allows changing the address of an order belonging to the subject while the order is still in an allowed state.

~~~java
ChangeResult changeDeliveryAddress(
        AuthenticatedPrincipal authenticatedActor,
        SessionId sessionId,
        ChangeAddressCommand command,
        IdempotencyKey idempotencyKey) {

    ValidatedInput input = validateCommand(command, idempotencyKey);

    // transaction() only returns a successful result after commit completes.
    return database.transaction(tx -> {
        ImpersonationSession session = sessions.lockForUpdate(tx, sessionId);

        SecurityContext context = policy.requireActiveContext(
                authenticatedActor,
                session,
                input.tenantId(),
                clock.instant());

        AuthorizationDecision decision = policy.requireAllowedAction(
                context,
                "ORDER_CHANGE_DELIVERY_ADDRESS");

        // Claim relies on a unique constraint; same key with different fingerprint
        // is rejected. Waiting on concurrent transactions must be explicitly handled.
        IdempotencyClaim claim = idempotency.claimOrLoad(
                tx,
                context.stableIdentity(),
                idempotencyKey,
                fingerprint(input));

        if (claim.isCompleted()) {
            // Check current permission before returning the stored result.
            policy.requireCanReadStoredResult(tx, context, claim);
            audit.appendReplayAccess(tx, context, decision, claim);
            return claim.storedResult();
        }

        Order order = orders.lockForUpdate(
                tx, context.tenantId(), input.orderId());

        policy.requireSubjectOwnsOrder(context, order);
        order.requireDeliveryAddressCanChange();

        DeliveryAddress address = addresses.requireUsableBy(
                tx, context.tenantId(),
                context.effectiveSubjectId(), input.newAddressId());

        Change change = order.changeDeliveryAddress(address);
        orders.save(tx, order);
        changeHistory.appendMinimized(tx, change, context);

        ChangeResult result = ChangeResult.from(order);

        auditOutbox.append(tx, AuditEvent.businessCommitted(
                context, decision, order, change.reference()));

        idempotency.complete(tx, claim, result);
        return result;
    });
}
~~~

Conditions to uphold during implementation:

1. Actor comes from the authenticated principal. Client-supplied Session ID is only a reference for server verification.
2. Scope, subject, tenant, and session state are all checked on the server. The new address must also fall within permitted scope, not just the order.
3. Permission to read idempotency results must be verified before returning an old result. If the session was revoked, do not return cached data just because the key exists.
4. State checks and object mutations must be protected against concurrency using locks, versions, or equivalent mechanisms.
5. Idempotency claim has a unique constraint and shares the transaction with the business effect. Lock ordering must be consistent across flows to minimize deadlocks.
6. Actor–subject is established once as a trusted context and passed to audit writers. Do not re-read them from the command payload.

If the session resides in another service, one cannot assume reading the session over HTTP participates in the order transaction. In that case, an explicit design for permission validity and revocation is needed—such as short-lived versioned grants, centralized permission checks, or appropriate fencing. Merely adding a transaction annotation in one service does not turn multiple services into an atomic transaction.

### 6.4. Recording Denials and Rollbacks

`action.denied` or `action.failed` events written inside a rolled-back transaction will also disappear. An independent write path is needed for these outcomes, such as after the transaction finishes or via a security event channel with appropriate durability.

Distinguish two requirements:

- For sensitive business changes, if durable evidence cannot be created alongside the change, do not allow the commit.
- For rejected requests, an audit-write failure must not turn them into allowed requests. Preserve the rejection outcome and report the loss of recording capability through monitoring.

Do not assume every invocation will emit a failure event: the process may crash abruptly. For workflows needing proof of incoming requests as well, a `REQUESTED` event can be durably written before processing and reconciled against requests lacking outcomes. A dangling record only indicates an undetermined outcome, which is insufficient to conclude success or failure.

## 7. Idempotency, Retries, and Asynchronous Processing

### 7.1. One Business Operation, Multiple Request Submissions

Suppose an employee clicks the change-address button, receives a timeout, and resends the same command. The first transaction may have committed while the response was lost. If the second attempt uses the same idempotency key and fingerprint, the server returns the stored result after checking current access permissions, instead of repeating the business side effect.

The idempotency scope must be explicitly specified. In the example above, you can use:

~~~text
tenant_id
+ actor_id
+ effective_subject_id
+ impersonation_session_id
+ operation_type
+ idempotency_key
~~~

The fingerprint must be computed from normalized business fields, including the target object and meaningful command contents. Using the same key while changing the address or order must be rejected, never reusing an unrelated result.

Including the session in the key isolates sessions, but does not prevent a business operation from being re-created from a new session. For operations like refunds, a stable operation ID, business-level unique constraints, and amount invariants are still required. Idempotency record retention must also match the acceptable retry window; cache expiration does not mean business constraints may be bypassed.

In audit logs, you can distinguish:

| Scenario | How to Record |
| --- | --- |
| First creation of change | One committed business event, tagged with `operation_id` |
| Resubmitted with same key and command | Result/replay access event if policy requires, linked to old operation |
| Same key with different command | Idempotency conflict or denial event, creating no new effect |
| Relay redelivers same event | Receiving store deduplicates by `event_id` |
| New command violating invariants | Rejected per business rules, even with a different key |

One operation may have multiple valid request submissions. Each attempt has its own request ID; redeliveries of the same event retain the same event ID. Do not create an additional "business operation executed" event for every result replay.

### 7.2. Propagating Context to Workers

Messages for workers must carry or reference server-established information:

- Original actor, effective subject, and tenant.
- Impersonation session, permission version, and relevant scope.
- Operation ID, causation ID, and authorization decision reference.
- Accepted business basis, execution deadline, or conditions requiring re-verification.

Messages must traverse an authenticated channel with proper publish permissions and schema validation. Never treat JSON from an arbitrary source as trusted context just because it has an `actor_id` field.

When a worker processes work, distinguish two types of jobs:

1. **Continuing a durably accepted operation.** For example, a valid refund request was written to the command queue inside the transaction. The support session ending afterward does not necessarily cancel the accepted commitment; this depends on business policy and cancellation mechanisms.
2. **Initiating a new action based on current permissions.** The worker must re-evaluate permissions against policy, expiration, and revocation status, rather than using old permissions indefinitely.

Both types must preserve the original actor and record the worker's execution principal. Never replace the actor with `system` just because the final effect executes outside an HTTP request.

### 7.3. Effects Across External Systems

An outbox in an internal database does not make a refund call to an external provider atomic with the internal transaction. For such flows, operation states, provider-supported idempotency keys if available, reconciliation procedures, and handling for undetermined outcomes are required.

For example:

~~~text
refund.requested     -> Internal command durably accepted
refund.dispatched    -> Attempted sending to payment system
refund.confirmed     -> Sufficiently reliable confirmation that refund succeeded
refund.failed        -> Evidence of failure per policy
refund.unknown       -> Outcome undetermined, requires reconciliation
~~~

An HTTP timeout only indicates the caller did not receive a result in time. Do not assume the refund failed and send a new command without deduplication mechanisms.

## 8. Protecting Audit Integrity and Access Control

### 8.1. Append-Only and Separation of Duties

An applicable design:

- Applications have permission to create events via an API or dedicated write path; they have no permission to arbitrarily edit or delete history.
- Support agents cannot delete audit trails of sessions they used.
- Audit viewers must hold permissions matching the tenant and usage purpose.
- Permissions to read sensitive data, export reports, and manage retention policies are separated when needed.
- Sensitive queries, data exports, and changes to audit administration permissions are also logged.

Also consider potential modification or deletion of outbox rows before the relay delivers events. Table permissions, restricted write procedures, separate storage, and anomaly monitoring can be used. Allowing the relay to mark "delivered" must not become permission to alter event contents.

Append-only is a property that must be enforced at the storage and operational layers, not merely a convention in code. Database or OS admin accounts may be able to bypass standard limits; reduce privileges, monitor, and segregate duties appropriately for the threat model.

### 8.2. Tamper Detection and Limitations of Hashing

Hashing individual events can assist integrity checks, yet someone able to modify both data and hashes can recompute the hashes. Hash chains alone are also insufficient against someone able to rewrite the entire chain or truncate the tail.

If stronger evidence is required, combine signatures or MACs with independently managed keys, checkpoints anchored to a store with separate administrative authority, and tamper-evident/immutable storage mechanisms. Keys must be protected, canonical signing payloads defined, and key lifecycles managed.

These mechanisms help detect certain forms of tampering under a specific threat model. They do not prove that the content emitted by the application is truthful if the application itself or a user identity was compromised.

### 8.3. Retention, Time, and Searchability

- Define retention periods according to investigation, operational, and applicable requirements; do not default to indefinite storage.
- Synchronize system clocks and explicitly record time zones, typically in UTC. Do not use timestamps as the sole criterion to conclude absolute ordering across multiple services.
- Use causation IDs, per-session/per-operation sequences, or object versions to help reconstruct ordering. Do not assume an auto-incrementing ID always reflects exact commit order.
- Track schema versions, query permissions, backups, and audit store recoverability.
- Consider indexing by tenant, actor, subject, session, resource, and operation so evidence can be found during incidents.

If there are policies to mask or delete identifying data, design the implementation to still preserve necessary investigative links within permitted bounds. Do not scatter raw personal data across multiple copies and expect deleting one place to suffice.

## 9. Monitoring and Reconciliation to Detect Logic Vulnerabilities

### 9.1. Signals of Interest

| Signal | Risk to Examine |
| --- | --- |
| Actor opens many sessions for many customers in a short time | Abuse of support functionality or data scraping |
| Repeatedly switching tenants or resource IDs followed by denials | Object-level authorization probing |
| Repeated prohibited financial operations during support sessions | Attempting to find paths to alter money, prices, or payees |
| Sessions lacking valid tickets or reusing one reason across many purposes | Weak purpose-control mechanisms |
| New operations permitted after effective revocation point | Session checks or permission caching flaws |
| Sensitive change records unlinked to audit/operations | Write paths bypassing controls or data loss |
| Growing outbox backlog, schema errors, or gaps in continuity | Audit store is not receiving complete evidence |

Alert thresholds depend on actual usage patterns. Avoid concluding employee abuse from a single isolated signal; correlate with tickets, work schedules, policies, and event history.

### 9.2. Reconciling Business Changes with Audit

An illustrative query, assuming an independent business change history and a normalized audit table:

~~~sql
SELECT
    c.tenant_id,
    c.change_id,
    c.operation_id,
    c.order_id,
    c.actor_id
FROM order_change_history c
LEFT JOIN audit_event a
    ON  a.tenant_id = c.tenant_id
    AND a.operation_id = c.operation_id
    AND a.change_id = c.change_id
    AND a.event_type = 'order.delivery_address.changed'
    AND a.outcome = 'COMMITTED'
WHERE c.execution_mode = 'IMPERSONATION'
  AND a.event_id IS NULL;
~~~

The normalized table may extract `change_id` from `change_ref` in the earlier envelope example. Actual table names, columns, and storage formats vary by system.

When querying a central audit store, account for delivery latency and only reconcile changes past the acceptable latency window. A row not appearing immediately after commit is insufficient to conclude it was permanently lost.

The change history used for reconciliation must cover all relevant write paths, including administrative and background tasks. If both the history and audit are generated only by one code path that another write path can bypass, reconciling those two tables does not prove all changes are tracked.

### 9.3. A Practical Investigation Sequence

When a customer reports their order address was unexpectedly changed:

1. Identify the exact tenant, order ID, and relevant versions.
2. Locate the operation/change and committed business event; note which fields changed.
3. Trace the session back to the real actor, purpose, ticket, approval, and granted scope.
4. Inspect the authorization decision, the policy at execution time, and the order state.
5. Compare ordering against expiration or revocation events; check request retries and background work.
6. Reconcile source records, outbox, and central store to detect missing, duplicate, or delayed deliveries.
7. Preserve necessary evidence and follow organizational procedures.

Do not search solely by effective subject and conclude the customer made the change themselves. Do not alter old history to "clean up" investigation findings; if a correction is needed, record a new event linked to the original evidence.

## 10. Testing Logic Attack Scenarios

Testing must observe API outcomes, business data, and durable audit evidence. A correct response with wrong data mutations, or correct data with a missing actor, is still a bug.

| Scenario | Business Expectation | Audit Expectation |
| --- | --- | --- |
| Client sets actor/subject headers directly | Cannot alter trusted identity | Actor reflects authenticated principal; self-asserted values never become actor |
| Actor A uses a session issued to actor B | Rejected | Includes invalid session-binding reason code without leaking privileged info |
| Changing order ID to another customer's order | Rejected by object-level authorization | Records attempt and verified tenant/context |
| Selecting another subject's address | Order address is not changed | Records denial at the address object check step |
| Sending another tenant in the request | Cannot access or modify that tenant's data | Distinguishes verified tenant and claimed data if logged |
| Session ACTIVE in table yet past `expires_at` | Rejects new operation | Accurate expiration reason, independent of background tasks |
| Concurrent revocation and operation | Outcome follows defined effective order | Contains sufficient version/causation to explain ordering |
| Two concurrent requests with same key and payload | At most one business effect | One effect event; attempts/replays link to operation |
| Same key but different payload or resource | Rejected as conflict | Does not record an additional success for wrong object |
| Retry after session revocation | Does not reopen access or leak stale result | Rejection/replay outcome reflects current permission check |
| Outbox insertion fails | Business change rolls back | No committed success event exists |
| Process stops after commit before returning response | Effect remains recorded; retry is safe | Outbox and idempotency result remain durable |
| Relay stops after receiving store saved event | May redeliver same event | Deduplicates by event ID, no lost events |
| Transaction rolls back after a check step | No committed change | No successful business event exists; error/denial logged independently if possible |
| Worker continues after session ends | Follows policy of accepted operation or new action | Preserves original actor, subject, and worker execution principal |
| Actor tries self-approval or prohibited price edit | Business invariants preserved | Specific denial reason, not merely "logged in" |
| Ticket contains newlines or HTML content | Cannot forge logs or execute content in audit UI | Structured, bounded data with safe rendering |
| Support agent tries unauthorized audit delete/export | Rejected per read/write permissions | Administrative/query action trail recorded per policy |

For race conditions, use integration tests with explicit synchronization points to control lock and commit order. Firing two requests "nearly at the same time" without controlling execution scheduling may miss the gap.

For atomicity, inject faults at boundaries: before mutation, after mutation but before outbox, after outbox but before commit, and after commit but before response. Inspect committed data from an independent connection/transaction to avoid seeing only the test's own uncommitted state.

For data confidentiality, inspect actual audit contents rather than just event names. A logger dumping raw request bodies can still leak tokens even when business events are minimized.

## 11. End-to-End Example: Support Agent Changing Delivery Address

Suppose policy allows support to change the address before an order moves to delivery fulfillment, while prohibiting price edits, order owner changes, and refund self-approval.

A valid flow:

1. `support-42` creates a request for `customer-891` in `tenant-a`, linked to ticket `SUP-1042`.
2. The system grants view-order and change-address scopes within the specified deadline; if required by workflow, `lead-12` approves.
3. The server activates `imp-73`, storing actor, subject, tenant, scope, and deadline.
4. The agent submits the change-address command for `order-581`, accompanied by an idempotency key.
5. The server verifies session, order permission, permission to use the target address, and order state within an appropriate transaction mechanism.
6. The order, change history, idempotency result, and audit outbox commit together.
7. The relay delivers the event; when viewing history, authorized viewers see the change performed by `support-42` on behalf of `customer-891`.
8. The agent ends the session. New requests in that session are rejected.

Attack branches that must be blocked:

- Swapping the order ID with another customer's order, even in the same tenant.
- Using the same session to call the price-editing endpoint directly.
- Resending the command with a different key to cause additional effects disallowed by business rules.
- Continuing to use impersonation credentials after the session is revoked.
- Exploiting a worker path to bypass scope or lose the actor trail.

When a customer asks "who changed my address?", the evidence must point to the real operator, support session, authorization basis, and committed change. Do not answer with a log line containing only the customer's name.

## 12. Completion Criteria for an Impersonation Audit Design

A design can be evaluated through the following questions:

- Can every change simultaneously trace the real actor, effective subject, tenant, and impersonation session?
- Are object-level permissions, business state, and scope checked on the server?
- Does the audit distinguish allow decisions from committed changes?
- Do business changes and durable evidence share a transaction or a clearly explained consistency design?
- Do revocation, expiration, retries, and asynchronous processing have concrete semantics?
- Is the audit store protected against modification/deletion within the chosen permission model, with read controls and sensitive data minimization?
- Can missing events, duplicate deliveries, excessive latency, and bypass write paths be detected?
- Are there verification methods for privilege abuse, duplicate operations, and mid-flight failures?

The value of impersonation audit lies in its ability to bind a business effect to the true operator along with trustworthy evidence of authority, timing, and outcome. That trail is only useful when designed alongside the business state machine, object-level permissions, transactions, and idempotency.
