# Message Identifiers, Sequence Numbers, and Gap Detection

In realtime systems, messages may be resent after a timeout, arrive out of order due to parallel processing, or be interrupted when a connection drops. To detect duplicate messages and data gaps, an application needs an explicit identification contract.

Three concepts are often confused: **message ID**, **sequence number**, and **RSocket Stream ID**. A message ID identifies a specific message; a sequence number determines a message's position within a scoped sequence; a Stream ID only identifies an interaction within the scope of an RSocket connection. They solve different problems and cannot replace one another.

A reliable design must define the sequence scope, how sequence numbers are generated, how received state is stored, policies for duplicates and out-of-order messages, when ACKs are sent, and how to replay when a gap is detected. These decisions must align with business requirements for ordering, completeness, idempotency, and data retention.

## 1. Why Are Message IDs and Sequence Numbers Needed?

Suppose a producer emits order status events:

~~~text
101: ORDER_CREATED
102: PAYMENT_CONFIRMED
103: ORDER_PACKED
104: ORDER_SHIPPED
~~~

If the connection is interrupted after event 102, the consumer may have received only 101 and 102 before reconnecting. If the producer replays event 102 and continues with 103, the consumer needs to know:

- Has event 102 already been processed?
- Is event 103 the valid next event?
- If 104 arrives before 103, is it out of order or was event 103 lost?
- If 103 does not arrive within a timeframe, should replay be requested or a fresh snapshot fetched?
- When the consumer ACKs, is it confirming receipt of bytes, receipt of the message, or business commit?

Relying solely on arrival time or Stream ID cannot answer these questions reliably. Message IDs support identification and deduplication; sequence numbers support ordering and gap detection.

## 2. Distinguishing Types of Identifiers

| Value | Purpose | Scope | Can detect gaps? |
|---|---|---|---|
| Message ID | Identifies a specific message | System-wide or producer namespace | No, an ID alone conveys no ordering |
| Sequence number | Position in an event stream | Producer, partition, entity, or subscription | Yes, if the sequence is defined to be contiguous |
| RSocket Stream ID | Identifies an active interaction | Single RSocket connection/session | No, not a business sequence number |
| Correlation ID | Links a request with responses/logs | Processing flow or distributed trace | No |
| Causation ID | Indicates which message caused the current message | Relationship between messages | No |
| Cursor/offset | Read position in a log or data source | A partition or subscription | Yes, per source semantics |

For example, a business payload may contain:

~~~java
public record EventEnvelope(
    String messageId,
    String producerId,
    String partitionKey,
    String epoch,
    long sequence,
    String eventType,
    String schemaVersion,
    Instant occurredAt,
    String correlationId,
    String causationId,
    String payloadHash,
    JsonNode payload
) {}
~~~

Meanings:

- messageId stays unchanged across all retries of the same event.
- producerId identifies the emitting source.
- partitionKey identifies the ordered stream, such as orderId or deviceId.
- epoch distinguishes sequence generations when a producer resets or a partition is recreated.
- sequence is the order number within the partition and epoch.
- eventType/schemaVersion help the consumer interpret the payload.
- occurredAt is for time observation, not a replacement for sequence.
- correlationId and causationId support tracing and causal relationships.

## 3. Message ID: Identifying a Unique Message

A message ID should be generated once when the message is formed and kept constant across all resends. UUID or ULID are common choices:

~~~java
String messageId = UUID.randomUUID().toString();
~~~

ULID has a time component that provides approximate creation-time sorting, but ULID ordering should not replace business sequence numbers. Clocks across machines can drift and multiple messages can be created simultaneously.

A good message ID must:

- Be sufficiently unique within the scope the consumer uses for deduplication.
- Remain unchanged during retries or replays.
- Never be reused for different content.
- Be storable as an idempotency key.
- Carry a namespace or producer identity if the system needs to verify the sender.

Do not generate a new message ID on each retry. If the same business event is resent with a new ID, the consumer cannot recognize it as a duplicate of the earlier message.

If a business command is intentionally re-issued as a new command, it needs a new ID; if merely retransmitting the same command because it is uncertain whether the previous attempt succeeded, the original ID must be preserved.

## 4. Sequence Number: Ordering Within a Defined Scope

A sequence number is a monotonically increasing number within a stream. It is meaningful only when you know which stream and scope it belongs to.

For example:

~~~text
device-A / epoch-3:  1, 2, 3, 4, 5, ...
device-B / epoch-3:  1, 2, 3, 4, 5, ...
order-1001 / epoch-1: 1, 2, 3, ...
order-1002 / epoch-1: 1, 2, 3, ...
~~~

A single global sequence across the entire system is not strictly required. Per-partition sequences usually scale better and enable parallel processing across partitions.

A stream key can be:

~~~text
(producerId, partitionKey, epoch)
~~~

The consumer compares sequences only within the same key. Sequence 12 of device-A has no ordering relationship with sequence 12 of device-B.

### Choosing a partition key

Choose the partition key based on the unit requiring ordering:

- orderId if events of the same order must be ordered.
- deviceId if commands and states of the same device must be ordered.
- accountId if balance changes need to be serialized per account.
- tenantId if business logic requires tenant-wide ordering, though this can create hot partitions.

Partitions that are too coarse cause contention and limit parallelism; partitions that are too fine can lose business-required ordering. Choose according to domain invariants.

## 5. Generating Sequences Safely with Multiple Producers

If only one producer writes to a partition, sequences can be incremented sequentially in memory or storage. When multiple instances emit events for one partition, a consistent numbering mechanism is needed.

Common approaches:

- A single leader/owner per partition.
- An atomically updated counter in the database.
- Offsets assigned by a durable log/broker per partition.
- A sequencer service managing ordering for a business key.

Do not use a separate `AtomicLong` variable inside each instance if multiple instances emit for the same partition. Each instance would maintain its own number series and produce duplicate or non-contiguous sequences.

### Tying sequences to business commits

If consumers use sequences to detect gaps, sequences should reflect the order of committed and published events. Avoid allocating a sequence in one operation and letting the transaction roll back while the sequence remains consumed, if the consumer interprets every missing number as a lost event.

A common pattern is transactional outbox:

1. Within the same business transaction, update domain data.
2. Allocate the sequence for the partition via a locked/atomic operation.
3. Write the outbox event with that message ID and sequence.
4. Commit the transaction.
5. Publisher reads the outbox and sends the event to the RSocket consumer.
6. Retries resend the same event with the same ID and sequence.

Database sequences can have gaps due to rollbacks or sequence caching. In that case, do not assume every numeric gap is a lost event. Use offsets with contiguous semantics per partition, or state explicitly that sequences are strictly increasing without guaranteeing zero skipped numbers.

## 6. Epoch and Sequence Resets

Sequences may have to restart when a producer is replaced, a partition is recreated, or state is restored from a snapshot. Using sequences alone, the consumer could confuse a new event sequence 1 with an old event sequence 1.

Epoch (generation) solves this problem:

~~~text
producer-7 / device-A / epoch-12 / sequence 100
producer-7 / device-A / epoch-13 / sequence 1
~~~

The consumer compares sequences only when the epoch matches. When the epoch changes, generation transition rules must be defined:

- The new epoch is published or authenticated.
- The consumer receives an initial snapshot/checkpoint for the new epoch.
- Late-arriving events from old epochs are recognized and handled per policy.
- Never automatically accept an arbitrary epoch sent by a client if that could allow resetting sequences to bypass deduplication.

If sequences use 64-bit integers, overflow risk is very low in most applications, yet behavior should still be defined. Never let a `long` increment silently wrap around; move to a new epoch or reject upon reaching the limit.

## 7. RSocket Stream ID Is Not a Business Sequence

RSocket assigns a Stream ID to each interaction on a connection. This ID helps the protocol match frames to the right active request/stream.

Stream ID:

- Is meaningful only within a single connection/session.
- Is used to distinguish concurrent interactions.
- Can be reassigned on a different connection.
- Does not represent domain event ordering.
- Is neither a message ID nor a durable cursor.

For example, a request-stream with Stream ID 5 can emit thousands of payloads. Each payload still needs its own message ID or sequence if the business logic requires deduplication or gap detection.

After a reconnect, a new interaction may have a different Stream ID. Do not use Stream ID as a key for history storage, idempotency keys, or sequence checkpoints.

## 8. Detecting Duplicates Using Message ID

The consumer should retain processed message IDs for a window appropriate to the retry/replay window. When receiving the same ID again:

- If content and sequence match, treat as duplicate and skip repeating side effects.
- If the ID matches but the payload hash differs, treat as a conflict or producer bug.
- If the ID does not exist yet but the sequence was already processed, check whether this is a duplicate assigned a new ID or a contract violation.

Payload hashes should be computed over a canonicalized representation of the business content and key identifying fields. If the same JSON is serialized with different property orders, hashing raw bytes can differ despite identical logical data; choose clear canonicalization rules.

Deduplication must execute atomically with business side effects. Checking the ID first and then processing without a transaction/unique constraint still allows two concurrently arriving copies to pass the check together.

Example inbox table structure:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name   VARCHAR(100) NOT NULL,
    producer_id     VARCHAR(100) NOT NULL,
    message_id      VARCHAR(100) NOT NULL,
    partition_key   VARCHAR(200) NOT NULL,
    epoch           VARCHAR(100) NOT NULL,
    sequence_no     BIGINT NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, producer_id, message_id),
    UNIQUE (consumer_name, producer_id, partition_key, epoch, sequence_no)
);
~~~

The primary key prevents a producer's message ID from being processed twice. The unique constraint on producer/partition/epoch/sequence catches two messages with different IDs claiming the same position in the stream. If message IDs are guaranteed globally unique, a simpler primary key can be chosen; match the schema key scope to the identification contract.

The inbox table must be retained long enough to cover the window in which producers may retry or the system may replay. Purging dedup records too early will cause old events to be reprocessed.

## 9. Gap Detection and Out-of-Order Events

Suppose a consumer is expecting sequence 21:

~~~text
Receive 21 -> process normally
Receive 22 -> process normally
Receive 24 -> missing 23, gap detected
Receive 23 -> process 23, then 24 can be processed
~~~

When receiving a sequence greater than the expected sequence, you cannot immediately conclude the event was lost. That event might be delayed on the network, sitting in a queue, or processed in parallel. Initially this is **out-of-order**; a gap only becomes confirmed data loss after further evidence, a timeout, or a response from the source.

A consumer can maintain a reorder buffer:

- expectedSequence: next sequence to process.
- pending: events that arrived early while an earlier event is still missing.
- maxReorderWindow: maximum distance allowed to wait.
- gapTimeout: duration to wait for a missing event before requesting replay or falling back to a snapshot.

~~~mermaid
flowchart TD
    A[Receive event] --> B{Message ID already processed?}
    B -->|Yes| C[Duplicate: skip side effect]
    B -->|No| D{Sequence vs expected}
    D -->|Less than| E[Stale or duplicate: check inbox]
    D -->|Equal| F[Commit next event]
    F --> G[Increment expected and drain pending]
    D -->|Greater than| H[Store in reorder buffer]
    H --> I[Mark gap and wait]
    I --> J{Gap filled?}
    J -->|Yes| F
    J -->|Timeout / window exceeded| K[Request replay or snapshot]
~~~

Do not process sequence 24 before 23 if business logic requires strict ordering. For state data where intermediate updates can be skipped, a latest-state policy may be chosen provided skipping is proven not to violate invariants.

## 10. SequenceTracker Logic Example

The example below illustrates decision logic upon receiving an event. In a real system, the pending buffer, expected sequence, and commit operations must be managed synchronously or persisted durably per partition; do not use an in-memory object as the source of truth across restarts.

~~~java
enum ReceiveDecision {
    READY_TO_COMMIT,
    DUPLICATE_OR_STALE,
    BUFFERED_GAP,
    CONFLICT,
    RESYNC_REQUIRED
}

final class SequenceTracker {

    private final int maxPending;
    private long expectedSequence;
    private final NavigableMap<Long, EventEnvelope> pending =
        new TreeMap<>();

    SequenceTracker(long firstExpectedSequence, int maxPending) {
        this.expectedSequence = firstExpectedSequence;
        this.maxPending = maxPending;
    }

    synchronized ReceiveDecision accept(EventEnvelope event) {
        long sequence = event.sequence();

        if (sequence < 0) {
            return ReceiveDecision.CONFLICT;
        }

        if (sequence < expectedSequence) {
            return ReceiveDecision.DUPLICATE_OR_STALE;
        }

        if (sequence == expectedSequence) {
            return ReceiveDecision.READY_TO_COMMIT;
        }

        EventEnvelope previous = pending.get(sequence);

        if (previous != null) {
            if (!previous.messageId().equals(event.messageId())
                    || !previous.payloadHash().equals(event.payloadHash())) {
                return ReceiveDecision.CONFLICT;
            }
            return ReceiveDecision.BUFFERED_GAP;
        }

        if (sequence - expectedSequence > maxPending
                || pending.size() >= maxPending) {
            return ReceiveDecision.RESYNC_REQUIRED;
        }

        pending.put(sequence, event);

        return ReceiveDecision.BUFFERED_GAP;
    }

    synchronized Optional<EventEnvelope> nextPending() {
        return Optional.ofNullable(
            pending.get(expectedSequence));
    }

    synchronized void markCommitted(long sequence) {
        if (sequence != expectedSequence) {
            throw new IllegalStateException(
                "Unexpected committed sequence: " + sequence);
        }

        expectedSequence++;
        pending.remove(sequence);
    }
}
~~~

This is an illustrative skeleton, not a complete consumer. `firstExpectedSequence` must be loaded from the committed checkpoint plus one; if no checkpoint exists yet, obtain the starting value from the producer contract or snapshot. A production flow must:

1. Verify message ID and payload hash.
2. Verify partitionKey and epoch before comparing sequences.
3. Commit the inbox record and business side effect in the same transaction if possible.
4. Call `markCommitted` only after commit succeeds.
5. Then drain events with the next sequences from pending.
6. If the process crashes, restore expected sequence from the durable checkpoint.
7. Drive a gap timer/replay policy outside the tracker, never letting the pending buffer grow unbounded.

If two threads handle the same partition, serialize per partition or use storage-level transactions/locking. `synchronized` in the example only protects a single JVM instance, not synchronization across replicas.

## 11. Determining Whether a Gap Is Real or Just a Late Event

Receiving sequence 105 while expecting 103 can have multiple causes:

- Events 103 and 104 are simply delayed.
- The publisher emitted concurrently and events completed out of order.
- A broker distributed from multiple partitions.
- The consumer filtered one event type while sequences were assigned across all events.
- The producer crashed after allocating the sequence but before publishing.
- The event was lost or evicted from retention.
- The consumer moved to a new epoch and received a late event from the old epoch.

Before reporting data loss, check:

- Do the sequences share the same producer, partition, and epoch?
- Does the subscription receive every event within the sequence scope?
- Does the source guarantee publish ordering?
- Was a reasonable reorder window allowed?
- Are missing events still within retention?
- Is there a snapshot or replacement checkpoint available?

If a subscription only receives event type A while sequences are numbered across A, B, and C, missing numbers may be filtered B/C events by design. In that case, you need a subscription-specific sequence or a cursor with source-log semantics.

## 12. Reorder Window and Gap Timeout

Do not request a replay the instant you receive a sequence greater than expected. Networks and parallel processing can cause short-lived reordering.

A policy can include:

- **Reorder window:** maximum sequence distance or bytes held while waiting.
- **Gap timeout:** duration to wait for a missing event.
- **Max pending count:** limit on number of waiting events.
- **Max pending bytes:** limit on total bytes in the reorder buffer.
- **Retry limit:** number of replay request attempts.
- **Resync policy:** snapshot or checkpoint reset when replay is not possible.

For example:

~~~text
expected = 103
receive 105 -> buffer 105, gap [103..104]
receive 104 -> buffer 104, still waiting for 103
receive 103 -> commit 103, drain 104, drain 105
~~~

If 103 does not arrive within the allowed time, the consumer sends a `ReplayRequest` starting from sequence 103. If the source confirms 103 is no longer in retention, the consumer must fetch a fresh snapshot and resume from the snapshot's checkpoint.

Timeouts must be based on the system's p99 latency and SLA, not picked arbitrarily. Too short causes unnecessary replays; too long stalls newer data too long.

## 13. ACK: Received, Processed, and Committed Are Three Different Levels

The word ACK can carry multiple meanings. A system must define precisely what an ACK confirms:

| ACK type | Meaning | Can the event be evicted from durable log? |
|---|---|---|
| Received ACK | Consumer received the message | Usually no, since processing is not confirmed |
| Accepted ACK | Consumer accepted into a durable queue | Possible depending on storage/replication policy |
| Processed ACK | Handler finished processing | Only if processing is durable |
| Committed ACK | Side effects and checkpoint committed | Checkpoint can advance per agreed semantics |

For critical events, ACKs should be sent after business side effects and checkpoints commit. If ACKed before commit and the process crashes, the producer might delete the event while the consumer never saved the result.

### Cumulative ACK

A cumulative ACK confirms that all sequences up to a value have been processed contiguously. If a consumer processed 101 and 102, is waiting for 103, and then receives 104, the highest contiguous committed sequence remains 102, not 104.

It can send:

~~~java
public record EventAck(
    String partitionKey,
    String epoch,
    long highestContiguousSequence,
    String consumerId
) {}
~~~

When processing out-of-order, selective ACKs/ranges can report which sequences are present without yet filling the gap. However, the producer may purge data only according to safe rules, typically based on the contiguous checkpoint.

## 14. Delivery Semantics: At-Most-Once, At-Least-Once, and Effectively-Once

Message IDs, sequences, and ACKs enable duplicate detection and recovery, but do not by themselves create end-to-end exactly-once.

- **At-most-once:** do not resend after an unclear outcome; messages may be lost.
- **At-least-once:** retry/replay until ACKed; consumers may receive duplicates.
- **Effectively-once:** at-least-once combined with deduplication and idempotent/transactional side effects so observed outcomes behave as once-only within the controlled system scope.

Do not promise exactly-once merely because message IDs exist. When sending emails, calling external APIs, or controlling devices, side effects may not share a transaction with the inbox database. Downstream idempotency keys or reconciliation workflows are needed.

## 15. Persisting Inbox and Checkpoint Atomically

A durable consumer typically persists:

- Inbox: received/processed message IDs and payload hashes.
- Checkpoint: highest contiguous committed sequence per partition/epoch.
- Pending/reorder: early-arriving events that cannot yet be processed in order.
- Domain state: updated business results.

A transaction can perform:

~~~text
BEGIN
  INSERT inbox(message_id, partition, epoch, sequence)
    -- unique constraint blocks duplicates
  APPLY domain change
  UPDATE checkpoint
    SET last_contiguous_sequence = next_sequence
COMMIT
ACK highest contiguous sequence
~~~

If the inbox insert hits a duplicate key, read the existing state and do not rerun the side effect. If the domain update fails, the transaction rolls back both inbox and checkpoint so the event can be retried.

For downstream systems that do not share a transaction, use inbox/outbox, idempotency keys, or sagas/reconciliation. Never advance the checkpoint before critical side effects are confirmed.

## 16. Combining Message ID and Sequence in RSocket

RSocket offers different interaction models; message ID and sequence should be carried in payload or metadata per the application contract.

### Request-response for publish and ACK

~~~java
@MessageMapping("events.publish")
public Mono<EventAck> publish(
        @Payload EventEnvelope event) {
    return eventService.acceptAndCommit(event);
}
~~~

Client:

~~~java
Mono<EventAck> ack = requester
    .route("events.publish")
    .data(event)
    .retrieveMono(EventAck.class);
~~~

The response should distinguish accepted vs. committed. Do not return a committed ACK if the event has only been placed in RAM.

### Request-stream for replay/subscription

~~~java
@MessageMapping("events.subscribe")
public Flux<EventEnvelope> subscribe(
        @Payload SubscriptionRequest request) {
    return eventLog.readFrom(
        request.partitionKey(),
        request.epoch(),
        request.afterSequence());
}
~~~

The consumer can reopen the stream from the last committed sequence. If events have passed retention, the server should return a status indicating snapshot/resync is needed instead of silently starting from the newest event.

### Fire-and-forget

~~~java
Mono<Void> sent = requester
    .route("events.ingest")
    .data(event)
    .send();
~~~

`send()` is not an application ACK. If the producer needs confirmation that the event committed, use request-response or a separate ACK channel carrying the matching message ID/sequence.

### Request-channel

In a channel, each incoming command/event still needs its own ID and sequence if deduplication or gap detection is needed. The response stream can return ACKs per command, and each ACK must specify the message ID/sequence it confirms.

## 17. Distinguishing RSocket Resumption from Application Replay

RSocket Resumption supports restoring a session after an interruption within the bounds of protocol state and buffers. This mechanism can resume frame exchange without the application rebuilding every interaction manually.

However, resumption does not replace:

- Durable message IDs.
- Business sequences.
- Inbox deduplication.
- Commit ACKs.
- Event log read cursors.
- Snapshot/resync after retention expiration.

Protocol resume has no inherent knowledge of whether the consumer committed its database or executed an external side effect. If the server sent frames and the client crashed before committing, the application still needs retry/dedup rules. Therefore, separate **transport/session recovery** from **business progress recovery**.

## 18. Snapshot and Resynchronization When Gaps Cannot Be Replayed

If missing events have exceeded retention, replaying from an old sequence may no longer be feasible. The consumer must obtain a consistent snapshot along with an accompanying checkpoint.

Workflow:

1. Consumer detects a gap beyond retention or replay returns cursor expired.
2. Consumer requests a snapshot for the exact partition/epoch.
3. Server produces a snapshot at a consistent sequence S.
4. Consumer replaces local state with the snapshot.
5. Consumer persists checkpoint S in the same transaction as the state.
6. Consumer opens the stream from sequence S + 1.
7. Late events from earlier sequences are recognized per checkpoint and dedup policy.

The snapshot and checkpoint must reflect the exact same consistency point. If the snapshot reflects state at S while the checkpoint records S+3, the consumer will skip events S+1 through S+3. If the checkpoint is lower than the snapshot, already-applied events may be replayed; this requires idempotency.

## 19. Observability and Testing Gap Detection

Metrics to have:

- Duplicate count per consumer and partition.
- Gap detected count and gap duration.
- Out-of-order event count.
- Reorder buffer size by element count and bytes.
- Replay requests/successes/failures.
- Cursor lag relative to producer head.
- Highest contiguous committed sequence.
- Conflicting events with the same sequence but different message IDs.
- Snapshot/resync counts.
- Latency from publish to commit ACK.

Test scenarios:

| Scenario | Expected outcome |
|---|---|
| Receive contiguous sequences | Sequential commits, checkpoint advances |
| Receive duplicate message ID | Side effect not executed twice |
| Same ID with different payload hash | Report conflict |
| Two IDs claiming same sequence in one partition/epoch | Detect producer conflict |
| Out-of-order sequences within reorder window | Buffer and drain in order |
| Unfilled gap | Trigger replay after timeout |
| Gap beyond retention | Snapshot/resync |
| Late event from old epoch | Not mixed with new epoch sequences |
| Crash after domain commit but before ACK | Retry is deduplicated |
| Crash before transaction commit | Event is retried and processed |
| Multiple partitions | Independent sequences, no cross-comparison |
| Subscription filter drops some events | No false gaps if sequence scope is properly defined |
| Reconnect/resumption | Stream ID may change; message ID and checkpoint retain meaning |

Test concurrently across multiple consumers and replicas. Unit tests for `SequenceTracker` alone are not enough to verify inbox/checkpoint transactions or replay over the RSocket transport.

## 20. Design Checklist

- Message ID is unique and unchanged across retries.
- Sequence number increases within a defined partition scope.
- Include producerId, partitionKey, and epoch when source/generation distinction is needed.
- Never use timestamps or RSocket Stream ID as business sequences.
- Allocate sequences and write outbox atomically via a transaction/atomic mechanism.
- Consumer persists inbox with a unique constraint and payload hash.
- Checkpoint advances strictly by the highest contiguous committed sequence.
- Out-of-order events are buffered within bounded item and byte limits.
- Gap timeout, replay window, and snapshot policy are defined.
- ACKs specify whether they mean received, accepted, processed, or committed.
- Side effects have idempotency or reconciliation.
- RSocket resumption is kept distinct from application replay.
- Metrics exist for duplicates, gaps, lag, replays, and resyncs.
- Tested for crashes, retries, reordering, epoch resets, and multiple partitions.

## 21. Conclusion

A message ID identifies a message and enables consumer deduplication on retry. A sequence number establishes order within a partition/epoch and enables detection of duplicates, out-of-order arrivals, and gaps. An RSocket Stream ID only identifies an interaction within a connection and cannot be used as a business identifier or checkpoint.

For reliable recovery, producers must preserve message IDs across retries and assign sequences within a clear scope; consumers must persist an inbox, process in order, update checkpoints after commit, and request replays when gaps do not fill on their own. When data passes retention, snapshot/resynchronization must pair with a consistent checkpoint.

RSocket provides transport, multiplexing, flow control, and resumption; the application remains responsible for designing idempotency, ACKs, sequences, cursors, and persistence per business needs. Separating these layers cleanly enables realtime systems to detect data loss, handle duplicate messages, and recover from interruptions in a verifiable manner.

References:
- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Resumption](https://rsocket.io/about/protocol/#resumption)
- [Reactive Streams Specification](https://www.reactive-streams.org/)
