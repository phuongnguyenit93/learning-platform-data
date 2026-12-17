# Combining InfluxDB with a Business Database and Queues When Needed

> **Chapter:** Spring Boot Integration  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Designing a Spring Boot application using a relational database to store business state, InfluxDB to analyze time-series data, and a message broker as an event transport layer when load decoupling is needed. Reference examples use PostgreSQL, RabbitMQ, and the InfluxDB 2.x Java client; the principles of transactions, outbox, retries, and idempotency apply to equivalent brokers or database engines.

## 1. Why Does an Application Need Multiple Storage Engines?

A device management application often handles two very different kinds of data:

- **Business data:** which customer owns a device, what state an order is in, who is authorized to change configuration, whether a payment has been confirmed.
- **Time-series data:** how a device's temperature changed over time, when CPU spiked, API latency over the past hour, error counts per minute.

Relational databases and InfluxDB serve distinct access patterns. Trying to force everything into one engine usually makes either the data model or queries hard to manage.

A business database like PostgreSQL or MySQL fits transactions updating multiple related records, foreign key constraints, unique constraints, current state, relational queries, and rules that must commit or roll back together.

InfluxDB fits metrics, sensor readings, timestamped measurements, time-range queries, grouping by tags, aggregations, dashboards, and trend analysis.

A message broker like RabbitMQ fits when you need to decouple when an event occurs from when it is written to InfluxDB, absorb traffic bursts, pace consumers, retry during temporary target outages, scale consumers independently, or fan out one event to multiple systems.

Not every application needs all three components. Add a broker only when reliability, load decoupling, retries, replay, or scaling requirements cannot be met by direct writes.

## 2. Assigning Data Ownership

A key principle is identifying which system is the **source of truth** for each category of data.

| Data | Primary Owner | Reason |
| --- | --- | --- |
| Orders, payments, accounts | Business database | Requires transactions and relational constraints |
| Device configuration and access permissions | Business database | Current state governed by update rules |
| Temperature, pressure, CPU measurements | InfluxDB | Time-indexed measurements, queried and aggregated by time range |
| Business events emitted | Database/event log or outbox with appropriate retention | Needs identity, auditing, and replayability |
| Event delivery queue | Message broker | Transport mechanism, not a long-term business ledger |
| Dashboard aggregates | InfluxDB or suitable analytics store | A projection rebuildable from source data |

For example, when a user updates a sensor's alert threshold, the new threshold belongs in the business database. When the sensor reports 28.4°C, that measurement belongs in InfluxDB. If changing the threshold emits an event multiple systems must process, the service writes that event into an outbox inside the same transaction as the configuration update.

Never use InfluxDB query results to decide an atomic business transaction—such as confirming a balance deduction or marking an order paid. InfluxDB is an analytical projection in this architecture; data may arrive late or be processed asynchronously.

## 3. Three Integration Patterns and Trade-Offs

| Pattern | Flow | When Appropriate | Primary Risk |
| --- | --- | --- | --- |
| Direct write | Service → InfluxDB | Non-critical telemetry or sources capable of resending | Request depends on InfluxDB availability |
| Post-commit write | DB transaction → event listener → InfluxDB | Simple integration tolerating an event-loss window | Process may stop between commit and write |
| Outbox + queue | DB transaction → outbox → broker → consumer → InfluxDB | Needs reliability, retries, load decoupling, or multiple consumers | Extra operational components and eventual consistency lag |

No single pattern is best for every system. Start from acceptable data loss, throughput, response latency, and replay requirements.

### 3.1. Direct Write to InfluxDB

For a service collecting non-transactional telemetry, direct writes can work:

~~~text
Sensor Gateway
    └── InfluxDB
~~~

For example, a gateway reads temperature every 10 seconds and writes to InfluxDB. If a write fails, the gateway can buffer locally and resend. If losing a few points does not harm business operations, a separate queue may be unnecessary.

This pattern is simple, has few moving parts, and offers low latency. However, if a request updates an order in SQL and also writes to InfluxDB, two independent operations can drift out of sync.

### 3.2. Writing to InfluxDB After Transaction Commit

Spring supports `@TransactionalEventListener` to run a listener at a transaction phase. The default phase is `AFTER_COMMIT`.

Example:

~~~java
@Service
public class DeviceService {

    private final DeviceRepository deviceRepository;
    private final ApplicationEventPublisher events;

    public DeviceService(
            DeviceRepository deviceRepository,
            ApplicationEventPublisher events) {
        this.deviceRepository = deviceRepository;
        this.events = events;
    }

    @Transactional
    public void changeThreshold(UUID deviceId, double threshold) {
        Device device = deviceRepository.findById(deviceId)
            .orElseThrow();

        device.changeThreshold(threshold);
        deviceRepository.save(device);

        events.publishEvent(
            new ThresholdChanged(deviceId, threshold)
        );
    }
}
~~~

Listener:

~~~java
@Component
public class ThresholdChangedListener {

    private final InfluxProjectionService projectionService;

    public ThresholdChangedListener(
            InfluxProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @TransactionalEventListener
    public void afterCommit(ThresholdChanged event) {
        projectionService.recordThresholdChange(event);
    }
}
~~~

`AFTER_COMMIT` prevents the listener from running when the transaction rolls back. However, an in-process listener does not create a durable queue. If the database commits and the process stops before the listener finishes, the event is not replayed automatically. If InfluxDB fails after commit, the business transaction has already ended and cannot be rolled back retroactively.

Therefore, this pattern fits side effects that can be lost or have a separate recovery mechanism. For critical events requiring reliable delivery, use a transactional outbox.

## 4. Dual Write: A Common Mistake to Avoid

A dual write occurs when a single request performs two independent writes:

~~~text
HTTP request
    ├── INSERT/UPDATE relational database
    └── WRITE InfluxDB
~~~

One Java method may look like a single operation, yet the two systems do not share an ACID transaction.

| Ordering | Failure Scenario | Outcome |
| --- | --- | --- |
| SQL first, Influx second | SQL commits, Influx write fails | Business state changed while projection is missing |
| Influx first, SQL second | Influx write succeeds, SQL rolls back | Metric/event reflects an uncommitted business action |
| Both succeed | Request times out before client gets response | Client retry may write duplicates |
| Background pending Influx write | Service returns success before buffer flush | Application reports success before real write is confirmed |

Never use Spring `@Transactional` to create the illusion that SQL and InfluxDB committed atomically. `@Transactional` only controls the chosen transaction manager and resources enlisted in that transaction; InfluxDB HTTP writes do not automatically enlist in a JDBC transaction.

If business logic needs a SQL transaction, complete the SQL transaction first. Event propagation to InfluxDB must have its own retry or recovery mechanism.

## 5. What Gap Does the Transactional Outbox Solve?

A transactional outbox stores an event record in the **same database and same transaction** as the business change.

~~~mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant DB as Relational DB
    participant Relay as Outbox Relay
    participant MQ as RabbitMQ
    participant Consumer as Influx Consumer
    participant TS as InfluxDB

    API->>DB: Update business row
    API->>DB: Insert outbox event
    DB-->>API: Commit both rows
    Relay->>DB: Claim pending outbox row
    Relay->>MQ: Publish event
    MQ-->>Relay: Publisher confirm
    Relay->>DB: Mark event published
    MQ->>Consumer: Deliver event
    Consumer->>TS: Write time-series point
    TS-->>Consumer: Write succeeded
    Consumer-->>MQ: Consumer acknowledgement
~~~

Key points:

1. If the business transaction rolls back, both the business row and outbox row roll back.
2. If the transaction commits, the outbox row persists durably in the database.
3. The relay can retry publishing when the broker or network fails.
4. Mark the outbox row published only after receiving the appropriate publisher confirm.
5. The consumer acknowledges the message only after writing to InfluxDB succeeds.
6. If any step repeats due to a crash or timeout, the consumer must tolerate duplicate delivery.

An outbox does not create exactly-once delivery across the database, broker, and InfluxDB. It establishes the foundation for at-least-once delivery with retries and idempotent processing.

### 5.1. Reference Outbox Table

Example PostgreSQL schema:

~~~sql
CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    locked_until TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (created_at)
    WHERE status = 'PENDING';
~~~

| Field | Meaning |
| --- | --- |
| `id` | Stable, unique event ID |
| `aggregate_type` | Entity type producing the event |
| `aggregate_id` | Related device/order/account ID |
| `event_type` | Explicitly versioned event type name |
| `schema_version` | Payload structure version |
| `payload` | JSON event content |
| `status` | PENDING, PUBLISHED, or error status per design |
| `attempts` | Publish attempt count |
| `created_at` | Event creation timestamp |
| `published_at` | Timestamp broker confirmed publish |
| `locked_until` | Lease allowing another worker to take over if a relay dies |
| `last_error` | Latest error; bound length and avoid storing secrets |

Do not retain all events forever in the outbox. Have an archive or cleanup policy once events are published and past audit/replay windows.

## 6. Writing Business Row and Outbox in the Same Transaction

Example Spring Boot service:

~~~java
@Service
public class SensorConfigurationService {

    private final SensorRepository sensorRepository;
    private final OutboxRepository outboxRepository;
    private final ObjectMapper objectMapper;

    public SensorConfigurationService(
            SensorRepository sensorRepository,
            OutboxRepository outboxRepository,
            ObjectMapper objectMapper) {
        this.sensorRepository = sensorRepository;
        this.outboxRepository = outboxRepository;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void updateSamplingInterval(
            UUID sensorId,
            int intervalSeconds) {

        Sensor sensor = sensorRepository.findById(sensorId)
            .orElseThrow();

        sensor.changeSamplingInterval(intervalSeconds);
        sensorRepository.save(sensor);

        SamplingIntervalChanged event =
            new SamplingIntervalChanged(
                UUID.randomUUID(),
                sensorId,
                intervalSeconds,
                Instant.now(),
                1
            );

        outboxRepository.save(
            OutboxEvent.pending(
                event.eventId(),
                "Sensor",
                sensorId.toString(),
                "SamplingIntervalChanged",
                event.schemaVersion(),
                toJson(event)
            )
        );
    }

    private String toJson(Object event) {
        try {
            return objectMapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", ex
            );
        }
    }
}
~~~

`SensorConfigurationService` needs only the relational database transaction manager. If event serialization or outbox insertion fails, the exception rolls back the transaction under Spring's default unchecked-exception behavior.

Notes:

- Use the same datasource/transaction manager for the business row and outbox row.
- Do not call RabbitMQ or InfluxDB inside this transaction.
- Event payloads should contain the data consumers need, avoiding callbacks to query state that may change later.
- Do not include tokens, passwords, or unnecessary personal data in payloads.
- Generate the event ID before persisting and preserve that ID across all retries.

If a system spans multiple independent business databases, each database needs an outbox within its own transaction or an equivalent CDC design. You cannot insert an outbox row into a second database and assume both databases commit together.

## 7. Relay Forwarding Outbox Rows to RabbitMQ

The relay reads unpublished outbox rows and sends them to the broker. The relay can run inside the same Spring Boot application or as a standalone service.

A typical relay cycle:

1. Open a short transaction and claim a batch of PENDING rows.
2. Assign a time-limited lease or PROCESSING status.
3. Commit the claim transaction.
4. Publish messages to the broker outside any transaction.
5. Wait for publisher confirms and check whether messages were routed.
6. If successful, mark PUBLISHED in a new transaction.
7. On failure, increment attempts, record last_error, and schedule retry.

Never hold a SQL transaction open while waiting on the network or publisher confirms. Long transactions hold row locks, tie up the connection pool, and contend with business traffic.

### 7.1. Safe Multi-Worker Claiming

In PostgreSQL, `FOR UPDATE SKIP LOCKED` lets multiple relays grab disjoint batches of rows without blocking on the same locks:

~~~sql
SELECT id, payload, event_type, schema_version
FROM outbox_event
WHERE status = 'PENDING'
  AND (locked_until IS NULL OR locked_until < now())
ORDER BY created_at
LIMIT 100
FOR UPDATE SKIP LOCKED;
~~~

Inside that transaction, update `locked_until` for claimed rows and commit. The SQL above illustrates row selection only; real implementations must update leases, handle lease expiration, track attempts, and manage error states.

If a relay stops between claiming and publishing, lease expiration lets another worker take over. If a relay publishes successfully yet crashes before marking PUBLISHED, the event may be published again. This is an intentional duplicate in an at-least-once model; consumers must handle it.

### 7.2. Publisher Confirms

Enable correlated publisher confirms in Spring Boot:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Publisher confirms indicate the broker took responsibility for the message on the publish leg. With `mandatory` and publisher returns, the application can also detect messages not routed to any matching queue.

Example sending a message with a correlation ID:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation =
    new CorrelationData(event.eventId().toString());

rabbitTemplate.convertAndSend(
    "telemetry.exchange",
    "sensor.reading",
    event,
    correlation
);

var confirm = correlation.getFuture().get(10, TimeUnit.SECONDS);
if (!confirm.isAck()) {
    throw new IllegalStateException("RabbitMQ did not confirm the event");
}
if (correlation.getReturn() != null) {
    throw new IllegalStateException("Event was not routed to a queue");
}
~~~

The relay must await `correlation`'s confirm result, checking nacks, timeouts, and returned messages before marking the outbox row PUBLISHED. `CorrelationData.getReturn()` is available in Spring AMQP 3.2+; on older versions, use `RabbitTemplate.ReturnsCallback` to detect unrouted messages. Confirm retrieval is asynchronous; never treat `convertAndSend()` returning normally as proof the broker received the message.

Publisher confirms do not mean a consumer has processed the event. They are two independent acknowledgements: publisher confirm protects the producer → broker hop; consumer acknowledgement protects the broker → consumer hop.

## 8. Designing a Stable Event Contract

Messages should be a data contract independent of any single service's internal classes. Never use Java serialization coupled to class names and package/class versions between producers and consumers.

Example JSON event:

~~~json
{
  "eventId": "b8e2f40a-8c73-4f47-8d5d-0f2d5dbde002",
  "eventType": "SensorReadingRecorded",
  "schemaVersion": 1,
  "sensorId": "sensor-17",
  "site": "plant-a",
  "occurredAt": "2026-12-07T08:15:30.125Z",
  "temperatureC": 28.4,
  "sequence": 18342
}
~~~

A sound event contract should include:

- `eventId`: unique identifier preserved across retries.
- `eventType`: stable event category name.
- `schemaVersion`: payload version.
- `occurredAt`: business/device event timestamp with explicit timezone.
- `aggregateId` or `sensorId`: related entity.
- Data fields needed for projections.
- `sequence` if ordering or gap detection is required.

Never use the time a consumer receives a message as the measurement timestamp when the payload already contains the real event time. During queue backlogs, processing time can lag far behind sensor measurement time.

### 8.1. Schema Evolution

When adding or modifying fields:

- Add optional fields with safe defaults when older consumers can ignore them.
- Increment `schemaVersion` for breaking structural or semantic changes.
- Consumers must reject or separately route unsupported payload versions.
- Never reuse an existing field name with a different meaning.
- Retain older event formats long enough for lagging consumers to drain.

If transforming across multiple versions is required, place mapping logic in an adapter layer prior to creating the Influx point. Never scatter schema compatibility logic across listeners.

## 9. Consumer Converting Events to Time-Series Points

The consumer receives the event, validates payload, maps to a `Point`, and writes to InfluxDB. The example below uses the InfluxDB 2.x Java client.

Reference dependency:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Create the converter/writer service:

~~~java
@Service
public class SensorReadingWriter {

    private final WriteApiBlocking writeApi;

    public SensorReadingWriter(InfluxDBClient client) {
        this.writeApi = client.getWriteApiBlocking();
    }

    public void write(SensorReadingRecorded event) {
        Point point = Point.measurement("sensor_readings")
            .addTag("site", event.site())
            .addTag("sensor_id", event.sensorId())
            .addField("temperature_c", event.temperatureC())
            .addField("sequence", event.sequence())
            .addField("schema_version", event.schemaVersion())
            .time(
                event.occurredAt().toEpochMilli(),
                WritePrecision.MS
            );

        writeApi.writePoint(point);
    }
}
~~~

This example uses millisecond timestamps. If the source emits multiple measurements on the same series within one millisecond, pick a finer precision ensuring timestamps match actual source resolution. Never randomly increment timestamps just to avoid duplicates because it falsifies measurement time.

`WriteApiBlocking.writePoint()` returns after the synchronous write finishes or throws an error. This is clear for consumer examples that must acknowledge messages only after InfluxDB accepts the write.

### 9.1. Choosing Tags and Fields for Projections

| Event Value | Recommended Storage | Reason |
| --- | --- | --- |
| `site` | Tag if site count is finite | Commonly used for filtering/grouping |
| `sensorId` | Tag if cardinality is controlled and queried by device | Enables series filtering per sensor |
| `temperatureC` | Float field | Measurement varying over time |
| `sequence` | Integer field | Observed value, not a query dimension |
| `schemaVersion` | Integer field | Payload metadata |
| `occurredAt` | Point timestamp | Measurement time axis |
| `eventId` | Keep in event/outbox; write as field only if secondary lookup is needed | Fields do not make a point unique |

Do not turn every attribute into a tag. Per-event unique tags such as UUIDs or request IDs drive up cardinality rapidly. Use tags for stable dimensions frequently queried; use fields for measurements and continuously varying data.

## 10. Consumer Acknowledgements and When to Acknowledge Messages

A consumer should report processing success only after the InfluxDB write succeeds.

With Spring AMQP, listener containers support acknowledgement modes. In the default `AUTO` mode, the container acknowledges the message when the listener completes normally; if the listener throws an exception, error-handling/retry policies govern subsequent delivery.

Example:

~~~java
@Component
public class SensorReadingListener {

    private final SensorReadingWriter writer;

    public SensorReadingListener(SensorReadingWriter writer) {
        this.writer = writer;
    }

    @RabbitListener(queues = "${app.messaging.sensor-reading-queue}")
    public void handle(SensorReadingRecorded event) {
        writer.write(event);
    }
}
~~~

If `writer.write()` throws an exception, the listener does not complete normally. Retry/requeue settings decide whether the message is redelivered or rejected/dead-lettered.

Never use the asynchronous Influx write API to enqueue and return immediately if the container acknowledges upon listener return. With background `WriteApi`, placing a point into the buffer does not mean it has been flushed or confirmed by the server. When using async batching for higher throughput, tie acknowledgements to batch flush/callback results and track exactly which messages belong to each confirmed batch.

### 10.1. Bounded Retries and Dead Letter Queues

Retry configurations must have bounds, backoff, and a dead-letter path. Spring Boot retry property names should be verified against your exact version:

The example below uses Spring Boot 3.5 property names:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        retry:
          enabled: true
          initial-interval: 1s
          multiplier: 2
          max-interval: 30s
          max-attempts: 5
~~~

In Spring Boot 4.0, the corresponding property is renamed `max-retries`. Never declare both; use the exact name matching your application's BOM.

When retries are exhausted, the configured recoverer and broker dead-letter exchange/queue determine where the message goes. Do not assume declaring retries alone provisions a DLQ; you must declare the queue, dead-letter exchange, and proper routing.

| Failure | Typically Appropriate Handling |
| --- | --- |
| InfluxDB timeout or unavailable | Retry with backoff |
| HTTP 429/rate limit | Honor Retry-After if supported by client/API |
| HTTP 5xx | Bounded retry |
| Payload missing required field | Reject and send to DLQ for investigation |
| Unsupported schema version | DLQ or dedicated compatibility queue |
| Token revoked/401 | Stop tight retries, alert configuration error, recover after fixing credentials |
| Measurement/schema conflict | DLQ or quarantine, fix mapping before replaying |

Never requeue indefinitely on permanent errors. If consumers immediately requeue unprocessable messages, the system enters a redelivery loop burning CPU and bandwidth with no progress.

## 11. Idempotency: Tolerating Multiple Deliveries

In distributed systems, an event may be sent or delivered multiple times:

- Publisher misses the confirm even though the broker accepted the message.
- Relay crashes after publishing but before marking the outbox row.
- Consumer writes to InfluxDB successfully and crashes before acknowledging.
- Broker redelivers the message when the consumer connection drops before acknowledgement.

Therefore, never build a system assuming "each event executes exactly once."

### 11.1. Idempotency in the Outbox

Keep the event ID stable from outbox creation through publishing. Never generate a new UUID on each retry.

The relay marks PUBLISHED only after publisher confirm. If uncertain whether the broker received it, retry with the same event ID; consumers may receive duplicates.

### 11.2. Idempotency in InfluxDB 2.x

In InfluxDB 2.x, a point is identified by measurement, tag set, and timestamp. When rewriting a point with the same identity:

- New field sets are merged with existing field sets.
- Matching field keys take the new value.
- An `event_id` field does not give the point a distinct identity because fields are not part of the tag set.

Accordingly, projections must generate points deterministically: the same event produces the exact same measurement, tag set, timestamp, and field values. Retrying the same point converges stably when contents match.

However, if two distinct events share the same measurement, tag set, and timestamp, they can collide and merge into one point. For instance, two readings from the same sensor in the same millisecond with identical tags can overwrite each other's fields.

Solutions:
- Use timestamp precision sufficient for the real measurement cadence.
- Avoid rounding timestamps where collisions could occur.
- Use sequence numbers or event identities from the business source to detect duplicates.
- If individual events must be stored with independent identities, keep events in a relational/event store; InfluxDB can serve as an aggregated projection.
- Add event ID as a tag only when per-event querying is truly required and cardinality cost has been evaluated.

Do not treat InfluxDB as a general-purpose deduplication store replacing application event IDs and processing state.

### 11.3. Do Not Confuse InfluxDB 2 and 3 Semantics

The duplicate-point behavior above applies to InfluxDB 2.x TSM. InfluxDB 3 Core has different duplicate and overwrite rules; InfluxDB 3 documentation warns against relying on write delays to determine overwrite ordering. When using the v3 Java client or InfluxDB 3, design append-only/identity rules according to that version's documentation rather than copying v2 deduplication assumptions.

## 12. Ordering and Entity-Level Partitioning

Not every metric requires strict processing order. Yet for counters, device states, or state transitions, ordering affects outcomes.

For example, a device emits:
1. `started`
2. `running`
3. `stopped`

If a consumer processes `stopped` before `running`, the state projection can end up wrong.

Mitigations:
- Include `aggregateId` or `sensorId` in events.
- Use monotonically increasing `sequence` per entity if the producer can supply it.
- Route the same key to the same partition/queue when supported by the broker and topology.
- Limit concurrency where sequential processing is needed.
- Have consumers check sequence numbers to detect late or missing events.
- For independent gauge metrics, parallel processing can be allowed, using `occurredAt` as the timestamp.

RabbitMQ can deliver messages concurrently to multiple consumers; never assume completion order matches publish order. If ordering is required, design explicit partitioning and concurrency controls rather than relying on a single queue alone.

## 13. Batching and Backpressure

Queues absorb bursts, yet they do not give InfluxDB infinite write capacity. If producer rates exceed consumer rates for sustained periods, queue depth grows.

Metrics to monitor:
- Message publish rate and consume rate.
- Ready and unacknowledged queue counts.
- Age of the oldest message.
- Pending outbox count and oldest pending outbox age.
- Retry rates, DLQ counts, and publisher confirm failures.
- InfluxDB write latency, error rates, and HTTP 429/5xx responses.
- Consumer concurrency, CPU, memory, and connection pools.

### 13.1. Prefetch and Concurrency

Prefetch caps how many unacknowledged messages are delivered to a consumer/channel. Overly high prefetch increases memory usage and in-flight message counts in consumers. Overly small prefetch can limit throughput when per-message processing has high latency.

Increase concurrency only when InfluxDB can absorb more writes, strict per-key ordering is unneeded or properly partitioned, connection pools suffice, and retries will not trigger a thundering herd upon recovery.

### 13.2. Batch Writing to InfluxDB

Under high throughput, grouping points into batches cuts network and request overhead. The InfluxDB 2.x Java client provides synchronous and asynchronous write APIs.

Safety rules:
- Acknowledging each message after `WriteApiBlocking` has clear semantics yet may issue many requests.
- When batching, acknowledge messages only after the batch flushes successfully.
- If the entire batch fails, acknowledge none of the messages in that batch.
- If partial failures occur, you need APIs/callbacks reporting scope granularly enough to know which messages succeeded.
- Never acknowledge merely because `WriteApi` accepted points into its internal buffer.
- Balance batch size and flush interval between throughput and latency.

Backpressure can be managed by reducing consumer concurrency, lowering prefetch, pausing consumption, or letting the queue hold backlog within calculated capacity. Never cope with backlog by growing application memory buffers without bounds.

## 14. Queues Do Not Replace Databases and Outboxes

A queue is a message transport; messages can be deleted after acknowledgement or retention expiry. Never use a queue as the sole system of record.

If events must be audited or replayed months later:
- Retain business state and outbox/event logs with appropriate retention.
- Store payloads/schema versions sufficient for replay.
- Provide bounded replay procedures by time range or event ID.
- Track mapping versions when rebuilding InfluxDB projections.

When using CDC such as Debezium to read database transaction logs, the CDC connector can replace polling the outbox relay. Yet event contracts, consumer idempotency, retries, and DLQs remain necessary. CDC does not magically wrap InfluxDB writes and database transactions into one atomic transaction.

## 15. Choosing an Architecture by Requirement

| Requirement | Recommended Architecture | Reason |
| --- | --- | --- |
| Telemetry tolerates dropping a few points | Gateway → InfluxDB directly | Simple, minimal moving parts |
| Service emits secondary, rebuildable metrics | DB commit → best-effort listener or rebuild job | No queue needed when a recovery source exists |
| Business events must never be lost | DB transaction + outbox + broker + consumer | Persists events atomically with business state |
| Large ingest bursts | Outbox/producer → durable queue → batch consumer | Paces delivery and absorbs spikes |
| Multiple downstream consumers | Outbox → exchange/topic → multiple queues | Decouples consumers by purpose |
| Dashboards tolerate a few seconds of lag | Async projection | Separates business request latency from InfluxDB |
| Needs projection replay | Outbox/event log/CDC with retention | Provides a durable source to rebuild from |

Questions to ask before adding RabbitMQ:
- Can the data source resend on failure?
- Would losing a few metrics corrupt business correctness?
- Are retries needed during InfluxDB downtime?
- Is burst absorption or independent consumer scaling needed?
- Do multiple consumers need the same event?
- Is replay/backfill required?

If most answers are no, a queue may only add unnecessary complexity.

## 16. Reference Spring Boot Configuration Implementation

With Spring Boot, use Spring Data JDBC/JPA or the JDBC starter for the business database, the Spring AMQP/RabbitMQ starter for RabbitMQ, and the InfluxDB 2.x Java client to write projections.

Example queue configuration:

~~~yaml
app:
  messaging:
    sensor-reading-queue: `{RABBITMQ_SENSOR_QUEUE:telemetry.sensor.reading}

spring:
  rabbitmq:
    host: `{RABBITMQ_HOST:localhost}
    port: `{RABBITMQ_PORT:5672}
    username: `{RABBITMQ_USERNAME:guest}
    password: `{RABBITMQ_PASSWORD:}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        retry:
          enabled: true
          initial-interval: 1s
          multiplier: 2
          max-interval: 30s
          max-attempts: 5
~~~

These example values target local development. Production requires dedicated credentials, TLS if broker traffic crosses untrusted networks, durable exchanges/queues, persistent message delivery, and dead-letter topology.

Declare the Spring Boot AMQP starter dependency via BOM:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

With an outbox, the service needs `@EnableScheduling` if the relay runs via `@Scheduled`, or a dedicated worker. Never place publish logic directly in entity callbacks or JPA lifecycle hooks; keep transaction boundaries in the service layer.

## 17. Observing and Operating the Integration Pipeline

An event pipeline has multiple points where slowdowns or failures occur. Monitoring queue depth alone is insufficient.

| Area | Metrics/Signals to Watch | Warning Signs |
| --- | --- | --- |
| API/business DB | Transaction latency, rollback rate, connection pool | Slow DB or rising transaction rollbacks |
| Outbox | Pending rows, oldest pending age, attempts, lease expirations | Relay stopped or falling behind |
| Publisher | Confirm latency, nacks, returned/unroutable messages | Broker/exchange/routing misconfiguration |
| RabbitMQ | Queue depth, unacked count, consumer count, redeliveries | Under-provisioned consumers or recurring failures |
| Consumer | Processing latency, exception rate, batch size | Mapping bugs or InfluxDB write errors |
| InfluxDB | Write latency, write errors, rate limits, series cardinality | Slow ingest or schema overload |
| DLQ | Message count, oldest age, failure reasons | Needs investigation and replay |

Use event ID as a correlation ID across API, outbox relay, and consumer logs. Never log full payloads or credentials. Logs should answer:
- Which transaction created the event?
- Was the outbox row claimed and published?
- Did the broker confirm it?
- How many times did the consumer process the event?
- Did the InfluxDB write succeed?
- If dead-lettered, what was the reason?

## 18. Failure Scenarios and Recovery

### 18.1. Database Commit Succeeds While Relay Is Stopped

The outbox row stays in the database in pending status. Once the relay resumes, it continues claiming and publishing. Monitor pending age to detect backlogs.

### 18.2. Broker Receives Message Yet Publisher Confirm Is Lost

The relay cannot know for sure whether the broker persisted it. The relay retries with the same event ID. Consumers may receive a duplicate; idempotent projections handle it.

### 18.3. Consumer Writes to InfluxDB and Crashes Before Ack

The broker redelivers the message. The consumer writes the point again. In InfluxDB 2.x, if measurement, tag set, timestamp, and field values match, re-writing converges on the same point. If distinct events share an identity, data can merge/overwrite; prevent collisions in schema design.

### 18.4. Extended InfluxDB Outage

Listeners fail and retry within configured bounds. Messages then route to the configured DLQ topology. Queues retain the backlog during the outage; once InfluxDB recovers, operators can replay the DLQ in controlled batches.

Never enable infinite requeuing for non-self-healing errors. Set alerts when DLQ counts rise or oldest message age exceeds thresholds.

### 18.5. New Event Schema with Older Consumer

The consumer inspects `schemaVersion`. If unsupported, route to a DLQ/compatibility queue rather than writing partial data under the wrong schema. Deploy compatible consumers and replay events.

### 18.6. InfluxDB Accepts Write Yet Queries Do Not Immediately Reflect It

Do not assume every query reflects writes instantaneously across all versions/deployments. Verify write responses, bucket/database, time ranges, retention, and server semantics. Asynchronous projections inherently introduce lag relative to business transactions.

## 19. Practice Exercises with Answers

**Exercise 1 — Choosing Source of Truth.** Where should payment status and sensor temperature primarily be stored?

**Answer:** Payment status belongs in the business database; time-series temperature belongs in InfluxDB. Never use InfluxDB as the authoritative source confirming payment transactions.

**Exercise 2 — Dual Write.** Why does `@Transactional` around a JDBC update and an Influx HTTP write not guarantee both commit together?

**Answer:** The JDBC transaction manager does not automatically enlist the InfluxDB HTTP API into the same ACID transaction. One can succeed while the other fails.

**Exercise 3 — AFTER_COMMIT.** Which phase does `@TransactionalEventListener` run in by default? Does it survive a process crash?

**Answer:** `AFTER_COMMIT` by default. It does not create a durable queue; the process can crash after commit before the listener completes.

**Exercise 4 — Outbox.** How must business rows and outbox rows be written?

**Answer:** In the same transaction and the same relational database/transaction manager so they commit or roll back atomically.

**Exercise 5 — Publisher Confirm.** Does a publisher confirm prove the consumer processed the message?

**Answer:** No. It confirms the broker accepted responsibility on the publish leg; consumer acknowledgement is a separate confirmation after processing.

**Exercise 6 — Consumer Ack.** Why should you not acknowledge after calling asynchronous `WriteApi` when points are only enqueued in the buffer?

**Answer:** Because the write may not be flushed or confirmed by the server yet. The listener must wait for flush/write success results before acknowledging.

**Exercise 7 — Event Identity.** Does storing `event_id` in a field make an InfluxDB 2.x point unique?

**Answer:** No. Point identity is determined by measurement, tag set, and timestamp; fields do not participate in identity.

**Exercise 8 — Retries.** When should messages be routed to a DLQ?

**Answer:** When retries are exhausted or payload/schema/configuration errors cannot self-heal; the DLQ enables investigation and controlled replay.

**Exercise 9 — Is a Queue Mandatory?** A gateway sending metrics can buffer and retry locally. Is adding RabbitMQ required?

**Answer:** Not necessarily. If load decoupling, multiple consumers, replay, or centralized durable retries are not needed, direct writes may suffice.

**Exercise 10 — Ordering.** A device emits state-transition events that must stay in order. What must be added?

**Answer:** Use device-based keys, monotonically increasing sequences, consistent routing/partitioning, and matching concurrency limits; never rely on completion ordering across multiple consumers.

## 20. Pre-Implementation Design Checklist

| Item | Question | Acceptance Criterion |
| --- | --- | --- |
| Data ownership | Which DB is source of truth for each entity? | No split ownership of business state |
| Transactions | Which business changes must commit together? | Grouped within a relational transaction |
| Projections | Does InfluxDB store measurements or business state? | Primarily time-series projections |
| Queue necessity | Are retries, burst buffering, replay, or fan-out needed? | Broker added only with clear justification |
| Outbox | Are business row and event atomic? | Same database transaction |
| Relay | Are leases, batch limits, and recovery in place? | Relay crashes do not lose outbox rows |
| Publisher | Are confirms and mandatory returns enabled? | Knows whether broker accepted and routed messages |
| Consumer | Ack only after write succeeds? | No ack after async enqueue |
| Retries | Are backoff and bounds configured? | No infinite redelivery loops |
| DLQ | Are topology and handling procedures defined? | Poison messages do not block the main queue |
| Idempotency | Is the event ID stable? | Retries preserve event identity |
| Influx schema | Do tag dimensions have reasonable cardinality? | Never blindly turn UUIDs/event IDs into tags |
| Timestamps | Using event time and matching precision? | No rounding-induced collisions |
| Ordering | Is per-aggregate ordering required? | Sequence/partitioning/concurrency designed |
| Backpressure | Are prefetch, concurrency, and batch sizes capped? | Consumers cannot overwhelm InfluxDB |
| Replay | Are data sources and version mappings available? | Projections can be rebuilt |
| Observability | Monitoring outbox, queues, DLQ, and Influx writes? | Bottlenecks visible at each stage |
| Security | Do payloads/logs contain secrets or PII? | Transmit only necessary data |

## 21. Version Scope and Architectural Boundaries

The Java write examples in this lesson use the InfluxDB 2.x Java client and RabbitMQ via Spring AMQP. The principles of source of truth, transaction boundaries, outbox, publisher confirms, consumer acknowledgements, retries, and idempotency are not tightly coupled to InfluxDB.

Items to re-verify when changing versions:
- InfluxDB 2.x and 3.x have different duplicate-point semantics; do not carry v2 overwrite assumptions into v3.
- v2 and v3 Java clients have different artifacts and APIs.
- Spring Boot/Spring AMQP property names, retry configuration, and listener behaviors can change across releases.
- RabbitMQ queue types, delivery limits, and dead-letter behaviors depend on broker version and queue type.
- SQL claim queries such as `SKIP LOCKED` depend on the RDBMS; use the equivalent syntax if not on PostgreSQL.

There is no automatic distributed transaction spanning a relational DB, RabbitMQ, and InfluxDB in this pattern. The architecture achieves reliability through local transactions + outbox + publisher confirms + consumer acknowledgements + retries + idempotent projections and monitoring.

## 22. Official Reference Documentation

1. [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — `@TransactionalEventListener`, BEFORE_COMMIT/AFTER_COMMIT/AFTER_ROLLBACK phases, and behavior without a transaction.
2. [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) — transaction manager, rollback semantics, and proxy limitations.
3. [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) — `RabbitTemplate`, `@RabbitListener`, retries, and listener containers.
4. [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html) — correlated confirms, callbacks, and returned messages.
5. [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/) and [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/) — version-specific listener retry property names.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ack, publisher confirm, prefetch, nack, and requeue.
7. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — at-least-once delivery, retransmission, duplicates, and idempotent consumers.
8. [InfluxDB 2.x Java client](https://github.com/influxdata/influxdb-client-java) — dependencies, `WriteApiBlocking`, `WriteApi`, and write/query examples.
9. [InfluxDB 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — point identity and duplicate-point field merging rules.
10. [InfluxDB 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — choosing tags/fields and controlling cardinality.
11. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — differing duplicate/overwrite notes in InfluxDB 3.

> **Architectural principle:** the business database holds transactional state; InfluxDB holds time-series projections; the broker transports events when load decoupling and retries are needed. Write business rows and outbox rows in one transaction, confirm publishing on the producer side, acknowledge on the consumer side only after writes succeed, and design idempotent projections to tolerate repeated deliveries.
