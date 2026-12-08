# Workflow interruption: protecting workflows when interrupted

## 1. Lesson objectives

In the **Workflow Security** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **workflow interruption** is the situation where a multi-step workflow stops or loses contact before all parties mutually know the final outcome.

Interruptions can come from a user closing the browser, network loss, request timeouts, process termination, worker restarts, or an unresponsive dependent service. Attackers can also intentionally create these conditions to hold resources, replay requests, alter data between steps, or exploit incomplete states.

The security goal is to keep business rules intact when the workflow is interrupted, while providing controlled paths for continuation, cancellation, and recovery. After this lesson, you will be able to:

- Distinguish a "failed operation" from "unknown whether the operation succeeded."
- Identify the state, evidence, and identifiers that must be durably stored before external effects.
- Design resume, retry, cancellation, and compensation without bypassing permissions or approval steps.
- Limit abuse of abandoned workflows used to lock up resources.
- Build test cases at interruption points with high business risk.

## 2. How does interruption become a business logic vulnerability?

Consider a simple checkout:

~~~text
Finalize order content
    → reserve inventory
    → request payment
    → confirm payment
    → create fulfillment request
~~~

The steps do not necessarily run in the same transaction. The internal database, payment gateway, and fulfillment system each have their own commit timing.

Suppose the payment gateway captured the funds, but the response back to the application was lost:

~~~text
Application               Payment Gateway
    | --- charge -------------> |
    |                           | Record payment capture
    | <--- response lost ------ X
    |
    | Request timeout
~~~

If the application treats the timeout as "not charged" and creates a new transaction, the customer may be charged twice. If the application treats the timeout as "charged" and ships goods, the system may ship for an unsuccessful payment.

Other common abuse patterns include:

| Exploited scenario | Potential consequence |
|---|---|
| Abandoning many checkouts after inventory reservation | Inventory held too long, others cannot buy |
| Closing the page and calling the completion endpoint directly | Skipping confirmation, payment, or approval steps |
| Modifying the cart after price was confirmed | Paying at the old price for new content |
| Resuming with someone else's workflowId | Continuing or reading data of an unauthorized object |
| Resending the command while a worker is processing | Creating extra transactions, duplicate reservations, or duplicate shipments |
| Cancelling right as payment is completing | Both getting goods shipped and having funds/limits released |
| Holding a resume token for too long | Reusing expired permission or approval contexts |

The system does not need major infrastructure failures for risk to appear. A well-timed timeout is enough to expose an unclear business contract.

## 3. Distinguish failed outcomes from unknown outcomes

Every step with side effects needs to classify at least the following outcomes:

| Outcome | Meaning | Typical handling |
|---|---|---|
| Not started | No execution intent durably recorded yet | Can start if preconditions still hold |
| Intent recorded, unknown if sent | Command and identifier saved; worker may be running | Continue the same operation, do not create a new operation |
| Confirmed success | Appropriate evidence from an authoritative source | Record outcome and open next step |
| Definite failure | Verified final outcome for that operation | Apply failure branch or release per contract |
| Unknown | Effect may have occurred, but evidence is insufficient | Reconcile, safe retry per contract, or escalate to manual handling |

**Timeouts, lost connections, and stopped workers do not by themselves prove a transaction failed.** Conversely, a "request sent" log does not prove the effect occurred.

A "not found" result when querying a provider may not be conclusive if the external system has visibility lag or the prior request is still processing. Only treat it as grounds for a new execution when the provider's contract permits that conclusion.

Do not lump every case into a single FAILED state and let the user click "try again from the start." That erases the critical distinction between an operation that has not happened and one that may have happened.

## 4. Specifying a recoverable checkout

The example in this lesson uses the following illustrative policies:

- A checkout belongs to an identified tenant and customer.
- Order content, total amount, and currency are finalized under a revision before payment.
- Each attempt that can create a payment effect has a paymentOperationId saved before calling the external system.
- Only create a fulfillment request when there is a confirmed payment and valid fulfillment resources.
- If payment succeeds but the order cannot be fulfilled, the system enters a dedicated resolution/refund flow.
- Resuming does not automatically extend inventory hold duration or restore an expired approval.

### 4.1. Invariants that must be protected

**Do not fulfill without payment evidence.**

~~~text
canRequestFulfillment
    ⇒ paymentStatus = CONFIRMED
       ∧ paidAmount = orderSnapshot.total
       ∧ paidCurrency = orderSnapshot.currency
       ∧ payment.orderRevision = orderSnapshot.revision
       ∧ valid inventoryCommitment
~~~

**A single business attempt does not create extra effects just by being resent.**

~~~text
same paymentOperationId
    ⇒ same operation identity at the provider
       and no new independent charge caused by retry
~~~

To achieve this, idempotency or equivalent protection must exist at the side-effect boundary. Merely saving a UUID in the application database is insufficient if the provider still executes every call as a new transaction.

**Inventory must not be counted as both sellable and committed to the same order.**

For example, with a simple inventory model:

~~~text
available = sellable - activeReservations - allocated
available ≥ 0
~~~

Every hold, expiration, extension, and reservation-to-allocation conversion must protect the same inventory model. Do not check against one counter and update a different concept.

**Final status must fully reflect remaining obligations.**

If cancellation was requested while a payment still has an unknown outcome, the system cannot declare "cancelled and fully resolved." It can declare "cancellation requested, reconciling." If payment capture is discovered, refund obligations must be tracked to an appropriate outcome.

### 4.2. An illustrative flow diagram

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> RESERVED: Finalize order and hold inventory
    RESERVED --> PAYMENT_PENDING: Record payment intent
    RESERVED --> CANCELLED: Cancel before any payment operation
    PAYMENT_PENDING --> PAYMENT_CONFIRMED: Confirm funds captured
    PAYMENT_PENDING --> RECONCILING: Timeout or unknown outcome
    PAYMENT_PENDING --> CANCEL_REQUESTED: Cancellation request received
    RECONCILING --> PAYMENT_CONFIRMED: Reconciliation confirms success
    RECONCILING --> CANCELLED: Definite failure confirmed and cancelled
    RECONCILING --> CANCEL_REQUESTED: Cancellation request received
    CANCEL_REQUESTED --> CANCELLED: No unresolved payment effects remain
    CANCEL_REQUESTED --> REFUND_PENDING: Confirm funds captured
    REFUND_PENDING --> CANCELLED: Confirm refund obligation completed
    PAYMENT_CONFIRMED --> FULFILLMENT_PENDING: Fulfillment authorized and resources sufficient
    PAYMENT_CONFIRMED --> REFUND_PENDING: Cannot fulfill order
    FULFILLMENT_PENDING --> COMPLETED: Confirm completion
~~~

The diagram shows only some main paths. Real systems also need refund failure branches, shipping errors, and manual handling. If branches run in parallel, separate payment, inventory, fulfillment, and cancellation states rather than forcing all combinations into a single enum.

The key point is that transition conditions must read **durable truth**. The client must not pick the next step by sending step=PAYMENT_CONFIRMED.

### 4.3. Minimum data to resume safely

| Data | Purpose |
|---|---|
| workflowId, tenantId, ownerId | Identify and restrict access per object |
| orderRevision, snapshotHash, or immutable snapshot | Bind payment to the exact finalized content |
| amount, currency | Reconcile actual amount and prevent price tampering |
| phase and status of each resource | Know which obligations were created and which remain open |
| paymentOperationId, providerReference | Reconcile the right operation, avoid recreating when outcome is unknown |
| reservationId, reservationExpiresAt | Track held resources and validity deadline |
| commandId or idempotency key, fingerprint, receipt | Recognize duplicate requests and detect same key with different content |
| version | Reject commands based on stale snapshots |
| cancelRequestedAt, nextCheckAt, deadline | Coordinate cancellation, reconciliation, and wait limits |
| audit and outbox | Record decisions and intent to execute the next step |

Not every field must reside in the same table. They must have clear relationships and be updated in transactions that protect the relevant invariants.

Browser session or a variable in a worker is not a sufficiently durable source of truth for this data.

## 5. Designing around interruption points

Ask at every data-write or external-call boundary: if the process stops right here, what will a new process know and what is it allowed to do?

| Interruption point | Trustworthy truth | Recovery action |
|---|---|---|
| Before intent-creation transaction commits | No durable intent exists for that attempt | Resend the same command; check preconditions |
| After commit, before sending externally | Operation and outbox already exist | Worker re-reads intent and continues the exact operation |
| After sending, before receiving response | Effect may have occurred | Reconcile or retry with same identifier per provider contract |
| After external success, before recording internal result | Internal state still pending while external world changed | Recover from operationId/providerReference and verified evidence |
| After result commit, before returning response/ack | Internal result is durable | Replay result, do not execute additional effects |
| After reservation expires, payment still unknown | Inventory may no longer be held; financial obligation still unknown | Prevent shipping under old reservation, continue reconciling payment |

An internal transaction ensures data in the same store commits or rolls back together. It cannot undo an effect already committed at the provider.

A handler in finally or a shutdown hook can help with cleanup, but cannot be the sole business protection mechanism: power loss, forced termination, and connection loss can prevent that code from running or completing.

## 6. Record intent first, execute effects after

### 6.1. One transaction to accept the command

Before starting payment, a transaction should simultaneously record:

1. Workflow transitions to pending payment processing.
2. Payment operation containing amount, currency, revision, and a fixed identifier.
3. Outbox requesting execution of that operation.
4. Command receipt accepted and corresponding audit entry.

If the transaction rolls back, no valid worker may create an effect from an uncommitted intent. If commit succeeds and the application stops, the outbox still allows continuation.

This is why you should not call the payment gateway first and only afterward create paymentOperationId in the database.

### 6.2. Java illustration of the payment acceptance step

The code below uses hypothetical interfaces to describe the contract. It is not a standalone application; repositories must participate in the same transaction and locks must remain held until the end of the transaction.

~~~java
PaymentAccepted requestPayment(Actor actor, PayCommand cmd) {
    return transactions.required(() -> {
        var workflow = workflows.lockForUpdate(
                actor.tenantId(), cmd.workflowId());
        access.requireCanOperate(actor, workflow);

        var scope = new CommandScope(
                actor.tenantId(), actor.id(), "REQUEST_PAYMENT");
        var fingerprint = fingerprints.of(
                cmd.workflowId(), cmd.expectedVersion(),
                cmd.orderRevision());

        var receipt = receipts.find(scope, cmd.idempotencyKey());
        if (receipt.isPresent()) {
            requireSameFingerprint(receipt.get(), fingerprint);
            return receipt.get().acceptedResult();
        }

        requireVersion(workflow, cmd.expectedVersion());
        requirePhase(workflow, RESERVED);
        requireRevision(workflow, cmd.orderRevision());
        requireSnapshotStillAuthorized(workflow, actor);
        requireReservationValid(workflow, clock.instant());
        requireNoUnresolvedPaymentOperation(workflow);

        var operationId = operationIds.next();
        var operation = PaymentOperation.requested(
                operationId,
                workflow.id(),
                workflow.orderSnapshot()); // Server-finalized amount.

        paymentOperations.insert(operation);
        workflow.markPaymentPending(operationId);
        workflows.save(workflow);
        outbox.insertPaymentRequested(operationId, workflow.id());

        var result = new PaymentAccepted(workflow.id(), operationId);
        receipts.insert(scope, cmd.idempotencyKey(), fingerprint, result);
        audit.insertPaymentRequested(actor, workflow, operationId);
        return result;
    });
}
~~~

Points to uphold during implementation:

- Workflow queries must be scoped by tenant and object; knowing workflowId does not grant permission.
- Snapshot contains finalized business data; never accept a replacement total amount from the client.
- Reservation checks must coordinate with expiration or reservation-conversion flows via appropriate locks/versioning/conditional updates. Merely comparing time on a stale read is insufficient.
- There must be a constraint preventing two unresolved payment operations from representing the same payment intent, even under concurrent requests.
- Receipt has a unique constraint on scope and key. Duplicate key errors must roll back the losing transaction; re-read the receipt in a new transaction to compare content.
- The transaction wrapper only returns success externally after commit. Accepted means the work was recorded, not that payment succeeded.

In the example, the receipt is checked before version and phase checks so that a valid retry receives the saved result even if the workflow has progressed further. Current access rights must still be verified before returning the receipt.

### 6.3. Workers must continue the exact operation

Workers take details from the saved operation, never reconstruct the amount from the current cart, and never generate a new payment key on each retry.

A processing cycle might include:

~~~text
Read committed operation
    → claim processing right via conditional update
    → record start of dispatch
    → call provider with stable identifier
    → verify result
    → commit internal result and intent for next step
~~~

Network calls typically stay outside transactions that hold database locks for long. Therefore, actively handle the gap between "recorded start of dispatch" and "outcome known."

If a worker times out:

~~~text
operationId stays the same
provider idempotency key stays the same
amount, currency, orderRevision stay the same
outcome transitions to reconciliation-needed if still unknown
~~~

Do not change identifiers just to escape a timeout error. The provider's idempotency key retention window is also part of the contract. Once that window expires, do not assume resending the old key still deduplicates.

### 6.4. Recording outcomes must prevent duplicates and state regression

Callbacks and reconciliation workers may both learn of an outcome. The outcome-recording handler must:

1. Verify source and bind the outcome to the right provider account, operation, amount, currency, and object.
2. Lock or conditionally update the related payment operation/workflow.
3. If the outcome was already applied, return the corresponding result without creating additional effects.
4. Do not let a timeout or stale response overwrite a confirmed success outcome.
5. Record the outcome, audit, processed marker, and outbox for the next step in the same transaction.
6. Re-check cancelRequested and resource status before allowing fulfillment.

A late "pending" response must not move an operation from CONFIRMED back to PENDING. A valid success callback for the right operation must also not be ignored just because the user logged out: it is a financial fact that must be recorded before deciding whether to ship or refund.

Workers use a service identity with permissions scoped by design. They do not depend on the initiator's login session remaining alive to decide whether to record funds that were captured.

## 7. Resume, retry, and cancellation are three distinct behaviors

| Behavior | Purpose | What must not be inferred |
|---|---|---|
| Resume | Continue from durable state and currently permitted step | Does not prove old permissions or approvals are still valid |
| Retry | Resend the same intent after a transient error or lost response | Does not imply permission to create a new external operation |
| Cancel | Request stopping unexecuted parts and resolving incurred obligations | Does not mean all previous effects have been undone |

### 7.1. Resume must be decided on the server

A resume endpoint should read current state, verify object-level permission, and determine valid actions. The client can express intent to continue, but must not self-assert that prior steps completed.

If using a resume token:

- The token must be bound to the workflow, purpose, and appropriate usage scope.
- The server still verifies permissions on the workflow; tokens normally do not replace authentication.
- The token has an expiration and must have a way to be invalidated when context changes.
- The token does not allow altering amount, revision, or skipping phases.
- The token should not leak secrets through URLs, logs, or unintended places.

If a product intentionally allows a capability token to substitute for part of authentication, it must explicitly specify the permissions the token grants, who can use it, and how it is revoked. Do not accidentally turn a workflow continuation code into authorization to pay or approve.

### 7.2. Distinguish historical evidence from permission for a new action

When resuming, decide per step:

- A payment confirmation that already happened remains a fact to preserve.
- An approval tied to an old revision does not authorize processing new content.
- Permission to execute the next step must be checked under current policy.
- An expired step-up authentication may need to be redone before a sensitive action.
- A receipt of an old command may be returned to someone currently permitted to view it, but does not grant permission to run a new command.

Do not "reset" the entire workflow just because current permissions changed. Doing so can sever links to existing payments or reservations.

### 7.3. Cancelling while payment outcome is unknown

Suppose the user clicks cancel while a worker may have already sent the charge request. The appropriate flow is:

~~~text
Record cancelRequested
    → block opening any uncommitted fulfillment steps
    → determine outcome of the existing payment operation
    → if not captured and safe to terminate: complete cancellation
    → if captured: create refund obligation
    → if unknown: continue reconciling, do not declare resolved
~~~

An operation awaiting dispatch can be cancelled immediately if cancellation and dispatch claim contend through the same conditional update: if cancel wins, the worker cannot start sending; if dispatch wins, the effect must be treated as potentially occurred.

Checking "not sent" and then updating CANCELLED in separate statements creates a race: the worker can send right between those two steps.

If a worker was already allowed to begin dispatch, lease expiration does not prove the old worker will not still call the provider. A query returning transaction not found also does not necessarily rule out a late send. Declaring definite cancellation requires grounds in the provider's contract, such as a terminal state preventing further execution or expiration enforced by the side executing the effect; lacking such grounds, maintain the reconciliation obligation.

## 8. Resource expiration and preventing hoarding via abandonment

### 8.1. Resource holds must be independent of client presence

Closing a browser does not guarantee the server receives a reliable notification. Do not use page-close events as the sole mechanism to release inventory, promo codes, or quota.

Every hold type needs:

- Start time and expiration set by the server.
- Extension rules and extension limits.
- A reclamation process that can safely rerun.
- Constraints preventing simultaneous expiration and conversion into allocation.
- Limits on resources a single actor may hold concurrently.

A TTL column in a table is just data. There must be an enforcement mechanism for expiration, and commands consuming reservations must verify validity at decision time.

### 8.2. Do not extend expiration via read operations

If every polling or resume call sets expiresAt = now + TTL, a user can hold resources indefinitely simply by sending periodic requests.

An illustrative policy might hold inventory for a fixed window, allowing a limited number of extensions if business conditions are met. Specific numbers must be based on product and operational capacity; there is no single right TTL for every system.

Abuse countermeasures can include per-account/tenant quotas, limits on concurrent workflows holding inventory, per-object checks, and rate limiting. Rate limiting a single endpoint does not replace invariants on total held resources.

### 8.3. Inventory expiration does not erase financial obligations

If a reservation expires while payment is still UNKNOWN, the system may have to return inventory to the pool to protect availability, per chosen policy. At the same time, it must record that the order no longer has fulfillment rights under the old reservation.

If payment capture is later discovered, only two options exist:

- Re-reserve inventory via a valid new operation, if policy allows and finalized content can still be fulfilled; or
- Move to resolution/refund.

Do not re-claim an item already allocated to another order, and do not delete the payment operation to pretend nothing happened.

## 9. Durable recovery and compensation

### 9.1. Checkpoints must accompany business mutations

A lastCompletedStep field is only useful if updating it is consistent with the data that step produces.

Both of the following write patterns are dangerous:

~~~text
Write checkpoint = RESERVED
    → process stops
    → no actual reservation exists
~~~

~~~text
Create reservation
    → process stops
    → checkpoint is still OPEN
    → resume creates another reservation
~~~

Within the same database, commit reservation, workflow state, audit, and next-step intent in the same transaction. Across different systems, use identified operations, duplicate handling, and reconciliation; adding a step column does not create cross-system atomicity.

### 9.2. Outbox and queues do not eliminate duplicate execution

A worker may record the result and then stop before acking the message. The queue will redeliver the message; a publisher may also replay the outbox.

Therefore, distinguish:

- eventId: identity of a message/event.
- operationId: identity of a business effect.
- attempt: one try at executing an operation.
- workflowId: identity of the entire workflow.

An operation can have multiple attempts yet still create only one corresponding effect under the contract. If a new event accidentally creates a new operation on every retry, deduplicating by eventId may not be enough.

### 9.3. Leases and fencing protect different boundaries

Leases distribute work among workers, but a worker can run slowly or resume after its lease expires.

For internal data writes, monotonically increasing versions or fencing tokens can reject updates from a worker that lost ownership. Checking must happen at the protected resource.

For external calls, a fencing token stored only in the application's table does not stop the provider from executing a request from an old worker. Provider-side mechanisms such as idempotency, execution conditions, or appropriate cancellation/expiration protocols are needed.

Do not use "there is a distributed lock" as the sole proof that duplicate or late payment calls cannot happen.

### 9.4. Compensation is a new business operation

Compensation does not always restore the real world to its initial state:

| Effect that occurred | Recovery action that may be needed |
|---|---|
| Internal inventory hold | Release reservation once, if not yet converted to allocation |
| Funds captured | Create refund request and track outcome |
| Waybill created | Request cancellation if carrier still permits |
| Goods shipped | Intercept delivery or return flow per policy |
| Promo code consumed | Restore usage per policy, with controls against improper reuse |

Each compensation needs its own preconditions, state, identifier, idempotency, and audit. A refundOperationId must be distinct from the original paymentOperationId and reference the charge to refund; do not mix keys across the two effect types.

If compensation fails, persist the incomplete obligation and schedule bounded retries. Do not mark the whole workflow resolved just because a compensation request was emitted.

### 9.5. Reconciliation is part of the design

A reconciliation process can find operations pending/unknown past a threshold, query external outcomes, and apply valid transitions. It needs:

- nextCheckAt, backoff intervals, and appropriate jitter to avoid all workers resending simultaneously.
- Bounds on retry count and duration per dependency contract.
- Claiming mechanism and duplicate-result protection.
- Escalation path to manual handling when safe conclusion is impossible.
- Retention rules keeping evidence and identifiers long enough for query, retry, and callback windows.

Escalating to manual handling must not implicitly erase financial obligations or allow creating a new payment. Operators also need actions checked for permissions, version, and audit; avoid a "reset to start" button that can cause re-charging.

## 10. Testing by deliberately inducing interruptions

Do not test only the happy path. Choose boundaries where one side may have committed while the other does not yet know, then stop or inject faults in a controlled way.

### 10.1. Scenario matrix

| Scenario | What must be verified |
|---|---|
| Close browser after command commits | Work can still be found and recovered; does not depend on client session |
| Process stops before operation-creation commit | No half-baked intent/outbox for that attempt and no external call from uncommitted data |
| Stop after outbox commit, before dispatch | New worker continues the exact saved operation |
| Provider captures funds then drops response | Operation is reconciled or retried with same identifier; no independent charge created |
| Result recorded but queue not acked | Redelivered message creates no extra fulfillment or counter updates |
| Two concurrent resume requests | Only valid transitions accepted; no duplicate reservation/operation |
| Resume from different tenant or owner | Cannot read or control the workflow |
| Alter amount/revision in resume request | Cannot use old snapshot's approval or payment for new content |
| Cancellation races with dispatch | Winner determined consistently; if effect may have occurred, do not declare final cancellation |
| Reservation expires while payment unknown | Do not ship under expired reservation; retain reconciliation obligation |
| Success callback arrives after cancellation request | Record payment fact and open appropriate resolution branch; do not auto-ship |
| Pending callback arrives after confirmed | Do not regress state or recreate operation |
| Operational permission revoked during interruption | Block new actions per policy; still process evidence of already-occurred effects |
| Continuous polling/resume | Does not extend resources indefinitely |
| Reuse old key with different payload | Report conflict, do not execute new intent |
| Old worker resumes after losing lease | Does not overwrite new state; external effects protected at provider boundary |
| Compensation fails or refund message redelivered | Obligation remains tracked; no duplicate refund |

### 10.2. A high-signal fault-discriminating test

Use a simulated payment gateway whose state is independent of the application database:

~~~text
1. Create order revision 7, total 500000 VND, valid inventory hold.
2. Accept payment operation P and commit outbox.
3. Fake provider records success for P.
4. Cut off response before application records outcome.
5. Start another worker and resend command with the same key.
6. Have reconciliation query or retry under the same identifier P.
7. Read state from a new transaction.
~~~

Observations required:

- Provider has only one capture effect corresponding to P.
- Application references exact P and revision 7.
- Amount/currency matches snapshot.
- No new payment operation created merely due to timeout.
- Fulfillment step opens only if current resources and policy allow.
- Audit reflects the send attempt, interruption, and how the outcome was recovered.

Merely mocking the charge function and throwing an exception on the first call does not prove the "charged but lost response" scenario. The fake provider must actually record the effect before simulating connection loss.

### 10.3. Concurrency tests must coordinate at the exact race point

For the cancel/dispatch race:

1. Prepare a committed operation not yet claimed for processing.
2. Use two independent transactions/connections for cancel and dispatch claim.
3. Coordinate so both contend on the same state/version.
4. Run both cancel-wins and dispatch-wins cases separately.
5. Verify cancel-wins has no valid dispatch; dispatch-wins goes through awaiting-outcome/reconciliation as needed.

For a worker that has begun sending, also test the case where an old worker pauses and then resumes. Do not conclude safety merely because a database lease was granted to a new worker.

### 10.4. Test both recoverability and abuse resistance

A workflow may not corrupt amounts yet still be abused to exhaust resources. Also test:

- Does creating many abandoned workflows hit hold quotas?
- Is there any side endpoint extending or creating extra reservations outside general rules?
- Can an account recreate workflows right upon expiration to hold the same resource forever?
- Do too many unknown operations stall all workers?
- Does reconciliation continue operating after application restarts or new version deployments?

These scenarios relate directly to business logic protection, because held resources must serve the right actor, duration, and purpose.

## 11. Observability to detect stuck workflows

Track at a minimum:

- Age of workflows and operations in pending/unknown states.
- Number of expired reservations not yet reclaimed or processed.
- Retry counts per operation and idempotency conflict counts.
- Payments confirmed successful without a fulfillment or refund branch.
- Failed compensations, late/duplicate callbacks, and outcomes rejected due to data mismatch.
- Abandoned workflow counts and total held resources per account/tenant.

Logs and audits should link workflowId, operationId, eventId, attempt, and version. Do not log sensitive payment details, authentication credentials, or full resume tokens merely for tracing convenience.

User messages should reflect truth, for example: "Request received, confirming payment" or "Cancellation request received, determining refund obligation." A line saying "Failed, please pay again" is inappropriate while the external outcome remains unknown.

## 12. Design smells to review

| Smell | Risk |
|---|---|
| Storing progress only in session or worker memory | Cannot resume reliably after restart or session change |
| Timeout always resets to the first step | Recreates effects that may have already occurred |
| Calling provider before saving operation | External effect exists without a durable identifier for reconciliation |
| A new key for each retry | Deduplication no longer recognizes the same intent |
| Setting workflow to CANCELLED before knowing obligations | Hides unresolved charges or refunds |
| Every resume extends TTL | Creates an infinite resource-holding path |
| Trusting step/status from client | Allows skipping steps or restoring expired contexts |
| Assuming leases block all old workers | Misses late effects at external systems |
| Deleting abandoned workflows while unknown operations exist | Loses reconciliation data and business evidence |
| Uncontrolled "manual reset" | Operational path becomes a way to bypass the state machine |

## 13. Case study exercise

An order holds the last unit of a product in inventory. A worker sends payment operation P; the payment gateway captures the funds, but the response is lost. The user clicks cancel, the reservation expires, and then the success callback arrives.

Determine:

1. After the timeout, which state accurately expresses the level of certainty?
2. Upon receiving cancellation, what additional intent must the system store and which steps must it block?
3. Does reservation expiration allow deleting P or treating payment as failed?
4. Against what data must the callback be reconciled?
5. If the product has already been sold to another order, what obligation must the workflow open?
6. When the callback is redelivered, which effects must not be repeated?
7. If the refund request also times out, which identifiers and states must be retained?

A sound solution must preserve P throughout, record that payment occurred, refuse to ship under the old reservation, and create/track a refund obligation if the order cannot be fulfilled. "Go back to OPEN and retry" fails to protect the facts that have occurred.

## 14. Review checklist for an interruptible workflow

Before implementation, write down clearly for each step:

~~~text
Step and target object:
Preconditions, permissions, and revision:
Internal changes that must commit together:
External system effects:
Stable identifier of the effect:
Evidence of definite success or definite failure:
How unknown outcomes are represented:
Behavior on retry/resume/cancel:
Held resources and deadlines:
Rules for handling old workers and duplicate messages:
Compensation or reconciliation:
Interruption test cases:
~~~

An interruption-resilient workflow must have answers grounded in persisted data and execution contracts. Whether the client keeps the page open, whether a worker is alive, or whether a request received a response is insufficient evidence to determine the state of funds, inventory, or approval authority.
