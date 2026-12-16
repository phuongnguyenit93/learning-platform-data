# Preventing Duplicate Processing When a Process Does Not Know If a Prior Operation Succeeded

A process can finish a side effect yet die before recording the outcome or sending an ACK to the caller. When the process restarts, the client or broker observes only a timeout, a dropped connection, or an unacknowledged message. They cannot tell whether the previous operation committed, so they may resend it. If the retry is treated as a brand-new operation, the system can create duplicate orders, payments, reservations, or events.

This is a critical failure window in crash-tolerant systems: **the side effect succeeded, yet proof of success never reached the caller**. A process restart does not resolve that ambiguity by itself. The system needs a stable logical operation identifier, a mechanism to durably record state, and duplicate-handling rules that survive process death.

This lesson belongs to the **Processes and Restart** chapter of the **Reliability Testing** module, focusing on **Preventing Duplicate Processing When a Process Does Not Know If a Prior Operation Succeeded**. The objective is to design and test idempotency, durable operation journals, inbox/outbox patterns, transaction boundaries, recovery, and reconciliation; verifying that post-crash retries create no duplicate side effects, lose no acknowledged work, and still satisfy SLIs/SLOs along with RTO/RPO.

## 1. Why Process Restarts Create Duplicate Processing Risks

Consider a reservation creation request:
1. Client sends request with operation ID O-731.
2. Service writes the reservation to the database.
3. Database commits successfully.
4. Process is killed before returning the response.
5. Client times out and does not know whether the reservation exists.
6. Client resends the request after the service restarts.
7. If the service does not recognize O-731 as an existing operation, it may create a second reservation.

From the client's perspective, both calls may end in a timeout, or one timeout followed by one success. From the database's perspective, the first side effect already committed. These diverging views create an indeterminate outcome state.

### 1.1. Common Crash Windows

- **Crash before receiving request:** no side effect; request can be resent.
- **Crash after receiving but before starting processing:** verify whether the request was durably persisted.
- **Crash during processing, before commit:** transaction may roll back when connection/process closes; verify.
- **Crash after commit, before recording application-level outcome:** side effect occurred, yet the operation record may not reflect it.
- **Crash after recording outcome, before response:** retries must return the stored result.
- **Crash after publishing event, before recording publish:** event may have reached the broker and get re-published.
- **Crash after side effect, before message ACK:** broker may redeliver the message.
- **Crash while updating state across multiple systems:** some steps completed, others have unknown outcomes.

Each window requires a different recovery strategy. You cannot handle them all with a single generic retry statement.

### 1.2. Process Restart Does Not Mean Operation Failed

A process can die from OOM, node reboot, deployment, SIGKILL, runtime crash, or network loss. None of these events indicate whether the transaction committed.

Distinguish:
- **Process state:** whether the process is running or stopped.
- **Request state:** whether the caller received a response.
- **Transaction state:** whether the database committed, rolled back, or is indeterminate.
- **Business operation state:** whether the side effect completed.
- **Delivery state:** whether the message was ACKed/offset-committed.
- **External effect state:** whether a provider or external system executed the action.

Only after reconciling relevant states can the system decide whether to continue, return the old result, retry, or reconcile.

## 2. Defining Logical Operations and Attempts

A logical operation is a single business intent, such as creating an order or capturing a payment. One logical operation can have multiple request attempts caused by retries, redeliveries, or process restarts.

Separate these identifiers:

| Identifier | Meaning | Changes on Retry? |
|---|---|---|
| Logical operation ID | A single business intent | No |
| Idempotency key | Deduplication key for an operation within a scope | No |
| Request/attempt ID | One specific transmission | Yes |
| Message ID | A specific message in the broker | Typically preserved across redeliveries |
| Delivery ID | One broker delivery attempt | May change |
| Transaction ID | A specific transaction or commit | Depends on transaction |
| Trace/span ID | An observation instance or call chain | May change across retries |

If each retry generates a new logical operation ID, the server cannot recognize it as the same business intent. If all requests share a global key, independent operations can collide. Key scoping must be explicitly defined.

### 2.1. Logical Operation ID Must Be Stable on the Caller

The client should generate the operation ID before the first send and store it durably enough to reuse after restarts. For mobile apps or job workers, this may require a client-side local durable queue or operation journal.

If the client restarts and generates a new key, the server cannot deduplicate against the old key. Critical systems can use unique business references—such as order intent ID, payment attempt ID, or command ID—as idempotency keys.

### 2.2. Payloads Must Be Bound to the Key

Same idempotency key with a different payload must be handled explicitly. The server can:
- Reject because the key was already used with a different payload hash.
- Return the result of the original operation if the contract defines the key as uniquely representing that intent.
- Require the caller to generate a new operation ID for a new business intent.

Never silently treat a new payload as a retry of an old payload. Store a payload hash or canonical request fingerprint to detect improper key reuse.

## 3. What Is Idempotency and What Does It Protect?

An idempotent operation has the same business effect when executed once or multiple times with the same identity and input. Idempotency does not necessarily mean the handler runs only once; the handler may be invoked multiple times while only one side effect is persisted.

Examples:
- Setting order status to CONFIRMED by fixed operation ID.
- Creating a reservation with a unique business key.
- Recording payment authorization via a provider-supported idempotency key.
- Consumer processing events with unique event IDs and inbox deduplication.

Idempotency must protect the actual side effects. If database updates are deduplicated while email sending or event publishing is unprotected, the overall operation can still partially duplicate.

### 3.1. Idempotency Keys and Unique Constraints

One implementation creates an operation record table with a unique key within a scope:

~~~sql
CREATE TABLE operation_journal (
    tenant_id       VARCHAR(80) NOT NULL,
    operation_key  VARCHAR(160) NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    state          VARCHAR(24) NOT NULL,
    result_ref     VARCHAR(200),
    created_at     TIMESTAMP NOT NULL,
    updated_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_key)
);
~~~

A unique constraint is a critical concurrency guard. Two processes receiving the same key must be unable to concurrently create two independent operation records.

The schema above is illustrative only. Data types, indexes, partitioning, retention, and transaction semantics must fit the actual database.

### 3.2. Never Check-Then-Insert

Unsafe pattern:
1. SELECT to check if the key exists.
2. If absent, create side effect.
3. INSERT key.

Two processes can both SELECT and see nothing, then both create side effects before inserting. That is a race condition.

Use atomic claims via unique constraints, insert-if-absent, compare-and-set, or appropriate transactions. Side effects and operation records must share an atomic relationship sufficient for recovery to know what happened.

## 4. Durable Operation Journal

An operation journal stores the durable state of a logical operation so a new process can continue after a crash.

A simple state machine:

~~~text
NEW
 |
 v
CLAIMED
 |
 v
IN_PROGRESS
 | \
 |  \----> FAILED_FINAL
 |
 v
COMPLETED
~~~

In practice, additional states may be needed:
- PENDING_EXTERNAL: waiting on an external system.
- OUTCOME_UNKNOWN: undetermined whether side effect occurred.
- RETRY_WAIT: scheduled for retry.
- COMPENSATING: executing compensation.
- COMPENSATED: side effect compensated.
- EXPIRED: operation expired.
- MANUAL_REVIEW: requires operator intervention.

Not every system needs every state. What matters is that each transition has clear conditions, owners, timestamps, and recovery rules.

### 4.1. What Should an Operation Record Store?

- Tenant/account scope.
- Logical operation ID and idempotency key.
- Canonical payload hash.
- Operation type/version.
- Current state.
- Attempt count and last attempt ID.
- Owner/lease or processing epoch if applicable.
- Result reference or business entity ID.
- Error class and reason.
- Created, updated, completed timestamps.
- Retry due time and expiry.
- External provider reference.
- Correlation/trace reference.
- Version for optimistic concurrency.

Do not store unnecessary secrets or sensitive data. Store hashes/references to payloads safely per retention policies.

### 4.2. State Transitions Must Be Conditional

Examples:
- NEW → CLAIMED only when the unique key inserts successfully.
- CLAIMED → IN_PROGRESS only by a valid owner.
- IN_PROGRESS → COMPLETED only after side effects commit or are confirmed.
- IN_PROGRESS → OUTCOME_UNKNOWN when connectivity drops at an indeterminate commit boundary.
- OUTCOME_UNKNOWN → COMPLETED after reconciliation confirms commit.
- OUTCOME_UNKNOWN → RETRY_WAIT only when proven uncommitted or when the operation has end-to-end idempotency.
- IN_PROGRESS → FAILED_FINAL only on non-retryable errors with no pending side effects.

Transitions should use compare-and-set/versions so two workers cannot overwrite each other's states.

## 5. Transaction Boundaries and Write Ordering

The most important question is whether the operation record and business side effect can commit in the same transaction.

### 5.1. Same Database

If the operation journal and business data reside in the same database, both can be written in one transaction:
1. Claim operation key.
2. Verify payload hash.
3. Perform business update.
4. Write result reference and COMPLETED state.
5. Commit.

If the process dies before commit, both the operation record and business update roll back. If it dies after commit, both persist. A new process can read the journal and return the old result.

This is a simple, strong model when all side effects requiring protection reside inside the same transaction boundary.

### 5.2. Journal and Side Effect in Two Systems

If the journal lives in database A while the side effect occurs in provider B, there is no default atomic transaction across both systems. This can occur:
- A writes IN_PROGRESS.
- B executes the side effect.
- Process dies before A writes COMPLETED.

After restart, A still sees IN_PROGRESS while B already finished. Never blindly create a new side effect.

Use one of these mechanisms:
- Provider supports stable idempotency keys.
- Provider exposes a lookup API by external reference.
- Durable workflow with reconciliation step.
- Transactional outbox/inbox at controllable boundaries.
- Saga/compensation if side effects cannot be atomic.

If the external system offers neither idempotency nor query capabilities, you cannot automatically distinguish committed from uncommitted within the lost-response window. Use an unknown state and manual handling or specialized reconciliation workflows.

## 6. Handling Duplicate Requests While an Operation Is Running

Two requests with the same key may arrive concurrently, or a retry may arrive before the first attempt finishes.

The server needs a clear policy:
- If operation is COMPLETED: return the stored result.
- If operation is IN_PROGRESS and lease is valid: return PENDING/202, wait boundedly, or let the caller poll.
- If operation is IN_PROGRESS but owner lost its lease: run recovery before reclaiming.
- If operation is OUTCOME_UNKNOWN: reconcile; do not automatically create a new side effect.
- If same key with different payload hash: return conflict.
- If operation is FAILED_FINAL: return terminal error per contract or allow a new workflow with a new key.

Never let duplicate requests spawn a second worker just because the first request is slow. Nor block connections indefinitely waiting on the first operation.

### 6.1. Return Stored Result or Pending Status?

If the operation is finished, returning the stored result is usually best. If still processing, you can:
- Return HTTP 202 with an operation status URL.
- Return a gRPC status/response indicating pending per contract.
- Wait briefly if sufficient deadline remains.
- Return conflict/retry-later with guidance.

The caller needs to know this is the same logical operation, not a new operation.

## 7. Leases, Owners, and Fencing After Process Crash

A worker can claim an operation and then die. If the operation stays IN_PROGRESS indefinitely, no worker can proceed. Leases allow ownership to expire after a bounded time.

However, leases carry a risk: an old worker can pause for a long time, the lease expires, a new worker claims the operation, and then the old worker resumes running. Both believe they hold authority.

### 7.1. Fencing Tokens

Each claim generates a monotonically increasing epoch/token. Storage or downstream resources accept operations only from the newest token.

Example:
- Worker A claims operation with fencing token 41.
- A pauses and its lease expires.
- Worker B claims with token 42.
- B continues recovery.
- A wakes up and sends a write with token 41.
- Resource rejects the stale write because token 41 is lower than 42.

Lease expiry alone does not block stale owners. Fencing must be checked where side effects are protected.

### 7.2. Heartbeats and Lease Duration

Lease duration must be long enough for normal operations yet not so long that recovery drags. Heartbeats renew leases while the worker remains active.

Track:
- Lease acquired/renewed/expired.
- Owner ID.
- Fencing token/epoch.
- Last heartbeat.
- Recovery claims.
- Stale-owner rejections.

Never compare wall clocks across multiple hosts for lease decisions if clock skew can corrupt expiry. Use storage-authoritative time or lease mechanisms with explicit semantics.

## 8. Message Consumers: Crash After Side Effect Before ACK

A common scenario:
1. Broker delivers message M-55 to consumer.
2. Consumer writes order update to database.
3. Database commits successfully.
4. Consumer process is killed before ACK or committing offset.
5. Broker redelivers M-55 to another consumer.
6. The second consumer sees an unacknowledged message.

If the handler is not idempotent, the order update or other side effects may run again.

### 8.1. Inbox Pattern

An inbox table records processed event/message IDs. Within the same transaction as the business update:
1. Insert inbox record with unique event ID.
2. If key already exists, recognize duplicate and skip business side effect.
3. If insert succeeds, apply business update.
4. Commit inbox record and business update together.
5. After commit, ACK message.

If the process dies before commit, both inbox and business update roll back; redelivery can reprocess. If the process dies after commit before ACK, redelivery hits the inbox record and does not repeat side effects.

### 8.2. Consumer Pseudocode

~~~python
def handle_message(message):
    with database.transaction() as tx:
        inserted = tx.inbox.insert_if_absent(
            event_id=message.event_id,
            payload_hash=hash_payload(message.payload),
        )

        if not inserted:
            existing = tx.inbox.get(message.event_id)
            verify_same_payload(existing, message)
            return "DUPLICATE_ALREADY_COMMITTED"

        apply_business_change(tx, message.payload)
        tx.inbox.mark_completed(message.event_id)

    broker.ack(message)
    return "PROCESSED"
~~~

The pseudocode assumes inbox and business change share a database transaction. ACK is sent only after commit. Because broker ACK and database commit do not share a transaction, a crash after commit before ACK can still occur; the inbox makes redelivery safe.

### 8.3. Inbox Retention

If an inbox record is deleted before the broker redelivers an old message, a duplicate can recreate the side effect. Retention must exceed:
- Broker retention and redelivery windows.
- Retry/DLQ redrive windows.
- Disaster recovery replay windows.
- Business duplicate-risk windows.

Records can be compacted or archived, provided a deduplication tombstone stays long enough per contract.

## 9. Transactional Outbox: Never Lose Events After Commit

A service may update its business database and then publish an event. If the process dies between the two steps:
- Database commits successfully but event is unpublished: downstream stays unaware of the change.
- Event publishes successfully but process dies before marking published: event may be published again.

Transactional outbox solves writing business state and publish intent within one database transaction:
1. Write business update.
2. Write outbox event in the same transaction.
3. Commit.
4. Publisher reads outbox and sends event.
5. Publisher marks published after broker confirms.
6. If publisher crashes after publish before mark, the event may be re-sent; consumers need idempotency/inbox.

### 9.1. Outbox Does Not Create End-to-End Exactly-Once by Itself

Outbox guarantees event intent is not lost when the business transaction commits. Yet publishing can still repeat if it is unclear whether the broker received it before the publisher crashed. Consumers still need deduplication.

### 9.2. Outbox Pseudocode

~~~sql
BEGIN;

UPDATE orders
SET state = 'CONFIRMED', version = version + 1
WHERE order_id = 'order-731';

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, state
) VALUES (
    'evt-731', 'order-731', 'OrderConfirmed', '{...}', 'PENDING'
);

COMMIT;
~~~

Publishers can claim batches of outbox rows, publish with a stable event ID, and update state. Claiming needs leases/locking so multiple publishers do not process the same rows uncontrollably. If the broker lacks idempotent producers or shared transactions, consumers must tolerate duplicates.

## 10. External Side Effects and Provider Idempotency

Payments, emails, SMS, shipments, or cloud APIs may reside outside the service's database transaction. An internal journal alone cannot tell whether the provider completed the operation.

A protocol can:
1. Create an operation record with a stable key.
2. Send request to provider with an idempotency key if supported.
3. Save provider reference when received.
4. On timeout, mark OUTCOME_UNKNOWN.
5. Query provider by key/reference.
6. If completed, update journal to COMPLETED.
7. If provider confirms it was never received or executed, retry with the same key.
8. If provider cannot determine, escalate to manual reconciliation per policy.

Never generate a new key for the same payment intent after a timeout.

### 10.1. Providers Without Idempotency Support

If a provider supports neither idempotency nor a lookup API, the system cannot automatically guarantee exactly-once side effects across lost-response windows. Options include:
- Using a unique business reference if supported by the provider.
- Reconciling statements/webhooks before retrying.
- Moving the operation to MANUAL_REVIEW.
- Applying risk controls and retry limits.
- Choosing providers/APIs capable of deduplication for critical operations.

State this limitation clearly in the contract. Never claim exactly-once when there is no mechanism to distinguish a committed action from an uncommitted one.

## 11. State Machine Recovery After Restart

When a new process starts, do not scan every operation and immediately rerun them all. Recovery must classify states and ownership.

A sample procedure:
1. Initialize storage connections and verify schema/version.
2. Read IN_PROGRESS, OUTCOME_UNKNOWN, and due RETRY_WAIT operations.
3. Check lease/owner and fencing tokens.
4. Reconcile external references or transaction states.
5. Classify as COMPLETED, safe-to-retry, pending, or manual review.
6. Claim the operation via atomic transition.
7. Resume from the exact unfinished step.
8. Durably persist the outcome.
9. Emit responses/retry notifications if needed.
10. Record recovery evidence and stable state.

### 11.1. Do Not Replay Every IN_PROGRESS

An IN_PROGRESS operation may have:
- Not started the side effect yet.
- Still running on an old worker.
- Committed without updating the journal.
- Sent an external request with an unknown outcome.
- Completed while the response was lost.

Recovery must use checkpoints, transaction records, provider lookups, or idempotency to distinguish them. Without enough evidence, keep OUTCOME_UNKNOWN and reconcile.

### 11.2. Startup Recovery and Traffic Admission

During recovery:
- Some routes can remain in read-only/degraded mode.
- Limit the number of operations reconciled concurrently.
- Avoid sending a retry burst into a newly restarted dependency.
- Prioritize operations with high deadlines or criticality per policy.
- Ensure new requests go through the exact same journal/idempotency path.
- Mark readiness true only when mandatory startup invariants pass.

Liveness can pass while readiness is still unmet. Distinguish a live process from a service ready to receive business traffic.

## 12. Transactional Boundaries and Failure Matrix

The table below describes behavior to verify at each crash point:

| Crash Point | Side Effect | Journal/Inbox | Post-Restart Behavior |
|---|---|---|---|
| Before claim | None | None | Accept request as new |
| After claim, before processing | None | CLAIMED | Lease expires then reclaim |
| Inside transaction before commit | Uncommitted | Rolls back with transaction | Safe retry after verification |
| After business + journal commit | Committed | COMPLETED | Return stored result |
| After external commit, before journal update | Possibly committed | IN_PROGRESS/UNKNOWN | Lookup/idempotency/reconcile |
| After outbox commit, before publish | Business committed | Outbox PENDING | Publisher resumes |
| After publish, before mark published | Event possibly emitted | Outbox unmarked | Publish may repeat; consumer dedupes |
| After DB commit, before broker ACK | Business committed | Inbox COMPLETED | Redelivery deduplicated |
| After response, before client saves result | Server completed | COMPLETED | Client retry with same key receives old result |

Each row must be verified with fault injection at the exact boundary. Randomly killing processes without knowing the active phase may miss the target failure window.

## 13. Post-Restart Retries and Handling Duplicate Requests

When a client resends a request:
1. Authenticate tenant and scope.
2. Look up operation key via unique index.
3. Compare payload hashes.
4. Read state and version.
5. If COMPLETED, return stored result reference.
6. If IN_PROGRESS, return pending or allow querying.
7. If OUTCOME_UNKNOWN, reconcile.
8. If RETRY_WAIT, return waiting status or execute when due.
9. If FAILED_FINAL, return terminal outcome per contract.
10. If no record exists, atomically claim and start the operation.

Never create side effects before deduplication. Never rely on a local cache as the source of truth because process restarts or load balancing can route requests to another instance.

### 13.1. Caches Are Only an Optimization

Idempotency results may be cached to reduce database reads, provided:
- The durable journal remains the authority.
- Cache misses fall back to the journal.
- Stale caches never turn a COMPLETED operation back into NEW.
- Cache evictions never delete deduplication state.
- Cache invalidation is safe across multiple concurrent instances.

## 14. Retention and Expiry of Idempotency Records

Idempotency records must live long enough to cover all valid retry modes:
- Client retries after timeouts.
- Broker redeliveries.
- Delayed retry queues.
- DLQ redrives.
- Process restarts.
- Disaster recovery replays.
- Late-arriving external provider webhooks.

If records expire too early, old operations can re-execute. If kept forever, storage and personal data can grow unboundedly.

Policies must specify:
- Idempotency retention duration.
- Business operation expiry.
- Payload/reference retention.
- Tombstone retention.
- Archival/compaction schedules.
- Legal/audit retention.
- How old keys resent after expiry are handled.

Never use cache TTLs as idempotency journal retention if the cache is non-durable.

## 15. Ordering, Concurrency, and Multiple Processes Receiving One Key

Duplicate requests can arrive concurrently across instances. One key may be routed by a load balancer to workers A and B. If both see no record, both may execute the side effect.

Require atomic claims:
- Unique constraint on scope + key.
- Insert-if-absent.
- Compare-and-set by version.
- Short row locks/transactions.
- Leases and fencing for long operations.

When using leases, handle stale workers. When using locks, enforce timeouts and recovery. When using queue partitioning, partition keys must guarantee related operations are ordered per contract.

### 15.1. One Key, Multiple Payloads

If two concurrent requests share a key but carry different payloads:
- One request claims successfully.
- The other request must compare payload hashes.
- Mismatched hashes return conflict and log a security/business event.
- Prevent the second request from overwriting the first operation.

### 15.2. Concurrent Duplicate Test

Send multiple concurrent requests with the same logical operation ID. Verify:
- Only one operation record is created.
- Only one side effect commits.
- Remaining requests receive the stored result or pending.
- No duplicate events outside contract.
- Final operation state is consistent across all instances.

## 16. Recovery When Side Effects Cannot Roll Back

Some side effects cannot roll back:
- Sent emails.
- Sent SMS messages.
- Captured payments.
- Files transmitted to external systems.
- Webhooks received by consumers.
- Physical actions already initiated.

In these cases, do not assume transaction rollback undoes the side effect. Use:
- Provider-side idempotency.
- Audited compensation (refund/cancel/reversal).
- Saga state machines.
- Manual review.
- Reconciliation against independent data sources.

Compensation is a new operation to restore business invariants, not erasing side-effect history. It also requires idempotency so refunds do not occur twice.

## 17. Observability for Idempotency and Recovery

Track by logical operation, not solely by process request.

Useful metrics:
- Logical operations accepted/completed.
- Duplicate requests detected.
- Idempotency key hits/misses.
- Payload hash conflict count.
- IN_PROGRESS operations by age.
- OUTCOME_UNKNOWN count and oldest age.
- Recovery claims and lease expirations.
- Stale fencing token rejections.
- External lookup/reconciliation results.
- Inbox duplicate suppressions.
- Outbox pending age/publish attempts.
- Duplicate/missing side-effect count.
- Recovery queue depth and drain rate.
- Time to stable completion after restart.

### 17.1. Structured Log Fields

Each event should include:
- Run ID and scenario ID.
- Anonymized logical operation ID.
- Idempotency key reference/hash.
- Request attempt ID.
- Process instance ID and build.
- Operation state before/after.
- Journal version.
- Lease owner and fencing epoch.
- Transaction/commit reference.
- External provider reference.
- Recovery action/reason.
- Outcome and timestamp.

Never log raw keys, tokens, sensitive payloads, or payment details. Hash with scope so data is not leaked via correlation.

### 17.2. Timeline

Record milestones:
- Request accepted.
- Operation claimed.
- Side effect started.
- External request dispatched.
- Database commit.
- Broker publish/ACK.
- Process crash.
- Process restart.
- Recovery claim.
- Reconciliation result.
- Operation completed.
- Client response.

Use UTC timestamps to correlate across systems and monotonic durations within each process. Never compare monotonic clocks directly across different hosts.

## 18. Core Fault Injection Scenarios

### 18.1. Crash Before Side Effect

- Send request with stable operation ID.
- Allow process to claim journal.
- Kill process before business commit.
- Restart service.
- Resend same key.
- Verify operation resumes and only one business record exists.

### 18.2. Crash After Commit Before Response

- Have service write business state and journal COMPLETED in a transaction.
- Terminate process immediately after commit but before response.
- Client times out.
- Restart service.
- Resend same key.
- Verify server returns stored result and creates no second side effect.

This is the most critical test for request/response idempotency.

### 18.3. Crash After External Side Effect Before Journal Completion

- Send request to test provider with idempotency key.
- Provider confirms side effect.
- Kill process before journal updates to COMPLETED.
- Restart.
- Verify recovery queries provider or retries with same key.
- Verify only one external side effect exists.
- Verify journal converges to COMPLETED.

### 18.4. Crash After Database Commit Before Broker ACK

- Consumer receives message.
- Commits business update and inbox record.
- Kill process before ACK.
- Broker redelivers.
- Consumer recognizes event was already processed.
- Verify business update does not repeat and ACK is sent.

### 18.5. Crash After Publish Before Outbox Mark

- Publisher reads PENDING outbox.
- Publishes event successfully.
- Kill publisher before marking published.
- Restart publisher.
- Event may be republished.
- Consumer deduplicates by event ID.
- Verify business side effect occurs once and outbox eventually finishes.

### 18.6. Two Instances Claiming One Key Simultaneously

- Send multiple concurrent requests across two or more instances.
- Use same key and same payload.
- Verify unique claim grants only one owner.
- Send another request with same key but different payload.
- Verify conflict, no overwrite.
- Kill owner and verify lease/fencing recovery.

### 18.7. Stale Worker After Lease Expiry

- Worker A claims with low epoch.
- Pause A long enough for lease to expire.
- Worker B claims with new epoch and completes.
- Resume A so it attempts to write.
- Verify storage/downstream rejects the stale token.
- Check for zero duplicate side effects.

## 19. Test Case and Expected Evidence Matrix

| Scenario | Fault Point | Expected Result | Evidence |
|---|---|---|---|
| Crash before claim | Before journal insert | Request handled as new | Journal and business audit |
| Crash after claim | After claim, before side effect | Lease/recovery allows continuation | Lease history, state transitions |
| Crash before DB commit | Inside transaction | Rollback, safe retry | Transaction log, invariants |
| Crash after DB commit | Before response | Duplicate request returns old result | COMPLETED journal, business row |
| External commit unknown | After provider commit | Lookup/idempotency, no double charge | Provider audit, operation journal |
| Consumer crash before ACK | After DB commit | Redelivery deduplicated by inbox | Inbox row, broker delivery |
| Publisher crash after publish | Before outbox mark | Duplicate event deduplicated by consumer | Outbox, broker event ID, inbox |
| Concurrent same key | Multiple instances | Single side effect | Unique constraint, transaction audit |
| Same key different payload | Parallel requests | Explicit conflict | Payload hash mismatch log |
| Stale worker | Lease expiry | Fencing rejects old worker | Epoch/token audit |
| Journal unavailable | Storage failure | No unprotected side effect created | Error/rejection, no business write |
| Recovery burst | Many pending operations | Bounded recovery, no overload | Queue age, dependency RPS |

Tests must record fault ID, Run ID, operation ID, process instance, build, and actual crash point. A kill command without phase confirmation can miss the target failure window.

## 20. Evaluation Against SLIs/SLOs, RTO, and RPO

Idempotency is not merely the count of blocked duplicates. Measure business outcomes and recoverability.

SLIs may include:
- Percentage of logical operations completing with exact single business effect.
- Percentage of duplicate requests returning stored results.
- Percentage of OUTCOME_UNKNOWN operations reconciled within budget.
- Time from restart until recovery queue drains.
- Count of aged IN_PROGRESS operations.
- Percentage of recoveries succeeding without manual intervention.
- Percentage of business invariants preserved across crashes/retries.

### 20.1. RTO

Define RTO by business milestones:
- Process restart completion is insufficient.
- Readiness probe success is insufficient.
- First successful request is not necessarily sufficient.

Measure until critical logical operations complete stably, unknown operations are reconciled, and backlogs stay within thresholds over a stability window.

### 20.2. RPO

RPO must reconcile:
- Which operations were confirmed to callers.
- Which business transactions committed.
- Which messages the broker confirmed.
- Which events were published.
- Which inbox/outbox states were recovered.
- Which external side effects occurred.
- Whether any operations were lost or duplicated after restart/failover.

Do not use raw operation journal row counts alone as RPO proof. Reconcile the journal with business records, broker positions, and provider audits.

## 21. Common Mistakes

- **Generating a new idempotency key on every retry:** server cannot recognize the same logical operation.
- **Non-atomic SELECT then INSERT:** two processes both create side effects.
- **Writing journal after external side effect:** crash creates an indeterminate outcome window.
- **Using local cache only:** restarts or load balancing lose deduplication state.
- **Acking before commit:** crashes can lose messages.
- **Committing then ACKing without inbox:** redelivery creates duplicate side effects.
- **Publishing then marking outbox without deduplication:** crash can emit the event twice.
- **Treating lease expiry as fencing:** stale workers can still write.
- **Retrying OUTCOME_UNKNOWN as unexecuted:** payments/orders can duplicate.
- **Deleting idempotency records too early:** late replays create new side effects.
- **Claiming exactly-once without stating boundaries:** creates false confidence in non-existent end-to-end guarantees.
- **Checking only HTTP responses:** misses business state and external side effects.
- **Recovering all IN_PROGRESS simultaneously:** triggers a post-restart retry burst.
- **Not storing payload hashes:** same key with different requests can get conflated.
- **Not reconciling external providers:** journal and business reality can diverge.
- **Non-idempotent compensation:** refunds/cancellations can repeat.

## 22. Operation Policy and Recovery Manifest Templates

~~~yaml
operation_policy:
  operation_type: create-reservation
  scope:
    tenant_key: required
    logical_operation_id: required
    payload_hash: required

  idempotency:
    durable_store: operation-journal
    unique_constraint: [tenant_id, operation_key]
    same_key_different_payload: reject_conflict
    completed_duplicate: return_stored_result
    in_progress_duplicate: return_pending
    unknown_outcome: reconcile_before_retry
    retention_hours: 168

  processing:
    transaction_boundary: business-update-and-journal
    lease_seconds: 30
    heartbeat_seconds: 10
    fencing_token: monotonic_epoch
    max_recovery_concurrency: 20

  terminal_states:
    - COMPLETED
    - FAILED_FINAL
    - COMPENSATED
    - EXPIRED

  observability:
    record_operation_state: true
    record_attempt_id: true
    record_owner_epoch: true
    record_external_reference: true
    record_reconciliation: true
~~~

~~~yaml
experiment_id: REL-RESTART-IDEMPOTENCY-006
scenario: crash-after-commit-before-response
environment: isolated-reliability-test

workload:
  logical_operations: 200
  duplicate_requests_per_operation: 3
  concurrent_instances: 2
  restart_cycles: 5

faults:
  - fault_id: F-OP-01
    type: process_kill
    phase: after_database_commit_before_response
  - fault_id: F-OP-02
    type: process_kill
    phase: after_external_commit_before_journal_update
  - fault_id: F-OP-03
    type: process_kill
    phase: after_message_commit_before_ack

observations:
  - logical_operation_ids
  - idempotency_key_hashes
  - request_attempt_ids
  - journal_state_transitions
  - business_side_effect_count
  - inbox_duplicate_suppression
  - outbox_publish_attempts
  - external_provider_references
  - stale_fencing_rejections
  - unknown_outcome_age
  - recovery_queue_age
  - stable_recovery_window

acceptance:
  - One business side effect per logical operation
  - Same key with different payload is rejected
  - Completed duplicate returns stored result
  - Unknown outcomes are reconciled before retry
  - Stale owner cannot commit after fencing epoch changes
  - Acknowledged operations are not lost after restart
  - Recovery load stays within dependency guardrails

stop_conditions:
  - Duplicate payment/order/reservation detected
  - Acknowledged operation is missing
  - Stale worker commits after losing ownership
  - Journal and business state cannot be reconciled
  - Recovery traffic exceeds safety limit

recovery:
  - Stop fault injection
  - Restore process and dependencies
  - Reconcile IN_PROGRESS and OUTCOME_UNKNOWN operations
  - Drain recovery work with bounded concurrency
  - Verify business invariants and provider records
  - Confirm stable SLI window and RTO/RPO evidence

evidence:
  - Operation journal export
  - Database transaction audit
  - Broker publish/ack/offset records
  - Provider idempotency/transaction audit
  - Process crash and restart timeline
  - Invariant checker output
  - Run manifest and artifact digests
~~~

Manifest values are illustrative. Retention, leases, heartbeats, concurrency, restart counts, and stop thresholds must be grounded in system semantics and approved SLOs.

## 23. Pass Criteria and Stop Conditions

### Pass Criteria

- Logical operation IDs and idempotency keys remain stable across retries/restarts.
- Claiming an operation is atomic with appropriate unique constraints.
- Same key/same payload creates no second side effect.
- Same key/different payload is explicitly rejected.
- Journal and business side effects have defined transaction boundaries or recovery protocols.
- OUTCOME_UNKNOWN is reconciled before unsafe retries.
- Consumer redeliveries are protected by inbox/deduplication.
- Outbox publishing may repeat, while downstream effects are deduplicated.
- Leases/fencing prevent stale workers from writing after losing ownership.
- COMPLETED operations return stored results.
- Recovery does not create a retry burst exceeding capacity.
- Business invariants, acknowledged work, and side effects are reconciled.
- SLIs/SLOs, RTO/RPO, and stable recovery windows meet targets.

### Stop Conditions

- Duplicate payment/order/reservation or irreversible side effect detected.
- Acknowledged operation lost.
- Journal and business state diverge beyond reconciliation.
- Stale owner still writes past fencing.
- Recovery generates load exceeding guardrails.
- Idempotency store is unavailable yet service continues executing side effects.
- Unknown outcomes breach safety threshold.
- Evidence is insufficient to determine commit state.

Stop the test whenever there is risk of real side effects or data loss. Run exclusively against fixtures/provider sandboxes and isolated resources; never use production data or transactions to create crash windows.

## 24. Post-Restart Duplicate-Prevention Testing Checklist

- [ ] Logical operation ID is generated before the first attempt and preserved across restarts.
- [ ] Idempotency key has explicit scope and retention.
- [ ] Payload hash detects key reuse with differing requests.
- [ ] Operation claims are atomic across multiple instances.
- [ ] Operation journal defines a state machine and conditional transitions.
- [ ] Side effects and journal commit in the same transaction where possible.
- [ ] External side effects have provider idempotency or reconciliation.
- [ ] Crash after commit before response returns stored result.
- [ ] Crash after commit before ACK is protected by inbox/deduplication.
- [ ] Publishing after outbox commit tolerates crashes before marking published.
- [ ] Leases enforce fencing to block stale workers.
- [ ] Recovery does not blindly replay all IN_PROGRESS/OUTCOME_UNKNOWN items.
- [ ] Duplicates with same key return stored result/pending per contract.
- [ ] Duplicates with differing payloads are rejected.
- [ ] Retention covers retries, redeliveries, redrives, and DR replays.
- [ ] Metrics separate logical operations from attempts.
- [ ] Fault injection covers each transaction/ACK/response boundary.
- [ ] Zero duplicate/missing side effects after restart.
- [ ] Business state, journal, broker, and providers are reconciled.
- [ ] RTO/RPO and stable recovery window have evidence.

## 25. Key Takeaways

After a process crash, a caller receiving no response does not mean the operation failed. The most dangerous window is when a side effect committed while the ACK or response was not recorded. Retries in that window can cause duplicates unless the system preserves logical operation identity and durable state.

Use stable idempotency keys, atomic claims, durable operation journals, inbox/outbox patterns, and reconciliation matched to actual transaction boundaries. When outcomes are unknown, query or deduplicate before re-executing; when using leases, protect side effects with fencing. Test crashes before and after commits, publishes, and ACKs, then reconcile business state alongside evidence. Conclude pass only when each logical operation produces its exact contracted business effect, acknowledged work is preserved, and the service recovers within defined SLIs/SLOs and RTO/RPO.
