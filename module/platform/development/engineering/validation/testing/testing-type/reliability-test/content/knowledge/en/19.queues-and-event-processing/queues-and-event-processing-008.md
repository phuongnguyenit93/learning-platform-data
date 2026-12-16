# Replaying Events Without Creating Duplicate Side Effects

In event-processing systems, replay is the act of reading and reprocessing an event that was already received or processed. Replay is useful for rebuilding projections, recovering consumers after incidents, reprocessing a data range, upgrading handler versions, or recovering from a dead-letter queue (DLQ). However, if handlers produce side effects—such as deducting inventory, recording payments, sending emails, or dispatching commands to other systems—replaying can execute the same business action multiple times.

The reliability goal is not to prevent every repeated message delivery. Brokers can redeliver after timeouts, consumers can crash after committing to the database yet before committing offsets, operators can rerun a partition, and two workers can process the same event concurrently. The goal is to make repeated processing business-safe: the same logical event creates no extra side effects beyond contract, data remains reconcilable, and replays can be paused, resumed, or rolled back within defined limits.

This lesson explains how to establish event identity, design idempotent handlers, use inbox/deduplication stores and transactional outboxes, manage offsets and ordering, control replays, integrate in Java, test crash windows, observe SLIs/SLOs, and prove recovery. Examples use standard terminology; exact broker APIs and semantics must be verified against the deployed version.

## 1. What Is Replay and Why Is It Needed?

Replay reintroduces one or more existing events into the processing flow so handlers run again. Replay sources can include:
- Broker retention or stored logs allowing consumers to re-read older offsets.
- DLQs after data errors or dependency outages are resolved.
- Event stores in event-sourced architectures.
- Archives/object storage holding event copies.
- Snapshots or exports built for migrations, backfills, and projection rebuilds.
- Operational tooling replaying by event ID, partition, time range, or business key.

Valid purposes:
- Rebuilding read models after fixing projection code.
- Recovering a consumer group after lost or corrupted offsets.
- Rerunning events that failed due to transient dependencies.
- Migrating data to new schemas or projection versions.
- Reconciling post-incident outcomes and compensating missed events.
- Verifying recovery from archival storage.

Replay requires an explicit scope and purpose. Unbounded replay can spike load across brokers, databases, and dependencies while re-triggering unwanted side effects. Before running, know which events will be read, which handlers will execute, which side effects might trigger, and how to abort safely.

## 2. Distinguishing Redelivery, Retry, and Replay

These terms are related yet distinct:

| Mechanism | Meaning | Example |
|---|---|---|
| Redelivery | Broker resends an unacknowledged/uncommitted message | Slow consumer disconnects before committing |
| Retry | Application re-attempts a failed processing step | Dependency call timed out |
| Replay | Intentionally re-reading historical events | Rebuilding a projection from offset zero |
| Reprocess | Running an updated handler over older events | Backfilling a newly added field |
| Compensation | Issuing a new business action to offset prior side effects | Refunding a cancelled transaction |

Redelivery stems from broker delivery semantics. Retries usually live inside handlers or middleware. Replays are typically driven by consumer configuration or operational tools. Compensation is not replay: it creates a new business action to address the effects of an earlier one.

Do not use the word replay to disguise ordinary retries. Record the exact operation type in logs and audit records so operators know whether an event arrived via organic redelivery or intentional replay.

## 3. Why Can Messages Be Processed Multiple Times?

In distributed systems, brokers and consumers generally cannot atomically commit an external database write alongside broker progress without dedicated coordination. A common failure window:

~~~text
Consumer receives event E
        |
        v
Handler writes DB successfully
        |
        | process crashes here
        v
Offset uncommitted / message unacked
        |
        v
Broker redelivers event E
        |
        v
Handler runs a second time
~~~

The database committed on the first run, yet the broker never received confirmation. Because the broker does not know the database transaction succeeded, the event may be redelivered.

The reverse window is equally dangerous: committing offsets before writing to the database lets a crash after commit skip the event permanently. Step ordering shapes the trade-off between duplicates and loss.

A common pattern is idempotent handling paired with committing offsets only after durable outcomes are recorded—achieving at-least-once delivery with idempotent effects. Never claim exactly-once solely because a broker offers transactions; define the exact transaction boundary and which external systems fall outside it.

## 4. Delivery Semantics and the Limits of Exactly-Once

Three common descriptions:

- **At-most-once:** events may be skipped, yet are not reprocessed per delivery mechanism. May suit non-critical telemetry, yet risky for data requiring preservation.
- **At-least-once:** events are not lost per broker contract, yet may be delivered multiple times. Handlers must tolerate duplicates.
- **Exactly-once:** an effect applies once within a defined boundary. That boundary may cover only broker transactions or a specific pipeline.

Exactly-once processing does not automatically span every side effect. For example, broker transactions can coordinate reading offsets and writing to output topics within the broker, yet cannot automatically make an HTTP call to a payment provider atomic with an offset commit.

Explicitly answer:
- Which events are guaranteed not to be lost?
- Where are duplicates eliminated?
- Which database transaction covers both dedup records and business updates?
- How are output events emitted?
- Do external APIs support idempotency keys?
- What happens if the process crashes between steps?
- How long are dedup records retained?

Without answers to these questions, an “exactly-once” claim has no operational meaning.

## 5. Identifying a Logical Event

Idempotency relies on recognizing repeated deliveries of the same event. Event IDs should stay stable across retries, redeliveries, archives, and replays.

An event envelope might contain:

~~~json
{
  "eventId": "evt-7f2a",
  "eventType": "InventoryReserved",
  "schemaVersion": 2,
  "aggregateId": "order-1042",
  "aggregateVersion": 18,
  "occurredAt": "2026-12-10T03:15:00Z",
  "producer": "order-service",
  "correlationId": "req-91b",
  "causationId": "cmd-88c",
  "payload": {
    "orderId": "order-1042",
    "sku": "SKU-17",
    "quantity": 2
  }
}
~~~

Meanings:
- `eventId`: unique logical event identity; never mint a new ID when retrying the same event.
- `eventType`: event type name.
- `schemaVersion`: schema version for consumer decoding.
- `aggregateId`: related business entity.
- `aggregateVersion`: event order within the aggregate if versioned.
- `occurredAt`: business occurrence timestamp, not necessarily broker ingestion time.
- `producer`: event source.
- `correlationId`: groups operations belonging to one journey.
- `causationId`: command or event that triggered this event.
- `payload`: business data.

Never use broker delivery tags, offsets, or message handles as global event IDs. Offsets usually hold meaning only within a single topic-partition and change when copied to another topic or replayed through a new pipeline.

If a producer generates a fresh event for every resend of the same command, deduplicating by event ID misses semantic equivalents. To prevent command-level duplicates, include a command ID or explicit business idempotency key.

## 6. Choosing the Right Idempotency Key

An idempotency key must represent the business unit the system commits to executing once. Depending on the domain, the key may be:
- Event ID when eliminating duplicate deliveries of the same event.
- Command ID when one command may yield multiple events yet must apply once.
- Payment operation ID for a single charge/refund.
- Order ID + operation type + version for a specific state transition.
- Aggregate ID + aggregate version when the event stream carries monotonic versions.
- External idempotency key sent to a provider.

Never pick a key merely because a field is convenient. For example, using `orderId` alone drops subsequent valid updates to that order; using timestamps generates different keys across replays of the same event.

Rules:
1. Key stays stable across retries and replays.
2. Keys do not collide across tenants, producers, or operation types.
3. Key reflects the exact scope of the side effect.
4. Key is queryable and reconcilable.
5. Key avoids unnecessary secrets or personal data.
6. Key is persisted durably throughout the deduplication horizon.

If one command legitimately spawns two distinct events, their event IDs differ while their shared command ID detects prior command completion. Clearly decide whether deduplication operates at the event or command level so valid secondary events are not dropped accidentally.

## 7. Idempotent Handlers

An idempotent handler yields equivalent business state whether the same logical event applies once or multiple times. That does not mean the handler never runs again; it means subsequent runs recognize prior processing and emit no duplicate side effects.

Processing pattern:

~~~text
receive event
    |
    v
validate envelope and event identity
    |
    v
begin database transaction
    |
    v
insert eventId into inbox/dedup table
    |
    +---- duplicate key? ---- yes ---> return prior outcome
    |
    no
    |
    v
apply business state transition
    |
    v
record output event / outbox row
    |
    v
commit database transaction
    |
    v
acknowledge / commit broker offset
~~~

Crucially, the inbox record and business state transition must share one database transaction when targeting the same database. If the dedup record commits separately first, a crash can mark the event processed while business changes never applied. If business updates commit first, redelivery can duplicate side effects.

For side effects outside the database, add protocols such as outbox, provider idempotency keys, or sagas/compensation. A database transaction cannot roll back a sent email or an HTTP request already executed by a partner.

## 8. Inbox Pattern and Deduplication Tables

The inbox pattern persists received/processed event identities in the same database as business mutations. A unique constraint acts as the final guard against two workers concurrently applying the event.

Example schema:

~~~sql
CREATE TABLE processed_event (
    consumer_name   VARCHAR(120) NOT NULL,
    event_id        VARCHAR(200) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    outcome_code    VARCHAR(40),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The key includes both consumer name and event ID because two independent consumers/projections may each need to process the same event once. Deduplicating globally by event ID alone would block Consumer B from handling an event Consumer A already processed.

Transaction flow:
1. Insert `(consumer_name, event_id)`.
2. On unique conflict, the event is already recorded for this consumer.
3. If insert succeeds, apply business updates.
4. Insert outputs into outbox if follow-up events are needed.
5. Commit everything in one transaction.

On duplicate key errors, do not treat every unique violation as a duplicate event. Inspect the specific constraint violated; violations on other constraints must surface as genuine errors.

## 9. Transactional Inbox with Java and SQL

Illustrative service example:

~~~java
@Transactional
public HandleResult handle(InventoryReserved event) {
    int inserted = inboxRepository.insertIfAbsent(
        "inventory-projection",
        event.eventId());

    if (inserted == 0) {
        return HandleResult.duplicate(event.eventId());
    }

    inventoryProjection.apply(event);
    outboxRepository.append(
        InventoryProjectionUpdated.from(event));

    return HandleResult.applied(event.eventId());
}
~~~

`insertIfAbsent` must rely on a database unique constraint and atomic statement such as `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL or equivalent. Never implement via `SELECT` followed by `INSERT` without unique constraints: two workers can both observe “absent” and both write.

Transaction annotations work only if the framework genuinely wraps inbox, business updates, and outbox in a single transaction; verify proxies/self-invocation, propagation, datasources, and transaction managers. Do not catch a unique-violation exception and continue inside the transaction if the database already marked it rollback-only.

## 10. Transactional Outbox to Prevent Duplicate or Lost Outputs

When a handler updates the database and needs to publish follow-up events, two separate operations open a failure window:
- DB commits while broker publish fails: state changed, yet follow-up event is never emitted.
- Broker publish succeeds while DB rolls back: downstream consumers receive an event for an uncommitted change.
- Publish succeeds yet process crashes before marking sent: publisher resends.

Transactional outbox writes business state and outbox rows in the same database transaction. A separate publisher reads unsent rows and publishes to the broker. If it publishes and crashes before marking sent, it may republish; downstream consumers still need idempotency.

~~~text
BEGIN DB TRANSACTION
  insert inbox(eventId)
  update business state
  insert outbox(outputEventId, payload)
COMMIT

Outbox publisher
  read pending row
  publish to broker
  mark row sent
~~~

Outbox ensures consistency between database commits and publish intent. It does not make broker publishing and updating the `sent` column atomic without distributed transactions. Hence both publisher and downstream must tolerate duplicates.

## 11. External Side Effects and Idempotency Keys

Sending emails, calling payment gateways, creating tickets, or invoking partner APIs are side effects outside database transactions. You cannot guarantee exactly-once solely via an inbox table in your own database.

Options:
- Provider supports idempotency keys: pass the identical key across all attempts for the same operation.
- Provider offers status lookup by external reference: before retrying, check whether it already completed.
- Use outbox to durably store provider-call intent, with workers executing and recording outcomes.
- Use sagas/compensation for multi-step workflows.
- Route side effects through an owned target service exposing idempotent endpoints.

Payment example:
- `paymentOperationId` serves as the idempotency key.
- Replayed events retain the exact same operation ID.
- Provider receives the identical key on every retry.
- On response timeout, query status by key before initiating a new operation.
- Persist provider reference and outcome in the database.
- Emit `PaymentCompleted` only after outcome verification.

Never generate a new idempotency key per retry. Never assume providers retain keys indefinitely; verify provider retention windows and duplicate-request semantics.

## 12. Atomicity and Crash Windows

Examine each crash point:

| Crash Point | Possible Remaining State | Protection Design |
|---|---|---|
| Before transaction starts | No changes | Broker redelivery |
| After inbox insert, before business update | Transaction rolls back if shared transaction | Retry event |
| After business update, before outbox insert | Shared transaction rolls back | Keep in same transaction |
| After DB commit, before offset commit | DB applied; broker redelivers | Inbox unique key |
| After outbox publish, before mark sent | Output may be republished | Output event ID and consumer dedup |
| After external API succeeds, before recording outcome | Provider executed; local state unknown | Provider idempotency key/lookup |
| After offset commit, before DB commit | Event may be dropped by consumer | Never commit offsets early |

Each crash test must verify durable state across broker, database, and provider. Asserting only that a handler throws an exception is insufficient; re-read state after restart and replay.

## 13. Committing Offsets and Acknowledging at the Right Time

In log brokers like Kafka, offsets track consumer group progress. In queue brokers, ACKs confirm individual messages. Controls differ, yet the core principle holds: acknowledge only after required durable outcomes are persisted.

Kafka:
- Disable auto-commit if handlers control commits after DB transactions.
- Commit offsets of processed records per consumer API semantics.
- Under parallel processing, never commit past earlier incomplete records in a partition.
- If offset commit fails after DB commit, redelivery is normal and inbox filters duplicates.
- During replay, use a dedicated consumer group or controlled offset procedure so production consumer positions are untouched.

Per-message ACK queues:
- ACK only after business transactions commit.
- If ACK is lost, broker may redeliver.
- Visibility timeout must cover processing duration or be renewed safely.
- Never ACK messages before persisting durable processing state.

Do not copy identical commit/ACK code blindly across brokers. Verify client library semantics, batch behavior, partition assignments, and rebalances.

## 14. Event Ordering and Aggregate Versions

Deduplication stops the same event from applying twice, yet does not solve out-of-order arrivals. Example:
- `OrderCreated` version 1.
- `OrderPaid` version 2.
- `OrderCancelled` version 3.

If version 3 arrives before version 2, a projection may drop or misapply transitions depending on domain rules. Replaying across multiple partitions or workers can disrupt global order.

Mitigations:
- Carry aggregate ID and aggregate version.
- Validate expected version before applying.
- Buffer or retry early events if predecessors are missing.
- Ignore stale events only when domain confirms the version already applied.
- Partition by aggregate key when per-partition ordering is needed.
- Run reconciliation jobs to detect gaps.

Do not order events solely by timestamp when producer clocks skew or multiple events share timestamps. Authoritative aggregate versions or sequences are generally more reliable.

## 15. Replaying a Projection Without Triggering Business Side Effects

Rebuilding a read model differs from replaying commands. Projections merely derive read views from event history. If one handler both updates projections and sends emails/charges payments, replaying projections can re-trigger side effects.

Separate cleanly:
- Projection handlers: update read models, search indexes, or caches.
- Domain command handlers: execute new commands.
- Integration handlers: send notifications or call external systems.
- Audit/reconciliation handlers: validate data and generate reports.

During rebuilds:
1. Create a new projection version or target table.
2. Use a dedicated consumer group/replay cursor.
3. Disable side effects outside rebuild scope.
4. Maintain schema mappings and event version compatibility.
5. Measure replay backlog and throughput.
6. Compare counts/checksums/business invariants against the current projection.
7. Cut over read traffic once validation passes.
8. Retain the old projection for rollback within a defined window.

Never disable security checks or deduplication merely for a backfill. If a new projection must catch live events alongside replay, design catch-up or dual-read/compare logic to avoid gaps between snapshot and live stream.

## 16. Scoped Replay and Governance Controls

A replay tool should constrain:
- Source topic/queue/event store.
- Target consumer or handler.
- Partition, offset range, event IDs, or time window.
- Tenant and aggregate scope.
- Event types and schema versions.
- Replay rate and concurrency.
- Permitted side effects.
- Replay run ID and operator.
- Run deadline, pause, resume, and abort.
- Audit record storage location.

By default, replays should support dry-run or validation mode: counting events, checking schemas, estimating throughput, and listing projected side effects before real execution.

Require explicit confirmation before replaying non-idempotent side effects. Enforce event-type allowlists, operation denylists, or read-only handler modes. Tools must clearly display target and scope before starting to avoid accidentally replaying the entire retention log.

## 17. Batched Replay, Checkpoints, and Resumption

Large replays require checkpoints to resume after failures without restarting from zero. Checkpoints can track:
- Partition + durably processed offset.
- Event sequence in an event store.
- Ordered event-ID cursor.
- Batch ID and per-item status.

A checkpoint must reflect committed outcomes, not merely read records. Persisting checkpoints before business commits risks skipping events on crash. Persisting after commits risks replaying a small slice on crash between steps; deduplication protects that overlap.

Each batch should:
1. Carry a batch ID and run ID.
2. Record start/end cursors.
3. Bound event count and duration.
4. Execute idempotently.
5. Save checkpoints after batch state commits.
6. Record counts of success, duplicate, skipped, failed, and unknown.
7. Support pause/resume from verified checkpoints.

Avoid a single global checkpoint across parallel partitions if it could advance past a lagging partition. Use per-partition checkpoints or a safe watermark model.

## 18. Backpressure and Replay Rate Limiting

Replays can exceed normal traffic because historical events are read rapidly while dependencies continue serving live traffic.

Controls:
- Maximum events per second.
- Maximum concurrent handlers.
- Batch size.
- Database connection pool budget.
- Broker fetch/publish rate.
- External API quotas.
- Queue lag and oldest event age.
- CPU, memory, disk I/O, and network.
- Error rates and retry budgets.

Ramp up gradually:
1. Measure baseline under live traffic alone.
2. Start replay at a low rate.
3. Monitor p95/p99, saturation, and backlog.
4. Step up in bounded increments.
5. Auto-pause when guardrails trip.
6. Resume once SLIs return to safe bounds.

Avoid synchronous burst retries when dependencies overload. Backoff with jitter and retry budgets prevent retry storms. Replays must yield capacity to live traffic when live traffic carries higher priority.

## 19. DLQs and Replaying Failed Messages

DLQs store messages that exceeded retry policies or failed the main flow. Before replaying a DLQ:
- Classify whether root cause is poison message, schema incompatibility, dependency outage, or handler bug.
- Confirm the root cause is fixed.
- Inspect payload and event identity.
- Preserve original event ID and business idempotency key.
- Check whether the message caused partial side effects before dead-lettering.
- Check ordering dependencies and preceding/subsequent events.
- Run a small pilot batch and inspect outcomes.

Never schedule automatic full-DLQ replays while root causes persist. Poison messages or invalid schemas will trigger failure loops. If payloads require edits, keep an audit trail linking original, modified, reason, operator, and event identity. Never silently alter historical events.

## 20. Event Sourcing and Projection Rebuilds

In event sourcing, the event log is historical truth; aggregate state is built by folding events in sequence. Replay is fundamental, yet still must preserve invariants.

Order aggregate example:
- `OrderCreated` opens aggregate.
- `ItemAdded` updates item list.
- `PaymentAuthorized` records payment state.
- `OrderShipped` transitions to shipped state.

When replaying:
- Apply events in sequence/version order.
- Use deterministic handlers whenever possible.
- Never call external APIs during projection rebuilds.
- Separate side effects from domain events into idempotent integration processes.
- Maintain event schema compatibility or clear upcasters.
- Compare final aggregate states against known snapshots/checksums.

A projection rebuilt multiple times from the same event log must produce equivalent business invariants, even if internal rebuild timestamps or metadata differ.

## 21. Schema Evolution and Historical Events

Replays may read events produced months earlier. Newer schemas may alter fields, enums, defaults, or semantics.

Rules:
- Maintain explicit schema versions.
- Preserve backward/forward compatibility per contract.
- Use upcasters or adapters where needed.
- Never reinterpret old fields under new semantics without migration.
- Test events missing optional fields or carrying retired enum values.
- Keep original payloads for audit when transforming.
- Verify serializers/deserializers match schema registry subjects and compatibility modes.

If an event cannot decode, do not skip silently. Log event ID, schema version, source cursor, and reason; route to quarantine/DLQ per policy for operator review.

## 22. Java: Event Model and Handler Results

Example Java record:

~~~java
public record DomainEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String aggregateId,
    long aggregateVersion,
    String correlationId,
    String causationId,
    Instant occurredAt,
    JsonNode payload
) {}
~~~

Handlers can return distinct outcomes:

~~~java
public enum HandleStatus {
    APPLIED,
    DUPLICATE,
    SKIPPED_BY_POLICY,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE
}

public record HandleResult(
    HandleStatus status,
    String eventId,
    String reason
) {}
~~~

Do not collapse applied, duplicate, and skipped into a single boolean success. Distinct statuses carry distinct operational meanings: duplicate is safe once dedup is verified, whereas skipped may require auditing or approval.

## 23. Java: Transactional Inbox and Business Updates

Example service:

~~~java
@Service
public class InventoryEventHandler {
    private final InboxRepository inbox;
    private final InventoryRepository inventory;
    private final OutboxRepository outbox;

    public InventoryEventHandler(
            InboxRepository inbox,
            InventoryRepository inventory,
            OutboxRepository outbox) {
        this.inbox = inbox;
        this.inventory = inventory;
        this.outbox = outbox;
    }

    @Transactional
    public HandleResult handle(DomainEvent event) {
        boolean firstDelivery = inbox.insertIfAbsent(
            "inventory-handler", event.eventId());

        if (!firstDelivery) {
            return new HandleResult(
                HandleStatus.DUPLICATE,
                event.eventId(),
                "event already committed");
        }

        inventory.applyReservation(event);
        outbox.append(
            InventoryUpdated.from(event));

        return new HandleResult(
            HandleStatus.APPLIED,
            event.eventId(),
            "committed");
    }
}
~~~

This code is illustrative; `insertIfAbsent` must rely on a database unique constraint. Inbox, inventory updates, and outbox appends must use the same transaction manager/database transaction. If one repository points to a separate datasource, a single annotation does not provide cross-datasource atomicity.

If `insertIfAbsent` throws a database error, do not ACK the message. If a duplicate is confirmed via unique key, ACK only after the transaction confirms the prior record committed. When the database is unavailable, never assume the event is a duplicate.

## 24. Java: Committing Offsets After Transactions

For Kafka consumers, auto-commit settings must match how handlers control offsets. Pseudocode:

~~~java
consumer.subscribe(List.of("inventory-events"));

while (running) {
    ConsumerRecords<String, DomainEvent> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, DomainEvent> record : records) {
        HandleResult result = handler.handle(record.value());

        if (result.status() == HandleStatus.RETRYABLE_FAILURE) {
            // Do not commit past unprocessed records.
            pausePartition(record.partition());
            scheduleRetry(record);
            break;
        }

        if (result.status() == HandleStatus.PERMANENT_FAILURE) {
            publishToDlq(record, result.reason());
            // Commit only after DLQ publish is durably confirmed.
        }
    }

    commitOnlyContiguousCompletedOffsets();
}
~~~

`pausePartition`, `scheduleRetry`, `publishToDlq`, and `commitOnlyContiguousCompletedOffsets` are illustrative pseudocode, not built-in Kafka APIs. Under parallel processing, track completion per partition and commit only contiguous completed offsets; never commit past an incomplete record.

For Kafka, transactional producers can atomically write output records and consumer offsets within Kafka transactions. This does not automatically include external databases or HTTP providers. When using broker transactions, verify isolation levels, fencing, transaction timeouts, rebalances, and error handling for your client version.

## 25. Handling Concurrent Duplicates

Two consumer instances may receive the same logical event due to rebalances, visibility timeouts, or overlapping replays. Deduplication must survive races:
- Unique constraints serve as the final arbiter.
- Transactions must enclose both deduplication and business state.
- Race losers read committed results or confirm duplicates.
- Lock timeouts/deadlocks must classify as retryable.
- Never use in-memory sets as sources of truth because restarts or scaling wipe state.
- Even with distributed locks, keep database/provider idempotency because locks can expire while old workers are still executing.

Test concurrency using barriers so two workers process one event simultaneously. Verify only one transaction applies the business mutation and final state is correct. Do not assert merely that one handler returns `DUPLICATE`; read database and outbox rows to confirm zero duplicate side effects.

## 26. Retention of Deduplication Records

Deleting deduplication records too early causes old replays to appear as new events. Retention must align with:
- Broker retention.
- Maximum time events may stay in DLQ.
- Archive/replay windows.
- Backup restoration horizons.
- Authorized backfill windows.
- Audit and domain regulations.

If replays can span years from an event store, a few days of inbox retention is insufficient. Some systems keep long-term dedup records; others use aggregate versions or domain-scoped idempotency ledgers. Compact tombstones can be separated from full payloads to save space.

Set cleanup policies:
- Define earliest replayable timestamp.
- Identify which events remain eligible for redelivery.
- Never purge records for unresolved operations.
- Delete in bounded batches while monitoring locks/I/O.
- Emit metrics for purged counts and retention watermarks.
- Test replaying an event older than retention to confirm behavior.

## 27. Compensation When Side Effects Already Occurred

Some actions cannot be undone via rerun or database rollback—for example, sent emails, shipped goods, charged cards, or delivered user notifications.

Compensation is a new business action:
- Double-charged payment: issue a refund linked to the excess payment operation.
- Duplicate reservation: cancel the extra reservation.
- Duplicate email: cannot be recalled; send a correction notice per policy if warranted.
- Incorrect downstream event emitted: emit a correction/compensation event referencing the original event.

Each compensation requires:
- Reference to the original event/operation.
- Its own stable idempotency key for the compensation.
- Conditional rules preventing double compensation.
- Audit trail and pending/completed/failed states.
- Reconciliation with authoritative systems.

Never trigger compensation automatically just because a consumer received a duplicate; verify actual side effects first. A deduplicated duplicate event requires no compensation.

## 28. Crash Window and Redelivery Testing

Reliability test suites should inject crashes at key boundaries:
1. Before inbox insert.
2. After inbox insert, before business update.
3. After business update, before commit.
4. After DB commit, before offset commit/ACK.
5. After outbox publish, before marking sent.
6. After external provider success, before recording local outcome.
7. Mid-way through a replay batch.
8. After checkpoint save, before publishing completion status.

At each point:
- Stop the process or inject an exception at the exact fault point.
- Restart the consumer.
- Let the broker redeliver or resume replay.
- Inspect inbox, business state, outbox, and provider state.
- Confirm duplicates are detected.
- Confirm no events were lost or side effects duplicated.
- Confirm offsets/checkpoints did not advance past uncommitted events.

Testing retry counts alone is insufficient. Inspect final state and full side-effect history.

## 29. Safe DLQ Replay Scenario

Suppose a batch of 100 events failed due to a dependency timeout that is now fixed:

1. Read DLQ metadata and classify failures.
2. Pick one representative event for a dry-run.
3. Verify event ID, schema, tenant, and idempotency key.
4. Query inbox and business state to determine if partial side effects already happened.
5. Replay one event with a new run ID while preserving the original event ID.
6. Verify the handler returns `APPLIED` or `DUPLICATE` appropriately.
7. Reconcile business state and outbox.
8. Scale batch size gradually with rate limits.
9. Pause if dependency latency/errors breach guardrails.
10. Finish batch, save checkpoints, and archive audit summary.

Never alter an event ID merely to bypass deduplication. If an event needs correction, emit a new correction event referencing the original and log an audit of the reason.

## 30. Projection Rebuild Scenario

Suppose the `OrderSummary` projection needs rebuilding after fixing status calculation logic:
- Create a new versioned projection table.
- Spin up a dedicated consumer group reading from the defined offset or event sequence.
- Handlers update only the projection and send no emails/payments.
- Retain event ID, aggregate ID, and version to catch duplicates/out-of-order events.
- Replay in batches with per-partition checkpoints.
- Measure throughput and lag.
- Compare aggregate counts, checksums, and invariants against the authoritative source.
- Catch up live events past the snapshot boundary.
- Cut over read traffic once validation passes.
- Keep the old projection for rollback within the defined window.

If the new projection consumes live events concurrently with replay, design cutover to avoid old events overwriting newer state. Replay up to a watermark and start live consumption right after it, or enforce version guards rejecting older events. Document the chosen mechanism and test races right at the cutover boundary.

## 31. Measuring SLIs/SLOs for Replay and Duplicate Protection

Useful SLIs:
- Logical events received and events applied.
- Duplicates detected per consumer and event type.
- Confirmed duplicate side effects.
- Event losses or sequence/version gaps.
- Handler success/failure and retry rates.
- DLQ inflow/outflow and oldest message age.
- Replay throughput and remaining backlog.
- Checkpoint age and checkpoint lag.
- Pending outbox count/oldest age.
- External provider idempotency conflicts.
- Database locks/deadlocks and transaction latency.
- Business reconciliation mismatches.
- Recovery time after replay or consumer restart.

High duplicate detection counts do not automatically signify bugs; redelivery can be normal. What must stay zero or within defined thresholds is duplicate side effects beyond contract. Define SLOs around business invariants rather than raw delivery counts.

Example delivery amplification factor:

\[
D = \frac{\text{Number of event deliveries}}{\text{Number of unique logical events}}
\]

This ratio measures redelivery/replay overhead, yet does not replace side-effect metrics. Compute over identical consumer, event type, and time-window scopes.

## 32. RTO/RPO and Recovery Evidence

RTO for a replay workflow is the time from consumer/projection disruption until processing returns to an agreed serviceable state. RPO depends on event sources and business state:
- Which events were durably stored?
- Which events have not yet applied?
- Were any events lost from replay sources?
- Did any side effects occur without recorded outcomes?
- Are there duplicates or UNKNOWN transactions needing reconciliation?

Evidence:
- Source range, partition/offset, or event sequence.
- Replay run ID, batch ID, and checkpoints.
- Pre/post event counts, duplicate counts, and failure counts.
- Inbox/outbox state.
- Business state and aggregate versions.
- External provider references and reconciliation outcomes.
- Consumer lag and projection freshness.
- Start, recovery, and completion timestamps.

Never treat zero backlog as sufficient. Consumers may have read every event while projections remain wrong or external side effects duplicated. Verify business invariants and target states.

## 33. Data Protection and Replay Auditing

Replays may reprocess personal data, payment records, or data deleted under privacy policies. Determine:
- Which event payloads may be stored in archives.
- Retention and legal holds.
- Who is authorized to replay which tenants or event types.
- Whether masking/tokenization is needed before replay.
- Audit logs recording who, when, reason, scope, and result.
- Expired or revoked secrets/credentials.
- Whether replay resurrects privacy-deleted data.

Never log full sensitive payloads into replay logs. Use event IDs, checksums, schema versions, and minimal metadata. If the domain uses tombstones or delete events, projection rebuilds must apply them in order and never restore policy-deleted records.

## 34. Operational Replay Procedure

Before running:
1. State goal and owner.
2. Define source, target handler, event range, and tenant scope.
3. Check schema compatibility and handler version.
4. Check inbox/dedup retention.
5. Identify permitted side effects and idempotency mechanisms.
6. Check dependency capacity and live traffic.
7. Set rate limits, concurrency, and pause/abort guardrails.
8. Save baseline metrics and audit metadata.

During execution:
1. Start with a small batch.
2. Verify event IDs and `APPLIED`/`DUPLICATE` results.
3. Watch lag, p95/p99, database pools, outbox, and DLQ.
4. Spot-check business invariants on samples.
5. Ramp speed in controlled steps.
6. Pause on guardrail breach.
7. Save checkpoints after outcomes commit.
8. Log all scope changes and operator actions.

After completion:
1. Confirm source range finished.
2. Reconcile event counts and aggregate versions.
3. Check duplicate side effects, missing events, and unknown outcomes.
4. Confirm outbox drained or pending rows have explanations.
5. Verify projection freshness and business journeys.
6. Stop replay workers, release resources, and archive audit report.
7. Retain checkpoints and artifacts sufficient for investigation or resumption.

## 35. PASS, FAIL, INCONCLUSIVE, and ABORTED

**PASS** when:
- Every event in scope has a determined outcome.
- Redeliveries/replays produce zero duplicate side effects outside contract.
- Inbox/dedup and business updates commit atomically within database scope.
- Offsets/checkpoints advance only after durable outcomes.
- Output events are protected by outbox and downstream idempotency.
- Ordering/versions and schemas are handled accurately.
- Replay meets throughput and recovery objectives.
- Reconciliation detects zero lost events or duplicate side effects.
- Auditing and cleanup are complete.

**FAIL** when:
- An event creates duplicate side effects.
- Events are skipped due to premature checkpoint/offset advancement.
- Dedup keys are unstable or retention is shorter than replay window.
- Handlers apply events out of order, corrupting aggregate state.
- Replay re-triggers unauthorized payments/emails/operations.
- Retries/replays overload dependencies or violate SLOs.
- Executed transactions cannot be reconciled.

**INCONCLUSIVE** when:
- Event IDs or logical operation keys cannot be identified.
- Pre/post state evidence is missing.
- External providers lack idempotency or lookups needed to determine outcomes.
- Replay sources are missing events or schemas fail to decode.
- Telemetry fails to separate duplicate deliveries from duplicate side effects.

**ABORTED** when operators or safety guards halt replay, target scope is wrong, or load exceeds limits. Save final checkpoint, committed event range, and remaining `UNKNOWN` side effects.

## 36. Pre-Merge Checklist

- [ ] Event IDs stay stable across retries, redeliveries, and replays.
- [ ] Business idempotency keys match exact operation scopes.
- [ ] Inbox/dedup uses unique constraints.
- [ ] Inbox, business updates, and outbox share one transaction in the same database.
- [ ] Offsets/ACKs commit only after durable outcomes.
- [ ] Parallel processing never commits past incomplete records.
- [ ] External providers use idempotency keys or reconciliation.
- [ ] Projection replays do not re-invoke business side effects.
- [ ] Aggregate versions/ordering are checked.
- [ ] Old schemas have compatibility/upcasters or clear quarantine rules.
- [ ] Dedup retention covers replay windows.
- [ ] Replays enforce scope, rate limits, checkpoints, pause, and abort.
- [ ] DLQ replays preserve event identity and audit trails.
- [ ] Crash-window tests re-read database, broker, and provider states.
- [ ] Concurrent duplicate tests prove only one business mutation occurs.
- [ ] SLIs track duplicate side effects, backlog, lag, and reconciliation.
- [ ] RTO/RPO evidence captures source range, checkpoints, and business state.
- [ ] Sensitive payloads/secrets are excluded from unnecessary logs.

Event replay is a vital recovery capability for event-driven systems, yet is safe only when event identities remain stable, handlers are idempotent, and side effects are guarded within proper transaction boundaries. Inbox/unique constraints protect database mutations; outboxes protect event publishing intent; idempotency keys and reconciliation protect external systems; checkpoints, offsets, and rate limits keep replays controllable. When tests deliberately trigger redeliveries, inject crashes across windows, run concurrent duplicates, and reconcile final state, teams can prove replays restore data without duplicating business effects.
