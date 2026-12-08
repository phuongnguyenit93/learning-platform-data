# Status parameter tampering: preventing status parameter manipulation to bypass business workflows

In the **Parameter Tampering** chapter, status parameter tampering is the act of sending, modifying, or reusing a parameter representing state in order to make the system recognize a business step that has not been validly executed. The parameter may be named `status`, `state`, `stage`, `approved`, or reside deep inside a nested object.

In the business logic protection module, state often governs the permission to proceed: only once approved can execution occur, only once confirmed can success be recorded, only while unprocessed can cancellation occur. If the server lets the client write those states directly, the caller can skip approval steps, forge outcomes, or reopen finished operations to run them again.

This lesson uses a refund request example. The rules are an illustrative model to clarify authoritative sources, state machines, object-level authorization, transactions, and idempotency; they are not a specification for every payment system.

After this lesson, you will be able to:

- Identify where a client-sent status value becomes false business evidence.
- Distinguish query status filters, version preconditions, and permitted write outcomes.
- Design action-oriented APIs or map target states through complete guards.
- Protect state against concurrent requests, stale messages, and invalid callbacks.
- Test both data and side effects when a status tampering attempt is rejected.

## 1. Status typically represents an event that has occurred

Suppose an application has an endpoint to update a request:

```http
PATCH /refund-requests/rf-123
Content-Type: application/json

{
  "customerComment": "Please process soon",
  "status": "APPROVED"
}
```

If the caller owns the request, ownership checks may pass. Yet owning a request does not mean being permitted to approve that same request. When the server assigns `status` directly, permission to edit comments turns into approval authority.

Similarly:

```http
PATCH /refund-requests/rf-123
Content-Type: application/json

{
  "status": "SUCCEEDED"
}
```

`SUCCEEDED` is not merely a display label. It can cause the system to record funds as refunded, send notifications, update reports, or unlock downstream actions.

Ask what each status means:

> To assert that this status is true, what actions, permissions, and evidence must the system possess?

If the answer is "an authorized person approved it" or "a result was received from the provider," a client-sent string cannot substitute for that evidence.

## 2. Common paths leading to unauthorized status modification

| Data ingestion path | Example | Risk |
| --- | --- | --- |
| Form or hidden input | `status=APPROVED` | Caller bypasses UI interactions |
| Generic JSON patch | Sending `state` alongside comment | Mass assignment into entity |
| Query string on return page | `status=success` | Redirect page treated as confirmation of outcome |
| Nested property | `payment.status=SUCCEEDED` | Child object state alters overall outcome |
| Alternative flags | `approved=true`, `skipReview=true` | Bypassing guards even when main `status` field is protected |
| Import or bulk operations | User-supplied status column | Secondary path directly writes status |
| Messages or callbacks | Sender self-asserts completion | Service holds technical privileges executing on caller's behalf |

A DTO without `status` can still be dangerous if it accepts `approvedBy`, `completedAt`, `amountRefunded`, or an exception flag sufficient for a later step to infer success.

Therefore, protect the underlying data serving as the basis for status, not just the obvious field name.

## 3. Not every status parameter carries the same authority

A status value can validly appear in several roles:

| Data role | Example | Handling approach |
| --- | --- | --- |
| Read filter | `GET /refund-requests?status=REJECTED` | Validate value and permitted data scope |
| Expected precondition | `expectedState=PENDING_APPROVAL` | Compare against actual state; do not assign to object |
| Intent to change state | Client requests cancellation | Map to an authorized action and corresponding guards |
| Result from external system | Callback reporting refund succeeded | Authenticate source and reconcile exact operation before applying |
| Persisted state | `APPROVED` in authoritative data | Pair with evidence and invariants; do not treat as sufficient for every step |

The issue is not banning the string `status` outright. The issue is preventing proposed data from becoming an authoritative conclusion without verification.

An API accepting a target state can still be safe if the server maps it to a specific action, checks transitions, permissions, and evidence, and applies the proper effects. Directly setting an entity field from an enum is a different design and lacks those guarantees.

HTTP status codes are not business states either. HTTP `200` may merely confirm the API accepted a request; it does not automatically prove an external transaction completed.

## 4. Example workflow and principals permitted to produce each outcome

Suppose the system has these actions:

| Source | Action | Target | Principal and key evidence |
| --- | --- | --- | --- |
| `DRAFT` | `SUBMIT` | `PENDING_APPROVAL` | Creator; valid refund contents finalized |
| `PENDING_APPROVAL` | `APPROVE` | `APPROVED` | Authorized reviewer, distinct from creator, approving exact snapshot |
| `PENDING_APPROVAL` | `REJECT` | `REJECTED` | Authorized reviewer and reason per policy |
| `DRAFT` or `PENDING_APPROVAL` | `CANCEL` | `CANCELLED` | Principal with cancel permission; has not crossed non-cancellable boundary |
| `APPROVED` | `REQUEST_EXECUTION` | `EXECUTION_PENDING` | Principal with execution permission; reserves resources and records durable operation |
| `EXECUTION_PENDING` | `START_EXECUTION` | `EXECUTING` | Worker claims exact operation; does not create a new execution |
| `EXECUTING` | Confirm success | `SUCCEEDED` | Provider outcome authenticated and matched to operation |
| `EXECUTING` | Indeterminate outcome | `RECONCILING` | System requires reconciliation; not yet concluded failed |
| `EXECUTING` or `RECONCILING` | Confirm final failure | `FAILED` | Final failure evidence per protocol |

Reconciliation may transition an operation to `SUCCEEDED` upon confirming success. Additional edges must be explicitly defined rather than letting one `setStatus` function handle all transitions.

In the example, the creator cannot self-approve. Approval permission and execution-request permission are two separate capabilities. A worker holding technical credentials does not automatically become an approver.

```mermaid
flowchart TD
    C["Client submits intent"] --> A["Authentication and object-level authorization"]
    A --> S["Read true state, version, and snapshot"]
    S --> G["Check transition edge, guards, and evidence"]
    G --> T["Server decides target state and effects"]
    T --> D["Commit with concurrency control"]
    D --> R["Return recorded state"]
```

The target state is the output of the processing flow; it is not established simply because the client knows the enum name.

## 5. State invariants to protect

For the example refund request:

1. `APPROVED` must have an approval decision bound to the exact contents, principal, and applicable policy.
2. Never allow the creator as reviewer if no-self-approval rules require individual independence.
3. `EXECUTION_PENDING` must have a durably persisted operation and required resource holds.
4. `SUCCEEDED` must have a confirmed outcome reconciled to the exact operation, amount, and currency.
5. One operation must not produce multiple refund effects due to retries or key changes.
6. Never revert a finalized object back to draft to reuse evidence or create executions outside policy.
7. Total refunded amount and remaining held portion must satisfy the original transaction's limits under the business model.

A valid status value missing its accompanying data can still be an invalid state. Enums or `CHECK` constraints restricting allowed values only block unmodeled names; they do not prove the prior path was valid.

Do not use enum ordinal order to decide "allowed to transition to any state with a higher ordinal." Rejection, cancellation, reconciliation, and terminal states do not sit on a simple ascending axis.

## 6. Designing explicit commands separated from entities

An easily controllable contract is:

```http
POST /refund-requests/rf-123/approve
Idempotency-Key: approve-rf123-snapshot2-01
Content-Type: application/json

{
  "expectedVersion": 7
}
```

The endpoint identifies the `APPROVE` intent. The server derives the reviewer from the authenticated identity, loads the true state and contents, and then decides whether to produce `APPROVED`.

This command does not accept `status`, `approvedBy`, `approvedAt`, limits, or a self-asserted snapshot as evidence. If the client needs to indicate which snapshot they reviewed, that value is a precondition checked against authoritative data.

A comment-editing endpoint has its own DTO containing only fields editable in the appropriate state. Reject unsupported properties per the chosen schema, instead of binding the entire JSON into the entity and trying to strip a few dangerous fields.

Flags like `skipApproval` or `forceComplete` also do not belong in normal DTOs. If the business needs exceptions, use an authorized action with dedicated guards and audits.

Separate response models as well. Customers being allowed to read `status` for tracking does not mean they may send that field back for writing. Sharing read and write DTOs easily turns view permission into update permission by accident.

## 7. Java illustration: creating an approval decision from authoritative state

This snippet uses Java 16+ records. `ApprovalAuthority` is a server-verified permission basis for a specific scope, not a role or limit taken from the request body. The example limits amounts to VND.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum RefundState {
    DRAFT,
    PENDING_APPROVAL,
    APPROVED,
    REJECTED,
    CANCELLED,
    EXECUTION_PENDING,
    EXECUTING,
    RECONCILING,
    SUCCEEDED,
    FAILED
}

record ApproveRefundCommand(long expectedVersion) {
}

record ApprovalAuthority(
        UUID tenantId,
        UUID departmentId,
        UUID reviewerPersonId,
        long limitVnd,
        boolean active) {
}

record RefundSnapshot(
        UUID id,
        UUID tenantId,
        UUID departmentId,
        UUID requestedByPersonId,
        UUID contentSnapshotId,
        long amountVnd,
        RefundState state,
        long version) {
}

record ApprovalDecision(
        UUID refundId,
        UUID tenantId,
        long sourceVersion,
        UUID approvedSnapshotId,
        UUID approvedByPersonId,
        Instant approvedAt) {
}

final class RefundApproval {
    private RefundApproval() {
    }

    static ApprovalDecision decide(
            ApprovalAuthority authority,
            RefundSnapshot current,
            ApproveRefundCommand command,
            Instant serverNow) {
        Objects.requireNonNull(authority);
        Objects.requireNonNull(current);
        Objects.requireNonNull(command);
        Objects.requireNonNull(serverNow);

        UUID reviewer = Objects.requireNonNull(
                authority.reviewerPersonId());
        require(authority.active(), "AUTHORITY_INACTIVE");
        require(Objects.requireNonNull(authority.tenantId())
                .equals(current.tenantId()), "TENANT_MISMATCH");
        require(Objects.requireNonNull(authority.departmentId())
                .equals(current.departmentId()), "OUT_OF_SCOPE");
        require(current.state() == RefundState.PENDING_APPROVAL,
                "WRONG_STATE");
        require(command.expectedVersion() == current.version(),
                "VERSION_CONFLICT");
        require(!reviewer.equals(current.requestedByPersonId()),
                "SELF_APPROVAL_FORBIDDEN");
        require(current.amountVnd() > 0
                && current.amountVnd() <= authority.limitVnd(),
                "AMOUNT_NOT_ALLOWED");

        UUID snapshot = Objects.requireNonNull(current.contentSnapshotId());
        return new ApprovalDecision(current.id(), current.tenantId(),
                current.version(), snapshot, reviewer, serverNow);
    }

    private static void require(boolean allowed, String code) {
        if (!allowed) {
            throw new IllegalStateException(code);
        }
    }
}
```

The output is a dedicated approval decision type, not an arbitrary status-assignment command. The persistence layer executes a specialized approval update with the server-determined target state.

The code does not cover every real-world policy such as multi-tier approvals, expirations, original transaction state, or concurrently changing authority validity. Required fields must be validated when constructing the model. A decision must not be treated as committed before the atomic persistence step succeeds.

Record names also do not confer authority by themselves. Controllers must not bind client JSON into `ApprovalAuthority` or `ApprovalDecision` and skip verification.

## 8. Writing decisions and state within the same consistency boundary

An approval update may use:

```sql
UPDATE refund_request
SET state = 'APPROVED',
    approved_by_person_id = :authenticated_reviewer_person_id,
    approved_snapshot_id = content_snapshot_id,
    approved_at = :server_time,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :refund_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND requested_by_person_id <> :authenticated_reviewer_person_id;
```

Before this, reviewer authority, department scope, limits, and contents must still be established from authoritative sources. This SQL does not inherently know all policies; it enforces critical preconditions right at the update step.

Transaction flow:

```text
BEGIN TRANSACTION
  claim idempotency key processing
  load and protect object in verified scope
  read state, version, snapshot, and data needed for decision
  check object-level permissions, action, guards, and invariants
  produce decision and server-side target state
  execute conditional update or chosen locking protocol
  write approval evidence, audit, outbox, and idempotency result
COMMIT
```

Updated row count must be verified. Zero affected rows is not success, and dropping the version check to retry automatically must not be allowed.

If writing mandatory evidence fails, roll back the corresponding state change. Never leave an object in `APPROVED` without a decision, or record a success audit for an uncommitted change.

An unauthorized request must not transition an object to `REJECTED` or `FAILED` merely because the caller's attempt failed. Access denial outcomes and business states are two separate things.

## 9. State must be protected against concurrent updates

Suppose two requests both read `PENDING_APPROVAL`:

```text
A: reviewer prepares to approve
B: creator prepares to cancel
```

If both write state unconditionally, the last write may mask the earlier committed decision, while side effects from both persist.

Locks or conditional updates must ensure at most one branch leaving the same version commits. The remaining request receives a conflict or observes the action is no longer valid per contract.

Another bug is updating an entire entity from a stale copy. Even though a comment-edit DTO lacks `status`, data-copying code or full-record persistence may overwrite the new state with the stale loaded state. Versioning and controlled attribute updates are needed across all write paths.

Do not default to `DRAFT` when a status field is absent or unparseable. Initial state is set only by valid creation flows; reading or updating an existing object must not accidentally reset progress.

## 10. Callbacks and redirect pages do not carry the same authority

After submitting a refund request, the frontend may return to:

```http
GET /refund-result?refundId=rf-123&status=SUCCEEDED
```

The result page should read the current state the caller is permitted to view. It must not use query strings to update the request or fabricate proof of refund completion.

Server-side callbacks may carry valid status fields, yet require verifying:

- Sender source and authenticity per protocol.
- Event types that source is authorized to confirm.
- Server-stored operation and external transaction identifiers.
- Proper linkage to the request and tenant; do not trust a self-asserted tenant without checking.
- Amount, currency, and related contents matching the operation.
- Whether the event has already been applied or has safe duplicate handling.
- Whether the state transition edge remains appropriate for the current outcome.

If a success outcome arrives with mismatched data, do not apply success merely because `status` has the right string. Preserve evidence and route to reconciliation, rather than masking an effect that may have occurred by slapping on an arbitrary label.

Failure events arriving after success must also not blindly overwrite by arrival order. Reversals, adjustments, or conflicting outcomes require dedicated protocol and business semantics.

## 11. Protect both child states and derived states

A system may separate:

```text
review status
refund operation status
reconciliation status
aggregated customer-facing display status
```

Such separation can clarify the model, yet does not automatically create security. If the client can modify `approval.state` or an operation flag, the aggregated status can still be elevated even if the main `status` field is read-only.

Aggregations must rely on authoritative data. Do not mark an entire request succeeded just because a client-injected element has `completed=true`.

Display projections may update asynchronously. Operation-creation gates must not rely on a stale permission flag in cache if the contract requires current state at the authoritative source.

An `APPROVED` label is also insufficient if the snapshot or amount changed. Approvals must apply to the exact contents being executed, and those data portions must be protected alongside state.

## 12. Versions, signatures, and idempotency do not replace business guards

Supporting mechanisms serve different purposes:

| Mechanism | What it helps protect | What it does not prove on its own |
| --- | --- | --- |
| Version | Detects that data has changed | That the caller has permission to transition state |
| `expectedState` | Sets a precondition on the version the user intends to act upon | That the target state or prior step is valid |
| Signed evidence | Integrity and issuer per mechanism | Correct object, unexpired, unused, or proper permissions if unchecked |
| CSRF token | Protects requests per corresponding session model | Permission to self-approve or self-confirm success |
| Idempotency key | Re-identifies the same intent | Permission to create a new intent against authorization or state |

An action-authorizing token, if supported by the platform, must bind to the exact subject, object, action, scope, and validity. It must not become a generic "set arbitrary status" string usable across any request.

For retries after commit, return the old result without re-running side effects. If the same key has a different desired state, action, or object, it is no longer the same command under the idempotency contract.

A different key must also not let a `SUCCEEDED` request execute again. State constraints, unique operations, and durable invariants must continue holding after the idempotency cache expires.

## 13. Imports, bulk operations, and administrative tools

A secure customer endpoint is insufficient if an import feature lets users supply a `status` column and saves it directly.

Paths to review include:

- Data imports and synchronization from other systems.
- Bulk update APIs.
- Support tools with a "change status" button.
- Data-fix scripts and operational commands.
- Workers or consumers with broad write privileges.

Each path must define what actions the caller may request and which data sources are authoritative. A file containing an `approvedBy` column does not prove that person actually approved it.

For multi-object batches, verify each tenant, object, state, and version. Permission on the first item does not grant permission for the whole batch. Explicitly specify all-or-nothing versus per-item outcomes, and prevent out-of-scope data from being modified.

Admin accounts still need action boundaries. If exception overrides exist, model reasons, conditions, limits, and audits. Do not use an `isAdmin` branch to disable all invariants and create states lacking backing evidence.

Database permissions and constraints add defense. However, a technical account able to update all columns will not be automatically constrained by service function names; paths using those credentials must sit inside appropriate control boundaries.

## 14. Corrections and reconciliation are not relabeling

Systems may need to fix erroneous data or reconcile true outcomes after incidents. That process must answer:

- What business truth actually occurred and which evidence source confirms it?
- Which accompanying data must update alongside the state?
- Who is authorized to handle this exception?
- Are any external operations or side effects in an indeterminate state?
- Is compensation needed instead of altering history?

For example, the provider completed the refund yet the app missed the response. Setting `FAILED` due to timeout could release the limit and allow refunding a second time. Timeouts must be treated as unknown outcomes when the protocol has not proven failure.

Conversely, setting `SUCCEEDED` to "close a ticket" without evidence corrupts reporting and obligation tracking. Reconciliation must tie true outcomes to the exact operation, amount, and currency.

An effect that has already happened cannot be undone by resetting to `DRAFT`. If reversal or business undo is needed, create a new authorized action with appropriate evidence.

Preserve decision history and correction events instead of deleting data to make the workflow look as though earlier steps never happened.

## 15. Status tampering test matrix

Create valid fixtures in an authorized test environment. Include positive control cases for each action so rejections do not stem solely from wrong routes or malformed data.

| Test case | Outcome to preserve |
| --- | --- |
| Creator edits comment and includes `status=APPROVED` | Does not create approval or unauthorized state transition |
| Send valid enum `SUCCEEDED` on own request | Ownership does not substitute for outcome evidence |
| Send flags `approved`, `completedAt`, or `skipReview` | Does not create an alternate path around blocked status field |
| Send status nested in operation or child object | Does not derive overall status from wrong source |
| Valid reviewer approves from `PENDING_APPROVAL` | Records decision and right snapshot; increments version per command |
| Creator also holding reviewer role self-approves | Still blocked by segregation of duties |
| Right role but wrong department or tenant | Does not modify out-of-scope objects |
| Call execute while still draft or pending approval | Does not create operation or execution outbox |
| Reset terminal state back to draft | Does not reopen execution path outside workflow |
| Change snapshot or amount after approval | Does not reuse old evidence for new contents against policy |
| Read query with valid status filter | Works per read permissions; not confused with write authority |
| Client sends mismatched `expectedState` | Does not overwrite true state with self-asserted precondition |

For endpoints with strict action-specific schemas, test unsupported fields per contract. For APIs accepting target states, test each edge, permission, and side effect rather than merely checking enum names.

Duplicate parameters, aliases, casing variations, or nested paths must be parsed consistently. Do not let validation check one field while the mapper uses another with the same meaning.

## 16. Testing contention, callbacks, and side effects

| Scenario | What to verify |
| --- | --- |
| Approve and cancel on same version | At most one branch leaving that version commits |
| Edit comment from stale copy after state changes | Does not overwrite newer progress with stale entity |
| Two execution requests concurrently | Does not create two operations violating invariant |
| Retry same key after lost response | Does not repeat decisions or side effects |
| Different key on already-succeeded object | Does not execute again merely due to new key |
| Return page sends `status=SUCCEEDED` | Only reads state; does not confirm outcome |
| Unauthenticated callback or wrong operation | Does not apply success state |
| Authentic callback with wrong amount or currency | Does not update to success outside reconciliation protocol |
| Duplicate callbacks or delayed old outcome | Does not overwrite newer outcome or create extra effects |
| Evidence write fails after preparing update | Local updates must roll back consistently |
| Reviewer permission revoked before decision boundary | Behavior matches published validity semantics |
| Import or worker sends arbitrary status | Cannot bypass the same action protection mechanisms |

Oracles must also inspect:

```text
request state and version
snapshot and approval evidence
refund operation
holds and recorded amounts
outbox, deduplication inbox, and success audit
calls to fake provider at external boundary
```

An API returning an error while already having dispatched the refund command is still a violation. Do not treat database rollback as proof that external systems were untouched.

Concurrency cases require controlled execution schedules and appropriate storage engines. Tests mocking state and calling two functions sequentially do not prove conditional updates or locks actually prevent races.

## 17. Errors and audits must distinguish intent from committed outcomes

When an operation is blocked, errors should distinguish—as appropriate for the API contract—lack of permission, wrong state, version conflict, and invalid evidence data. Avoid revealing out-of-scope object states or data just to explain in excessive detail.

Audits should capture:

```text
actual actor and verified tenant
object, action, source state, and target state
related version and snapshot
permission basis or service principal type
decision, operation, and external event identifiers
committed outcome or rejection reason for attempt
server timestamp and correlation ID
```

If logging an attempt to set `SUCCEEDED`, clearly record it as a rejected request; never let a log entry read as proof the transaction succeeded.

Do not dump tokens, credentials, or entire sensitive payloads for investigation. Forbidden field category names and appropriate reason codes may be logged alongside permitted identifiers.

Monitor attempts to jump from draft to approved, call execute prior to approval, reset terminal states, or send mismatched callbacks. These signals aid investigation; blocking conditions must still sit on the effect-producing path.

## 18. How to protect a workflow against status parameter tampering

1. Inventory every field and flag capable of influencing state, including child data and indirect evidence.
2. For each state, define the events, principals, and evidence required to assert it is true.
3. Define actions, allowed transitions, object-level permissions, guards, and invariants.
4. Separate input commands from entities; do not accept server-managed states or evidence via arbitrary patches.
5. Make decisions server-side from authoritative data, protected by transactions and versioning.
6. Keep operations stable and deduplicated across retries, queues, and callbacks.
7. Distinguish display data, redirect pages, and authenticated external outcomes.
8. Bring imports, admin tools, and reconciliation into the same boundary or an explicitly authorized exception path.
9. Test valid status values submitted with wrong permissions, timing, snapshots, and concurrent execution schedules.

Trustworthy state is the outcome of a valid action paired with corresponding evidence. When the server retains authority to establish that outcome, altering a parameter cannot fabricate approvals, completions, or permission to advance in a workflow.
