# Duplicate, Late, and Out-of-Order Messages

Event-processing systems typically receive messages over networks and brokers using retries, redeliveries, partitions, and concurrent consumers. Consequently, a message may be delivered multiple times, arrive later than newer messages, or be processed out of business order. These are normal conditions in distributed systems, especially during consumer restarts, network timeouts, rebalances, retries, or data replays.

A consumer processes correctly only when it protects business invariants under those conditions. If a duplicate message credits funds twice, an older event overwrites a newer state, or a late message reverses a workflow state, the system may report success while data is already corrupted. Reliability testing must deliberately generate duplicate, late, and out-of-order conditions, then reconcile side effects, final state, backlog, and recovery capability.

This lesson explains how to distinguish the three anomalies, design idempotent consumers, deduplication, sequence/version checks, event-time and watermarks, reorder buffers, retry/DLQ/replay, and reproducible test scenarios. It focuses on message-processing reliability, data consistency, SLI observability, and evidence demonstrating that repeated or out-of-order delivery does not break business rules.

## 1. Distinguishing Duplicate, Late, and Out-of-Order Messages

The three conditions are related but not synonymous:

| Condition | Definition | Example |
|---|---|---|
| Duplicate message | Same logical event delivered or processed multiple times | Consumer committed, lost ACK, so broker redelivers |
| Late message | Message arrives past the time or watermark normally expected by the system | Event occurred at 10:00, received by consumer at 10:05 |
| Out-of-order message | Events for the same business flow processed out of logical sequence | OrderShipped processed before OrderPaid |

A single message can be both late and out-of-order. A redelivery can produce a duplicate without necessarily changing order. Classify precisely to select the right safeguards.

### 1.1. Duplicates Do Not Always Have Identical Payloads

A broker may redeliver the exact same event ID and payload. However, producer bugs or application-level retries may also generate two distinct event IDs for the same business action. Deduplicating solely by event ID misses the second case. Distinguish:

- Transport duplicate: same message/event ID redelivered.
- Producer duplicate: same logical operation published multiple times.
- Semantic duplicate: two events with different IDs representing the same business action.

### 1.2. Late Is Not Always Invalid

An event arriving past a deadline may still be valid and require processing to adjust reports, states, or ledgers. Policies must define which events are accepted, which require recalculating results, and which are too old or no longer valid.

### 1.3. Out-of-Order Depends on Ordering Scope

Ordering may be required system-wide, per aggregate, per account, per partition, or only for one operation type. Do not impose global ordering if business rules only require per-aggregate ordering; conversely, never assume a broker preserves order across multiple partitions or multiple consumers.

## 2. Why Can Messages Be Delivered Multiple Times?

Common causes:

- Consumer finishes processing, yet ACK/offset commit times out.
- Consumer restarts after side effect, before confirming message.
- Broker redelivers unacknowledged messages.
- Producer retries publish after publish confirmation is lost.
- Outbox dispatcher resends event after crash.
- Network partition leaves publish/ack status unknown.
- Retry queue sends message back to main flow.
- Operator replays a data range for recovery.
- Consumer group rebalances while messages are in-flight.

In many systems, the delivery guarantee is at-least-once: messages may be redelivered to prevent data loss. Consumers must assume duplicates can occur, even when rare in normal operation.

### 2.1. Side Effect and ACK Are Two Separate Steps

If a consumer updates the database before ACKing, the process may stop between the two steps. The database committed while the broker never received ACK, so the message is redelivered. If the consumer updates the database again without idempotency, the side effect is duplicated.

If ACK happens before database commit, the process may stop after ACK before commit; the broker considers the message complete while the side effect is lost. Commit and ACK order must be designed alongside transactions, outbox/inbox, or reconciliation.

### 2.2. Producer Retries Can Also Create Duplicates

A producer sends an event and times out before receiving confirmation. Uncertain whether the broker received it, the producer resends. If the first send was stored, consumers may receive two copies. Using stable event IDs across retries and transactional outbox where appropriate helps identify the same logical event.

## 3. Protecting with Idempotent Consumers

An idempotent operation can be executed multiple times without changing the final business outcome after the first application. For consumers, reprocessing the same logical message must not create extra side effects beyond contract.

Common patterns:

- Store processed event IDs in the same transaction as business updates.
- Use stable operation IDs/idempotency keys.
- Use unique constraints to block duplicate processing.
- Use conditional updates keyed by version.
- Design handlers around state assignment rather than unchecked increments/decrements.
- Store processing outcomes so redeliveries return existing state.

For example, `SetOrderStatus(Shipped)` can be idempotent if valid transitions are checked and duplicate notifications are suppressed. `IncreaseBalance(100)` is not idempotent if each execution adds another 100.

### 3.1. Idempotency Keys Must Be Stable

Keys must be generated where the logical operation is defined and preserved across producer retries, broker redeliveries, and consumer retries. Do not generate a new key per attempt, as each attempt would then appear as a distinct operation.

### 3.2. Scope and Retention of Deduplication Storage

Deduplication records must survive at least across broker retention, retry, replay, and business resend windows. If a record's TTL expires before an old message is replayed, duplicates can re-trigger side effects.

Do not set TTL based solely on average processing time. Account for maximum message lifetime, retry delays, outage durations, and supported replay horizons.

### 3.3. Business-Operation-Level Idempotency

If two messages with distinct event IDs both request payment for the same invoice, event-level deduplication is insufficient. Enforce constraints at the invoice/payment operation level, such as unique keys on business references or conditional state transitions.

## 4. Inbox Pattern and Transaction Boundaries

The inbox pattern stores received messages in a durable table or store, usually within the same transaction as business changes. A unique constraint on message ID prevents the same message from being applied repeatedly.

A conceptual flow:

~~~sql
BEGIN;

INSERT INTO processed_messages(message_id, received_at)
VALUES (:message_id, CURRENT_TIMESTAMP)
ON CONFLICT (message_id) DO NOTHING;

-- Apply business update only if the new message was recorded.
-- Business update and inbox record commit in the same transaction.

COMMIT;
~~~

Exact syntax depends on the database. Crucially, the insert result must be checked and the business update must run only when the message has not yet been processed. If two consumers receive duplicates concurrently, unique constraints or transaction isolation must guard against races.

### 4.1. Why Storing Inbox in a Separate Transaction Is Insufficient

If the inbox row is written and crashes occur before the business update, the message may be marked processed even though no side effect happened. If the business update runs first and the inbox is written in a separate transaction, a crash can create duplicate side effects. Combine them in one transaction or use a state machine with explicit recovery/reconciliation.

### 4.2. Inbox Retention

Inbox records must be kept according to message replay windows and audit requirements. Pruning inbox records too early can reopen the duplicate window. Records can be partitioned or archived while preserving uniqueness protection over the required horizon.

## 5. Sequence Numbers and Versions to Detect Out-of-Order Events

For events belonging to the same aggregate, producers or sources of truth can attach monotonically increasing sequences:

~~~json
{
  "eventId": "evt-7f31",
  "aggregateId": "order-2048",
  "sequence": 12,
  "eventType": "OrderShipped",
  "occurredAt": "2026-12-10T04:12:00Z"
}
~~~

The consumer stores the last applied version. Upon receiving an event:

- Sequence equals current version plus one: apply if transition is valid.
- Sequence less than or equal to current version: likely duplicate or stale event; check event identity and policy.
- Sequence greater than current version plus one: earlier event may be missing; buffer, retry, or request replay per contract.

Do not rely solely on timestamp comparisons for ordering if producer clocks can skew. Sequences issued by an authoritative source are far more reliable for per-aggregate ordering.

### 5.1. Version Checks via Conditional Updates

An update can require the current version to match the consumer's expected version:

~~~sql
UPDATE orders
SET status = :new_status,
    version = :next_version
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If zero rows are updated, the consumer must reload state and decide whether it is a duplicate, stale event, or gap. Do not blindly retry the same update infinitely.

### 5.2. Sequence Scope

A global sequence can become a bottleneck and is often unnecessary. Per-aggregate or per-partition sequences usually suffice to protect business ordering. Document where sequences are issued, whether they can reset, and how producer failovers are handled.

## 6. Handling Late Messages

Late events commonly stem from offline producers, network delays, retries, broker backlogs, partition imbalances, or consumer downtime. Policies must distinguish:

- Events still within the acceptance window.
- Events arriving after the deadline that can adjust results.
- Events too old requiring quarantine or manual review.
- Events arriving after the aggregate entered an irreversible state.

For example, an analytics system may accept late click events and update an earlier hour's bucket. A payment system may need to route late events to reconciliation rather than directly mutating a settled transaction.

### 6.1. Event Time vs. Processing Time

- Event time: when the event occurred at the source.
- Processing time: when the consumer processes the event.
- Ingestion time: when the broker or pipeline accepts the event.

Differences between these timestamps measure event lateness and processing duration. Never substitute processing time for event time in business windows when contracts are based on event occurrence time.

### 6.2. Watermarks

A watermark estimates that the system has observed data up to a certain event time. It determines when a window can be considered nearly complete. Watermarks do not guarantee older events will never appear; late-event policies are still required.

### 6.3. Allowed Lateness

Allowed lateness defines how long the system continues accepting events after a watermark or window close. Beyond that limit, events may be routed to side outputs, DLQs, or reconciliation. Measure events exceeding allowed lateness and their impact.

## 7. Handling Out-of-Order Messages

Several strategies exist:

1. Partition by aggregate key so events for the same aggregate land in the same partition.
2. Sequence/version checks to reject or hold out-of-sequence events.
3. Reorder buffers to temporarily hold early arrivals until missing events appear.
4. State machines to permit only valid transitions.
5. Reading current state from source to determine whether an event still applies.
6. Compensation to fix state when late events alter previously computed outcomes.

No single strategy fits every event type. Independent events can run concurrently; events mutating the same aggregate require ordering or version checks.

### 7.1. Partition Keys

If a broker guarantees per-partition ordering, producers must use consistent keys so events for the same aggregate go to the same partition. Still, ordering holds only within broker semantics and a single partition; it does not automatically extend globally.

### 7.2. Reorder Buffers

A reorder buffer holds events with sequences above the expected version for a bounded time. When missing events arrive, the consumer applies them sequentially. Buffers require:

- Event count and size limits.
- Gap wait timeouts.
- Rules for handling unfilled gaps.
- Persistence if restarts must not drop buffered events.
- Metrics for buffered event age and gap count.

Buffers must never wait indefinitely. When a gap persists too long, escalate to retry/replay or a DLQ with a recovery procedure.

### 7.3. State Machines Protecting Transitions

For example, an order state may transition:

~~~text
Created -> Paid -> Packed -> Shipped -> Delivered
~~~

If Shipped arrives before Paid, the consumer must not silently drop or overwrite state. It can hold the event, query the source of truth, or route to an exception workflow. The choice must align with business rules and be tested.

## 8. Event Sourcing and Projections

In event-sourced systems, the event log is the source of truth and projections are built by applying events in order. Duplicates or out-of-order arrivals can corrupt projections unless handlers validate sequences and event identities.

Tests should:

- Replay the same event log multiple times.
- Verify final projections are identical.
- Inject duplicate events mid-stream.
- Swap event order within allowed test bounds.
- Stop a projection mid-stream and restart.
- Compare projections against aggregates/source of truth.
- Test snapshots and replaying from snapshots.

Projections may be eventually consistent. Define maximum acceptable lag and how to detect that a projection has caught up to the current sequence.

## 9. Exactly-Once and Practical Limits

The term exactly-once can refer to semantics within a specific scope, such as producer transactions and consumer offsets inside a single broker ecosystem. It does not automatically ensure external side effects—like sending emails, calling payment providers, or writing to another database—occur once.

To protect cross-system side effects, combine target-side idempotency keys, inbox/outbox or proper transaction boundaries, queryable operation states, unique constraints or conditional updates, and reconciliation for unknown states.

When evaluating a guarantee, state the exact scope: broker delivery, offset commit, database transaction, or external side effect. Never use “exactly-once” generically as a pass criterion without defining boundaries.

## 10. Retry, Backoff, and Message Ordering

Retries can cause older messages to arrive after newer ones. For instance, sequence 5 fails and retries 30 seconds later, while sequence 6 already processed. Without version checks, event 5 can overwrite sequence 6's state.

Retry design should:

- Retry with the same event ID and operation identity.
- Apply backoff and jitter to avoid retry storms.
- Bound attempts and total duration.
- Classify transient vs. permanent errors.
- Define whether retries preserve partition ordering or route to a retry topic.
- Validate versions when messages return.
- Avoid ACKing before appropriate durable state is confirmed.

### 10.1. Retry Topics Can Break Ordering

Moving a failing message to a retry topic lets the main partition proceed, yet subsequent events can overtake it. Where order matters, pause the partition/aggregate, store gap state, or enforce sequence guards so later events are not applied prematurely.

### 10.2. Retries Do Not Erase Business Deadlines

A message retried repeatedly may expire. Upon return, consumers must check event age and business deadlines. Do not process a stale event as fresh simply because the broker just redelivered it.

## 11. Dead-Letter Queues and Quarantine

DLQs hold messages unprocessable past retry policies or carrying invalid payloads/schemas. DLQs isolate errors, yet do not fix data automatically.

A DLQ policy must specify criteria for dead-lettering, retained metadata, retention and access controls, payload/schema investigation and repair, controlled replay, pre-replay side-effect reconciliation, and incident closure criteria.

Do not replay an entire DLQ into production merely to lower queue depth. Replay can produce duplicates or reintroduce old events out of order.

## 12. Safe Replay

Replay is a side-effect-producing operation and must be controlled like a recovery procedure.

Before replay:

1. Define event range, partition, aggregate, and time window.
2. Save a copy or manifest of the message set.
3. Verify consumer version and schema compatibility.
4. Check operation IDs and inbox/dedup retention.
5. Identify which events already produced side effects.
6. Run a dry-run or isolated target if possible.
7. Configure rate limits, checkpoints, and stop conditions.

During replay, preserve original event IDs, attach a separate replay run ID, keep original event times and sequences intact, monitor duplicates/gaps/lag/side effects, and halt if invariants break or error rates exceed gates.

After replay, reconcile counts of read, applied, duplicate-skipped, quarantined, and side-effect outcomes. Do not treat republished message counts as successfully applied counts.

## 13. Ordering and Consumer Concurrency

Consumer concurrency improves throughput yet increases out-of-order completion risks. If messages for the same aggregate run concurrently, sequence checks or per-key serialization must protect state.

Options:

- One consumer thread per partition.
- Key-based worker lanes.
- Per-aggregate locks or actors.
- Optimistic concurrency via versions.
- Database transactions with conditional updates.

Locking or serialization can reduce throughput. Measure contention, queue wait, and fairness. Avoid locking an entire consumer when only per-aggregate ordering is needed.

### 13.1. Completion Order Differs from Delivery Order

Even when a broker delivers in order, async handlers can finish out of order. For example, message 10 starts first yet hits a slower dependency than message 11. Committing side effects upon handler completion can invert final state.

Tests should record receive time, handler start, commit time, and acknowledgement time.

### 13.2. Partition Rebalance

During consumer group rebalances, in-flight messages may be redelivered or old consumers may continue processing during handoff. Verify ownership, fencing, and idempotency to prevent two consumers from writing the same aggregate concurrently.

## 14. Protecting Business Invariants

Define invariants before injecting faulty messages:

| Domain | Example Invariant |
|---|---|
| Payments | One payment operation cannot be captured twice |
| Balances | Each ledger entry written once; total debits/credits balance |
| Inventory | Reservations do not exceed available stock |
| Orders | State never regresses from Shipped back to Paid or Created |
| Notifications | One logical event does not send duplicate notifications beyond policy |
| Projections | Projection version never drops below confirmed version |
| Workflows | Every transition obeys the state machine |

Verify invariants in the source of truth or a reliable reconciliation check. Do not rely solely on consumer responses, as a response may succeed while side effects are wrong.

## 15. Duplicate Test Scenarios

| Scenario | Injection | What to Verify |
|---|---|---|
| Redelivery after commit | Let consumer commit then drop ACK | Side effect executes only once |
| Producer retry | Drop publish confirmation then resend same event ID | Consumer deduplicates properly |
| Concurrent duplicate | Two consumers receive same operation near-simultaneously | Unique/inbox/conditional update prevents race |
| Replay duplicate | Replay already-processed events | Final state unchanged |
| Semantic duplicate | Two distinct event IDs for same business operation | Business idempotency protects invariant |
| Dedup expiry | Replay past dedup TTL | Policy still protects or restricts replay |
| Restart between commit and ACK | Stop process at boundary | Safe redelivery |

### 15.1. Pass Criteria for Duplicates

- Event/operation identity remains stable.
- Duplicates are detected within the proper scope.
- Side effects do not repeat beyond contract.
- ACK occurs only once appropriate durable state is established.
- Dedup retention covers retry/replay windows.
- Duplicate and dedup-hit metrics are recorded.

## 16. Late Event Test Scenarios

| Scenario | Injection | What to Verify |
|---|---|---|
| Event past watermark | Hold event in producer or broker then emit late | Allowed lateness is enforced |
| Post-outage backlog | Stop consumer then restore | Event age and drain time measured |
| Producer clock skew | Shift timestamps within test limits | Event time not confused with processing time |
| Event past business deadline | Emit expired event | Reconciled/quarantined per policy |
| Late correction | Send correction for closed bucket | Result updated or rejected accurately |
| Late event after terminal state | Send old event to completed aggregate | State machine does not regress |

Measure event lateness as the delta between ingestion/processing time and event time, recording clock sources and skew. If producer clocks are untrusted, authoritative sequences or source timestamps may be required instead.

## 17. Out-of-Order Test Scenarios

| Scenario | Injection | What to Verify |
|---|---|---|
| Swap two events for same aggregate | Emit sequence 8 before 7 | Version/gap policy prevents bad write |
| Missing sequence gap | Emit 10 then 12, omitting 11 | Gap detected and handled |
| Handler finishes out of order | Make earlier event slower than later event | Commit order preserves invariant |
| Stale event retry | Retry sequence 4 after sequence 5 applied | Stale event does not regress state |
| Rebalance while in-flight | Restart consumer mid-processing | Ownership and idempotency hold |
| Multiple partitions | Send related events across different partitions | No false global ordering assumptions |
| Snapshot/replay | Restore projection from snapshot and log | Final version consistent |

## 18. Measuring SLIs and Metrics for Event Processing

Beyond throughput and error rates, message systems need metrics reflecting age and ordering:

- Publish rate and publish confirmation latency.
- Delivery rate and redelivery count.
- Duplicate detection count.
- Consumer processing latency.
- Event age/lateness histogram.
- Partition lag and oldest message age.
- Sequence gaps and stale/out-of-order event counts.
- Retry attempts and retry queue depth.
- DLQ ingress, age, and replay rate.
- In-flight messages and unacked count.
- Handler success/failure by event type.
- Business side-effect counts and reconciliation mismatches.

### 18.1. Lag and Age Differ

Consumer lag usually represents offset distance or unprocessed message count; oldest message age reflects how long the oldest message has waited. Low lag does not automatically mean fresh messages: a single message may have been stuck for hours. Use both counts/offsets and age.

### 18.2. Measuring Duplicate Rate

Track duplicates relative to total messages, distinguishing transport duplicates from semantic duplicates where possible. Rising dedup hits may be normal during retries; interpret alongside consumer restarts, ACK failures, and producer retries.

### 18.3. Cardinality and Correlation

Avoid putting unbounded event IDs or aggregate IDs into metric labels. Scope metrics by event type, partition, or consumer group; record specific IDs in controlled logs/traces for investigation.

## 19. Recovery After Duplicate, Late, and Out-of-Order Errors

When incorrectly applied data is detected, recovery may require:

- Pausing consumers or isolating affected partitions.
- Identifying affected event ranges and aggregates.
- Reconciling inbox, event log, and business store.
- Determining which side effects occurred and whether they are reversible.
- Running compensating transactions if permitted by business rules.
- Rebuilding projections from event logs or snapshots.
- Replaying events in proper sequence.
- Verifying invariants after reconciliation.
- Resuming consumers in batches and monitoring backlog.

Do not delete failing messages simply to shrink lag. Preserve evidence and processing state to determine whether events already produced side effects.

### 19.1. Compensation Is Not History Rollback

External side effects like emails or payment captures may not roll back. Compensation is a new business action returning the system to an acceptable state. Record operation ID, reason, and link to the original event.

### 19.2. Rebuilding Projections

Projections can be rebuilt if the event log is a complete source of truth. Rebuilds must enforce versions/sequences, use checkpoints, rate limit, and validate final results against invariants. Never let old and new projections write to the same table concurrently without fencing or cutover mechanisms.

## 20. Example: Order Receiving Out-of-Order Events

An order has events:

1. OrderCreated, sequence 1.
2. OrderPaid, sequence 2.
3. OrderPacked, sequence 3.
4. OrderShipped, sequence 4.

Due to retries and consumer concurrency, sequence 4 arrives before sequences 2 and 3.

### 20.1. Unsafe Behavior

If the handler overwrites state based on whichever event arrives last, the order may become Shipped and then be regressed to Paid by the late Paid event. If it fires notifications every time, duplicates trigger repeat notifications.

### 20.2. Protected Behavior

- Consumer checks aggregate version.
- Sequence 4 is held or routed to an exception path because sequences 2 and 3 are missing.
- When sequences 2 and 3 arrive, the handler applies them in order.
- Sequence 4 processes once the gap closes.
- Duplicate sequence 3 is detected without repeating side effects.
- Notifications carry per-transition idempotency keys.

### 20.3. Pass Criteria

- Final state is Shipped, version 4.
- Zero backward transitions.
- Zero duplicate notifications or side effects.
- Gaps and late events recorded in metrics.
- If a gap does not fill within timeout, the order moves to reconciliation rather than waiting forever.

## 21. Example: Ledger Receiving Duplicate Payment Event

A payment provider emits PaymentCaptured, yet confirmation times out. The producer retries and the broker delivers two messages sharing the same operation identity. The consumer updates the ledger.

Test steps:

1. Emit the first event and let the database commit the ledger entry.
2. Drop the ACK so the broker redelivers.
3. Resend event with the same event ID.
4. Emit another event with a different ID yet the same payment operation to test semantic deduplication.
5. Reconcile ledger, payment operation, and provider reference.

Pass criteria:

- Only one capture effect recorded for the operation.
- Ledger debits/credits balance.
- Duplicates are logged without creating extra entries.
- Operation status remains queryable after consumer restart.
- Evidence links event ID, operation ID, and transaction ID.

## 22. Designing Reproducible Tests

A duplicate/late/ordering test should record:

- Experiment ID and dataset version.
- Event ID, operation ID, and aggregate ID.
- Sequence/version and event time.
- Publish, broker receive, handler start, commit, and ACK timestamps.
- Partition/key and consumer identity.
- Retry count, delivery attempt, and replay run ID.
- Expected state transitions and invariants.
- Fault timing: consumer kill, ACK loss, delay, or reorder.

Use barriers or test hooks to deterministically create exact orderings:

1. Consumer receives event.
2. Pause before/after commit.
3. Inject restart or network fault.
4. Let broker redeliver or emit next event.
5. Resume consumer.
6. Reconcile state, side effects, and offsets.

Random sleeps can explore races in stress tests, yet cannot prove a specific interleaving. For targeted races, use latches, barriers, or fault proxies.

## 23. Pass Criteria

A reliability test may enforce:

- Transport duplicates and semantic duplicates are distinguished.
- Consumers are idempotent across defined operation scopes.
- Inbox/dedup and business updates share safe transaction boundaries.
- Dedup retention covers retry and replay windows.
- Sequences/versions prevent older events from regressing state.
- Gaps are detected with policies for waiting, retrying, replaying, or quarantine.
- Late events are handled per allowed lateness and business deadlines.
- Retries preserve ordering requirements or clarify where they may break them.
- DLQs and replays are controlled, preserving event identity and evidence.
- Consumer restarts/rebalances do not duplicate side effects.
- Business invariants hold after processing and recovery.
- Lag, oldest age, retries, DLQs, and SLIs meet targets.
- Evidence suffices to reconstruct timelines and final outcomes.

It is unnecessary for every message to be processed strictly once at the transport layer. What must be guaranteed is that business semantics remain intact even when deliveries repeat, arrive late, or arrive out of order.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming broker never delivers duplicates | Repeated side effects on redelivery | Idempotent consumers and durable dedup |
| Deduplicating solely by payload hash | Two valid operations with identical payloads collide | Use proper event/operation identities |
| Generating new idempotency key per retry | Retries treated as new operations | Keep key stable across all attempts |
| ACK before commit | Messages lost on process crash | Durable commit before ACK or proper transactions |
| Business update and inbox in separate transactions | Duplicates or lost side effects | Shared transaction or recovery state machine |
| Using timestamps as sole ordering | Clock skew reverses order | Authoritative sequences/versions |
| Assuming global order from partitions | Cross-partition events still reorder | Define ordering scope explicitly |
| Retry topics without ordering guards | Later events overtake failing events | Gap tracking and sequence guards |
| Unbounded reorder buffers | Unbounded memory/backlog growth | Capacity, timeouts, and overflow policies |
| Clearing DLQ to reduce lag | Lost events and evidence | Quarantine, investigate, and controlled replay |
| Replaying without preserving event IDs | Dedup fails to recognize old events | Preserve identity and attach separate replay run ID |
| Verifying only consumer success | Business state can still be corrupt | Reconciliation and invariant checks |

## 25. Pre-Conclusion Checklist

- [ ] Ordering scope defined per aggregate, partition, or business rule.
- [ ] Transport, producer, and semantic duplicates distinguished.
- [ ] Event IDs and operation IDs stable across retries/replays.
- [ ] Consumer idempotency protected via durable store/constraints.
- [ ] Inbox and business updates share safe transaction boundaries.
- [ ] Dedup retention covers retry, outage, and replay windows.
- [ ] Sequence/version checks prevent state regression.
- [ ] Gaps have timeouts and handling policies.
- [ ] Event time, processing time, ingestion time, and watermarks distinguished.
- [ ] Allowed lateness and business deadlines defined.
- [ ] Retries have backoff, jitter, budgets, and preserve invariants.
- [ ] DLQ has retention, owner, and replay procedure.
- [ ] Consumer concurrency/rebalance tested.
- [ ] Side effects, ledgers, orders, or projections reconciled.
- [ ] Lag, oldest age, duplicates, gaps, retries, and DLQ measured.
- [ ] Recovery and replay have operation IDs, checkpoints, and stop conditions.
- [ ] Evidence reconstructs receive, process, commit, ACK, and state transitions.

Duplicate, late, and out-of-order messages are normal operating conditions of event-processing systems. Reliability comes not from assuming the broker always delivers once and in order, but from consumers protecting operation identity, invariants, and versions across every delivery. Late-event, gap, retry, DLQ, and replay policies must have clear bounds; final data must be reconciled independently of received message counts. When timelines from publish to commit/ACK are recorded and fault conditions are reproducibly replayed, teams can prove the system maintains business correctness even when messages repeat, lag, or arrive out of order.
