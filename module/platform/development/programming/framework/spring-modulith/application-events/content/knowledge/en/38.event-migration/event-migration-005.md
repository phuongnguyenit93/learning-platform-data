# Dual Consume

Dual consume is a migration strategy in which the new system ingests the same stream of business events from two consumption paths during a transition period. These two paths may be an old broker and a new broker, an old event contract and a new one, or an old consumer and its replacement. The goal is to verify readability, compare outputs, and transfer processing ownership without disrupting business operations.

Dual consume does not mean both consumers are free to trigger side effects on the same data. If both post ledger entries, deduct inventory, or capture payments, a single event can produce duplicate effects. Therefore, the strategy must explicitly define which consumer holds write ownership, which consumer runs in shadow mode only, how the same event is recognized across both sources, and what criteria govern ownership transfer.

In Spring Modulith, application events let modules communicate via business contracts. When migrating event sources or messaging adapters, you can place old and new adapters at the two entry points, normalize payloads into the same internal model, and pass them to the application service. The Event Publication Registry helps track publications within the application; it does not coordinate offsets across two brokers, compare two consumers, or replace idempotency mechanisms.

## 1. Why use dual consume?

A direct cutover from an old consumer to a new consumer carries risk: contracts may differ, routing may be misconfigured, the new consumer may lag, or a subset of events may be dropped. Dual consume creates an observation window to validate the new path before it becomes the primary processing path.

Common goals include:

- Moving from an old broker to a new broker while maintaining business processing.
- Replacing an old consumer with a new implementation while comparing results.
- Transitioning from an old payload version to a new contract.
- Changing how application events are externalized while still draining messages remaining in old queues.
- Moving a group of events from a monolith to a dedicated service.
- Testing throughput, latency, and error behavior of a new consumer before cutover.

Dual consume is especially helpful when events can be replayed and consumers can run in parallel for a bounded period. However, it requires a clear plan for write ownership, identity, ordering, checkpoints, and rollback. Otherwise, the transition period can create two competing data sources.

## 2. Distinguishing dual consume, dual publish, and shadow consume

These terms are often used together but describe distinct behaviors:

| Strategy | Behavior | Purpose |
|---|---|---|
| Dual publish | Producer emits the same logical event to two targets | Feed both old and new paths |
| Dual consume | System reads from two sources or two contracts | Parallel ingestion during migration |
| Shadow consume | New consumer reads and computes results without business side effects | Compare correctness and performance |
| Active dual consume | Both paths are read, while write ownership is coordinated or deduplicated | Controlled transition when both paths must run |

Dual publish is a producer-side decision; dual consume is a consumer-side decision. Both can be used in the same migration, provided bridges avoid loops: a consumer reads the old broker and publishes to the new broker, and a new consumer publishes back to the old broker.

Shadow consume is a safe starting point: the new consumer receives event copies, deserializes them, and runs computation logic in isolation without sending payments, updating inventory, or sending real notifications. Once results have been compared long enough, the new consumer can move to active mode.

Never label two consumers writing to the same database as shadow mode. If the new consumer writes real business data, it produces side effects and requires ownership/idempotency mechanisms like any active consumer.

## 3. Two-path consumption model

Suppose the system is migrating the `OrderPaid` event from an old broker to a new broker. Producers may send events to the old source; replication/a bridge or a new producer also delivers the logical event to the new source. Two adapters receive messages and normalize them into a single internal contract.

~~~mermaid
flowchart TD
    P["Producer / source event"] --> L["Legacy broker"]
    P --> N["New broker"]
    L --> LA["Legacy consumer adapter"]
    N --> NA["New consumer adapter"]
    LA --> C["Canonical event"]
    NA --> C
    C --> H["Application service"]
    NA -. "shadow mode" .-> S["Shadow result store"]
    S --> D["Result comparison"]
    H --> DB["Business database"]
~~~

The diagram shows how two entry points can represent the same logical event. During the shadow phase, the new path can write outputs to a shadow store or emit traces/metrics for comparison while the legacy path retains business update ownership.

Another design has both adapters invoke the same application service backed by an inbox and unique constraint. This fits active dual consume, provided a shared idempotency key identifies both copies. If the two brokers assign different message IDs, relying solely on broker message IDs will not deduplicate across sources.

## 4. Defining source of truth and write ownership

Before running two consumers, answer: in each phase, which component is permitted to execute business side effects?

An ownership matrix helps:

| Phase | Old consumer | New consumer | Business write ownership |
|---|---|---|---|
| Baseline | Active | Not running | Old consumer |
| Shadow | Active | Read-only/shadow | Old consumer |
| Cutover | Stopped or draining | Active | New consumer |
| Rollback | Re-activated from checkpoint | Stopped or shadow | Old consumer |
| Completed | Shut down | Active | New consumer |

Do not leave ownership solely in documentation or an uncoordinated per-instance setting. Enforce clear deployment and operational controls: feature flags, consumer groups, routing policies, leases, or a persisted and governed cutover state.

If both consumers must be active briefly, every side effect must be protected by cross-path idempotency. For non-repeatable actions like payment capture, prefer a single active writer while keeping the other consumer in shadow mode.

## 5. Normalizing both contracts to an internal model

During a contract migration, old and new payloads may differ in field names, types, or envelope shapes. Business services should not know details of both versions. Each adapter should translate source payloads into an internal canonical event or command.

Example:

~~~java
public record CanonicalOrderPaid(
    String logicalEventId,
    String orderId,
    BigDecimal amount,
    String currency,
    Instant occurredAt,
    String source,
    int sourceSchemaVersion
) {}
~~~

Legacy and new adapters implement separate mappers:

~~~java
@Component
class LegacyOrderPaidMapper {

    CanonicalOrderPaid map(LegacyOrderPaidV1 payload) {
        return new CanonicalOrderPaid(
            payload.eventKey(),
            payload.orderNumber(),
            new BigDecimal(payload.totalAmount()),
            payload.currencyCode(),
            payload.paidAt(),
            "legacy",
            1
        );
    }
}

@Component
class NewOrderPaidMapper {

    CanonicalOrderPaid map(OrderPaidV2 payload) {
        return new CanonicalOrderPaid(
            payload.eventId(),
            payload.orderId(),
            payload.amount(),
            payload.currency(),
            payload.occurredAt(),
            "new",
            2
        );
    }
}
~~~

`logicalEventId` must identify the same business action across both paths. If old and new events do not share an ID, generate a mapping ID in the bridge/producer or derive a contract-approved stable business key. Never synthesize an ID from mutable fields such as message receive timestamp or display values.

The `source` and `sourceSchemaVersion` fields are useful for logs, traces, and comparisons, but must not become part of the idempotency scope when preventing duplicate processing across sources. Putting `source` into the unique key treats legacy and new copies as two separate tasks.

## 6. Designing cross-source identity and deduplication

In dual consume, the same event can arrive from the old broker and the new broker with different delivery tags, offsets, or message IDs. Transport identifiers only have meaning within their own source. A stable logical event identity is needed to recognize both copies.

A deduplication key can look like:

~~~text
(consumer_id, logical_event_id)
~~~

If event IDs are only unique per producer, include producer identity in the logical key. If one logical event legitimately triggers multiple distinct side effects, `consumer_id` must distinguish each consumer/handler.

Example inbox table:

~~~sql
CREATE TABLE consumed_events (
    consumer_id       VARCHAR(120) NOT NULL,
    logical_event_id  VARCHAR(180) NOT NULL,
    processed_at      TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_id, logical_event_id)
);
~~~

The consumer attempts an atomic insert of the key. If the insert succeeds, it is entitled to execute the side effect within the same transaction; if the key already exists, delivery from the other path is recognized as a duplicate.

The inbox marker and business update must commit together when sharing a database. If the marker commits first and the business update fails, later deliveries will be skipped even though the work never completed. If the side effect lives in an external system, pass the same idempotency key to the target system or build a reconciliation workflow.

If two payloads share the same `logicalEventId` yet differ in content, never silently treat the second as a valid duplicate. Compare payload hashes or key business fields, record a contract conflict, and quarantine the event for investigation.

## 7. Shadow consume and result comparison

Shadow consume verifies the new consumer before granting write ownership. The new consumer receives the same events, runs mapping and computation logic, and writes outputs to a separate shadow area or emits metrics/traces only.

Example comparison of inventory reservation outcomes:

| Attribute | Old consumer | New consumer |
|---|---|---|
| orderId | ORD-42 | ORD-42 |
| sku | SKU-7 | SKU-7 |
| quantity reserved | 2 | 2 |
| reservation outcome | RESERVED | RESERVED |
| resulting available stock | 8 | 8 |

Comparison outcomes should distinguish:
- **Match:** both paths yield the same business outcome.
- **Mismatch:** same input yields different outcomes.
- **Missing:** one path has not processed or produced a result within the wait window.
- **Invalid comparison:** missing logical ID or unnormalizable payload.

Do not compare only received message counts. Two consumers can receive the same number of messages while having different event sets, different ordering, or different business results. Compare by `logicalEventId` and business key.

Shadow handlers must never call external APIs with real side effects. If downstream integration must be tested, use a sandbox or controlled mock service. Shadow results must be stored separately with TTL/cleanup so they are never mistaken for production data.

## 8. Synchronizing state and catching up with the stream

When a new consumer starts reading, it may lack baseline state accumulated by the old consumer. Starting the new consumer solely from current events can leave projections or workflows missing historical data.

A migration typically combines a snapshot/backfill with the event stream:

1. Capture a consistent snapshot of baseline data.
2. Record the event source's watermark or checkpoint at snapshot time.
3. Load the snapshot into the new consumer's state.
4. Read events after the watermark to apply incremental changes.
5. Compare results against the old consumer.
6. Handle gaps or duplicate events around the snapshot/stream boundary.

Watermarks must be meaningful for the source. A Kafka topic offset cannot be compared directly to a RabbitMQ sequence or database timestamp. Across differing sources, use logical event IDs, aggregate sequences, or a checkpoint mapping recorded by the bridge.

Do not rely solely on timestamps to prove catch-up. Producer and consumer clocks can skew, events can arrive late, and multiple events can share the same timestamp. Use per-aggregate sequences/versions or a checkpoint mechanism with clear semantics.

## 9. Ordering when reading from two sources

Two brokers or two consumer groups do not guarantee the same observed order. `OrderPaid` may arrive from the new broker before `OrderPlaced` is replayed from the old broker, or the two paths may have different latencies.

If business logic depends on order, events should carry an aggregate ID and monotonically increasing sequence/version. Consumers check the version before applying:

- Version equals current version + 1: apply normally.
- Version less than or equal to processed version: duplicate/stale per policy.
- Version greater than next expected version: gap detected, wait for missing event or resync.

Do not use independent offsets from two brokers to establish a shared order. Nor should message arrival time serve as business order. If two events for the same aggregate are processed concurrently, use partitioning, per-aggregate serialization, or optimistic locking to protect state.

Even while dual consume runs in shadow mode, the new consumer must still validate ordering for accurate comparison. Ignoring gaps in shadow mode can misattribute ordering differences to business logic mismatches.

## 10. Transferring ownership (cutover)

Cutover is the point where side-effect ownership shifts from the old consumer to the new consumer. It requires an explicit procedure with checkpoints and stop criteria.

A reference sequence:

1. Ensure the new consumer can read current payloads and contracts.
2. Run shadow mode long enough to observe all event categories, peak loads, and error branches.
3. Resolve mismatches, missing events, and backlogs.
4. Choose a reconcilable checkpoint/watermark.
5. Stop receiving new events on the old consumer or switch routing via the designed mechanism.
6. Drain in-flight deliveries and confirm publications/offsets have completed up to the checkpoint.
7. Enable write ownership on the new consumer from the continuation point.
8. Monitor duplicates, gaps, latency, error rates, and business outcomes.
9. Keep the old path recoverable throughout the defined rollback window.

Do not switch the new consumer to active mode merely because shadow dashboards look green. Verify it has caught up, holds complete baseline state, and has processed critical events up to the checkpoint.

If the broker does not support an atomic swap between stopping the old consumer and starting the new consumer, a brief overlap or gap window may occur. Overlap requires deduplication; gaps require checkpointing/replay. Choose the controllable risk and document it clearly in the runbook.

## 11. Rollback after cutover

Rollback is not merely turning the old consumer back on. While the new consumer was writing data, the old consumer may not know about those changes. If both resume from different checkpoints, state can diverge.

Before cutover, determine:
- How events processed by the new consumer are recorded.
- How the old consumer catches up on events past the checkpoint.
- Whether the old version can read state written by the new version.
- How to prevent both old and new consumers from writing simultaneously during rollback.
- Which conditions require replay or projection rebuilds.

If the new consumer ran only in shadow mode, rollback is straightforward because no business side effects occurred. Once active, perform controlled ownership handoff: drain the new consumer, determine the last checkpoint, let the old consumer catch up, and only then re-enable writes.

Do not delete inbox/deduplication records during rollback. Those records act as the safeguard preventing already-processed events from being reapplied. Retention must span the full retry, replay, and rollback horizon.

## 12. Dual consume in Spring Modulith

In a Spring Modulith application, you can retain the legacy event adapter while adding the new event adapter. Both adapters convert payloads to a canonical event and invoke a shared application service.

~~~java
@Component
class LegacyOrderPaidListener {

    private final OrderPaidMapper mapper;
    private final OrderPaidApplicationService service;

    LegacyOrderPaidListener(
            OrderPaidMapper mapper,
            OrderPaidApplicationService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = "legacy.orders.paid")
    void on(LegacyOrderPaidV1 payload) {
        service.handle(mapper.fromLegacy(payload));
    }
}

@Component
class NewOrderPaidListener {

    private final OrderPaidMapper mapper;
    private final OrderPaidApplicationService service;

    NewOrderPaidListener(
            OrderPaidMapper mapper,
            OrderPaidApplicationService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @KafkaListener(
        topics = "orders.paid.v2",
        groupId = "accounting-v2"
    )
    void on(OrderPaidV2 payload) {
        service.handle(mapper.fromNew(payload));
    }
}
~~~

This example illustrates two transport adapters; container configuration, acknowledgement modes, and Kafka/RabbitMQ dependencies must match the real application. Neither adapter should contain separate business rules. They are responsible for receiving messages, validating envelopes, mapping to the canonical model, and propagating errors appropriately.

The application service enforces idempotency and transactions:

~~~java
@Service
class OrderPaidApplicationService {

    private final ConsumedEventRepository inbox;
    private final AccountingRepository accounting;

    OrderPaidApplicationService(
            ConsumedEventRepository inbox,
            AccountingRepository accounting) {
        this.inbox = inbox;
        this.accounting = accounting;
    }

    @Transactional
    public void handle(CanonicalOrderPaid event) {
        if (!inbox.registerIfAbsent(
                "accounting",
                event.logicalEventId())) {
            return;
        }

        accounting.record(
            event.orderId(),
            event.amount(),
            event.currency()
        );
    }
}
~~~

`registerIfAbsent` is an application-implemented abstraction backed by a unique constraint and atomic insert. This example assumes `inbox` and `accounting` share the same database transaction manager. If side effects reside in another system, use a target-side idempotency key or durable workflow.

If a listener runs via Spring Modulith `@ApplicationModuleListener`, it listens to internal application events. `@RabbitListener` and `@KafkaListener` are adapters receiving messages from brokers. Do not confuse these three listener types or assume they share identical acknowledgement, transaction phase, and retry semantics.

## 13. Role of the Event Publication Registry

The Event Publication Registry tracks publications of application events to listeners managed by Spring Modulith. It helps identify incomplete publications and recover them using configured mechanisms.

During dual consume, separate three distinct states:

| State | Owning component | Meaning |
|---|---|---|
| Local event publication | Spring Modulith registry | Whether the internal event was delivered to its listener |
| Broker delivery/offset | Broker and consumer adapter | Whether the message was delivered/acked or offset committed |
| Business processing | Application service/inbox | Whether the business side effect was applied for the logical event |

The registry does not unify offsets between Kafka and RabbitMQ. Nor does it know that two messages from two sources represent the same logical event unless adapters supply identity and an inbox. When producers externalize events via a broker, distinguish publisher confirms, broker delivery, and consumer acknowledgements independently.

A local publication marked complete does not prove an external broker consumer finished business processing. Likewise, a broker ack does not prove an entire saga or workflow has finished. Measure and store state at the right boundary.

## 14. Bridge loops and event origin

When using a bridge to move events between old and new brokers, there is a risk of creating loops:

~~~mermaid
flowchart LR
    A["Legacy broker"] --> B["Bridge A to B"]
    B --> C["New broker"]
    C --> D["Bridge B to A"]
    D --> A
~~~

A message can bounce back and forth if bridges do not know it already passed through them. To prevent loops, envelopes should carry source/origin, a migration ID, or a controlled hop list. A bridge must ignore messages whose origin matches its own target or that already traversed the same migration path.

Fields like `origin` and hop count serve routing and observability; they do not replace `logicalEventId`. A message crossing bridges multiple times still needs a stable identity so consumers can deduplicate.

Do not test loops only on the happy path. Tests must simulate already-bridged messages, messages looping back from the target broker, and messages with missing or invalid metadata. If origin cannot be determined, quarantine rather than blindly republishing.

## 15. Error handling, retries, and dead-letter queues across two paths

The two sources may have different retry policies. The old consumer may use a RabbitMQ DLQ; the new consumer may use a Kafka retry topic or another mechanism. Without operational standardization, one event might be retried on both paths and generate duplicate load or side effects.

Align on:
- Transient versus non-recoverable error classifications.
- Attempt limits and backoff per source.
- Preserving logical event ID across retries.
- Recording source, attempt, and dead-letter reason.
- Rules deciding which path is authorized to redrive.
- Handling when the same logical event lands in DLQs on both sources.

When a shadow consumer errors, it must not alter the active consumer's outcome. Record shadow mismatches/failures separately and alert on thresholds. When an active consumer errors, propagate exceptions to the container or retry mechanism; never swallow errors and mark the message complete.

When redriving messages from an old DLQ to the new broker, preserve `logicalEventId` and audit the redrive source. Never generate a fresh event identity just to bypass inbox deduplication.

## 16. Observing the dual consume phase

Dual consume adds message streams and states, so dashboards must separate source, consumer mode, and comparison outcomes.

Useful metrics:

- Messages received from legacy and new sources.
- Lag/offset or queue depth per source.
- Logical events processed per path.
- Counts of match, mismatch, missing, and duplicate results.
- Handler duration and event age by source.
- Retries, dead letters, and incomplete publications.
- Time to catch up to watermark.
- Rate of side effects prevented by inbox deduplication.
- Count of events with different payload hashes sharing the same `logicalEventId`.

Logs and traces should include `logicalEventId`, transport message ID, source, schema version, consumer mode (shadow/active), aggregate ID, sequence, correlation ID, and migration ID. Never put high-cardinality IDs in metric tags; use logs/traces to investigate individual events.

A dashboard showing only aggregate throughput can mask one source lagging or dropping events. Always split metrics by source and compare across aligned time windows or logical checkpoints.

## 17. Testing the dual consume strategy

Tests must cover both payload accuracy and behavior when both paths receive the same logical event.

| Scenario | Given | When | Then |
|---|---|---|---|
| Same event, two sources | Legacy and new payloads share `logicalEventId` | Both adapters receive | Single business side effect |
| Different payload versions | V1 and V2 represent the same event | Mapped to canonical model | Equivalent business values |
| Shadow mode | Old consumer active, new shadow | Same event emitted to both paths | New consumer creates no real side effects |
| Mismatch | Same ID but differing amounts | Comparator checks | Conflict logged and alerted |
| Missing event | One source has not reached watermark | Checkpoints compared | Marked missing, cutover blocked |
| Out-of-order events | Sequence 8 arrives before 7 | Consumer processes | Gap detected or held per policy |
| Concurrent duplicates | Two adapters process same ID in parallel | Competing inbox inserts | Only one transaction wins |
| Rollback | New consumer active, rollback needed | Ownership transfers | Old consumer catches up before writing |
| Bridge loop | Message loops back to origin source | Bridge receives message | Not republished in a loop |
| Redrive | Failed event replayed from DLQ | Active consumer receives again | Side effects are not duplicated |

Integration tests should use real brokers or transports where routing, acknowledgements, and offsets must be verified. Unit tests fit mappers, comparators, and state transitions. Concurrency tests need a real database or compatible environment to verify unique constraints and transaction isolation.

Avoid fixed sleeps to wait for two sources to catch up. Wait on logical event IDs, sequences, or watermarks with bounded timeouts. On timeout, tests should report which source missed which events and which checkpoint was not reached.

## 18. Criteria for ending migration

Do not keep dual consume indefinitely. It increases broker, storage, and observability costs alongside duplicate risks. Agree on exit criteria before starting.

Criteria may include:

- The new consumer reads all supported event contracts.
- Zero unexplained mismatches remain over a representative observation window.
- The new consumer has caught up to checkpoints with stable backlogs.
- Error rates, retries, DLQs, and latency sit within SLOs.
- Write ownership has transferred to the new consumer and idempotency is verified.
- The rollback runbook has been tested.
- Old producers/bridges have stopped emitting or the old source is drained.
- Cleanup is scheduled for obsolete queues, topics, adapters, and migration metrics.

Once migration is complete, remove unused adapters, bridges, and configurations in a controlled release. Do not immediately delete checkpoint data or inbox records if they are still needed for replay, audit, or rollback.

## 19. Common mistakes when implementing dual consume

**Allowing both consumers to write business state.** One event can produce two side effects. Use shadow mode or a single writer, backed by an inbox during overlap.

**Using broker message ID as logical identity.** Two sources usually assign different transport IDs. Preserve `logicalEventId` across the migration.

**Including source in the deduplication unique key.** Legacy and new copies will be treated as two distinct events. Include source only when business logic genuinely requires separate processing per source.

**Comparing offsets across two brokers.** Offsets do not share value domains or semantics. Use logical event IDs, aggregate sequences, or checkpoint mappings.

**Cutting over before the new consumer catches up.** Backlogged events may be missed. Verify watermarks and drains before transferring write ownership.

**Comparing message counts only.** Two sources can miss or duplicate different events. Compare by `logicalEventId` and business outcomes.

**Shadow consumers producing real side effects.** Tests can double-send emails or double-capture payments. Isolate side effects or use a sandbox.

**Failing to prevent bridge loops.** Messages can ping-pong between brokers. Use origin/hop metadata and test loop prevention.

**Clearing the inbox during rollback.** Previously processed events can be reapplied. Retain deduplication records per retention policy.

**Treating the Event Publication Registry as a cross-broker coordinator.** The registry manages Spring Modulith local publications; cross-source offsets, retries, and deduplication need dedicated mechanisms.

## Conclusion

Dual consume enables parallel ingestion from old and new event sources to validate contracts, compare outcomes, and transfer processing ownership safely. The strategy is safe only when source of truth, write ownership, logical event identity, ordering, checkpoints, retries, and rollback plans are explicitly defined.

In Spring Modulith, place source-specific adapters at the integration boundary, normalize payloads to canonical events, and keep business rules and idempotency inside application services. Start with shadow consume, measure mismatches and lag, and cut over once the new consumer has caught up. The Event Publication Registry supports internal publications; inboxes, broker checkpoints, and operational procedures ensure correctness across sources during dual consume.
