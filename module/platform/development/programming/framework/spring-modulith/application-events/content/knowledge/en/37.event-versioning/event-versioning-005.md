# New Consumers When Event Contracts Already Exist

When a system has been emitting application events for a long time, adding a new consumer is not simply a matter of creating a listener and waiting for the next event. A new consumer may need to read events emitted before it was deployed, understand multiple existing payload versions, and handle duplicates or out-of-order events while catching up on data. Without clearly defining the historical source and compatibility policy, the new read model may lack data or the consumer may misinterpret legacy contracts.

In Spring Modulith, application events enable modules to collaborate via publishers and listeners; `@Externalized` can publish events to a broker for independent consumers to receive. When adding a consumer, distinguish an internal listener registered in the application context from a new consumer reading from a broker or event store. The Event Publication Registry tracks publications for listeners configured at emission time; it is not by default a historical store allowing a new listener to replay all completed events. Therefore, a rollout plan for a new consumer must address the data contract, backfill source, starting read position, idempotency, and how to verify that the consumer has caught up to the source.

## 1. What Problems Does a New Consumer Face?

Suppose the `orders` module has been emitting `OrderCompleted` for months. Currently, there are `shipping` and `billing` consumers. The development team adds an `analytics` consumer to build a new read model. This consumer needs to know about orders completed prior to its deployment date to have complete metrics, while also continuing to receive new events while the backfill runs.

Questions to answer before deployment:

- Does the new consumer only need events occurring from today onward, or does it need history from an earlier point in time?
- Which source still retains old events: Kafka retention, an event store, a business database, snapshots, or an export?
- Can the consumer read payloads emitted by earlier producer versions?
- Do old events lack fields that the new consumer needs because earlier producers did not emit them?
- Might the new consumer receive duplicates during replay or broker redelivery?
- Must ordering be preserved per aggregate, partition, or a specific workflow?
- How will you know when the backfill is complete and the consumer has caught up with the live stream?

A new consumer can start in one of three modes:

| Mode | Meaning | Action |
| --- | --- | --- |
| Receive new events only | No history before deployment is needed | Start from a new offset/cursor per the chosen policy |
| Read historical events | Need to rebuild a read model from past data | Choose an explicit replay source and starting point |
| Concurrent backfill and live traffic | Need history without missing new events during rebuild | Use a watermark/cursor, running replay and live ingestion with a merge mechanism |

Do not deploy a new consumer before determining which case applies. A queue or topic may retain old messages, but retention and topology do not automatically guarantee the new consumer will receive the full history.

## 2. Internal Listeners and Broker Consumers Are Not the Same

Within the same application context, Spring Modulith can dispatch an application event to registered listeners. `@ApplicationModuleListener` is commonly used to process events under the module listener mechanism, including transaction phases and asynchronous execution per configuration.

A newly added internal listener can start receiving events published after the listener is registered. However, do not assume it will automatically receive events emitted earlier. The Event Publication Registry records publications for listeners needing events at publish time; the registry primarily tracks event delivery status and recovers incomplete publications. It is not a general-purpose event store that lets a newly registered listener replay all completed history.

For independent consumers via a broker, behavior depends on the broker:

| Source | Can a New Consumer Read History? | Conditions to Verify |
| --- | --- | --- |
| Internal Spring application event | Does not automatically replay past emitted events | Must have an event/snapshot source or dedicated backfill process |
| Spring Modulith Event Publication Registry | Can recover incomplete publications for already-tracked listeners | Do not treat completed publications as event history for a new consumer to replay |
| Kafka | Can re-read records still within retention | Consumer group, offset reset policy, partitions, and retention must be carefully chosen |
| RabbitMQ queue | Queue receives messages matching bindings existing at publish time | A new queue does not automatically receive messages routed through the exchange before the queue/binding existed |
| Event store | Typically can read streams from a specified position | Requires access permissions, cursors, retention, and legacy schema support |
| Database snapshot/export | Can establish a historical baseline | Must define a watermark and synchronize with new events |

For a new consumer, the critical question is which historical source can supply the data. Never use a `COMPLETED` status in the publication registry as proof that old events can still be replayed for a newly added listener.

## 3. Defining the Event Contract Before Writing the Consumer

Consumers should depend on the published event contract, not on the producer's entities or internal persistence structures. At minimum, the contract should specify:

- Event name and business meaning.
- Stable event type and schema version.
- Required fields, optional fields, and nullability rules.
- Formats for timestamps, currencies, decimals, and identifiers.
- Meaning of each field, units of measurement, and value domains.
- Compatibility rules when adding, removing, or changing fields.
- Rules for ordering, duplicates, replay, and idempotency.
- Scope of personal data and payload usage permissions.

Example of an `OrderCompleted` contract:

```json
{
  "eventId": "8d5bca4c-35d8-4c3c-8d42-8c7a32c8b7aa",
  "eventType": "com.example.orders.OrderCompleted",
  "schemaVersion": 2,
  "orderId": "ord-1042",
  "completedAt": "2026-11-25T10:15:30Z",
  "currency": "VND",
  "totalAmount": 1250000.00,
  "customerReference": "analytics-customer-9F3A"
}
```

`eventType` identifies the kind of event; `schemaVersion` identifies the payload structure version. These two concepts should be managed separately. If the structure changes while keeping the same business meaning, the schema version can increment. If the business meaning changes significantly, a new event type may be needed rather than just incrementing the version.

New consumers need to know which fields are truly required for processing. For instance, `customerReference` might exist solely for linking analytics data; the shipping consumer should not depend on this field if it has no need for it.

## 4. Designing Consumers to Tolerate Old and New Versions

During rollout, a broker or event store may contain payloads created by multiple producer versions. A new consumer needs a strategy to read those payloads.

An old payload may lack new fields. For example, version 1:

```json
{
  "eventId": "8d5bca4c-35d8-4c3c-8d42-8c7a32c8b7aa",
  "eventType": "OrderCompleted",
  "schemaVersion": 1,
  "orderId": "ord-1042",
  "completedAt": "2026-11-25T10:15:30Z"
}
```

Version 2 adds `currency` and `totalAmount`. A new consumer must not assume those fields exist in every historical record. One of the following approaches can be applied:

- The new fields are optional and the consumer handles missing cases according to explicit business rules.
- The consumer converts old payloads into a canonical model via an upcaster/adapter.
- The consumer fetches supplementary data from an API or snapshot if the field cannot be inferred from the old event.
- If safe processing is impossible, the consumer isolates the record and reports an error rather than assigning an incorrect default value.

Never use arbitrary default values for business-critical data. For example, if `currency` is missing, defaulting to `VND` is valid only if the legacy contract mandated that every transaction used VND. If the system previously supported multiple currencies, that default will corrupt metrics.

## 5. Separating Schema Version from Event Type and Producer Version

Three version concepts are often confused:

| Version | Description | Example |
| --- | --- | --- |
| Event/schema version | Version of the data contract for an event type | `OrderCompleted` schema 2 |
| Producer application version | Version of the application that emitted the event | `orders-service` release 4.8.1 |
| Consumer application version | Version of the application reading the event | `analytics-consumer` release 2.3.0 |

The producer version cannot substitute for the schema version. A single application version can emit many event types with different schema versions. Consumers can also upgrade independently of producers.

Store the schema version in the payload or well-defined metadata that remains readable during replay. Do not infer the version solely from publish timestamps or Java package names. Timestamps can be inaccurate for replayed data, and packages can change during refactoring without changing the contract.

## 6. Tolerant Reader Consumers and Their Limits

Tolerant reader is a design approach where consumers ignore unknown fields and handle optional fields according to the contract. This allows producers to add new fields without breaking existing consumers, provided the serializer/deserializer and schema policy permit it.

With JSON and Jackson, a DTO can declare only the fields the consumer needs:

```java
public record OrderCompletedV2(
        UUID eventId,
        String orderId,
        Instant completedAt,
        String currency,
        BigDecimal totalAmount
) {}
```

If a payload includes an extra `customerReference` field that the DTO does not use, deserializer settings can be configured to ignore unknown properties. However, do not unconditionally ignore all errors: wrong field types, missing required fields, or invalid schemas still need to be detected.

Tolerant reader does not mean the consumer accepts every payload. Distinguish:

- **Unknown optional field:** can be ignored if it does not affect logic.
- **Missing optional field:** apply the published fallback rule.
- **Missing required field:** reject or quarantine the payload.
- **Unknown enum value:** requires a fallback or quarantine strategy; do not assume enums only have current values.
- **Changed field meaning:** must be treated as a contract change, even if field name and type are unchanged.
- **Invalid type/format:** report a data error; do not silently coerce if it could alter meaning.

A new consumer should validate the schema before feeding the payload into the domain model. You can use per-version DTOs and then map them into a unified internal model.

## 7. Upcasters and the Canonical Event Model

When a consumer must support multiple schema versions, separate payload reading from business logic using an adapter or upcaster. The goal is to convert older versions into a canonical model understood by downstream handlers.

Example:

```java
sealed interface OrderCompletedPayload {
    UUID eventId();
    String orderId();
}

record OrderCompletedV1(
        UUID eventId,
        String orderId,
        Instant completedAt
) implements OrderCompletedPayload {}

record OrderCompletedV2(
        UUID eventId,
        String orderId,
        Instant completedAt,
        String currency,
        BigDecimal totalAmount
) implements OrderCompletedPayload {}

record CanonicalOrderCompleted(
        UUID eventId,
        String orderId,
        Instant completedAt,
        Optional<String> currency,
        Optional<BigDecimal> totalAmount
) {}
```

Payload conversion adapter:

```java
CanonicalOrderCompleted upcast(OrderCompletedPayload payload) {
    return switch (payload) {
        case OrderCompletedV1 v1 -> new CanonicalOrderCompleted(
                v1.eventId(),
                v1.orderId(),
                v1.completedAt(),
                Optional.empty(),
                Optional.empty()
        );
        case OrderCompletedV2 v2 -> new CanonicalOrderCompleted(
                v2.eventId(),
                v2.orderId(),
                v2.completedAt(),
                Optional.of(v2.currency()),
                Optional.of(v2.totalAmount())
        );
    };
}
```

This example merely illustrates the conversion pattern. If the consumer needs the total amount to generate financial reports, version 1 lacks `totalAmount` and cannot infer it; the consumer must retrieve data from another source or mark historical records as incomplete. `Optional.empty()` must not be turned into zero if that alters business meaning.

An upcaster should be a deterministic function testable with payload fixtures. Avoid making network calls or mutating databases during schema conversion. Enrichment logic belongs in a separate step with explicit timeouts, access controls, and retry capabilities.

## 8. Schema Registries and Schema-Backed Formats

When multiple independent producers and consumers exist, managing schemas via scattered documents easily leads to drift. A schema registry or versioned contract repository helps producers publish schemas and consumers validate compatibility before deployment.

Common formats:

| Format | How Schema Is Managed | Key Considerations for New Consumers |
| --- | --- | --- |
| JSON | JSON Schema or corresponding OpenAPI/AsyncAPI contract | Required/optional rules, unknown fields, nulls, and formats must be explicit |
| Avro | Schema attached to records and typically managed via a registry | Reader/writer schema resolution and default values must be verified |
| Protocol Buffers | `.proto` files, field numbers, and generated code | Never reuse deleted field numbers; preserve wire format compatibility rules |
| CloudEvents envelope | Standardized event metadata outside the data payload | Distinguish envelope metadata from the `data` schema |

A schema registry does not automatically make consumers compatible. The compatibility policy must match the deployment approach:

- **Backward compatibility:** new consumers/readers can read data created under older schemas.
- **Forward compatibility:** old readers can process data under newer schemas within policy rules.
- **Full compatibility:** supports both directions according to the registry policy.
- **Transitive compatibility:** checks compatibility against multiple prior versions, not just the immediately preceding one.

Exact policy names and enforcement depend on the specific schema registry. Verify the exact semantics of the tool you use. For new consumers needing to replay multi-year data, transitive compatibility or an upcaster suite can be more important than checking only against the adjacent schema.

## 9. Rules for Safe Schema Evolution

While producers keep evolving events as new consumers are rolled out, clear rules are needed:

- Adding optional fields is usually safer than adding required fields.
- Preserve the data type and meaning of published fields.
- Never rename enum values present in historical payloads without a migration.
- Never change measurement units or currency semantics while keeping the same field name.
- When removing a field, preserve the ability to read old payloads throughout retention/replay periods.
- When changing business meaning, create a new event type or schema with an intentional migration.
- Never reuse deleted Protocol Buffers field numbers.
- Test new readers against fixtures from every version still within the replayable timeframe.

A change can be structurally compatible yet semantically breaking. For example, `totalAmount` previously meant pre-tax amount and is later changed to post-tax amount while keeping the same name and type. A new consumer will read the payload yet misinterpret the data. Contracts must therefore document meaning, units, timing, and rounding rules.

## 10. Historical Backfill for a New Consumer

If a consumer needs to build a read model from history, identify a replayable source. Options include:

- An event store readable by stream and cursor.
- A Kafka topic still holding records under retention where a consumer group can start from a chosen offset.
- A snapshot or export from the business database.
- An API exposed by the owning module with pagination and a stable watermark.
- An event archive built specifically for replay purposes.

A RabbitMQ queue is generally not a historical source for a new consumer. When a queue/binding is created after messages were published, the new queue does not automatically receive older messages that already passed through the exchange. To backfill, you need a historical store or dedicated replay mechanism.

The Spring Modulith Event Publication Registry should likewise not be treated as an event store. The registry tracks and recovers incomplete publications for already-registered listeners. If a new consumer needs previously completed events, use a separate historical source or a baseline-building process from business data.

## 11. Backfilling Concurrently with Live Traffic

A common challenge is that producers cannot be stopped while a new consumer replays history. If the consumer replays up to time T while new events emitted during the backfill are not tracked, the read model will miss a window of data.

A watermark-based workflow might look like:

1. Determine a watermark `W` in the event source or snapshot.
2. Start capturing the live stream from position `W` or a position guaranteed to cover all events occurring after `W`.
3. Backfill historical data up to `W`.
4. Apply live events after `W`, handling duplicates if ranges overlap.
5. Confirm the consumer has caught up to the current head and backlog is within acceptable bounds.

```mermaid
flowchart TD
    A[Choose watermark W] --> B[Subscribe live consumer from W]
    B --> C[Replay history up to W]
    C --> D[Merge live and replayed events]
    D --> E[Deduplicate and preserve stream order]
    E --> F[Consumer catches up to source]
    F --> G[Promote read model to serve traffic]
```

Exact mechanics depend on the source. With Kafka, you can record initial offsets per partition, replay, and continue live consumption from those offsets. With an event store, you need a cursor with consistent semantics. With a database snapshot, you need a transactional snapshot or a watermark correlated with the event stream.

Do not use an arbitrary timestamp as a watermark if event times can arrive late or producer clocks can drift. Prefer source-provided offsets, sequences, or cursors. If only timestamps exist, add an overlap window and deduplication to handle late-arriving events.

## 12. New Kafka Consumers and Offset Strategy

With Kafka, a new consumer group can start reading from the earliest retained offset or the latest offset per `auto.offset.reset` when the group has no committed offsets. Choosing `earliest` reads records still within retention; `latest` reads only new records arriving after the consumer starts according to partition assignment semantics.

Key decisions to make:

- Create a new consumer group ID or join an existing group.
- Start from `earliest`, `latest`, or externally managed offsets.
- Backfill all partitions or only a subset of partitions.
- How to commit offsets after the read model commits.
- How to handle rebalances, duplicates, and consumer restarts.
- Whether topic retention is long enough for the backfill duration.

A new consumer group with `earliest` does not guarantee reading every event since the beginning of time; it only reads records still present within cluster retention or tiered storage. If older data has expired, another source must be used.

If the consumer updates a database, you generally need to commit the database transaction before committing offsets to avoid losing updates if the process crashes. This can create duplicates if the database commits but the offset commit fails; therefore, the consumer must be idempotent using `eventId`, a business key, or per-partition checkpoints.

## 13. New RabbitMQ Consumers and Queue Bindings

With RabbitMQ, consumers receive messages from queues. Exchanges route messages to queues that have matching bindings at publish time. Creating a new queue after events have already been published does not cause the new queue to retroactively receive old messages simply by binding to the same exchange.

When deploying a new consumer:

- Declare queues and bindings before relying on live events.
- Choose durable queues and message persistence matching durability requirements.
- Define retry queues, dead-letter exchanges, and TTLs.
- If history is needed, backfill from an event store, database, or separate replay source.
- Make the consumer idempotent because redeliveries can still occur.
- Tune prefetch and concurrency so completion ordering is preserved if business logic requires order.

If the new consumer only needs new events, provision the topology before enabling publisher routing or marking the consumer ready. For flows needing backfill, combine the historical source and live queue using a watermark to avoid gaps.

## 14. Integrating a New Consumer with Spring Modulith

Within the same Spring Modulith application, a new listener can be declared to consume an event contract:

```java
@Component
class AnalyticsOnOrderCompleted {

    private final OrderAnalytics analytics;

    AnalyticsOnOrderCompleted(OrderAnalytics analytics) {
        this.analytics = analytics;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        analytics.recordCompletion(event);
    }
}
```

This example shows a new listener processing events emitted after the listener is registered. If pre-deployment data is required, build a dedicated backfill for `OrderAnalytics`; there is no guarantee that adding a listener bean will make the registry replay all previously completed publications.

When events are externalized:

```java
@Externalized("orders.events::order.completed")
public record OrderCompleted(
        UUID eventId,
        String orderId,
        Instant completedAt,
        int schemaVersion
) {}
```

External consumers must adhere to the exact serialization, routing, and schema contract. Do not depend directly on internal Java classes of the publishing module. For integration events, publish stable DTOs/contracts with a versioning strategy independent of entity structures.

## 15. Idempotency During Replay and Catch-Up to Live Events

Backfill and live streams can overlap. Brokers can also redeliver when a consumer has not acknowledged or committed offsets. Consequently, a new consumer must handle repeated events.

An inbox table can use a composite key `(consumer_name, event_id)`:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id       VARCHAR(100) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the processing transaction:

1. Attempt to insert the inbox entry.
2. If the key already exists, skip the event as a duplicate.
3. If the insert succeeds, update the read model.
4. Commit the inbox record and read model together.

A unique constraint must guard against race conditions when multiple instances process the same event. Do not merely run `SELECT` followed by `INSERT` without an atomic constraint.

If a producer emits two events with different `eventId`s representing the same logical action, an inbox keyed solely by event ID is insufficient. In that case, use a business operation key or aggregate sequence. The new consumer must address both duplicate forms: redelivery of the same event and two distinct IDs representing the same business action.

## 16. Preserving Ordering and Handling Stale Events

When backfill and live ingestion run concurrently, events may arrive out of expected order. The consumer must know at what scope ordering is guaranteed:

- By aggregate version.
- By Kafka partition offset.
- By event store stream position.
- By workflow/correlation if orchestrated by a process manager.

Never use a single offset across multiple Kafka partitions. Never compare versions between two different aggregates. If a consumer receives sequence 12 after already processing up to 10, determine whether event 11 is missing or whether non-contiguous sequences are valid under the contract.

You can store a checkpoint per `(consumer, stream_id)` or `(consumer, partition)` and update it atomically with the read model. For events older than the checkpoint, skip them if already applied. For gaps, hold the event or recover missing data; do not advance the checkpoint past a gap if the source requires contiguous sequences.

If events carry absolute state, some consumers may accept stale events only with a version check to avoid overwriting newer state. For delta events like `QuantityReserved(+2)`, always deduplicate before accumulating.

## 17. Safely Rolling Out a New Consumer Step by Step

A practical rollout plan can consist of the following phases:

### Phase 1: Prepare the Contract

- List the event types the consumer needs.
- Gather all schema versions that may appear during replay.
- Identify required, optional, nullable fields, and unknown enum rules.
- Prepare payload fixtures from legacy producers.
- Identify the historical source and retention window.

### Phase 2: Prepare the Consumer

- Implement parsers/DTOs compatible with all supported schema versions.
- Add upcasters if converting old payloads into a canonical model.
- Create inbox/checkpoint tables and unique constraints.
- Test old events, new events, duplicates, and events with missing fields.
- Configure permissions, logging, and metrics.

### Phase 3: Enable Event Consumption

- For Kafka, create the consumer group and choose an explicit offset strategy.
- For RabbitMQ, declare queues/bindings before relying on live traffic.
- For internal listeners, deploy the listener knowing events are received only from registration onward.
- If backfill is needed, capture the watermark and begin buffering/tracking the live stream to avoid gaps.

### Phase 4: Backfill and Catch-Up

- Replay history up to the determined cursor/offset.
- Merge replayed data with live traffic using idempotency.
- Monitor backlog, deserialization errors, gaps, and throughput.
- Reconcile counts or checksums against the authoritative source.

### Phase 5: Cut Over to Serve Traffic

- Switch read traffic only after the consumer reaches the target watermark.
- Confirm latency and missing-data rates are within acceptable bounds.
- Maintain rollback/cutover capability back to the old source if discrepancies appear.
- Retain fixtures and compatibility tests for all schema versions still within retention.

## 18. Testing a New Consumer

A new consumer must be tested against multiple payload generations and operational states.

| Test | What to Verify |
| --- | --- |
| Current-version payload | Consumer reads and processes the new schema properly |
| Old-version payload | New consumer reads it or quarantines per defined policy |
| Unknown new field | Tolerant consumer ignores it if contract permits |
| Missing optional field | Fallback aligns with business meaning |
| Missing required field | Does not silently produce invalid data |
| Unknown enum value | Explicit fallback or quarantine behavior |
| Duplicate event | Read model is not updated twice |
| Backfill/live overlap | Neither drops nor duplicates events |
| Out-of-order event/gap | Checkpoint does not advance past missing data |
| New Kafka group | Offset starts per policy and retention |
| New RabbitMQ queue | Queue receives events after binding takes effect; backfill uses separate source |
| Consumer restart | Resumes from committed offset/checkpoint |
| Schema incompatibility | Deployment is blocked or payload is quarantined before corrupting data |

Keep payload fixtures for every schema version as long as replay remains possible. Contract tests must validate both structure and field semantics. Broker integration tests must verify offsets, bindings, acknowledgements, and redeliveries; parser unit tests alone do not prove broker semantics.

## 19. Observing the New Consumer During Rollout

During backfill, monitor:

- Events read per schema version.
- Events succeeded, deduplicated, skipped, and quarantined.
- Deserialization errors per event type/version.
- Current backfill cursor or offset vs. target watermark.
- Consumer lag and live traffic processing rate.
- Sequence gaps and late-arriving events.
- Age of the oldest pending event.
- Time when the consumer catches up to the source.
- Discrepancies between the new read model and the authoritative data source.

Do not put `eventId`, `orderId`, email, or customer ID into high-cardinality metric labels. Use bounded labels like consumer name, event type, schema version, and result. Specific identifiers belong in properly access-controlled logs and traces.

Alerts should distinguish schema errors from consumer lag. Rising consumer lag may reflect low throughput; deserialization errors can cause specific records to fail repeatedly; sequence gaps may indicate missing events or an incorrect cursor. Each category needs its own runbook.

## 20. Common Mistakes When Adding a New Consumer

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming a new internal listener receives historical events | New read model only has data from deployment onward | Build a backfill from an event store, snapshot, or database |
| Treating Event Publication Registry as an event store | Cannot replay completed publications for a new consumer | Use an appropriate historical source |
| Creating a new RabbitMQ queue expecting old messages | Queue lacks messages published before the binding existed | Backfill from another source |
| Using Kafka `earliest` while ignoring retention | Cannot read expired records | Check retention and long-term storage |
| Supporting only the latest schema | Consumer fails when replaying legacy payloads | Maintain fixtures and upcasters for all surviving versions |
| Assigning arbitrary defaults for missing fields | Historical data is misinterpreted | Define defaults in the contract or quarantine |
| Ignoring all deserialization errors | Corrupted payloads are lost silently | Classify errors and quarantine |
| Using producer version instead of schema version | Cannot determine format of individual events | Version each event contract |
| Backfilling without a watermark | Leaves a gap between history and live traffic | Use cursors/offsets and overlap with deduplication |
| Lacking idempotency during replay | Read model double-counts or creates duplicate records | Use an inbox, business keys, and checkpoints |
| Putting the new consumer into service before catch-up | Users see incomplete or stale data | Cut over only after verifying watermark and reconciliation |

## 21. Workflow for Designing a New Consumer

When adding a consumer to an active event contract, follow this sequence:

1. Determine whether the consumer needs only new events or also history.
2. Identify the replay source and actual retention; never assume the registry or a queue keeps complete history.
3. Gather all schema versions that may appear and define required/optional contracts.
4. Build versioned DTOs or upcasters to a canonical model.
5. Define idempotency keys, checkpoints, and required ordering guarantees.
6. Choose offsets/groups for Kafka or queues/bindings for RabbitMQ; for internal listeners, establish the starting point of reception.
7. Design a watermark so backfill leaves no gap with live traffic.
8. Test old/new payloads, duplicates, gaps, restarts, and schema incompatibilities.
9. Monitor lag, schema errors, quarantine counts, and data completeness during rollout.
10. Switch the new read model into service only after catch-up and reconciliation pass verification.

A new consumer must be deployed as a data and contract lifecycle change, not merely as adding a listener. When schemas are versioned, historical sources and watermarks are established, consumers handle duplicates safely, and catch-up is observable, Spring Modulith systems can scale with new consumers while preserving consistency across events and read models.
