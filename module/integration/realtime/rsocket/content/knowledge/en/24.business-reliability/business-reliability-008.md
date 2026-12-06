# Designing Continuation from a Business Position When Protocol Resume Fails

RSocket connection resumption allows two peers to continue a protocol session when the transport is interrupted, but that capability depends on session state, resume tokens, session retention duration, and frame buffers. If the server restarts, the session expires, the buffer no longer holds the frames needing replay, or the client connects to a node that does not hold the session, protocol resume can fail. When that happens, the client must open a new RSocket session.

Opening a new session does not mean the application must restart business processing from scratch. To continue safely, the application needs to persist a durable business position such as an event sequence, log offset, cursor, or checkpoint. After reconnecting, the client sends the successfully processed position; the server replays data starting after that position. This mechanism is independent of RSocket stream IDs and frame positions, so it continues working even after the old session no longer exists.

## 1. Protocol Resume and Business Resume Solve Different Problems

Protocol resume recovers sessions and frames at the RSocket layer. Business resume recovers processing progress at the application layer. The two mechanisms complement each other and do not replace one another.

| Criterion | RSocket protocol resume | Business-level resume |
|---|---|---|
| Identifier | Resume token, frame/byte position, stream state | Cursor, event sequence, log offset, operation ID |
| Scope | An existing RSocket session | A business subscription or job |
| Data to retain | Session state and resume buffer | Durable checkpoint, event log, or replayable data source |
| After server loses session state | May be unable to resume | Can continue if business data and checkpoint still exist |
| Recovery unit | Protocol frame/stream | Event, record, chunk, or business step |
| Processing guarantee | Continues frame delivery within protocol limits | Depends on application ACKs, checkpoints, deduplication, and transactions |

For example, a client is receiving order events over `orders.watch`. The connection drops after the client receives event sequence `840`, yet before persisting the processing outcome. Protocol resume may fail. When opening a new session, the client must not resend an old RSocket stream ID; it must consult its durable checkpoint to determine which events were already processed and ask the server to continue from the corresponding position.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    participant L as Durable Event Log
    participant P as Checkpoint Store
    C->>S: SETUP + subscription
    S->>L: Read events from cursor 840
    L-->>S: Event 841, 842, 843...
    S-->>C: Event 841
    C->>P: Commit processing + checkpoint 841
    S-->>C: Event 842
    Note over C,S: Transport lost; protocol resume unavailable
    C->>S: New SETUP + new request, cursor 841
    S->>L: Replay events after 841
    L-->>S: Event 842, 843...
    S-->>C: Event 842 (may be delivered again)
```

The client may receive event `842` again if it received it previously without committing the checkpoint. This is intentional at-least-once behavior; the consumer must handle duplicates safely.

## 2. Choosing a Stable Business Cursor

A cursor represents the position that the consumer has processed and committed. The cursor must be meaningful at the data layer, survive new connections, and not depend on a specific connection.

Common cursor formats:

| Format | Example | When suitable |
|---|---|---|
| Monotonic sequence | `841` | An event log with unique ordering within the stream scope |
| Per-partition offset | `{p0: 841, p1: 390}` | Data source is partitioned without global ordering |
| Ordered event ID | `evt_01J...` | Event store provides IDs queryable in order |
| Composite cursor | `(createdAt, eventId)` | Stable pagination needed when timestamps can tie |
| Opaque cursor | Server-issued token string | Want to hide offset structure and bind cursor to query/subscription |

Do not use bare timestamps as cursors if multiple events can share a timestamp or events arrive late. If using timestamps, add a stable tie-breaker such as event ID or sequence. For partitioned streams, store separate offsets per partition or use a clearly defined watermark.

The cursor must also be bound to the data scope: subscription ID, tenant/principal, route, filter, schema version, and partition. If the client changes its filter from "all orders" to "orders from one warehouse", the old cursor may no longer mean the same thing. The server must reject incompatible cursors or require creating a new subscription.

## 3. A Cursor Is the Processed Position, Not the Received Position

A client may have received bytes or deserialized an event without completing business side effects. Therefore, distinguish:

- **Received position:** last event that arrived at the client.
- **Processed position:** event successfully handled by business logic.
- **Committed checkpoint:** position durably persisted and safe to resume from after restart.
- **Acknowledged position:** position the client reported to the server/consumer coordinator, if using server-side ACKs.

Use only the committed checkpoint as the starting point for business resume. If the client updates the cursor the moment an event arrives, a crash before finishing processing can skip that event permanently.

For example: client receives event `842`, updates cursor to `842`, and crashes before writing changes to its database. On reconnecting from `842`, the server sends event `843` onward; the effect of event `842` is lost. The safe order is process and commit first, then confirm the checkpoint.

## 4. Persisting Checkpoints Durably

A checkpoint record typically needs these fields:

| Field | Purpose |
|---|---|
| `subscription_id` | Business subscription identifier |
| `consumer_id` | Consumer or consumer group identifier |
| `tenant_id` / `principal_id` | Scope of caller permitted to resume |
| `stream_name` | Data source or event type |
| `partition_id` | Partition if the source is partitioned |
| `last_committed_sequence` | Committed processing position |
| `filter_hash` / `schema_version` | Verifies the cursor remains compatible with the subscription |
| `updated_at` | Timestamp when the checkpoint was updated |

Simplified DDL example:

```sql
CREATE TABLE stream_checkpoint (
    subscription_id VARCHAR(120) NOT NULL,
    consumer_id VARCHAR(120) NOT NULL,
    partition_id VARCHAR(80) NOT NULL,
    last_committed_sequence BIGINT NOT NULL,
    filter_hash VARCHAR(128) NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (subscription_id, consumer_id, partition_id)
);
```

Checkpoints must be stored somewhere that outlives connections and processes. Never keep cursors only in a controller field, static variable, or a single pod's memory. If the application runs multiple replicas, instances must read/write checkpoints via a durable store or a consumer coordinator with appropriate consistency.

## 5. Designing the Application-Layer Resume Contract

A resume route can accept the subscription along with the committed cursor and return subsequent events:

```java
public record ResumeRequest(
    String subscriptionId,
    String cursor,
    String filterVersion,
    int maxBatchSize
) {}

public record EventEnvelope(
    String eventId,
    String partitionId,
    long sequence,
    String eventType,
    JsonNode payload
) {}

public record EventAck(
    String subscriptionId,
    String partitionId,
    long committedSequence
) {}
```

Server handler using an explicit route:

```java
@Controller
public class EventFeedHandler {
    private final EventFeedService eventFeedService;

    public EventFeedHandler(EventFeedService eventFeedService) {
        this.eventFeedService = eventFeedService;
    }

    @MessageMapping("events.resume")
    public Flux<EventEnvelope> resume(@Payload ResumeRequest request) {
        return eventFeedService.readAfter(request);
    }
}
```

`readAfter` must check access permissions, cursor validity and expiration, batch/window limits, and then read data after the committed position. For a finite event log, it can emit existing events and complete. For a realtime feed, it must combine replaying the missing portion with tailing new events.

The client does not send the old stream ID. It opens a new request on a new connection and sends the business cursor:

```java
Mono<EventCheckpoint> checkpoint = checkpointRepository.load(
    subscriptionId, consumerId, partitionId);

Flux<EventEnvelope> events = checkpoint.flatMapMany(saved ->
    requester.route("events.resume")
        .data(new ResumeRequest(
            subscriptionId,
            cursorCodec.encode(saved),
            filterVersion,
            100))
        .retrieveFlux(EventEnvelope.class));
```

This example assumes `cursorCodec` encodes/decodes cursors per the application contract. If the client sends a raw sequence rather than an opaque cursor, the server must still validate subscription, partition, tenant, and query limits.

If the server manages consumer groups or needs to know consumer progress for retention/lag tracking, add an acknowledgement route:

```java
@MessageMapping("events.ack")
public Mono<AckAccepted> acknowledge(@Payload EventAck ack) {
    return eventFeedService.recordCommittedPosition(ack);
}
```

The client sends `EventAck` only after its local checkpoint and side effects have committed. The server must verify the principal has access to the subscription, allow offsets to advance monotonically only, and handle duplicate ACKs idempotently. If an ACK is lost in transit, events may be replayed; the client must still deduplicate. In designs where the client supplies its cursor on every reconnect and the server does not track per-consumer offsets, a separate ACK route may be unnecessary.

## 6. Replaying Events and Updating Checkpoints in Order

The consumer should update the checkpoint after required side effects commit. For a single ordered stream processed sequentially, `concatMap` is easy to control:

```java
Flux<EventEnvelope> process(Flux<EventEnvelope> events) {
    return events.concatMap(event ->
        eventProcessor.applyAndCheckpoint(event)
            .thenReturn(event));
}
```

`applyAndCheckpoint` must complete only after both business processing and the checkpoint have committed. If side effects and checkpoints reside in the same database, execute them in a single transaction. When the transaction rolls back, neither is considered complete.

If processing in parallel using `flatMap`, event `843` might finish before `842`. Never update a single cursor to `843` while `842` has not committed; on a crash, event `842` would be skipped. You can track completion per sequence and advance the checkpoint only up to the highest contiguous prefix—the highest position where every prior event has committed.

For partitioned sources, each partition tracks independent progress. A global checkpoint is valid only if it is a watermark computed across all partitions using explicit rules; otherwise, store separate cursors per partition.

## 7. Combining Business Processing and Checkpoint in the Same Transaction

If side effects reside in the same database as the checkpoint, a transaction prevents the two states from diverging:

```java
public Mono<Void> applyAndCheckpoint(
        String consumerId,
        EventEnvelope event) {

    return transactionalOperator.transactional(
        inboxRepository.insertIfAbsent(
                consumerId, event.eventId())
            .flatMap(inserted -> {
                if (!inserted) {
                    return Mono.empty(); // event already processed
                }

                return orderProjection.apply(event)
                    .then(checkpointRepository.advance(
                        consumerId,
                        event.partitionId(),
                        event.sequence()));
            })
    );
}
```

This is pseudocode showing transaction boundaries. `insertIfAbsent` must be protected by a unique constraint on `(consumer_id, event_id)`; `advance` must reject backward checkpoint moves and handle concurrent updates. Participating repositories must share the same transaction manager and transaction boundary. Atomicity cannot be achieved if projection and checkpoint actually live in separate databases without distributed transactions.

If side effects reside in external services, use a stable idempotency key or outbox/inbox. For example, send a payment command with `eventId` as the idempotency key; if the response is lost, the client looks up the result by key before sending a new command. With outbox, persist outgoing events and processing state in one local transaction, then let a worker deliver at least once; consumers still need deduplication.

## 8. Reconnecting and Fetching the Latest Checkpoint

Every reconnect must read the latest committed checkpoint, then build a fresh resume request. Never cache the cursor from process startup and reuse it forever, because while the connection was alive the consumer likely committed many additional events.

Client pipeline example:

```java
Flux<EventEnvelope> consume(String subscriptionId) {
    return Flux.defer(() ->
        checkpointRepository.load(subscriptionId, consumerId, partitionId)
            .flatMapMany(checkpoint ->
                requesterFactory.connectNewSession()
                    .flatMapMany(requester ->
                        requester.route("events.resume")
                            .data(resumeRequest(checkpoint))
                            .retrieveFlux(EventEnvelope.class)
                            .concatMap(event ->
                                eventProcessor.applyAndCheckpoint(event)
                                    .thenReturn(event))
                    )
            )
    ).retryWhen(Retry.backoff(5, Duration.ofMillis(300))
        .maxBackoff(Duration.ofSeconds(10))
        .filter(this::isTransientConnectionFailure));
}
```

`Flux.defer` causes each resubscribe to read the latest checkpoint. `connectNewSession()` represents opening a new connection/session when the old session cannot resume. This is an illustrative skeleton; the application must classify errors, cap total retry duration, and manage/dispose requesters by lifecycle. Never retry authorization errors, invalid cursors, or schema mismatches as if they were transient network failures.

If `events.resume` emits a finite batch and completes, the client must request the next batch using the new cursor. If the route replays and then continues tailing in real time, establish clear protocol semantics for backpressure, cancellation, and how the client re-requests after disconnect.

## 9. Avoiding Gaps Between Replay and Live Stream

A subtle bug occurs when the client reads history and only then subscribes to new events. Events can arrive between those two operations and end up in neither the historical query nor the live subscription.

The data source must support a gapless handoff. A common pattern:

1. Obtain the event log's high watermark `H` when the subscription starts.
2. Replay events from `cursor + 1` to `H`.
3. Begin tailing from `H + 1` on the same log or a gap-free consumer primitive.

```mermaid
flowchart TD
    A[Receive business cursor C] --> B[Read high watermark H]
    B --> C[Replay C+1 to H]
    C --> D[Switch to tailing from H+1]
    D --> E[Emit new events continuously]
    E --> F{Connection lost?}
    F -- No --> E
    F -- Yes --> G[Read committed checkpoint]
    G --> A
```

This is a logical model; implementation depends on the event store, broker, or database change stream. If the source lacks an atomic replay/tail primitive, use an intermediate sequenced buffer or a subscribe-first-then-replay-with-dedup mechanism so no events are missed.

## 10. Expired Cursors, Purged Data, or Gaps

Business resume is only viable while the source retains data starting from the cursor. Event logs usually have retention; an old checkpoint can point to data that has already been compacted or purged.

The server must return a meaningful status, for example:

| Status | Meaning | How to handle |
|---|---|---|
| `RESUMABLE` | Cursor is valid and sufficient data remains | Replay from next position |
| `CURSOR_EXPIRED` | Data prior to cursor passed retention | Snapshot/resync or alternative recovery flow |
| `CURSOR_INVALID` | Invalid signature, malformed, or does not belong to subscription | Reject and require creating a valid subscription |
| `FILTER_MISMATCH` | Query/filter/schema differs from old cursor | Create a new cursor or reconfirm subscription |
| `GAP_DETECTED` | Missing sequences within replay range | Reconcile source, snapshot, or return explicit error |
| `NOT_AUTHORIZED` | Caller no longer has access permissions | Stop stream without leaking data |

Never silently start from "latest" when a cursor has expired. Doing so can skip a range of events the client believes it processed. The client must know whether it is resuming completely or needs to resynchronize state.

## 11. Snapshot and Resynchronization

When old events are no longer in retention, the server can supply a current snapshot paired with a consistent watermark `S`. The client replaces its local projection with the snapshot and resumes replay from `S + 1`.

A snapshot workflow must ensure the snapshot and its watermark represent the exact same consistency point. If the snapshot reflects state at `S` yet the server returns watermark `S + 10`, the client will skip ten events absent from the snapshot. If the watermark is lower than already-applied data, the client may reprocess events.

Workflow:

1. Client requests a snapshot for the exact tenant/resource/filter.
2. Server returns snapshot data and the corresponding cursor/watermark.
3. Client applies the snapshot atomically or writes to a staging area and swaps.
4. Client saves checkpoint `S` alongside the committed snapshot state.
5. Client opens a new stream from `S + 1`.
6. If the snapshot is large, transfer in chunks with a transfer ID, checksums, and per-chunk checkpoints.

For critical data, store snapshot version and schema so compatibility can be checked when a client reconnects after a long outage.

## 12. Cursors Must Be Authenticated and Bound to Subscriptions

If a client is permitted to supply arbitrary sequences, it could request rereading old data, skip data, or probe another tenant's resources. The server must validate the cursor before querying the log.

An opaque cursor can contain or reference:

- Subscription ID and consumer ID.
- Principal/tenant authorized to use the cursor.
- Stream name, filter hash, and schema version.
- Partition and offset/sequence.
- Expiry or retention epoch.
- Signature/HMAC if the cursor carries mutable fields.

Two common options:

- **Server-side cursor:** random token referencing a server-stored record. Server validates owner and state; hard to forge, though requires a cursor store.
- **Signed cursor:** token containing serialized data with a signature. Server verifies signature, expiry, audience/tenant, and query scope before using the offset. Signatures protect integrity, not secrecy; encrypt or use reference tokens if confidentiality is needed.

Never treat a cursor as a credential replacing authentication. On every resume, authenticate the caller and verify current permissions. If a user's access was revoked, an old cursor must not bypass the new policy.

## 13. Request-Channel Needs Separate Checkpoints for Both Directions

Request-channel carries data from client to server and from server to client. If the protocol session cannot resume, a single cursor is usually insufficient to describe progress in both directions.

Manage them independently:

| Direction | Data | Business position to persist |
|---|---|---|
| Client → Server | Commands, events, or chunks sent by client | Last acknowledged client sequence/command ID |
| Server → Client | Replies, events, or results emitted by server | Last committed server event sequence |

The client should persist unacknowledged outgoing messages in a durable outbox. Upon opening a new channel, the client resends unacknowledged messages with the same command ID/idempotency key. The server maintains an inbox/dedup record and executes business side effects only once. For the server-to-client direction, the client resumes from its own committed checkpoint for that direction.

For example: client sent command sequence `51`, server committed it, yet the ACK was lost. After reconnecting, the client resends command `51` with the same `commandId`; the server finds the inbox record and returns the stored result. If the client generates a new command ID, the server cannot tell it is a retry and may apply the side effect a second time.

Never assume RSocket `REQUEST_N` is a business acknowledgement. Demand only indicates how many payloads a consumer is ready to receive; it does not prove payloads were stored durably or side effects committed.

## 14. Retries, Deduplication, and Delivery Semantics

When replaying after reconnect, events can be delivered multiple times. A common design is at-least-once delivery combined with an idempotent consumer:

- Events carry a stable ID unchanged across replays.
- Consumers store processed event IDs or use unique constraints to prevent duplicates.
- Side effects and checkpoints commit in the same transaction when possible.
- If side effects occur in external systems, use idempotency keys, outbox/inbox, and reconciliation.
- ACK only after processing/checkpointing is durable.

End-to-end exactly-once does not emerge automatically from RSocket, cursors, or retries. It can only be guaranteed within a specific transaction boundary. When databases, brokers, and external services are involved, describe actual semantics and duplicate handling at each boundary.

## 15. Batches, Windows, and Retention

Business resume balances throughput, latency, and recoverability:

- Small batches reduce reprocessing work after a crash, at the cost of more request/ACK round-trips.
- Large batches raise throughput, while increasing time and volume subject to replay.
- Windows bound outstanding uncommitted/unacknowledged events.
- Retention must outlast the outages and incident-response windows the system commits to supporting.
- Checkpoints should update often enough to bound replays without incurring excessive per-event database writes when safe batch transactions suffice.

When ACKing by batch, ACK only up to the highest sequence where every prior event in the batch committed. If partitioned, ACK per partition. Never ACK the last event simply because it finished first in a parallel pipeline.

## 16. Testing Business Resume

Tests should simulate different failure points:

1. Connection drops before the client receives the event.
2. Connection drops after receipt but before processing.
3. Connection drops after side effect but before checkpoint.
4. Connection drops after checkpoint but before server ACK.
5. Server restarts, erasing the protocol session while event log and checkpoints survive.
6. Resume token expires or resume buffer is lost; client creates a new session and sends business cursor.
7. Event is replayed as a duplicate; consumer does not repeat side effects.
8. Event sequence is missing or cursor passed retention.
9. Client sends a filter/schema differing from the old cursor.
10. Multiple partitions have independent offsets and finish out of order.
11. Snapshot is applied and stream continues from the exact watermark.
12. Request-channel loses ACKs in one direction and reconnect recovers both progress tracks.
13. Credentials expire or permissions are revoked before resuming subscription.
14. Two instances with the same consumer ID attempt to process one partition; lease/ownership prevents invalid concurrent processing.

For each test, verify which events were replayed, which checkpoint was saved, actual side effect counts, whether gaps were detected, and whether the client received an explicit resync status. Unit tests for cursor parsers do not replace integration tests with a real event store and transport.

## 17. Monitoring and Operations

Monitor these metrics:

- Protocol resume success/failure counts and failure reasons.
- Business resume counts, expired/invalid cursors, and snapshot resyncs.
- Consumer lag: distance between source high watermark and committed checkpoint.
- Replayed events, duplicates, gaps, and dedup hit counts.
- Event processing duration, checkpoint commit duration, and ACK latency.
- Batch size, outstanding payload count, and active partition count.
- Checkpoint age, remaining retention, and expired subscription count.
- Count of operations in unknown/reconciliation state requiring attention.

Logs should link subscription ID, consumer ID, partition, masked or hashed cursor, event ID, and trace ID. Never log bearer tokens or cursors containing sensitive details. Alert when consumer lag climbs steadily, cursors approach retention expiration, or snapshot/resync rates spike.

## 18. Design Rules

1. Treat protocol resume and business resume as two independent layers.
2. Use stable cursors/offsets from the data source; never use stream IDs or frame positions as business checkpoints.
3. Persist committed checkpoints only after business processing succeeds.
4. Bind cursors to subscription, tenant, filter, schema, and partition; validate them on the server.
5. Replay from after the checkpoint and design consumers to tolerate duplicate events.
6. Commit side effects and checkpoints in one transaction when possible; use idempotency/outbox/inbox across external systems.
7. When processing in parallel, advance checkpoints only across the committed contiguous prefix.
8. Design replay-to-live handoffs without gaps.
9. When a cursor passes retention, return an explicit status and use snapshot/resync with a consistent watermark.
10. For request-channel, manage cursors and ACKs separately per direction.
11. Distinguish demand/flow control from business acknowledgement.
12. Test server restarts, duplicate replays, gaps, expired cursors, snapshots, and revoked permissions.

When RSocket cannot resume an old session, the client can open a new session and continue from its business checkpoint if the data source retains replay capability. Stable cursors, post-commit checkpoints, deduplication, and watermarked snapshots let the system recover progress deterministically, independent of old connections or protocol stream lifecycles.
