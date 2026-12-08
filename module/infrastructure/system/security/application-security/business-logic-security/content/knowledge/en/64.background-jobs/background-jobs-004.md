# Job Duplicate Prevention

## 1. The Problem to Solve: One Intent, Multiple Executions

A background job can execute multiple times even when the user only intended to perform the business action once. A user clicks a button again because the UI feels slow, an API receives a duplicate request after a timeout, a broker redelivers a message, a scheduler triggers a run again, or a worker crashes before acknowledging completion.

In business logic security, the risk lies in the effects of those repeated executions: refunding twice, crediting rewards multiple times, issuing multiple promotional codes for the same entitlement, or dispatching a payout multiple times. Attackers can actively engineer these conditions using concurrent requests, replays, or carefully timed state transitions.

**Job duplicate prevention** is the set of mechanisms that recognize the same business intent and prevent repeated executions from creating out-of-policy effects. A good design still allows retries for error recovery while ensuring retries never become new business actions.

### Running Example

The system lets users create a refund request and execute it via a worker:

~~~text
Customer or staff
    → Refund API
    → Database + outbox
    → Queue
    → Refund worker
    → Payment gateway
~~~

An approved refund request has identifier `refundId`. Workers may reprocess that request multiple times, yet must never refund additional money.

A single order may still have multiple valid partial refunds. Therefore, "at most one job per order" is usually too broad a rule. Distinguish:

- **Same refund request retried:** preserves the same intent and same effect.
- **New partial refund request:** a new intent requiring fresh permission checks and remaining-amount validation.
- **New request created to evade deduplication:** even with a different identifier, it must still obey overall business limits.

Duplicate prevention does not replace authorization or amount checks. These controls must work together.

## 2. Distinguish Identifiers Before Choosing Deduplication Keys

Not all IDs represent the same thing.

| Identifier | Represents | Changes on Retry? |
| --- | --- | --- |
| `requestId` | A single API call for tracing | Usually yes |
| `idempotencyKey` | Client's API call intent intended for safe retry | No, within the same intent and scope |
| `refundId` | Server-accepted business refund request | No |
| `jobId` | A unit of work scheduled or enqueued by the system | Depends on design; do not use as sole effect identifier |
| `messageId` or `eventId` | A logical message or event | Preserved when redelivering the same event |
| `attemptId` | One worker processing attempt | Yes |
| `effectKey` | An external effect or ledger entry to protect | No, while representing the same effect |
| `leaseToken` or `fence` | Processing ownership of a single claim | Yes, when ownership transfers to a new claim |

A broker may assign a new delivery ID when redelivering a message. A manual replay may also emit a new message for the same `refundId`. Thus, deduplicating solely by transport IDs does not adequately protect business effects.

### 2.1. Keys Must Reflect the Proper Scope

API keys are typically scoped to tenant, authenticated identity or caller scope, operation type, and idempotency key:

~~~text
(tenantId, requesterScope, operationType, idempotencyKey)
~~~

Effect identifiers may use:

~~~text
(tenantId, refundId, effectType)
~~~

Tenant and access rights must be derived or verified from the authenticated identity. Never treat a client- or message-supplied `tenantId` as proof that the caller is authorized to act on that data.

If two employees simultaneously create requests for a single-use entitlement, caller-scoped keys will not stop both requests. You need additional keys or constraints at the business level, such as `(tenantId, entitlementId, redemptionType)`.

### 2.2. Fingerprints to Detect Key Reuse with Different Semantics

Store a fingerprint of the business content alongside the idempotency key. For the same key:

- Same normalized content: return the appropriate previous result or indicate the task is in progress.
- Different business content: reject as a conflict; do not execute the new content.

For example, a refund request fingerprint may include tenant, original transaction, amount in minor units, currency, and refund type. The server must normalize data types before comparing; do not merely hash raw JSON strings with arbitrary field order.

Trace IDs, retry timestamps, or non-semantic notes should not accidentally turn a retry into a new intent. Conversely, fields that alter the target object, amount, or permission scope must be included.

**Fingerprints are not a complete anti-abuse lock.** Two requests with different keys can still violate total refund limits.

## 3. Business Invariants That Must Always Hold

### 3.1. One Intent Must Not Create Multiple Successful Effects

~~~text
For each (tenantId, refundId, effectType):
    Number of successful refund effects does not exceed one.
~~~

Inside one database, an entry can be protected with a unique constraint and transaction. When effects happen at a payment gateway, use the receiver's idempotency or lookup mechanism along with an unknown-outcome handling workflow. A flag in a local database does not automatically guarantee protection in an external system.

### 3.2. Total Obligations Must Not Exceed Business Limits

For partial refunds:

~~~text
completedRefundAmount + reservedRefundAmount <= refundableAmount
~~~

`reservedRefundAmount` is money held for requests that might still produce effects, including in-flight requests or requests with unknown gateway outcomes. Reservations prevent two individually valid requests from both spending the remaining balance.

For instance, a transaction has 1,000,000 VND left refundable. Two concurrent requests each asking to refund 600,000 VND must not both pass merely because both read the initial balance. Checking and reserving must be serialized via locks, conditional updates, or equivalent transactional mechanisms.

Never release a reservation merely because a worker timed out. If the payment gateway already refunded yet the response was lost, releasing early can allow another request to over-refund.

### 3.3. State Transitions Must Be Conditional

Workers may only transition states according to the state machine and current version. A stale message must not move a `SUCCEEDED` request back to `RUNNING`, or turn a validly cancelled request into a new payout command.

### 3.4. Deduplication Must Not Grant Additional Permissions

Knowing an idempotency key, `jobId`, or `refundId` does not permit viewing results or replaying a task. Branches returning prior results must still check current permissions for the returned data.

### 3.5. Retries Must Preserve Intent and Effect

Each attempt may have a new `attemptId`. It must still reference the same `refundId`, approved parameters, and `effectKey`. Never generate a new effect key just because the previous try timed out.

## 4. Protection at Job Creation: Idempotency and Transactions

### 4.1. Do Not Rely on "Read First, Insert Later" as the Sole Guarantee

This pattern suffers from races:

~~~text
Request A: Does not see key K
Request B: Does not see key K
Request A: Creates refund and job
Request B: Creates refund and job
~~~

A unique constraint in the authoritative data store must decide who creates the record for that key. The application handles conflicts to return the prior result or an in-progress status per the API contract.

If two requests insert concurrently, handle the case where the first request's record has not yet committed. Never read an uncommitted record and mistakenly return a success response.

### 4.2. Create Intent, Reserve Funds, and Record Event in One Transaction

The following is Java-style pseudocode; repository and transaction operations must be implemented according to your actual database.

~~~java
RefundResult requestRefund(Actor actor, RefundCommand command) {
    return transaction.execute(() -> {
        TenantId tenantId = authorization.resolveTenant(actor);
        authorization.requireCanRequestRefund(actor, tenantId);

        CanonicalRefund payload = validation.normalize(command);
        IdempotencySlot slot = idempotency.claimOrLoad(
            tenantId, actor.requesterScope(), "REQUEST_REFUND",
            command.idempotencyKey(), payload.fingerprint()
        );

        if (slot.isCompleted()) {
            authorization.requireCanViewRefund(actor, slot.refundId());
            return slot.previousResult();
        }

        Payment payment = payments.lockByTenantAndId(
            tenantId, payload.paymentId()
        );
        authorization.requireCanRefund(actor, payment);
        policy.requireApprovalAndRefundConditions(actor, payment, payload);

        // Check and reserve under the lock of the original transaction.
        payment.reserveRefundAmount(payload.amountMinor());

        RefundIntent refund = refunds.createAccepted(
            payment, actor, payload
        );
        jobs.createIfAbsent(refund.id(), "EXECUTE_REFUND");
        outbox.append(RefundRequested.from(refund));

        RefundResult result = RefundResult.accepted(refund.id());
        idempotency.complete(slot, refund.id(), result);
        return result;
    });
}
~~~

All reservation updates, refund intents, job records, outbox entries, and idempotency results must commit atomically. If the transaction fails, no dangling reservation or event claiming the request was accepted may remain.

Store currency and exact numeric representations, such as integers in the smallest unit matching the currency and payment contract. Never use binary floating-point numbers for limit arithmetic.

### 4.3. Why Is an Outbox Needed?

If you write the refund and then publish a message outside the transaction, the process can crash after commit without enqueuing the job. If you publish before commit, a worker can see a request that does not yet exist or rolls back.

A transactional outbox writes the event in the same transaction as the business intent. A publisher dispatches events after commit and can resend when uncertain whether the prior send succeeded.

The outbox bridges the gap between persistence and event emission. Consumers still need deduplication because the same event can be emitted or delivered multiple times.

## 5. Protection at Message Receipt: Inbox and Durable Jobs

Brokers may redeliver messages after timeouts, disconnects, or worker restarts. A broker ACK only states that the consumer accepted responsibility under the processing contract; it does not prove money was refunded.

Distinguish two structural approaches:

| Approach | When Can Message Be Acknowledged? | Next Layer of Protection |
| --- | --- | --- |
| Consumer executes effect wholly in local database | After inbox, effect, and result commit together | Transaction and business locks |
| Consumer only converts message into a durable job | After inbox and job commit together | Worker, state machine, and job effect key |

In the second approach, an inbox status of "received" must not be misinterpreted as "refunded." If the process dies after acknowledging, the database job must still be picked up by a scheduler or another worker.

### 5.1. Inbox Prevents Reprocessing the Same Event

A constraint like the following is useful:

~~~text
UNIQUE(consumerName, eventId)
~~~

If event IDs are not globally unique across the system, include origin and tenant per the identifier contract. Only accept events from authenticated sources; never let a sender arbitrarily pick another event's ID to cause it to be skipped.

An inbox does not replace business locks. Two distinct event IDs can still reference the same `refundId`. Separate locks are needed so multiple jobs or effects are not created for the same intent.

### 5.2. Do Not Record "Processed" Before Creating the Effect

~~~text
Wrong:
    Write inbox DONE
    → Call payment gateway
    → Worker dies
    → Retry skipped because inbox is DONE
~~~

Similarly, recording `SUCCEEDED` before calling the payment gateway can lose refunds. Calling the payment gateway first and then marking `SUCCEEDED` also leaves a duplicate gap if the receiver lacks deduplication.

State names must accurately reflect the evidence: message received, job created, attempting call, outcome unknown, or effect confirmed.

## 6. Effects in the Same Database: Guaranteed via Transactions

If a job only credits points in an internal ledger, a single transaction can protect both the effect record and balance update.

Example rule: an entitlement `entitlementId` may only receive a reward credit once.

~~~text
Within the same transaction:
    1. Read and verify entitlement state within the right tenant.
    2. Insert ledger entry with UNIQUE(tenantId, entitlementId, effectType).
    3. Update corresponding balance.
    4. Mark entitlement used and job completed.
    5. Commit.
~~~

If the unique constraint detects the effect already exists, do not credit the balance again. If updating the balance fails, the transaction must roll back the new ledger entry too.

Points to maintain:

- Locks must bind to the business entitlement, not just a `jobId` that could be regenerated.
- Ledger entry and balance must lie within the same transaction boundary if relying on this atomicity.
- Every balance-writing path, including admin jobs, must obey the same invariant.
- Do not catch and broadly ignore unique constraint errors; verify it is specifically a conflict on the protected effect.
- If the job emits additional events, write the outbox in the transaction so results are neither lost nor misreported.

You can prove a local ledger entry is not written twice under a business key. Do not stretch that conclusion into a guarantee that "every external system executes strictly once."

## 7. External Effects: Gaps Requiring Reconciliation

### 7.1. Timeout Does Not Prove No Refund Occurred

~~~text
Worker                 Payment Gateway
   |--- Refund -------------->|
   |                          | Executed
   |<--- Lost response -------X
   |
   | Timeout: outcome unknown
~~~

At this point, creating a new refund or new effect key can cause a duplicate refund. Marking terminal failure and releasing the reservation can also let another request reuse spent limit.

You need an `UNKNOWN` or `RECONCILING` state and a workflow to obtain evidence from the payment gateway.

### 7.2. Keep Effect Keys Stable Across All Attempts

If the payment gateway supports idempotency for the target operation, the server generates and stores a key bound to the intent:

~~~text
effectKey = stable identifier for (tenantId, refundId, REFUND_PAYMENT)
~~~

The key does not need to be a guessable string concatenation. What matters is that the server stores a stable binding and prevents clients from changing the key or payload of an accepted intent.

Before relying on this capability, verify from the provider's contract:

- Scope across which the key applies (account, API, or region).
- How same-key, different-payload requests are handled.
- How concurrent requests are handled.
- How long the key is retained.
- Whether a lookup API by key or business reference exists.
- When retries are permitted versus when reconciliation is required first.

Never assume all APIs share identical semantics. Deduplication at a gateway or broker does not protect transactions at the payment gateway.

### 7.3. Sample Handling Flow

~~~mermaid
sequenceDiagram
    participant Worker as Refund Worker
    participant DB as Database
    participant PSP as Payment Gateway
    participant Reconciler as Reconciler

    Worker->>DB: Claim job via lease, verify intent and effect key
    DB-->>Worker: refundId, fixed payload, fence
    Worker->>PSP: Refund with stable effect key
    alt Success evidence received
        PSP-->>Worker: Refund transaction ID
        Worker->>DB: Record result and convert reservation to refunded
    else Outcome uncertain
        Worker->>DB: Record UNKNOWN, keep reservation
        Reconciler->>PSP: Query using saved reference
        PSP-->>Reconciler: Verifiable outcome
        Reconciler->>DB: Complete or decide retry per policy
    end
~~~

All result writes must check state, version, and process ownership. A late response from a stale worker may be retained as reconciliation evidence, but must never arbitrarily overwrite newer state.

Only release reservations when there is basis that the effect will not occur, such as a terminal failure per contract or cancellation prior to dispatch. Upon success, convert the reservation into total refunded within the result-recording transaction.

If a provider lacks strong idempotency and reliable lookup, no local flag can completely close the external-call gap. Limit automatic retries in unknown states and require authorized reconciliation or intervention.

## 8. Leases, Locks, and Fencing: Protecting Execution Ownership

### 8.1. Claiming a Job Must Be Atomic

A "read pending job then update to running" pattern lets two workers pick up the same job. Claims must use locking or conditional updates so only one worker wins at a time.

A claim record typically contains:

~~~text
jobId
state
leaseOwner
leaseUntil
fence
attemptCount
nextAttemptAt
version
~~~

When a job is validly reclaimed, the system increments `fence`. On completion, the worker performs a conditional update matching `jobId`, state, and received fence. Lease deadlines should be evaluated using a consistent clock aligned with the coordination store; avoid letting individual machines decide on skewed clocks.

### 8.2. Lease Expiration Does Not Mean the Old Worker Stopped

A worker may pause long due to GC, network loss, or hanging, and then resume after its lease expires. A new worker may have already claimed the same job by then.

Fencing tokens help the update store detect stale execution ownership. Yet enforcement exists only where tokens are actually checked:

| Mechanism | Protects | Limitation |
| --- | --- | --- |
| In-memory lock | Threads in the same process | Does not prevent workers on other machines |
| Time-bounded distributed lock | Reduces concurrency while lock is held | Old worker may continue after lock expires |
| Conditional update with fence | Blocks old worker from writing results to fence-checking store | Does not stop an already-dispatched external call |
| Gateway-side effect key | Controls duplicate effects per API contract | Depends on provider scope and retention |
| Unique constraint on ledger | Blocks duplicate local entries by key | Does not control external systems |

Do not treat "having a distributed lock" as proof that money cannot be refunded twice. If the external system does not validate fences, use effect keys or equivalent mechanisms at the actual effect boundary.

### 8.3. Reclaiming a Lease Must Consider Effect Stage

Jobs that have not made external calls may be reclaimed per policy. Jobs that may have dispatched an external command with unknown outcomes must transition through the uncertain-outcome path.

Before retrying, the worker must know whether retrying with the same key is still protected by the provider or requires reconciliation. Lease expiration must not automatically turn every job into a safe fresh request.

## 9. State Machine for Retries, Cancellations, and Replays

A simple model:

~~~text
READY → RUNNING → SUCCEEDED
           |
           ├── RETRY_WAIT → READY
           ├── UNKNOWN → RECONCILING
           └── FAILED_FINAL

READY → CANCELLED
RECONCILING → SUCCEEDED / RETRY_WAIT / FAILED_FINAL / MANUAL_REVIEW
~~~

Transitions are only valid with sufficient evidence. `FAILED_FINAL` must clearly mean no further effects can arise per workflow, or else split out another intervention state so obligations are not released too early.

### 9.1. Retries Are New Attempts, Not New Intents

Retries must keep the approved business payload unchanged. If amounts or beneficiaries need edits, process them as controlled business amendments or new intents with appropriate permission and limit checks.

Count attempts on the server, rate-limit retries, and use backoff schedules. Never accept `attemptCount=0` from a message and allow unlimited restarts.

### 9.2. Cancellation Must Determine Whether the Point of Effect Passed

Jobs that have not dispatched externally can be cancelled and have reservations released in an appropriate transaction. For running jobs, a `cancelRequested` flag is merely a request to stop; it does not prove payment was cancelled.

If an external call is in flight or its outcome is unknown, proceed with reconciliation. Never jump straight to `CANCELLED` and allow creating a new refund as if the previous try definitely never ran.

### 9.3. Dead-Lettering and Replays Preserve Business Identifiers

Routing a message to a dead-letter queue transfers handling responsibility; it does not erase the refund obligation or unknown state.

When replaying:

1. Authenticate the user or process authorized to replay.
2. Read current state from the authoritative store.
3. Retain `refundId` and `effectKey`; create a new `attemptId` or replay request record.
4. Check whether retrying remains safe under the external system contract.
5. Record reason, operator, and result.
6. Do not re-execute the effect if success evidence already exists.

A "Retry" button on an admin dashboard is a business endpoint with financial impact and must be protected accordingly.

## 10. Execution Authority When Jobs Are Delayed

Jobs are often created at time T1 and executed at T2. Requester permissions, object states, or policies may change in between.

Designs must choose and document one of the appropriate models per business type:

| Model | Meaning | What Must Be Controlled |
| --- | --- | --- |
| Re-check permissions at runtime | Job runs only if request remains permitted under current rights | Policy on permission loss, cancellation, and reservation release |
| Execute approved obligation | Job fulfills an intent that already holds a valid decision | Approval evidence, fixed payload, expiration, and revocation conditions |

Do not assume locking a requester's account must cancel all approved obligations. Likewise, do not assume an old permission snapshot authorizes a worker to perform arbitrary actions indefinitely.

In both models, workers must check tenant, object relationships, current state, and intent constraints. A service account with broad technical privileges must not turn an arbitrary message into a business-authorized command.

### 10.1. Messages Are References, Not the Sole Source of Truth

A message might contain:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt_refund_813",
  "eventType": "RefundRequested",
  "tenantId": "tenant_42",
  "refundId": "refund_781",
  "intentVersion": 1
}
~~~

The worker loads the stored intent to get the original transaction, amount, currency, beneficiary, and approval decision. If a message carries those fields for performance, verify them against trust contracts and versions rather than accepting unverified edits from untrusted sources.

Suppose an attacker replays a valid message while altering `refundId` or `tenantId`. Message-origin checks, queue access controls, and database relationship checks must prevent cross-scope processing. Saying "the message came from an internal queue" is insufficient to skip business validation.

### 10.2. Deduplication Must Not Create Leakage Channels

If a request uses someone else's key, the API must not return refund details just because an idempotency record was found. Authenticate the caller and verify permission to view the result within the proper scope.

Similarly, endpoints to inspect jobs, cancel, replay, reschedule, or reconcile must enforce object-level permissions. Administrative purposes and auditability do not replace authorization checks.

## 11. Scheduled Jobs and Batch Jobs

### 11.1. Use Business-Period Identifiers

A scheduler restarting or multiple active schedulers can create the same processing cycle multiple times.

For daily settlement tasks, keys should bind to the business-defined period:

~~~text
(tenantId, settlementPolicy, businessDate, runPurpose)
~~~

Do not use "the time the worker actually started running" to identify the period. If yesterday's job runs late after midnight, it still belongs to yesterday's period.

Define timezones, period boundaries, and behavior when schedules change. Deploying a new version or changing cron expressions must not implicitly grant permission to re-settle an already completed period. If catch-up runs or adjustments are needed, make that a separate controlled business purpose referencing the original run.

### 11.2. Per-Item Deduplication in Batches

A batch may process 700 out of 1,000 items and crash. Storing only `batchDone=false` does not indicate which items already created effects.

Identify and store outcomes per item or per effect:

~~~text
(batchBusinessId, itemBusinessId, effectType)
~~~

If the same entitlement can appear across multiple batches, the effect key must also bind to that entitlement itself. Uniqueness per batch does not stop two separate batches from double-crediting one entitlement.

Checkpoints aid progress and performance. Effect keys and transactions are what prevent an item from being processed twice.

## 12. Key Retention, Recovery, and Multi-Region Considerations

### 12.1. TTL Must Match the Replay Window

If API keys are purged after a short interval while brokers or admin tools can replay older data longer, repeated requests can bypass expired deduplication layers.

Determine all windows:

- How long clients can retry.
- How long messages can live, sit in dead-letter queues, or be replayed.
- How long the payment gateway retains idempotency keys.
- How long business evidence and effects must be retained.

You do not necessarily have to retain full payloads forever. You can keep identifiers, fingerprints, or minimal records per data policy. However, never purge the final line of evidence protecting an effect that can still be replayed.

After a provider's key expires, resending the same key string may no longer deduplicate as before. Reconcile or escalate per policy rather than continuing retries based on stale assumptions.

### 12.2. Data Restores Can Roll Back Local Knowledge

After restoring a backup, the database may lack records of transactions the payment gateway already executed. Immediately re-running jobs seen as "unfinished" can create duplicate effects.

Recovery procedures must account for data-loss intervals, external transaction lists, and used effect keys. Pause at-risk job groups for reconciliation when evidence is insufficient while preserving an audit trail of recovery actions.

### 12.3. Guarantees Hold Only Within Coordination Boundaries

A unique constraint in one database does not stop another region using an independent data store from creating the same effect. Multi-region systems require a consistent decision source for business keys, partition-ownership mechanisms, or equivalent controls suited to actual requirements.

Caches can reduce lookups, yet cache evictions or sync lag must not break deduplication guarantees. Guarantee boundaries must be documented clearly at the point authoritative for creating effects.

## 13. Testing Attack Scenarios and Concurrency Faults

The most important tests verify effect counts, monetary totals, and final states across gaps that could trigger duplicates. Checking only for a "success" response is insufficient.

| Scenario | How to Reproduce | Invariant to Prove |
| --- | --- | --- |
| Double-click or API replay | Same key, same payload | One intent created; accepted result does not spawn multiple effectful jobs |
| Concurrent requests with same key | Multiple connections racing through ingestion | Unique constraint decides one record; no duplicate reservations |
| Key reused with different semantics | Same key, altered amount or transaction | Conflict rejected; second payload not executed |
| Swap keys to evade deduplication | Multiple distinct keys for same entitlement | Business constraints prevent reusing entitlement or limit |
| Two concurrent partial refunds | Each individually valid, sum exceeds remaining balance | Checks and reservations prevent total obligation from exceeding limit |
| Same event redelivered | Broker redelivery after timeout | Inbox or durable job creates no new effect |
| New event for same intent | Replay generates new event ID while keeping refund ID | Business key still blocks duplicate effect |
| Crash after commit before publish | Stop API after saving refund | Outbox persists and can dispatch; obligation is not lost |
| Crash after receiving message | Acknowledged yet job not run | Early ACK permitted only if job was durably persisted |
| Crash after local effect | Fault injected between ledger entry and balance update | Both commit together or roll back together |
| Crash after external effect | Payment gateway succeeds, DB not updated | Retry preserves effect key; reconciliation avoids extra refund |
| Timeout with unknown outcome | Lost response from payment gateway | Reservation not arbitrarily released and no new effect key generated |
| Old worker revives | Lease expires, new worker claims, then old worker resumes | Fence blocks stale write; effect boundary independently prevents duplication |
| Stale message arrives late | Already succeeded or validly cancelled before old message arrives | Does not regress state or re-execute effect |
| Cancel racing execution | Cancel while external request is in flight | Cancellation request never treated as proof no effect happened |
| Cross-tenant | Alter tenant, job, or refund in request/message | Cannot view, cancel, execute, or replay out of scope |
| Permissions change while waiting | Revoke permissions between acceptance and execution | Obeys chosen authorization model; no self-escalation |
| Expired TTL | Replay after cache or API key purge | Business evidence still protects or routes to reconciliation |
| Duplicate scheduler or batch | Two schedulers create same period; rerun partial batch | Does not recreate period or duplicate per-item effects |
| Restore old backup | Simulate DB unaware of completed external transaction | Reconciliation workflow blocks blind resending |

For concurrency, unique constraints, and transactions, run integration tests against the system's real database. For payment gateways, use test sandboxes or simulators capable of dropping responses, injecting post-effect timeouts, and simulating idempotency expiration.

Inspect ending data state across scenarios: intent counts, total refunded, total reserved, effect counts, job states, and receiver-side evidence. A successfully blocked duplicate execution may increment attempt counts; that is not a duplicate effect.

## 14. Observability and Handling Suspected Duplicate Jobs

### 14.1. Measure Attempts Separately from Effects

Useful metrics:

- Duplicate request counts and same-key, different-fingerprint conflicts.
- Redelivered message counts, inbox conflicts, and blocked duplicate-intent jobs.
- Lease expirations, reclaims, and fence-rejected result writes.
- Effects in unknown states and age of oldest unreconciled effect.
- Overdue jobs, unhandled dead-letters, and lingering reservations.
- Discrepancies between internal ledgers and external transactions.
- Invariant violation counts; expected to be zero.

Logs should correlate `tenantId`, `refundId`, `jobId`, `eventId`, `attemptId`, fence, and external reference IDs. Never log access tokens or full sensitive data merely for investigation convenience.

Permissions to edit or delete deduplication records should be separated from normal job-execution rights. If staff can delete an effect record and click retry, the deduplication layer can be easily neutralized.

### 14.2. Intervention Workflow

When signs of duplication or unknown outcomes appear:

1. Throttle or pause the affected job group to prevent further effects.
2. Identify the original intent and all related attempts, events, and leases.
3. Look up the external result using the saved effect key or reference.
4. Hold reservations while evidence remains insufficiently certain.
5. If the effect already occurred, record the outcome through an audited reconciliation flow; never call again "just to check."
6. If retrying is safe, replay the same intent with the old effect key and a new attempt.
7. If duplicate effects occurred, resolve via a separate authorized adjustment workflow with evidence; never delete history to hide discrepancies.

Background job duplicate prevention must protect from intent intake all the way to where effects actually happen. Idempotency at the API, inbox, transaction, lease, and effect key layers closes distinct gaps. Business rules and reconciliation evidence tie those layers together so the system can safely retry without granting extra money, entitlements, or unauthorized actions beyond the accepted intent.
