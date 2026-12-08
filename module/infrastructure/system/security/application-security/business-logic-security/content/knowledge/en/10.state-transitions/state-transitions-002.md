# Forbidden transition handling

In an approval workflow, knowing the list of valid states is not enough to protect the business logic. The system must also determine who is allowed to perform which action, from which state, with what data and evidence, and then reject every path that does not satisfy those rules.

An HTTP request can be syntactically valid, the sender authenticated, and the record ID existing, yet the action must still be blocked. For example, a user calls the approve API directly while the record is still a draft, self-approves their own request, reuses an approval decision after editing the amount, or sends cancel and approve commands concurrently.

This lesson belongs to the **State Transitions** topic in business logic security. The focus is on handling disallowed state transitions so that business data is not altered, unauthorized side effects are not created, and the user can still recover a valid workflow path.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish nonexistent transition edges, insufficient caller permissions, unmet business preconditions, and conflicts caused by stale data.
- Design server-side state transition control points following a default-deny principle.
- Keep checks, state updates, and event recording within an appropriate transaction boundary.
- Handle retries, duplicate requests, and concurrency without opening additional approval bypass paths.
- Translate rejection rules into verifiable test scenarios.

## 2. When is a state transition allowed?

Consider a purchase request record with these states:

| State | Meaning in this example |
|---|---|
| `DRAFT` | The creator is drafting the record and has not submitted it for review |
| `PENDING_APPROVAL` | The content has been frozen for review by an authorized person |
| `APPROVED` | A specific version of the content has been approved |
| `CANCELLED` | The record has been cancelled according to this workflow's rules |

The illustrative workflow permits:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: SUBMIT
    DRAFT --> CANCELLED: CANCEL
    PENDING_APPROVAL --> APPROVED: APPROVE
    PENDING_APPROVAL --> CANCELLED: CANCEL
```

There is no `DRAFT → APPROVED` edge. In this example, there is also no direct cancellation operation after approval; if the business needs to revoke a decision, a separate revocation process must be designed. Terminal states or reopening capabilities are always decisions of each specific business, not a universal rule for all applications.

The allowance decision can be described by the expression:

```text
allow(actor, object, command, input) =
    object_is_in_actor_scope
    AND command_is_defined_for_current_state
    AND actor_can_perform_command_on_this_object
    AND business_guards_hold
    AND evidence_matches_current_content
    AND concurrent_update_is_controlled
```

These are conditions that must all hold together; the actual evaluation order should avoid unauthorized information disclosure and ensure consistency. Current state, tenant scope, identity, and approval evidence must come from sources trusted by the server. `status`, `role`, `approvedBy`, or `tenantId` fields in a request do not by themselves become valid evidence.

### 2.1. Invariants to protect

Some invariants of the example:

1. A record may only be approved from `PENDING_APPROVAL`.
2. The creator must not self-approve their own record.
3. The approver must have permission on the exact record and sufficient limit for the record's value.
4. The approval decision is bound to the reviewed content version.
5. One valid approval produces only one state change and one corresponding business event.
6. A rejected request must not alter state, amount, approval decision, or business execution queues.

The sixth invariant still allows writing security logs about the blocked attempt. A rejection log is an operational trace, not a successful approval event.

## 3. Classifying rejection reasons

Do not lump every case into a generic "cannot update" message. Different root causes require different remedies and monitoring strategies.

| Scenario | Nature | Desired behavior |
|---|---|---|
| Sending `APPROVE` while in `DRAFT` | Transition edge does not exist | Reject, leave record unchanged |
| Creator self-approves a pending record | Segregation-of-duties violation | Reject even though the transition edge exists |
| Approver belongs to a different tenant | Out of object access scope | Block before disclosing the record's state |
| Pending record exceeds approver's limit | Unmet business guard or authorization policy | Reject or route to a defined escalation flow |
| Screen displays version 8 while stored data is version 9 | Stale data or concurrency | Report conflict, require reload and re-evaluation of the action |
| Retrying the exact request that already succeeded | Replay of the same command | Return stored result if idempotency confirms a match |
| New approve command targeting an already approved record | New command has no valid edge | Apply the defined contract; this example rejects it |
| Record contains an unknown state not understood by the application | Integrity or compatibility violation | Block operation, alert operations, do not guess the state |

An account with an administrator role does not automatically bypass all lifecycle rules. If exceptions are truly needed, the system must model exceptions as separate commands with explicit conditions, authority, and audit trails.

## 4. Designing business commands instead of arbitrary state updates

An API of the following form easily strips away workflow meaning:

```http
PATCH /purchase-requests/PR-240
Content-Type: application/json

{
  "status": "APPROVED",
  "approvedBy": "reviewer-7"
}
```

If the update layer only checks whether `APPROVED` belongs to an enum and saves the object, a caller can jump straight from draft to approved. An enum confirms a value exists; it does not confirm a path is valid.

Intent should be expressed via commands:

```http
POST /purchase-requests/PR-240/approve
Idempotency-Key: 6bf2b3bc-approval-attempt-01
Content-Type: application/json

{
  "expectedVersion": 8,
  "comment": "Reviewed request content"
}
```

The server determines the target state, the approver, and the decision timestamp. `expectedVersion` is a condition to detect stale data, not the source of truth for the current version.

If a generic API still accepts `status`, the server must still map that change into a controlled command and run all rules. Renaming endpoints only clarifies the contract; it does not create security on its own.

### 4.1. A single enforcement point

State transition controls need to sit at the application or domain boundary through which every data write path must pass:

```text
HTTP controller ─────┐
Message consumer ────┼──> Command handler / domain policy ──> Transaction ──> Database
Admin action ────────┤
Scheduled job ───────┘
```

The UI can hide the approve button to guide users, but the handler must still validate when receiving the command. Similarly, a consumer or admin tool calling a repository directly to modify state can create a bypass around the rules.

Special data-correction mechanisms must also have clear scope and authority. Avoid scattering methods like `setStatus()` or `saveAnyState()` as public APIs for arbitrary use across the application.

## 5. Processing flow when receiving a command

A typical processing flow:

1. Authenticate the caller, validate command structure and allowed fields.
2. Open a transaction covering the data that must be checked and updated atomically.
3. Load the record within the permitted object access scope; lock or establish appropriate concurrency control.
4. Check permission to perform the action type on the record, avoiding state errors that leak information to unauthorized callers.
5. If idempotency is used, determine whether the command is a matching replay of a stored result.
6. For a new command, check version, transition edge, guards, content-dependent permissions, and relevant evidence.
7. Update the state and accompanying data; write a success audit and outbox record within the same transaction if applicable.
8. Commit before returning the success result. Another component reads the outbox to execute side effects.

A rejection during validation steps must terminate without leaving partial business updates behind. A command in the wrong state must never "fix up" the record into the required source state and continue.

The order of locking the record versus claiming idempotency may vary across designs. The system must pick a consistent order to limit deadlocks and ensure only one execution wins. Do not stitch together scattered checks and assume they form a valid transaction.

## 6. Java example: explicit rejection before mutation

The snippet below illustrates a domain policy. It is skeleton code to explain control boundaries, excluding framework configuration, repositories, or full idempotency mechanics.

```java
enum RequestState {
    DRAFT, PENDING_APPROVAL, APPROVED, CANCELLED
}

enum BusinessError {
    STALE_VERSION,
    TRANSITION_NOT_ALLOWED,
    SELF_APPROVAL_NOT_ALLOWED,
    APPROVAL_LIMIT_EXCEEDED,
    APPROVAL_EVIDENCE_OUTDATED
}

final class BusinessRuleViolation extends RuntimeException {
    private final BusinessError code;

    BusinessRuleViolation(BusinessError code) {
        super(code.name());
        this.code = code;
    }

    BusinessError code() {
        return code;
    }
}

record ActorContext(String tenantId, String userId) {}

record ApprovalAuthority(
        long limitMinorUnits,
        String currency) {}

record PurchaseRequest(
        String id,
        String tenantId,
        String creatorId,
        RequestState state,
        long version,
        long contentRevision,
        long submittedContentRevision,
        long amountMinorUnits,
        String currency) {}

final class ApprovalPolicy {
    void check(
            PurchaseRequest request,
            ActorContext actor,
            ApprovalAuthority authority,
            long expectedVersion) {

        if (request.version() != expectedVersion) {
            throw new BusinessRuleViolation(BusinessError.STALE_VERSION);
        }
        if (request.state() != RequestState.PENDING_APPROVAL) {
            throw new BusinessRuleViolation(
                    BusinessError.TRANSITION_NOT_ALLOWED);
        }
        if (request.creatorId().equals(actor.userId())) {
            throw new BusinessRuleViolation(
                    BusinessError.SELF_APPROVAL_NOT_ALLOWED);
        }
        if (!request.currency().equals(authority.currency())
                || request.amountMinorUnits() > authority.limitMinorUnits()) {
            throw new BusinessRuleViolation(
                    BusinessError.APPROVAL_LIMIT_EXCEEDED);
        }
        if (request.contentRevision() != request.submittedContentRevision()) {
            throw new BusinessRuleViolation(
                    BusinessError.APPROVAL_EVIDENCE_OUTDATED);
        }
    }
}
```

Assumptions of the example:

- `ActorContext` is constructed from a trusted authentication context, not taking identity from a client-supplied body.
- The handler has already loaded the right tenant and checked object permissions before calling the policy. This policy does not replace that authorization layer.
- `ApprovalAuthority` is issued by the server after verifying permissions on the specific record being processed. Amounts and limits use the same currency; the example uses integers in the smallest currency unit.
- Validity of amounts, currency codes, required fields, and revisions is already enforced at data creation or editing boundaries.
- `version` increments on every write protected by concurrency control. `contentRevision` represents only content changes requiring review; `submittedContentRevision` is the content version frozen upon submission.

The policy does not modify objects, send emails, or call payment services. When a condition is not met, it only throws a domain error identifying the cause. All mutations happen after the necessary checks succeed.

### 6.1. Placing the policy in a transactional handler

Application-layer Java pseudocode example:

```java
ApprovalResult approve(ApproveCommand command, ActorContext actor) {
    return transactions.required(() -> {
        // Query by both tenant and id; lock the row until transaction end.
        PurchaseRequest request = repository
                .findForUpdate(actor.tenantId(), command.requestId())
                .orElseThrow(ResourceNotFound::new);

        // Check current permissions before even returning a replay result.
        authorizer.requireApprovalAccess(actor, request);

        // Idempotency key partitioned by tenant, actor, and command type.
        // claimOrReplay uses a unique constraint in durable storage.
        CommandClaim claim = commandLog.claimOrReplay(
                actor, "APPROVE", command.idempotencyKey(),
                fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            return claim.savedApprovalResult();
        }

        ApprovalAuthority authority =
                authorizer.requireApprovalAuthority(actor, request);
        approvalPolicy.check(request, actor, authority,
                command.expectedVersion());

        int changed = repository.approveIfPending(
                request.tenantId(), request.id(), request.version(),
                actor.userId(), clock.instant());

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        audit.appendApproval(request.id(), actor.userId(),
                request.contentRevision());
        outbox.appendApprovalGranted(request.id(), request.version() + 1,
                request.contentRevision());

        ApprovalResult result = new ApprovalResult(
                request.id(), RequestState.APPROVED, request.version() + 1);
        commandLog.complete(claim, result);
        return result;
    });
}
```

Names like `transactions`, `commandLog`, and `repository` are abstract ports. Required implementation contracts:

- `transactions.required` only returns the result externally after a successful commit. Domain errors and persistence errors must roll back changes in this transaction.
- Locking the row, updating the record, writing the success audit, outbox, and idempotency result share the same database transaction in the illustrated design.
- `fingerprintOf(command)` covers the object identifier and all semantically meaningful fields, including the expected version; do not hash only part of the body while ignoring the path.
- `claimOrReplay` rejects the same key with a different fingerprint, while resolving key contention through database uniqueness. An in-progress record must not be treated as completed.
- `requireApprovalAccess` checks permission to view and perform the command type at call time. Guards meant only for a fresh approval, such as pending state or new decision limit, are evaluated after the replay branch.
- If permissions or limits reside in a data source that can change concurrently, a corresponding locking mechanism, policy version, or consistency guarantee must be defined. Locking only the record row does not lock all related authorization data.

In this design, when a business error rolls back the transaction, the new claim record also rolls back; a rejected error is not saved as a successful approval. If failed outcomes also need to be remembered for idempotency, the contract and transaction for that outcome must be designed separately.

## 7. Blocking the race between check and update

The following check can be correct when run sequentially yet still fail under two concurrent requests:

```java
// Prone to race condition without another protection mechanism.
PurchaseRequest request = repository.findById(id);
if (request.state() == RequestState.PENDING_APPROVAL) {
    repository.setState(id, RequestState.APPROVED);
}
```

Between the read and the write, another request may have cancelled the record. The approve command still overwrites `CANCELLED` into `APPROVED`. A forbidden transition edge occurs through concurrency even though every code branch has an `if`.

### 7.1. Two common control approaches

| Approach | How it protects | What to watch out for |
|---|---|---|
| Pessimistic locking | Read the row with a write lock, check, and modify in the same transaction | Every related write path must comply; lock ordering and transaction duration must be reasonable |
| Conditional update with version | Write only if state and version remain as checked | Must check updated row count and roll back all related changes on failure |

A conditional update statement may look like:

```sql
UPDATE purchase_request
SET state = 'APPROVED',
    approved_by = :actor_id,
    approved_at = :approved_at,
    approved_content_revision = content_revision,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND content_revision = submitted_content_revision;
```

The placeholder syntax here illustrates bind parameters. The statement only reinforces certain data conditions; it does not replace authenticating the caller, object authorization, or limit checks.

- **One row updated:** the operation passed the statement's conditions; the transaction must still commit successfully before announcing the result.
- **Zero rows updated:** the operation failed to win the right to mutate data under current conditions. This may be due to a stale version, changed state, mismatched revision, or the object not being found within permitted scope.
- **More than one row updated:** violates identity assumptions or indicates a query bug; roll back and investigate.

Do not infer "insufficient permission" solely from zero rows updated. Nor should you run an unscoped cross-tenant query to find the root cause and leak the real state back to an unauthorized caller.

### 7.2. A transaction is not enough if checking the wrong scope

Putting two statements inside a transaction does not automatically guarantee all invariants against concurrency. Locking mechanisms, write conditions, and isolation levels must fit the data being protected.

For example, the rule "each approver can only commit up to a total daily limit" spans multiple records. Two transactions locking two different records can still read the same old total and jointly exceed the limit. In that case, you need to protect the aggregate resource, use appropriate data constraints, or use an isolation strategy with corresponding retry handling.

If retrying due to a database conflict, all conditions must be re-read and re-evaluated on the fresh data. Do not reuse check results from a failed transaction.

## 8. Binding approval to the exact content

Suppose a record worth 10 units is submitted for approval. Later, another update path modifies it to 1,000 units while leaving the state as `PENDING_APPROVAL`. If the approver only checks the state, the decision can get attached to content they never reviewed.

Two common policies:

| Policy | Behavior when editing pending content |
|---|---|
| Freeze content | Reject edits; require withdrawing the record back to drafting via an allowed command |
| Allow edits but invalidate previous submission | Increment revision, clear invalidated evidence, and force resubmission via a defined edge |

Whichever approach is chosen, you must identify which fields affect the decision: items, quantities, unit prices, total amount, payee, receiving account, or transaction terms. Locking only the `amount` field while still allowing payee changes may fail to protect the meaning of the approval.

`contentRevision` is useful when every relevant content-editing path increments it within a transaction. If a data-import job skips incrementing the revision, revision comparisons no longer guarantee what was designed. A content hash is likewise meaningful only when canonicalization, field sets, and hash generation sources are controlled.

## 9. Distinguishing forbidden commands from valid retries

After the server commits successfully, the connection may drop before the client receives the response. The client resends the exact approve command while the record is already `APPROVED`.

If looking only at the current state, the application may return a state-transition error. If seeing `APPROVED` and returning success to every command, the application may mask a request from a different caller, with different content, or from a different execution.

Distinguish these cases:

| Subsequent request | Handling in the example |
|---|---|
| Same scope, same idempotency key, same fingerprint, completed result exists | Check current permissions and return stored result; do not create a new transition |
| Same key but different object, content, or expected version | Reject key reuse for a different command |
| Same key while the first attempt is still executing | Wait with a bound or return an in-progress status per contract; do not allow a second independent execution |
| New key, record already `APPROVED` | Evaluate as a new command; this example has no `APPROVED → APPROVED` edge |
| Key retention period has expired | Apply published policy; domain data must still prevent unauthorized re-approval and side effects |

An idempotency key is not an authentication credential. A user holding a key who no longer has permissions must not receive sensitive results merely by knowing the key.

Looking up a completed replay happens before the guards for a new execution, after necessary access controls. Checking the old version before identifying a replay would cause a valid retry to be rejected because the first successful execution incremented the version.

## 10. Do not let side effects happen before the final decision

A common bug is sending an event before knowing whether the transaction succeeded:

```text
send "approved" notification
    → attempt state update
    → discover stale version
    → roll back database
```

A notification or external processing request already dispatched does not vanish when the database rolls back. This can lead to shipping, provisioning, or payment based on a state transition that was actually rejected.

A design using a transactional outbox writes simultaneously:

```text
Transaction:
    update PENDING_APPROVAL → APPROVED
    write success audit
    write ApprovalGranted outbox
    save idempotency result
Commit
    ↓
Worker reads outbox and emits event
```

If checks fail or the transaction rolls back, no corresponding success outbox entry exists. Workers may re-emit events on retry, so receivers still need deduplication using an event identifier or appropriate business key. An outbox does not by itself provide a system-wide "exactly once" guarantee.

Once a record is `APPROVED`, a notification delivery failure is a side-effect failure that needs separate retry. Do not roll the record back to `PENDING_APPROVAL` just because an email failed. If the business requires compensation, the compensating action must be modeled with corresponding rules and permissions.

## 11. Returning errors without opening data-probing paths

Errors need to be clear enough for authorized users to fix their actions while not disclosing object information to unauthorized callers.

An HTTP contract may choose:

| Case | Possible status code | Note |
|---|---|---|
| Unauthenticated | `401` | Handle according to the API's authentication scheme |
| Authenticated but lacking permission for the action | `403` | Only provide details within what the caller is allowed to know |
| Object does not exist or policy hides out-of-scope objects | `404` | Do not use differing error messages to inadvertently reveal existence |
| Conflict with current state or version | `409` | Can instruct authorized callers to reload data |
| Condition via `If-Match` no longer matches | `412` | Applies when the API actually uses that HTTP conditional mechanism |
| Well-formed content violating a business guard | `422` or another code per contract | Keep semantics consistent across endpoints |

These are design choices, not a rigid mapping for every system. Stable domain error codes are usually more helpful than forcing clients to parse message strings.

Example response for a caller who has access and permission to perform the action type:

```json
{
  "code": "TRANSITION_NOT_ALLOWED",
  "message": "Cannot approve record in its current state.",
  "correlationId": "corr-7e12"
}
```

For version conflicts, the UI can prompt the user to reload the record and reconfirm the decision. Do not automatically fetch the new data and resubmit the approval command on the user's behalf if the reviewable content has changed.

If returning `allowedActions`, compute it based on the exact caller's current permissions and current data. This list guides the UI; the server must still re-check when receiving a command because data and permissions may have changed.

## 12. Auditing and observing blocked attempts

A rejection record may include:

```json
{
  "eventType": "BUSINESS_TRANSITION_REJECTED",
  "tenantId": "tenant-A",
  "actorId": "user-12",
  "objectType": "PURCHASE_REQUEST",
  "objectId": "PR-240",
  "command": "APPROVE",
  "reasonCode": "SELF_APPROVAL_NOT_ALLOWED",
  "correlationId": "corr-7e12"
}
```

Identifier and reason fields must have access controls per log policy. Do not log raw tokens, secret keys, or full payloads containing sensitive data solely for investigation purposes.

Three streams should be distinguished:

- **Success audit:** travels within the business change transaction so "approved" is never recorded when data rolls back.
- **Rejection log:** has an appropriate write path so an audit trail survives rollback, such as telemetry emitted after the transaction ends. Log storage also needs durability and write-failure policies.
- **Business events:** describe only accepted outcomes; never emit `ApprovalGranted` for a blocked attempt.

Many version errors from a stale screen may be a UX issue. Many `APPROVE` commands on draft records, self-approval attempts, or accesses to multiple out-of-scope objects may be abuse signals. Analyze by rate, action sequences, and context rather than treating every isolated error as an attack.

## 13. Testing forbidden paths

Testing the happy path does not prove that remaining edges are blocked. State, caller, data, and concurrency must be placed into the same matrix.

### 13.1. Minimum matrix for the approve command

| Initial state | Additional condition | Outcome to verify |
|---|---|---|
| `DRAFT` | Caller has approver role | Rejected; does not skip the submit step |
| `PENDING_APPROVAL` | Caller is the creator | Self-approval rejected |
| `PENDING_APPROVAL` | Caller belongs to another tenant | Object inaccessible; state not disclosed |
| `PENDING_APPROVAL` | Insufficient approval limit | Rejected; no approval outbox entry |
| `PENDING_APPROVAL` | Content revision differs from submitted revision | Rejected; requires following a valid review flow again |
| `PENDING_APPROVAL` | Client uses stale version | Reports conflict; data unchanged |
| `PENDING_APPROVAL` | All conditions met | Approved exactly once; increments version and records exact approved revision |
| `APPROVED` | New command with new key | Rejected per example contract |
| `APPROVED` | Replay of exact completed command | Returns old result; no additional success audit or outbox |
| `CANCELLED` | Direct call to approve API | Rejected; no silent record resurrection |

### 13.2. Always verify the absence of changes

When a command is rejected, in addition to the error code, verify:

```text
state after = state before
version after = version before
amount and contentRevision were not modified by the rejected command
approvedBy, approvedAt, and approvedContentRevision unchanged
no success approval audit added
no ApprovalGranted outbox entry added
no external side effects invoked
rejection logged per chosen observability policy
```

A test asserting only HTTP `409` can still miss that the application wrote data before returning the error.

### 13.3. Synchronized concurrency testing

Run `APPROVE` and `CANCEL` concurrently on the same `PENDING_APPROVAL` record with the same version, using synchronization points to force the two flows to truly compete.

Expectations in the example workflow:

1. Only one command commits from the initial version.
2. The other command receives a conflict or appropriate state error after evaluating current data.
3. Neither forbidden edge `CANCELLED → APPROVED` nor `APPROVED → CANCELLED` occurs.
4. Only the success audit and outbox corresponding to the winning command exist.

Use a database with locking and isolation characteristics matching the deployment environment for integration tests. Tests using only mock repositories usually fail to catch read–write race conditions.

### 13.4. Testing failures between transaction and response

Fault injection points worth testing:

- After updating the record but before writing the outbox: roll back the record change as well.
- After writing the outbox but before commit: no success event may be visible to workers as a committed transaction.
- Commit succeeds but response is lost: retrying with the right key returns the stored result.
- Worker sends the event successfully then crashes before marking it sent: redelivery does not make the receiver execute the business effect twice.
- Same key but changing `requestId`, semantically meaningful comment, or `expectedVersion`: must not replay the result of a different command by mistake.

Beyond individual state pairs, test command sequences such as `SUBMIT → CANCEL → APPROVE` or `SUBMIT → edit content → APPROVE`. Invariants must hold after every step, even when a step is rejected.

## 14. Practices that easily introduce vulnerabilities

| Practice | Why dangerous | Remediation |
|---|---|---|
| Only hiding buttons in the UI | Users can still call APIs directly | Re-validate commands on the server |
| Accepting any enum value | Does not control source state or action semantics | Use an edge table along with guards and object permissions |
| Only checking the `APPROVER` role | Ignores tenant, actor, limits, and segregation of duties | Evaluate permissions against the exact record and content |
| Checking then writing without locks or conditions | Data can change between the two operations | Choose an appropriate concurrency control strategy |
| Catching domain errors and still saving in a `finally` block | Rejected commands can still mutate data | Keep transaction and error flows clean |
| Auto-transitioning to intermediate states to "satisfy steps" | Turns approval steps into fake ceremony | Require real actions and corresponding evidence |
| Calling external systems before commit | Rollback cannot undo side effects | Outbox and receiver-side deduplication |
| Seeing already approved and treating every later request as success | Fails to distinguish replays from new commands | Use command identifiers, fingerprints, and explicit contracts |
| Allowing admins to edit state without a trace | Creates a permanent bypass around invariants | Design controlled exception commands |
| Returning state details before authorization | Allows probing records and internal workflows | Check scope, permissions, and disclosure policy first |

## 15. Practice exercise

Design handling for the `APPROVE` command on a purchase request requiring that the creator cannot self-approve and each approver has an individual limit.

1. Write the edge table for `SUBMIT`, `APPROVE`, and `CANCEL`, explicitly including terminal states.
2. Identify which fields constitute the approved content and how old decisions are invalidated when those fields change.
3. Choose a concurrency control mechanism; show which operation guarantees only one command wins under concurrent approval and cancellation.
4. Define domain error codes for invalid state, insufficient permission, exceeded limit, and stale version, along with the level of information returned to the caller.
5. Describe the scope and fingerprint of the idempotency key, and how to handle when the first attempt succeeds but the response is lost.
6. List the data that must remain unchanged and events that must not appear after each rejection.

A satisfactory design must explain why calling APIs directly, reordering steps, altering content, replaying requests, or sending concurrent requests cannot produce a rule-violating state transition. Returning an error is the visible outcome; what must be guaranteed is that invariants remain true in the data and in all related business effects.
