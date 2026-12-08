# Transition rollback — Safe reversal of state transitions

## 1. Why is rollback a business logic security concern?

In a business system, state is not merely a display label. It governs whether a record can still be edited, which approval evidence is valid, and which jobs are allowed to produce financial effects.

Suppose a payment order has moved through these steps:

```text
DRAFT → PENDING_APPROVAL → APPROVED → EXECUTING → PAID
```

Upon discovering incorrect details, a user may want to "go back to the previous step." If the application simply executes `state = previousState`, this operation can open an attack path:

- Moving an already paid payment order back into a state permitted to pay again.
- Revoking approval while leaving a pending funds-transfer job queued to run.
- Allowing amount edits and then continuing to use an approval meant for the old amount.
- Replaying an old revocation request to affect a new approval round.
- Using record-creation permissions to invoke a revocation feature meant only for approval managers.

Within business logic security, **a post-commit transition rollback must be designed as a new business action**, with its own permissions, conditions, effects, and audit trail. Permission to perform this action cannot be inferred solely from permission to perform the prior forward step.

After this lesson, you should be able to distinguish types of rollback, define safe revocation conditions, handle races with execution tasks, and test abuse vectors targeting backward paths in a state machine.

## 2. Distinguishing four easily confused concepts

| Concept | When does it happen? | Meaning | Limits to remember |
| --- | --- | --- | --- |
| Database transaction rollback | Changes belong to an uncommitted transaction | Discards data changes within that transaction's scope | Does not automatically undo emails, HTTP requests, or external transactions already executed |
| Reverse state transition | A business step committed yet policy still permits revocation | Creates a new transition to invalidate or move the record into a rework state | Must evaluate current state, current permissions, and already-triggered effects |
| Compensating transaction (compensation) | An effect already occurred and cannot be erased by local rollback | Executes a new action, such as refunding a captured charge | Can be asynchronous, can fail, and does not necessarily restore the world to its exact initial state |
| Snapshot or backup restore | Operational data recovery after an incident | Restores part or all of data per operational procedures | Does not replace business revocation APIs; requires reconciliation against external effects |

For example, if a transaction updating a payment order and writing an audit fails before commit, the database can discard both changes. If the application already called the provider and funds moved, rolling back a subsequent transaction does not pull the money back.

Another scenario is an attacker trying to push the system back into an old state to exploit old permissions or old evidence. That is rollback-path abuse, not a valid undo simply because the target state existed earlier in history.

## 3. Running business model

Consider a payment order with these states:

| State | Meaning |
| --- | --- |
| `DRAFT` | Creator is preparing the content |
| `PENDING_APPROVAL` | Content has been submitted for approval |
| `APPROVED` | Valid approval exists for current content and approval round |
| `REVIEW_REQUIRED` | Approval was revoked; record must be reviewed and resubmitted |
| `EXECUTING` | System has claimed responsibility for executing a specific transfer instruction |
| `PAID` | Evidence of successful payment exists |

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit for approval
    PENDING_APPROVAL --> APPROVED: Valid approval
    APPROVED --> REVIEW_REQUIRED: Revoke approval
    REVIEW_REQUIRED --> PENDING_APPROVAL: Review and resubmit
    APPROVED --> EXECUTING: Atomic execution claim
    EXECUTING --> PAID: Confirm payment
```

The diagram shows only edges needed for this lesson. Rejection, cancellation, execution failure, reconciliation, and refund branches must be designed separately when implementing a real system.

Here, the rollback of the approval step is `APPROVED → REVIEW_REQUIRED`. We intentionally do not return to `DRAFT` while leaving all other attributes intact: revocation must invalidate the old approval and force the record through required checks again.

Example rules:

1. Only an actor with permission to revoke approval on that exact payment order may perform it.
2. The payment order must still be `APPROVED` and no execution process may have claimed processing rights yet.
3. All active approvals for the current round are marked revoked.
4. Both `version` and `approval_round` increment; counters never roll backward.
5. Revocation, audit, outbox, and idempotency result commit in the same local transaction.
6. From `EXECUTING` onward, appropriate execution-handling or reconciliation workflows must be used rather than calling the pre-execution revocation path.

This is the policy of the example, not an assertion that every organization must use the same state names or authorized roles.

## 4. Invariants that must remain true after rollback

Before writing endpoints, describe the conditions that must hold across every allowed execution schedule.

| Invariant | What can break if only changing the state label | Design measure |
| --- | --- | --- |
| No execution without an active approval | Worker uses a task created before approval was revoked | Bind tasks to approval round and claim execution via atomic update |
| Approval applies only to exact content | Changing payee or amount after rollback while reusing old signature | Bind approval to round and fingerprint of approved business data |
| A financial effect is not duplicated by retries | Same transfer instruction sent multiple times with new IDs | Durable execution commands and external-effect idempotency |
| Permissions scoped to the object | User with general role revokes another tenant's record | Take tenant from trusted identity and check object-level permissions |
| History is not rewritten | Deleting old approvals erases evidence that approval once occurred | Keep old records, record revoked status, and append new events |
| Versions move forward | Resetting version makes stale requests match again | Increment version after each relevant change |
| Time-limited validity is not resurrected | Old snapshot restores expired permissions, limits, or quotes | Re-evaluate against current time and current policies |
| Resources are refunded once if applicable | Retrying revocation credits balances or inventory twice | Ledger or release records with business-unique keys |

### 4.1. State steps back, history moves forward

Example record:

```text
Before revocation: state=APPROVED,        version=18, approval_round=3
After revocation:  state=REVIEW_REQUIRED, version=19, approval_round=4
```

Round 3 still appears in history, but approvals from that round no longer grant execution authority. The next submission for approval uses round 4 per the example policy.

If version also rolled back from 18 to 12, a request carrying `expectedVersion=12` could accidentally match again. Monotonic counters distinguish times a record shares the same state label across different business moments.

### 4.2. Do not blindly restore entire snapshots

Suppose the pre-approval snapshot recorded payee A, amount 10 million, and an old contact address. Afterward, legitimate updates occurred to contact address, anti-fraud flags, or access permissions.

Restoring the whole snapshot to "undo approve" can wipe out those independent changes. A revocation action should update only the fields owned by its business contract. Editing payment order content is a separate action with its own checks and versioning.

## 5. What does a dangerous design look like?

```java
// Unsafe example: client decides target state.
public void rollback(UUID requestId, String previousState) {
    PurchaseRequest request = repository.findById(requestId).orElseThrow();
    request.setState(previousState);
    repository.save(request);
}
```

The problems do not lie in Java syntax:

- Fails to identify which records the caller is allowed to operate on.
- Trusts client-supplied `previousState`.
- Does not check version or source state.
- Does not invalidate approvals, execution commands, or tokens from the old round.
- Does not check whether external effects have already begun.
- Lacks a retry contract and does not capture business intent.

Replacing `previousState` with `history.getLastState()` still does not solve the problem. A state that existed in the past does not prove returning to that state is currently allowed.

Another dangerous pattern is handling exceptions by opening a new transaction to write back `oldState`:

```text
Transaction A: updates some data then hits an error
Catch exception: Transaction B sets state back to oldState
```

If A properly rolled back, B can overwrite newer changes from another process. If A committed or triggered external effects, B merely obscures those effects. Commit boundaries and effect status must be determined before choosing local rollback or compensation.

## 6. Designing business-intent APIs

Instead of exposing a generic `PATCH state=...` API, express the specific action:

```http
POST /purchase-requests/8a81.../approval-revocations
Authorization: Bearer <access-token>
Idempotency-Key: 8dd01051-f3be-4fa1-85f0-d6ae5028089c
Content-Type: application/json

{
  "expectedVersion": 18,
  "reason": "Payee details need re-verification"
}
```

The server determines the target state and the acting user's identity. If the system includes a UI tenant selector, the selected tenant must still be verified against identity and permissions; never trust an arbitrary `tenantId` in the body.

A committed result can be represented as:

```json
{
  "commandId": "5b8b7d6b-2f07-4b60-b9b8-d417b8cdf6c9",
  "requestId": "8a81...",
  "stateAfterCommand": "REVIEW_REQUIRED",
  "appliedVersion": 19,
  "approvalRoundAfterCommand": 4
}
```

`stateAfterCommand` is the outcome at the time the command was applied. When replaying the request hours later, this idempotency result does not promise the record's current state is still `REVIEW_REQUIRED`. Clients should read the current resource to update UI in real time.

Outcome groups must be clearly defined in the API contract:

| Scenario | Desired behavior |
| --- | --- |
| Invalid identity | Reject before business processing |
| No permission on the record | Reject per system response policy; avoid object data disclosure |
| Version mismatch | Report conflict; require user to review data again |
| Already entered `EXECUTING` or `PAID` | Reject pre-execution revocation; direct to appropriate handling flow |
| Same key, same content, already succeeded | Return prior command result after appropriate access checks |
| Same key but different content | Report idempotency conflict; do not interpret as a new command |

For example, HTTP `409` can be used for version or state conflicts. Specific status codes must align with the system's API standards; HTTP codes alone do not protect invariants.

## 7. What must transition guards check?

A complete guard typically combines multiple condition classes:

```text
can_revoke =
    valid_identity
    AND matching_tenant_scope
    AND has_object_permission
    AND satisfies_segregation_of_duties
    AND state == APPROVED
    AND version == expectedVersion
    AND not_yet_claimed_for_execution
    AND within_business_revocation_conditions
```

Those conditions must remain true when the update takes effect. Checking in a controller and writing a few statements later without locks or conditional updates leaves a race window.

Easy-to-miss points:

- **Object-level permissions:** holding a manager role in unit A does not mean authority to revoke payment orders in unit B.
- **Segregation of duties:** if policy forbids creators from self-approving, revocation and resubmission paths must not drop creator identity or edit history to bypass this rule.
- **Deadlines:** revocation time limits must be evaluated by the server. Never take clocks from requests or restore expired deadlines from snapshots.
- **Approval evidence:** old signatures, confirmation codes, or approval tokens must not authorize a new round.
- **Sensitivity level:** for operations requiring step-up authentication or dual approval, rollback must follow corresponding policies as well.

If permissions come from an external system that cannot participate in the same transaction, explicitly define the acceptable revocation lag. Never claim atomicity across two systems simply because the permission check runs inside a transaction-annotated method.

## 8. Local transaction design

### 8.1. Minimum data in the example

The example uses these record groups inside a single transaction-capable database:

| Data group | Notable fields |
| --- | --- |
| `purchase_request` | `id`, `tenant_id`, `state`, `version`, `approval_round`, `execution_ref` |
| `request_approval` | Request, approval round, content fingerprint, status, revocation info |
| `rollback_command` | Tenant, request, actor, operation, key, fingerprint, applied result |
| `workflow_audit` | Command, actor, source/target state, source/target version, reason, timestamp |
| `outbox` | Event ID, command ID, event type, and payload to emit after commit |

For this example, the idempotency key is scoped as:

```text
UNIQUE(tenant_id, request_id, actor_id, operation, idempotency_key)
```

Scoping by request is an intentional choice. Using the same key on another request belongs to a different scope. If an API chooses a broader scope, such as tenant + actor + operation, cross-request key conflicts must be handled with a matching unique constraint.

Every revocation path for the same request in the example locks the `purchase_request` row before reading or writing `rollback_command`. Thus calls within the same scope are serialized on the same record; the unique constraint remains the database defense layer.

### 8.2. Processing order

```text
BEGIN
  1. Lock the record by tenant and id.
  2. Check current permissions on the record.
  3. Look up idempotency result within the same scope.
     - If found and fingerprint matches: return stored result.
     - If found with different fingerprint: report conflict.
  4. Check version, state, and revocation conditions.
  5. Revoke active approvals from the old round.
  6. Update state, increment version and approval_round.
  7. Write audit, outbox, and command result.
COMMIT
```

Checking idempotency before the version guard allows a succeeded request to be retried with its original `expectedVersion`. Reversing that order would reject a valid retry because the first execution itself incremented the version.

Permission checks must still precede returning stored data. An idempotency key is not an authentication credential and does not replace access permissions. Result-reading policies must also be explicit when an actor's permissions have changed.

### 8.3. Java service example

The snippet below illustrates a service design using Spring transactions. Repositories, policies, and types are components to implement for a specific system; this is not a complete standalone application.

Assume all repositories share a transaction manager and database; `lockForUpdate` acquires a real row lock held until transaction end. The example does not yet include quota reservations, ledger postings, or inventory holds. If the business includes such effects, add corresponding handling instead of copying this template verbatim.

```java
@Service
public class ApprovalRevocationService {
    // Constructor injection for dependencies omitted.
    private final PurchaseRequestRepository requests;
    private final ApprovalRepository approvals;
    private final RollbackCommandRepository commands;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final RevocationPolicy policy;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public RollbackResult revokeApproval(
            Actor actor,
            RevokeApprovalCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        PurchaseRequest current = requests.lockForUpdate(
                actor.tenantId(), command.requestId())
            .orElseThrow(RequestNotFoundException::new);

        // Check current permissions and object scope.
        // State guard is checked separately below.
        policy.requireApprovalRevocationPermission(actor, current);

        CommandScope scope = new CommandScope(
                actor.tenantId(),
                current.id(),
                actor.id(),
                "REVOKE_APPROVAL",
                command.idempotencyKey());

        // Fingerprint from stable canonical representation of operation,
        // requestId, expectedVersion, and reason per API contract.
        String fingerprint = fingerprints.forRevocation(command);

        var existing = commands.find(scope);
        if (existing.isPresent()) {
            if (!existing.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return existing.get().result();
        }

        if (current.version() != command.expectedVersion()) {
            throw new StaleVersionException();
        }

        if (current.state() != RequestState.APPROVED
                || current.executionRef() != null) {
            throw new TransitionNotAllowedException();
        }

        // Includes deadlines and business-specific conditions.
        policy.requireRevocationConditions(actor, current);

        UUID commandId = UUID.randomUUID();
        long oldVersion = current.version();
        long oldRound = current.approvalRound();

        approvals.revokeActiveApprovals(
                actor.tenantId(), current.id(), oldRound,
                commandId, actor.id());

        int changed = requests.moveApprovedToReviewRequired(
                actor.tenantId(), current.id(), oldVersion);
        if (changed != 1) {
            throw new ConcurrentTransitionException();
        }

        RollbackResult result = new RollbackResult(
                commandId,
                current.id(),
                RequestState.REVIEW_REQUIRED,
                oldVersion + 1,
                oldRound + 1);

        audits.appendApprovalRevoked(
                commandId, actor, current,
                result, command.reason());

        outbox.appendApprovalRevoked(
                UUID.randomUUID(), commandId,
                actor.tenantId(), current.id(),
                oldRound, result.approvalRoundAfterCommand(),
                result.appliedVersion());

        commands.insert(scope, fingerprint, result);
        return result;
    }
}
```

`final` dependencies must be initialized via constructor in real code. With standard Spring proxy-based transaction management, calls must pass through the managed bean for the annotation to take effect; an internal call within the same instance does not start a new transaction boundary.

The main update method can use a statement like the following, illustrated in PostgreSQL:

```sql
UPDATE purchase_request
SET state = 'REVIEW_REQUIRED',
    version = version + 1,
    approval_round = approval_round + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenantId
  AND id = :requestId
  AND state = 'APPROVED'
  AND version = :expectedVersion
  AND execution_ref IS NULL;
```

Values prefixed with `:` are data-access bind parameters, not strings concatenated from input. Treat as successful only when the updated row count equals 1.

The example both locks the row and uses conditional update predicates so the repository contract states transition conditions explicitly. You may choose an optimistic concurrency design using only conditional updates, but then all related operations, idempotency conflicts, and transaction retries must be designed accordingly. An unlocked read followed by an overwrite does not achieve the same properties.

### 8.4. Conditions for transactions to genuinely protect invariants

- Never call the funds-transfer system inside this revocation transaction.
- Never publish events straight to a broker before commit; write to the outbox in the same transaction.
- Never swallow exceptions and return success when a mandatory step fails.
- Never persist mandatory audits in an independent transaction and treat that as proof the main transaction committed.
- Ensure other write paths also follow the state transition and version protocol. Admin SQL bypassing the rules can break invariants.
- Keep transactions short with consistent lock ordering. On deadlocks or serialization failures, retry only classified transient errors, bounded in count, using the appropriate command identifier.

If writing the mandatory audit fails, this example cancels both the revocation and the idempotency result. A subsequent call can retry because no successful command committed. The system may separately log the failed attempt, kept distinct from a completed revocation event.

## 9. Race between revocation and execution

Dangerous scenario:

```text
Worker reads APPROVED.
Manager revokes, commits REVIEW_REQUIRED.
Worker uses the stale read to disburse funds.
```

Re-checking right before the HTTP request still leaves a gap between check and send. A decisive database boundary is needed: **claiming execution rights via an atomic transition**.

For example, the worker generates `executionId` and executes in its own transaction:

```sql
UPDATE purchase_request
SET state = 'EXECUTING',
    execution_ref = :executionId,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenantId
  AND id = :requestId
  AND state = 'APPROVED'
  AND version = :approvedVersion
  AND approval_round = :approvedRound
  AND execution_ref IS NULL;
```

Only when exactly one row is updated does the worker write the durable execution instruction and corresponding outbox entry in the same transaction. After commit, the dispatcher uses the stored execution identifier to interact with the provider.

Two valid outcomes of the race:

| Side winning the mutation first | Revocation outcome | Execution outcome |
| --- | --- | --- |
| Revocation | Commits `REVIEW_REQUIRED`, increments version and round | Fails to claim execution rights from the old approval |
| Execution worker | Rejected because record already moved to `EXECUTING` | Proceeds to process the claimed execution instruction |

The worker is considered to have started execution at this claim point, even before the HTTP request is sent. That is the business boundary chosen to eliminate the race window. Cancelling after this point requires a dedicated cancellation protocol coordinating the worker and provider.

If the worker crashes after committing `EXECUTING`, recovery must resume or reconcile **the exact same execution instruction**. Never flip back to `APPROVED` to create a new instruction. Retrying to the provider uses the same transfer-effect idempotency key if supported by the provider, subject to their actual scope and retention guarantees.

## 10. Invalidating stale tasks, tokens, and callbacks

Changing state in the main table is not enough if the system has queues or temporary authorization mechanisms.

An event or task might carry:

```json
{
  "eventId": "cebc1f11-11a0-454a-ad2f-d91c6f6d7c83",
  "requestId": "8a81...",
  "approvalRound": 3,
  "approvedVersion": 18,
  "eventType": "ApprovalGranted"
}
```

After revocation, the record is at round 4 and version 19. Tasks from round 3 must not grant execution rights in round 4, even if the event arrives late or is replayed.

Control layers serve distinct roles:

- Message source authentication tells whether the message came from a trusted source.
- Deduplication by event ID avoids processing the same message twice.
- Checking round, version, and current state rejects stale messages.
- Atomic execution-claim transition resolves races with revocation.

Deduplication alone is not enough: an old event never seen before is still new to the dedupe table. Signature checks alone are not enough either: a valid signature proves source and integrity under the signing scheme, not that the action remains permitted right now.

If using approval tokens, bind tokens to request, tenant, action, approval round, expiration, and protected content. Authorization checks must verify against current server-side validity. An unexpired self-contained token must never resurrect a revoked approval.

Payment callbacks are processed against the execution instruction they reference, after authenticating the source and verifying corresponding state. Never use a late callback to arbitrarily revert a record to an old state, nor ignore evidence that funds actually moved just because a record's status label looks unexpected; discrepancies require reconciliation.

## 11. When is compensation needed?

For effects crossing local transaction boundaries, the question is no longer merely "where to set state back to." You must know what actually happened.

| Observed condition | Handling direction |
| --- | --- |
| Execution not claimed, no external effects | Can revoke locally if guards hold |
| Execution claimed, unknown whether external request was received | Keep a state reflecting in-progress or unknown; reconcile by execution identifier |
| Provider confirms definitive failure and no effect | Transition via failure-handling workflow; reopen only after old instruction is safely closed |
| Provider confirms success | Record payment; if reversal is needed, initiate a separate refund workflow |
| Compensation sent yet outcome unknown | Track and reconcile that exact compensation instruction; never create a new instruction merely due to timeout |

**Timeouts do not prove failure.** The provider may have moved money while the response was lost. Moving the record back to `APPROVED` or `DRAFT` at this moment could allow a second disbursement.

A refund workflow can have its own lifecycle:

```text
REFUND_REQUESTED → REFUND_PROCESSING → REFUNDED
                                  ↘ REFUND_RECONCILING
```

It requires its own permissions, reference to the original transaction, refundable amount limits, separate idempotency, and separate auditing. Refunds may also incur fees, exchange rate differences, or settlement delays; therefore compensation does not mean restoring everything exactly as if no transaction occurred.

When a process spans multiple services, a saga can coordinate forward and compensating steps. Each compensating step remains a conditional business operation that can fail, requires safe retries, and may need manual intervention. Naming a method `compensate()` does not create a distributed transaction.

## 12. When rollback involves money, inventory, or limits

The service example above did not include these resources. When adding them, expand invariants and the data model.

### 12.1. Releasing reserved limits or balances

Suppose an approval reserved 10 million. Revocation may need to release that exact reservation, rather than adding 10 million to an aggregate balance per incoming request.

One way to model this:

```text
Reservation R-431:
  owner_request = request-123
  approval_round = 3
  amount = 10_000_000 VND
  status = HELD

Release:
  transition R-431 from HELD to RELEASED via conditional update
  record release effect with a unique business identifier
```

If resources share the same database, updating reservation state and request state can share one transaction. If reservations live in another service, an idempotent release command and tracked status are required; never declare release finished simply upon inserting an outbox command.

In event-driven designs, handle out-of-order cases where release arrives before reserve. Never treat a release finding "reservation not seen yet" as a final success and let a late reserve command create an orphaned hold. The protocol needs ordering, versioning, or cancellation tombstones sufficient to prevent old effects from reappearing.

### 12.2. Ledgers

If the system uses a ledger, undoing a posted entry is typically represented by a reversing or adjusting entry with references, per that ledger's rules. Never edit history to pretend the disbursement never existed.

Invariants must be checked against recorded amounts plus amounts held by concurrent commands. For instance, total completed refunds plus refunds currently claimed for processing must not exceed the refundable cap. Checking only completed refunds lets two concurrent refund commands both pass.

### 12.3. Inventory and point-in-time data

Inventory releases must reference the exact reservation, quantity, and warehouse. An old inventory snapshot cannot overwrite current stock levels because the warehouse may have processed other orders since.

Similarly, rollback does not automatically restore expired promo codes, stale quotes, or revoked limits. When a record is resubmitted, the server computes and checks against the active business contract; clients must not lock in prices merely by replaying previously accepted data.

## 13. Idempotency does not replace business invariants

Two idempotency layers are often conflated:

| Layer | Question solved |
| --- | --- |
| Revocation API idempotency | If the same revocation intent is resent, does it produce extra effects? |
| Business effect idempotency | If a transfer or resource release instruction is redelivered, does it execute twice? |

A revocation API returning an old response does not guarantee the provider did not receive two transfer instructions. Conversely, a provider supporting idempotency does not guarantee the application checked revocation permissions properly.

Useful rules:

1. Define clear key scopes and enforce them with matching unique constraints.
2. Fingerprints cover intent-defining data; use stable canonicalization, never arbitrary JSON string hashes with unstable field order.
3. Same key with different content must be rejected, even if only `expectedVersion` differs per the example contract.
4. Store successful results in the same transaction as local effects.
5. Separate a new revocation in a new round from retries of an old one; never rotate keys automatically when retrying after network errors.
6. After idempotency data expires, guards, versions, and business constraints must still prevent wrong effects. TTL is not the sole defense mechanism.

For example, a record was revoked at version 19 and later re-approved at version 23. An old request carrying the old key must return the old command result if still retained, rather than revoking the new round. If the idempotency record has expired, `expectedVersion=18` must still be rejected.

## 14. Auditing, observability, and recovery

An audit of a successful revocation should answer:

- Who acted, in which tenant and organizational scope?
- Which record and approval round were operated on?
- What were the before and after states, versions, and rounds?
- Why was it revoked, by which command ID, and with which related events?
- Which approvals, reservations, or execution commands were involved?

Never log access tokens, approval tokens, or sensitive payment details. Reason fields need length bounds, access controls, and proper output escaping when displayed. Structured audits do not mean every user-supplied string is safe to render raw.

Signals worth monitoring:

| Signal | What to inspect |
| --- | --- |
| Many revocations rejected due to state | Buggy client, user mistake, or probing state machine edges? |
| Repeated key with multiple fingerprints | Misused client key reuse or deliberate payload tampering? |
| Events continually carrying old rounds | Lagging queue, broken consumer logic, or replays? |
| Records stuck in `EXECUTING` | Dead worker, lost response, or reconciliation error? |
| Revoked records with dangling resource holds | Missing step in release protocol or consumer? |

Recovery runbooks should rely on commands and external evidence. If administrative intervention is required, execute an appropriately authorized business command checking state and writing audits. Manually editing a `state` column can create states that related tables cannot explain.

## 15. Testing logic-attack scenarios

Testing should not stop at verifying the endpoint returns `200` or the state name changes. Verify related records and forbidden effects as well.

| Scenario | Outcome to prove |
| --- | --- |
| Unauthorized user invokes revocation on record | State, approvals, commands, and success outbox remain unchanged |
| Tenant A actor uses tenant B record ID | Does not read or modify data outside permitted scope |
| Creator uses revocation path to bypass segregation of duties | Creator identity preserved and policy-violating self-approval blocked |
| Client adds `targetState=APPROVED` or price fields | Does not control transition or out-of-contract data |
| Valid revocation from `APPROVED` | Increments version and round, invalidates approvals, writes one command and event |
| Resending same key and content after success | Receives same command result; does not bump version or release resources again |
| Using same key with different reason or version | Idempotency conflict, no new effects |
| Using new key with stale version | Rejected as stale data |
| Revocation from `EXECUTING` or `PAID` | Does not reopen payment capability; triggers no silent refund |
| Replaying approval token or event from old round | Grants no execution rights in new round |
| Retrying old revocation command after new round approval | Does not unintentionally revoke new round |
| Audit or outbox insert fails | Entire revocation transaction rolls back; no partial success |
| Response lost after commit | Retry finds stored command and does not re-execute |
| Provider times out during execution | Does not revert record to a state permitting a second payout |
| Two release or refund requests run concurrently | Does not release or refund beyond permitted resources |
| Actor's permissions revoked before retry | Response honors current permissions; key does not become an unauthorized access path |

### 15.1. Testing the revocation vs. execution race

Use two independent transactions on a database with locking behavior matching deployment. Tests should coordinate synchronization points with barriers or latches rather than relying on `sleep` and hoping threads collide.

Two schedules to test intentionally:

```text
Schedule A:
  T1 locks APPROVED record to revoke.
  T2 attempts to claim execution and must wait or fail per locking mechanics.
  T1 commits REVIEW_REQUIRED.
  T2 must not create a valid execution command from the old round.

Schedule B:
  T2 claims execution and commits EXECUTING with execution command.
  T1 attempts revocation.
  T1 must be rejected, without cancelling approvals or silently releasing resources.
```

Not every engine must return the exact same concurrency error type. Prove that final committed outcomes never simultaneously include both "revocation succeeded before execution" and "claimed execution from that exact revoked approval."

### 15.2. Testing faults at commit boundaries

Inject controlled faults at:

1. After modifying approvals but before changing state.
2. After changing state but before writing audit or outbox.
3. After writing outbox but before commit.
4. After commit but before response reaches the client.

The first three points must leave no half-completed successful revocation behind. The last point must recover via retry and idempotency. If you only mock repositories, you have not tested real database commit, rollback, and locking properties.

### 15.3. Action-sequence testing

Beyond isolated tests, generate action sequences:

```text
submit → approve → revoke → retry revoke
       → edit → resubmit → approve
       → replay old event → claim execution
```

After every action, check invariants: no valid execution without round-matched approval; versions never decrease; old approvals are never reactivated; total resource effects stay within quota. This uncovers bugs appearing only across multiple forward and backward rounds.

## 16. Design mistakes to avoid during implementation

| Practice | Why error-prone | Alternative |
| --- | --- | --- |
| Resetting `state` from history | Fails to check whether reversal is currently allowed | Named transition with dedicated guards |
| Decrementing version to an old value | Allows stale requests to match again | Forward-only version and approval round |
| Deleting old approvals | Loses evidence and blurs rounds | Preserve history, mark revocation explicitly |
| Treating UI button hiding as enough | Callers still send raw HTTP requests | Check permissions and transitions server-side |
| Calling HTTP inside transaction expecting rollback | External effects do not auto-cancel | Durable commands, outbox, idempotency, reconciliation |
| Having workers read `APPROVED` then disburse | Race window with revocation | Atomic execution claim first |
| Marking timeouts as definitive failures | Risks double disbursement when first succeeded | Store unknown state and reconcile |
| Crediting resources back per request | Retries multiply resources | Reference specific reservation or ledger entry |
| Trusting validly signed events forever | Ignores revoked approvals | Check current round, state, and conditions |
| Manually editing state during recovery | Bypasses approvals, ledgers, outbox, and active instructions | Evidence-backed recovery workflow with audit |

## 17. Self-practice exercise

Design approval revocation for a payment order following this lesson's model, then extend it with quota reservations residing in another service.

Specify concretely:

1. Who may revoke and how that permission is scoped per record?
2. At what point does the pre-execution revocation path close?
3. By what mechanism are approvals, tokens, and tasks from the old round invalidated?
4. When revocation has committed yet the quota-release command has not reached the other service, what state does the system display?
5. What prevents a late reserve command from resurrecting a cancelled reservation?
6. When replaying an old request after a new approval round, which data distinguishes a retry from a new revocation intent?
7. Which invariants must be checked when a success callback arrives after a timeout?

A satisfactory design must explain the state of the record, approval evidence, related resources, and external effects at each failure point. Simply listing state names or adding a `rollback()` method is insufficient to prove backward paths are protected.
