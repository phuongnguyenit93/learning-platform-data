# Rebuilding Projections

In an event-driven architecture, a projection is a data structure built from business events to serve queries. A read model can be an aggregated table, a per-aggregate status record, a search index, or a screen-optimized view. When a projection has incorrect data, calculation logic changes, or new fields must be added, the application must have a controlled way to rebuild the projection.

Rebuilding a projection is the process of recreating a read model from an authoritative data source, then cutting queries over to the new version. With Spring Modulith, application events and listeners keep projections updated as business state changes. For reliable rebuilds, you must identify a replayable historical source, control ordering and safe idempotency, and decouple the build process from the moment the read model switches into active service.

## 1. What are projections and read models?

A projection is the result of applying one or more events to a data structure serving queries. For example, the Orders module emits events such as OrderPlaced, OrderPaid, and OrderCancelled. A projection can aggregate the current status of an order so screens read quickly without querying multiple aggregates or running complex joins.

~~~text
Command / business logic
       |
       v
Aggregate updates state
       |
       v
Application event
       |
       +--------------------------+
       |                          |
       v                          v
Internal listener           Externalization
       |                          |
       v                          v
Read model / projection       Other systems
       |
       v
Query API / UI screen
~~~

Projections typically have these characteristics:

- Derived from business data or events.
- Structured to fit specific queries.
- Can be deleted and recreated if the data source is sufficient to reconstruct them.
- Can lag behind write state due to asynchronous listener processing.
- Multiple distinct projections can be built from the same set of events.

A read model is a data model designed for reading. A projection is the process or result of projecting data into that model. In many applications the two terms are used nearly interchangeably, though it helps to distinguish them during design: the read model is the query structure; the projection handler is the component updating that structure.

## 2. When is a rebuild needed?

Rebuilding is useful when:

- Projection calculation logic changed or a bug produced incorrect data.
- The read model needs new fields or a structural change.
- A search index or summary table must be recreated after an incident.
- A dataset was accidentally deleted or drifted out of consistency with the business source.
- Migrating to a new schema when an in-place migration cannot be performed safely.
- Verifying that the current projection can be reproduced from retained data sources.

Do not rebuild merely because a few records are lagging if normal listeners can recover the incomplete publications on their own. A full rebuild can consume heavy resources, increase database load, and introduce risk when replacing a read model actively serving queries.

Before choosing a rebuild, define its scope: a single aggregate, a tenant, a partition, a single projection type, or the entire read model. Smaller scopes usually reduce duration and operational impact.

## 3. Choosing a rebuildable data source

A rebuild is only accurate when there is a data source sufficient to reconstruct the output. There are three common sources:

| Source | How it is used | Limitations to understand |
|---|---|---|
| Current write data (source of truth) | Read current aggregates or business tables and compute the new read model | Restores only current state; cannot reconstruct all historical states if the source does not retain history |
| Event store or retained event log | Replay events in order to reconstruct the projection | Requires retention; old schemas may need upcasting and ordering must be defined |
| Snapshot combined with remaining events | Restore snapshot at a checkpoint, then apply events after the checkpoint | Requires a consistent checkpoint and knowing exactly which events were already included |

A critical distinction is the **Spring Modulith Event Publication Registry**. The registry tracks publications of application events to listeners, especially completed or incomplete status for recovering event delivery. It is not by default an event store holding complete business history and should not be treated as a source for replaying all events from the beginning. Completed publications are generally not a complete historical archive for rebuilds.

Similarly, a Kafka topic is only a replay source within the limits of data still retained on the topic or archived elsewhere. If retention has deleted old records, you cannot assume the topic still holds enough history to reconstruct the projection. Before choosing Kafka as a rebuild source, verify retention, compaction, consumer offsets, and archive storage policies.

If only current business tables exist, the rebuild must read from those tables or an authoritative source API. If history must be reconstructed, you need an event store, audit log, or archive containing all events. Lost intermediate states cannot be inferred from a current snapshot.

## 4. Designing replayable projection handlers

Listeners updating projections should be idempotent or guard against duplicate events. An example handler:

~~~java
@Component
class OrderSummaryProjection {

    private final OrderSummaryRepository summaries;
    private final ProcessedEventRepository processedEvents;

    OrderSummaryProjection(
            OrderSummaryRepository summaries,
            ProcessedEventRepository processedEvents) {
        this.summaries = summaries;
        this.processedEvents = processedEvents;
    }

    @ApplicationModuleListener
    @Transactional
    void on(OrderPaid event) {
        if (processedEvents.exists(event.eventId())) {
            return;
        }

        summaries.markPaid(
            event.orderId(),
            event.paidAt(),
            event.amount()
        );

        processedEvents.record(event.eventId());
    }
}
~~~

This is an illustrative example using application-defined repositories. Updating the projection and recording the processed event ID must occur in the same transaction if they share a database. If the process stops between the two operations, transaction rollback prevents partial state.

For events representing state transitions, the handler should be able to apply the same event multiple times without duplicating results. For example, setting status to PAID keyed by event ID can be safer than incrementing a counter on every event receipt. If the projection must accumulate amounts, deduplication or version checks are required so the same event is never added twice.

You can use the aggregate version to skip stale events or detect out-of-order events:

~~~java
if (event.aggregateVersion() <= current.version()) {
    return;
}

if (event.aggregateVersion() != current.version() + 1) {
    throw new OutOfOrderEventException(event.aggregateId());
}

projection.apply(event);
~~~

This rule only applies when the event contract has contiguous aggregate versions and the projection must process every version in order. If events may be skipped or coalesced, define different semantics instead of applying one uniform version check to every projection type.

## 5. Separating the live projection from the rebuilding projection

Do not truncate a table serving live queries and rebuild in place if the application must continue serving users. A safer approach is creating a new projection generation, building and verifying it separately, then switching queries to the new generation.

Example schema:

~~~sql
CREATE TABLE order_summary_projection (
    generation_id VARCHAR(40) NOT NULL,
    order_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(19, 4) NOT NULL,
    last_event_version BIGINT NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (generation_id, order_id)
);

CREATE TABLE projection_generation (
    projection_name VARCHAR(100) PRIMARY KEY,
    active_generation VARCHAR(40) NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

The application queries the read model via the active generation. During a rebuild, the worker writes to a new generation, e.g. **g2026-11-rebuild-02**. The old generation continues serving queries until the new generation is verified and cut over.

~~~text
                    +------------------------+
Query API --------->| Active generation: g01 |
                    +------------------------+
                               |
                               v
                       Projection table

Rebuild worker ---->| New generation: g02   |
                    +------------------------+
                               |
                               v
                       Projection table

Verify g02
    |
    v
Switch active generation to g02
    |
    v
Query API reads g02
~~~

The active generation record acts as a control pointer. Switching the pointer in a short transaction ensures all new queries use the new generation consistently. If the application caches the generation ID, use an invalidation mechanism or appropriate cache TTL so instances do not keep reading the old generation for too long.

Do not delete the old generation immediately after cutover. Retain it for the agreed rollback window, then clean it up once you are certain no queries or workers are still using it.

## 6. Rebuilding from current data sources

If the authoritative source is current business tables, a rebuild can paginate through them, transform each record into the read model, and write to the new generation.

Pseudo-code example:

~~~java
void rebuildFromCurrentState(String generationId) {
    UUID cursor = null;

    while (true) {
        List<OrderState> page =
            orderRepository.findNextPage(cursor, 500);

        if (page.isEmpty()) {
            break;
        }

        List<OrderSummary> summaries = page.stream()
            .map(order -> projectionMapper.toSummary(generationId, order))
            .toList();

        projectionRepository.upsertAll(summaries);
        cursor = page.getLast().id();
    }
}
~~~

This is an illustrative algorithm; pagination APIs and `getLast()` depend on Java/repository versions. In real implementations, use keyset pagination with a stable order, such as by ID or a chosen key pair. Avoid offset pagination over large mutating datasets because records can be skipped or read twice when rows are inserted or deleted between pages.

If the source changes during the rebuild, initial page reads may not represent a consistent point in time. You can use one of these approaches:

- Read from a consistent database snapshot if the database supports it and rebuild duration permits.
- Record a checkpoint or watermark at start time, then apply changes occurring after the checkpoint.
- Run the new generation rebuild alongside live-updating listeners, then catch up the delta before cutover.

Do not assume scanning all pages once is sufficient if business operations continue writing data during the rebuild.

## 7. Rebuilding via event replay

If a complete event store or log exists, a projection can be rebuilt by replaying events in the required order. Each event is deserialized according to its schema, transformed if the contract has evolved, and applied to the new projection.

A general replay workflow:

1. Select a checkpoint or starting position.
2. Create a new generation and record rebuild metadata.
3. Read events in the defined order, typically per aggregate or stream.
4. Deserialize and upcast older events if schemas changed.
5. Apply events to the new projection generation.
6. Persist checkpoints periodically so work can resume if a worker stops.
7. Verify counts, aggregates, and business invariants.
8. Catch up new events generated after the watermark.
9. Switch the active generation once synchronized.

~~~text
Event store / retained log
          |
          v
   Read from checkpoint
          |
          v
   Deserialize / upcast
          |
          v
   Apply projection handler
          |
          v
   New projection generation
          |
          v
   Validate and catch up
          |
          v
       Cutover
~~~

Do not arbitrarily replay events from a Kafka consumer group serving production if altering offsets could disrupt active consumers. Use a dedicated consumer group for rebuilds, or a dedicated replay tool. The rebuild group's offsets must be independent of the group serving live traffic.

When replaying from partitioned logs, establish ordering rules. Kafka guarantees order within a single partition, not globally across multiple partitions. If a projection aggregates across multiple aggregates, it can process partitions or aggregates in parallel when updates do not depend on global order. If the projection requires global ordering, the source must provide a global sequence or authoritative ordering mechanism.

## 8. Synchronizing new events during a rebuild

A difficult problem is that new events keep arriving while the new generation is rebuilding. If new events are ignored, the new generation is already stale upon completion. If you replay history and receive live events simultaneously without a checkpoint, the same event can be applied twice or out of order.

A common strategy uses a watermark:

- Record position or sequence **W** when the rebuild starts.
- Replay history up to exactly W into the new generation.
- Meanwhile, buffer or consume events after W into a catch-up area.
- After history replay finishes, apply the events after W in order.
- Once catch-up is nearly caught up with the live stream, pause or briefly coordinate the switchover via the chosen mechanism.
- Verify the new generation has caught up, then switch the active pointer.

~~~text
Live event stream:  ... e101 e102 e103 e104 e105 e106 ...
                         |                    |
                         W                    |
                         |                    |
Rebuild history --------+---- replay to W     |
Catch-up buffer ------------------ e104 e105 e106
                                      |
                                      v
                                Apply in order
                                      |
                                      v
                                  Cutover
~~~

The watermark must belong to the same determinable ordering. For Kafka, offsets per partition form a vector watermark rather than a single number. For a per-aggregate event store, you can use each aggregate's stream version. Never add or compare offsets from different partitions as if they were a single global sequence.

Prevent events from being applied twice at boundary W. You can use an inbox/event ID or store checkpoints per generation. When an event appears in both replay and catch-up, deduplication must discard the duplicate application without dropping new events.

## 9. Verifying consistency before cutover

A new generation should only be activated after evidence confirms it is correct. Depending on the projection, checks can include:

- Record counts by status or business group.
- Total amounts, item counts, or key aggregates.
- No duplicate keys or records missing required fields.
- Generation version or watermark has reached the required level.
- No unresolved failed events awaiting a decision.
- Sample queries return results matching the authoritative source.
- Comparison between old and new generations to understand intentional differences.

Not every value in the new projection must match the old projection. If the rebuild's goal was fixing a bug or changing calculation logic, differences may be expected. In that case, define new invariants and classify known deltas before cutover.

A rebuild metadata table can track status:

~~~sql
CREATE TABLE projection_rebuild_run (
    rebuild_id VARCHAR(40) PRIMARY KEY,
    projection_name VARCHAR(100) NOT NULL,
    generation_id VARCHAR(40) NOT NULL,
    source_checkpoint VARCHAR(300),
    status VARCHAR(30) NOT NULL,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP
);
~~~

Statuses can include **STARTED**, **REPLAYING**, **CATCHING_UP**, **VALIDATING**, **READY**, **ACTIVE**, **FAILED**. Metadata lets operations see which rebuild is running, how far the source has been read, and whether it can resume or must restart.

## 10. Cutover and rollback

Cutover is the moment queries switch from the old generation to the new generation. Choose this moment after the new generation has been verified and has caught up with live traffic.

A cutover procedure can include:

1. Ensure the new generation has completed replay and catch-up.
2. Verify live listeners are updating the target generation or both generations per the chosen strategy.
3. Block or coordinate concurrent updates during the cutover window if needed.
4. Update the active generation in a short transaction.
5. Verify query instances are reading the new generation.
6. Monitor query errors, latency, and discrepancies after cutover.
7. Retain the old generation for rollback during the defined window.

To roll back, point the active pointer back to the old generation. However, the old generation may have stopped receiving events after cutover. Before switching back, determine how to bring it to current state: continue dual-writes, replay events after the checkpoint, or rebuild again. Pointing back to stale data without catching up can regress the read model's state.

Do not delete the old generation before the rollback window expires and you confirm no readers are still using it.

## 11. Recovering when a rebuild fails

Rebuilds can fail due to bad data, incompatible schemas, database overload, poison events, or worker termination. Define how to continue:

- Persist checkpoints periodically and resume from a checkpoint only if apply operations are idempotent.
- Record failed events, source positions, and failure reasons for investigation.
- Rate-limit reads/writes to avoid impacting production workloads.
- Use a lease or lock to prevent two workers from rebuilding the same generation concurrently.
- Allow cancelling a failed generation and starting a new one without affecting the active generation.
- Mark READY only after completing replay, catch-up, and validation.

If an event cannot be deserialized, do not silently skip it. Determine whether it is a contract error, corrupted data, or an unsupported schema version. You can upcast older events to the new internal model or route failed events to quarantine with auditing. Skipping events can leave the projection inconsistent with business reality.

## 12. Observing rebuilds and controlling load

A long-running rebuild needs metrics and logs to track progress and system impact:

| Metric | Meaning |
|---|---|
| Rebuild progress | Records processed versus total or target checkpoint |
| Source checkpoint | Position read in database/event log/Kafka |
| Catch-up lag | Distance between new generation and live stream |
| Processing rate | Events/records processed per second |
| Failure count | Failed or retried records |
| Projection write latency | Impact of rebuild on the database |
| Active generation | Generation currently serving queries |
| Rebuild duration | Elapsed time from start to READY/ACTIVE |

Logs should include rebuild ID, projection name, generation ID, source checkpoint, event ID, aggregate ID, and failure reason. Avoid logging full sensitive payloads.

Limit concurrency and batch size so the rebuild does not exhaust the application's connection pool or I/O. For large projections, run a dedicated worker or schedule during maintenance windows. Monitor read API query latency throughout the process to detect user-facing impact.

## 13. Testing projection rebuilds

A useful test suite should verify:

1. Create a sample event sequence and verify the projection after sequential application.
2. Re-apply the same events and confirm the result is unchanged when handlers are idempotent.
3. Rebuild a new generation from historical sources and compare with expected results.
4. Stop the worker mid-run and resume from checkpoint without losing or duplicating data.
5. Emit new events during the rebuild and confirm catch-up neither drops nor double-applies them.
6. Verify old events requiring upcasting still produce the right projection.
7. Simulate poison/corrupt events and confirm failures are recorded rather than silently skipped.
8. Test cutover switching queries to the new generation and confirm rollback does not regress state.
9. Confirm the active generation continues serving queries if the new generation fails.
10. Verify rebuild load limits keep read API latency within thresholds.

Use mock clocks, source fixtures, and test checkpoints in unit tests to control time and ordering. Integration tests must verify transactions, persistence, event listeners, and how generations are switched.

## 14. Pre-production rebuild checklist

Before starting, answer:

- Which projection needs rebuilding and what is the data scope?
- Is the authoritative source current tables, an event store, Kafka retention, or an archive?
- Does that source have sufficient history and preserve required ordering?
- How are old event schemas deserialized/upcasted?
- How is the new generation isolated from the active generation?
- Which sequence or offset defines the watermark/checkpoint?
- How are new events arriving during the rebuild caught up?
- Are handlers idempotent and do they deduplicate events?
- Which validations gate READY status?
- How are cutover, rollback, and old generation retention executed?
- Who monitors progress, errors, database load, and backlog?

Rebuilding a projection is a data process with a clear source, checkpoints, and cutover point. When using an appropriate historical source, isolating a new generation, handling duplicate events safely, catching up live changes, and validating before cutover, read models can be regenerated while maintaining query availability in a Spring Modulith application.

