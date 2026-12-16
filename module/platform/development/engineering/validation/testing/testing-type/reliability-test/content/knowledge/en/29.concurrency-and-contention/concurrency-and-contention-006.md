# Concurrent Cancellation and Retry on the Same Business Operation

*Chapter: Concurrency and Contention*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, an important failure mode arises when a system receives a request to cancel a business operation at the same time as a retry request for that exact operation. The two requests may arrive from two HTTP requests, two browser tabs, a client and a background worker, or two instances processing the same message. Without coordination rules, the system may simultaneously mark the operation as cancelled and execute the retry's side effect; complete the operation after the caller believes it was cancelled; or produce two side effects because the first run committed while its response was lost.

For example, a user submits a request to create an order. The client waits too long and sends a retry. At the same time, the user clicks Cancel. The first request may still be running on the server; the retry may hit a different instance; the cancel command may update database state before or after the commit. If each request is treated as an independent operation, the system may create two orders, create an order while returning a cancelled status, or miss the cancellation because the worker never observed the new request.

The core insight is that **cancelling a single execution (attempt)** is different from **cancelling a business intent (logical operation)**. A retry is a new attempt of the same intent; cancellation is a request to change the state of that intent. The system must establish an explainable final state, ensure side effects conform to contract, and allow querying the outcome when the caller disconnects.

This lesson guides you through modeling the operation lifecycle, establishing ordering between cancel and retry, using idempotency keys, transactions, compare-and-swap, leases and fencing tokens, handling unknown outcomes after timeouts, coordinating with queues and external dependencies, and designing tests that reproduce race conditions and verify data invariants.

## 1. Distinguishing operation, attempt, retry, and cancel

**Logical operation** is a single business intent, such as creating an order, paying a payment intent, making a reservation, transferring money, or allocating a resource. The operation has a stable identity across resubmissions. If a client retries because it received no response, the business intent remains the same old operation.

**Attempt** is one concrete execution. An operation can have multiple attempts due to retries, worker restarts, or message redeliveries. Each attempt has its own attempt ID for observability, yet all attempts of the same intent must link back to the same operation ID and idempotency key. Never use an attempt ID as the idempotency key for side effects; if each retry gets a new key, the provider may execute the side effect again.

**Retry** is re-attempting the same logical operation when the previous attempt encountered a recoverable error or an unknown outcome. Retries must preserve a stable operation ID/idempotency key, identical business intent, semantically identical payload, authorization context, and overall deadline or retry budget. If payload values such as amount or recipient account change, that may be a new intent requiring a new key.

**Cancel** is a request to prevent the operation from continuing or stop remaining stoppable steps. Cancellation may arrive before the operation starts, while it is running, after side effects have committed, or after the operation completes. An API returning "cancel request received" does not necessarily mean the operation is terminally cancelled. Distinguish `cancel requested`, `cancellation pending`, and `cancelled`.

| Concept | Scope | Identifier | Purpose |
|---|---|---|---|
| Logical operation | One business intent | Operation ID/idempotency key | Protect a single unique outcome |
| Attempt | One execution | Attempt ID | Track retries and errors |
| Retry | Subsequent attempt of same intent | Preserves operation key | Recover from transient errors |
| Cancel request | State-change request | Cancellation ID or operation ID | Prevent subsequent steps |
| Compensation | Offsetting business action post-commit | Compensation ID | Restore an acceptable state |

## 2. Defining cancellation semantics

No single cancellation rule fits every business operation. The team must explicitly describe what can still be stopped and what has become irreversible.

### 2.1. Best-effort cancellation

For some tasks, cancellation is purely a best-effort request. The worker checks a cancellation flag at safe checkpoints and stops before the next step. If currently inside an uninterruptible segment, the operation may finish before cancellation takes effect.

Examples: stopping report generation before publishing a file; stopping a batch before writing the next batch; ceasing new requests to dependencies; stopping file processing before publishing an artifact. The API should return `cancel requested` or `cancellation pending`, rather than asserting cancellation is already finished.

### 2.2. Guaranteed pre-commit cancellation

For operations with an internal transaction boundary, it can be guaranteed that if cancel wins the state-transition right before commit, the business transaction will not commit. This requires cancel and commit to coordinate over the same serialized state, such as a row lock, version check, or transaction.

This guarantee applies only to side effects inside that transaction boundary. If the service already called a payment provider or sent an external email, rolling back the database does not undo external side effects.

### 2.3. Post-commit cancellation

Once side effects have committed, the system cannot pretend they never happened. Behavior may be returning `already completed`, creating a compensating operation such as a refund/reservation release, escalating to manual review, or rejecting cancellation per contract. Compensation is a separate operation linked to the original one; it can fail or restore only partially.

For each operation, identify the start of processing, start of side effects, internal commit point, provider confirmation point, result return point, window where compensation is still possible, and point where cancel must return `already completed`.

## 3. Operation state model

Reference state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING
    ACCEPTED --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> OUTCOME_UNKNOWN
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> OUTCOME_UNKNOWN
    OUTCOME_UNKNOWN --> SUCCEEDED
    OUTCOME_UNKNOWN --> FAILED
    OUTCOME_UNKNOWN --> CANCELLED
    FAILED --> RETRY_WAIT
    RETRY_WAIT --> RUNNING
    RETRY_WAIT --> CANCELLED
    SUCCEEDED --> COMPENSATION_PENDING
    COMPENSATION_PENDING --> COMPENSATED
    COMPENSATION_PENDING --> COMPENSATION_FAILED
~~~

Terminal state meanings:
- **SUCCEEDED:** business side effects per contract have completed.
- **FAILED:** operation ended in failure with no further automatic retries.
- **CANCELLED:** system confirms no remaining side effects are permitted to continue within the cancellation contract.
- **COMPENSATED:** compensating business operation completed per contract.
- **MANUAL_REVIEW:** authorized human intervention is needed because outcome cannot be determined automatically.

Do not treat `CANCEL_REQUESTED` as terminal. It is an intermediate state indicating the cancel request was recorded, while workers/coordinators must still stop and verify.

| Current state | Event | Condition | Next state | Action |
|---|---|---|---|---|
| ACCEPTED | Start | Not yet cancelled | RUNNING | Claim lease/attempt |
| ACCEPTED | Cancel | No worker yet | CANCELLED | Prevent dispatch |
| RUNNING | Cancel | Not past commit boundary | CANCEL_REQUESTED | Write cancel flag/version |
| RUNNING | Commit | Commit wins serialization order | SUCCEEDED | Save result |
| RUNNING | Ambiguous timeout | Unknown if dependency committed | OUTCOME_UNKNOWN | Reconcile |
| RUNNING | Transient failure | Retry budget remains, not cancelled | RETRY_WAIT | Schedule retry |
| RETRY_WAIT | Cancel | Retry not yet started | CANCELLED | Tombstone |
| RETRY_WAIT | Retry due | Operation still active | RUNNING | Create attempt |
| CANCEL_REQUESTED | Worker stopped | No unknown side effects remain | CANCELLED | Confirm cancellation |
| CANCEL_REQUESTED | Commit already won | Side effects completed | SUCCEEDED | Report completion |
| OUTCOME_UNKNOWN | Reconcile | Provider/database confirms commit | SUCCEEDED | Save result |
| OUTCOME_UNKNOWN | Reconcile | Confirmed not committed | CANCELLED or FAILED | Per policy |

Transitions must be checked atomically. Never let two workers both read `RUNNING` and independently decide different final states. Nor may a late response or stale worker overwrite a newer state.

## 4. Determining winner ordering between cancel and retry

Cancel and retry can race at multiple points:

| Time cancel arrives | Where retry is | Outcome to determine |
|---|---|---|
| Before retry is scheduled | Previous attempt failed transiently | Do not schedule a new attempt |
| After scheduling, before worker claim | Retry sits in queue | Tombstone prevents claiming |
| After worker claim, before side effect | New attempt starting | Worker checks cancel state |
| During dependency call | Call outcome unknown | Propagate cancel, then reconcile |
| After dependency commit, before response | Side effect may be done | Do not report cancelled if commit won |
| After operation success | No retry work remaining | Already completed or compensation |
| Old worker lease expired | New worker may claim | Fencing blocks old worker from committing |

### 4.1. Linearization point

A linearization point is the logical moment at which the system considers an event effective in a single global order. You may choose the transaction commit updating operation state and business effect, a successful compare-and-swap to `CANCEL_REQUESTED`, writing a command to a durable operation log, or writing a cancel tombstone with a monotonically increasing version.

If cancel and commit occur in two different databases or one side is in an external provider, a coordination protocol or `OUTCOME_UNKNOWN` state is needed. Never assume two separate systems share a single atomic transaction.

### 4.2. Serializing with row locks or optimistic versions

Pessimistic locking locks the operation row, checks state, executes the decision, and commits. Both cancel and worker commit must go through the same row/lock. This establishes clear ordering, though it requires timeouts and locks should not be held over network calls.

Optimistic concurrency updates conditioned on the current version/state. Only one party can succeed; the other re-reads the new state.

~~~sql
UPDATE operations
SET state = 'CANCEL_REQUESTED',
    version = version + 1,
    cancel_requested_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state IN ('ACCEPTED', 'RUNNING', 'RETRY_WAIT')
  AND version = :expected_version;
~~~

If affected row count equals 1, cancellation won that transition. If zero, re-read state to distinguish whether the operation already succeeded, already cancelled, moved to another version, or does not exist.

### 4.3. Do not hold locks across network calls

Do not lock the operation row, call a payment provider over the network inside a long transaction, and only then commit. That holds locks, raises contention, triggers timeouts, and still fails to make provider and database commits atomic.

Instead, persist durable intent, pass an idempotency key to the provider, record an in-progress state, execute the call outside the transaction, and update the outcome using a versioned/fenced transition. If the outcome is unclear, transition to `OUTCOME_UNKNOWN` and reconcile.

## 5. Idempotency protects the same operation across attempts

An idempotency key represents a single business intent. The server stores the key along with operation ID, request fingerprint, state, result, version, updated timestamp, retention deadline, and business reference. If the key already exists with a different payload, reject or return conflict per the API contract.

Each attempt has an attempt ID, start/end timestamps, worker/instance, retry number, error class, deadline, and dependency request reference. The operation key stays unchanged. Once the operation completes, retries sharing the same key receive the stored result without re-executing side effects.

When an attempt wants to run, it must claim the operation atomically: state permits execution, no cancellation has won, no other valid worker lease exists, retry budget is not exhausted, payload fingerprint matches, and version is incremented or a new lease epoch is granted. If claiming fails, the worker must not proceed with side effects; it must read the latest state and end the attempt appropriately.

Idempotency records must not be purged too early. Retention must outlast the retry window, queue delays/redeliveries, outage windows, provider reconciliation, and the timeframe callers may resubmit requests. High-value operations may require long-term business uniqueness or ledger entries rather than short TTLs.

## 6. Cancelling retries waiting in queues or schedulers

Calling delete-message from a cancel API may succeed before a worker claims it, fail to find a message already delivered, fail if the queue does not support deletion, delete only one duplicate copy, or fail to stop a worker that already received the message. Hence, message deletion is an optimization, never the sole correctness barrier.

Persist cancellation state in the operation record or a durable tombstone. When a worker receives a retry message, before any side effect it must verify that the operation is still active, the message version matches, no cancellation is recorded, the lease/epoch is valid, and the operation is not terminal. Stale messages arriving after cancellation must be skipped and recorded as stale deliveries.

Retry messages should carry operation ID, idempotency key/reference, retry generation or operation version, attempt number, scheduled time, deadline, and correlation ID. When cancellation increments the operation version, older messages automatically become stale.

If the scheduler and cancel API use two separate stores, the scheduler may publish a retry based on stale state after cancel has committed. Durable tombstones and pre-side-effect checks must still block old messages. Transactional outbox/transactional scheduling can give state updates and scheduling intents a single clear commit point.

## 7. Cancelling an in-flight attempt

Workers should check cancellation flags at safe checkpoints: before calling dependencies, after receiving responses, before starting transactions, before committing, before publishing events, before scheduling retries, and between batch items.

A cancellation token or signal only asks a component to stop. It does not guarantee the network request stopped at the remote server, the database transaction rolled back, the provider has not committed, the message returned to the queue, or side effects did not occur. After sending a cancel signal, verify whether the component genuinely supports cancellation, whether outcomes can become unknown, and what reconciliation is required.

Define operation deadline, attempt timeout, cancel acknowledgement timeout, cleanup deadline, and reconciliation deadline. Attempt timeouts are typically shorter than the operation deadline; retries must never reset the overall deadline infinitely. Cancellation may be acknowledged immediately while stopping and cleanup require extra time.

Never forcibly abort threads mid-critical-section. Place checkpoints before transactions, after atomic commit units, after checkpoints, after releasing locks/leases, and before irreversible side effects. Use rollback or compensation per contract rather than simply killing threads.

## 8. Handling unknown outcomes after timeouts

A timeout does not prove an operation never happened. The request may not have reached the server, the server may still be processing, the server may have committed while the response dropped, the provider may have completed before a callback arrived, or a proxy reset the connection. Therefore, timeout is not a `FAILED` state; use `OUTCOME_UNKNOWN`/pending until evidence arrives.

When a client does not know the outcome:
1. Resubmit using the same idempotency key.
2. Server reads the operation record.
3. If `SUCCEEDED`, return the stored result.
4. If `RUNNING`, return in-progress status.
5. If `CANCEL_REQUESTED`, do not spawn a new attempt.
6. If `CANCELLED`, return cancelled status.
7. If `OUTCOME_UNKNOWN`, reconcile before executing new side effects.
8. If `FAILED` transiently with remaining retry budget, schedule an attempt per policy.

Cancellation arriving while outcome is unknown is hazardous. Never mark `CANCELLED` merely because the client received no response; never retry with a new key; never delete the operation record; never issue compensation before confirming whether the original side effect exists.

Record the cancel intent, block new attempts, and query the provider/database by idempotency key or transaction reference. If committed, transition to `SUCCEEDED` and apply post-success cancel policy. If confirmed uncommitted, transition to `CANCELLED` or allow retry per contract. If still indeterminate, remain in `OUTCOME_UNKNOWN` and escalate to manual review past the deadline.

Expose a query API by operation ID containing state, version, created/updated times, attempt count, result reference, cancel requested timestamp, retry scheduled time, and outcome uncertainty. The status API must read from a source with suitable consistency; stale caches can report wrong states.

## 9. Transactions and side effects in the same database

If operation state and business effects reside in the same database, place them in a single transaction:
1. Lock or check operation version.
2. Verify state still permits commit.
3. Write the business effect.
4. Update the operation to `SUCCEEDED`.
5. Commit.

Cancel also updates operation state through the same serialization mechanism. When commit and cancel race, the database decides order via lock/transaction commit.

~~~sql
BEGIN;

SELECT state, version, cancel_requested
FROM operations
WHERE operation_id = :operation_id
FOR UPDATE;

-- Verify state is RUNNING and cancellation has not won.

INSERT INTO orders (order_id, operation_id, customer_id, amount)
VALUES (:order_id, :operation_id, :customer_id, :amount)
ON CONFLICT (operation_id) DO NOTHING;

UPDATE operations
SET state = 'SUCCEEDED',
    version = version + 1,
    result_ref = :order_id,
    completed_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state = 'RUNNING'
  AND cancel_requested = FALSE;

-- Abort the transaction if the guarded update did not affect one row.

COMMIT;
~~~

This is pseudocode; syntax and locking must be adapted to the engine. If the guarded update fails, the transaction must roll back the business insert. A unique constraint on operation ID serves as an extra safeguard.

Cancel can lock the operation row: if `ACCEPTED`/`RETRY_WAIT`, transition to `CANCELLED`; if `RUNNING`, transition to `CANCEL_REQUESTED` and increment version; if `SUCCEEDED`, return `already completed` or initiate compensation; if terminal, return the current state idempotently.

Application-level checks before inserting can race: two workers both read "does not exist" and both insert. Use database unique constraints or invariants to guard the final decision.

## 10. Side effects in external systems

An internal database transaction cannot roll back external side effects such as a payment provider, email service, inventory service, or object store. A cancel arriving during an active call may land after the provider already completed.

You need provider idempotency keys where supported, provider request/reference IDs, durable operation state, an outbox for commands/events, status lookup/reconciliation, compensation, and manual review for unresolvable outcomes.

A saga may include recording intent, reserving inventory, authorizing payment, creating shipment, and marking the order confirmed. If cancel arrives after reservation, release the reservation; after authorization, void it; after capture, refund it; after delivery, cancellation may no longer be permitted. Each step needs a forward action, idempotency key, compensating action/key, retry policy, state, timeout, and reconciliation rule.

If cancellation must reach another worker/service, write the operation state and cancel event in the same transaction via outbox. Publishers deliver events at least once; consumers deduplicate by event ID/version and check current operation state before side effects. Stale cancel events must not overwrite newer versions.

If the provider committed while the response dropped and cancel arrives before any callback, the service must query the provider using the reference/key. If the charge exists, never mark `CANCELLED`. Transition state based on evidence and start compensation if policy requires it.

## 11. Leases, fencing tokens, and stale workers

A worker may hold a lease, pause for a long time, let the lease expire, and another worker claims the operation. The old worker later resumes execution. A lease alone does not prevent a stale worker from committing.

Each claim issues a monotonically increasing epoch/token. Every write must carry the current token; storage or services receiving a write with an older token must reject it. For example, worker A receives epoch 41 then pauses; B receives epoch 42 and executes the operation; A wakes up and sends a commit with epoch 41 and gets rejected.

Fencing works only if the final write point validates the token. On cancel, increment the operation version or fencing epoch, mark old retry messages stale, ask the worker to stop, refuse new leases for terminal operations, and reconcile side effects dispatched before cancellation.

## 12. API contracts and retry policies

An API should support submitting with an idempotency key, retrying the same operation using the same key, cancelling by operation ID, querying status, and compensating after success if allowed. Never mint a new retry key for the same business intent and never delete operation records upon cancellation.

| Response concept | Meaning |
|---|---|
| Accepted / 202 | Cancel recorded; terminal state not yet confirmed |
| Cancelled | Operation stopped per cancellation contract |
| Already succeeded | Commit won before cancel |
| Already cancelled | Repeated cancel; terminal state already exists |
| Cancellation pending | Worker/dependency stopping or outcome being verified |
| Conflict | Payload/version/state disallows operation |
| Outcome unknown | Reconciliation required before concluding |

Sending cancel repeatedly for the same operation must be safe and must not trigger multiple cancellation workflows or compensations. Verify the caller has authorization to cancel the specific operation; log actor, timestamp, reason, and correlation ID in the audit trail.

Retry only transient errors. Timeouts/unknown outcomes require reconciliation before creating new side effects. For 429, honor `Retry-After`; for transient 5xx, use backoff/jitter; validation/authorization errors generally do not retry unchanged; `cancel requested` must not schedule new retries. Bound attempts, total deadline, concurrency, queue capacity, retry amplification, and reconciliation duration. Never reset the retry budget across process restarts.

Once an operation is `CANCELLED`, schedule no new attempts; stale workers stop before side effects; redeliveries are skipped per protocol after verifying the tombstone; API retries return `CANCELLED`. New intents must use new operation IDs/keys.

## 13. Race scenarios to test

Place barriers at these points: after creating operation before claim; after claim before side effect; after sending dependency request before response; after provider commit before saving result; after scheduling retry before worker pickup; after cancel commit before publishing event; after lease expiry before old worker resumes; after business commit before responding to client.

Use barriers, latches, test hooks, or controllable fake dependencies. Avoid fixed sleeps to guess where threads happen to be.

| ID | Sequence | What to verify |
|---|---|---|
| CR-01 | Cancel before worker claim; retry message already queued | Zero side effects |
| CR-02 | Worker claims; cancel before side effect | Worker stops, state `CANCELLED` |
| CR-03 | Cancel and commit race | Single transition wins per linearization rule |
| CR-04 | Commit finishes; response lost; client retries | Returns same result, no duplicates |
| CR-05 | Timeout; retry and cancel arrive simultaneously | Consistent state, no attempts created after cancel |
| CR-06 | Cancel event arrives before retry message | Stale retry message skipped |
| CR-07 | Retry message arrives before cancel event | Worker reads durable cancel state |
| CR-08 | Worker A lease expires; B claims; A wakes up | Fencing rejects A |
| CR-09 | Provider commits; cancel arrives before callback | Reconciles to success/compensation |
| CR-10 | Cancel repeated multiple times | Single cancellation intent |
| CR-11 | Crash after cancel commit before publish | Outbox replays, never revives operation |
| CR-12 | Crash after business commit before response | Retry creates no duplicates |
| CR-13 | Cancel during retry backoff | Scheduler does not run next attempt |
| CR-14 | Cancel after success | Already succeeded or compensation |
| CR-15 | Different payload reuses same key | Conflict, original operation unchanged |
| CR-16 | Late retry after retention | Policy prevents duplicates or documents boundary |
| CR-17 | Retry budget exhausted concurrently with cancel | No further attempts scheduled |
| CR-18 | Restart and queue replay | Tombstone preserved |
| CR-19 | Cancel and authorization race | Only authorized actor can mutate |
| CR-20 | High concurrency burst | Zero duplicates, valid states |

For each scenario, run multiple times with recorded seeds, vary barrier order, concurrency, and instance count, restart workers at selected points, drop responses/acks cleanly, and record operation/attempt/fault IDs. A single pass does not prove the absence of races; combine deterministic schedules, stress tests, and database invariants.

## 14. Real-world examples

### 14.1. Order creation

A client submits an order-creation operation with idempotency key `K`. The server begins processing, but the response is slow. The client retries with `K`; the user clicks Cancel; two instances receive retry and cancel nearly simultaneously.

Requirements:
- A single operation record for `K`.
- Two submit requests do not create two orders.
- Cancel is serialized against commit.
- If cancel wins before commit, no order is created.
- If order commit wins, cancel returns `already succeeded` or starts compensation.
- Retries do not create a new operation.
- Old workers cannot overwrite state after a newer version.
- Callers can query final state.

Assertions: operation count for `K` equals 1; order count per operation ID is at most 1; if state is `CANCELLED`, zero out-of-contract side effects exist; if the order committed, state cannot be `CANCELLED`; retries return the same order reference if succeeded; cancel responses distinguish pending from terminal.

### 14.2. External payment

A service sends a charge to a provider. The provider completes the charge, but the response times out. Client retry and cancel arrive almost simultaneously. Wrong behavior would be retrying with a new key to create a second charge, then marking `CANCELLED` before the callback arrives.

Expected behavior:
- Every attempt of the same payment uses a stable provider idempotency key if supported by the provider.
- Cancel intent blocks new attempts.
- The service queries the provider before concluding.
- If the charge committed, payment state reflects reality.
- Refunds are separate operations with their own keys.
- Reconciliation aligns provider transactions and the ledger.
- `OUTCOME_UNKNOWN` is retained until verified.

Assertions: at most one charge per contract; refunds are not duplicated; ledger matches provider; cancellation never masks a succeeded charge; every operation has an audit trail.

## 15. Restarts, redeliveries, and replays

Never store cancel flags only in memory. After a restart, restore operation state/version, idempotency key and payload fingerprint, cancel tombstones, retry schedules/generations, attempt inventories, lease/fencing epochs, provider references, outbox/inbox tables, and reconciliation status.

When a consumer receives a retry message:
1. Read the operation record.
2. Check terminal/cancel state.
3. Check message version.
4. Claim lease/epoch if the operation is still active.
5. Check idempotency before side effects.
6. Execute or skip.
7. Commit state and inbox record within the transaction boundary.

When replaying events after restore, preserve operation IDs/keys and cancellation tombstones; verify event versions/sequences; reconcile provider side effects; never replay stale retry events for terminal operations; reconcile business effects prior to replay. Tombstone retention must span queue retention, redelivery, and disaster recovery windows.

## 16. Observability and SLI/SLO

Structured logs should record operation ID, attempt ID, idempotency key reference/hash, cancellation request ID, before/after state, version/fencing epoch, worker/instance, retry number/scheduled time, dependency request reference, commit/result reference, error class, outcome classification, and trace ID. Never log secrets or sensitive payloads.

| Metric | Purpose |
|---|---|
| operation_cancel_requests_total | Count of cancel requests |
| operation_cancelled_total | Count of terminally cancelled operations |
| operation_cancel_pending | Count of operations waiting to stop |
| operation_cancel_latency_seconds | Duration from cancel to terminal outcome |
| operation_retry_attempts_total | Total retry attempts |
| operation_retry_after_cancel_total | Retry messages arriving after cancel |
| operation_duplicate_suppressed_total | Duplicates suppressed by deduplication |
| operation_outcome_unknown | Operations needing reconciliation |
| operation_stale_worker_rejected_total | Commits rejected by fencing/version |
| operation_compensation_total | Compensation workflows |
| operation_state_conflict_total | Transition conflicts |
| operation_retry_queue_age_seconds | Age of retry messages |
| operation_idempotency_conflict_total | Keys reused with mismatched payloads |

Avoid putting high-cardinality operation IDs/attempt IDs as metric labels; use logs/traces for detailed identifiers.

Alerts can trigger on overdue `cancel pending`, abnormal spikes in retries after cancel, `outcome unknown` past deadline, rising stale worker rejections, idempotency conflicts, duplicate effects, compensation backlogs, and cancel latency/SLO violations.

SLIs can measure the ratio of operations resolving to a definite outcome within deadline, duplicate effects on retry, terminal cancellations within budget, overdue cancel pending, unknowns requiring manual review, blocked stale retries, and queue recovery time. Define denominators clearly. Never set a target that every cancel must succeed if the contract allows commits to win before cancels. SLOs must reflect semantics: cancels accepted before the commit boundary prevent in-scope side effects; every cancel reaches a final state or clear outcome within deadline; zero duplicate effects; unknown outcomes reconcile within deadline; retry amplification stays within budget.

## 17. Test harness and fault injection

The harness should include a client issuing submit/retry/cancel with a stable operation ID, a controllable worker/scheduler, a fake dependency supporting delays and commit-then-drop-response, barriers/latches, database query fixtures, an isolated queue test namespace, trace/metric collectors, fault IDs/seeds, and verified cleanup.

Inject faults before claim, after claim before side effect, after side effect before internal commit, after commit before response, after retry schedule before publish, after publish before ack, after cancel commit before event delivery, after lease expiry before old worker resumes, during provider callbacks/reconciliation, and during restarts/replays.

~~~text
given operation K is RUNNING at version 7
pause worker A immediately before the business commit
start a retry request using the same idempotency key K
start a cancel request for operation K
release the cancel transition
resume worker A
assert that worker A cannot commit using stale version 7
query the operation record
assert that the final state matches the defined winner
assert that business effects satisfy the uniqueness invariant
~~~

Barrier ordering must be deterministic. Run permutations to test both cancel-wins and commit-wins outcomes. Run at least two workers/instances to exercise shared state, lease expiry, fencing, queue redelivery, stale caches, event ordering, and concurrent API requests. Single-threaded tests in a single process can miss cross-instance races.

## 18. Cancel/retry test specification template

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  operation_type: "<business-operation>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

operation:
  operation_id: "<stable-operation-id>"
  idempotency_key_ref: "<safe-key-reference>"
  request_fingerprint: "<canonical-payload-hash>"
  initial_state: "ACCEPTED"
  expected_terminal_states: ["CANCELLED", "SUCCEEDED"]
  state_version_before: "<version>"

attempts:
  - attempt_id: "<attempt-1>"
    retry_number: 0
    worker: "<instance-reference>"
    started_at_utc: "<timestamp>"
    outcome: "<success-failure-timeout-unknown>"
  - attempt_id: "<attempt-2>"
    retry_number: 1
    worker: "<instance-reference>"
    started_at_utc: "<timestamp>"
    outcome: "<observed-outcome>"

cancellation:
  cancellation_id: "<unique-cancel-id>"
  requested_at_utc: "<timestamp>"
  actor_reference: "<authorized-principal>"
  expected_semantics: "<best-effort-before-commit-or-compensation>"
  acknowledged_at_utc: "<timestamp>"
  terminal_at_utc: "<timestamp-or-unknown>"

concurrency:
  barrier_points: ["<before-claim>", "<before-commit>"]
  event_order: ["<cancel>", "<retry>", "<resume-worker>"]
  worker_count: "<count>"
  lease_epoch: "<version>"
  fencing_enabled: true

fault:
  type: "<delay-drop-response-crash-redelivery>"
  target: "<component-reference>"
  trigger: "<deterministic-trigger>"
  duration: "<bounded-duration>"
  fault_id: "<unique-fault-id>"

expected:
  max_business_effects_per_operation: 1
  retry_after_terminal_cancel: 0
  stale_worker_commits: 0
  unknown_outcome_deadline: "<duration>"
  duplicate_effects: 0
  state_transition_invariant: "<defined-rule>"

evidence:
  operation_history: "<artifact-reference>"
  attempt_traces: "<artifact-reference>"
  cancellation_audit: "<artifact-reference>"
  retry_queue_events: "<artifact-reference>"
  transaction_inventory: "<artifact-reference>"
  business_reconciliation: "<artifact-reference>"
  metrics: "<dashboard-or-query-reference>"

assessment:
  result: "pass | fail | inconclusive"
  final_state: "<observed-state>"
  business_effect_count: "<observed-count>"
  cancel_latency: "<duration-or-unavailable>"
  rto_observed: "<duration-or-not-applicable>"
  limitations: ["<evidence-gap>"]
~~~

Unverified fields must record `unknown`/`unavailable` along with the reason. Never mark `pass` merely because the cancel API returned 202 or retry returned 200.

## 19. Common mistakes

- **Treating cancel as rollback:** committed side effects may be irreversible. Define compensation or `already completed`.
- **Treating timeout as failure:** the server/provider may have committed. Look up the operation before retrying.
- **Generating a new idempotency key on every retry:** the same intent can create multiple side effects. Keep the key stable.
- **Using attempt ID as operation ID:** each retry becomes a new operation. Keep the two IDs separate.
- **Only deleting retry messages from the queue:** a worker may already have received the message. Use durable cancel state.
- **Storing cancel flags only in memory:** restarts lose the cancellation request. Persist operation state/tombstones.
- **Allowing old workers to write state after cancel:** late callbacks regress state. Enforce versions and fencing.
- **Holding database locks over network calls:** increases contention and does not create distributed transactions. Use durable intents and reconciliation.
- **Marking `CANCELLED` before knowing provider outcome:** can mask a completed payment. Use `OUTCOME_UNKNOWN`.
- **Retrying after terminal cancel:** stale messages can resurrect operations. Check state/version before side effects.
- **Killing threads mid-critical-section:** leaves half-finished transactions or data. Use cooperative checkpoints.
- **Not retaining idempotency records long enough:** late retries can spawn new operations. Retention must span retry and recovery windows.
- **Omitting database constraints:** two workers can pass application checks concurrently. Add unique constraints.
- **Non-idempotent compensation:** retrying a refund/release duplicates side effects. Use dedicated compensation keys.
- **Testing only one instance:** misses leases and stale workers. Test across multiple workers/instances.
- **Relying on sleep to create races:** CI timing shifts cause flakiness. Use barriers/latches.
- **Judging by HTTP status alone:** status does not prove business state. Reconcile transactions and business effects.
- **Purging tombstones too early:** delayed retries or replays can rerun operations. Align retention with queue/recovery windows.
- **Failing to distinguish cancel accepted from cancelled:** callers think the operation stopped while workers keep running. Return clear states.

## 20. Checklist for validating safe concurrent cancel and retry

- [ ] Logical operation and attempt have distinct identifiers.
- [ ] Retries preserve the same idempotency key and payload fingerprint.
- [ ] Cancellation semantics are defined per business operation.
- [ ] Linearization point between cancel and commit is defined.
- [ ] State machine has valid transitions and clear terminal states.
- [ ] `CANCEL_REQUESTED` is never treated as `CANCELLED`.
- [ ] State transitions use transactions, locks, or compare-and-swap.
- [ ] Operation state and business effects have appropriate atomicity.
- [ ] Database unique constraints prevent duplicate effects.
- [ ] Retry messages carry operation version/generation.
- [ ] Durable cancellation tombstones are checked before side effects.
- [ ] Worker leases carry fencing tokens checked at the write point.
- [ ] Timeouts/unknown outcomes are reconciled before retrying or terminal cancelling.
- [ ] External providers use idempotency/status lookup where supported.
- [ ] Compensation is a separate, idempotent operation.
- [ ] Repeated cancellations do not spawn multiple workflows.
- [ ] Retry budgets and overall deadlines persist across restarts.
- [ ] Operation status API reads from a source with suitable consistency.
- [ ] Authorization and audit logging for cancellation are verified.
- [ ] Tests cover race points and multiple instances.
- [ ] Tests use barriers/latches rather than random timing wherever possible.
- [ ] Business invariants are checked after every run.
- [ ] Metrics/alerts detect `cancel pending`, `unknown outcome`, and stale retries.
- [ ] Tombstone/idempotency retention spans retry, queue, and recovery windows.

## 21. Conclusion criteria

A test succeeds when:
1. Cancel and retry for the same intent always reference a single logical operation.
2. The system enforces explicit serialization rules between cancel and commit.
3. No more than one out-of-contract business effect occurs per operation.
4. If cancel wins before the commit boundary, cancellable side effects are not executed.
5. If commit wins before cancel, the system returns completion or starts compensation per policy.
6. Late retry messages or stale workers cannot resurrect terminal operations.
7. Timeouts and lost responses are never mistaken for rollbacks.
8. Unknown outcomes are reconciled or held transparently.
9. Restarts, redeliveries, and replays preserve cancel state, idempotency, and fencing.
10. APIs distinguish cancel accepted, cancellation pending, cancelled, and already succeeded.
11. SLIs for cancel latency, outcome resolution, and retry correctness meet targets.
12. Evidence suffices to reconstruct event ordering and verify final data.

Classification:
- **PASS:** state transitions honor contract; cancel/retry races are serialized; zero duplicate or missing business effects; outcomes resolve within deadline.
- **FAIL:** retries execute after terminal cancel, cancel hides committed side effects, stale workers write data, duplicate effects occur, or operation state contradicts stored data.
- **INCONCLUSIVE:** commit boundary cannot be determined, transaction/provider evidence is missing, faults were not injected at target points, or telemetry is insufficient to reconstruct event order.

Concurrent cancellation and retry is a coordination problem across multiple attempts, workers, and dependencies for a single business intent. When an operation has a stable identity, state transitions are serialized, cancellations are durably persisted, retries reuse the same idempotency key, and unknown outcomes are reconciled, the system can handle contention without producing two contradictory business outcomes.
