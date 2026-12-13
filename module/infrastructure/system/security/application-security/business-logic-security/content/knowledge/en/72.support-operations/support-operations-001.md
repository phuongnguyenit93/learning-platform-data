# Support case ownership — Protecting Support Case Ownership

## 1. Objectives and Scope

In support operations, a support case can lead to sensitive actions: viewing customer data, recovering an account, requesting a refund, or proposing changes to payment information. Therefore, who is responsible for handling a case must be modeled as verifiable business rules.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, in the **Support Operations** chapter. The focus is on protecting case ownership rules from abuse using business invariants, state machines, object-level authorization, transactions, idempotency, and logic-attack scenario testing.

After this lesson, you should be able to:

- Distinguish between the assigned handler, a case viewer, and someone authorized to perform a business action.
- Design workflows for claiming, transferring, releasing back to the queue, and reopening cases with clear conditions.
- Prevent unauthorized case hijacking, handler overwrites under concurrent contention, and duplicate execution of a sensitive command caused by retries.
- Maintain an accountability trail during handovers, when a handler leaves or is deactivated, and when emergency access is required.

The roles, states, and time thresholds in this lesson are illustrative designs. During implementation, policies must be finalized to match the actual business requirements of the system.

## 2. What Does Ownership Actually Represent?

A **case owner** is the staff member currently responsible for coordinating and handling a case. This is an operational responsibility, not ownership of the customer's data.

| Concept | Meaning | Must Not Be Automatically Inferred |
| --- | --- | --- |
| Requester | Customer or person creating the request | Allowed to view all internal notes |
| Owner/assignee | Current assigned handler | Allowed to issue refunds or change account information |
| Queue/team | Queue or team with domain responsibility | Every member is allowed to view all sensitive data |
| Collaborator | Person participating to assist with part of the work | Allowed to transfer case ownership on their own |
| Supervisor | Person authorized to coordinate within a granted scope | Allowed to intervene in cases belonging to any tenant |
| Approver | Person approving a separate business action | Becomes the case owner after approving |

For example, Lan is the owner of a case related to order A. Lan can add notes and submit a refund proposal, but the authority to execute the refund still depends on the tenant, the order, the payment status, limits, and the approval step. Transferring the case to Minh does not remove those conditions.

A minimal model typically includes:

```text
SupportCase
  id
  tenantId
  queueId
  requesterId
  ownerId          // Can be empty when not yet claimed
  status
  version          // Version for controlling business changes
  assignedAt
  updatedAt

OwnershipEvent
  caseId, tenantId
  actorId, previousOwnerId, newOwnerId
  previousVersion, newVersion
  commandId, reasonCode, occurredAt
```

Transfer history supports traceability; the current case record determines the active owner. If the system uses a separate assignment table, it must guarantee at most one active assignment per case using an appropriate database constraint.

## 3. Invariants to Maintain

An invariant is a condition that must hold true after every committed change. Writing them before designing endpoints helps uncover vulnerabilities that the UI might obscure.

| Code | Invariant | Violation Example |
| --- | --- | --- |
| I1 | Case, queue, and owner belong to the permitted tenant scope | Assigning a staff member from tenant A to a case in tenant B |
| I2 | Each case has at most one active owner | Two assignments are both marked as active |
| I3 | New owner is active, belongs to a valid team/queue, and is eligible for that case type | Transferring a case with restricted data to a staff member without clearance |
| I4 | Every owner change must go through an authorized command on that specific case | A user directly modifies `ownerId` via a generic update API |
| I5 | State and owner transitions must follow the state machine | Claiming a closed case or leaving an in-progress case with no accountable person |
| I6 | Every business-changing command must check the version and mutate atomically | A stale command overwrites the person who just received a handover |
| I7 | A command and retries of the same intent produce only one business outcome | A lost response followed by resubmission generates two transfer events |
| I8 | Transferring ownership does not replace approvals, limits, or permissions on related objects | Assigning a case to oneself to bypass refund controls |
| I9 | Committed owner changes must have a corresponding audit trail | The owner changed, but the system does not know who performed it |

Some invariants can be enforced by the database, such as having a unique active owner or requiring an owner for certain states. Conditions involving permissions, handling teams, and other business rules must be checked at the transaction boundary. UI-level checks only improve user experience.

## 4. Separating Case Lifecycle from Ownership Transfer

An illustrative state machine for the case lifecycle:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> IN_PROGRESS: Valid case claim
    IN_PROGRESS --> WAITING_CUSTOMER: Waiting for customer
    WAITING_CUSTOMER --> IN_PROGRESS: Resume handling
    IN_PROGRESS --> RESOLVED: Handling completed
    WAITING_CUSTOMER --> RESOLVED: Eligible to resolve
    RESOLVED --> CLOSED: Confirmed or auto-close policy
    IN_PROGRESS --> OPEN: Return to queue
    WAITING_CUSTOMER --> OPEN: Return to queue
    RESOLVED --> OPEN: Valid reopen
    CLOSED --> OPEN: Valid reopen
```

In this model:

- `OPEN`: has no owner yet; the case is in the queue.
- `IN_PROGRESS`, `WAITING_CUSTOMER`: must have an owner. Waiting for the customer still requires someone accountable for follow-up.
- `RESOLVED`, `CLOSED`: retains the last handler for traceability; write access and sensitive actions are restricted by state.
- Reopening a case returns it to `OPEN`, clears the current owner, and preserves history. If the business wants to reassign the previous handler, that must be a separate transition that checks claim eligibility at the time of reopening.

**Transferring ownership does not necessarily change the case status.** For example, transferring from Lan to Minh while the case is in `WAITING_CUSTOMER` keeps that status, while incrementing `version`, updating the assignment timestamp, and recording an event.

| Command | Source State | Key Conditions | Result |
| --- | --- | --- | --- |
| Claim | `OPEN` | No current owner; actor is allowed to claim cases in the queue | Owner = actor, status `IN_PROGRESS` |
| Transfer | `IN_PROGRESS`, `WAITING_CUSTOMER` | Current owner is allowed to hand over or supervisor has matching scope; recipient is eligible | Owner changes, status unchanged |
| Release | `IN_PROGRESS`, `WAITING_CUSTOMER` | Actor has permission to release the case; valid reason | Owner empty, status `OPEN` |
| Resolve | Active handling states | Actor has permission to resolve; resolution conditions met | Status `RESOLVED`, owner retained |
| Reopen | `RESOLVED`, `CLOSED` | Actor and reopen window satisfy policy | Status `OPEN`, owner empty |

If a handover requires recipient confirmation, add a handover request with states `PENDING`, `ACCEPTED`, `EXPIRED`, or `CANCELLED`. While pending, the previous owner remains accountable. Only switch the owner when the recipient accepts and the system re-verifies the version, permissions, and eligibility of both the case and the recipient.

## 5. Permissions Must Bind to Objects and Actions

A role named `SUPPORT_AGENT` is not enough to permit operations on every case. For each command, the authorization decision must evaluate at minimum:

```text
allow(actor, action, case, targetOwner, context)
  = actor is authenticated and active
  AND actor is authorized to operate in the case's tenant
  AND actor has matching queue/sensitivity scope
  AND actor has the required relationship or coordination authority on the case
  AND case status permits the action
  AND all action-specific conditions are met
```

| Action | Policy Example |
| --- | --- |
| View case | Correct tenant and authorized by queue, participation relationship, or supervision scope |
| Claim case | Eligible to handle, case has no owner, permission to claim from queue is granted |
| Add handling note | Owner or collaborator with write permission; case is in an allowed state |
| Transfer case | Owner allowed to hand over within defined scope, or supervisor granted coordination permission |
| Change queue | Additional coordination permission; verify compatibility between owner and new queue |
| Issue refund | Check permissions on order/payment, limits, approval, and duplicate prevention on the refund command itself |

`actorId` must be obtained from the trusted authentication context. `caseId`, `targetOwnerId`, and `tenantId` in the request are only inputs to be validated. A tenant field in a URL or header does not by itself prove the caller has access to that tenant.

Do not allow a generic case-edit endpoint to bind the entire JSON payload into an entity and save it. Fields such as `ownerId`, `tenantId`, `queueId`, and `status` must be explicitly restricted in the DTO and only changed via their corresponding commands. Supervisor endpoints, bulk operations, and background jobs must enforce the same invariants as the normal case-claim flow.

## 6. Designing a Safe Transfer Command

### 6.1. Request Contract

Example of a dedicated command:

```http
POST /tenants/t-01/support-cases/c-204/ownership-transfers
Idempotency-Key: 3aa90552-d54d-4e45-af65-893ab9a61626
Content-Type: application/json

{
  "targetOwnerId": "agent-minh",
  "expectedVersion": 17,
  "reasonCode": "SHIFT_HANDOVER"
}
```

In this design, the client must supply the `expectedVersion` it read. The server does not accept `actorId`, the previous owner, or an approval-bypass flag from the client. The acting principal, previous owner, and actual state are obtained from trusted server-side sources.

`If-Match` with an ETag may be used instead of a version field. Whichever approach is chosen, every write path affecting case ownership and status must participate in the same version-control mechanism.

### 6.2. Processing Flow Inside a Transaction

The following code is Java-like pseudocode to illustrate control ordering; it is not directly compilable code:

```java
TransferResult transfer(Principal actor, TransferCommand cmd) {
    validateRequest(cmd);
    Tenant tenant = tenantAccess.requireAuthorizedTenant(actor, cmd.tenantId());

    return transaction.execute(() -> {
        SupportCase current = cases.lockByTenantAndId(tenant.id(), cmd.caseId());
        policy.requireVisible(actor, current);

        IdempotencyEntry entry = idempotency.reserveOrLoad(
            tenant.id(), actor.id(), "TRANSFER_CASE", current.id(),
            cmd.idempotencyKey(), canonicalFingerprint(cmd)
        );

        if (entry.isCompleted()) {
            policy.requireCanReadCommandResult(actor, current, entry);
            return entry.savedResult();
        }

        current.requireVersion(cmd.expectedVersion());
        policy.requireCanTransfer(actor, current);
        current.requireTransferableState();

        // Coordinate locks with the permission-revocation / staff-deactivation flow.
        EligibleAgent target = agents.lockEligibleTarget(
            tenant.id(), current.queueId(), cmd.targetOwnerId()
        );
        policy.requireAssignable(current, target);
        reasonPolicy.requireAllowed(cmd.reasonCode());

        OwnershipEvent event = current.transferTo(target.id(), actor.id(), cmd.reasonCode());
        cases.saveWithVersionCheck(current);
        audit.append(event);
        outbox.append(event);

        TransferResult result = TransferResult.from(current, event);
        idempotency.complete(entry, result);
        return result;
    });
}
```

Key points to preserve when turning pseudocode into production code:

1. Case queries are always scoped to a tenant whose access has been verified. Global role checks do not replace this check.
2. Transfer authorization is checked against the case state protected by the transaction. Checking before the transaction and updating afterward is vulnerable to time-of-check/time-of-use bugs.
3. The case update, internal audit record, outbox entry, and idempotency result must commit together or roll back together.
4. Do not call email, webhooks, or slow services while holding the case lock. A worker processes the outbox after commit.
5. Any failure after reserving idempotency but before commit must follow the chosen rollback semantics. In this example, an uncommitted failed outcome is not recorded as a successful command.
6. When replaying a completed command, the system checks permission to view the current result. It does not re-execute the transfer, nor does it require the sender to still be the previous owner to acknowledge the historical result.

If an owner loses visibility of the case after handover, their retries might not be permitted to receive result details. A separate minimal receipt can be designed, but the returned data must be strictly specified; never return a sensitive snapshot merely because an idempotency key is present.

### 6.3. Conditional Update Example

The PostgreSQL-syntax SQL example below illustrates an overwrite guard. It is part of the transaction after permissions and recipient eligibility have been checked:

```sql
UPDATE support_case
SET owner_id = :target_owner_id,
    assigned_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :case_id
  AND owner_id = :expected_owner_id
  AND version = :expected_version
  AND status IN ('IN_PROGRESS', 'WAITING_CUSTOMER')
RETURNING id, owner_id, status, version;
```

`:expected_owner_id` comes from the case record safely read inside the transaction; it is not an assertion declared by the client. If no rows are updated, the transaction must not proceed to write a success audit or emit a success notification.

The case claim flow also requires an atomic update, conditioned on `status = 'OPEN'`, `owner_id IS NULL`, and matching version. If two staff members claim the same case concurrently, only one command commits successfully; the other receives a conflict and reloads the current state.

Pessimistic locking, optimistic locking, or a combination can be used as needed. Pessimistic locking protects decisions on an actively processed record; client-supplied versions also detect intents based on stale data before the transaction begins.

### 6.4. Synchronizing Recipient Eligibility and Related Actions

Locking a case does not automatically lock staff status or queue membership. If one transaction checks that Minh is active while another transaction deactivates Minh, a plain check query does not guarantee Minh is still eligible when the transfer commits.

If an invariant requires claim/assignment eligibility to hold at commit time, the transfer flow and the permission-revocation flow must use the same coordination protocol: lock the corresponding staff/membership record, or check a policy version designed to prevent concurrent modifications. Permission revocation must handle currently assigned cases through a defined coordination procedure.

Establish a consistent lock ordering for related records and implement a transaction retry strategy for deadlocks. For bulk APIs, validate each case individually and clearly define whether atomicity applies to the entire batch or per item.

Another race occurs when the previous owner initiates a refund while the case is being transferred to someone else. If policy requires that only the current owner may initiate a refund, the refund command must re-check the owner relationship at the commit boundary and coordinate with the transfer command. Reading the owner at the start of the request and calling the payment service afterward leaves a control gap.

If an external action is executed asynchronously, clarify the authorization semantics: whether authority is finalized when the system accepts the command or must be re-checked at execution time. Store decision evidence and handle cancellations/revocations accordingly; do not assume a database transaction can span an external payment system.

## 7. Idempotency: Retries Do Not Create Extra Transfers

A lost response does not mean the command failed. The case may have already changed owners even though the browser timed out. A user resubmitting the same intent must receive a consistent result.

An idempotency record may take the form:

```text
scope = (tenantId, actorId, commandType, caseId, idempotencyKey)
requestFingerprint
status
resultCode
resultPayload
createdAt
expiresAt
```

Create a unique constraint across the entire `scope`. The fingerprint is computed from the canonicalized command content, including target case, recipient, version, and reason; it must not depend on JSON key order. Authentication and object-level view authorization still apply when replaying results.

| Scenario | Required Behavior |
| --- | --- |
| Same scope, key, and content; previous command committed | Return stored receipt if currently permitted; do not re-run side effects |
| Same scope and key, but different content | Reject key reuse for a different intent |
| Two identical requests arrive concurrently | Unique constraint and transaction coordination ensure only one command takes effect |
| Transaction rolls back before commit | Leave no record claiming success; retries follow the published policy |
| Process crashes after commit, before returning HTTP response | Retry finds the committed result |
| Key retention period has expired | Replay via that key is no longer guaranteed; version and state machine must still block stale invalid commands |

In this lesson, the key is scoped per case as well. If an API chooses a scope that omits `caseId`, the fingerprint must include the target case and reusing the key on a different case must be rejected. Consistency of the contract is what matters.

Do not use `caseId + targetOwnerId` as a unique key across all transfers: the same case can legitimately be transferred to the same person multiple times for different valid intents. The client keeps the key when retrying the same command and generates a new key when the user actually issues a new command.

Idempotency of a transfer command does not by itself prevent duplicate refunds. The refund command must have its own business key, deduplication mechanism, and approval conditions.

## 8. API Outcomes and Conflict Recovery

An illustrative response contract:

| HTTP | Meaning in This Design |
| --- | --- |
| `200` | Command completed, or replay of a completed result |
| `400` | Missing or malformed required data |
| `403` | Authenticated but lacks permission to perform the action |
| `404` | No case within permitted scope, or policy conceals case existence |
| `409` | Version/state conflict, or idempotency key reused with different content |

If using `If-Match`, `412 Precondition Failed` may be used for version mismatches. Document the contract clearly so clients handle it consistently.

When encountering a conflict, the client reloads the data the user is authorized to view and asks them to evaluate the new state. Do not silently fetch the new version and re-submit the transfer automatically, as the user may no longer wish to execute the command under the changed circumstances.

Error messages must not disclose customer names, owners, or other tenants to unauthorized callers. Internal logs may record detailed reason codes under separate access controls.

## 9. Approvals and Accountability Must Not Be Lost on Owner Change

A common abuse pattern is transferring a case to evade separation-of-duties rules. For example, someone proposing a refund transfers the case to a colleague, then tries to approve their own old proposal using their permissions, or takes the case back to execute an unapproved command.

To prevent this:

- Store the initiator of a sensitive action independently of the current owner. Do not update `initiatedBy` when transferring a case.
- Verify that the proposer and approver are distinct based on their real identity, not by whether two people hold different roles or cases.
- Bind the approval to the exact action, object, and critical parameters such as amount, currency, destination account, and request version.
- If approved parameters change, require re-evaluation per policy; do not use a generic "case approved" state for all subsequent actions.
- Every execution command must independently check permissions, state, and single-execution eligibility. Knowing "I am the owner" does not replace these conditions.

If the system chooses to retain approval validity after an owner change, it must verify that the approval is bound to the specific business request and has not expired. If policy requires re-approval when the accountable handler changes, invalidating the approval must occur within the same business transition as the owner change.

## 10. Special Operational Scenarios

### 10.1. Staff Member Shift Ends or Account Is Deactivated

Do not leave cases stranded on an account that can no longer handle them. A coordination job can transfer cases to an eligible person or return them to the queue, but it must go through the same command service, check versions, and record audit events.

Background jobs need a service identity with specific scope, such as coordinating within certain tenants/queues. Avoid a `system = true` flag that bypasses all invariants. When a transfer batch partially succeeds, record per-case results so only the failed items are retried.

If "owner must always be active" is a hard invariant, the staff deactivation flow must reassign or clear ownership within the designed transaction or coordination protocol. If recovery is only guaranteed within a time window, document this as an operational SLA while immediately blocking operational permissions for the deactivated staff member.

### 10.2. Escalation and Preventing Responsibility Shifting

Support escalation does not necessarily change the owner. A case can keep an owner responsible for customer communication while a technical specialist participates as a collaborator.

Do not reset the entire SLA simply because the handler changed. Separate the milestones:

```text
openedAt               // Initial case creation time
firstResponseDueAt     // First response deadline
resolutionDueAt        // Resolution deadline per policy
assignedAt             // Time assigned to the current owner
lastOwnershipChangedAt // Used to observe transfers
```

If every case transfer resets the resolution deadline, a staff member can bounce cases around to avoid SLA breaches. If policy allows pausing the SLA while waiting for the customer, pausing requires separate conditions and auditing; status must not be used as an arbitrary switch to stop the clock.

### 10.3. Emergency Access — Break-Glass

An incident may require a supervisor to assist with a case outside their normal scope. Design break-glass as a scoped temporary grant, not a `force=true` parameter sent by any client.

An emergency grant must specify:

- The recipient principal and the identity of the person or mechanism that granted access.
- The specific tenant, queue, case, or set of objects permitted for access.
- The permitted actions and the expiration time.
- The reason, associated incident ID, and post-incident review requirement.

Evaluate the grant on every command and record grant usage in the audit log. Emergency mechanisms must still preserve atomicity, the granted tenant boundary, deduplication constraints, and business controls that policy does not permit bypassing. A grant allowing case viewing does not automatically allow ownership transfer or refund execution.

## 11. Auditing and Post-Commit Events

A transfer event should be sufficient to answer: who did it, what changed, under what authority, and which command produced the change.

```json
{
  "eventId": "evt-6102",
  "eventType": "SUPPORT_CASE_OWNER_CHANGED",
  "tenantId": "t-01",
  "caseId": "c-204",
  "actorId": "agent-lan",
  "actorType": "HUMAN",
  "previousOwnerId": "agent-lan",
  "newOwnerId": "agent-minh",
  "previousVersion": 17,
  "newVersion": 18,
  "reasonCode": "SHIFT_HANDOVER",
  "authorizationMode": "STANDARD",
  "commandId": "cmd-4801",
  "correlationId": "req-9201",
  "occurredAt": "2026-11-22T03:15:00Z"
}
```

Timestamps come from a trusted server-side source using a consistent timezone for storage. Do not use client-submitted timestamps to determine assignment ordering.

Success audits are written in the same transaction as the case change. Denied attempts can go to a separate security log; rolling back a command should not erase all traces of an unauthorized probing sequence.

Avoid writing conversation contents, personal data, and tokens into events. Protect audit read permissions, restrict updates/deletes, and apply appropriate retention periods. Simply calling a table "append-only" does not make it tamper-resistant if the same application account still has update or delete privileges on that table.

An outbox enables publishing notifications after commit without losing events when a process crashes after changing a case's owner. Workers may receive or emit the same event multiple times, so consumers must deduplicate by `eventId` or the corresponding business key. Projections must handle version ordering so stale events do not overwrite newer owners.

Notifications and search indices can lag; they are not the authoritative source for authorization. Before executing a sensitive action, the service must read state and permissions from the authoritative data store.

## 12. Testing Logic Attack Scenarios

The following scenarios serve as design criteria and integration test suggestions for ownership functionality. They do not replace fully defining product policies.

| Scenario | Observable Expected Outcome |
| --- | --- |
| Replace `caseId` with a case from another tenant | Cannot read or modify the case; response does not leak other tenant's data |
| Staff member knows `caseId` but is outside queue scope | Cannot claim or transfer the case |
| Send `actorId`, `ownerId`, or `force` to case content edit endpoint | Protected fields cannot be modified via mass assignment |
| Transfer case to staff in another tenant, deactivated, or lacking clearance | Rejected; owner and version remain unchanged |
| Former owner sends a command with an outdated version after handover | Does not overwrite new owner; does not emit a success event |
| Two staff members concurrently claim a case | Exactly one claim succeeds; only one active owner exists |
| Two different transfer commands both use version 17 | At most one command modifies the case from version 17; the other encounters a conflict |
| Same command and idempotency key arrive concurrently | Only one business change and one corresponding audit event |
| Reuse key while changing recipient or reason | Key is not accepted as a new command within the same scope |
| Kill process after commit but before sending response | Retry returns the saved result if view permission still holds; does not transfer again |
| Inject failure when writing internal audit or outbox | Transaction rolls back; never leaves owner changed without required records |
| Transfer a `CLOSED` case using the transfer endpoint | Blocked; re-handling must go through a valid reopen flow |
| Revoke recipient's membership concurrently with transfer | Outcome follows the chosen coordination protocol; never silently violates invariants at commit |
| Former owner initiates a refund concurrently with handover | Authorization decision follows the published acceptance/execution boundary; never relies on a stale owner snapshot |
| Proposer of an owner change tries to self-approve their request | Separation-of-duties rule blocks it |
| Expired or mis-scoped emergency grant | Cannot perform actions outside the grant's scope |
| Notification event delivered twice or out of order | No duplicate side effects; projection does not revert to previous owner |
| Call bulk API or background job to perform the same unauthorized action | Same invariants are enforced per case |

Contention tests must produce genuinely overlapping transactions, such as using a barrier so two clients start from the same version simultaneously. Running two sequential requests is insufficient to prove correct race-condition handling. Locking, rollback, and uniqueness tests should run against the actual database engine used in deployment rather than only mocked repositories.

After each scenario, verify both persisted state and side effects: owner, status, version, audit event count, idempotency record, and outbox. A correct HTTP status code alone does not prove invariants were preserved.

## 13. Operational Observability and Completion Criteria

Monitor signals likely to indicate bugs or abuse:

- In-progress cases whose owner is deactivated or no longer belongs to a valid queue.
- Unusually high transfer counts, especially near SLA deadlines or immediately before sensitive actions.
- Spikes in version conflict rates by case, actor, or queue.
- Repeated reuse of idempotency keys with differing payloads.
- Probing many out-of-scope `caseId` values, break-glass abuse, or ping-ponging cases among a small group of staff.
- Outbox backlog, repeated consumer errors, and discrepancies between case state and displayed projections.

Alert thresholds should reflect real traffic, shift schedules, and operational workflows; many transfers can stem from a legitimate shift change. When investigating, correlate ownership events with approval events and related business actions via `correlationId` or request identifiers.

An ownership management feature meets requirements when verifiable evidence supports the following statements:

1. It can be explained why the actor was allowed to act on that exact case, in that tenant, at that time.
2. There is only one active owner, and every transition obeys state and recipient eligibility rules.
3. Concurrent requests and retries never lose accountability or duplicate business effects.
4. Case transfers never erase approvals, limits, or separation-of-duties requirements.
5. Accountability can be recovered when staff leave a shift, are deactivated, or the system encounters failures.
6. Audits link committed changes to the actor and original command without exposing excessive data.

Ownership must be enforced end-to-end from the API to transactions and operational jobs. The `ownerId` field only represents current state; safety comes from the conditions governing every path that changes that state.
