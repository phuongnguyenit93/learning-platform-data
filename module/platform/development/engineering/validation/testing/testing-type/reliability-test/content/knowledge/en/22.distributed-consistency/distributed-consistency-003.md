# Consumer Deduplication and At-Least-Once Processing

## Objective

In distributed systems, a message may be delivered again even after a consumer has finished processing it. A consumer may commit data and lose connection before sending an ACK; the broker does not receive confirmation and resends the message. A worker may complete a side effect and crash before saving completion state. A consumer group may rebalance, a lease may expire, or an acknowledgement request may get lost. These situations cause the same logical event to appear multiple times at the consumer.

At-least-once delivery prioritizes avoiding message loss by continuing to redeliver until the broker receives confirmation per its configured semantics. In return, the consumer must accept the possibility of receiving duplicates. Deduplication identifies redeliveries of the same event; idempotent processing ensures repeated execution produces no extra business effects. Both mechanisms must coordinate with transactions, ACK/offsets, durable state storage, and error-handling workflows.

This lesson belongs to the **Distributed Consistency** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It explains at-least-once delivery, sources of duplicates, event identity, inbox/dedup stores, transaction boundaries, ACK ordering, concurrency, partition ordering, retries, and dead-lettering. Learners will know how to design consumers resilient to redelivery, verify no duplicate side effects are produced, and construct fault injection scenarios around critical crash points.

## 1. Understanding At-Least-Once Delivery Semantics

At-least-once delivery means the broker or messaging system attempts to deliver a message one or more times until completion confirmation criteria are met or retry/retention policies expire. A message may be delivered multiple times if the system cannot determine with certainty whether the previous processing attempt completed.

Common semantics:

| Semantics | Behavior | Main Trade-Off |
|---|---|---|
| At-most-once | Message is delivered at most once; may be lost if a failure occurs before processing | Avoids duplicates, but risks losing work |
| At-least-once | Message is redelivered until acknowledged per policy | Reduces risk of message loss, but consumer must handle duplicates |
| Exactly-once within a defined scope | System coordinates transactions or dedup to achieve once-only effect within a specific boundary | Depends on transaction scope, broker, and target systems |

At-least-once does not guarantee each message is processed only once. It guarantees redelivery semantics under the broker's contract, within supported retention, retry, and failure limits. Consumers must be designed so that the same event can arrive multiple times while the final business state remains correct.

### Why Do Brokers Redeliver?

- The consumer finishes processing, but the ACK is lost in transit.
- The consumer fails to commit offsets or confirmation fails.
- The process crashes after writing data but before sending the ACK.
- The lease or visibility timeout expires while the worker is still running.
- A consumer group rebalance reassigns the message to another worker.
- The broker misses a heartbeat or the connection drops.
- The consumer intentionally retries because a dependency transiently failed.
- Operators replay messages from an earlier offset or a dead-letter queue.

A redelivery does not necessarily mean the prior attempt failed. The consumer must consult durable state to distinguish an unprocessed event, an in-progress event, a committed event, or an unknown outcome.

## 2. Distinguishing Message Delivery, Event Processing, and Business Effects

A single message can be delivered multiple times; each delivery is a delivery attempt. Those attempts may represent the same logical event. Processing an event may produce one or more business effects.

Distinguish between:

- **Message:** the unit of data stored and delivered by the broker.
- **Delivery attempt:** an instance of the broker sending the message to a consumer.
- **Logical event:** the unique business event that the message represents.
- **Processing attempt:** an instance of the consumer executing processing logic.
- **Business effect:** actual changes such as creating an order, deducting inventory, writing a ledger entry, or sending a notification.
- **Acknowledgement:** confirming to the broker that the message has been handled per agreed semantics.

For example, an `OrderPlaced` event may be delivered three times. Three delivery attempts do not mean creating three orders. The consumer must recognize all three attempts belong to the same event and create the business effect only once.

### One Message Can Produce Multiple Effects

A consumer handling an order event might:
1. Update order status.
2. Reserve inventory.
3. Write a ledger entry.
4. Emit a downstream event.
5. Send a notification.

Deduplication at the consumer entry point only prevents repeated processing within the scope it controls. If effects span multiple systems not sharing a transaction, idempotency at every boundary, outbox/inbox, or reconciliation is required. You cannot infer that because an event is marked processed, all external side effects happened only once.

## 3. Defining Stable Event IDs

Deduplication requires an identifier representing the logical event. Producers should generate a stable event ID before sending and keep that exact ID when retrying the same event.

An event envelope often contains:

~~~json
{
  "event_id": "evt-7d2c",
  "event_type": "OrderPlaced",
  "event_version": 3,
  "aggregate_id": "order-4821",
  "aggregate_version": 12,
  "occurred_at": "2026-12-10T03:15:22Z",
  "producer": "order-service",
  "correlation_id": "checkout-91a",
  "causation_id": "command-55f",
  "payload": {
    "order_id": "order-4821"
  }
}
~~~

This is an illustrative structure. Actual field names and schemas depend on the system.

### Properties of an Event ID

An Event ID should be:
- Unique within a defined namespace.
- Unchanged when the producer resends the same logical event.
- Stored in the message and all logs requiring correlation.
- Free of personal data or secrets.
- Independent of field ordering or unstable serialization.
- Traceable back to the command or transaction that created the event.

If multiple producers can generate the same ID, include the producer or tenant namespace in the dedup key. The key can be a `(producer ID, event ID)` pair or a globally unique ID guaranteed by the system.

### Do Not Arbitrarily Use Payload Hashes as Event Identity

Two distinct events can have identical payloads while representing two valid separate actions. Conversely, the same event might be serialized with different field orders or different delivery timestamps. Thus, a payload hash is not automatically a logical event identifier.

If using hashes to assist dedup, define canonicalization, which fields are ignored, and the business scope. A stable event ID issued by the producer is usually clearer.

## 4. Designing an Idempotent Consumer

An idempotent consumer can receive the same logical event multiple times without changing the final business outcome after the first valid processing.

Two layers of protection typically work together:

1. **Deduplication:** detecting an event ID already processed within persisted state.
2. **Idempotent business operation:** ensuring repeated business execution produces no additional side effects.

Deduplication is commonly based on an inbox table or processed-event store. Business idempotency can rely on unique constraints, idempotency keys, version checks, or conditional state updates.

### Example

Consumer receives an `InventoryReserved` event with event ID `evt-100`:
- First time: event is not in the inbox; consumer records the event and updates the reservation in the same transaction.
- Second time: event ID already exists; consumer does not repeat the reservation and can ACK the redelivery.
- If the same event ID arrives with a different payload: consumer detects a conflict and routes it to error handling instead of silently ignoring it.

Checking payload/version when the ID already exists helps catch improper event ID reuse by producers. Not every duplicate can be ignored without inspecting its contents.

## 5. Inbox Pattern and Durable Dedup Store

The inbox pattern persists received or processed event states in the same datastore as the business effect whenever possible. A simple table may include:

| Field | Meaning |
|---|---|
| `consumer_name` | Consumer or logical handler |
| `producer_id` | Producer namespace |
| `event_id` | Logical event identifier |
| `event_type` | Event type |
| `payload_hash` | Normalized payload hash if detecting ID reuse |
| `status` | Processing state |
| `received_at` | Receipt timestamp |
| `processed_at` | Completion timestamp |
| `result_ref` | Reference to result or business record |
| `schema_version` | Event schema version |

A unique constraint on consumer scope, producer ID, and event ID prevents multiple workers from concurrently creating two dedup records for the same event.

### Why Durable Persistence Is Needed

If dedup state lives only in memory:
- Process restarts wipe the history.
- Scaling out creates unshared local dedup caches.
- Redeliveries to another instance do not see already-processed events.
- Replays after a long interval can recreate business effects.

Dedup state needs to persist at least as long as the broker can redeliver or operators can replay events. For events with financial impact or critical data, retention may need to be much longer than typical retry windows.

### Dedup Keys Should Be Scoped by Consumer

The same event can be legitimately processed by multiple independent consumers. For instance, `OrderPlaced` is sent to an inventory consumer, billing consumer, and analytics consumer. Each consumer needs its own dedup state. Using a single global table marking an event as processed could mistakenly cause the second consumer to skip it.

Dedup keys typically combine consumer identity and event identity. Consumer versioning or handler migration must be designed explicitly if processing logic changes and intentional replays are needed.

## 6. Putting the Dedup Marker and Business Effect in the Same Transaction

This is the most critical boundary of an idempotent consumer. If marking the event processed and writing the business effect occur in two separate transactions, crashes can produce one of two bugs:

- Marker commits first, business effect does not commit: redelivery is skipped, business data is lost.
- Business effect commits first, marker does not commit: redelivery causes a duplicate effect.

When the inbox and business data share the same database, both can run in one transaction:

~~~text
BEGIN TRANSACTION

INSERT inbox(consumer, producer, event_id)
  -- unique constraint protects against duplicates

If newly inserted:
    apply business update
    record processed/result state
If key already exists:
    read saved state
    do not repeat business effect

COMMIT

ACK message to broker
~~~

If the insert hits a unique constraint violation, the consumer must determine whether it is a completed duplicate, an event currently in progress, or a data conflict. Not every unique violation should be treated as success without checking state.

### Illustrative Pseudocode

~~~text
begin transaction

insert inbox_key(consumer_id, producer_id, event_id)
  on conflict do nothing

if inserted:
    apply_business_change(event)
    mark_inbox_processed(event_id)
else:
    verify_existing_event_identity(event)

commit transaction

acknowledge_message()
~~~

Pseudocode must be adapted to the actual database and transaction isolation level. Inserting, updating business data, and setting processed status must share a transaction if single-database atomicity is the goal.

### ACK After Commit

ACK after the transaction commits. If the process crashes after commit but before ACK, the broker can redeliver. The consumer sees the committed inbox record, skips repeating the business effect, and ACKs the redelivery.

If the consumer ACKs before commit and then crashes, the broker considers the message done while the business update was never saved. This is a data-loss path and must be tested explicitly.

## 7. Handling Concurrent Duplicates

Two delivery attempts of the same event may be processed simultaneously on two workers or instances. Checking dedup in memory before writing to the database is insufficient because both workers can simultaneously observe that the event does not yet exist.

### Common Race Condition

~~~text
Worker A: SELECT event_id -> not found
Worker B: SELECT event_id -> not found
Worker A: writes business effect
Worker B: writes business effect
Worker A: INSERT dedup marker
Worker B: INSERT dedup marker
~~~

Without an atomic constraint, both can create side effects.

### Protection Mechanisms

- Unique constraint on the dedup key.
- Transaction wrapping both the marker and business effect.
- Locking or insert-first strategy matching database semantics.
- Conditional update with version checks.
- Leases with owner/token for long-running work requiring an in-progress state.
- Downstream idempotency keys for external effects.

Do not rely on in-process mutexes when consumers run across multiple instances. Local locks protect only a single process.

### In-Progress Events

If the dedup store has a `PROCESSING` state, define:
- Lease owner or processing token.
- Lease expiry.
- Heartbeat/renewal for long tasks.
- Takeover rules when a worker dies.
- Distinguishing a still-running old worker from a new worker acquiring the lease.
- Fencing token or version so an old worker cannot commit after losing ownership.

With short database transactions, keep the transaction open until internal effects finish. For long tasks or external service calls, do not hold database transactions open too long; use workflow state, leases, and per-step idempotency.

## 8. Relationship Between Commit, ACK, and Offset

Consumers must coordinate processing state with the broker's confirmation mechanism. The general rule is to confirm a message only after the guaranteed outcome is durably persisted.

### Per-Message ACK Queues

For brokers with per-message ACKs:
- Commit the business transaction.
- Send the ACK.
- If the ACK is lost, the message may redeliver and dedup skips the repeated effect.
- If commit fails, do not ACK; let the broker redeliver or follow the retry policy.

### Offset-Based Logs/Streams

For brokers managing offsets per partition:
- Offsets typically indicate how far the consumer has processed.
- Committing offsets too early can skip unprocessed messages.
- Committing offsets too late can cause messages to be reprocessed after restart.
- When processing concurrently within a partition, commit only up to the contiguous completed offset per client semantics; do not skip over a lower pending offset.

Details depend on the broker/client. Read the commit and rebalance semantics of the specific implementation, then test crashes at the boundaries.

### Avoid Confirming Before Durability

An ACK or offset commit is not proof that a business effect committed unless the architecture actually binds both actions inside a supported transaction. For consumers writing to an external database outside the broker, a window normally exists between database commit and broker ACK. Inbox/dedup covers this window by making redelivery safe.

## 9. At-Least-Once Does Not Automatically Create End-to-End Exactly-Once

Many systems advertise exactly-once within a specific scope, such as transactions between a broker and a state store or inside a stream processing engine. That does not automatically cover every external side effect.

Example:
- Consumer commits to its database and then calls a payment provider.
- The payment provider executes the transaction.
- The consumer crashes before storing the result.
- The message is redelivered.
- The consumer does not know whether the payment already happened.

An inbox in the database cannot undo or verify a side effect that already occurred at an external provider.

### Scope of Guarantees Must Be Stated Clearly

| Scope | How It Can Be Guaranteed | Limitations |
|---|---|---|
| Event dedup in one database | Unique key and transaction | Only protects effects inside that transaction |
| Broker consume and offset | Broker transactions/semantics | Depends on broker and configuration |
| Database and broker | Inbox/outbox, ACK after commit | Redeliveries possible; requires idempotency |
| External API | Provider-supported idempotency key | Depends on provider retention and semantics |
| Multiple business systems | Saga, outbox/inbox, compensation, reconciliation | Not a single global atomic transaction |

Describe the guarantee as "effectively-once within the consumer database and dedup retention scope" if that is what is actually implemented. Avoid claiming end-to-end exactly-once when external side effects exist outside the same transaction.

## 10. Producer Outbox and Consumer Inbox

The outbox pattern resolves situations where a producer updates a database but fails to emit an event, or emits an event while the business transaction fails.

### Producer Outbox

Within the same transaction:
1. Update business data.
2. Write event to outbox.
3. Commit.

The publisher reads the outbox and sends messages. If sending succeeds but it crashes before marking published, the publisher may resend. Thus, the consumer still needs dedup.

### Consumer Inbox

Consumer receives the event:
1. Record event identity in inbox.
2. Apply business effect in the same transaction.
3. Commit.
4. ACK the broker.

This chain reduces the event-loss window and makes redelivery safer. The outbox does not eliminate duplicate delivery; the inbox handles duplicates on the consumer side.

~~~text
Producer transaction
  business update + outbox row
              |
              v
        Outbox publisher
              |
        at-least-once send
              |
              v
            Broker
              |
        at-least-once delivery
              |
              v
        Consumer inbox
  dedup marker + business effect
       in one transaction
              |
              v
            Commit
              |
              v
             ACK
~~~

The outbox publisher needs monitoring for backlog, retries, ordering, and publish status. Consumers need inbox retention aligned with broker replay capabilities and operational policies.

## 11. Dedup Record Retention and Replay

Deduplication is only effective while the record still exists when a duplicate arrives. If dedup records are deleted too early, replays or redeliveries can recreate business effects.

Retention should consider:
- Broker message retention.
- Retry horizon and visibility timeouts.
- Maximum possible outage duration.
- Dead-letter retention.
- Manual replay capabilities.
- Backup restore and disaster recovery.
- Publisher/outbox delays.
- Business data retention regulations.

### TTL and Cleanup

TTLs can bound inbox size, but must not be shorter than the period during which an event can be redelivered or replayed. If operators can replay events from archives months later, dedup state must also persist or a separate safe replay mode must exist.

Approaches include:
- Keeping markers long-term for financial events or non-repeatable effects.
- Time-partitioning the inbox and dropping partitions only after the replay horizon closes.
- Snapshotting/compacting dedup keys if semantics permit.
- Archiving critical keys.
- Using a separate replay namespace if the goal is rebuilding projections rather than repeating production side effects.

Do not delete markers just because messages left the queue. Queue retention and dedup retention are two separate policies.

## 12. Ordering, Partitions, and Deduplication

Deduplication prevents the same event from creating repeated effects; it does not automatically ensure events are processed in order.

Example:
- Event version 11 is processed before version 10.
- The consumer receives version 10 afterward and overwrites newer state.
- Both event IDs differ, so dedup does not catch it.

### Ordering Control Mechanisms

- Partition by aggregate key to preserve order within the required scope.
- Aggregate version or sequence number.
- Conditional updates accepting only newer versions.
- State machines validating legal transitions.
- Buffering or retrying early/late events if business rules require it.
- Dead-lettering or quarantining out-of-order violations.

Do not demand global ordering if business rules only require per-aggregate ordering. Clearly define the ordering key and scope. If consumers process concurrently within a partition, ensure client ordering semantics remain intact.

### Dedup and Version Are Two Distinct Checks

- Event ID detects redelivery of the same logical event.
- Aggregate version detects stale events, duplicate versions, or out-of-order arrivals.
- Business invariants detect invalid final states.

All three layers are needed when ordering and state transitions matter.

## 13. Retries, Poison Messages, and Dead-Letter Queues

Not all processing errors should be retried indefinitely. Transient errors like dependency timeouts can be retried; schema errors, invalid data, or invariant violations may require quarantine.

### Error Classification

| Error Type | Suggested Behavior |
|---|---|
| Dependency transient timeout | Retry with backoff and limits |
| Rate limit/throttling | Respect retry delay and throttle down |
| Database unavailable | Do not ACK; retry per policy |
| Unsupported schema | Quarantine or dead-letter for investigation |
| Invalid payload | Dead-letter, preserve evidence |
| Invariant violation | Halt automated processing or route to reconciliation |
| Verified duplicate | Do not repeat business effect; ACK per policy |
| Event ID reused with different payload | Alert conflict, do not silently ignore |

### Poison Messages

Poison messages repeatedly fail consumers. Unlimited retries allow one message to occupy workers, increase queue age, and block other messages.

Need:
- Retry counts or delivery attempts.
- Backoff and jitter.
- Processing time limits.
- Dead-letter policy.
- Preserving original event ID, payload reference, and error details.
- Owner and replay procedures.
- Metrics for DLQ depth and oldest age.

When replaying an operationally fixed event, keep the same event identity if it remains the same logical event and dedup state permits controlled reprocessing. If the content was corrected into a new business event, assign a new event ID with clear causation/references. Do not reuse IDs with different payloads without a contract.

## 14. Schema Evolution and Consumer Versions

Events may be emitted by a newer producer version and consumed by an older consumer version, or vice versa. Deduplication must remain stable across rollouts.

Need to determine:
- Do event IDs remain intact across schema transformations?
- Does consumer identity change when deploying a new version?
- Does replaying old events into a new consumer recreate side effects?
- Is the dedup store shared across versions?
- Does schema migration change how payload hashes are computed?
- Do consumers safely handle unknown fields or new event versions?

If the consumer name changes per build ID, the same event might be treated as new by the new consumer version and reprocessed. If maintaining a single logical consumer identity across deployments, use a stable identity; if intentionally building a new projection, use a dedicated namespace and isolate side effects.

Do not use serialization-dependent payload hashes as cross-version dedup keys if serialization can change. Event IDs and contract identities should be independent of payload formatting.

## 15. Observing and Measuring Deduplication Effectiveness

Monitor both delivery attempts and logical outcomes. A high duplicate rate might reflect normal retry/ACK behavior or operational issues; evaluate alongside consumer lag and processing results.

### Suggested Metrics

- Delivery attempts.
- Unique event IDs received.
- Dedup hits.
- Duplicate rate.
- New inbox records.
- Processing success/failure.
- In-progress age.
- ACK/offset commit latency.
- Retry count and backoff duration.
- Dead-letter count and oldest age.
- Inbox storage size and cleanup lag.
- Event-to-business-effect latency.
- Unresolved operation count.

Do not use event ID or transaction ID as metric labels if nearly every value is unique. Use logs/traces for detailed queries; keep metric labels to controlled-cardinality dimensions like consumer, event type, partition, or environment.

### Logs and Traces

Logs should record:
- Event ID and producer namespace.
- Consumer identity and instance.
- Delivery attempt.
- Inbox outcome: inserted, duplicate, conflict, in-progress.
- Transaction outcome.
- ACK/offset result.
- Correlation/trace ID.
- Error class and retry decision.

Do not log entire sensitive payloads. Keep a payload reference or suitable hash for investigation.

### Evaluating Goodput

Count unique validly processed events, not delivery attempts. Compare:
- Total delivery attempts.
- Unique logical events.
- Business effects committed.
- Duplicate effects detected.
- Unresolved events.

If attempt throughput rises while unique verified completions stay flat, the system may be spending capacity on duplicates or retries.

## 16. Consumer Deduplication Test Matrix

Each test case must define the event ID, prior state, fault point, delivery count, and final business invariants.

| Scenario | How to Induce | Expected Outcome |
|---|---|---|
| Initial delivery | Send a new event | One inbox record and one business effect |
| Redelivery after commit | Crash before ACK | Next delivery sees duplicate, no repeated effect |
| Lost ACK | Drop ACK response | Broker redelivers; dedup identifies it |
| Crash before commit | Stop process before transaction commits | No partial marker/effect; event is retried |
| Crash mid-transaction | Kill connection or process before commit | Transaction rolls back or reaches deterministic state |
| Concurrent duplicates | Two workers receive the same event | Unique constraint/transaction prevents double effect |
| Same Event ID, different payload | Resend ID with altered payload | Conflict detected and quarantined |
| Dedup store unavailable | Fail the datastore | Does not bypass checks and create unsafe effects |
| Lease expiry | Hold worker longer than lease | Old worker cannot commit after losing ownership |
| Rebalance | Reassign partition mid-processing | Safe redelivery and accurate offset |
| DLQ replay | Resend quarantined event | Clear replay flow, no duplicate side effects |
| Retention expiry | Replay after TTL | Behavior defined and protected per policy |
| Out-of-order | Send newer version before older version | Version/state guard prevents backward overwrite |
| Schema upgrade | Replay old event to new consumer | Stable and compatible dedup identity |
| External side effect | Crash after provider executes, before saving result | Downstream idempotency or reconciliation prevents repetition |

### Sample Test Case: Commit Succeeds but ACK Fails

**ID:** `CONS-DEDUPE-ACK-01`

**Objective:** Verify the consumer safely handles a scenario where the business transaction committed but the broker did not receive the ACK.

**Preconditions:**
- Stable event ID available.
- Inbox and business effect share the same database transaction.
- Ability to inject failure on the ACK path.
- Queries available to inspect business records and inbox.
- Logs/metrics capturing delivery attempts and dedup results.

**Execution:**
1. Send a new event.
2. Consumer inserts inbox key and performs business update.
3. Let the transaction commit successfully.
4. Drop the ACK or sever connection before the broker confirms.
5. Wait for the broker to redeliver the same event.
6. Consumer checks the inbox and detects a committed duplicate.
7. Consumer skips repeating the business update and ACKs the redelivery.
8. Reconcile business record, inbox record, and event ID.

**Pass Criteria:**
- One logical event produces only one business effect.
- Both inbox marker and business update exist after commit.
- Redelivery is logged as a duplicate.
- Subsequent ACK completes per broker semantics.
- No unresolved states or invariant violations.
- Evidence clearly shows two delivery attempts yet one valid effect.

## 17. Pass/Fail Criteria

An at-least-once consumer passes when:
- Delivering the same event ID multiple times produces no extra business effects.
- Dedup markers survive restarts and scale-outs.
- Markers and business updates share an appropriate transaction boundary.
- ACKs/offsets are committed only after guaranteed outcomes are durable.
- Concurrent duplicates are handled safely.
- Event IDs reused with differing payloads are detected.
- Retention covers retry and replay horizons.
- Ordering/version guards protect state transitions.
- External side effects have idempotency or reconciliation.
- Retries, poison messages, and DLQs have clear policies.
- Metrics distinguish delivery attempts from unique verified events.
- No missing, duplicate, or unresolved business effects exist outside criteria.

A duplicate delivery is not automatically a bug if it is recognized and creates no repeated effect. A message rejected per policy is also not automatically data loss if rejection status and handling ownership are clearly recorded. Critical failures are messages ACKed before business effects are durable, or duplicates producing unauthorized side effects.

## 18. Common Mistakes

**Assuming an at-least-once broker will not lose messages so consumers need no dedup.** Brokers only guarantee delivery semantics within their own boundaries; consumers can still create duplicate business effects.

**Deduplicating only via an in-memory cache.** Restarts or scale-outs erase state. Use a durable store and clearly scoped keys.

**Marking processed before business commit.** A crash between steps drops the effect on redelivery. Put the marker and effect in the same transaction where possible.

**ACKing before commit.** The broker may discard the message before data is persisted. ACK after guaranteed outcomes commit.

**Committing before ACK without idempotency.** ACKs can get lost and messages redelivered. Inbox/dedup must cover this window.

**Checking existence before inserting without atomicity.** Two concurrent workers can both see no record. Use unique constraints and transactions.

**Using event ID as business ID in all cases.** One business operation may emit multiple events; one event may produce multiple effects. Distinguish identities.

**Deleting dedup records too early.** Replays after TTL can recreate side effects. Retention must cover retry/replay horizons.

**Treating dedup as guaranteeing end-to-end exactly-once.** External APIs or multiple datastores may sit outside the transaction. Use idempotency, outbox/inbox, sagas, and reconciliation.

**Ignoring ordering.** Events with different IDs can still arrive out of order and overwrite newer state. Check aggregate versions and state transitions.

**Swallowing all duplicates without checking payloads.** Producers may misuse IDs. Check hashes/versions and route conflicts to investigation.

**Replaying DLQs without a procedure.** Replays can create repeated side effects or use incompatible schemas. Preserve identity, inspect state, and assign an owner.

## 19. Implementation and Testing Checklist

### Design

- [ ] At-least-once semantics and guarantee scope documented.
- [ ] Stable event ID generated by producer before publishing.
- [ ] Event identity and business identity distinguished.
- [ ] Dedup keys have explicit consumer/producer scopes.
- [ ] Inbox/dedup store is durable with unique constraints.
- [ ] Inbox marker and business effect share a transaction when possible.
- [ ] ACK/offset commit occurs only after guaranteed states are durable.
- [ ] External side effects have idempotency or reconciliation.
- [ ] Dedup retention covers retries, broker retention, and replay horizons.
- [ ] Ordering/versioning and schema evolution handled.
- [ ] Retries, poison messages, and DLQs have policies and owners.

### Testing

- [ ] Redelivery after commit but before ACK.
- [ ] Crashes before, during, and after transaction.
- [ ] Lost ACKs or failed offset commits.
- [ ] Concurrent duplicates across multiple workers/instances.
- [ ] Broker rebalances and lease/visibility timeouts.
- [ ] Dedup store errors or unavailability.
- [ ] Duplicate Event ID with different payload.
- [ ] DLQ replays and replays past retention windows.
- [ ] Out-of-order events and version regressions.
- [ ] Consumer rolling upgrades and schema evolution.
- [ ] External side effect timeouts after provider execution.
- [ ] Reconciliation confirms no missing, duplicate, or corrupted state.

### Evidence

- [ ] Experiment ID, Run ID, event ID, and correlation ID traceable.
- [ ] Delivery attempts and unique logical events measured separately.
- [ ] Inbox records and business records reconciled.
- [ ] Business effect counts match invariants.
- [ ] ACK/offset timelines saved.
- [ ] Retries, DLQs, and unresolved states reported.
- [ ] Dedup hits, conflicts, and storage health have metrics.
- [ ] Boundaries of the exactly-once scope clearly stated.
- [ ] Outcomes verified after restarts and replays.

Consumer deduplication is essential for safely handling messages when brokers deliver at least once. When event identities are stable, inbox markers and business effects are transactionally protected, ACKs occur only post-commit, and retries, replays, concurrency, and external side effects are tested, systems can withstand redeliveries while maintaining consistent business outcomes within defined guarantees.
