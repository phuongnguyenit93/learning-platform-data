# Job Retry Safety

## 1. Safe Retries Mean Preserving Business Meaning Across Re-executions

A background job is work processed outside the direct request flow: refunds, point credits, post-payment entitlement grants, inventory releases, or notification delivery. A job can be re-executed due to network errors, process crashes, lost queue acknowledgements, expired leases, or manual operator reruns.

**Job retry safety** is the ability to reprocess a job while preserving all defined business rules. For example, a request to refund 100,000 VND must not turn into two 100,000 VND refunds just because a worker received the job twice.

The goal is not to make every line of code execute literally once. The goal is to control committed effects, handle uncertain outcomes, and prevent retries from becoming a way to bypass permissions, exceed limits, or skip approval steps.

A safe retry must answer:

- Is this the same accepted business operation or a new operation?
- Did the previous attempt do nothing, commit, or leave an uncertain outcome?
- Which conditions must be re-checked before creating an effect?
- Which mechanism prevents two workers from both creating the effect?
- When must retries stop and transition to reconciliation or manual handling?
- Who is authorized to request a rerun, and how far does that authority extend?

## 2. Why Can a Job Run Multiple Times?

### 2.1. The Gap Between Commit and Acknowledgement

Consider a job crediting a refund to an internal wallet:

~~~text
1. Worker receives message.
2. Worker credits wallet in database.
3. Database commits.
4. Worker sends ACK to broker.
~~~

If the worker dies after step 3 but before step 4, the broker may redeliver the message. The new worker cannot conclude "the job has not run" merely because the message is still in the queue.

Reversing the order is also unsafe:

~~~text
1. Worker receives message.
2. Worker sends ACK.
3. Worker dies before crediting wallet.
~~~

In that case, the work can disappear from the queue without completing the business action. The standard order is to ACK only after the processing outcome is durably persisted as designed. Even so, idempotency remains necessary because the gap between commit and ACK does not vanish.

### 2.2. Timeout Does Not Mean Unexecuted

A worker calling a payment service and encountering a timeout may be in one of these situations:

| Actual Situation | What the Worker Knows |
| --- | --- |
| Request never reached the payment service | Did not receive a result in time |
| Service received request but has not finished processing | Did not receive a result in time |
| Service already refunded, response was lost | Did not receive a result in time |

The same timeout error does not reveal whether the remote effect occurred. Creating a new refund request after every timeout can cause multiple refunds.

### 2.3. Multiple Causes of Re-execution

- The broker redelivers a message when no ACK is received or the visibility timeout expires.
- The scheduler re-dispatches a job after a process stops.
- Two workers pick up the same job due to a race condition.
- A user clicks a button again or an ingestion API receives a retry request.
- An operator replays a job from a dead-letter queue.
- Recovery scans after an incident pick up operations without a terminal state.
- A slow worker continues running after another worker has taken over.

Never rely on probability such as "this scenario rarely happens." For tasks involving money, permissions, or inventory, invariants must hold even when these scenarios occur.

## 3. Distinguishing Operation, Job, Attempt, and Message

| Concept | Meaning | Illustrative Identifier |
| --- | --- | --- |
| Business operation | Accepted business intent, such as executing an approved refund request | `refund-request-781` |
| Job | Technical work unit to execute an operation or one step of an operation | `job-491` |
| Attempt | One worker attempt to process a job | `attempt-3` |
| Message | One emission or delivery of data via a queue | `message-206` |
| External request key | Stable key used to prevent duplicate effects in an external system if supported | `refund-request-781:provider-refund` |

One operation may consist of multiple jobs, each job may have multiple attempts, and each message may be redelivered. Never use a new message ID or an attempt ID as the idempotency key for a business effect.

Example:

~~~text
operation_id = refund-request-781
step         = credit-internal-wallet
job_id       = job-491
attempt_id   = attempt-1, attempt-2, attempt-3
effect_key   = refund-request-781:credit-internal-wallet
~~~

The effect key stays constant when retrying the same business step. If the operation includes an additional notification step, that step needs its own key; do not use a single generic "processed" status that loses track of unfinished steps.

### 3.1. Idempotency Does Not Replace Business Invariants

Suppose someone submits the same refund request with ten different keys. Key-based deduplication may treat those as ten separate operations.

Therefore, you simultaneously need:

1. **Idempotency:** the same operation does not produce the same effect multiple times.
2. **Invariants:** total refunded amount does not exceed remaining refundable amount, does not refund to another wallet, and does not execute without approval or in an invalid state.
3. **Input controls:** the API or operation-creation workflow prevents clients from using new keys to bypass rules for a single order.

A `processed_messages` table only helps with duplicates sharing the same message ID. It does not automatically recognize two distinct messages requesting the same effect.

## 4. Establish Invariants Before Choosing a Retry Library

For an internal-wallet refund job, you can establish these invariants:

| Invariant | Illustrative Protection |
| --- | --- |
| An approved refund request is credited at most once | Unique constraint by tenant and refund request |
| Never refund more than the order's permitted amount | Lock or conditional update on the refunded-amount and reserved-amount ledger |
| Never change the recipient during retries | Store recipient in verified operation data, not taken from new payloads |
| Funds and effect history coexist | Write ledger, balance, operation state, and audit/outbox in the same transaction |
| Two workers cannot both pass the amount check | Check and mutate under an appropriate concurrency control mechanism |
| Retries never expand authority | Worker may only execute accepted operations and permitted steps |
| Unknown outcomes are never converted to "unexecuted" | Maintain a reconciliation state; do not arbitrarily create new commands |
| Manual replays never erase old trails | Retain operation ID, attempts, and replay requester |

If the system already reserved part of the refund limit during approval, the execution step must transition the reserved amount to refunded according to that model. Never re-add or re-subtract limits under a different formula during retries.

Money should be represented using exact numeric types and the smallest unit suitable for the currency. Using binary floating-point numbers for balances or computing fingerprints from unstable numeric representations can cause bugs independent of retries.

## 5. State Machines Must Express the True Degree of Certainty

A model for a job with external effects:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Valid claim
    RETRY_WAIT --> RUNNING: Due and reclaimed
    RUNNING --> SUCCEEDED: Durable success result
    RUNNING --> RETRY_WAIT: Safely retryable error
    RUNNING --> FAILED_FINAL: Error unresolvable by retry
    RUNNING --> RECONCILING: External effect uncertain
    RECONCILING --> SUCCEEDED: Reconciliation confirms success
    RECONCILING --> RETRY_WAIT: Confirmed no effect created and retry permitted
    RECONCILING --> FAILED_FINAL: Terminal conclusion per policy
    PENDING --> CANCELLED: Cancelled before effect
    RETRY_WAIT --> CANCELLED: Cancelled before next execution
~~~

Key points:

- `RUNNING` indicates it was claimed, not that the effect has completed.
- `SUCCEEDED` must rest on a durable result, not merely a handler returning prior to commit.
- `RECONCILING` is used when determining what happened; never revert straight to `PENDING` as if no effect occurred.
- `FAILED_FINAL` does not mean no effect ever occurred. Distinguish job state from individual business step outcomes.
- `CANCELLED` may only be recorded when defined cancellation semantics are met. A cancellation request does not reverse already-transferred funds.
- An expired lease indicates technical ownership needs review, not that the external transaction failed.

For multi-step operations, store per-step outcomes or business checkpoints. Never use a single `done` flag for reserving, transferring funds, recording entries, and sending notifications.

## 6. Transaction Design for Internal Effects

### 6.1. Write Effects and Deduplication Trails Together

For effects inside a single database, a key design pattern is:

~~~text
BEGIN
  Read/lock the server-accepted operation.
  If already executed with same content: return old result.
  If not yet executed:
    Verify current state, execution authority, and invariants.
    Write ledger or business mutations.
    Update summary records if any.
    Record execution result under unique operation ID.
    Write audit/outbox.
COMMIT
Only then ACK the message.
~~~

If the transaction rolls back, both the effect and the completion trail roll back. If the commit succeeds but the worker misses the commit confirmation, subsequent processing looks up the same operation ID to determine the outcome.

Do not implement this pattern:

~~~text
if not processed(operationId):
    creditWallet(amount)
    markProcessed(operationId)
~~~

If the three operations are not protected by a transaction and concurrency control, two workers can both see "not processed" and both credit the wallet. A unique constraint placed after a non-atomic effect cannot undo an external service call either.

### 6.2. Data Constraints Are the Final Line of Defense

Example execution-result table:

~~~sql
CREATE TABLE refund_execution (
    tenant_id VARCHAR(80) NOT NULL,
    refund_request_id VARCHAR(80) NOT NULL,
    request_fingerprint VARCHAR(64) NOT NULL,
    wallet_id VARCHAR(80) NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency VARCHAR(3) NOT NULL,
    ledger_entry_id VARCHAR(80) NOT NULL,
    PRIMARY KEY (tenant_id, refund_request_id)
);
~~~

The primary key asserts that a refund request within a tenant has only one recorded execution result. The ledger and related tables also need constraints matching the system's model.

Unique constraints must be used inside the same transaction containing the effect. Do not interpret every unique constraint error as success: identify the exact violated constraint, roll back in-progress work if needed, read the committed result, and compare contents. If a competing worker has not yet committed or rolled back, handle according to actual database state.

Do not read only from a potentially lagging replica and conclude an operation has not executed. Effect-creation decisions must rely on data sources and consistency guarantees strong enough to enforce the constraints.

### 6.3. Fingerprints Must Bind the Right Content

One operation ID must map to only one business meaning. A fingerprint can be computed from a canonical representation of:

~~~text
schema_version
tenant_id
refund_request_id
order_id
wallet_id
amount_minor
currency
operation_type
~~~

If the same operation ID appears with a different amount, recipient wallet, or business type, reject as a conflict—never return the old result for the new command.

Do not include attempt ID, retry timestamp, or trace ID in the business fingerprint, since they validly change between attempts. Also do not hash arbitrary JSON ignoring field order, numeric formatting, or default values.

Fingerprints detect content mismatches; they do not prove the sender is authorized. You must verify command origin and read trusted operation data on the server.

### 6.4. Java Pseudocode: Internal Wallet Refund

The following example assumes the refund request was created and approved properly. The message carries only IDs so the worker reloads the data; amounts and recipient wallets are never trusted directly from the message. Repositories, ledger, balances, execution results, and outbox share the same transaction.

~~~java
ExecutionResult executeRefund(
        TrustedWorkerContext worker,
        RefundJobMessage message) {

    validateMessageShape(message);

    // transaction() returns success only after commit completes.
    return database.transaction(tx -> {
        RefundRequest request = refundRequests.lockById(
                tx, message.tenantId(), message.refundRequestId());

        // Verify worker, tenant, and message binding to durable operation.
        commandPolicy.requireTrustedReference(worker, message, request);

        String fingerprint = fingerprintOfCanonicalRequest(request);

        RefundExecution completed = executions.find(
                tx, request.tenantId(), request.id());

        if (completed != null) {
            completed.requireSameFingerprint(fingerprint);
            return completed.storedResult();
        }

        // Check conditions for creating a new effect only after ruling out already completed.
        executionPolicy.requireExecutableNow(worker, request);
        request.requireApprovedAndNotCancelled();

        OrderRefundTotals totals = refundTotals.lockForUpdate(
                tx, request.tenantId(), request.orderId());

        Wallet wallet = wallets.lockForUpdate(
                tx, request.tenantId(), request.walletId());

        executionPolicy.requireCorrectRecipientAndCurrency(request, wallet);
        totals.requireRefundFitsRemainingAmount(request.amountMinor());

        LedgerEntry entry = ledger.appendRefundCredit(
                tx, request, fingerprint);

        wallet.creditExact(request.amountMinor());
        totals.recordExecutedRefund(request.amountMinor());
        request.markExecuted(entry.id());

        wallets.save(tx, wallet);
        refundTotals.save(tx, totals);
        refundRequests.save(tx, request);

        ExecutionResult result = ExecutionResult.from(request, entry);

        executions.insert(tx, request, fingerprint, result);
        auditOutbox.append(tx, RefundExecuted.from(request, entry));

        return result;
    });
}
~~~

The pseudocode focuses on atomic effect creation. Implementation also requires:

- Consistent lock ordering across flows and handling for deadlocks or concurrency conflicts.
- Validation of money types, overflow, currency, and business limits.
- Unique constraints on operations and related ledger entries.
- Reservation semantics if approval simultaneously holds limit capacity.
- Execution policies for cancelled, expired, or permission-revoked operations.
- Job claim and state update mechanisms preventing old attempts from overwriting newer attempts.

In this example, already-completed requests are recognized before re-checking `APPROVED` status. Requiring every retry to still see `APPROVED` would cause an already-`EXECUTED` operation to error out even when handling a legitimate duplicate delivery.

That does not mean skipping access control when returning result data to users. Internal workers and user-facing APIs have different permission boundaries; result-reading APIs must still verify current permissions.

### 6.5. Transactional Outbox for Next Steps

Suppose an event must be published to send a notification after crediting the wallet. If you commit funds and then publish the message, the worker can die between steps and drop the notification. If you publish before commit, the notification service might report "refunded" while the transaction rolls back.

Writing the outbox in the same transaction closes the gap between internal mutations and the intent to emit an event. A relay dispatches committed rows and may resend when acknowledgement is lost.

Consumers still need to handle duplicates. A single outbox row does not guarantee a message arrives only once, nor does it automatically make consumer effects idempotent.

## 7. External Effects Need a Dedicated Strategy

### 7.1. Never Hold Transactions Open Hoping to Cover HTTP

An internal database transaction cannot roll back a refund that already succeeded at a payment service. Holding database locks while waiting on HTTP also prolongs lock duration and can cause system bottlenecks.

A better flow:

1. Durably persist the operation and the intent to dispatch externally.
2. Use a stable operation/step key when calling the external system.
3. Record the external transaction reference and verified outcome.
4. When the outcome is uncertain, reconcile using the same key or reference rather than creating a new operation.
5. Execute dependent steps only after obtaining the level of confirmation required by the business.

If the external system supports idempotency, understand its key scope, key retention period, payload-matching rules, and status-query APIs. Never assume a key stays valid forever.

### 7.2. Illustrative Flow for Lost Responses

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant DB as Internal Database
    participant P as Payment Service

    W->>DB: Read operation and durable key
    W->>P: Refund with operation key
    P->>P: Execute or find result for same key
    P--xW: Response lost
    W->>DB: Record state requiring reconciliation
    W->>P: Query status by key/reference
    P-->>W: Sufficiently reliable result
    W->>DB: Record result and next step
~~~

If the worker dies before recording the reconciliation-needed state, recovery must be able to identify the in-flight operation from data saved before the external call. Never keep the key only in memory of a dead attempt.

If the external system lacks reliable idempotency or status lookup, safety cannot be guaranteed solely via client-side retry loops. You need alternative reconciliation mechanisms, limits on automatic retries, or manual intervention based on business risk.

### 7.3. One Job with Multiple Effects

A job performing sequentially:

~~~text
Refund money -> restore points -> send email
~~~

If the email fails, do not re-run the entire code block and refund money a second time. Each step needs its own status, effect key, and step-transition conditions.

Compensating steps in a saga also need operation IDs and retry safety. Compensation is a new business action with its own rules; it is not an absolute rollback erasing all external effects.

For emails or SMS, different delivery guarantees than money may be acceptable, but they must be explicitly defined. Recording "sent" before calling the provider can lose notifications; recording after the call can create duplicates on lost responses. Choose deduplication, lookup, or duplicate tolerance based on provider capabilities and product requirements.

## 8. Claims, Leases, and Fencing Do Not Replace Idempotency

### 8.1. Claiming Must Be Atomic

A "read unstarted job then mark running" pattern allows two workers to claim the same job. Claim using an atomic mechanism, such as conditional updates or appropriate database locks.

A claim may record:

~~~text
job_id
lease_owner
lease_expires_at
claim_version
attempt_id
~~~

Only the attempt holding the valid claim may renew the lease or update corresponding orchestration state. When updating, filter by conditions like `job_id + claim_version + lease_owner`, not merely `job_id`.

### 8.2. Lease Expiration Does Not Stop an Old Worker

Example:

~~~text
T0: Worker A acquires claim version 10.
T1: A pauses for a long time or loses connectivity.
T2: Lease expires; B acquires claim version 11.
T3: A resumes running.
~~~

If relying solely on leases, A and B can both produce effects. Heartbeats help detect issues and reduce overlap probability, but they are not proof that the old worker stopped.

For database effects, combine live ownership verification in the appropriate transaction with operation-level deduplication constraints. For external systems, use stable effect keys or mechanisms enforced by the receiver.

### 8.3. Fencing Must Be Checked Where Effects Are Created

A fencing token is a monotonically increasing version number used to detect stale holders of authority. It works only when the target receiving the operation validates the token within the right resource scope and rejects stale tokens by design.

Merely logging the token or placing it in a message does not create fencing. A per-job incrementing token also does not automatically order two different jobs writing to the same resource.

Define how new tokens are registered or recorded, when they take effect, and how they bind to the target resource. Never assume that issuing a new token in the scheduler automatically teaches an external system to block the old token.

Fencing protects against stale workers; idempotency protects against duplicate execution of an effect. A system may need both.

### 8.4. Stale Attempts Must Not Overwrite Newer Results

After B has already succeeded, A must not set the job back to `RETRY_WAIT` just because it timed out on an old call. Status updates must check claim version and allowed state transitions.

If a claim update is rejected, the stale attempt stops further orchestration. However, you must still determine what effect it may have dispatched; losing permission to update job status does not make an external effect disappear.

## 9. Retry Policy: Classify First, Schedule Second

### 9.1. Three Independent Questions

Before retrying, distinguish:

1. **Can the error resolve over time?**
2. **Is retrying safe with respect to effects?**
3. **Is the operation still permitted to execute at this time?**

A network error may be transient while the refund effect is uncertain. Conversely, a transaction confirmed rolled back by the database can be retried in full if the operation remains valid.

| Result Category | Handling Direction |
| --- | --- |
| Malformed data or unsupported schema | Stop or quarantine message; do not retry indefinitely |
| Missing approval, wrong tenant, wrong recipient | Reject; change only via authorized business workflow |
| Execution expired or state no longer permitted | Terminate/cancel per policy; do not bypass conditions |
| Deadlock or conflict confirmed rolled back | May retry entire transaction within limits |
| Dependent service temporarily unavailable | Backoff if operation remains safe to retry |
| Timeout during external effect creation | Reconcile or retry with the same key per receiver guarantees |
| Repeated programming bug on same data | Quarantine and fix root cause; aggressive retries only add load |
| Existing result for same operation and matching content | Return existing result; do not create a new effect |

Do not mechanically map every HTTP 5xx to "definitely not executed." A server can create the effect and fail while serializing the response. Likewise, HTTP codes do not replace the business contract for terminal states.

### 9.2. Backoff with Jitter

An illustrative policy:

~~~text
cap(n) = min(max_delay, base_delay * 2^(n - 1))
delay(n) = random_uniform(0, cap(n))
~~~

Where `n = 1` is the first retry after the initial attempt. Examples like `base_delay = 1 second` and `max_delay = 60 seconds` are purely illustrative; real values must suit processing times and service limits.

Jitter spreads out worker retry times. Backoff reduces pressure on dependent services; neither fixes duplicate-credit bugs.

If the receiver requires a valid minimum wait time, the retry schedule must honor that bound. Also bound calculations to prevent integer overflow when attempt counts grow large.

### 9.3. Multi-Dimensional Limits

Define explicitly:

- Maximum attempts, whether inclusive or exclusive of the initial try.
- Total duration or deadline of the operation.
- Maximum duration per individual call.
- Concurrency limits per dependent service, tenant, or business type.
- Retry budget so an outage does not consume all resources.
- How to handle operations that exhaust their budget while external outcomes remain unknown.

A three-layer chain each retrying three times can amplify calls to deep layers. Coordinate across layers rather than enabling independent retries in the HTTP client, service, and worker without accounting for the multiplier.

Never keep a thread sleeping long durations to wait for retries when the platform offers durable scheduling. Store `next_attempt_at` or use proper delay queues so restarts resume cleanly.

### 9.4. Poison Messages and Dead-Letter Queues

A poison message repeatedly fails—for instance due to invalid schemas or unprocessable data. Routing to a dead-letter queue protects the main processing flow, but does not fix the root cause or prove the business created no effect.

Quarantine records should contain operation ID, categorized error, attempt count, and known effect status. Avoid dumping raw payloads containing secrets or sensitive data solely for debugging convenience.

If the retry budget runs out while a payment outcome is unknown, keep the business state requiring reconciliation. Never convert it to "definitely failed" merely because the message landed in the DLQ.

## 10. Preserving Authority Boundaries During Retries and Replays

### 10.1. Workers Do Not Become All-Powerful Users

Workers often hold broad technical permissions to access data. Those permissions must not be used to bypass approvals, object-level permissions, or invariants that the initial API had to obey.

A safe message usually only references a durable operation accepted by the server. The worker reloads tenant, recipient, amount, policy version, and state from trusted sources while verifying the message matches the right type and operation.

If payloads allow specifying class names, expressions, arbitrary URLs, or dynamic statements, retries can repeat a dangerous sender-controlled action. Support only permitted job types and data fields; never turn a queue into an arbitrary execution engine.

### 10.2. Acceptance-Time Authority vs. Execution-Time Authority

Distinguish two models:

| Model | Example | What Must Be Specified |
| --- | --- | --- |
| Continue a durably accepted commitment | Approved refund with reserved limit | Who can cancel, commitment expiration, which states still permit execution |
| New action requiring current permissions | Sensitive data export using current access rights | Permissions and scope must be re-checked at execution time |

Do not assume "when the creator loses permissions, all old work cancels," nor assume "once queued, it is always allowed." Each operation type's policy must answer this.

If an operation was initiated during an impersonation session, retain the real actor, effective subject, and worker identity. Retries must not erase the original actor trail or expand the granted scope.

### 10.3. Manual Replays Are Controlled Actions

A replay tool should:

- Require permissions by job type, tenant, and business sensitivity.
- Preserve the same operation ID and effect key when continuing the same effect.
- Display known state, failure reason, and reconciliation results before re-running.
- Record the replay requester, reason, timestamp, and new attempt.
- Disallow changing amounts or recipients by editing payloads under the name "retry."

If business content needs modification, that is an operation amendment or a new operation through an authorized workflow, not an as-is retry. Never provide a "delete idempotency record" button to force jobs to re-run as a routine workaround.

Replay permissions must be enforced on the server. Hiding a UI button does not prevent users from calling the endpoint directly or replaying old requests.

## 11. Data Changing While Waiting for Retries

A job may wait for minutes or longer. Meanwhile, the order is cancelled, the recipient account is locked, or execution policies change.

Separate two groups of data:

- **Committed content:** operation ID, approved amount, currency, recipient, and approval basis. Retries never pull new payloads to alter these values.
- **Conditions that must still hold at effect time:** operation state, execution authority under policy, remaining limits, account status, and state-transition rules.

For example, an order-processing job must never recalculate prices from a price parameter altered by a client in a retry message. Yet it may still have to reject execution if the order was cancelled before the effect was created.

If version constraints exist, define which versions belong to committed content and which merely reflect concurrent edits. Do not put every current version into the idempotency key and turn a retry into a brand-new operation.

### 11.1. Race Between Cancellation and Execution

If a cancel request and a job act concurrently on an operation, use locking or conditional updates to establish ordering:

~~~text
If cancellation takes effect before execution:
  Worker must not create a new effect.

If execution committed before cancellation:
  Cancellation must not be recorded as if the effect never occurred.
  If reversal is allowed, create a separate compensation flow or operation.
~~~

With external systems, there may still be a window of uncertain outcome. Recording "cancellation requested" differs from "definitely cancelled"; reconcile according to the receiver's capabilities.

## 12. Auditing, Monitoring, and Deduplication Record Lifecycle

### 12.1. Track Attempts Without Duplicating Business Success

Each attempt should be traceable via:

~~~text
operation_id, job_id, step
attempt_id, claim_version, worker_id
actor_id or initiating_actor_id if applicable
tenant_id
started_at, finished_at
outcome, error_category, reason_code
next_attempt_at
external_reference if any
~~~

An `attempt.failed` event does not mean the operation definitely failed. A `refund.executed` event must tie to a committed effect or sufficiently reliable business confirmation.

A refund operation may have three network-failed attempts, one actual refund effect, and two deliveries of the same event. Financial reporting must rely on ledgers and operations, not on counting log lines containing the word "success."

Never write credentials, provider tokens, card data, or full requests into audits. Store only what is needed for linkage and investigation.

### 12.2. Metrics That Help Detect Risk

| Metric | Question to Answer |
| --- | --- |
| Attempts per operation | Are there repeated failures or abnormal retry loops? |
| Job age and wait time | Are operations stuck or exceeding deadlines? |
| Operations awaiting reconciliation | Are many external outcomes remaining uncertain? |
| Expired leases and claim contention | Are workers slow or lease settings misconfigured? |
| Fingerprint conflicts | Are clients, replay tools, or producers altering content under the same key? |
| Messages sent to DLQ | Are there poison messages or unhandled system bugs? |
| Outbox lag and consumer errors | Are downstream steps missing events? |
| Business effects per operation | Is the single-effect constraint ever being violated? |

An idempotency hit usually indicates deduplication is working, not by itself proof of an attack. Evaluate it in context of frequency, actor, tenant, and business type.

### 12.3. Do Not Expire Deduplication Trails Too Early

If API keys are purged after one day yet brokers or admin tools can replay old data for a week, repeated requests can slip past expired deduplication records.

Protection windows must consider all replay vectors: brokers, DLQs, backups, operational tools, and external system key lifetimes. Short-lived idempotency caches may serve APIs, but financial effects usually require business constraints more durable than caches.

When archiving ledgers or old results to cold storage, preserve the ability to determine executed operations through an appropriate mechanism, such as retaining enforced deduplication indexes or trails across replay windows. Do not simply move data out of the check path and treat the operation as non-existent.

Periodically reconcile operations against ledgers, external references, and completion events. Never manually patch balances based on incomplete logs; verify authoritative business sources and the cause of discrepancies.

## 13. Running Example: One Refund, Three Attempts

A request to refund 100,000 VND to an internal wallet has been approved for a specific order:

~~~text
operation_id = refund-request-781
tenant_id    = tenant-a
wallet_id    = wallet-901
amount_minor = 100000
currency     = VND
~~~

Execution flow:

1. Attempt 1 opens a transaction and verifies approval, recipient, and remaining refundable amount.
2. Ledger, balance, execution result, and audit/outbox commit together.
3. Worker dies before sending ACK.
4. Attempt 2 receives the redelivered message, loads the same operation from the database, and finds the committed result.
5. Worker verifies the fingerprint, does not credit again, and tries to ACK.
6. Broker connection fails again; the message is delivered once more.
7. Attempt 3 still uses the same operation, receives the stored result, and successfully ACKs.

Correct result:

- The wallet increases by only 100,000 VND.
- There is one credit effect for this refund request.
- There may be three attempt records and multiple event deliveries, while the effect event keeps a stable identifier.
- Investigators can trace the approval request, initiating actor, and processing attempts.

Attack or misimplementation branches that must be blocked:

- Swapping wallet ID in a retry message to divert funds to another wallet.
- Sending the same operation ID with a larger amount.
- Using a new operation ID to refund extra after the order's limit is exhausted.
- Replaying a cancelled job and skipping state checks.
- Deleting deduplication records to force the system to credit again.
- Using worker privileges to fabricate a refund request lacking approval.

If this were a refund via an external provider, steps 4–5 must rely on sufficiently trusted internal results or a lookup workflow using the same key. Never infer whether a refund happened solely from a local record lacking a terminal state.

## 14. Testing Retry Safety via Deliberate Fault Injection

Tests must verify durable data and actual effects, not merely function call counts or worker responses.

| Scenario | Outcome to Verify |
| --- | --- |
| Deliver same message multiple times | One effect for the same operation; attempts may vary |
| Two different messages referencing same operation | No extra effect created merely due to different message IDs |
| Two workers processing concurrently | Transaction/unique constraints preserve exact result and invariants |
| Failure after updating balance, before writing execution | Entire transaction rolls back; no dangling balance mutation |
| Failure after writing execution, before commit | Completed result is not visible outside the transaction |
| Commit succeeds then ACK lost | Retry finds old result; does not credit again |
| Lost commit confirmation from database | Resolved via the same operation ID; does not create a new operation |
| Timeout after provider already refunded | Reconcile or use same key; do not create a new refund command |
| Timeout before request reached provider | May continue safely while keeping the effect's key |
| Old worker resumes after lease expires | Does not create duplicate effect or overwrite new claim's state |
| Same key, different payload | Reject conflict; do not apply old result to new content |
| New key used to exceed refundable amount | Financial invariant blocks the effect |
| Two different refund requests racing for remaining limit | Total refunded/reserved stays within bounds per business model |
| Cancellation concurrent with execution | Outcome matches defined precedence ordering; does not pretend to undo committed effects |
| Job missing approval or wrong tenant | Rejected despite worker's technical database access |
| Retry after permission/context changes | Follows chosen commitment model or live permission checks |
| Recovering old job after idempotency cache expires | Durable business constraints still prevent duplicate effects |
| Replay from DLQ | Preserves operation/effect key and audits requester |
| Notification step fails after funds transferred | Retries only incomplete step; does not transfer money again |
| Repeated data error | Stops/quarantines per policy; no infinite retry |
| Multiple tenants hitting dependency failure | Retry budgets and concurrency limits stop one tenant from starving resources |
| Relay redelivers events | Consumer handles duplicates without duplicating business effects |

For concurrency, use synchronization points to deliberately drive two workers across check/write boundaries. A test run sequentially many times does not prove safety under races.

For transactions, inspect data after commit or rollback from an independent connection. Specifically verify ledger, balance, execution, and outbox either coexist or are all absent as designed.

For external systems, use mocks capable of producing both distinct cases: "executed but response lost" and "request never received." If all simulated timeouts occur before the effect, tests miss the most dangerous scenario.

For time-based policies, use controllable clocks to test deadlines, leases, and retry schedules. This verifies exact boundaries without long wall-clock waits.

## 15. Design Completion Criteria

Before enabling automatic retries for a sensitive job, ensure:

- Operation IDs and effect keys remain stable across all attempts, redeliveries, and replays.
- Committed content is bound to the operation; altering payloads cannot become a valid retry.
- Invariants over funds, states, permissions, and objects hold under concurrency.
- Transactions cover internal effects and completion trails; external calls have dedicated confirmation mechanisms.
- ACKs, claims, leases, and status updates neither drop work nor overwrite newer outcomes.
- Uncertain outcomes have a reconciliation path and are never interpreted as unexecuted.
- Retries have explicit error classification, backoff, budgets, and stopping criteria.
- Manual replays enforce permissions, audit trails, and preserve deduplication records.
- Deduplication data remains valid throughout the entire window in which work can be replayed.
- Critical failure boundaries have tests verifying actual business effects.

Retries should only be enabled after defining what may safely repeat and what must produce an effect only once. In business logic security, resilience has value when it preserves approvals, object-level permissions, transactions, and operation idempotency.
