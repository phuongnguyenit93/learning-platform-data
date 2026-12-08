# Concurrent cancellation handling — Handling concurrent cancellation requests

## 1. Objectives and scope

A cancellation request often arrives while the system is still working: a worker is processing the order, a scheduler is retrying, an external service is receiving a request, or another process is finalizing the transaction. Therefore, "setting the state to CANCELLED" is insufficient to ensure the business operation was actually cancelled.

In the **Concurrency Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, this lesson focuses on upholding business invariants when **cancellation races with execution, completion, retries, and compensation**. This is a logic security problem: users can intentionally send timed requests to receive goods despite a cancelled order, obtain multiple refunds, or reclaim quota while still consuming the service.

After this lesson, learners can:

- Distinguish a cancellation request, stopping execution, and a confirmed cancellation result.
- Choose the arbitration point between cancellation and the step no longer permitted to cancel.
- Design state machines, object-level permissions, and idempotency for cancellation.
- Use transactions, conditional updates, leases, and fencing to block stale workers.
- Manage external side effects, compensation, and unknown outcomes.
- Test race conditions with scenarios having controlled ordering.

The policies and code snippets below are illustrative designs. SQL examples use PostgreSQL syntax; Java represents service/repository contracts, not a standalone runnable application.

## 2. "Cancelled" can carry different meanings

| Concept | What is confirmed | What is not yet proven |
|---|---|---|
| Client stops waiting | Browser or HTTP client stopped waiting for response | Backend and external services stopped |
| Cancellation request received | Cancellation intent persisted durably | Worker stopped and resources reclaimed |
| Stop signal issued | Thread, process, or worker received signal | All side effects reversed |
| Compensating | System is handling already-occurred effects | Compensation finished |
| Fully cancelled | Termination conditions of cancellation contract met | Not necessarily that all real-world costs vanished |

For example, a user cancels a purchase order. Stopping a thread does not automatically restore inventory. Restoring inventory does not automatically cancel an already-sent shipping order. A timed-out refund request also does not prove money was not refunded.

Define precisely when `CANCELLED` may be reported. In this lesson, that state means: normal processing cannot continue; resources requiring release have been handled; related side effects have sufficiently certain outcomes; and mandatory compensation has completed.

If side effects still have unknown outcomes, the system holds a reconciling or review-required state instead of reporting cancellation success just to polish the UI.

## 3. Running scenario and how a race breaks rules

Consider order O101 holding a reservation for two items. Worker W1 prepares to fulfill the order. Simultaneously, the user sends a cancel request.

A weak implementation:

```java
if (order.isCancellable()) {
    inventory.release(order.reservationId());
    order.setState(CANCELLED);
    orderRepository.save(order);
}
```

If state is read beforehand without conditions at write time, the following can occur:

| Order | Cancellation thread | Worker thread |
|---|---|---|
| 1 | Read O101 = RUNNING | |
| 2 | | Read O101 = RUNNING |
| 3 | Release reservation | |
| 4 | Write CANCELLED | |
| 5 | | Execute delivery step |
| 6 | | Write COMPLETED from stale data |

The system both releases the resource and fulfills the order. If two cancel requests enter the snippet concurrently, inventory can be restored twice.

This is not just a high-load bug. An attacker can send multiple cancel, complete, or retry requests to increase the chance of hitting the check-then-act window, known as TOCTOU.

### 3.1. Cancellation contract of the example

The example adopts this policy:

- Orders hold a reservation starting in `QUEUED`.
- Cancellation requests are allowed in `QUEUED`, `RUNNING`, or `RETRY_WAIT`.
- The worker must win transition to `COMMITTING` before the irreversible step under this flow.
- Once `COMMITTING` commits, the normal cancel endpoint returns "too late"; returns or subsequent compensation are a separate workflow.
- If cancellation wins before `COMMITTING`, the worker must not execute that step.
- Reversible side effects during preparation must be tracked; finalize cancellation only once they are resolved.

This is one business choice. Another product might permit cancelling while side effects are active, but must implement a matching cancel/compensation protocol. Never alter policy implicitly by overwriting state.

## 4. Business invariants and arbitration points

| Invariant | Required mechanism |
|---|---|
| Actor only cancels objects they are authorized to cancel | Tenant and object-level authorization |
| An execution has at most one effective cancellation decision | Unique constraint and idempotency |
| A winning cancellation cannot be reversed by an old worker | Conditional state transition, epoch, and lease token |
| Cancellation and irreversible step share one arbitration source | Lock or compare-and-set on authoritative aggregate |
| A reservation is released at most once | Reservation state and atomic ledger |
| Consumed resources are not treated like held reservations | Distinguish HELD, CONSUMED, RELEASED and separate compensation rules |
| A side effect is not duplicated by delivery/retry | Idempotency by side-effect identifier |
| Never conclude CANCELLED while outcomes remain unknown | Effect journal, reconciliation, and termination conditions |
| Retries do not revive a cancelled execution | Check state, generation, and dispatch version |
| "Cancellation accepted" response does not impersonate "cancelled" | Explicit API contract and status |

### 4.1. What is a linearization point?

It is the point where the system deems one operation to have won decision rights ahead of a competing operation. In the single-DB model of this lesson, this point corresponds to the **committed conditional state transition** on the order.

Never use when the user clicked a button, when a request reached a server, or when a log was written as the deciding order. Those timestamps are not guaranteed synchronized across multiple processes.

Two valid outcomes:

```text
A. RUNNING -> CANCEL_REQUESTED commits first
   => transition RUNNING -> COMMITTING is no longer valid

B. RUNNING -> COMMITTING commits first
   => normal cancellation request is rejected as too late
```

A transaction may update first and later roll back. Therefore, never emit irreversible side effects based solely on an uncommitted update.

### 4.2. Limits of an in-DB arbitration point

An in-DB decision protects operations participating in the right protocol. It does not automatically stop a provider call the worker already sent earlier, nor lock resources residing in another service.

To guarantee "if cancel wins, the irreversible step is never sent," every path sending that step must pass through committed `COMMITTING` admission. If any worker calls the provider first and updates the DB afterward, the invariant is broken by design.

## 5. State machine for cancellation

The following diagram focuses on states related to cancellation and concurrency:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Valid claim
    RUNNING --> RETRY_WAIT: Transient error, retries left
    RETRY_WAIT --> QUEUED: Valid re-dispatch
    RUNNING --> COMMITTING: Win right to run final step
    COMMITTING --> COMPLETED: Outcome confirmed
    COMMITTING --> RECONCILING: External outcome unknown
    RECONCILING --> COMPLETED: Reconciliation confirmed success
    RECONCILING --> EXECUTION_REVIEW_REQUIRED: Manual handling needed

    QUEUED --> CANCEL_REQUESTED: Cancellation accepted
    RUNNING --> CANCEL_REQUESTED: Cancellation accepted
    RETRY_WAIT --> CANCEL_REQUESTED: Cancellation accepted
    CANCEL_REQUESTED --> COMPENSATING: Enough side effects known
    CANCEL_REQUESTED --> CANCEL_RECONCILING: Unknown outcomes remain
    CANCEL_RECONCILING --> COMPENSATING: Handling path determined
    COMPENSATING --> CANCELLED: All end conditions met
    COMPENSATING --> CANCEL_REVIEW_REQUIRED: Cannot finish automatically
    CANCEL_REVIEW_REQUIRED --> COMPENSATING: Controlled continuation
```

Rules:

- Clients request the cancel action; they must not specify the target state.
- `CANCEL_REQUESTED` blocks the normal execution flow; it does not yet assert resources were reclaimed.
- `COMMITTING` never reverts to `RUNNING` merely due to timeout. Must determine whether side effects occurred.
- `CANCELLED` never returns to the queue via an old message.
- Compensation retries continue the cancellation workflow, never reopening order fulfillment.
- Tasks needing human intervention must not auto-mark `CANCELLED` when retries exhaust.
- Order processing errors also need proper termination/resource handling; never treat all errors as user-initiated cancellation.

If an order has no external side effects and all resources live in the same DB, cancellation can be optimized into a single direct terminal transaction. Even then, keep all permission, contention, and single-release conditions intact.

## 6. Data model must reflect executions and effects

### 6.1. The cancelled aggregate

An `order_execution` may include:

- `tenant_id`, `order_id`, `execution_id`: distinguish the order and specific execution attempt.
- `state`, `version`: state plus concurrency version.
- `execution_epoch`: generation blocking stale workers or messages from old execution rights.
- `dispatch_version`: dispatch version.
- `lease_token`, `lease_until`: executing worker ownership.
- `cancel_operation_id`, `cancel_requested_by`, `cancel_requested_at`, `cancel_reason`.
- `cancel_deadline`: cancellation deadline if required by business rules.
- `cleanup_token`, `cleanup_lease_until`: cancellation cleanup ownership, separate from execution lease.
- `finished_at`, `reason_code`, trace identifiers.

Epoch does not replace version: version detects concurrent updates; epoch expresses an execution-rights generation that changed or was invalidated.

### 6.2. Cancellation operation

`cancellation_operation` records intent and cancellation processing outcome. It can enforce:

```text
UNIQUE (tenant_id, execution_id)
```

This constraint fits a policy of at most one cancellation workflow per execution. If withdrawal of cancellation or reopening is supported, design a separate revision/generation model; never delete records so old messages could apply to a new run.

The API can add:

```text
UNIQUE (tenant_id, actor_id, operation, idempotency_key)
```

A canonical request hash binds to the execution, action, and meaningful parameters. Never accept cancellation fee, refund amount, or reservations to release from the client as authoritative values.

### 6.3. Reservations and effect journal

Reservations have their own identifier, resource quantity, and state `HELD`, `CONSUMED`, or `RELEASED`. A ledger records allocation/release effects with deduplication keys.

The effect journal tracks each side effect:

```text
effect_id
tenant_id
execution_id
effect_type
provider_reference
idempotency_key
request_generation
state: PLANNED | IN_FLIGHT | SUCCEEDED | FAILED | UNKNOWN
compensation_state
source_version
```

A timed-out call transitions to `UNKNOWN` or a reconciling state, never automatically to `FAILED`. State names can vary but must preserve the meaning "unknown."

The journal must be written before any effect can be sent, under the same admission protocol. If an effect could occur without a trace record, cleanup cannot reliably conclude it enumerated all side effects.

## 7. Cancellation permission is also object-level permission

Knowing an order ID or having created the order earlier is not enough to cancel at every point in time.

| Check | Question |
|---|---|
| Tenant | Is the actor validly active in the execution's tenant? |
| Relationship | Is the actor the customer, delegate, or staff member with matching rights? |
| Action | Permitted to request cancellation, approve cancellation, or only view status? |
| State | Is the execution still within the cancellable window? |
| Deadline | Is the cancellation decision before the deadline? |
| Approval | Does high-value cancellation or cancellation after a milestone require another approver? |
| Returned result | Is the current actor allowed to view the cancellation operation details? |

Clients must not send `force=true`, `refundAmount`, or `state=CANCELLED` to bypass policy. If forced override or post-`COMMITTING` compensation exists, it is a separate action, permission, and audit event.

Retrying with the same idempotency key does not bypass caller checks. A stored result must never become a read path for another tenant's order.

## 8. Transaction admitting a cancellation request

An endpoint may look like:

```http
POST /orders/{orderId}/executions/{executionId}/cancellations
Idempotency-Key: cancel-request-7a9c
Content-Type: application/json

{
  "reason": "CUSTOMER_CHANGED_MIND"
}
```

Response after recording intent may be:

```http
HTTP/1.1 202 Accepted
Location: /cancellations/can-91ab
Content-Type: application/json

{
  "cancellationId": "can-91ab",
  "status": "CANCEL_REQUESTED"
}
```

`202` here means processing continues. Only return a completed result once termination conditions are met. Specific HTTP codes must match the API contract; too-late requests can return a conflict with an appropriate business code.

### 8.1. Using row locks

Inside a short transaction:

1. Obtain actor/tenant from authenticated context.
2. Check or reserve the idempotency slot atomically.
3. Read the tenant-scoped execution via `SELECT ... FOR UPDATE`.
4. Check object-level permissions and action scope.
5. If the same intent already has a result, return the corresponding operation per current permissions.
6. If the execution already has a cancellation workflow, link the duplicate request to the same operation.
7. Check state, deadline, and required approvals.
8. Create cancellation operation, transition to `CANCEL_REQUESTED`, increment epoch, and invalidate the execution lease.
9. Write outbox/audit and idempotency result in the same transaction.
10. Commit before returning the response.

```sql
SELECT *
FROM order_execution
WHERE tenant_id = :trusted_tenant_id
  AND execution_id = :execution_id
FOR UPDATE;
```

In PostgreSQL, row locks block conflicting updates or lock operations until the transaction ends; a plain SELECT is not automatically blocked solely by this row lock. Hence every related state-changing path must participate in the same protocol. [PostgreSQL — Row-Level Locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS)

Never hold locks while calling providers, waiting for workers to stop, or running long compensations. This transaction only persists the decision and intent to proceed.

### 8.2. Java service skeleton

```java
@Transactional
public CancellationView requestCancellation(
        ActorContext actor,
        UUID executionId,
        CancelCommand command,
        String idempotencyKey) {

    UUID tenantId = actor.requireVerifiedTenant();

    IdempotencySlot slot = idempotency.acquireAndCheckRequest(
        tenantId, actor.id(), "CANCEL_EXECUTION",
        idempotencyKey, executionId, command
    );

    OrderExecution execution =
        executions.lockByTenantAndId(tenantId, executionId)
            .orElseThrow(NotFoundException::new);

    // Check object permission; state conditions handled separately below.
    policy.requireCancellationAccess(actor, execution);

    if (slot.hasResult()) {
        return cancellations.viewAuthorizedResult(actor, slot.resultId());
    }

    Optional<CancellationOperation> existing =
        cancellations.findForExecution(tenantId, executionId);

    if (existing.isPresent()) {
        slot.completeWith(existing.get().id());
        return CancellationView.from(existing.get());
    }

    Instant now = executions.databaseClockNowAfterLock();
    policy.requireCancellationApprovalIfNeeded(actor, execution, command);
    execution.requireCancellableAt(now);

    CancellationOperation operation =
        cancellations.createFor(execution, actor, command.reason(), now);

    // Increment epoch, block normal workers, and invalidate old lease.
    execution.acceptCancellation(operation.id(), actor.id(), now);

    executions.save(execution);
    slot.completeWith(operation.id());
    audit.appendCancellationRequested(actor, execution, operation);
    outbox.appendCancellationRequested(execution, operation);

    return CancellationView.from(operation);
}
```

The repositories and methods are illustrative. In implementation, `acquireAndCheckRequest` must enforce the unique key alongside the request hash; never just SELECT and assume no concurrent request exists.

If catching a unique error aborts the DB transaction, roll back and re-read in a fresh transaction or use an appropriate upsert. Never continue processing on a failed transaction.

Duplicate requests arriving after the deadline do not make a new cancellation decision; they look up the result of the previously accepted operation. However, permission to view the result is still verified. Requests not yet accepted must obey the current deadline.

### 8.3. When to evaluate the deadline

If a request must wait for a row lock, a timestamp captured before waiting may no longer be valid for deciding "still within deadline." Evaluate at the arbitration point per published policy.

In PostgreSQL, `CURRENT_TIMESTAMP`/`now()` reflects transaction start, whereas `clock_timestamp()` reflects real wall time when called. Never interchange these two time functions arbitrarily in deadline checks. [PostgreSQL — Current Date/Time](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT)

If the product wants to measure against request arrival time, record that arrival time reliably and define explicit queuing rules. Client-sent timestamps are insufficient.

## 9. Conditional updates so cancellation and completion do not overwrite each other

Compare-and-set can replace row locks in some steps. Both sides must use compatible state/epoch conditions.

### 9.1. Cancellation claiming priority

Example execution update:

```sql
UPDATE order_execution
SET state = 'CANCEL_REQUESTED',
    cancel_operation_id = :cancellation_id,
    cancel_requested_by = :actor_id,
    cancel_requested_at = clock_timestamp(),
    execution_epoch = execution_epoch + 1,
    dispatch_version = dispatch_version + 1,
    lease_token = NULL,
    lease_until = NULL,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND execution_id = :execution_id
  AND state IN ('QUEUED', 'RUNNING', 'RETRY_WAIT')
  AND version = :expected_version
  AND (
      cancel_deadline IS NULL
      OR cancel_deadline > clock_timestamp()
  );
```

This update must share the transaction with the cancellation operation and outbox. If it fails, never leave an operation appearing accepted while the execution did not change accordingly.

### 9.2. Worker claiming the irreversible step

```sql
UPDATE order_execution
SET state = 'COMMITTING',
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND execution_id = :execution_id
  AND state = 'RUNNING'
  AND execution_epoch = :worker_epoch
  AND lease_token = :worker_token
  AND lease_until > clock_timestamp();
```

Only a worker that updated exactly one row and committed the transaction may dispatch this step. The side-effect intent must be persisted durably in the same transaction, with a stable effect ID.

If cancellation already transitioned state or incremented epoch, the worker cannot update. If the worker already committed `COMMITTING`, a cancel request no longer matches the allowed state set.

In PostgreSQL Read Committed, an UPDATE waiting on another transaction modifying a row may proceed on the updated row and re-evaluate the WHERE clause. This is a useful foundation for single-row conditional updates, though it does not automatically protect invariants across multiple rows or services. [PostgreSQL — Read Committed Isolation](https://www.postgresql.org/docs/current/transaction-iso.html#XACT-READ-COMMITTED)

### 9.3. Never treat "0 rows" as cancellation success

There are several possible causes:

- Another cancellation request won.
- The worker already moved to `COMMITTING` or `COMPLETED`.
- Version changed while still cancellable.
- Deadline passed.
- Object is outside tenant scope.
- Execution changed generation.

Re-read under current permissions to classify. Bounded retry when still valid, returning the same cancellation operation, or returning a conflict are possible outcomes. Never blindly return `CANCELLED` and never leak out-of-scope object states.

### 9.4. Locks and isolation do not replace the state machine

`@Transactional` does not fix an erroneous read-then-write sequence without proper isolation/locks/conditions.

`synchronized` in one JVM does not protect other instances or workers on other hosts. Distributed locks also require tokens and a contract with the target resource; an expired lock does not automatically prevent an old process from continuing to write.

Serializable can suit multi-row invariants yet requires handling serialization failures and retrying the whole transaction. It still cannot roll back a successful HTTP call at a provider. Choose mechanisms by invariant scope, not just by isolation level name.

## 10. Workers must cooperate, yet correctness cannot depend on stopping in time

Once a cancellation request is persisted, a signal can be sent for the worker to stop early. This is a cost-saving optimization; the correctness barrier still lies in durable state and conditional admission.

Workers should check:

- State and epoch when claiming or receiving a retry message.
- Lease and cancellation requests between chunks/steps.
- Write authority before each business mutation or publication.
- Committed admission before an irreversible external step.
- Token validity before writing results or transitioning states.

Conceptual skeleton:

```java
void run(ExecutionLease lease) {
    for (WorkChunk chunk : planChunks(lease.executionId())) {
        checkpoint.requireNormalExecutionStillAllowed(lease);

        ChunkResult prepared = prepare(chunk);

        // Short transaction: re-verify state/epoch/token,
        // only then persist business effects of the chunk.
        mutations.commitPreparedChunkIfAllowed(lease, prepared);
    }

    // This transaction wins COMMITTING and records the intent.
    // Side-effect dispatch is driven by an orchestrator reading committed intents.
    committing.admitFinalEffectIfAllowed(lease);
}
```

There is a gap between the checkpoint and the subsequent operation. Thus, `commitPreparedChunkIfAllowed` must re-verify within the same mutation-protection mechanism; checking only at the top of the loop is insufficient.

### 10.1. Leases and fencing

When cancellation is accepted, increment the epoch and invalidate normal leases. Cleanup uses its own token/lease for the cancellation workflow.

A stale worker resuming after a pause must be blocked by epoch/token conditions at the write destination. If the destination is object storage or a provider that does not understand tokens, DB barriers do not automatically protect those external writes.

For example, with file outputs, each attempt writes to its own immutable key; only a successfully published artifact is linked and served. Never let an old worker overwrite a shared key and corrupt the current result.

### 10.2. Java cancellation is not business rollback

`Future.cancel(true)` attempts to cancel a task; for a running task, it may request an interrupt when the implementation knows the executing thread. Interrupts do not automatically reverse committed effects or guarantee every running snippet stops immediately. [Java SE 25 — Future.cancel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html#cancel(boolean))

With `CompletableFuture`, cancellation is a form of exceptional completion; the `mayInterruptIfRunning` parameter does not drive thread interruption in that implementation. Never use the return value of `cancel(true)` as proof that a provider call stopped. [Java SE 25 — CompletableFuture.cancel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html#cancel(boolean))

When catching `InterruptedException`, apply an appropriate stop policy and preserve interrupt status; never swallow the exception and continue business steps. Yet even with well-behaved workers, confirming `CANCELLED` still requires verifying resources and the effect journal.

## 11. Releasing reservations exactly once

A common mistake:

```java
inventory.addAvailable(reservation.quantity());
reservation.markReleased();
```

A crash or concurrent request between the two steps can refund multiple times or leave states inconsistent.

With reservations and inventory in the same DB:

1. Lock the execution per the shared protocol; confirm valid cancellation processing.
2. Lock reservations and related resources in a unified order.
3. Transition reservation `HELD -> RELEASED` via conditional update.
4. Restore only the quantity from reservations that actually transitioned successfully.
5. Record ledger and cleanup status in the same transaction.

PostgreSQL example for **a single reservation**:

```sql
WITH released AS (
    UPDATE inventory_reservation
    SET state = 'RELEASED',
        released_at = clock_timestamp(),
        version = version + 1
    WHERE tenant_id = :trusted_tenant_id
      AND reservation_id = :reservation_id
      AND execution_id = :execution_id
      AND state = 'HELD'
    RETURNING tenant_id, resource_id, quantity
)
UPDATE inventory_balance AS inventory
SET available = inventory.available + released.quantity,
    held = inventory.held - released.quantity
FROM released
WHERE inventory.tenant_id = released.tenant_id
  AND inventory.resource_id = released.resource_id;
```

The enclosing transaction must verify cancellation preconditions, affected row counts, and data constraints. If the target balance does not exist or an error occurs, roll back completely; never commit a released reservation without updating the resource.

For multiple reservations sharing a resource, aggregate quantities properly or process via ordered locks. Never use a single UPDATE joining multiple sources on the same key and expect the DB to sum every quantity automatically.

The ledger can enforce:

```text
UNIQUE (tenant_id, reservation_id, effect_type)
```

Where `effect_type = RELEASE`. If the business allows multiple hold/release cycles, each cycle needs its own reservation ID/generation.

`CONSUMED` must not be refunded like `HELD`. Shipped goods, spent balances, or provisioned resources require dedicated return/compensation rules. Cancellation requests must never flip `CONSUMED -> HELD` to bypass this control.

If inventory is a separate service, do not apply the SQL above as if sharing a transaction. Send a release command with reservation ID and stable idempotency key, track the outcome, and finalize cancellation only once conditions are met.

## 12. Outbox, retries, and recovery must not revive an execution

Transitioning to `CANCEL_REQUESTED` and publishing a message via a separate call can lose the signal if the process dies between the two steps. Persisting an outbox entry in the same transaction preserves orchestration intent; the relay may deliver duplicates, so consumers must still be idempotent. [AWS — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

Cancellation messages only need identifiers such as tenant in a verified internal context, cancellation ID, execution ID, and schema version. Consumers re-read the operation and state; never take permission lists, refund fees, or resource quantities from the payload as final decisions.

Handling table:

| State/condition | Handling |
|---|---|
| Stale run message, execution CANCEL_REQUESTED or CANCELLED | Do not claim normal execution flow |
| Stale retry message, dispatch version mismatch | Do not re-dispatch execution |
| Duplicate cancel message, valid cleanup lease remains | Do not spawn a second cleanup with concurrent write rights |
| Cleanup worker dies, lease expired | Reaper resumes with a new token, keeping same cancellation/effect ID |
| Compensation hits transient error | Retry current compensation step, do not re-run original effect flow |
| Automatic retries exhausted | Transition to manual review/reconciliation, never auto-conclude CANCELLED |
| Operator replays dead-letter | Still goes through current state, epoch, service permissions, and idempotency |

Message ACK does not mean cancellation completed. Only ACK once the processing turn's result or retry plan is durably saved per broker contract. If ACK delivery duplicates, a reaper must still be able to recover a dead cleanup based on DB state.

Retries after deadlock or serialization failure should have limits and jitter; re-read state/permissions in a new transaction. Never carry over an earlier "cancellable" conclusion to force-write after a worker already won `COMMITTING`.

## 13. External side effects: cancelling does not automatically roll back the world

### 13.1. Hold admission before the irreversible step

In the example policy, issuing the final delivery order or irreversible side effect is only dispatched from a committed `COMMITTING` intent. Consequently, an earlier accepted cancellation prevents creating that intent.

In return, users may receive "too late to cancel" even if the worker has not yet sent the outbound request, because the system passed the business point of no cancellation. This is a deliberate conservative policy that must be clearly represented in the product.

To permit cancellation later in the flow, extend the protocol with the target system. Never simply add `COMMITTING` to the cancellable state set while leaving provider calls unchanged.

### 13.2. Sagas and compensation are new business operations

When multiple services have executed local transactions, compensation consists of follow-up operations to restore an appropriate business state. It is not an ACID rollback across all services. Participants need idempotency and concurrency handling; sagas do not automatically provide isolation across executions. [AWS — Saga orchestration pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-orchestration.html)

Examples:

| Known effect | Possible action required |
|---|---|
| Stock reservation only | Release reservation |
| Temporary resource created | Delete temporary resource once no longer in use |
| Confirmed payment capture | Compensate per policy via dedicated operation linked to original transaction |
| Sent cancellable command at provider | Call cancel and verify outcome per provider contract |
| Unknown whether request executed | Reconcile before deciding to compensate or finalize |

Compensation order depends on data relationships and business rules. Do not blindly run every step in mechanical reverse order if doing so destroys evidence or creates invalid states.

### 13.3. One effect, one stable business identifier

Every effect and compensation needs a durable identifier. Retries of the same effect reuse the same idempotency key per provider contract, never generating a new key per attempt.

Payload content must be bound: the same key must never change quantity, target object, original transaction, or recipient. Deduplication keys do not replace permissions or value limits.

If a provider only retains idempotency keys for a limited window, never promise infinite deduplication. Once that window expires, query/reconcile the original transaction or use another mechanism before resending.

### 13.4. "Not found" does not necessarily mean "will not happen"

A subtle race:

1. Worker records `IN_FLIGHT` intent, then stalls before sending.
2. Cancellation is accepted for a compensable preparation step.
3. Cleanup queries the provider and receives "operation not found."
4. Cleanup concludes no compensation needed, marks `CANCELLED`.
5. Old worker wakes up and sends the request.

A not-found response at step 3 does not prove the request will not arrive afterward. Waiting a fixed period also does not prove it.

Before finalizing cancellation, require one sufficiently strong basis in the real system:

- Admission design prevents this case from existing, such as irreversible steps originating only from `COMMITTING`.
- Target service checks fencing/generation or stores cancellation decisions to reject late requests.
- Orchestration protocol proves no sender or in-flight request can still create a new effect.
- The provider operation reached a sufficiently certain terminal outcome and cannot be restarted by the old intent.

Without such a basis, remain in `CANCEL_RECONCILING` or a review-required state. Never use the absence of logs as proof that execution stopped.

### 13.5. Late-arriving outcomes are facts to record, not permission to reopen

An old callback may report that a side effect actually succeeded. Never drop all callbacks simply because the current epoch differs; doing so can lose facts requiring compensation.

Separate:

- **Old execution command:** blocked if no longer authorized by state/epoch.
- **Result event of a known effect:** authenticate source, match effect ID/version, and record the fact idempotently.
- **Order state transition:** executed only per the current state machine; callbacks must never write `COMPLETED` unconditionally.

If an effect succeeded while cancellation is reconciling, the orchestrator can schedule appropriate compensation. Never revive normal execution just to "match" the callback.

## 14. When is transitioning to CANCELLED allowed?

A set of termination conditions may include:

1. A cancellation operation was accepted for the exact execution.
2. The execution remains on the cancellation branch; cleanup holds a valid token/lease.
3. Normal execution rights were closed via state/epoch and all relevant writers enforce this barrier.
4. No old commands can create uncontrolled new effects; in-flight intents have outcomes or are reliably blocked at the target.
5. Reservations and refundable quotas were released/reconciled exactly once.
6. Mandatory compensations succeeded; no unresolved `UNKNOWN` or `IN_FLIGHT` items remain.
7. Outputs have no publication/serving path violating cancellation policy.
8. Ledgers and states are consistent within the business scope.

Exact conditions depend on the product. For instance, consumed CPU costs might be non-refundable; that is no reason to misrecord metrics or blindly restore cost quota.

Database finalization must use a transaction and matching token/state conditions:

```sql
UPDATE order_execution
SET state = 'CANCELLED',
    finished_at = clock_timestamp(),
    cleanup_token = NULL,
    cleanup_lease_until = NULL,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND execution_id = :execution_id
  AND state = 'COMPENSATING'
  AND cancel_operation_id = :cancellation_id
  AND cleanup_token = :cleanup_token
  AND cleanup_lease_until > clock_timestamp()
  AND execution_epoch = :expected_epoch;
```

This SQL only illustrates the write-permission barrier. Checking the effect journal, reservations, and termination conditions must be protected under the same protocol, rather than reading via SELECT earlier and assuming nothing changed.

Prevent normal workers from inserting new intents after branching to cancellation. If every intent insertion locks/checks the aggregate the same way, the finalizer can verify the intent set is closed. If a service still creates effects bypassing the barrier, the UPDATE above cannot prove the system cancelled safely.

Operation, audit, and the `CancellationCompleted` event must update consistently with finalization. Completion events must never be emitted before commit.

## 15. API, user experience, and permission to continue cleanup

### 15.1. Return accurately what is known

| Case | Business response |
|---|---|
| Cancellation just received, cleanup running | Cancellation request accepted; processing |
| Duplicate request, same cancellation running | Return same operation, create no new side effects |
| Cleanup finished | Cancelled |
| Worker passed COMMITTING | Too late under this cancellation flow; indicate alternate action if product supports it |
| Effect still unknown | Verifying outcome; do not assert cancelled |
| Requires operations handling | Show appropriate state, keep details in permission-controlled audit |

Never report "refunded" just because a refund intent was recorded. Never report "cancellation completely failed" if the normal flow was blocked yet compensation still must continue.

The operation ID can be stored in the idempotency result and used to load the current view. This avoids forever returning a cached `CANCEL_REQUESTED` snapshot even after cancellation completed.

### 15.2. Cleanup uses service authority for an already-accepted purpose

Once a valid cancellation is accepted, cleanup typically needs to continue even if the sender closes the browser, their login session expires, or they leave the organization. Otherwise, the system could leave resources and side effects dangling.

Cleanup authority is a service permission scoped to the validly created operation, not the requester's stale JWT. Workers must never alter compensation amounts or resource scope from payload fields.

Users viewing status still require current permissions. Allowing cleanup to proceed does not entitle a suspended account to read all operation details.

### 15.3. Bulk cancellation is a collection of outcomes, not a uniform promise

In a cancellation batch, each execution still has its own arbitration point. Some orders cancel, some already passed `COMMITTING`, and some are reconciling.

Never lock thousands of executions while waiting on side effects. Use a batch operation tracking per-item results, enforcing per-item permissions, and aggregating honest progress.

If the business requires all-or-nothing across a whole batch, verify whether a real transaction scope can genuinely satisfy it. Looping over individual service calls does not make the whole set atomic.

## 16. Deliberate race condition testing

Every test must verify not only HTTP status, but also execution, cancellation operation, reservations, ledger, intents, external effects, and recoverable state.

| Scenario | Setup | Expected outcome |
|---|---|---|
| Two cancel requests with same key | Sent concurrently by same actor | One cancellation operation, one idempotency result |
| Two cancel requests with different keys | Same execution | Same cancellation workflow, no double release |
| Improper key reuse | Same key with changed execution or meaningful params | Conflict, no new operation created |
| Wrong-tenant cancel | Actor in tenant B sends tenant A execution | No state change and no data leaked |
| Unauthorized cancel | Actor may view but not cancel | Rejected prior to mutation |
| Cancel beats COMMITTING | Pause worker before admission, commit cancel first | Worker creates no final-step intent |
| COMMITTING beats cancel | Commit admission before cancel request | Cancel returns too late, no unauthorized reservation release |
| Cancel races retry | Scheduler and API both alter state | Cancelled execution never re-queued |
| Stale worker returns | Cancel increments epoch, then stale worker writes | Mutation/publication blocked |
| Lease expires | Cleanup W1 stalls, W2 gets new token, W1 returns | W1 cannot overwrite W2's results |
| Duplicate cancel after deadline | Operation already accepted before deadline | No new decision or second resource refund |
| Request waits on lock past deadline | Hold row until after deadline | Result matches published evaluation-time policy |
| Duplicate reservation release | Two cleanups both attempt HELD -> RELEASED | Inventory and ledger show only one effect |
| Reservation already CONSUMED | Normal cancel sent | Release flow cannot refund illegally |
| Commit with lost response | Cancel commits, drop response | Retry reads same operation; no duplicate effects |
| Crash before publish | DB has cancel/outbox | Relay recovers orchestration |
| Crash after external effect | Provider executed, DB missed result | Reconciles exact effect ID, creates no arbitrary new effect |
| Late-arriving callback | Old effect succeeds during cancellation | Records fact and compensates per policy, never reopens order |
| Provider returns not found | Old sender could still send afterward | Does not conclude CANCELLED from not found alone |
| Compensation timeout | Unknown whether compensated | Keeps unknown state, retries/reconciles with same ID |
| Duplicate compensation event | Same result delivered twice | No extra resource or value refunded |
| Dead-letter replay | Old execution message for CANCELLED order | Does not revive execution |
| Cleanup retries exhausted | Force repeated errors until cap | Review/reconcile required; never reports cancelled |
| Client disconnects | Close request after cancellation accepted | Cleanup continues from durable state |
| Actor permission revoked | Actor loses membership after valid request | Properly scoped cleanup continues; read endpoint still checks permission |
| Batch has too-late item | Mix QUEUED and COMMITTING | Per-item results accurate, never claims all items cancelled |

### 16.1. Cancel-wins scenario

Use latches/barriers in the test harness:

```text
Given:
  E1 RUNNING, epoch 5, token L1
  reservation R1 HELD
  worker finished preparation but has not yet reached COMMITTING admission

When:
  block worker at barrier before admission
  cancel API commits E1 -> CANCEL_REQUESTED, epoch 6
  release worker to attempt admission with epoch 5 and token L1
  let cleanup process R1

Then:
  worker's admission affects 0 rows
  no final-step intent is committed
  R1 is RELEASED exactly once
  inventory/ledger matches R1 quantity
  E1 becomes CANCELLED only after all termination conditions are met
```

### 16.2. COMMITTING-wins scenario

```text
Given:
  E1 RUNNING with valid execution rights

When:
  worker commits RUNNING -> COMMITTING alongside final-effect intent
  cancel request arrives afterward and checks current state

Then:
  cancellation is rejected under the example policy
  no accepted cancellation workflow is created
  reservation is not released by the cancellation flow
  effect is tracked to outcome or RECONCILING
```

### 16.3. Test failure paths, not just happy schedules

Use a real DB to verify locks, constraints, and transactions; mock repositories rarely prove contention ordering. For providers, use controllable fakes that can accept requests, delay responses, emit duplicate callbacks, or return outcomes at varying times.

Never just run one test with a sleep and treat passing as proof. Control points before/after commit, admission, and effect dispatch to reproduce dangerous orderings reliably.

Verify both **safety** and **liveness**:

- Safety: no double refunds, never both successfully cancelling and fulfilling normally against contract.
- Liveness: accepted cancellation requests are never lost; dead cleanups are recovered or moved to an observable review-required state.

## 17. Audit and operations

Useful events:

- `CANCELLATION_REQUESTED`, `CANCELLATION_REJECTED_TOO_LATE`.
- `EXECUTION_COMMIT_ADMITTED`, `STALE_WORKER_WRITE_REJECTED`.
- `RESERVATION_RELEASED`, `COMPENSATION_REQUESTED`, `COMPENSATION_CONFIRMED`.
- `CANCELLATION_RECONCILING`, `CANCELLATION_REVIEW_REQUIRED`, `CANCELLATION_COMPLETED`.

Each event should contain tenant, actor/service actor, execution, cancellation, epoch, version, effect ID, reservation ID, reason code, and correlation ID. Avoid logging access tokens, sensitive payment data, or unnecessary full payloads.

Metrics worth monitoring:

- Time from cancellation acceptance to completion.
- Count of cancellations stuck in reconciliation/compensation.
- Count of mutations blocked by stale epoch/token.
- Rate of too-late cancellations and exceeded retry caps.
- Discrepancies between ledger and reservations/budgets.

Runbooks must specify replay permissions, how to look up provider references, and how to resume compensation. Never use an admin "set CANCELLED" button to bypass termination conditions; manual overrides must be distinct business operations with evidence and dedicated audits.

## 18. Design mistakes to spot quickly

| Practice | Consequence | Fix |
|---|---|---|
| Write CANCELLED immediately on request | Reports success while worker/effect still running | Separate request, reconciliation, compensation, and finalization |
| Read state then save stale entity | Cancel and completion overwrite each other | Lock or CAS on valid transitions |
| Send interrupt only | Fails to restore resources, fails to block other processes | DB barriers and durable cleanup workflow |
| Use `synchronized` only | Does not protect multiple instances | Arbitration mechanism at authoritative state source |
| Treat timeout as unexecuted | Retry creates duplicate effects or duplicate compensation | UNKNOWN, effect IDs, and reconciliation |
| Release by client quantity | User alters refunded amount | Use server-managed reservations/ledger |
| Generate new key per provider retry | One intent becomes multiple side effects | Stable effect identifier |
| Old callback writes COMPLETED directly | Revives cancelling execution | Record effect fact, transition state per current branch |
| Drop callback due to stale epoch | Loses facts needing compensation | Separate old commands from real effect outcomes |
| Set CANCELLED after retries exhaust | Hides unfinished compensation | Review-required state and runbook |
| Delete job to cancel | Loses recovery source and evidence | State machine with matching tombstone/audit |

## 19. Applied exercise

Design cancellation for a paid learning-environment provisioning job:

- The job holds one resource slot and one budget reservation.
- Users may only cancel jobs within their own tenant and scope.
- Before the final environment-creation step, the worker must pass an admission point that cannot be cancelled via the normal flow.
- Jobs can retry and the provider may time out after already creating the environment.
- Accepted cancellation must block publishing access URLs to the user.
- Resources created before cancellation must be handled properly, never assuming provider timeout means uncreated.
- Cleanup may crash and resume on another worker.

Build:

1. Invariants and contract for when cancellation is permitted.
2. State machine, execution epoch, lease/token, and cancellation operation.
3. Transactions for accepting cancellation, final-step admission, and releasing reservations.
4. Effect journal plus reconciliation flow for unknown outcomes.
5. Sufficient conditions to transition to CANCELLED.
6. At least ten test scenarios, including both sides winning races and late callbacks.

The self-assessment criterion is whether a stale worker, duplicate request, or unknown outcome could cause the system to both refund resources and still let the user keep using the environment.

## 20. Key takeaways

Cancellation is a contested business workflow, not merely a stop flag. Define the arbitration point, cancellable states, and the exact meaning of completing cancellation.

Transactions, CAS, leases, and fencing guard state-mutation authority; idempotency and ledgers protect effects on retry. These mechanisms only work when every write path and side-effect dispatcher participates in the protocol.

For external services, timeouts, interrupts, or "not found" do not prove the world rolled back. Track effects, reconcile, and compensate before asserting CANCELLED.
