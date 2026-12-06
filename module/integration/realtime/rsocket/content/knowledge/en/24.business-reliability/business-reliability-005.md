# Application-Layer Acknowledgements, Checkpoints, and Data Replay

## Context: Receiving a Payload Does Not Mean Business Processing Is Complete

RSocket provides bidirectional and reactive communication. A server can open a request-stream to push events to a client; the client can simultaneously send request-responses back over the same connection to acknowledge processed events. This suits telemetry, device state synchronization, order notifications, data change streams, and workflows that must resume after connection interruptions.

However, a payload sent over the network is not necessarily durably processed by the application. A client might receive a payload into memory and crash before writing to its database. Or the client might commit the data while the ACK response is lost on its way back to the server. Upon reconnecting, the server needs to know where to replay from; the client needs to recognize already-processed events so it does not repeat side effects.

Three concepts solve this problem:

- **Acknowledgement (ACK):** the client notifies that it has processed an event up to a defined level, typically after committing the business outcome.
- **Checkpoint:** the durable position that the consumer confirms it has processed contiguously, usually a sequence or offset per partition.
- **Replay:** the server re-emits data starting from the saved checkpoint when the client resubscribes or recovers after an interruption.

This is an application-layer protocol. RSocket flow control, `REQUEST_N`, transport delivery, and session Resume assist data transfer, but do not automatically guarantee that the client's database committed. This lesson explains how to design ACKs, checkpoints, replay, deduplication, and testing so data is not lost when failures occur.

## 1. Distinguishing Flow Control, Transport Delivery, and Business ACK

A common mistake is treating the server's ability to send payloads or the client granting additional demand as business confirmation. These mechanisms serve different goals:

| Mechanism | Meaning | What it does not guarantee |
|---|---|---|
| RSocket REQUEST_N | Client allows server to send more payloads per demand | That the client stored or processed the payloads |
| PAYLOAD / response frame | Data transferred across an interaction | That business side effects committed |
| RSocket Resume | Restores session and exchanges needed frames within resume state | That the consumer committed events to its database |
| Application ACK | Consumer confirms per business contract | Does not create multi-system exactly-once by itself |
| Application checkpoint | Stores the position the consumer processed contiguously | Does not replace the event log or retention policy |

For example, a client sends `REQUEST_N(10)`. That means the client allows the server to emit up to 10 payloads according to current credits. It does not mean the client successfully processed the previous 10 events.

Likewise, when the server receives a transport or session signal indicating a frame was exchanged, the server cannot infer that the client wrote the data to its database. If that guarantee is needed, the client must send an application-layer ACK after completing the processing step required by the contract.

~~~mermaid
sequenceDiagram
    participant S as Event Server
    participant C as Consumer
    participant DB as Consumer Database
    S->>C: REQUEST_STREAM / PAYLOAD event 104
    C->>DB: Process and commit event 104
    DB-->>C: Commit succeeded
    C->>S: REQUEST_RESPONSE events.ack(offset=104)
    S->>S: Save checkpoint 104
    S-->>C: ACK_ACCEPTED
~~~

Order matters: the client commits processing first, then sends the ACK. If it sends the ACK first and crashes before committing, the server may skip an event that the client never processed.

## 2. Defining Data Units and Checkpoint Positions

Before designing ACKs, determine by which unit data is ordered. A system may emit events from multiple devices or multiple partitions. Sequences across two partitions cannot be compared directly.

An event envelope may include:

~~~java
public record EventEnvelope<T>(
    String eventId,
    String partition,
    long offset,
    int schemaVersion,
    Instant occurredAt,
    T data
) {}
~~~

Meaningful fields:

- **eventId:** stable identifier of the event, used for deduplication.
- **partition:** independent ordering scope, e.g., device ID or event log partition.
- **offset:** monotonically increasing position within the partition.
- **schemaVersion:** data structure version so the consumer decodes correctly.
- **occurredAt:** business occurrence timestamp; timestamps alone should not serve as checkpoints.
- **data:** business payload.

A checkpoint can be represented as:

~~~java
public record ConsumerCheckpoint(
    String consumerId,
    String partition,
    long committedOffset,
    Instant updatedAt
) {}
~~~

The checkpoint key should include both consumer and partition. If two independent consumers read the same event log, consumer A's checkpoint must not cause consumer B to skip data.

### Do not use one global offset across multiple partitions

Suppose partition `device-01` has processed up to offset 105, while `device-02` has only processed up to offset 98. Checkpoints must store two separate positions:

| Consumer | Partition | Checkpoint |
|---|---|---:|
| dashboard-ops | device-01 | 105 |
| dashboard-ops | device-02 | 98 |

You cannot take the maximum value 105 and treat every partition as processed through 105. That would skip unprocessed data on `device-02`.

If the source has multiple partitions, the subscription request can carry a set of checkpoints or the server can read stored checkpoints for the consumer. The server must verify that `consumerId` belongs to the current principal rather than trusting client-supplied values blindly.

### Offsets and sequences must follow clear conventions

If offsets start at 0, ACKing offset 104 can mean the consumer processed the event at offset 104. If the API uses `nextOffset`, 105 can mean the next event to read. Either convention works, provided they are never mixed.

In this lesson, ACK carries **committedOffset**, meaning the highest offset processed contiguously and durably. Upon resubscription, the server reads events with offsets greater than `committedOffset`.

If a consumer filters events from a log with global offsets, visible offsets may not be contiguous because some records were intentionally filtered out. In that case, the checkpoint must represent the log position scanned and evaluated, not solely the offset of the last event delivered to the handler. The event store needs to communicate scan completion boundaries to the consumer; do not treat every arithmetic gap as a lost event.

## 3. What Processing Level Should an ACK Confirm?

An ACK must carry specific semantics. It can be divided into levels:

| Confirmation level | What has the consumer done? | When to use |
|---|---|---|
| RECEIVED | Received payload into the application | Diagnostics or arrival latency tracking; insufficient for business reliability |
| VALIDATED | Checked schema and input rules | Pipelines with a dedicated validation stage |
| COMMITTED | Committed business changes and durable processing marker | Commonly used level to advance checkpoints |
| COMPLETED | Finished all external tasks per contract | Multi-step workflows requiring final outcome confirmation |

Do not use `ACK_RECEIVED` to purge events from retention if the consumer has only placed data into an in-memory queue. If the process crashes before the queue is persisted durably, the event can be lost.

For business synchronization flows, a `COMMITTED` ACK typically means:

1. The consumer validated the event.
2. The consumer applied the required changes.
3. The consumer persisted the event ID or idempotency record.
4. The consumer updated its local checkpoint in the same transaction if sharing a database.
5. After commit, the consumer sent the ACK back to the server.

An ACK should not be just a log message. It is part of the contract between producer and consumer.

### ACK responses need semantics too

The server returns `ACK_ACCEPTED` once the checkpoint is durably saved. If the server only received the request and has not yet committed the checkpoint, the response should not claim successful persistence.

For example:

~~~java
public record EventAck(
    String consumerId,
    String partition,
    long committedOffset,
    String eventId
) {}

public record AckResult(
    String status,
    long storedOffset
) {}
~~~

Duplicate ACKs for the same offset must be safe. If the server already saved offset 104 and the client resends ACK 104 because the previous response was lost, the server should return the stored result instead of treating it as an error that corrupts state.

## 4. Storing Checkpoints on Server and Consumer

In many systems, both the server and consumer must persist state:

- **Consumer local checkpoint:** indicates how far the consumer's business database has processed.
- **Server acknowledged checkpoint:** tells the producer/server where to start replaying from and can inform retention or subscription management.

The two checkpoints may diverge briefly. For instance, the consumer commits local offset 104, and then the ACK request is lost. The local checkpoint is 104 while the server still holds 103. On reconnect, the server replays event 104. The consumer sees the event was already committed and resends ACK 104.

This is normal behavior. The system must be designed to tolerate duplicate delivery.

### Server-side checkpoint table

A simple schema:

| Column | Meaning |
|---|---|
| consumer_id | Consumer or subscription identity |
| partition_id | Partition being read |
| committed_offset | Offset confirmed by the consumer |
| updated_at | Timestamp when checkpoint was updated |
| version | Version for optimistic locking if needed |

Create a unique constraint on `(consumer_id, partition_id)`. Updates need transactions or compare-and-set to prevent two concurrent ACK requests from overwriting the checkpoint out of order.

### Consumer-side processing table

The consumer can record processed event traces:

| Column | Meaning |
|---|---|
| consumer_id | Consumer owning the processing |
| event_id | Stable event ID |
| partition_id | Source partition |
| offset | Event position |
| processed_at | Commit timestamp |
| result_reference | Result reference if needed |

Place a unique constraint on `(consumer_id, event_id)` or a key fitting the business domain. If the event is resent, the consumer checks the processed trace, skips duplicate side effects, and can still resend the ACK.

## 5. Safe Processing Sequence: Commit First, ACK After

An at-least-once workflow typically follows this sequence:

~~~mermaid
flowchart TD
    A["Receive EventEnvelope"] --> B["Validate schema and permissions"]
    B --> C{"Event ID already processed?"}
    C -->|Processed| H["Do not repeat side effects"]
    C -->|No| D["Open local transaction"]
    D --> E["Apply business change"]
    E --> F["Save processed event and local checkpoint"]
    F --> G["Commit transaction"]
    G --> H
    H --> I["Send application ACK"]
    I --> J["Server commits checkpoint"]
    J --> K["ACK_ACCEPTED"]
~~~

The decisive point is that local commit must finish before sending the application ACK. If the ACK response is lost, the event may be replayed, and the consumer deduplicates via event ID.

### Idempotent consumer example

~~~java
@Service
class ReadingConsumer {

    private final ProcessedEventRepository processedEvents;
    private final ReadingRepository readings;
    private final LocalCheckpointRepository checkpoints;

    ReadingConsumer(
            ProcessedEventRepository processedEvents,
            ReadingRepository readings,
            LocalCheckpointRepository checkpoints) {
        this.processedEvents = processedEvents;
        this.readings = readings;
        this.checkpoints = checkpoints;
    }

    @Transactional
    public Mono<Void> processOnce(EventEnvelope<Reading> event) {
        return processedEvents.insertIfAbsent(
                "dashboard-ops",
                event.eventId(),
                event.partition(),
                event.offset()
            )
            .flatMap(inserted -> {
                if (!inserted) {
                    return Mono.empty();
                }

                return readings.apply(event.data())
                    .then(checkpoints.advance(
                        "dashboard-ops",
                        event.partition(),
                        event.offset()
                    ));
            });
    }
}
~~~

This is an outline for reactive repositories. `insertIfAbsent` must rely on a unique constraint or an atomic upsert statement. The transaction must cover the processed event marker, business change, and local checkpoint. If using Spring reactive transactions, the repository operations must participate in the same reactive transaction context; never mix blocking JDBC transactions with R2DBC and assume they commit atomically.

For an already-existing event, the consumer does not reapply side effects. Still, the consumer must verify that the event belongs to the same consumer and matches content/ID per contract. Never use an event ID that can be reused for a different payload.

## 6. Sending Application ACKs with `RSocketRequester`

The client receives a request-stream from the server and sends ACKs via a separate request-response on the same connection. Both interactions run concurrently because RSocket is bidirectional and supports multiple streams over one connection.

Client example:

~~~java
Flux<EventEnvelope<Reading>> events = requester
    .route("events.subscribe")
    .data(new SubscriptionRequest("dashboard-ops"))
    .retrieveFlux(
        new ParameterizedTypeReference<EventEnvelope<Reading>>() {}
    );

Flux<AckResult> acknowledgements = events.concatMap(event ->
    readingConsumer.processOnce(event)
        .then(Mono.defer(() ->
            requester.route("events.ack")
                .data(new EventAck(
                    "dashboard-ops",
                    event.partition(),
                    event.offset(),
                    event.eventId()
                ))
                .retrieveMono(AckResult.class)
        )),
    1
);
~~~

This snippet expresses the sequence:

1. Receive event from the request-stream.
2. Call `processOnce` and wait for the local transaction to complete.
3. Send request-response to route `events.ack`.
4. Wait for the server to return the ACK result.
5. Proceed to process the next item.

`concatMap` with prefetch 1 maintains sequential processing and bounds how many events are requested ahead. If higher throughput is needed, bounded parallel processing can be used, provided the checkpoint advances only across contiguously committed offsets. Do not use the highest offset that just completed if an earlier event is still processing.

In a real application, manage the subscription inside a lifecycle component, handle errors and reconnects, and handle disposal when the consumer stops. The example above illustrates the pipeline rather than a full reconnect supervisor.

## 7. Server Replay from Checkpoint

The server exposes a route to subscribe to the stream and a route to receive ACKs. A simple organization:

~~~java
@Controller
class EventStreamController {

    private final EventLog eventLog;
    private final CheckpointStore checkpointStore;
    private final AckService ackService;

    EventStreamController(
            EventLog eventLog,
            CheckpointStore checkpointStore,
            AckService ackService) {
        this.eventLog = eventLog;
        this.checkpointStore = checkpointStore;
        this.ackService = ackService;
    }

    @MessageMapping("events.subscribe")
    Flux<EventEnvelope<Reading>> subscribe(
            @Payload SubscriptionRequest request) {
        return checkpointStore.loadAll(request.consumerId())
            .flatMapMany(checkpoints ->
                eventLog.streamAfter(request.consumerId(), checkpoints)
            );
    }

    @MessageMapping("events.ack")
    Mono<AckResult> acknowledge(@Payload EventAck ack) {
        return ackService.acknowledge(ack);
    }
}
~~~

This is an illustrative skeleton. In a real implementation, the service must derive consumer identity from the authenticated `Authentication` and verify both event read permissions and checkpoint update permissions. Never trust `consumerId` in the payload if callers can tamper with it.

The server loads the saved checkpoints and asks the event log to emit events with offsets greater than the corresponding checkpoint. If the client did not send the final ACK, the server replays that event after reconnect.

### Avoiding gaps between replay and live stream

A subtle bug happens when the server finishes reading history and only afterward registers the live event listener:

1. Server reads history up to offset 200.
2. Event 201 is written to the log.
3. Server attaches the live listener afterward.
4. Event 201 is absent from the historical query and was emitted before the listener attached.

The client loses an event even though both replay and live stream appear to work.

The event source must provide a tail operation with a consistent boundary. One approach:

1. Read the partition's high-watermark `H`.
2. Replay events from `checkpoint + 1` to `H`.
3. Continue reading from `H + 1` on the same log or change feed without gaps.

If the event store provides an atomic subscribe-from-offset operation, use it. Never stitch history and live together from two independent sources without a consistent cursor/handoff.

## 8. Cumulative ACKs and Out-of-Order Event Processing

There are two common acknowledgement styles:

- **Per-event ACK:** client sends confirmation for each event ID or offset.
- **Cumulative checkpoint:** client confirms the highest offset for which every preceding event in the partition has been processed contiguously.

Cumulative checkpoints reduce ACK request volume, but are only safe if the consumer preserves completion order.

For instance, a client receives offsets 10, 11, and 12 and processes them in parallel. Offset 12 finishes first while 10 and 11 are still running. If the client ACKs 12 immediately, the server might skip 10 and 11 on replay. That causes data loss.

With parallel processing, the consumer must track committed offsets and advance the checkpoint only across a contiguous prefix:

| Offset | Status |
|---:|---|
| 10 | Committed |
| 11 | Processing |
| 12 | Committed |

The checkpoint stays at 10 because a gap remains at 11. Only once 11 commits can the checkpoint jump to 12.

For simpler systems, sequential `concatMap` per partition avoids this issue. If concurrency is needed, process in parallel across partitions while remaining sequential within each partition.

### Server-side ACK validation

The server should verify:

- Is the consumer authorized to ACK this partition?
- Does the ACK offset fall within the events emitted for this subscription?
- Does the offset exceed the delivered high-watermark?
- Does the ACK move the checkpoint backward?
- Are there unconfirmed gaps in cumulative mode?
- Does the event ID match the offset if ACKing per event?

Duplicate ACKs for an old offset can return the current stored state. ACKs advancing past undelivered data or jumping over gaps must be rejected.

## 9. Batch ACKs and Processing Windows

Sending an ACK per event adds extra request-response traffic. For high throughput, clients can acknowledge in batches or on a timer:

- ACK every N events.
- ACK after a short interval if new events were processed.
- ACK when reaching either the count or time threshold.
- ACK per partition using the contiguous offset.

Batch ACKs reduce overhead at the cost of increasing how many events may need replay if the client or network fails. If a client committed 100 events but only ACKed up to 90, the server may replay 91–100. The consumer must deduplicate those events.

A processing window bounding unacknowledged events balances throughput and memory:

~~~mermaid
flowchart LR
    A["Event log"] --> B["Window of at most N events"]
    B --> C["Consumer processes and commits"]
    C --> D["ACK contiguous checkpoint"]
    D --> E["Make room for next events"]
~~~

This window complements RSocket backpressure. `REQUEST_N` bounds payloads sent per protocol demand; application ACKs bound events not yet confirmed by business logic. The two limits can be configured differently, while ensuring the unacknowledged backlog never grows unbounded.

## 10. Replay, Duplicates, and Effectively-Once

Replay means the server may re-emit events the consumer has not yet acknowledged. Since an ACK can be lost after the consumer commits, duplicate delivery is normal.

Do not claim a system has exactly-once simply because ACKs and checkpoints exist. Over a distributed network, the client can commit without the server knowing; the server can re-emit the event. A practical target is typically:

- Server emits events at-least-once.
- Consumer processes idempotently by event ID.
- Consumer commits business data and processed marker in one transaction.
- Server advances checkpoints only after application ACK.
- Replayed duplicates cause no repeated side effects.

This is often called an effectively-once business effect within the scope of transactions and systems designed for deduplication. If the consumer calls external systems, add downstream idempotency keys, outbox/inbox, or reconciliation.

### Handling lost ACKs

Suppose the consumer committed event 104, yet the ACK was lost:

1. Local database persisted event 104 and local checkpoint.
2. Server still holds checkpoint 103.
3. Client reconnects.
4. Server replays event 104.
5. Consumer sees the event ID was already processed and does not reapply side effects.
6. Consumer resends ACK 104.
7. Server persists checkpoint 104.

### Handling crashes before commit

If the consumer receives event 104 and crashes before the local transaction commits:

1. Server has not received ACK 104.
2. Local database has no processed marker for event 104.
3. Client reconnects and server replays event 104.
4. Consumer processes and commits normally.
5. Consumer sends ACK 104.

### Never ACK before commit

If the consumer sends ACK 104 first, the server persists checkpoint 104, and the consumer crashes before writing business data, the server may start replaying from 105. Event 104 is permanently skipped under that checkpoint. This is a severe ordering bug.

## 11. Retention and Expired Checkpoints

Event logs usually retain data only for a bounded time or size. If a consumer is offline too long, its checkpoint may be older than the earliest retained event.

The server must detect this situation rather than silently starting from the latest event. It can return a business status:

~~~java
public record SubscriptionStatus(
    String status,
    String partition,
    long requestedOffset,
    long earliestAvailableOffset,
    long latestAvailableOffset
) {}
~~~

If the checkpoint falls outside retention, the server returns `RESYNC_REQUIRED` or an equivalent domain error. The client must then fetch a current snapshot, store the snapshot alongside a consistent high-watermark, and subscribe to the stream from the next offset.

A resync workflow:

1. Client requests a snapshot for the data scope.
2. Server returns the snapshot along with high-watermark `H`.
3. Client persists the snapshot durably.
4. Client sets local checkpoint to `H` in the same transaction as the snapshot.
5. Client sends ACK/checkpoint `H` per contract.
6. Client resubscribes to the stream from `H + 1`.

The snapshot and `H` must represent the exact same data boundary. If the snapshot is read first and the high-watermark fetched later, events emitted between the two operations can be missed.

## 12. Failing Events, Poison Messages, and Retries

Not every event succeeds. An event can have an invalid schema, missing fields, violate business rules, or hit a failing dependency.

Classify errors:

| Error category | Recommended behavior |
|---|---|
| Transient error such as DB timeout | Retry with backoff and cap |
| Overloaded dependency | Reduce concurrency, backoff, circuit breaker |
| Invalid payload | Move to dead-letter/quarantine and alert |
| Unsupported schema version | Pause partition or require consumer upgrade |
| Terminal business rule violation | Persist rejection outcome per contract, then ACK if permitted |
| Error with unknown commit state | Check processed marker before reprocessing |

Do not ACK a permanently broken event and silently drop it if business rules require completeness. Move the event to a dead-letter store with event ID, payload reference, error, and timestamp; advance the checkpoint only when the poison-event handling policy is explicitly defined.

For transient errors, do not advance the checkpoint past an unprocessed event. If a partition requires ordering, a failing event at offset 104 can block advancing the checkpoint past 105. Define clear retry or quarantine policies so a partition is not stalled indefinitely.

## 13. Securing ACKs and Checkpoints

An ACK can stop the server from replaying data. Therefore, the ACK endpoint is a sensitive API.

Principles to apply:

- Authenticate the consumer using a verified principal.
- Bind `consumerId` to principal/tenant; do not trust self-declared payloads.
- Permit ACKs only for partitions the consumer is authorized to read.
- Verify the offset does not exceed the high-watermark emitted by the server.
- Reject backward ACKs or ACKs jumping over gaps.
- Use TLS or mTLS to protect connections.
- Audit abnormal checkpoint advancements.
- Rate-limit ACKs and subscription counts.
- Sign cursors or use opaque cursors if clients must not forge arbitrary checkpoint positions.

If the server allows a client to submit an arbitrary offset unchecked, a client could ACK all the way to the end of the log and cause unread data to be skipped. Never treat client-submitted checkpoints as trustworthy solely because they arrive over an authenticated RSocket connection.

## 14. Testing Acknowledgements, Checkpoints, and Replay

The most critical tests target crash points between commit and ACK. Merely testing that the ACK route returns success does not prove the system avoids data loss or duplicate side effects.

| Scenario | Expected outcome |
|---|---|
| Consumer commits then sends ACK successfully | Server checkpoint advances |
| Consumer commits, ACK is lost | Duplicate replayed; consumer does not repeat side effects |
| Consumer crashes before commit | Event replayed and processed again |
| ACK sent twice | Server handles idempotently |
| ACK offset exceeds delivered high-watermark | Server rejects |
| Cumulative ACK skips uncommitted offset | Server/consumer do not advance checkpoint over gap |
| Two partitions have different offsets | Checkpoints stored independently |
| Consumer offline past retention | Server requires resync |
| Malformed schema event | Checkpoint does not silently advance |
| Reconnect between replay and live | No event gap |
| Two concurrent ACK requests | Checkpoint never regresses or overwrites wrongly |
| Principal does not own consumer | ACK rejected |

### Unit test for idempotent processing

~~~java
@Test
void duplicateEventDoesNotApplyBusinessEffectTwice() {
    EventEnvelope<Reading> event = sampleEvent("event-104", 104);

    StepVerifier.create(
        consumer.processOnce(event)
            .then(consumer.processOnce(event))
    )
    .verifyComplete();

    verify(readingRepository, times(1)).apply(event.data());
}
~~~

This is a test outline. Real tests should use a database with unique constraints to verify duplicate handling, including concurrent arrivals.

### Integration test for lost ACK

An integration test can simulate:

1. Server emits event 104.
2. Consumer commits event 104.
3. Test intercepts or drops the response from route `events.ack`.
4. Consumer reconnects.
5. Server replays event 104 because checkpoint is still 103.
6. Consumer detects the duplicate and skips repeating side effects.
7. Consumer sends ACK 104 again.
8. Server saves checkpoint 104.

This test proves the commit-before-ack ordering and safe replay capability.

### Testing contiguous checkpoints

When processing in parallel, create a situation where offsets 10 and 12 finish while offset 11 is still unfinished. Verify the checkpoint remains 10. Only after offset 11 commits should the checkpoint advance to 12.

## 15. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Treating `REQUEST_N` as business ACK | Server thinks consumer processed data when only demand was granted | Create dedicated application ACKs |
| ACKing immediately on payload receipt | Crash after ACK loses data | ACK only after durable commit |
| Storing checkpoints only in memory | Restart loses confirmed position | Persist checkpoints durably |
| Sharing one checkpoint across all partitions | Slow partition data may be skipped | Store per consumer and partition |
| Using max offset under parallel processing | Skips uncommitted events | Advance only contiguous high-watermark |
| Skipping event deduplication | Replays repeat side effects | Unique event IDs and idempotent processing |
| Thinking RSocket Resume replaces application replay | Expired sessions lose business progress recovery | Store checkpoints and event logs |
| Stitching history and live without a boundary | Drops events during source handoff | Use high-watermark or atomic tail-from-offset |
| ACKing past delivered offset | Client can make server skip events | Validate delivered watermark |
| Deleting events upon uncommitted ACK | Data can be lost | Persist checkpoint durably before applying retention |
| Not handling expired retention cursors | Consumer falls behind while server sends newest data | Return `RESYNC_REQUIRED` and fetch snapshot |
| Retrying poison events infinitely | Partition stalls | Bounded retry and quarantine/DLQ |
| Trusting `consumerId` in payload | Consumer can ACK another tenant's data | Bind principal to consumer |
| Not testing lost ACK responses | Duplicate bugs appear only during network faults | Fault-injection integration tests |

## Conclusion

Acknowledgements, checkpoints, and replay are application-layer reliability mechanisms. `REQUEST_N` only regulates how many payloads are sent; RSocket Resume restores sessions within protocol state limits; only application ACKs confirm that the consumer processed data to the agreed business level.

Use stable event IDs, per-partition sequences or offsets, durable per-consumer checkpoints, and send ACKs after local transactions commit. The server advances checkpoints only after authenticating the consumer and validating offsets. When ACKs are lost, duplicate replays are expected; consumers must deduplicate and process idempotently. When checkpoints predate retention, require resync with a consistent snapshot and high-watermark.

This design builds a recoverable at-least-once flow that achieves an effectively-once business effect within controlled transactions, idempotency, and dependencies. RSocket transports data bidirectionally; the application owns recording what was truly processed and where to replay from.

## References

- [RSocket Protocol — Request Stream, Request Channel and Flow Control](https://rsocket.io/about/protocol/)
- [RSocket Java](https://github.com/rsocket/rsocket-java)
- [Spring Framework RSocket Messaging](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Reactor Core — Flux and Backpressure](https://projectreactor.io/docs/core/release/reference/)
- [Spring Data R2DBC — Reactive Transactions](https://docs.spring.io/spring-data/relational/reference/r2dbc.html)
