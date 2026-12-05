# Projection Checkpoints in Spring Modulith

A read model is typically built by receiving application events and updating query-serving data. As event volume grows or the application restarts, a projection needs to know how far it has processed so it can resume without missing events or applying an event multiple times. A **projection checkpoint** is a way to persist each projection's completed processing position within an event stream, then use that position to resume processing or recover the read model.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, checkpoints connect application-event communication with the read-model construction process. Spring Modulith provides publish/listen mechanics and the Event Publication Registry to track event delivery to listeners. A checkpoint is the progress state of the projection itself: it indicates how far into the source data the projection has applied updates. These two kinds of state complement each other but serve different responsibilities.

## 1. Why does a projection need checkpoints?

Suppose an order module emits `OrderCreated`, `OrderLineAdded`, and `OrderCompleted` events. A projection listens for these events to maintain an `order_summary` table serving an order list screen. When the application processes continuously, the projection can update one event after another in order.

If the process stops mid-flight, the projection must know the last event that was successfully applied. Without persisting that position, the application cannot easily determine where to resume. If it re-reads all events without deduplication, totals or quantities in the read model could be added twice.

A checkpoint answers the question: **up to what contiguous position in the event source has this projection processed?** That position can be an aggregate's sequence number, a broker partition offset, or a cursor provided by the event source. Choose a position that is ordered and well-defined within the scope of the stream being processed.

Example of an event stream with sequence numbers:

```text
OrderCreated       aggregateVersion = 1
OrderLineAdded     aggregateVersion = 2
OrderLineAdded     aggregateVersion = 3
OrderCompleted     aggregateVersion = 4
```

If the projection has committed through version `3`, the checkpoint stores `lastPosition = 3`. After a restart, the projection can continue from version `4`. If the version `3` event is redelivered, the projection recognizes that position was already processed and does not apply it again.

## 2. What is a checkpoint and where is it stored?

A checkpoint is a progress record for a projection. A checkpoint typically needs the following fields:

- **Projection name:** stable name of the read model or projector.
- **Stream identity:** identifier of the source or stream the checkpoint tracks, such as an aggregate ID or partition ID.
- **Last position:** the last position successfully applied.
- **Projection revision:** version of the projection's logic or schema.
- **Updated at:** timestamp when the checkpoint was updated.

Example checkpoint table:

```sql
CREATE TABLE projection_checkpoint (
    projection_name   VARCHAR(120) NOT NULL,
    stream_id         VARCHAR(200) NOT NULL,
    last_position     BIGINT NOT NULL,
    projection_revision INTEGER NOT NULL,
    updated_at        TIMESTAMP NOT NULL,
    PRIMARY KEY (projection_name, stream_id)
);
```

This is an illustrative schema; data types and timestamp syntax should be adjusted for your database. A composite primary key on projection and stream gives each projection independent progress per stream.

Checkpoints are typically persisted durably in a database. Keeping positions only in RAM loses progress across restarts. If the checkpoint resides in a different store than the read model, updating both places may not be atomic: the read model might change while the checkpoint does not, or vice versa. For database-backed projections, the simplest and safest approach is storing the checkpoint in the same database and updating it in the same transaction as the read model.

## 3. Choosing the checkpoint unit

The checkpoint position must correspond to the unit over which the event source can guarantee ordering.

| Unit | Position example | When appropriate |
| --- | --- | --- |
| Per aggregate | `orderId` + `aggregateVersion` | The source guarantees event order within each aggregate |
| Per partition | `partitionId` + `offset` | A broker splits streams into partitions and guarantees order per partition |
| Per whole stream | `streamId` + `position` | An event store provides an ordered global sequence |
| Per tenant or shard | `tenantId`/`shardId` + cursor | The projection processes multiple independent partitioned streams |

Do not use a single global checkpoint if the source only guarantees per-aggregate ordering. For example, `Order-100` has version `5` and `Order-200` also has version `5`; these two numbers cannot be compared as positions in the same stream. In that case, the checkpoint needs `stream_id` to be the aggregate ID.

With Kafka, offsets are only meaningful within a single partition. If a projection reads multiple partitions, store a separate checkpoint per partition. Offset `100` in partition `0` has no ordering relationship with offset `100` in partition `1`.

Timestamps like `occurredAt` and `eventId` are not reliable cursors for tracking progress. Multiple events can share the same timestamp; clocks across machines can skew; UUIDs do not reflect processing order. Use a source-provided sequence or offset.

## 4. Updating the read model and checkpoint in the same transaction

The most important rule is: **advance the checkpoint only after the read model change has committed successfully**. When the read model and checkpoint live in the same database, update both in a single transaction.

Example event carrying a per-aggregate version:

```java
public record OrderLineAdded(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        String productCode,
        int quantity,
        BigDecimal unitPrice
) {}
```

The projector applies the event and updates the checkpoint:

```java
@Service
class OrderSummaryProjector {

    private final OrderSummaryRepository summaries;
    private final ProjectionCheckpointRepository checkpoints;

    OrderSummaryProjector(
            OrderSummaryRepository summaries,
            ProjectionCheckpointRepository checkpoints
    ) {
        this.summaries = summaries;
        this.checkpoints = checkpoints;
    }

    @Transactional
    public void project(OrderLineAdded event) {
        ProjectionCheckpoint checkpoint = checkpoints
                .lockOrCreate("order-summary", event.orderId().toString());

        long current = checkpoint.lastPosition();

        if (event.aggregateVersion() <= current) {
            return; // duplicate or stale event already applied
        }

        if (event.aggregateVersion() != current + 1) {
            throw new ProjectionGapException(
                    event.orderId(), current + 1, event.aggregateVersion()
            );
        }

        summaries.addLine(
                event.orderId(),
                event.productCode(),
                event.quantity(),
                event.unitPrice()
        );

        checkpoints.advance(
                "order-summary",
                event.orderId().toString(),
                event.aggregateVersion()
        );
    }
}
```

The repositories in the example are illustrative abstractions. `lockOrCreate` must be implemented using locking or a controlled update; concurrent creation of the initial checkpoint must be protected by a unique constraint. If event versions start at `1`, a new checkpoint must initialize at position `0`.

Because the `project` method has `@Transactional`, the read model update and checkpoint commit together or roll back together, provided both repositories participate in the same transaction manager. If `summaries.addLine` fails, the checkpoint does not advance. If updating the checkpoint fails, the read model change must also roll back.

## 5. Connecting Spring Modulith listeners to a projector

A listener can receive an application event and delegate updating the read model to a service with its own transaction:

```java
@Component
class OrderSummaryListener {

    private final OrderSummaryProjector projector;

    OrderSummaryListener(OrderSummaryProjector projector) {
        this.projector = projector;
    }

    @ApplicationModuleListener
    void on(OrderLineAdded event) {
        projector.project(event);
    }
}
```

In the example, the listener receives the event and calls the projector. The transaction is placed on the read-model update service so writing the projection and checkpoint share a boundary. Configure the listener phase and transaction per business requirements; for events emitted inside a source transaction, an after-commit listener ensures the projection reacts only to committed changes. Understand the exact mechanics of `@ApplicationModuleListener` according to the Spring Modulith version in use.

The Event Publication Registry tracks publications to listeners. When a listener completes successfully, the registry records the publication as complete. The checkpoint in the example instead tracks the position applied by `order-summary`. If a listener receives a previously processed event again, the checkpoint helps the projector recognize the old event and skip reapplying it.

### The Event Publication Registry is not a projection checkpoint

The two mechanisms answer two different questions:

| Mechanism | Question answered |
| --- | --- |
| Event Publication Registry | Has the event been delivered completely to this listener? |
| Projection checkpoint | Up to which position has this read model applied the event source? |

The registry tracks per-listener publications and supports handling incomplete publications. It is not by default an event store capable of replaying all completed events from an arbitrary position, nor does it create a global cursor across all projections. If rebuilding from scratch is required, the application must have a replayable event source, suitable snapshots, or another export mechanism.

## 6. Handling duplicates, gaps, and out-of-order events

Checkpoints are safe only when the projector understands the ordering of the event source. With a contiguous sequence in a stream, events can be classified as:

| Condition | Interpretation | Action |
| --- | --- | --- |
| `eventPosition <= lastPosition` | Event was already processed or is stale | Ignore as duplicate/stale event |
| `eventPosition == lastPosition + 1` | Next event in proper order | Apply projection then advance checkpoint |
| `eventPosition > lastPosition + 1` | Gap exists in the stream | Do not advance checkpoint; wait for or fetch missing events |

For example, the checkpoint is at `12` but event `15` arrives before `13` and `14`. If the projector applies event `15` and writes checkpoint `15`, the two missing events could be skipped during recovery. The safe approach is to hold event `15` pending, request the source to replay the missing range, or store it in a pending/inbox table while the contiguous checkpoint remains at `12`.

Not every event source has a gapless sequence. If a sequence increments only for events of a specific type or events can be filtered out, the `lastPosition + 1` rule will not hold. Clearly define a contiguous cursor over the dataset the projection actually receives. If no contiguous cursor exists, use an alternative mechanism such as an event-ID inbox, a watermark, or a set of completed positions.

With per-aggregate events, `aggregateVersion` can detect gaps. However, the projector should require contiguous versions only if every version-incrementing change emits an event the projection needs to see. If the aggregate emits multiple event types and the projector subscribes to only one, use a projection-stream-specific sequence or track observed versions accordingly.

## 7. Concurrency and checkpoint locking

Two application instances may receive events for the same stream almost simultaneously. If both read checkpoint `10`, both could apply event `11`, updating the read model twice. Protect reading, applying, and advancing the checkpoint.

Common implementation approaches:

- **Pessimistic locking:** lock the checkpoint row in the transaction, such as `SELECT ... FOR UPDATE`, so only one projector updates a stream at a time.
- **Optimistic locking:** use a version column and conditional update; on conflict, roll back, re-read state, and reprocess.
- **Partition ownership:** assign each stream or partition to one consumer at a time while preserving idempotency because rebalances can redeliver events.
- **Unique constraints:** protect checkpoint and inbox entry creation under concurrent processing.

Locks should be held only within the transaction updating the projection and checkpoint. Avoid holding locks while calling network services or performing long-running work. For high-throughput projections, partition by aggregate or partition so multiple streams process in parallel without contending on the same checkpoint.

## 8. Checkpoints with Kafka or AMQP

When a projection consumes events from a broker, the broker usually has its own progress mechanism. In Kafka, a consumer group manages offsets per partition. In AMQP, consumer acknowledgements inform the broker that a message has been processed according to queue semantics.

If the read model and checkpoint live in a database, coordinate database commits with broker offsets/acknowledgements:

1. Receive message.
2. Open database transaction.
3. Update read model and checkpoint/inbox.
4. Commit database.
5. After the commit succeeds, commit the Kafka offset or acknowledge the AMQP message via the consumer mechanism.

If the application commits the offset or acknowledges before the database commits, the process can crash after acknowledgement and before saving the read model. The broker will not redeliver that message, causing a lost projection update. If the database commits and the process crashes before acknowledgement, the broker may redeliver the message; the checkpoint or inbox must detect the duplicate.

Therefore, the standard order for at-least-once processing is committing the read model first, then acknowledging the broker. This accepts potential redeliveries and relies on idempotency. If using Kafka offsets as the sole checkpoint, understand offset semantics, partition assignment, rebalances, and how offset commits coordinate with processing transactions. Never use a single offset across multiple partitions.

For internal Spring Modulith application events, there is no Kafka offset or AMQP delivery tag. The projection can use business event sequences/versions or an application-managed replay source cursor.

## 9. Recovering projections after a restart

When the application restarts, the projector reads the saved checkpoint and resumes from the next position in the event source. This works only if the event source can still supply data from that position onward.

A resume workflow typically includes:

1. Read the checkpoint for the projection and stream.
2. Determine the next position to process.
3. Read events from the source starting at the saved cursor.
4. Apply events and update the checkpoint within a transaction.
5. Continue until the projection catches up with the source.

If the source is a broker with retention, old events may have been deleted before the projection recovers. If the source is an event store, ensure the event stream is still retained. The Event Publication Registry can only help replay incomplete publications per its mechanism; it does not automatically supply the full history of completed events to rebuild read models.

When a checkpoint is lost or incompatible with the source, decide whether to rebuild from scratch or restore from a snapshot. Never manually reset the checkpoint to `0` while keeping the existing read model intact: old events will be reapplied on top of existing data and can corrupt figures.

## 10. Snapshots and checkpoints

For long streams, replaying from the beginning can take too long. You can create a snapshot of the projection at a known position, then continue replaying events after that position.

A snapshot must travel with the position it represents:

```text
Projection: order-summary
Snapshot generation: 2026-11-25T10:00Z
Snapshot position: 850000
Projection revision: 3

Read model snapshot: state applied through position 850000
Checkpoint: lastPosition = 850000
Replay next: 850001 onward
```

The snapshot and checkpoint must be consistent. If the snapshot includes data through `850000` while the checkpoint records `849999`, event `850000` could be applied twice. If the checkpoint records `850001` while the snapshot only reached `850000`, event `850001` could be skipped. Create the snapshot and checkpoint in the same transaction or use a snapshot process with a manifest/version confirming the pair matches.

For large projections, build the new read model in a separate table or generation. Once the rebuild finishes and catches up with the source, switch read traffic to the new generation via a controlled cutover. This prevents users from reading data that is being wiped and rebuilt.

## 11. Rebuilding when projection logic changes

A checkpoint reflects the progress of a specific version of projection logic. If you change how totals are computed, filtering rules, or how events are interpreted, the old checkpoint does not prove the read model was built under the new logic.

Manage `projection_revision` or generations. On incompatible logic changes, you can:

- Create a new projection with a new name/generation, replay from the event source, and switch readers to the new projection.
- Build a new snapshot using the new logic and persist the corresponding checkpoint.
- Run a data migration if the change can be transformed safely without replaying.

Do not simply increment the checkpoint's revision while keeping old data intact if the new logic requires recomputing existing fields. A new revision must correspond to a fully rebuilt or migrated read model.

When changing event structures, serializers, or class names, ensure the replay source can still deserialize older events. This is why projection rebuilds must be coordinated with event payload versioning strategies.

## 12. Monitoring projection lag

Checkpoints are not only for restarts; they are also signals for measuring how well the read model is keeping up with the source.

Metrics to observe:

- **Checkpoint position:** the last committed position per projection/stream.
- **Source head:** the latest readable position from the source.
- **Projection lag:** distance between source head and checkpoint, if both share the same ordering domain.
- **Processing rate:** number of events the projection processes over a time interval.
- **Oldest pending event:** age of the oldest unapplied event.
- **Gap count:** number of streams detecting missing sequences or out-of-order events.
- **Failure/retry count:** number of projector failures and event redeliveries.
- **Rebuild duration:** time required to rebuild a projection or new generation.

Do not compute lag by arbitrarily subtracting timestamps when event time and processing time mean different things. With Kafka, compare offsets per partition. With per-aggregate sequences, there is no single global source head without explicit aggregation.

Read models can be eventually consistent rather than immediately consistent. Screens or APIs needing awareness of this delay can display the last updated timestamp or indicate the projection is catching up. If business rules require read-your-writes, return provisional state from the command result or wait for the projection to reach a specific version before reading.

## 13. Testing projection checkpoints

Testing that a listener was invoked is not enough to prove checkpoints work properly. Verify consistency among the read model, checkpoint, and event source under failure scenarios.

| Scenario | What to confirm |
| --- | --- |
| First event | Checkpoint is created with the initial position and advances after projection commit |
| Subsequent event | Read model and checkpoint update together |
| Duplicate event | Older event does not modify the read model again |
| Gap in sequence | Checkpoint does not jump past the missing position |
| Projection throws exception | Read model and checkpoint roll back together |
| Error writing checkpoint | Read model changes also roll back |
| Two concurrent events on same stream | Lock/version prevents double or out-of-order updates |
| Restart | Projection resumes from the committed checkpoint |
| Snapshot/rebuild | Snapshot position and checkpoint match |
| New projection revision | Read model is rebuilt or migrated according to new logic |
| Broker ack/offset | Database commits before acknowledgement; redelivery does not corrupt data |

Run integration tests against a real database or a database matching deployment to test transactions, unique constraints, and locking. Tests using only mock repositories do not prove that two updates roll back atomically.

## 14. Common design mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Storing checkpoints in RAM | Restarts lose progress | Persist checkpoints durably |
| Updating read model and checkpoint in two separate transactions | State can diverge after a crash | Update both in the same transaction |
| Using timestamps or UUIDs as ordering positions | Cannot reliably determine the next event | Use an ordered sequence/offset |
| Using one checkpoint for multiple partitions without shared ordering | Events are missed or applied out of order | Store a separate checkpoint per partition |
| Skipping a gap and advancing the checkpoint | Missing events may be skipped permanently | Block progress and recover missing events |
| Checking duplicates only by in-memory event ID | Duplicates after restart can still be applied | Use durable checkpoints or inboxes |
| Committing broker offsets before the database | Messages are marked done even though read model wasn't updated | Commit database first, then acknowledge |
| Resetting checkpoint while keeping read model | Old events are reapplied over existing data | Rebuild/migrate read model in sync with checkpoint |
| Keeping old checkpoint after changing projection logic | Read model holds old logic while appearing current | Manage revisions and rebuild |
| Treating the Event Publication Registry as an event store | Cannot arbitrarily replay completed event history | Use a replayable event/snapshot source |

## 15. Projection checkpoint implementation workflow

When building a read model that needs resume and rebuild capabilities, follow these steps:

1. Identify the projection, event source, and ordering unit guaranteed by the source.
2. Choose an appropriate cursor: aggregate version, broker partition offset, or stream position.
3. Design the checkpoint table keyed by projection and stream, including revision/generation where needed.
4. Build an idempotent projector handling duplicates, gaps, and out-of-order events.
5. Update the read model and checkpoint within the same database transaction.
6. Wire the Spring Modulith listener to the projector and select the appropriate transaction phase.
7. If consuming from a broker, acknowledge/commit offsets only after the read model transaction succeeds.
8. Design resume, snapshot, and rebuild procedures for when checkpoints or projection logic change.
9. Test duplicates, gaps, concurrency, rollbacks, restarts, and replays.
10. Monitor checkpoint lag, failed events, backlogs, and rebuild duration.

Checkpoints make read-model progress durable and observable. When checkpoint positions accurately reflect source ordering, commit atomically with projection data, and are paired with duplicate/gap handling, the application can continue building read models after failures or restarts while keeping query data consistent.
