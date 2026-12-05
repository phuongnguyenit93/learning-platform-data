# Dual Publish

When migrating an event system from an old broker, topic, exchange, or contract to a new target, producers and consumers often cannot be deployed simultaneously. Some consumers still need events from the old path while new consumers are ready on the new path. **Dual publish** is a temporary strategy of emitting the same business event to both targets during the transition window so two generations of integrations can run in parallel.

In a Spring Modulith application, the business module should continue publishing a single application event under a semantically stable contract. The externalization layer or outbox is responsible for delivering that event to the required destinations. That way, business logic stays unaware of legacy broker details, new broker details, or rollout state. Dual publish is a time-bounded migration strategy; it requires clear rules on authoritative data sources, deduplication, ordering, observability, and a well-defined end date.

## 1. When is dual publish needed?

Dual publish helps when transitioning without halting the entire event stream. Examples include:

- Moving from RabbitMQ to Kafka while legacy consumers cannot migrate immediately.
- Changing topic/exchange or routing conventions while needing time to upgrade individual consumers.
- Transitioning an event contract from an old schema to a new envelope.
- Moving from an old integration platform to a new event platform.
- Migrating consumers to a new read model while comparing results before cutover.

Suppose the Orders module emits `OrderPlaced`. The old system receives events via RabbitMQ exchange `legacy.orders`; the new system receives them via Kafka topic `orders.v2`. During migration, the same order change must reach both paths.

```mermaid
flowchart LR
    A[Orders module] --> B[Application event: OrderPlaced]
    B --> C[Outbox / publisher]
    C --> D[Legacy RabbitMQ route]
    C --> E[New Kafka topic]
    D --> F[Legacy consumers]
    E --> G[New consumers]
```

Both paths receive the same business event, though they may use different envelopes, routing keys, or wire schemas. They must retain a shared business identifier for tracing and deduplication.

## 2. Distinguishing dual publish from dual write

Related concepts carry different risks:

| Concept | Meaning | Primary risk |
|---|---|---|
| Dual publish | Emitting the same event to two event destinations | One destination succeeds while the other fails |
| Dual write | Writing the same change to two independent data systems | Both systems diverge when one write fails |
| Outbox | Recording event-send intent inside the source data transaction | Dispatcher may resend when publish outcome is uncertain |
| Shadow consume | New consumer receives events without producing authoritative side effects | Consumes resources and requires proper result comparison |

Do not execute two direct publish calls in a business service and assume both succeed together. If publishing to the old broker succeeds while the new broker fails, the next retry may send a duplicate to the old broker. If the whole event is marked sent after only one target acknowledges, the other target may lose the event.

Dual publish must be modeled as two independent deliveries of the same event. Each destination has its own state, its own retries, and its own observability metrics.

## 3. Keeping a single source of truth for business events

Throughout migration, the business-owning module remains the authoritative source for the change. Do not create two independent business events solely because there are two brokers. The producer should emit one event with a stable `eventId`, and adapters then route the event to each destination.

Example contract:

```java
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    List<OrderLineData> lines
) {}
```

During transition:

- `eventId` remains identical across both the old and new paths.
- `orderId` and `aggregateVersion` identify the aggregate and its mutation order.
- `occurredAt` represents the business timestamp, not when each broker received the message.
- Adapters can map the same event to two different envelopes, provided identity and semantics are preserved.

Do not emit an `OrderPlacedLegacy` and an `OrderPlacedV2` with two random event IDs if they represent the same order placement. Consumers will struggle to recognize both messages as copies of the same action. If wire contracts require distinct IDs, carry the original `eventId` or `canonicalEventId` to link them.

## 4. Dual publish architecture with a transactional outbox

A safe implementation writes the business change and the outbox row inside the same database transaction. A dispatcher reads the outbox and delivers to each destination. Delivery status is tracked separately per target.

```mermaid
flowchart TD
    A[Orders transaction] --> B[Update order]
    A --> C[Insert canonical outbox event]
    A --> D[Insert delivery targets: legacy + new]
    B --> E[Commit]
    C --> E
    D --> E
    E --> F[Outbox dispatcher]
    F --> G[Publish to legacy broker]
    F --> H[Publish to new broker]
    G --> I[Mark legacy delivery confirmed]
    H --> J[Mark new delivery confirmed]
```

If the transaction rolls back, both the order change and outbox intent roll back together. If it commits, the dispatcher can resume sending after an application restart. When legacy succeeds and new fails, only the new delivery needs retrying.

An illustrative data model:

```sql
CREATE TABLE event_outbox (
    event_id UUID PRIMARY KEY,
    event_type VARCHAR(160) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    payload JSON NOT NULL
);

CREATE TABLE event_outbox_delivery (
    event_id UUID NOT NULL,
    destination VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(120),
    published_at TIMESTAMP,
    PRIMARY KEY (event_id, destination),
    FOREIGN KEY (event_id) REFERENCES event_outbox(event_id)
);
```

This schema illustrates the concept only. JSON types, timestamps, claims/leases, retry times, error metadata, indexes, and cleanup should be designed for your database and throughput. Storing the payload once in the outbox table with one delivery row per destination avoids duplicating payloads.

## 5. Tracking state per destination

Do not use a single `published=true` column for dual-published events. A single boolean cannot express a case where one target has received the event while the other has not.

A simple state model:

| Destination | Status | Meaning |
|---|---|---|
| Legacy | `PENDING` | Not yet sent or claimed |
| Legacy | `IN_FLIGHT` | Dispatcher is currently sending |
| Legacy | `CONFIRMED` | Broker acknowledged per configured semantics |
| Legacy | `RETRY` | Transient send failure, awaiting retry |
| Legacy | `FAILED` | Exceeded threshold or requires intervention |
| New | Same statuses | Tracked independently from Legacy |

The dual publish of an event is complete only when every required destination reaches success per policy. If a destination is intentionally disabled during rollout, skipping it must be an explicitly recorded decision rather than inferred from a timeout.

`CONFIRMED` must also be defined accurately. With Kafka, producer acknowledgements confirm broker receipt according to the `acks` setting. With RabbitMQ, publisher confirms verify broker handling under confirm semantics. Neither proves the downstream consumer has finished business processing.

## 6. Why sequential publishing in a service is error-prone

The following simple pattern can produce partial success:

```java
public void publish(OrderPlaced event) {
    legacyPublisher.publish(event);
    newPublisher.publish(event);
}
```

If `legacyPublisher` succeeds and `newPublisher` throws an exception, the caller sees only an overall failure. Retrying may resend the legacy event. If the caller catches the exception and continues, the new event may be lost. Marking the event published after the first line likewise fails to reflect both destinations.

If direct publishers are still used, you need at minimum:

- A stable event ID so consumers can deduplicate.
- Separate outcomes and statuses per destination.
- Independent retries per destination.
- Clear rules separating transient and non-recoverable failures.
- Durable state so restarts know which destinations still await delivery.

In most systems requiring high reliability, an outbox with per-destination delivery state is easier to recover and observe than keeping state purely in service memory.

## 7. Adapters keep business modules independent of brokers

The Orders module should publish application events following its business contract. An adapter or integration module maps events to specific transports.

```java
@Component
class OrderEventDualPublisher {

    private final LegacyOrderPublisher legacy;
    private final NewOrderPublisher modern;

    OrderEventDualPublisher(
        LegacyOrderPublisher legacy,
        NewOrderPublisher modern
    ) {
        this.legacy = legacy;
        this.modern = modern;
    }

    public DeliveryResult publish(OrderPlaced event) {
        var legacyResult = legacy.publish(event);
        var modernResult = modern.publish(event);
        return new DeliveryResult(legacyResult, modernResult);
    }
}
```

This example shows adapter separation, not a durable implementation: if the process stops between the two calls, state is not persisted. In production implementations, adapters are typically invoked by an outbox dispatcher that updates delivery state upon receiving confirmation. Business modules should not import `KafkaTemplate`, `RabbitTemplate`, or topic/exchange names.

With Spring Modulith, application events and module listeners preserve boundaries inside the modular monolith. The Event Publication Registry tracks publications to managed listeners; it does not automatically model two broker destinations with independent state. If dual publishing to brokers is needed, use supported externalization integrations or an adapter/outbox with an explicit lifecycle. Do not assume a single externalization annotation automatically guarantees atomic delivery to two brokers.

## 8. Dual publish with Spring Modulith externalization

Spring Modulith supports externalizing application events through integrations appropriate to your version. Events can carry routing metadata for adapters to deliver to destinations. When migration requires two destinations simultaneously, verify whether your adapter supports multiple routes or requires a dedicated dispatcher.

Before implementing, answer:

1. Which events are externalized and which destinations receive them?
2. Do both destinations use the same payload, or do they need two distinct mappers/versions?
3. Where is delivery state tracked independently?
4. When one broker succeeds and the other fails, where do retries resume?
5. After a restart, how does the system know which destination is still pending?
6. When retiring the legacy route, what configuration confirms no new events are routed there?

If using `@Externalized` or route metadata, check the behavior of the exact Spring Modulith version and extension in use. If an event maps to only one external destination in your current setup, do not duplicate annotations or assume the framework fans out automatically. An outbox dispatcher with multiple delivery targets is a clear choice when coordinating multiple targets.

## 9. New consumers should start in shadow mode

Early on, new consumers should usually run in shadow mode: receiving events, deserializing, validating, and computing results without executing authoritative side effects.

For example, a new consumer builds an order read model alongside the old consumer. The system can compare:

- Event counts received per event type.
- Distinct order IDs processed.
- Final state of the same order.
- Totals, quantities, and critical fields.
- Latency from `occurredAt` to projection update.
- Rejected events, schema errors, or skipped events.

Shadow consumers must not send emails, charge payments, create shipments, or update authoritative data. If side effects must be tested, use a sandbox or separate mock downstream. If both consumers trigger real side effects, dual publish turns one business action into two executions.

## 10. Avoiding double business processing

During dual publish, the same event appears on two transports. If both old and new consumers are active, both might perform the same action. Three common strategies exist:

| Strategy | Usage | When suitable |
|---|---|---|
| Shadow/read-only | New consumer only computes and compares | Verifying new logic prior to cutover |
| Single active owner | Only one consumer generation is permitted to trigger side effects | Migration can hand over ownership by group |
| Idempotent shared effect | Both paths may call downstream using the same idempotency key and store | Both consumers must run concurrently during transition |

The idempotency key should represent the business action, such as `orderId + actionType` or `eventId + consumerPurpose`, depending on semantics. Never reuse the same key for two independent actions. Consumers also need unique constraints/inboxes or state guards where effects are persisted.

If two consumer versions write to two separate databases, separate idempotency stores will not stop both from invoking external side effects. In that case, enforce a single owner or share an idempotency key understood by downstream.

## 11. Preserving identity and correlation across both paths

Dual publish must help operators confirm two messages are copies of the same event. Preserve:

- `eventId`: canonical identifier of the event.
- `aggregateId` and `aggregateVersion`: entity identifier and mutation order.
- `correlationId`: links the end-to-end processing flow.
- `causationId`: the event/command that caused this event, if any.
- `migrationRoute`: route label such as `legacy` or `new` for observability.
- `schemaVersion`: wire contract version of each payload.

If the two destinations use different envelopes, canonical `eventId` must still appear in the corresponding header or field. `migrationRoute` should not enter business logic; it is operational metadata.

Do not generate a fresh `eventId` inside the dispatcher on each send. Retries, replays, and sends to the second destination must keep the original identity. If a destination requires its own transport message ID, store a mapping between canonical event ID and transport message ID.

## 12. Ordering during dual publish

Two brokers do not share a single global order. Event A may reach legacy before event B, while on the new broker B arrives before A due to different batching, partitioning, or retries.

If consumers require per-aggregate ordering:

- Assign monotonically increasing `aggregateVersion` inside the source transaction.
- Use `aggregateId` as the Kafka key or appropriate routing key.
- Have the dispatcher claim events in the required order.
- Track sequences in consumers and detect gaps/stale events.
- Do not assume ordering is identical across both destinations.
- Reconcile by version rather than timestamp alone.

During dual publish, ordering may need to be maintained independently per destination. If version 12 was already sent on legacy while version 11 is still retrying on new, the new consumer may receive events out of order. Design dispatchers per aggregate or let consumers detect gaps and wait for missing events.

Do not lock the entire outbox just to enforce global ordering. Choose the right ordering scope—usually per aggregate or business key—to avoid unnecessary throughput bottlenecks.

## 13. Managing feature flags and rollout

Dual publish should be toggled through controlled configuration. Feature flags can control the new destination, shadow consumers, or canary percentages. Distinguish clearly:

- `publishLegacy`: send to the old destination.
- `publishNew`: send to the new destination.
- `newConsumerShadow`: new consumer only compares.
- `newConsumerAuthoritative`: new consumer is permitted to produce side effects.

Do not lump everything into a single `dualPublish` flag if each rollout phase needs independent state transitions. Configuration flags need safe defaults, change auditing, and visibility.

If `publishNew` changes while the outbox already has a backlog, define the policy for previously written events. You can capture target destinations when creating the outbox row so intent does not shift mid-flight, or decide routes at dispatch time with a clear version policy. Avoid leaving some events ambiguous as to whether they should reach the new destination.

## 14. Recommended migration phases

A rollout can typically be divided into phases:

1. **Prepare contract:** define event identity, schema mapping, compatibility, and new destination.
2. **Provision new target:** create topics/queues, ACLs, schemas, consumer groups, and dashboards.
3. **Deploy adapter:** add support for recording the new delivery target without shifting ownership yet.
4. **Dual publish:** send all new events to both legacy and new, tracking state separately.
5. **Shadow consume:** new consumer receives and compares outputs without side effects.
6. **Canary:** move a subset of tenants/aggregates to the new consumer as owner.
7. **Cutover:** route all eligible traffic to the new consumer and verify old backlogs.
8. **Stop legacy publish:** stop emitting new events to the old target once legacy consumers have drained.
9. **Retire:** remove legacy routes, credentials, dashboards, and infrastructure after the defined rollback window.

```mermaid
stateDiagram-v2
    [*] --> Prepare
    Prepare --> ProvisionNew
    ProvisionNew --> DualPublish
    DualPublish --> ShadowConsume
    ShadowConsume --> Canary
    Canary --> Cutover
    Cutover --> DrainLegacy
    DrainLegacy --> RetireLegacy
    Canary --> Rollback
    Cutover --> Rollback
    Rollback --> DualPublish
```

Each phase needs explicit entry/exit criteria. Do not advance phases solely because a deployment completed; require evidence from metrics, reconciliation, error rates, and business outcomes.

## 15. Cutover and rollback

Cutover is the point where the authoritative consumer or primary read/write source changes. Before cutover, verify:

- The new destination received complete events throughout the observation period.
- New consumers have no remaining schema errors or abnormal backlogs.
- Shadow/canary results match the authoritative source within acceptable thresholds.
- Idempotency and ordering have been verified.
- Side effects have a single owner.
- A path back to old consumers remains available during the rollback window.

Rollback is not as simple as re-enabling the old publisher if the new consumer has already executed side effects. Determine what data was written, which events were processed, and which consumer owns continuation. Preserving event IDs, aggregate versions, and audit trails helps pinpoint the resumption point.

During rollback, prevent both old and new consumers from running authoritatively at once. Stop the new consumer, return ownership to the old consumer, and replay any missing events in sequence. If irreversible side effects already occurred, perform reconciliation or compensation rather than blind replay.

## 16. Safely stopping legacy publish

Do not stop legacy publishing immediately after new consumers start receiving events. Verify:

- No required consumers still read exclusively from the legacy destination.
- Legacy queues/topics have drained or remaining messages are handled per policy.
- No legacy publication/outbox deliveries remain `PENDING`, `IN_FLIGHT`, or `RETRY`.
- Old producers have been upgraded or removed from live traffic.
- Legacy dashboards and alerts reflect the decommissioned state.
- The rollback window has ended or a clear reactivation plan exists.

After stopping new event emissions, legacy consumers may still need to run briefly to clear backlogs. Retire the broker route only when producers, consumers, replay tools, and operational runbooks no longer depend on it.

## 17. Retries and handling partial failures

Each destination requires independent retries. An illustrative policy:

| Failure | Action |
|---|---|
| Timeout, connection reset | Retry with backoff and jitter |
| Broker temporarily unavailable | Keep delivery pending and retry once connectivity recovers |
| Invalid authentication/ACL | Halt tight retries, alert, and wait for configuration fix |
| Payload invalid for one schema | Quarantine that delivery; do not lose state for the remaining destination |
| Destination intentionally retired | Mark skipped per audited rollout decision |
| Confirm timeout, outcome unknown | Safe to resend with same event ID; consumer deduplicates |

Do not retry the entire dual publish when only one target fails. Doing so creates unnecessary duplicates on the destination that already succeeded. Persist delivery status per destination and retry only what failed.

If retries exceed the threshold, do not delete the outbox row. Move the delivery to an intervention-needed state, preserve enough event ID/payload data to replay, and alert operators.

## 18. Reconciling both event streams

During dual publish, confirm both destinations receive the same set of events. Reconcile by:

- Event ID across time windows or partitions.
- Aggregate ID and aggregate version.
- Event type and schema version.
- Count of confirmed events per destination.
- Count of events processed by consumers and final states.
- Checksum of canonical payloads if mapping drift must be caught.

Never compare total message counts alone. Both destinations could hold 1,000 messages while missing or duplicating different events. Reconciling by event ID and version catches discrepancies accurately.

If legacy and new payloads use different schemas, normalize both to a canonical model before comparing. Field differences can come from valid mappings; semantic discrepancies such as monetary totals, statuses, or versions must be investigated.

## 19. Observability for dual publish

Migration dashboards should break down metrics by destination:

- Events created in the outbox.
- Deliveries in `PENDING`, `IN_FLIGHT`, `CONFIRMED`, `RETRY`, `FAILED`.
- Age of oldest pending delivery.
- Publish latency and confirm latency.
- Retry counts, timeouts, and authentication/routing errors.
- Consumer lag, throughput, and processing failures per path.
- Duplicates caught by deduplication.
- Missing events/versions flagged during reconciliation.
- Divergence rate between shadow consumers and legacy consumers.

Logs and traces should carry canonical `eventId`, destination, aggregate ID/version, correlation ID, and attempt number. Do not place high-cardinality event IDs or aggregate IDs in metric labels; use logs/traces for detailed identifiers and bounded tags like destination, event type, or error category in metrics.

Set alerts when one destination stops receiving new events, backlogs grow, error rates exceed thresholds, or reconciliation mismatches persist. A single aggregated dashboard can mask a broken new stream behind a healthy legacy stream.

## 20. Testing dual publish

Tests must cover both targets and partial failure states:

| Scenario | Expected outcome |
|---|---|
| Both destinations healthy | Same canonical event ID appears in both |
| Legacy succeeds, new fails | Legacy is not needlessly resent; new retries |
| New succeeds, legacy fails | New stays confirmed; legacy retries |
| Both fail | Both deliveries stay pending/retry per policy |
| Process stops between two sends | On restart, dispatcher resumes only the missing destination |
| Confirmation lost | Safe to resend same ID; consumer is idempotent |
| Different payload mappings | Both schemas express identical business semantics |
| Out-of-order events | Consumer detects sequence gaps or handles per policy |
| Shadow consumer output differs | Recorded in reconciliation metrics/logs without authoritative side effects |
| Cutover/rollback | Only one consumer owner triggers side effects |
| Legacy route disabled | No new deliveries beyond defined policy |

Unit tests check routing decisions and mappings. Broker integration tests verify real publishing, routing, confirmations, and consumption. Database tests verify outbox transactions, delivery state, and recovery. End-to-end migration tests validate representative flows across both destinations.

## 21. Example partial failure test

At the unit level, fake each publisher's outcomes to verify the dispatcher does not mistakenly mark both destinations complete:

```java
@Test
void retriesOnlyDestinationThatFailed() {
    var event = TestEvents.orderPlaced();
    legacyPublisher.confirm(event.eventId());
    newPublisher.failOnce(event.eventId());

    dispatcher.dispatch(event.eventId());

    assertThat(deliveries.status(event.eventId(), "legacy"))
        .isEqualTo(DeliveryStatus.CONFIRMED);
    assertThat(deliveries.status(event.eventId(), "new"))
        .isEqualTo(DeliveryStatus.RETRY);

    newPublisher.confirm(event.eventId());
    dispatcher.retryPending(event.eventId());

    assertThat(legacyPublisher.countFor(event.eventId())).isEqualTo(1);
    assertThat(newPublisher.countFor(event.eventId())).isEqualTo(2);
}
```

This is pseudocode illustrating expected assertions, not a standard API. Integration tests should replace fake publishers with broker containers and verify actual records/messages. If a broker confirm times out after the broker already received the message, send counts may exceed one; consumers must still deduplicate by event ID.

## 22. Testing with Testcontainers and Spring Modulith

You can combine:

- Spring Modulith `@ApplicationModuleTest` or `Scenario` to verify internal events are published.
- Database tests to verify business state and outbox rows commit atomically.
- Kafka/RabbitMQ Testcontainers to verify delivery to both brokers/destinations.
- Consumer integration tests to verify schemas, idempotency, and side effects.
- Recovery tests to simulate one destination failing and recovering.

If migrating from RabbitMQ to Kafka, not every test needs both brokers. Small tests can cover each adapter individually, paired with several integration tests exercising dual publish across both. Tests should use isolated destinations to avoid cross-run interference.

Spring Modulith's Event Publication Registry and an outbox dispatcher can coexist in an architecture, though uncoordinated double retry layers must be avoided. Clearly define which listeners the registry tracks, which destinations the outbox manages, and what criteria mark each stage complete.

## 23. Common design mistakes

- **Single shared `published` column:** cannot tell which destination is still pending.
- **Sequential publish without persisted state:** crashing mid-way loses partial success status.
- **Generating a new event ID per broker:** hinders deduplication and event reconciliation.
- **Retrying both destinations:** creates duplicates on the destination that already succeeded.
- **Two consumers executing side effects:** sends emails, charges cards, or creates shipments twice.
- **Shadow consumers mutating real data:** comparison runs corrupt live state.
- **Dropping aggregate versions:** makes missing or out-of-order events hard to detect.
- **Stopping legacy too soon:** legacy consumers still have backlogs or replay dependencies.
- **Missing rollback plan:** post-cutover reversion leaves ownership ambiguous.
- **Comparing message counts only:** misses swapped missing/extra events.
- **No end date for dual publish:** a temporary migration becomes two permanent systems.

## 24. Checklist before enabling dual publish

- [ ] Migration goal and target end date/criteria are defined.
- [ ] A canonical event contract and stable event ID are defined.
- [ ] Legacy/new mappings preserve business semantics.
- [ ] Source of truth and side-effect ownership are explicitly assigned.
- [ ] Outbox/delivery state tracks each destination independently.
- [ ] Retrying one destination does not resend to an already confirmed destination.
- [ ] Consumers are idempotent and deduplication keys are agreed upon.
- [ ] Per-aggregate/version ordering rules are defined.
- [ ] Shadow consumers trigger no authoritative side effects.
- [ ] Feature flags separate publish, shadow, and authoritative consumer modes.
- [ ] Dashboards, alerts, and reconciliation by event ID/version are in place.
- [ ] Partial failures, restarts, confirm timeouts, and duplicate deliveries are tested.
- [ ] Cutover, rollback, backlog draining, and legacy shutdown have clear criteria.
- [ ] An owner is assigned to approve retiring the legacy destination.

Dual publish lets you transition an event system step by step while preserving legacy integrations as the new path is validated. In Spring Modulith, business modules should emit a single canonical application event while the outbox/adapter manages independent delivery per destination. Combining stable event identity, idempotent consumers, shadow mode, reconciliation, partial-failure observability, and a cutover/rollback plan makes migration controllable and safe to conclude.
