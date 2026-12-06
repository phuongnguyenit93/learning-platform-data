# Event Identity, Contract Versioning, and Shared Metadata

## Objectives

Kafka transports records between independent services. For producers and consumers to share the same understanding, each record needs a clear data contract: what the event is, who emitted it, which business entity it belongs to, when it occurred, which version is in use, and which request/trace it correlates to. Without this information, consumers easily misinterpret payloads, process duplicates during replays, or fail to trace errors across multiple services.

A data contract is not just a JSON, Avro, or Protobuf schema. It also covers naming conventions, Kafka keys, headers, timestamps, versioning, compatibility, ownership, and change policies.

After this lesson, you will be able to:

- Distinguish event ID, event type, event version, schema version, and Kafka offset.
- Design a shared metadata envelope for domain events.
- Choose stable Kafka keys to preserve per-aggregate ordering.
- Decide which fields belong in the payload and which belong in Kafka headers.
- Manage schemas and roll out contract changes compatibly with old consumers.
- Propagate correlation IDs, causation IDs, and trace context across services.
- Design idempotency, replay, and auditing based on event identity.
- Build checklists and contract tests for producers/consumers.

## 1. What Is a Data Contract?

A data contract is an agreement between emitter and receiver on the structure, meaning, and usage of data. For Kafka, the contract should document both the record itself and the topic's operational context.

A practical data contract typically includes:

| Component | Question to Answer |
|---|---|
| Event type | Which business event occurred? |
| Event identity | How do we recognize that two deliveries represent the same event? |
| Schema | What structure and data types does the payload have? |
| Version | Which versions do consumers support? Is the change compatible? |
| Kafka key | Which partition does the record route to, and which entity requires ordering? |
| Headers/metadata | How are correlation, trace, tenant, source, and content type passed? |
| Semantics | What fact does the event represent, at what instant, and can it be replayed? |
| Ownership | Which team/service owns the schema and is responsible for changes? |
| Operations | How are retention, ACLs, retries, DLTs, replays, and SLOs defined? |

For example, `OrderCreated` must clarify that it marks when an order was accepted and created successfully, not when the user clicked the checkout button. If producers and consumers disagree on this meaning, even a completely valid schema causes business bugs.

### 1.1. Distinguishing Record, Event, and Command

- **Event:** describes a fact that already happened, typically past tense such as `OrderCreated` or `PaymentCaptured`.
- **Command:** requests a service to perform an action, such as `CapturePayment` or `CreateShipment`.
- **Record:** the unit of data Kafka stores in a partition, consisting of key, value, timestamp, and headers. A record can carry an event, a command, or other data.

Never name an event like a command if consumers might treat it as a request to repeat an action. When replaying an event that already happened, consumers should rebuild state or projections from that fact rather than re-invoking irreversible actions.

## 2. Shared Metadata Envelope

An event envelope wraps the domain payload. Envelopes let services share a consistent way of identifying, tracing, and versioning events without redefining those fields in every payload.

Example envelope:

```json
{
  "eventId": "01934d4e-9b6a-7c2f-8b1a-6d3c2a7e1001",
  "eventType": "com.acme.orders.OrderCreated",
  "eventVersion": "1.0",
  "source": "order-service",
  "subject": "order/ORD-1001",
  "tenantId": "tenant-01",
  "occurredAt": "2026-11-20T08:15:30.125Z",
  "publishedAt": "2026-11-20T08:15:30.180Z",
  "correlationId": "req-8f31a2",
  "causationId": "cmd-3a7c11",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-01",
    "totalAmount": 125000,
    "currency": "VND"
  }
}
```

This is an application-defined envelope, not a mandatory Kafka schema. You can adopt CloudEvents as a metadata standard or use an internal envelope, provided the contract is documented and applied consistently.

### 2.1. Core Metadata Fields

| Field | Meaning | Recommended Rule |
|---|---|---|
| `eventId` | Unique identifier of one logical event | Generated once; preserved on retry/replay/republish of the same event |
| `eventType` | Event type name | Stable, namespaced; avoid using Java class names as contracts if classes can be refactored freely |
| `eventVersion` | Contract/semantic version the event follows | Use documented versioning rules; do not confuse with Schema Registry version |
| `source` | Service or system emitting the event | Use a stable logical name, not ephemeral hostnames/pod IDs |
| `subject` | Business entity the event refers to | E.g. `order/ORD-1001`; keep conventions consistent |
| `tenantId` | Tenant scope in multi-tenant systems | Required if tenant data isolation is needed; validate from a trusted source |
| `occurredAt` | Instant the event actually occurred in the domain | UTC, standard format; never changes on replay |
| `publishedAt` | Instant the application began the first publish of the event | Saved with outbox and preserved on retries; may differ from `occurredAt` |
| `correlationId` | Groups operations belonging to the same business flow/request | Preserved across downstream steps sharing the same correlation |
| `causationId` | ID of the command/event that directly caused this event | Supports constructing causal chains |
| `traceparent` | W3C Trace Context for linking distributed traces | Propagate in valid format and start a new span at each service |

Not every event needs every field. Contracts should specify required fields, optional fields, origin, and behavior when absent. For example, `tenantId` may be omitted in single-tenant systems; `correlationId` may be absent for events emitted by batch jobs.

## 3. Distinguishing Identifiers and Versions

The following fields are often confused yet solve distinct problems.

| Value | What Does It Identify? | Does It Change on Replay? |
|---|---|---|
| `eventId` | One specific logical event | No; the same event must keep the same ID |
| `eventType` | Event category/type | Does not change merely because of replay |
| `eventVersion` | Event contract/semantic version | Does not change merely because of replay |
| Schema Registry version | A schema version registered in the registry | Not event-identifying metadata; new schemas may be created independently |
| Schema ID | A specific schema in registry/wire format | Depends on serializer and schema used when writing; not an event ID |
| Kafka offset | Record position within a partition | Unstable when copied to another topic or re-written |
| Kafka key | Value used for partitioning/routing and compaction semantics | Usually stable per aggregate; does not replace event ID |
| `correlationId` | A business flow spanning multiple events/commands | Preserved within the same flow; differs across flows |

For example, a single order may emit multiple events: `OrderCreated`, `OrderPaid`, `OrderShipped`. Each event has a distinct `eventId`, yet shares `subject=order/ORD-1001` and possibly the same correlation ID. The Kafka key is usually `ORD-1001` to keep the order's events in the same partition.

### 3.1. Event ID Is Not Aggregate ID

`orderId` identifies the order; `eventId` identifies one occurrence/change. An aggregate can emit hundreds of events over its lifecycle. Using `orderId` as the event ID can cause inbox/deduplication logic to treat subsequent valid events as duplicates.

### 3.2. Event Version Is Not Schema Version

Schema Registry may increment its version when adding an optional field without changing event semantics. Conversely, the same schema can undergo a semantic change if a team redefines `occurredAt` or `totalAmount` without altering structure.

Manage them separately:

- Schema version: managed by the registry per subject/schema.
- Event contract version: managed by the domain owner per change and semantics rules.
- Application version: service deployment version; never embed it into events for consumers to depend on specific builds.

Do not use a single version number to represent all three concepts.

## 4. Event Identity and Idempotency

`eventId` must be created at the point where the event originates and persisted alongside the event/outbox if used. When a producer retries due to timeouts, republishes from an outbox, or replays, the same logical event must retain the exact same ID.

Rules:

1. Generate the ID once when creating the event; never regenerate it inside each `send()` attempt.
2. Persist the ID with the payload/outbox record so process restarts still publish the same event.
3. Consumers use the ID to deduplicate within the same database transaction as business side effects when needed.
4. When emitting a new event caused by an older event, generate a new ID and set `causationId` to the preceding event/command ID.
5. When copying events to a replay topic, preserve the original `eventId` and attach separate `replayRunId`/source coordinates.

Example:

```text
Command CreateOrder: commandId = CMD-100
  -> OrderCreated: eventId = EVT-501, causationId = CMD-100
  -> PaymentRequested: eventId = EVT-502, causationId = EVT-501
  -> PaymentCaptured: eventId = EVT-503, causationId = EVT-502
```

If `PaymentCaptured` is replayed, `eventId` remains `EVT-503`. Consumers that already processed this event can detect the duplicate. Kafka producer idempotence protects protocol-level retries within a producer session; it does not replace business event IDs and consumer-side deduplication.

### 4.1. What Format Should Event ID Use?

You can use UUID, ULID, or a system-issued unique ID. The choice must satisfy:

- Collision probability suited to system scale.
- Easily stored, indexed, and passed across services.
- Contains no sensitive information or personal data.
- Independent of Kafka offsets, since offsets only have meaning within a topic-partition.
- Explicit canonicalization rules if constructed from multiple parts.

Avoid using a bare timestamp as an ID. Multiple events can be created in the same millisecond, clocks can skew, and timestamps do not guarantee uniqueness.

## 5. Kafka Keys and Per-Aggregate Ordering

Kafka keys determine partitions via the partitioner. If events for the same aggregate must be read in order within the same partition, use a stable aggregate ID as the key.

Example:

```text
Topic: orders.events
Key: ORD-1001
  offset 100: OrderCreated
  offset 105: OrderPaid
  offset 111: OrderShipped
```

Offsets may have gaps; append order within the partition is still preserved. A consumer group assigns that partition to at most one member at a time, so a sequential consumer observes partition order.

Do not use `eventId` as the key if the goal is preserving per-order ordering. Distinct event IDs can land in different partitions. Also avoid using `correlationId` as the key unless all events in a correlation truly need the same partition and load distribution remains acceptable.

### 5.1. Changing Partition Count Can Alter Key Mapping

With key-based partitioners, increasing partition counts can map the same key to a new partition. Older events for an aggregate may sit in an old partition while newer events land in another, breaking a single log order across the change. If per-aggregate ordering is a strict requirement, plan migrations/versioning and evaluate stable partitioning strategies.

### 5.2. Kafka Key Is Not a Unique Constraint

Kafka allows multiple records with the same key in a partition. Keys control routing and can serve as compaction keys; they do not prevent duplicates. To prevent duplicate processing, use `eventId` and consumer idempotency mechanisms.

## 6. Payload or Kafka Headers?

A Kafka record has a key, value, and headers. Contracts must specify which metadata lives in the value envelope and which lives in headers.

| Location | Should Contain | Notes |
|---|---|---|
| Kafka key | Aggregate ID or routing key | Does not replace event ID; governs partitioning |
| Value/payload | Event type, event version, and core domain data | Must stay with the event when exported, archived, or forwarded across systems |
| Headers | Correlation ID, `traceparent`, content type, tenant hint, source coordinates | Headers may be dropped or mapped differently by connectors/sinks/transforms; contract and test them |
| Schema wire metadata | Schema ID/format marker per serializer | Depends on wire format; do not confuse schema ID with event version |

A helpful rule: information required to interpret the event correctly in long-term storage or outside Kafka should live in the payload/envelope or be guaranteed by an explicit transport contract. Headers suit cross-cutting transport metadata such as tracing, routing, and content types.

If the same field appears in both payload and headers, designate which is authoritative. For example, `eventId` in the payload and the `event-id` header must match; producers/consumers should check consistency rather than silently picking one arbitrarily.

### 6.1. Header Names and Data Types

Kafka headers consist of string keys and byte array values. Use consistent lowercase naming conventions such as `event-id`, `event-type`, `event-version`, `correlation-id`, `causation-id`, `traceparent`, and `content-type`.

Text values should use UTF-8 encoding. If headers carry binary or repeated keys, the contract must document how to interpret them. Kafka permits multiple headers with the same key; `lastHeader()` only returns the last value, so avoid relying on that behavior if producers can append duplicate headers.

Never stuff large payloads, long stack traces, or sensitive data into headers. Headers are frequently copied across brokers/clients/connectors and may appear in logs or tooling.

## 7. Time Metadata: Occurred, Published, and Ingested

An event can carry multiple timestamps:

- `occurredAt`: instant the business event occurred at the source.
- `publishedAt`: instant the application initiated its first publish under this contract; preserved on retries.
- `ingestedAt`: instant the downstream system received/recorded the event.
- Kafka record timestamp: timestamp written by producer or broker per the topic/broker `message.timestamp.type`.

These values need not be equal. Producers can publish late due to outbox backlogs; consumers can lag; service clocks can skew.

Example:

| Milestone | Timestamp | Meaning |
|---|---|---|
| `occurredAt` | 08:00:00.000Z | Order created in the domain |
| `publishedAt` | 08:00:02.300Z | Outbox publisher sent the event 2.3 seconds later |
| `ingestedAt` | 08:00:05.100Z | Projection service processed it after receiving |

Calculate the right metric for the right purpose:

- Publish delay = `publishedAt - occurredAt`.
- Consumer processing delay = `ingestedAt - publishedAt`.
- End-to-end event age = current time - `occurredAt`.

Calculations require consistent timezone/clock discipline and tolerance for clock skew. Never substitute Kafka offsets for timestamps, and never assume timestamps establish a global order across partitions.

Normalize timestamps to UTC using ISO-8601/RFC 3339 or epoch values with documented units. Avoid generic field names like `timestamp` because consumers will not know whether it denotes business occurrence, publish, or ingestion time.

## 8. Correlation ID, Causation ID, and Distributed Tracing

These three concepts aid flow investigation without replacing one another:

| Metadata | Answers the Question | Example |
|---|---|---|
| `correlationId` | Which operations belong to the same business flow? | Checkout request and its related events |
| `causationId` | Which event/command directly triggered this event? | `PaymentRequested` caused `PaymentCaptured` |
| `traceparent` | Which span in a distributed trace links the services? | W3C Trace Context |

One correlation ID can span multiple traces if a business process stretches across multiple requests or jobs. One trace can contain multiple spans and start new consumer spans upon message processing. `causationId` captures domain-level causality, not a parent span ID.

### 8.1. Propagating W3C Trace Context

W3C Trace Context defines the `traceparent` header (and optional `tracestate`). Producers should inject the active context into Kafka headers; consumers extract context when starting processing and create a linked consumer span. Use OpenTelemetry instrumentation or propagators rather than concatenating trace IDs manually.

Do not use `correlationId` as `traceparent`: the two fields have different formats and purposes. Never place tokens, session IDs, or PII into tracing baggage without proper access controls and data policies.

## 9. CloudEvents as an Envelope Convention

CloudEvents is an open specification that standardizes event metadata across systems. Core attributes include:

| CloudEvents Attribute | Meaning |
|---|---|
| `specversion` | CloudEvents specification version |
| `id` | Event identifier within the source scope |
| `source` | Event emitter source |
| `type` | Event type |
| `subject` | Subject the event pertains to |
| `time` | Time when the event occurred |
| `datacontenttype` | Content type of `data` |
| `dataschema` | URI identifying the schema of `data`, if any |

Structured JSON example:

```json
{
  "specversion": "1.0",
  "id": "evt-501",
  "source": "/services/order-service",
  "type": "com.acme.orders.OrderCreated",
  "subject": "orders/ORD-1001",
  "time": "2026-11-20T08:15:30Z",
  "datacontenttype": "application/json",
  "dataschema": "https://schemas.acme.example/orders/order-created/1.0.0",
  "correlationid": "req-8f31a2",
  "causationid": "cmd-3a7c11",
  "data": {
    "orderId": "ORD-1001",
    "totalAmount": 125000,
    "currency": "VND"
  }
}
```

`specversion` is the CloudEvents version, not the domain event version. `id` is event identity; `type` is event type; `dataschema` identifies the schema of the `data` payload. Extension attributes like `correlationid` and `causationid` must follow CloudEvents attribute naming rules.

CloudEvents can be represented in structured mode inside the payload or binary mode with context attributes in Kafka headers and `data` in the value. Pick one mode and document it in the contract; do not mix both without conversion rules.

## 10. Schema Formats and Schema Registry

Kafka brokers store key/value bytes and do not automatically validate JSON/Avro/Protobuf schemas against domain semantics. Serializers/deserializers and Schema Registry (if used) allow producers/consumers to exchange versioned schemas and verify compatibility.

Common formats:

| Format | Characteristics | Points to Watch |
|---|---|---|
| JSON/JSON Schema | Human-readable and debuggable; common with APIs | Must explicitly define required/optional, types, `additionalProperties`, and compatibility |
| Avro | Compact schema; supports schema evolution and defaults | Reader/writer schema resolution depends on defaults and compatibility rules |
| Protobuf | Typed messages, field numbers, and generated code | Never reuse deleted field numbers; `reserve` removed numbers/names |

Schema Registry can store schemas by subject, assign registry versions and schema IDs, and enforce compatibility policies. Subject naming and wire formats depend on the specific registry/serializer. The schema ID in the wire payload is neither `eventId` nor `eventVersion`.

### 10.1. Compatibility Modes

Registries like Confluent Schema Registry commonly offer these compatibility modes; exact details depend on format and registry version:

| Mode | Goal |
|---|---|
| `BACKWARD` | New schema can read data written with the previous schema |
| `BACKWARD_TRANSITIVE` | New schema can read data from all previous versions in the subject |
| `FORWARD` | Old consumer/schema can read data written with the new schema per format rules |
| `FORWARD_TRANSITIVE` | Forward compatible with all previous versions |
| `FULL` | Backward and forward compatible with the immediately preceding version |
| `FULL_TRANSITIVE` | Compatible in both directions across all previous versions |
| `NONE` | No automatic compatibility checks applied |

Do not pick a mode by name alone. Determine who deploys first, which consumers may still run old schemas, and how long topics retain data. If consumers may read records from months ago, backward-transitive or an equivalent compatibility workflow is worth considering.

Registry compatibility checks schemas only by format and policy. It does not confirm that `totalAmount` kept the same currency unit, `occurredAt` kept the same meaning, or the event kept the same semantics. Domain contract reviews and contract tests are still needed.

## 11. Safe Schema Change Rules

Contract changes must account for new producers, old consumers, new consumers, and old records still within retention.

### 11.1. Adding Fields

Adding optional fields or fields with safe defaults is usually easier to keep compatible. Old consumers typically ignore new fields if the format/decoder allows; new consumers must handle old records where the field is absent.

Example adding `deliveryNote`:

```json
{
  "orderId": "ORD-1001",
  "customerId": "CUS-01",
  "totalAmount": 125000,
  "currency": "VND",
  "deliveryNote": null
}
```

Do not set a fabricated default if it alters business logic. For example, default `currency=VND` is valid only if the domain contract guarantees all old records truly used VND. If currency is unknown, represent unknown/absent state explicitly and handle it in consumers.

### 11.2. Removing or Renaming Fields

Directly renaming a field usually breaks old consumers. Safe strategy:

1. Add the new field while keeping the old field.
2. Producers write both fields during the transition phase if needed.
3. Consumers migrate to reading the new field with appropriate fallback.
4. Monitor consumer versions and usage.
5. Remove the old field only when no consumers depend on it and compatibility policies allow.

### 11.3. Changing Data Types

Changing `amount` from integer to string, or timestamps from milliseconds to seconds, can cause consumers to misinterpret data even when payloads still parse. Create a new field with an explicit name/unit, migrate in phases, and never change the meaning of an existing field.

### 11.4. Enums and Unknown Values

Consumers should have a strategy for new enum values. If a consumer fails upon encountering an unknown value, a single valid event can poison a partition. For extensible enums, consider string representation with an audited fallback/unknown branch; if using Protobuf/Avro, follow each format's enum evolution rules.

### 11.5. Deleting Protobuf Fields

Never reuse deleted field numbers. Mark removed numbers and names as `reserved` so future schemas do not accidentally assign new meanings to old bytes.

## 12. Java Example: Defining a Typed Envelope

You can use Java records to model the envelope. The example below assumes Java 17+:

```java
import java.time.Instant;
import java.util.UUID;

public record EventEnvelope<T>(
        UUID eventId,
        String eventType,
        String eventVersion,
        String source,
        String subject,
        String tenantId,
        Instant occurredAt,
        Instant publishedAt,
        String correlationId,
        String causationId,
        T data) {
}

public record OrderCreated(
        String orderId,
        String customerId,
        long totalAmount,
        String currency) {
}
```

`publishedAt` in this contract is when the application began its first publish attempt; `occurredAt` comes from the domain event. Both are saved with the outbox row and remain unchanged across retries. If you need to measure each attempt, log `publishAttemptAt` in operational logs/metrics instead of overwriting the original event timestamps.

## 13. Java Producer: Sending Key, Value, and Headers

Example using Jackson to serialize an envelope to JSON and pass transport metadata in Kafka headers:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.Headers;

import java.nio.charset.StandardCharsets;

public void publishOrderCreated(
        KafkaProducer<String, byte[]> producer,
        ObjectMapper objectMapper,
        EventEnvelope<OrderCreated> event,
        String traceparent,
        String orderId) throws Exception {

    byte[] value = objectMapper.writeValueAsBytes(event);
    ProducerRecord<String, byte[]> record = new ProducerRecord<>(
            "orders.events", orderId, value);

    Headers headers = record.headers();
    headers.add("event-id", event.eventId().toString().getBytes(StandardCharsets.UTF_8));
    headers.add("event-type", event.eventType().getBytes(StandardCharsets.UTF_8));
    headers.add("event-version", event.eventVersion().getBytes(StandardCharsets.UTF_8));
    headers.add("content-type", "application/json".getBytes(StandardCharsets.UTF_8));
    if (event.tenantId() != null) {
        headers.add("tenant-id",
                event.tenantId().getBytes(StandardCharsets.UTF_8));
    }
    if (event.correlationId() != null) {
        headers.add("correlation-id",
                event.correlationId().getBytes(StandardCharsets.UTF_8));
    }
    if (traceparent != null) {
        headers.add("traceparent", traceparent.getBytes(StandardCharsets.UTF_8));
    }

    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            // Log eventId/topic/key; never generate a new eventId when retrying the same event.
            logPublishFailure(event.eventId(), orderId, exception);
        } else {
            logPublished(event.eventId(), metadata.topic(),
                    metadata.partition(), metadata.offset());
        }
    });
}
```

This example illustrates the structure; add proper imports and serializer/producer configuration. `EventEnvelope` must be constructed at the domain event origin boundary, with `eventId`, `occurredAt`, and `publishedAt` persisted alongside the outbox record. The publish method receives the pre-built envelope so retries never mint new IDs or alter original timestamps.

The Kafka key in this example is `orderId` to keep events for the same order on one partition. Headers repeat `event-id`, `event-type`, and `event-version` to aid routing/observability; consumers should verify they match the envelope. If the contract designates the payload as authoritative, never let headers overwrite payload values on mismatch.

## 14. Java Consumer: Reading and Validating the Contract

Consumers should validate metadata before performing side effects:

```java
public void handle(ConsumerRecord<String, byte[]> record) throws Exception {
    String headerEventId = headerUtf8(record, "event-id");
    String headerEventType = headerUtf8(record, "event-type");
    String headerVersion = headerUtf8(record, "event-version");

    EventEnvelope<OrderCreated> event = objectMapper.readValue(
            record.value(), orderCreatedEnvelopeType);

    if (!event.eventId().toString().equals(headerEventId)) {
        throw new InvalidEventContractException("event-id header mismatch");
    }
    if (!event.eventType().equals(headerEventType)) {
        throw new InvalidEventContractException("event-type header mismatch");
    }
    if (!event.eventVersion().equals(headerVersion)) {
        throw new InvalidEventContractException("event-version header mismatch");
    }

    validateRequiredFields(event);
    if (processedEventRepository.exists(event.eventId())) {
        return; // Duplicate event: do not repeat side effects.
    }

    applyProjectionAndStoreEventIdAtomically(event);
}
```

This is pseudocode: `orderCreatedEnvelopeType`, `headerUtf8`, repository, and transaction logic depend on implementation. Checking duplicates via `exists()` before inserting can race when multiple consumers process concurrently; use a unique constraint/inbox insert inside the same transaction as the projection update.

If headers are absent, consumers need an explicit policy: reject/DLT, legacy compatibility, or read metadata from the payload if permitted by the contract. Never default to empty strings or guess event types from topic names.

## 15. Spring Kafka: Publishing Events via KafkaTemplate

`KafkaTemplate` supports sending a `ProducerRecord` to control keys and headers:

```java
ProducerRecord<String, EventEnvelope<OrderCreated>> record =
        new ProducerRecord<>("orders.events", orderId, event);

record.headers().add("event-id",
        event.eventId().toString().getBytes(StandardCharsets.UTF_8));
record.headers().add("event-type",
        event.eventType().getBytes(StandardCharsets.UTF_8));
record.headers().add("event-version",
        event.eventVersion().getBytes(StandardCharsets.UTF_8));
record.headers().add("correlation-id",
        correlationId.getBytes(StandardCharsets.UTF_8));

kafkaTemplate.send(record).whenComplete((result, exception) -> {
    if (exception != null) {
        log.error("Publish event {} failed", event.eventId(), exception);
    } else {
        RecordMetadata metadata = result.getRecordMetadata();
        log.info("Published event {} to {}-{}@{}",
                event.eventId(), metadata.topic(),
                metadata.partition(), metadata.offset());
    }
});
```

`KafkaTemplate`'s serializer must match the value type and contract. If using Avro/Protobuf with Schema Registry, configure the corresponding serializer and check the subject naming strategy. Never serialize objects as JSON while declaring an Avro content type.

For tracing, prefer Spring Kafka/OpenTelemetry instrumentation to inject/extract W3C context. If propagating headers manually, verify context propagation on both producer and consumer and avoid breaking traces by copying `traceparent` verbatim without creating proper child spans.

## 16. Organizing Schemas and Topics

Schema subject naming depends on the registry and chosen subject strategy. Common strategies:

- Topic-value subject: suits when a topic has one primary value contract.
- Record-name subject: suits when schemas belong to a record type reused across topics.
- Topic-record subject: combines topic and record name to isolate compatibility.

Do not pick a naming strategy purely for producer convenience. Consider whether multiple event types share a topic or each event type gets its own topic, who owns schemas, and how consumers deserialize them.

A topic contract should document:

| Property | Example |
|---|---|
| Topic | `orders.events` |
| Owner | Order Platform team |
| Event types | `OrderCreated`, `OrderPaid`, `OrderCancelled` |
| Key | `orderId` |
| Value format | Avro or JSON Schema |
| Schema subject | Per selected naming strategy |
| Compatibility | Backward transitive or agreed policy |
| Partition count | Based on throughput and ordering requirements |
| Retention | Based on required replay/audit duration |
| Headers | `event-id`, `event-type`, `event-version`, `traceparent` |
| Security | Producer/consumer ACLs, data classification |
| Error flow | Retry/DLT and responsible owner |

## 17. Governance Rules and Ownership

Data contracts need clear owners. The team owning domain events is responsible for defining semantics, schemas, versioning, and communicating changes. Consumer teams are responsible for upgrading decoders, handling unknown fields/enums, and testing compatibility.

A contract change workflow can include:

1. Open a change proposal describing the rationale and semantics of the change.
2. Identify impacted producers, consumers, topics, schema subjects, and retention.
3. Run automated compatibility checks on Schema Registry or CI.
4. Run contract tests with old/new payloads and supported consumer versions.
5. Deploy consumers capable of reading both old and new formats.
6. Deploy producers emitting the new schema.
7. Monitor deserialization errors, DLT, and consumer lag.
8. Remove old fields only after all consumers have migrated and retention/replay windows are considered.

Do not use Schema Registry as a business approval mechanism. Passing a compatibility check does not prove the event keeps the same meaning or avoids altering downstream behavior.

## 18. Metadata Security and Sensitive Data

Metadata is logged in more places than payloads because it supports tracing and routing. Never put passwords, access tokens, session cookies, payment card numbers, or unnecessary PII in headers.

Principles:

- Pass `tenantId` or customer references only when consumers need them and have authorization.
- Avoid using email addresses or phone numbers as Kafka keys or event IDs unless explicitly required and controlled.
- Avoid logging full payloads or sensitive headers in error logs.
- Enforce ACLs on topics and Schema Registry; only producer owners may register schemas under authorized subjects.
- Define data classification, retention, and deletion/anonymization workflows if personal data appears in events.
- Never trust `tenantId` from headers alone as proof of authorization; verify emitter authenticity and access permissions independently.

## 19. Contract Testing

Contract tests catch producer and consumer mismatches prior to deployment.

Test categories:

| Test | What to Verify |
|---|---|
| Schema validation | Payload conforms to schema and required fields |
| Compatibility test | New schema is compatible with supported versions |
| Serialization round-trip | Serializing then deserializing preserves meaningful data |
| Header consistency | Header event ID/type/version match the envelope |
| Unknown field test | Old consumers handle payloads with new fields per policy |
| Unknown enum/type test | Consumers do not crash or silently skip when encountering new values |
| Idempotency test | Sending the same event ID twice creates only one side effect |
| Replay test | Replaying preserves event ID, source metadata, and does not repeat actions |
| Partition key test | Same aggregate ID routes per the defined strategy |
| Trace propagation test | Trace context is injected/extracted and linked properly |

### 19.1. Header and Event Identity Test Example

```java
@Test
void publishesOrderCreatedWithStableIdentityAndAggregateKey() {
    EventEnvelope<OrderCreated> event = fixture.orderCreated();
    ProducerRecord<String, EventEnvelope<OrderCreated>> record =
            publisher.toRecord(event);

    assertThat(record.key()).isEqualTo(event.data().orderId());
    assertThat(headerUtf8(record, "event-id"))
            .isEqualTo(event.eventId().toString());
    assertThat(headerUtf8(record, "event-type"))
            .isEqualTo(event.eventType());
    assertThat(headerUtf8(record, "event-version"))
            .isEqualTo(event.eventVersion());
}
```

This test checks the contract at the record level prior to sending to the broker. Complement it with integration tests using real serializers, Schema Registry, and consumers to verify wire formats and compatibility.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using aggregate ID as event ID | Distinct events for the same aggregate get wrongly deduplicated | Give each event its own ID; use aggregate ID as key/subject |
| Minting a new event ID on each retry | Consumers cannot recognize the same event being republished | Save ID in outbox and keep it unchanged across retries |
| Using Kafka offset as event ID | ID changes when copied/replayed to another topic | Use an independent event ID; store source coordinates separately |
| Conflating event version with Schema Registry version | Consumers pick wrong logic or struggle with compatibility | Manage domain version and schema version independently |
| Changing field meaning while keeping schema | Payload parses yet business logic fails | Create a new field/version and review semantics |
| Using event ID as Kafka key | Events of the same aggregate scatter across partitions | Use aggregate ID as key when ordering is required |
| Putting metadata only in headers | Connectors/archives may strip metadata | Put essential info in the envelope or guarantee end-to-end header contracts |
| Headers and payload conflict | Consumers do not know which value to trust | Designate an authoritative source and validate consistency |
| Generic `timestamp` field | Cannot distinguish occurrence time from publish time | Use explicit `occurredAt`, `publishedAt`, `ingestedAt` |
| Trusting Schema Registry to check semantics | Dangerous business changes can still pass | Combine domain reviews and contract tests |
| Putting PII in traces/headers | Sensitive data leaks into logs and tooling | Pass minimal metadata, classify, and restrict access |

## 21. Production Data Contract Checklist

- [ ] Every event has a stable, unique `eventId` within its defined scope.
- [ ] `eventType` has a clear namespace and semantics.
- [ ] `eventVersion` is separated from Schema Registry version and application version.
- [ ] Kafka keys reflect aggregate/routing requirements, not confused with event IDs.
- [ ] `source`, `subject`, `occurredAt`, and tenant metadata are clearly defined.
- [ ] Correlation ID, causation ID, and trace context have distinct purposes.
- [ ] Header names, encoding, duplicate-header policy, and authoritative source are documented.
- [ ] Value format, schema subject, and compatibility policy are selected.
- [ ] Rules for adding/removing/renaming fields, enums, and changing types are agreed upon.
- [ ] Consumers handle unknown fields/types/versions and route invalid payloads to DLT.
- [ ] Event IDs are preserved across retries, outbox republishes, and replays.
- [ ] Idempotency/deduplication protects side effects.
- [ ] Contracts have owners, review workflows, and CI contract tests.
- [ ] Metadata contains no unnecessary secrets/PII.
- [ ] Retention, replay windows, ACLs, and observability align with data classification.

## 22. Self-Check Questions

1. How does a data contract differ from a JSON schema?
2. Why does `eventId` differ from `orderId` and Kafka offset?
3. When replaying the same event, which fields must remain unchanged and which can be added for the replay run?
4. Why does an event version differ from a Schema Registry version?
5. When should an aggregate ID be used as the Kafka key?
6. Why shouldn't Kafka headers be the sole place storing core metadata?
7. How does `occurredAt` differ from `publishedAt` and Kafka record timestamps?
8. How do correlation ID, causation ID, and `traceparent` differ?
9. How does `BACKWARD` differ from `BACKWARD_TRANSITIVE`?
10. Why doesn't a passing schema compatibility check prove semantic compatibility?
11. What steps are needed for a safe field rename workflow?
12. Why must producers persist the event ID alongside the outbox record?
13. How do you verify consistency between header and payload metadata?
14. Why shouldn't tokens or PII be placed in Kafka headers?

## References

- [Apache Kafka — ProducerRecord and Record Headers](https://kafka.apache.org/documentation/#producerapi): record key, value, timestamp, and headers.
- [Confluent Schema Registry — Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html): compatibility modes and schema version management.
- [Confluent Schema Registry — Serdes and Subject Naming Strategies](https://docs.confluent.io/platform/current/schema-registry/fundamentals/serdes-develop/index.html): serializers/deserializers, schema IDs, and subject naming.
- [CloudEvents Specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md): event context attributes and structured/binary modes.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` standards.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context across services.

> A good data contract lets services understand events accurately without needing to inspect the producer's internal code. Stable identity, clear semantics, disciplined versioning, and consistently propagated metadata form the foundation for scalable, replayable, and safely operated Kafka pipelines.
