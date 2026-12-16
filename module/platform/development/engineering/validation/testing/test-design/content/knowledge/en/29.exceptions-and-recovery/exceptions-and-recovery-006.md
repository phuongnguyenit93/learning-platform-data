# Compensating, Recovering, and Resuming Interrupted Work

## Learning Objectives

After this lesson, you will be able to distinguish retry, resume, rollback, compensation, and reconciliation; identify the state that must be persisted so work can resume after a process stops; design checkpoints and idempotency to avoid duplicating effects; build retry policies based on error type, deadlines, and budgets; model multi-step workflows with compensation; handle redelivered messages, dead workers, and unknown external outcomes; and design tests proving work recovers properly without lost or duplicated effects.

## 1. What must interrupted work recover?

A job may span multiple steps and depend on databases, message queues, external services, or users. For example, processing an order may include:

1. Validate order and address.
2. Reserve inventory.
3. Capture payment via payment provider.
4. Create shipping request.
5. Send confirmation notification.
6. Mark workflow completed.

If the process stops after step 3, upon restart the system needs to know:
- Which job is being processed.
- Which steps have durably completed.
- Which step is running or has an unknown outcome.
- Which effects already occurred in other systems.
- Where to resume without duplicating effects.
- If unable to continue, whether to compensate or escalate to manual handling.

**Recovering and resuming interrupted work** is the process of bringing an incomplete workflow or task back to a consistent state, then continuing from a safe point or terminating according to a defined policy.

A reliable system does not depend on a single worker running continuously from start to finish. It persists enough state so another worker can take over after a crash, restart, timeout, deployment, or connection loss.

## 2. Distinguishing retry, resume, rollback, compensation, and reconciliation

These concepts are often used together but solve different problems.

| Mechanism | Purpose | Example |
|---|---|---|
| Retry | Re-attempt an operation likely to succeed after a transient error | Calling a service again after a 503 error |
| Resume | Continue a workflow from a checkpoint or incomplete step | Resuming report generation from segment 4 |
| Rollback | Discard uncommitted changes within a local transaction | Database rollback when writing ledger fails |
| Compensation | Execute a business action to offset an effect that already occurred | Refunding after payment was captured |
| Replay | Re-feed an input or message for reprocessing | Re-reading events from a saved offset |
| Reconciliation | Cross-check state across systems to determine the actual outcome | Querying the payment provider after a timeout |

### 2.1. Retry is not synonymous with resume

Retry typically repeats an operation or execution attempt. Resume continues a process from saved state. If a workflow has 10 steps and 8 have completed, retrying the whole workflow might repeat the previous 8 effects. Proper resume skips completed steps and handles the remaining ones.

A workflow can both resume and retry:
- Resume from the payment step.
- The previous payment step had an unknown outcome.
- The system looks up or retries the payment operation using the same idempotency key.
- Once the outcome is known, the workflow proceeds to the shipping step.

### 2.2. Rollback does not replace compensation

Rollback applies only to changes within a rollbackable transaction boundary. If an external service already transferred funds, created a waybill, or sent a notification, a database rollback cannot erase that action.

Compensation is a new action aimed at bringing the business to an acceptable state. A refund does not make the payment capture unhappen; it creates a refund transaction linked to the original transaction.

### 2.3. Reconciliation is required when outcomes are unknown

A timeout does not prove an operation failed. The server may have processed the request while the response was lost. In that case, blind retry can create a second effect.

Reconciliation queries the authoritative source, such as the payment provider, to determine:
- Transaction was not created.
- Transaction succeeded.
- Transaction was declined.
- Transaction is still processing.
- Cannot be determined and requires waiting or intervention.

Do not transition an `UNKNOWN` status to `FAILED` merely because the client timed out.

## 3. Work state model

A durable workflow needs explicitly persisted states. Examples:

| State | Meaning | Action that can be taken |
|---|---|---|
| PENDING | Created, not started | Worker can claim |
| RUNNING | Owned by a worker | Continue current step |
| WAITING_RETRY | Encountered transient error, awaiting retry time | Retry when due |
| WAITING_EXTERNAL | Waiting on external system or callback | Poll or await callback |
| COMPENSATING | Executing compensating actions | Continue compensating from checkpoint |
| COMPENSATION_RETRY | Compensating action hit transient error | Retry when due |
| COMPENSATION_FAILED | Cannot finish auto-compensation within retry policy | Route to MANUAL_REVIEW or handle per policy |
| COMPENSATED | Required compensations confirmed | Retain final state and audit trail |
| COMPLETED | All required steps finished | Do not re-run |
| FAILED | Final failure per policy | Report error or route handling |
| MANUAL_REVIEW | Unknown outcome or requires business decision | Investigate and handle manually |
| CANCELLED | Cancelled per contract | Clean up or compensate required effects |

States should reflect business progress, not just process or thread status. A worker can die while the workflow stays `RUNNING`; the system needs leases or heartbeats to determine when another worker may take over.

### 3.1. Workflow state and per-step state

A workflow may have overall state `RUNNING` while individual steps have their own states:

| Step | Example state |
|---|---|
| ValidateOrder | SUCCEEDED |
| ReserveInventory | SUCCEEDED |
| CapturePayment | UNKNOWN |
| CreateShipment | NOT_STARTED |
| NotifyCustomer | NOT_STARTED |

Do not store only a step index number if the workflow has branches, retries, or compensations. Record per-step state and dependencies to know which step can run next.

### 3.2. States must not jump arbitrarily

Define valid state transitions. Examples:
- `PENDING` → `RUNNING`.
- `RUNNING` → `WAITING_RETRY`.
- `WAITING_RETRY` → `RUNNING`.
- `RUNNING` → `WAITING_EXTERNAL`.
- `WAITING_EXTERNAL` → `RUNNING`.
- `RUNNING` → `COMPLETED`.
- `RUNNING` → `COMPENSATING`.
- `COMPENSATING` → `COMPENSATION_RETRY`.
- `COMPENSATION_RETRY` → `COMPENSATING`.
- `COMPENSATING` → `COMPENSATION_FAILED` or `COMPENSATED`.
- `COMPENSATION_FAILED` → `MANUAL_REVIEW`.
- `RUNNING` → `FAILED` if failure is determined final.

Prevent a stale worker from overwriting state after a new worker has taken over. This involves optimistic locking, leases, and fencing tokens.

## 4. Checkpoints: persisting progress at resumable boundaries

A **checkpoint** is a durable state record describing a job's progress at a defined point. When a worker stops, a new worker reads the checkpoint to see what finished and where to resume.

A checkpoint may contain:
- `workflow_id` or `job_id`.
- Current `step_id`.
- Step status.
- Input reference or input version.
- Saved output reference.
- Effect's idempotency key.
- Attempt count.
- Next retry timestamp.
- Workflow version.
- Lease owner and lease expiry.
- Update timestamp.
- Error code and appropriate diagnostic info.

Avoid storing large payloads or sensitive data directly in checkpoints if references to secure storage can be used instead. Apply access control, encryption, and retention policies.

### 4.1. Choosing checkpoint boundaries

Checkpoints should be written at boundaries where state can be unambiguously interpreted. Examples:
- After a step completes and its result is durably saved.
- After an outbox record commits alongside business changes.
- After a provider confirms and the outcome is saved.
- After a data segment is written and uniquely identifiable.

Do not checkpoint mid-operation without knowing whether the operation took effect. If a crash happens at that exact moment, the system must have a way to determine the outcome or re-execute safely.

### 4.2. Updating effects and checkpoints consistently

For changes within the same database, persist business data and step state in the same transaction whenever possible.

Example:
1. Update order status.
2. Write ledger.
3. Write outbox event.
4. Update step status to `SUCCEEDED`.
5. Commit everything in the same transaction.

If the transaction rolls back, both the business change and corresponding checkpoint roll back. If commit succeeds, the taking-over worker sees both.

A design flaw is writing the checkpoint before executing the side effect:
- Checkpoint records step finished.
- Worker crashes before writing data.
- New worker skips the step.
- Effect is lost.

Another flaw is executing the side effect first, then crashing before writing the checkpoint:
- Side effect already occurred.
- Checkpoint still shows incomplete.
- New worker re-runs and may duplicate the effect.

For external side effects, idempotency keys, state lookups, or inbox/outbox mechanisms are needed to bridge the gap between two systems.

### 4.3. Example checkpoint structure

~~~json
{
  "workflowId": "ORDER-2026-1008",
  "workflowVersion": 3,
  "currentStep": "CapturePayment",
  "status": "WAITING_EXTERNAL",
  "steps": {
    "ValidateOrder": {
      "status": "SUCCEEDED"
    },
    "ReserveInventory": {
      "status": "SUCCEEDED",
      "reservationId": "RES-501"
    },
    "CapturePayment": {
      "status": "UNKNOWN",
      "idempotencyKey": "ORDER-2026-1008-PAYMENT"
    },
    "CreateShipment": {
      "status": "NOT_STARTED"
    }
  },
  "attempt": 2,
  "updatedAt": "2026-12-10T10:15:00Z"
}
~~~

This is an illustrative example. Avoid storing card details or payment secrets in checkpoints. Sensitive IDs should be stored per security policy, retaining only data needed to resume.

## 5. Resuming a workflow from a checkpoint

A basic resume algorithm:

1. Find workflows not in a terminal state.
2. Acquire processing authority via lease or appropriate locking.
3. Read the latest checkpoint.
4. Verify workflow version and input data.
5. Load per-step states.
6. Skip durably completed steps.
7. For `UNKNOWN` steps, query the authoritative system before retrying.
8. For steps with transient errors, check retry policy and deadlines.
9. Continue with the next runnable step.
10. Write checkpoint after each successful boundary.
11. Upon completion, transition workflow to terminal state.
12. Release lease.

Pseudocode:

~~~python
def resume_workflow(workflow_id):
    lease = acquire_lease(workflow_id)
    if lease is None:
        return "OWNED_BY_ANOTHER_WORKER"

    try:
        state = load_checkpoint(workflow_id)

        validate_workflow_version(state)
        validate_input_reference(state)

        for step in ordered_steps(state):
            if step.status == "SUCCEEDED":
                continue

            if step.status == "UNKNOWN":
                outcome = reconcile(step)

                if outcome == "SUCCEEDED":
                    persist_step_success(step, outcome)
                    continue

                if outcome == "FAILED":
                    transition_to_failure_or_compensation(step)
                    return "FAILURE_POLICY_APPLIED"

                return mark_waiting_external(step)

            result = execute_or_retry(step)
            if result == "RETRY_LATER":
                return mark_waiting_retry(step)
            if result == "FAILED":
                transition_to_failure_or_compensation(step)
                return "FAILURE_POLICY_APPLIED"
            persist_step_success(step, result)

        mark_workflow_completed(workflow_id)
        return "COMPLETED"
    finally:
        release_lease_if_owned(lease.owner_id, lease.fencing_token)
~~~

This is high-level pseudocode. In real implementations, state writes must check lease/fencing tokens and use proper transactions. Never allow an old worker to keep writing after its lease expired and a new worker took over.

## 6. Idempotency: prerequisite for safe re-execution

**Idempotency** means executing the same logical operation multiple times produces the same business outcome as executing it once, within the defined scope and retention window.

Examples:
- Resending a payment request with the same key does not capture money a second time.
- Reprocessing the same message does not create another ledger entry.
- Resuming report generation does not re-append already written rows.
- Resending an inventory reservation command does not reserve stock a second time.

### 6.1. Idempotency keys

A key should:
- Represent one logical business operation.
- Have a clearly defined uniqueness scope, e.g., per merchant, tenant, or workflow.
- Remain stable across retries and resumes.
- Be stored alongside a payload fingerprint.
- Have a retention period long enough for the retry and replay window.
- Not contain secrets or unnecessary personal data.

If the same key is sent with a different payload, the system must handle it per contract—usually rejecting with conflict rather than silently returning old results for a new request.

### 6.2. Idempotency is more than caching responses

Caching responses by key helps return prior results, but side effects must also be protected:
- Creating one transaction.
- Writing one set of ledger entries.
- Emitting one logical event.
- Applying one state update.

Checking the key and writing the effect must be atomic or race-protected. If two workers both check "key does not exist" and both create the effect, idempotency is broken.

### 6.3. At-least-once delivery and effectively-once semantics

In distributed systems, messages or requests can frequently be redelivered. Instead of assuming a message is processed exactly once, design consumers to be safe when receiving it multiple times.

A common pattern:
- Broker delivers messages with at-least-once semantics.
- Consumer stores message ID or idempotency key in an inbox/dedup table.
- Applying business changes and marking the message processed occur in the same transaction.
- Redeliveries read the processed outcome and do not re-apply side effects.

This achieves business effects equivalent to exactly-once within a controlled boundary. It does not mean every network hop or external system receives the message only once.

## 7. Retrying by error type

Not all errors should be retried. Retrying unrecoverable errors wastes load and prolongs failure.

### 7.1. Error classification

| Error type | Example | Handling approach |
|---|---|---|
| Transient | 503, temporary connection drop, lock contention | Bounded retry |
| Permanent | Bad data, insufficient permission, rule violation | Do not retry automatically |
| Conflict | Version mismatch, idempotency key reused with different payload | Read state or request proper resolution |
| Unknown outcome | Timeout after sending request, lost response | Reconcile before retrying |
| Cancelled | User or system cancelled | Stop per policy and compensate if needed |
| Poison input | Message always errors due to payload or code | Quarantine, DLQ, or manual handling |

Errors may be classified differently depending on the service. For example, HTTP 429 may retry after `Retry-After`; HTTP 409 may be a conflict not suited for immediate retry; some 5xx errors have unknown outcomes if the server executed side effects before failing.

### 7.2. Exponential backoff

A common retry policy increases wait intervals exponentially:

\[
delay_n = min(maxDelay,\ baseDelay \times 2^{n-1})
\]

Example with 1-second base delay and 16-second max delay:

| Retry # | Base wait duration |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 onward | Up to 16 seconds |

Not every error should share the same schedule. Respect `Retry-After` if provided by contract and cap total duration.

### 7.3. Jitter

If many workers retry on the same fixed schedule, they can create synchronized traffic spikes. Jitter adds random variation to wait times to spread out requests.

Full jitter example:
- Compute backoff cap for the attempt.
- Pick a random delay between 0 and the cap.
- Do not exceed remaining deadline.

When testing, do not assert an exact random delay. Inject a fake clock and random source to verify bounds, attempt counts, and deadlines deterministically.

### 7.4. Retry budgets and deadlines

A policy should bound:
- Maximum number of attempts.
- Total allowed duration.
- Global or per-dependency retry counts.
- Load amplification caused by retries.
- Cutoff before the workflow deadline.

If each step has 5 retries and a workflow has 10 steps, total calls can grow enormously. Workflow-level or dependency-level retry budgets are needed.

### 7.5. Retry only when the operation is safe

Before retrying, ask:
- Is the operation idempotent?
- Is the previous outcome known?
- Is there a stable idempotency key?
- Can state be queried first?
- Did any side effects already occur?
- Do deadline and retry budget remain?

Do not automatically retry charging money or sending emails without duplicate-prevention mechanisms.

## 8. Compensation in multi-step workflows

A multi-system workflow typically cannot use a single database transaction. Each step may commit separately. When a later step fails, the system uses a **saga** or compensating workflow to bring the business back to an acceptable state.

Order placement example:
1. ReserveInventory.
2. CapturePayment.
3. CreateShipment.
4. ConfirmOrder.

If `CreateShipment` fails after payment was captured, the workflow may:
- Release inventory.
- Refund payment.
- Mark order `CANCELLED` or `COMPENSATION_PENDING`.
- Record an audit trail linking the actions.

### 8.1. Compensation is not necessarily an exact inverse

Some actions cannot be completely undone:
- A sent email cannot be recalled.
- An event already processed by a consumer cannot erase history.
- Delivered goods require a return process.
- Captured payments require a refund, which may take time and incur fees.
- An expired reservation may require creating a new reservation.

Compensation is a new business action with its own meaning, not erasing traces of prior actions.

### 8.2. Compensating in reverse order

If steps run sequentially and depend on each other, compensations usually execute in reverse order. Business rules may require a different sequence for safety, so dependencies and pre/post-conditions must be explicit:

| Completed step | Possible compensation |
|---|---|
| ConfirmOrder | CancelOrder or transition to adjustment state |
| CreateShipment | CancelShipment or RequestReturn |
| CapturePayment | RefundPayment |
| ReserveInventory | ReleaseReservation |

Not every step has a compensation. Logging and notifying may suffice if the action is irreversible.

### 8.3. Compensation can also fail

A refund can time out, a provider can decline, or a service can be unavailable. In that case, the workflow must not be marked `COMPENSATED` merely because a refund request was sent.

Dedicated states are needed:
- `COMPENSATING`.
- `COMPENSATION_RETRY`.
- `COMPENSATED`.
- `COMPENSATION_FAILED`.
- `MANUAL_REVIEW`.

Persist each compensation step, attempt, provider result, and link to the original action. Compensation retries must be idempotent.

## 9. Resuming message-processing work

With a message queue, a worker typically:
1. Receives message.
2. Executes business processing.
3. Persists result.
4. Acknowledges message.

If the worker acknowledges before durably persisting results and then crashes, the message can be lost. If the worker finishes persisting results and crashes before acknowledging, the message can be redelivered.

### 9.1. Acknowledge after results are durable

Common rules:
- Acknowledge only after business changes and processing status have committed.
- If a crash happens before commit, the message can be redelivered.
- If a crash happens after commit but before ack, redelivery must be recognized via inbox/dedup key.
- Do not mark a message successful while side effects remain unconfirmed.

### 9.2. Offsets in log-based brokers

For brokers storing messages by partition and offset, consumers must commit offsets consistent with concurrency. Committing an offset past an unfinished message can cause a restart to skip that message.

When processing concurrently:
- Track completed offsets.
- Only commit the next offset after the highest contiguous completed sequence, per broker semantics.
- Or use a consumer/partition model suitable for preserving order.
- Ensure result persistence and offset commit follow a consistent strategy.

An offset reflects read progress; it does not prove business effects committed. Pair it with transactions or inbox/outbox patterns.

### 9.3. Message visibility timeouts and leases

Some queues hide a message for a visibility timeout after a worker receives it. If the worker runs longer than the timeout, the message can be delivered to another worker while the first is still running.

Options:
- Extend visibility/lease while actively working.
- Use idempotency to prevent duplicate processing.
- Use fencing tokens or versions to stop stale workers from writing.
- Set deadlines and processing time bounds.
- Split long jobs into checkpointed steps.

### 9.4. Dead-letter queues

Messages failing repeatedly can move to a dead-letter queue (DLQ). DLQs isolate poison messages and prevent infinite retries.

When moving to a DLQ, store:
- Message ID and correlation ID.
- Attempt count.
- Final error.
- Consumer/version that processed it.
- Timestamp and quarantine reason.
- How to replay or handle manually.

Replaying from a DLQ must preserve idempotency and check whether previous effects partially occurred.

## 10. Leases, heartbeats, and fencing tokens for worker takeover

A workflow can be stranded in `RUNNING` when a worker dies or loses network connectivity. A new worker must know when it can take over.

### 10.1. Lease

A lease grants time-bounded ownership. A worker holds the lease until an expiration time. If the worker stops renewing and the lease expires, another worker can take over.

Leases require:
- workflow/job ID.
- owner ID.
- expiration time.
- heartbeat or renew interval.
- atomic lease acquisition mechanism.
- processing time limit.

A lease does not guarantee the old worker stopped. A worker might pause for a long time, lose connectivity, and then wake up after a new worker acquired the lease.

### 10.2. Fencing tokens

A fencing token is a monotonically increasing version number issued each time ownership is granted. Every write must pass the token. The database or target resource accepts only the latest token.

Example:
- Worker A receives token 41.
- A's lease expires.
- Worker B takes over and receives token 42.
- Worker A wakes up and attempts to write with token 41.
- The system rejects the stale write.

Fencing tokens prevent stale workers from overwriting states handled by newer workers. Checking the lease solely on the client side is insufficient; the storage target receiving updates must validate the token or version.

### 10.3. Heartbeats do not replace checkpoints

A heartbeat indicates the worker is alive or still holds the lease. It does not prove a business step completed. Separate:
- Liveness: worker is still running.
- Ownership: worker holds current authority to process.
- Progress: which steps the workflow completed.
- Durability: step outcomes are durably persisted.

## 11. Cancelling work and graceful shutdown

Work can be cancelled due to user request, deadline expiration, deployment, or system worker shutdown.

Distinguish:
- **Cancellation request:** request to stop.
- **Cancellation accepted:** system confirms it can stop given current state.
- **Cancellation completed:** workflow stopped and necessary effects compensated or recorded.
- **Cancellation rejected/deferred:** cannot cancel immediately because it is at an irreversible step or unknown outcome.

### 11.1. Safe stopping points

Workers should check cancellation signals at safe boundaries:
- Before starting a new step.
- After completing a step and checkpointing.
- Before an irreversible side effect.
- After resolving an external outcome.

Do not interrupt a non-atomic data update mid-way. If stopping mid-step is necessary, there must be a recovery or compensation mechanism.

### 11.2. Graceful shutdown

When receiving a shutdown signal:
1. Stop accepting new work.
2. Allow in-flight work to finish within allowed grace time or stop at a checkpoint.
3. Persist confirmed states and outcomes.
4. Renew or release leases per policy.
5. Do not acknowledge messages not yet durably processed.
6. Leave work resumable by a new worker after restart.

If work cannot finish before the shutdown deadline, let the message be redelivered or leave the workflow in a resumable state. Never mark `COMPLETED` just to exit the process cleanly.

## 12. Reconciliation for unknown external outcomes

An operation may succeed at a provider while the internal system misses the response. This is common with payments, shipments, identity providers, and webhooks.

Reconciliation workflow:
1. Keep step in `UNKNOWN` or `WAITING_EXTERNAL`.
2. Do not send a new request with a different key.
3. Query provider using idempotency key or external reference.
4. If provider confirms success, save result and resume workflow.
5. If provider confirms failure, apply failure policy or compensation.
6. If provider is still processing, wait or poll within limits.
7. If undetermined past deadline, transition to `MANUAL_REVIEW`.
8. Log every query and decision.

Never infer state solely from an HTTP timeout or network error. The authoritative source is the provider or the system owning the effect.

### 12.1. Duplicate and late callbacks/webhooks

Callbacks can:
- Arrive repeatedly.
- Arrive out of order.
- Arrive after the workflow timed out.
- Arrive after the user cancelled.
- Carry older state than current state.

Handlers must verify signatures, check event IDs, compare versions or valid transitions, and apply idempotently. Never let an old callback revert a workflow from `COMPLETED` or `CANCELLED` back to an earlier state unless the contract permits it.

### 12.2. Periodic reconciliation

Beyond immediate timeout handling, systems may run periodic reconciliation:
- Find workflows stuck in `UNKNOWN` too long.
- Compare internal transactions with the provider.
- Detect captured payments missing a corresponding order.
- Detect completed orders missing a created shipment.
- Detect stuck outbox messages.
- Find incomplete compensations.

Reconciliation results must be recorded in an audit trail and raise alerts when intervention is required.

## 13. Changing workflow versions while in-flight

Workflows can live for hours or days while new code versions are deployed. Old checkpoints might not match new logic.

Persist `workflow_version` or `schema_version`. When a new worker reads a checkpoint:
- Identify which version created the checkpoint.
- Check whether the current worker supports that version.
- Apply controlled migrations if designed.
- Preserve the meaning of already completed steps.
- Do not re-run side effects simply because step names or ordering changed.
- If safe conversion is impossible, hold the workflow and require controlled handling.

Never manually edit checkpoints or rename step IDs without understanding the impact on idempotency and compensation history.

## 14. Complete example: resuming an order after worker termination

Suppose the order workflow has these steps:
1. `ValidateOrder`.
2. `ReserveInventory`.
3. `CapturePayment`.
4. `CreateShipment`.
5. `NotifyCustomer`.
6. `CompleteOrder`.

Scenario:
- `ValidateOrder` succeeded.
- `ReserveInventory` created reservation `RES-501`.
- `CapturePayment` succeeded at provider with key `ORDER-1008-PAYMENT`.
- Worker stopped before saving the capture result to the checkpoint.
- A new worker takes over the workflow.

### 14.1. Do not blindly restart from the beginning

If the new worker runs `CapturePayment` with a new key, the customer could be charged twice. If it skips payment because the checkpoint was not marked succeeded, the order could ship without knowing payment status.

Proper handling:
1. Acquire new lease for the workflow.
2. Read checkpoint: reservation succeeded; payment has `UNKNOWN` outcome.
3. Query provider using key `ORDER-1008-PAYMENT`.
4. Provider confirms capture succeeded, returning transaction ID `PAY-9001`.
5. Save payment result and mark step `SUCCEEDED`.
6. Proceed to `CreateShipment`.
7. If shipment succeeds, save shipment ID.
8. Send notification using its own idempotency key.
9. Mark workflow `COMPLETED`.

### 14.2. If lookup confirms payment never happened

If the provider confirms no transaction was created:
- Retry capture with the same idempotency key if provider contract supports it.
- Save result and proceed once confirmed.
- If provider returns `DECLINED`, release reservation and end per failure policy.
- If provider remains `UNKNOWN`, keep `WAITING_EXTERNAL` and schedule reconciliation.

### 14.3. If CreateShipment fails after payment

If payment was captured but shipment cannot be created:
- Retry shipment if error is transient and operation is idempotent.
- If failure is final, start compensation per policy.
- Refund payment using a key tied to the original payment.
- Release inventory if reservation is still active.
- Mark `COMPENSATED` only after all required compensations are confirmed.
- If refund is unknown, keep waiting state or `MANUAL_REVIEW`.

### 14.4. Example state table

| Step | Before worker stopped | After recovery |
|---|---|---|
| ValidateOrder | SUCCEEDED | Remains SUCCEEDED |
| ReserveInventory | SUCCEEDED, RES-501 | Remains SUCCEEDED |
| CapturePayment | UNKNOWN | Reconciles to SUCCEEDED, PAY-9001 |
| CreateShipment | NOT_STARTED | Executes |
| NotifyCustomer | NOT_STARTED | Executes after prerequisites finish |
| CompleteOrder | NOT_STARTED | Marked when all required steps finish |

## 15. Designing tests for recovery and resume

Recovery tests should actively inject stops at each critical boundary. Do not just test "worker restarts"; prove the workflow resumes correctly without duplicating side effects.

### 15.1. Crash point matrix

| Crash point | Observable state | Expected on resume |
|---|---|---|
| Before side effect | Step not started | Executes step once |
| After side effect, before checkpoint | Outcome may be UNKNOWN | Reconcile or retry with same key |
| After successful checkpoint | Step SUCCEEDED | Skips completed step |
| After commit, before message ack | Business state persisted | Re-receives message without applying twice |
| During compensation | Compensation step incomplete | Continues compensating from saved state |
| After provider capture, response lost | Provider may have captured | Queries by key, no duplicate capture |
| After lease expires | Old worker may still be running | New worker uses fencing token; stale writes rejected |

### 15.2. Fault injection at boundaries

Faults can be injected:
- Before writing side effect.
- After writing side effect, before checkpoint.
- After commit, before ack.
- After sending external request, before receiving response.
- After receiving response, before saving result.
- During compensation.
- When lease expires and new worker takes over.

Fault injection needs clear hook points, enabled only in tests, without altering production semantics.

### 15.3. Key assertions

For each scenario, verify:
- Final workflow state.
- Status of each step.
- Actual side-effect counts.
- Idempotency keys and external references.
- Checkpoints durably saved.
- No required steps skipped.
- Completed steps not re-run unless replay policy dictates.
- Accurate compensation and audit trail.
- Valid lease owner and fencing token.
- Retry counts and deadlines not exceeded.

### 15.4. Testing duplicate delivery

Send the same message multiple times:
- First delivery processes and commits.
- Second delivery arrives with the same message ID.
- Consumer reads inbox/dedup record.
- No additional effects are created.
- Response or ack reflects already-processed message.

Test two workers receiving the same message concurrently, not just sequentially. Dedup checks and side-effect writes must be atomically protected.

### 15.5. Testing compensation retries

Create a scenario:
- Payment capture succeeds.
- Shipment fails.
- First refund attempt times out.
- Worker restarts.
- Reconciliation confirms refund succeeded or retries with the same key.

Expected:
- No double refund.
- Workflow marked `COMPENSATED` only when provider confirms.
- Payment and refund properly linked.
- Audit trail preserves history of both original and compensating actions.

## 16. Sample traceable test table

| Test ID | Failure point | Input/Precondition | Expected result | Invariant |
|---|---|---|---|---|
| REC-01 | Worker stops before first step | Workflow PENDING | First step runs once | No lost workflows |
| REC-02 | Crash after side effect before checkpoint | Provider processed key K | Reconcile and save old outcome | No duplicate side effects |
| REC-03 | Crash after checkpoint | Step A SUCCEEDED | Resume from step B | Step A does not re-run |
| REC-04 | Message redelivery | Same message ID twice | Second delivery deduplicated | Single business effect |
| REC-05 | Transient retry | Provider returns 503 then 200 | Succeeds within retry budget | Within deadline |
| REC-06 | Permanent failure | Payload violates rules | No automatic retry | No side effects created |
| REC-07 | Compensation timeout | Refund outcome UNKNOWN | Reconcile before retry | No duplicate refund |
| REC-08 | Lease takeover | Worker A token 10, worker B token 11 | A's write rejected | Old worker cannot overwrite |
| REC-09 | Duplicate callback | Same event ID multiple times | Applied once | Valid state transitions |
| REC-10 | Old workflow version | Checkpoint version 2 | Migrated or held in controlled wait | Step meanings unchanged |

Each test case must link to a requirement ID, workflow definition version, fixture data, and source of expected results. For discovered defects, capture checkpoints, message IDs, external references, correlation IDs, and relevant logs.

## 17. Verifying checkpoint consistency

Checkpoints can become corrupted or incompatible with current data. Tests should include:
- Checkpoint missing required fields.
- Step ID no longer exists in workflow version.
- Output reference has been deleted.
- Unsupported workflow version.
- Two competing checkpoints written concurrently.
- Stale worker writing after lease expiry.
- Step status mismatching confirmed side effects.
- Invalid retry count or timestamp.

Systems should fail safe: hold the workflow in an investigable state rather than guessing a step finished. Use schema validation for checkpoints and semantic validation to check relationships among step statuses, external references, and workflow version.

## 18. Limits and risks during recovery

- **Checkpoints too sparse:** significant work must re-run after a crash.
- **Checkpoints too frequent:** increases I/O, lock contention, and storage cost.
- **Non-atomic checkpoints:** progress may diverge from actual effects.
- **Infinite retries:** generates load, fees, and duplicate effects.
- **Not distinguishing UNKNOWN:** timeouts can cause double captures or double commands.
- **Non-idempotent compensation:** retrying refunds or releases corrupts state.
- **Stale worker continues running:** leases alone do not stop old writes; fencing or version checks are needed.
- **Incompatible workflow versions:** new workers may misinterpret old checkpoints.
- **Uncontrolled replay:** old events can regress state or duplicate effects.
- **Sensitive checkpoint data:** can leak tokens, payment details, or personal data.
- **Missing reconciliation:** unknown external states can linger indefinitely.
- **Missing manual review path:** unrecoverable failures may retry forever.

Recovery design must balance automation, durability, cost, and investigability.

## 19. Pre-handoff checklist for recoverable workflows

### State and checkpoints
- Workflow and individual steps have explicit states.
- Checkpoints are written at safe boundaries.
- Internal side effects and checkpoints commit consistently when possible.
- Input, output references, and workflow version are properly persisted.
- Sensitive data is not over-stored.

### Retries and idempotency
- Transient, permanent, and unknown errors are classified.
- Retries have attempt limits, deadlines, and budgets.
- Backoff/jitter are appropriately configured.
- Side effects have stable idempotency keys.
- Different payloads with the same key are handled per contract.
- Duplicate messages do not create a second business effect.

### Compensation and reconciliation
- Each critical side effect has a failure policy.
- Compensations are defined for compensable steps.
- Compensations have their own states and idempotency.
- `UNKNOWN` outcomes are reconciled before retrying.
- `MANUAL_REVIEW` path exists for undeterminable cases.
- Audit trail links original actions, retries, and compensations.

### Workers and messages
- Leases/heartbeats are time-bounded.
- Old workers cannot write once fenced.
- Acknowledgements happen only after durable outcomes.
- Offsets commit per broker semantics.
- DLQs capture metadata and have a replay procedure.
- Graceful shutdown stops at safe points.

### Testing
- Tests cover crashes before and after side effects.
- Tests cover crashes before and after checkpoints.
- Tests cover duplicate deliveries and concurrent retries.
- Tests cover `UNKNOWN` external outcomes.
- Tests cover compensation failures and retries.
- Tests cover lease takeovers and fencing.
- Tests cover older workflow versions.
- Assertions check both final states and effect counts.
- Test cases trace to requirements and workflow definitions.

## 20. Practical principles

Design work as a durably stateful process, not a piece of code that can only run uninterrupted in a single process. Write checkpoints after steps with confirmed outcomes; use idempotency to re-run safely; classify errors before retrying; and reconcile when it is unknown whether an external system executed the operation.

When a step cannot proceed, determine which effects occurred and which compensations are allowed. Do not treat database rollback as a way to undo all external systems. Use leases and fencing for safe worker takeover, maintain workflow versions to read old checkpoints properly, and route unresolvable cases to manual review.

A strong test strategy proactively stops workers at critical boundaries, restarts them, and verifies workflows resume accurately from saved state. Check effect counts, per-step statuses, external references, retry budgets, and compensation history. The goal is recovering work without losing progress, duplicating effects, or hiding unknown states.
