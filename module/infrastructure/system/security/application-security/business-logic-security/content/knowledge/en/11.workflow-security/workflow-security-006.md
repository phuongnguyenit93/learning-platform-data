# Workflow cancellation — Safely cancelling business workflows

## 1. Cancelling a workflow revokes execution authority of the entire run

A workflow can orchestrate many steps: order validation, inventory reservation, limit reservation, payment capture, order preparation, and carrier handoff. When a user clicks "Cancel," those steps may be in multiple places: in the database, in a queue, inside a running worker, or at an external service.

Therefore, cancelling a workflow is not just updating a `status` column. It is **revoking the authority to execute further forward steps, handling steps already claimed to run, and bringing incurred effects to a state permitted by the business contract**.

If only the UI status is changed, the system can suffer logic security flaws:

- Order reports cancelled while an old worker still captures payment or ships goods.
- A user cancels someone else's order by swapping the ID in the request.
- Sending multiple cancellation requests triggers duplicate refunds or inventory returns.
- Cancelling and recreating a workflow to bypass promotion limits, quotas, or approval steps.
- A late callback resurrects a cancelled workflow.
- The API reports cancellation succeeded while it is still unknown whether the external transaction executed.

This lesson focuses on object-level cancellation permissions, cancellation state machines, transaction boundaries, worker coordination, idempotency, and race testing. The running example is an order-processing workflow that holds resources and includes a handoff step to a shipping carrier.

## 2. Distinguish cancellation, pause, rollback, and compensation

| Concept | Purpose | What must not be automatically inferred |
| --- | --- | --- |
| Workflow cancellation | Terminate forward processing of a run per business policy | Does not mean all external effects vanish automatically |
| Workflow pause | Temporarily halt progress while retaining the ability to resume per designed mechanism | Does not automatically release resources or invalidate all evidence like cancellation |
| Transaction rollback | Abort uncommitted changes within the same local transaction | Cannot stop an HTTP request already sent or revoke a message already processed by another party |
| Reverse transition | Execute a new business step to revoke or return to a permitted stage | Does not equate to terminating the entire workflow |
| Compensation | Execute an offsetting action for an effect that already occurred | Can fail, needs reconciliation, and does not necessarily restore everything as before |
| Process termination or thread interrupt | Act on the program execution mechanism | Does not prove the business workflow was safely cancelled |

For example, cancelling a workflow may require releasing an inventory reservation and refunding captured funds. If goods have already been handed off and cannot be recalled per policy, standard cancellation may no longer apply; a return flow or separate exception handling must be opened instead.

A library method named `cancel()` only provides the exact guarantees that library documents. The business cancellation contract must be defined by the application and verified using durable state along with evidence from related systems.

## 3. Define the cancellation contract before writing the API

A design must answer at least six questions:

1. Who may cancel, on which objects, and within which tenant or organizational unit?
2. Before which business milestone are cancellation requests accepted?
3. Once a request is accepted, which new steps immediately lose authority to start?
4. How will commands already claimed to run be stopped, tracked, or reconciled?
5. What conditions suffice to declare cancellation completed?
6. If cancellation cannot complete automatically, who handles it and how does the system reflect reality?

In this lesson's example, we choose the following contract:

- An actor authorized on the order may request cancellation while the workflow is not yet completed and not definitively past the non-cancellable handoff milestone.
- Accepting cancellation revokes authority to start new forward steps of the current run.
- Tasks already claimed to run must have their outcomes determined; timeout is not treated as stopped.
- Mandatory release or compensating steps must be confirmed finished before setting `CANCELLED`.
- If an effect has an unknown outcome or hits a limit preventing automatic handling, use `CANCEL_REVIEW_REQUIRED`.
- A cancelled workflow must not be transitioned back to running by old requests or events. If the business allows retrying, create a new run and re-check all required conditions.

This is one contract choice for the example. Another system may define partial cancellation or accept certain residual effects, but must represent that clearly in data, APIs, and UX.

## 4. State machines of the workflow and the cancellation request

### 4.1. Workflow states

| State | Meaning in the example |
| --- | --- |
| `READY` | Permitted to prepare execution; may already hold reserved resources |
| `RUNNING` | Actively orchestrating business steps |
| `COMPLETED` | Forward workflow has completed |
| `CANCEL_REQUESTED` | Cancellation intent committed; claiming new forward steps is forbidden |
| `CANCELLING` | Reconciling claimed steps and executing cleanup or compensation |
| `CANCELLED` | Cancellation completion conditions per contract have been proven |
| `CANCEL_REVIEW_REQUIRED` | Reconciliation or resolution decision required because safe cancellation cannot yet be concluded |

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: Claim execution
    RUNNING --> COMPLETED: Forward workflow completed
    READY --> CANCEL_REQUESTED: Accept cancellation request
    RUNNING --> CANCEL_REQUESTED: Accept cancellation request
    CANCEL_REQUESTED --> CANCELLING: Claim cancellation orchestration
    CANCELLING --> CANCELLED: Sufficient completion evidence
    CANCELLING --> CANCEL_REVIEW_REQUIRED: Outcome unknown or blocked
    CANCEL_REVIEW_REQUIRED --> CANCELLING: Reconciled, continue cancellation
    CANCEL_REVIEW_REQUIRED --> COMPLETED: Confirmed completed, reject cancellation
```

The branch from `CANCEL_REVIEW_REQUIRED` back to `COMPLETED` may only be used with appropriate evidence and decision, such as confirming the entire order completed and is non-cancellable per policy. If only part passed the milestone, keep an appropriate exception-handling workflow; do not assign `COMPLETED` to hide unfinished work.

For workflows that have never created tasks or held resources, the system may optimize to synchronous cancellation. The implementation example in this lesson always goes through `CANCEL_REQUESTED` to make the asynchronous protocol explicit.

### 4.2. Cancellation request states

The cancellation request should have its own identifier and outcome, such as:

```text
REQUESTED → PROCESSING → SUCCEEDED
                      ↘ REQUIRES_REVIEW
REQUIRES_REVIEW → PROCESSING or REJECTED
```

The workflow and the cancellation request answer two different questions:

- What business stage is the workflow currently in?
- How far has this specific cancellation intent been processed?

In the example, `CANCELLED` corresponds to a `SUCCEEDED` cancellation request. If reconciliation proves cancellation is impossible and the workflow genuinely completed, the cancellation request can be `REJECTED`, while the workflow is `COMPLETED`.

Do not let separate tables hold conflicting conclusions. Concluding updates within the same database must execute in the same transaction.

## 5. Security invariants of cancellation

| Invariant | Common violation | Required control |
| --- | --- | --- |
| Only authorized actors cancel the exact object | Only checking login and updating by ID | Verify tenant, object relationship, and action permission |
| After accepting cancellation, no new forward steps are claimed | Worker uses a prior `RUNNING` read | Atomic step-claiming protocol checking state and execution epoch |
| Completed cancellation must have evidence | Marking `CANCELLED` immediately after emitting an event | Check outcomes of running steps and mandatory cleanups |
| Do not duplicate compensating effects | Multiple retries refund or restock repeatedly | Idempotency and business constraints bound to the original effect |
| Do not resurrect an old run | Late event resets state to `RUNNING` | State guards, execution epoch, and valid transitions |
| Do not lose accountability history | Deleting tasks, approvals, or logs on cancel | Retain history and record reason, actor, and related commands |
| Cancellation does not create a limit-bypass path | Creating a new workflow to reuse consumed benefits | Check limits and uniqueness at the business object level |
| Cleanup is allowed to run even while forward steps are blocked | Cancelling all jobs by workflow ID, including refund jobs | Separate purposes of forward steps and cancellation-handling steps |

Some conditions can be expressed as:

```text
workflow.state is in cancelling or cancelled group
    ⇒ do not claim any new forward step

workflow.state == CANCELLED
    ⇒ no claimed forward command with unknown outcome remains
       AND all mandatory cleanups are confirmed complete
       AND no durable forward command remains authorized to produce new effects
```

These are logical conditions, not yet a full SQL query. For them to hold in practice, every path creating or claiming commands must follow the same protection protocol.

## 6. Object-level cancellation authorization checks

A cancellation endpoint usually receives `orderId` or `workflowId`. Attackers can substitute these values, even when the cancel button is hidden in the UI.

The server must verify:

- Caller identity and permitted tenant.
- The workflow actually belongs to the order named in the URL.
- The caller has the appropriate relationship and permission on the order or owning unit.
- Deadlines, state, and cancellation conditions under current policy.
- If managerial authority, step-up authentication, or dual approval is needed, that condition also applies on the server.

For example, permission to view an order does not imply permission to cancel it. Permission to request cancellation also does not imply permission to decide manual refunds or mark a reconciliation command as succeeded.

For service accounts, cleanup permissions should be scoped by action type and target resource scope. A worker releasing a reservation does not need broad permission to arbitrarily adjust balances or statuses of all orders.

Do not take `actorId`, roles, or tenant from the body and treat them as trustworthy. If the request carries a parameter selecting tenant or unit, match it against the authenticated identity.

## 7. API must distinguish accepting cancellation from completing cancellation

Example request:

```http
POST /orders/ord-123/workflows/wf-456/cancellations
Authorization: Bearer <access-token>
Idempotency-Key: 47b07ced-8f24-4db6-93c3-09d17ab119a6
Content-Type: application/json

{
  "expectedVersion": 18,
  "reason": "Customer requested delivery method change"
}
```

The client must not decide `targetState`, the list of steps to skip, refund amount, or whether cleanup may be exempted. Those decisions belong to server-side policy and trusted data.

After the acceptance transaction commits, an asynchronous API may return:

```http
HTTP/1.1 202 Accepted
Location: /orders/ord-123/workflows/wf-456/cancellations/can-789
Content-Type: application/json

{
  "cancellationId": "can-789",
  "workflowId": "wf-456",
  "workflowStateAtAcceptance": "CANCEL_REQUESTED",
  "workflowVersionAtAcceptance": 19,
  "statusUrl": "/orders/ord-123/workflows/wf-456/cancellations/can-789"
}
```

`202 Accepted` indicates the system accepted processing of the cancellation intent; it does not prove all tasks stopped or funds were refunded. The UI should show "Cancellation in progress" until an appropriate final outcome is read.

The initial request's result is a receipt at acceptance time. If the request is retried with the same key, the server can return that receipt. The client uses `statusUrl` to read current status, with separate authorization checks for the read.

| Scenario | Behavior to define |
| --- | --- |
| No permission on workflow | Reject, do not mutate data or disclose out-of-scope details |
| Stale `expectedVersion` | Report conflict so the user reloads current state |
| Already known to be past non-cancellable milestone | Reject normal cancellation, indicate appropriate workflow within permitted scope |
| Same key and same content | Return saved receipt after checking appropriate permissions |
| Same key with different content | Idempotency conflict |
| Cancellation already requested using a new key | Point to existing request or report conflict per contract; do not start new cleanup |
| Awaiting reconciliation | Return exception-handling status, do not simulate successful cancellation |

## 8. Data model and accepting requests in a transaction

### 8.1. Records to track

| Data group | Role |
| --- | --- |
| `workflow_instance` | State, version, execution epoch, business object, and cancellation ID |
| `cancellation_request` | Accepted cancellation intent, actor, reason, and processing outcome |
| `workflow_task` | Which steps are queued, claimed, completed, or have unknown outcomes |
| `effect_command` | External-effect command, business identifier, and observed outcome |
| `cleanup_action` | Mandatory release or compensating action, state, and attempts |
| `idempotency_record` | Key scope, fingerprint, and receipt of committed command |
| `workflow_audit` and `outbox` | History and events emitted after commit |

In this example, each workflow has at most one accepted cancellation intent. Place a unique constraint on `cancellation_request.workflow_id`, assuming workflow IDs are globally unique; if IDs are only unique within a tenant, the key must include tenant.

An appropriate idempotency scope for the example API is:

```text
UNIQUE(tenant_id, workflow_id, actor_id, operation, idempotency_key)
```

The "one cancellation intent per workflow" rule protects business integrity even if the client changes keys. The idempotency key protects retries of a specific command. These two layers complement each other.

### 8.2. Execution epoch to invalidate stale execution authority

Suppose tasks were created with `execution_epoch=7`. Upon accepting cancellation:

```text
Before: state=RUNNING,          version=18, execution_epoch=7
After:  state=CANCEL_REQUESTED, version=19, execution_epoch=8
```

Old workers must not claim new forward steps under epoch 7 authority. Both version and epoch move forward; never reset them back to prior values.

Epoch only takes effect at points that actually check it. An integer in a payload cannot prevent an external service from executing a request already in flight over the network. Effects already claimed to run must still be tracked and reconciled.

### 8.3. Acceptance sequence

```text
BEGIN
  1. Lock workflow by tenant, order, and workflow ID.
  2. Check current object-level permissions.
  3. Check idempotency; if already succeeded, return old receipt.
  4. Verify no other cancellation request exists, check version and business conditions.
  5. Create cancellation request.
  6. Transition workflow to CANCEL_REQUESTED, increment version and epoch.
  7. Cancel unclaimed forward tasks and commands per protocol.
  8. Write audit, outbox, and idempotency receipt.
COMMIT
```

Every party claiming tasks or commands of the workflow must lock the same coordination record before deciding to claim execution. Records already `CLAIMED`, `IN_FLIGHT`, or `UNKNOWN` must not be treated as stopped merely because the cancellation-acceptance transaction committed.

### 8.4. Java service example

This code illustrates a design using Spring transactions. Repositories, policies, and data types must be implemented concretely; the snippet is not a standalone application. All repositories in the example use the same database and transaction manager.

```java
@Service
public class WorkflowCancellationService {
    // Constructor injection for dependencies omitted.
    private final WorkflowRepository workflows;
    private final CancellationRepository cancellations;
    private final TaskRepository tasks;
    private final EffectCommandRepository effects;
    private final IdempotencyRepository idempotency;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final CancellationPolicy policy;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public CancellationReceipt requestCancellation(
            Actor actor,
            CancelWorkflowCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        Workflow current = workflows.lockForUpdate(
                actor.tenantId(), command.orderId(), command.workflowId())
            .orElseThrow(WorkflowNotFoundException::new);

        // Object-level permissions are also checked when re-reading receipt.
        // State guards and acceptance conditions are checked separately.
        policy.requireCancellationPermission(actor, current);

        CommandScope scope = new CommandScope(
                actor.tenantId(), current.id(), actor.id(),
                "CANCEL_WORKFLOW", command.idempotencyKey());
        String fingerprint = fingerprints.forCancellation(command);

        var previous = idempotency.find(scope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        if (current.cancellationId() != null) {
            // Do not create a second cancellation intent or overwrite old requester.
            throw new CancellationAlreadyRequestedException(
                    current.cancellationId());
        }

        if (current.version() != command.expectedVersion()) {
            throw new StaleVersionException();
        }

        if (current.state() != WorkflowState.READY
                && current.state() != WorkflowState.RUNNING) {
            throw new CancellationNotAllowedException();
        }

        // Based on policy and stored business evidence.
        // Do not call external providers here.
        policy.requireCancellationEligible(actor, current);

        UUID cancellationId = UUID.randomUUID();
        long oldVersion = current.version();
        long oldEpoch = current.executionEpoch();

        cancellations.insertRequested(
                cancellationId, current.id(), actor,
                command.reason());

        int changed = workflows.markCancellationRequested(
                actor.tenantId(), current.id(), oldVersion,
                oldEpoch, cancellationId);
        if (changed != 1) {
            throw new ConcurrentWorkflowChangeException();
        }

        // Only handle forward steps NOT YET claimed to run.
        // Do not flip IN_FLIGHT or UNKNOWN commands to cancelled.
        tasks.cancelQueuedForwardTasks(
                actor.tenantId(), current.id(), oldEpoch,
                cancellationId);
        effects.cancelUnclaimedForwardCommands(
                actor.tenantId(), current.id(), oldEpoch,
                cancellationId);

        CancellationReceipt receipt = new CancellationReceipt(
                cancellationId,
                current.id(),
                WorkflowState.CANCEL_REQUESTED,
                oldVersion + 1);

        audits.appendCancellationRequested(
                actor, current, receipt, command.reason());
        outbox.appendCancellationRequested(
                UUID.randomUUID(), cancellationId,
                actor.tenantId(), current.id(), oldEpoch + 1);
        idempotency.insert(scope, fingerprint, receipt);

        return receipt;
    }
}
```

`final` dependencies must be initialized via constructor in real code. With standard Spring proxy-based transactions, the service must be called through a managed bean for the annotation to take effect. Never swallow exceptions and return a success receipt when part of the data writes fails.

The fingerprint must stably represent fields defining intent: operation, order ID, workflow ID, expected version, and reason following published canonicalization rules. Do not use a JSON string with arbitrary field ordering as an unstable comparison basis.

The main update SQL might take the following form, illustrated in PostgreSQL:

```sql
UPDATE workflow_instance
SET state = 'CANCEL_REQUESTED',
    cancellation_id = :cancellationId,
    version = version + 1,
    execution_epoch = execution_epoch + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenantId
  AND id = :workflowId
  AND state IN ('READY', 'RUNNING')
  AND version = :expectedVersion
  AND execution_epoch = :expectedEpoch
  AND cancellation_id IS NULL;
```

The `:` prefixes denote bound parameters of the data-access library. Success requires updated row count equal to 1. Permission checks and order–workflow relationship checks must still be performed; this SQL condition must not be treated as the entire security policy.

The idempotency path is checked before the version guard so that post-commit retries do not fail because the first command incremented the version. All commands on the same workflow in this design lock the workflow record before reading or writing idempotency, ensuring they share a single serialization point.

## 9. Race between cancellation and a worker claiming a new step

### 9.1. Check-then-run still leaves a race window

```text
Worker reads state=RUNNING, epoch=7.
API accepts cancellation, transitions to CANCEL_REQUESTED, epoch=8.
Worker uses stale read result to start shipping handoff.
```

Re-reading state closer to the HTTP request only narrows the race window. You must define when a worker formally claims responsibility for a specific effect.

### 9.2. Claiming steps via an atomic protocol

Inside the step-claiming transaction, the worker:

1. Locks the workflow record in the same lock order as the cancellation API.
2. Checks that the state permits forward steps and the epoch matches the task.
3. Checks the step's business conditions.
4. Transitions the task from queued to claimed via a conditional update.
5. Creates a durable effect command if the step will act externally.
6. Writes the necessary outbox and commits.

From that point on, the effect command is claimed work that must be accounted for during reconciliation when cancelling.

| Party finishing the claim boundary first | Consequence |
| --- | --- |
| Cancellation request | Worker cannot claim any new forward step using the old epoch |
| Worker claiming step | Cancellation must see the claimed step and track its outcome; cannot immediately declare cancellation completed |

A command that has not yet made its HTTP call may still be safely stopped if the dispatch protocol allows cancelling before sending. However, the dispatcher and cancellation handler must coordinate over durable state. Do not infer "probably not sent" from missing responses or missing logs.

### 9.3. Fencing has limits

Execution epochs, lease tokens, or fencing tokens reject stale workers at acceptance points that verify tokens. If a provider does not support generation checks, a token in the application's database cannot stop an outbound request already sent.

Therefore, combine:

- Disallowing claiming new forward steps once cancellation is accepted.
- Tracking effect commands already claimed or being sent.
- Using provider idempotency if available, within its guaranteed scope and retention window.
- Reconciling via the original effect identifier when outcomes are unknown.
- Concluding cancellation only after final conditions are genuinely confirmed.

## 10. Cooperative stopping in workers and handling child tasks

### 10.1. Workers need checkpoints

For long tasks such as data preparation, report export, or multi-part processing, workers should check cancellation signals between appropriately sized units of work.

```java
for (WorkChunk chunk : plan.chunks()) {
    cancellationControl.requireForwardWorkAllowed(
            workflowId, executionEpoch);

    // Local work can stop at chunk boundaries.
    processLocalChunk(chunk);

    progressStore.recordCheckpoint(workflowId, chunk.id());
}
```

The example above only illustrates cooperative stopping for local work. Calling `requireForwardWorkAllowed()` and then calling a standalone charge API still has a race window; external effects must use the command-claiming and reconciliation protocol from the previous section.

In Java, `Future.cancel(true)` requests interrupting a running task, but does not guarantee the task has stopped. The task may not observe interrupts, may be uncooperative, or may be executing an operation whose effects an interrupt cannot retract.

When catching `InterruptedException`, workers must follow the application's interrupt policy, typically propagating the error or restoring the interrupt flag if handled locally. Do not simply catch the exception and write `CANCELLED` for the entire workflow. Outcomes of already-claimed effects must still be determined.

### 10.2. Do not forget child workflows

If a parent workflow spawns multiple child workflows or jobs, the cancellation request must track the entire work tree:

```text
Order workflow
├── Inventory reservation branch
├── Payment verification branch
└── Shipment preparation branch
```

After the cancellation acceptance point, the parent must stop spawning new forward branches. Existing branches must receive stop requests per the appropriate protocol and return outcome evidence, not merely an acknowledgment that a message was received.

An orchestrator can use a child task set or durable counters to track completion. That mechanism must update atomically and prevent duplicate processing; a callback delivered twice must not decrement a counter twice and cause the parent to conclude cancellation prematurely.

### 10.3. Cleanup also needs execution authority

Do not run a blanket command like "cancel every job with this workflow ID" without distinguishing purpose. That command could cancel inventory-release or refund jobs too.

Tasks should clearly distinguish purpose, for example:

```text
purpose = FORWARD
purpose = CANCELLATION_CLEANUP
```

Forward tasks require the workflow to allow forward progress and match the execution epoch. Cleanup tasks require a valid cancellation ID, permission to run the specific compensating action, and corresponding conditions. Cleanup must not be abused to arbitrarily run a forward step whose authority was revoked.

## 11. Outbox, stale events, and late callbacks

Accepting cancellation and recording events must share the same local transaction boundary:

```text
Transaction:
  update workflow
  create cancellation request
  write audit
  write CancellationRequested outbox
COMMIT

Publisher:
  read outbox and emit event per system delivery mechanism
```

Outbox avoids cases where state committed but the needed event was lost between two independent writes. It does not by itself turn message emission and processing into exactly-once execution. Consumers still need safe handling on redelivery.

### 11.1. Deleting messages from a queue is insufficient

Messages may already have been picked up by a worker, redelivered, or replayed from a replica. A publisher may have read the outbox before the record was marked cancelled.

Therefore, messages must not by themselves grant authority to create effects. Dispatchers or consumers must verify the command is still currently permitted, and use an atomic claiming protocol when needed.

### 11.2. Old forward events must lose authority

```json
{
  "eventId": "evt-123",
  "workflowId": "wf-456",
  "executionEpoch": 7,
  "eventType": "PrepareShipment"
}
```

Once the workflow has moved to epoch 8 and is cancelling, this event must not create a new shipment preparation task.

Deduplicating by `eventId` only blocks the exact same message that was already processed. An old message that never arrived before will still look new to a dedupe table. Therefore, check current state and epoch, not just event ID or source signature.

### 11.3. Callbacks reflecting real effects must not be ignored

If a provider reports payment capture after the application timed out and accepted cancellation, the callback must be verified and linked to the exact effect command. The system may need to create a refund request or transition to reconciliation.

Do not let the callback set the entire workflow back to `RUNNING`. At the same time, do not ignore capture evidence just because the workflow is cancelling. What must be protected is the business truth of both the effect and the cancellation progress.

## 12. Releasing resources and safe compensation

### 12.1. Reference held resources rather than incrementing back per request

Suppose there is a reservation:

```text
reservation_id = stock-res-321
order_id = ord-123
quantity = 2
status = HELD
```

Cancellation must release this reservation via a conditional transition, such as `HELD → RELEASED`. Do not add 2 back to inventory every time a `CancellationRequested` event is received.

The business key for release should bind to the original reservation. If a newly generated cancellation ID is used on every retry, the same reservation could be released multiple times across different requests.

### 12.2. Handling out-of-order messages

A subtle bug occurs when:

```text
1. Reservation command is delayed.
2. Cancellation request and release command arrive at the resource service first.
3. Service sees no reservation yet, replies processed.
4. Old reservation command arrives later and creates a new reservation.
```

To prevent zombie reservations, the resource service needs an appropriate protocol: recording cancellation tombstones by reservation identifier, checking generation, guaranteeing ordering within needed scopes, or an equivalent mechanism. Do not treat "resource not found" as proof that old commands can no longer create it.

### 12.3. Refunds are business operations with their own permissions and limits

If funds were captured, refunding must reference the original charge, refundable limit, and a durable refund intent. Retries of the same intent use the same effect identifier.

An important invariant is:

```text
total successfully refunded
    + total currently claimed for refund processing
    <= refundable amount
```

If you only check total successfully refunded, two workers may concurrently claim the remaining refundable balance and exceed the limit. Claiming refund authority must be protected by appropriate transactions, locks, or conditional updates.

### 12.4. Failed cleanup does not erase cleanup obligations

When release or compensation fails:

- Persist the required action and attempt outcome in durable data.
- Classify transient errors, business errors, and unknown outcomes.
- Retry transient errors within policy bounds, using the same effect identifier.
- Reconcile unknown outcomes before creating a new effect.
- Escalate to manual handling when needed, accompanied by evidence for the operator's decision.

Do not set `CANCELLED` just to close the request and leave untracked dangling resources. If a product contract allows completing cancellation while refunds are still processing, model and document that distinction explicitly; that is not the example contract used in this lesson.

## 13. Cancellation termination conditions must be checked atomically

A cancellation orchestrator typically executes:

```text
CANCEL_REQUESTED
  → prevent claiming new forward steps
  → inventory claimed tasks and effect commands
  → stop or reconcile active commands
  → plan and execute mandatory cleanups
  → verify completion conditions
  → CANCELLED
```

Before the final step, confirm:

1. No forward tasks or commands remain permitted to start new effects.
2. Every claimed effect has an outcome sufficiently certain to decide cancellation.
3. Effects requiring compensation have been handled per contract.
4. Mandatory reservations, limits, and resources have been released or moved to permitted terminal states.
5. No condition requires rejecting cancellation or an exception decision.

Do not check these conditions with multiple fragmented queries followed by an unlocked update. Parties creating and concluding work must follow a shared synchronization protocol, such as locking the workflow before updating command sets or aggregate counters.

A concluding transaction might perform:

```text
BEGIN
  lock workflow and cancellation request in a fixed order
  re-read required task, effect, and cleanup states
  if evidence missing: stay CANCELLING or transition to REVIEW_REQUIRED
  if conditions met:
      workflow → CANCELLED
      cancellation request → SUCCEEDED
      increment version
      write audit and CancellationCompleted outbox
COMMIT
```

When resources reside in another service, local data must rely on confirmations matching that service's protocol. An ACK saying "release request received" does not mean the reservation was released. A "not found" response may also be insufficient if an old reserve command can still arrive late.

## 14. Cancellation must not become a path to bypass business rules

### 14.1. Cancel and rerun

Creating a new workflow must not erase the accountability of the old business object. If an order can only use a promotion once, that check should bind to the order, user, or corresponding entitlement, not only the workflow ID.

Bug example:

```text
Workflow A uses voucher → user requests cancellation
Application immediately marks voucher unused
Workflow B reuses voucher
Workflow A still completes an in-flight effect
```

Restoring entitlements must depend on actual cancellation completion and promotion policy. Do not automatically restore them right when cancellation intent is accepted.

If re-ordering is allowed, the server must re-verify price, inventory, promotion validity, limits, and current permissions. Do not reuse approvals or tokens from a cancelled run as new execution authority.

### 14.2. Abusing cancellation to exhaust resources

Creating many cancellation requests can trigger reconciliation, refunds, or heavy load on resource systems. Enforce one cancellation intent per workflow, prevent retries from creating new effects, and rate limit within appropriate scopes.

Rate limits do not replace object-level authorization and data invariants. A single unauthorized request can still cancel an important order; an authorized request that creates duplicate refunds is still wrong even within rate limits.

### 14.3. Administrative paths and manual handling

A support agent may need to intervene when a workflow is stuck in `CANCEL_REVIEW_REQUIRED`. That operation still needs permissions, evidence, transition conditions, and audit.

Do not allow a "force cancel" button that merely updates status and ignores effect commands with unknown outcomes. If policy permits accepting a remaining obligation, explicitly record that decision and how the obligation is handled rather than dropping it from data.

## 15. Auditing and observing cancellation progress

A sufficient history should show:

- Who requested cancellation, on which order and workflow, within which tenant?
- What were the state, version, and execution epoch before and after acceptance?
- Which cancellation ID, command ID, and correlation ID link the steps?
- Which steps were claimed, could be stopped, or needed reconciliation?
- Which cleanups were mandatory, how many attempts occurred, and what outcome evidence exists?
- Who decided when exception handling was needed, based on what data?

The cancellation reason is untrusted data: bound its size, never use it to make authorization decisions, and display it with appropriate escaping. Do not log access tokens, sensitive payment data, or provider secrets.

| Signal | What to investigate |
| --- | --- |
| Prolonged `CANCELLING` | Worker disconnected, cleanup failing, or unknown effects remain |
| Many events from old epochs | Queue lag, buggy producer, or replay |
| Same key with different fingerprints | Client misusing keys or suspicious intent changes |
| Many cancellation requests outside object scope | Possible ID enumeration or broken authorization |
| Already `CANCELLED` yet new forward effect occurs | An execution path bypassed the cancellation protocol |
| Cleanup succeeded yet resource becomes held again | Possible late reserve command or message ordering bug |

Notifications to users must reflect progress and remaining obligations per contract. "Cancellation request received," "Reconciling," and "Cancellation completed" should not be used interchangeably.

## 16. Testing attack scenarios and coordination failures

### 16.1. Testing authorization, state, and idempotency

| Scenario | Result to prove |
| --- | --- |
| User swaps workflow ID to someone else's order | Cannot read or modify outside granted permissions |
| Workflow does not belong to order ID in URL | Rejected, not merely checking each ID in isolation |
| Tenant A actor sends tenant B ID | Cannot access out-of-scope data |
| Client sends `targetState=CANCELLED` or refund amount | Cannot control data outside API contract |
| Stale version calls cancel | Conflict, does not update based on stale data |
| Same key and content sent concurrently | One acceptance, one durable receipt, epoch does not increment multiple times |
| Same key with different content | Idempotency conflict, does not alter original reason or intent |
| Using multiple different keys on the same workflow | Does not create multiple cancellation requests or duplicate cleanup effects |
| Retry after actor's permission is revoked | Current permissions apply; key does not become an auth credential |
| Cancel completed workflow or past non-cancellable milestone | Does not reopen forward workflow or fake success |

### 16.2. Controlled race testing

Use two independent transactions or workers with barriers or latches to construct specific schedules. Do not use `sleep` as proof that a race was tested.

```text
Schedule A — Cancel wins before step-claim boundary:
  T1 locks workflow and accepts cancellation.
  T2 tries to claim forward step of old epoch.
  T1 commits.
  T2 receives no execution authority.

Schedule B — Worker claims step first:
  T2 locks workflow, claims effect command, and commits.
  T1 accepts cancellation.
  Cancellation orchestrator must see the claimed command.
  Must not conclude CANCELLED while command outcome remains unknown.
```

If a claimed step can be stopped before dispatch, also test the race between cancelling the command and the dispatcher. Every result must have evidence: blocked before sending, or claimed for sending and tracked. Never accept a state of "may have been sent but treated as never having existed."

### 16.3. Testing asynchrony and external effects

| Scenario | Result to prove |
| --- | --- |
| Cancellation-requested event delivered repeatedly | Does not create duplicate releases or refunds |
| Old-epoch forward event arrives after cancellation | Spawns no new forward steps |
| Success payment callback arrives after timeout | Binds to exact effect command, preserves evidence, does not resurrect workflow |
| Release command arrives before reserve command | Late old reserve command does not resurrect reservation |
| Worker dies after claiming command | Cancellation awaits recovery or reconciliation, does not conclude based on worker lease loss |
| Cleanup fails at one service | Workflow not yet `CANCELLED` per example contract; obligation remains saved and tracked |
| Cleanup callback delivered repeatedly | Does not decrement pending counter twice |
| Cancellation signal affects all jobs | Required cleanups remain permitted to run with proper authority |
| Provider does not support fencing | Does not claim in-flight requests were stopped solely due to local epoch |
| Cancel then create new workflow for same order | Limits, approvals, and effect identifiers are re-checked at the business level |

### 16.4. Testing transaction boundaries

Inject controlled faults after the following points:

1. Creating cancellation request before updating workflow state.
2. Updating state and epoch before writing outbox.
3. Writing outbox before committing.
4. Commit succeeds but response to client is lost.

The first three points must roll back all mandatory local changes. The last point must recover with the same idempotency key and return the saved receipt.

Besides checking responses, inspect workflow, cancellation request, tasks, effect commands, audit, outbox, and related resources. Mocking repositories does not prove locking, commit, and rollback behavior of the deployed database.

### 16.5. Sequence-based testing

Sequences such as the following can be generated:

```text
start → claim step → request cancel → retry cancel
      → lose provider response → recover worker
      → receive late callback → run cleanup
      → replay old forward event → finalize cancellation
```

After every action, check invariants: no unauthorized forward step claimed, no duplicated effects, no lost cleanup obligations, and no cancellation finalized while unknown outcomes remain. These bugs often emerge only across multiple deliveries or recoveries, not in single-endpoint call tests.

## 17. Implementation pitfalls to avoid

| Practice | Why it violates the cancellation contract | How to address |
| --- | --- | --- |
| Only setting `status=CANCELLED` | Does not revoke execution authority in workers or other systems | Cancellation protocol with states, epochs, and termination conditions |
| Deleting messages from queue and reporting complete | Message may already be claimed or redelivered | Check durable commands and current execution authority |
| Using thread interrupt as business evidence | Thread may not have stopped; effect may have occurred | Checkpoints, command tracking, and reconciliation |
| Treating timeout as failure | External effect may have succeeded | Unknown state and lookup using original identifier |
| Retries generating new refund IDs | Turns one intent into multiple effects | Durable effect identifiers and business limits |
| Resetting version or epoch | Allows stale permissions or requests to match again | Monotonically advancing counters; never reuse old generations |
| Cancelling all jobs including cleanup | Blocks the very mechanism completing cancellation | Separate purpose and execution permissions per task type |
| Callback directly resetting main state | Resurrects workflow or overwrites cancellation progress | Handle effects separately, transition state through guards |
| Returning all benefits immediately on cancel receipt | Enables reuse while old effects are unresolved | Restore only when conditions and policy are met |
| Force cancel via manual data edits | Loses evidence and drops obligations | Exception workflow with permissions, evidence, and audit |

## 18. Design exercise

Design cancellation for an order workflow across three services: order orchestration, inventory, and payment. Assume the shipping system does not support stopping requests already claimed for processing.

Describe:

1. Which milestone closes normal cancellation, and who may request cancellation before that milestone?
2. What data does the cancellation-acceptance transaction mutate, and how do step-claiming workers share the same serialization point?
3. When may the UI display cancellation completed?
4. If payment capture succeeds but the response is lost, what mechanism prevents duplicate refunds or charges?
5. If inventory release arrives before inventory reservation, what prevents a zombie reservation?
6. What permissions do cleanup tasks have differently from forward tasks?
7. If someone requests creating a new workflow for the same order, where are limits and original effects re-checked?
8. What test schedule proves cancellation cannot miss an already-claimed effect command?

The design output must express current state, authority to start new work, evidence of effects that occurred, and obligations remaining to process. That is the basis for determining whether a workflow has genuinely been cancelled safely or has merely received a cancellation request.
