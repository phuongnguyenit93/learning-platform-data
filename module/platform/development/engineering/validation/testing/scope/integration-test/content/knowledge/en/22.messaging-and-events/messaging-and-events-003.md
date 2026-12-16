# Message Serialization, Schema, Headers, and Correlation ID

> **Chapter:** Messaging and Events  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests to verify real interactions across API, service, database, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, Kafka Testcontainers, fixtures, transactions, and data isolation to build stable integration test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **domain event**, **Kafka record**, **serialization**, **deserialization**, **schema**, and **message headers**; understand that each layer has its own test contract.
2. Design events with **event ID, aggregate ID, request ID, and correlation ID**, and explain the distinct role of each identifier.
3. Verify keys, payload bytes, `content-type`, `event-type`, `schema-version`, `X-Correlation-Id`, and `traceparent` on **real records traversing a Kafka broker**.
4. Identify risks when evolving JSON, Avro, or Protobuf structures: required fields, types, enums, defaults, writer/reader schemas, and compatibility across different producer/consumer versions.
5. Write integration tests with JUnit, Spring Boot, Spring Kafka, and Kafka Testcontainers using real serializers, independent consumers, bounded polling, and per-test keys.
6. Distinguish testing **valid message schema** from **correct business semantics**: monetary amounts, aggregate IDs, event types, ordering, and database state.
7. Test correlation/trace context propagation and detect messages carrying wrong metadata, missing headers, leaked secrets, or misattributed requests.
8. Combine a PostgreSQL transactional outbox, at-least-once delivery, and an idempotent consumer without making false claims about exactly-once or cross-system commits.
9. Classify deserialization errors, poison messages, schema mismatches, DLQ/DLT handling, and reproducible CI organization.

## 1. Why Can a "Successfully Sent" Message Still Be Wrong?

Suppose `Order API` creates an order over HTTP. After the service writes to PostgreSQL, it writes `OrderCreated` to a transactional outbox. A relay publishes the event to Kafka for `Invoice Service` and `Reporting Service` to process.

```text
POST /orders
    -> OrderController
    -> OrderService
         -> PostgreSQL: orders + outbox_events
    -> OutboxRelay
         -> Kafka topic: orders.events
    -> InvoiceConsumer / ReportingConsumer
         -> read model / ledger
```

The producer can log "Kafka send success" and still harbor bugs:

- The payload sent is **Java object serialization** instead of the JSON/Avro/Protobuf expected by the consumer.
- The JSON is valid, yet `amountMinor` is `1500` instead of `3000` for two items priced at `1500` per unit.
- The producer sends the right payload, but the Kafka **key** uses `customerId` instead of `orderId`, breaking per-order partitioning and ordering.
- Header `event-type` has value `OrderCancelled` even though the payload is `OrderCreated`.
- `X-Correlation-Id` is regenerated at the relay, severing log linkage back to the HTTP request.
- `traceparent` is mis-copied across hops, or the payload contains an access token that should never propagate.
- A new consumer can read V2 events, but fails on V1 events still stored in the topic.
- A consumer processes the same event twice and creates two invoices due to retries/rebalances.

**A test that merely calls `kafkaTemplate.send(...)` and gets a completed future is insufficient.** It can prove the broker acknowledged the record per ack policy, but it does not prove the consumer can decode it, the content is business-correct, metadata propagates, or downstream commits succeed.

## 2. Four Layers of a Message Contract

| Layer | What to Test | Example Failure |
| --- | --- | --- |
| **Transport/record** | Topic, partitioning key, timestamp, headers, broker acknowledgement, offset | Wrong key sends events for the same order to different partitions |
| **Serialization/schema** | Bytes, encoding, serializer/deserializer, schema ID/version, required/type/enum | Consumer expects Avro while producer emits JSON text |
| **Semantic/domain** | Event ID, order ID, money, status, cross-field invariants, DB data | `amountMinor` is still an integer, but miscalculated |
| **Delivery/consumer effect** | Retries, duplicates, ordering, offset commit, idempotency, projection, DLT | Consumer double-processes due to at-least-once delivery |

Choose the **observation scope** deliberately. A wire-level test can verify the Kafka key, headers, and JSON bytes; however, only running the business consumer and observing the post-commit database/read model proves downstream effects.

### 2.1. Distinguishing Event, Message, and Record

- **Domain event**: a business occurrence or published state change, e.g., "an order was created".
- **Message payload**: the representation of the event, such as JSON, Avro, Protobuf, or another format.
- **Kafka record**: the tuple of `topic`, `key`, `value`, `headers`, and broker-managed partition/offset/timestamp.
- **Consumer handler**: code that receives the record, deserializes, validates, and updates business state.

Never treat a Java class name like `OrderCreatedEvent` as a stable wire contract. Classes can change packages/names during refactoring, whereas a message contract must support consumers across multiple languages and versions.

## 3. Designing a Verifiable `OrderCreated` Contract

Assume each order has a single line item for illustration. SKU `BOOK-1` has an authoritative price of `1500` minor units, and the customer orders `quantity=2`, so the right total is `3000`.

### 3.1. Kafka Key, Payload, and Headers

| Location | Field | Example | Role |
| --- | --- | --- | --- |
| Kafka topic | `orders.events` | — | Communication channel under version/ownership management |
| Kafka **key** | `orderId` | UUID | Groups events for the same order into the same partition within a topic when partitioning is stable |
| Payload | `eventId` | UUID | Identifies one event emission, supporting idempotency |
| Payload | `orderId` | UUID | Aggregate identifier; must match record key |
| Payload | `requestId` | UUID | Business idempotency key of the order-creation command |
| Payload | `sku` | `BOOK-1` | Related product |
| Payload | `quantity` | `2` | Confirmed quantity |
| Payload | `amountMinor` | `3000` | Total amount in minor units per pricing policy |
| Payload | `currency` | `USD` | Currency, never inferred from region |
| Payload | `schemaVersion` | `1` | Representation version, if required by contract |
| Payload | `occurredAt` | ISO-8601 UTC | Timestamp when the business event was created |
| Header | `event-type` | `OrderCreated` | Routing/diagnostics by event type |
| Header | `schema-version` | `1` | Version metadata if specified by protocol |
| Header | `content-type` | `application/json` | Content encoding/representation hint |
| Header | `X-Correlation-Id` | `it-flow-123` | Links HTTP command, logs, outbox, and consumer |
| Optional header | `traceparent` | W3C Trace Context | Distributed trace context managed by instrumentation |

**This is an illustrative contract**, not a mandatory Kafka format. An organization may use a schema registry ID instead of `schema-version`, CloudEvents headers, standardized trace context, or place correlation ID inside the payload. What matters is **locking down the contract and testing consistently**.

### 3.2. Illustrative JSON Payload

```json
{
  "eventId": "045a219a-aef2-4b3b-895c-5f44fe98de81",
  "orderId": "15ae96af-b41d-48a7-b4cb-06949c841f3a",
  "requestId": "d1f0b344-4cac-4d8f-b849-38779a080062",
  "sku": "BOOK-1",
  "quantity": 2,
  "amountMinor": 3000,
  "currency": "USD",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T08:30:00Z"
}
```

A corresponding Kafka record conceptually looks like:

```text
topic = orders.events
key   = 15ae96af-b41d-48a7-b4cb-06949c841f3a
value = UTF-8 bytes of the JSON payload

headers:
  event-type       = UTF-8("OrderCreated")
  schema-version   = UTF-8("1")
  content-type     = UTF-8("application/json")
  X-Correlation-Id = UTF-8("it-order-412")
```

Kafka record headers carry **bytes**, not automatically Java `String`s. Producer and consumer must agree on encoding. In mixed Java, Go, Node.js, and Python environments, UTF-8 for text values is a common choice, but still must be documented.

### 3.3. Headers Overlapping Payload Must Be Consistent

If the payload carries `schemaVersion=1` while the header carries `schema-version=2`, the consumer may:

- Select the wrong schema/decoder.
- Route to a different handler.
- Emit wrong telemetry or DLT reasons.

Tests should assert that **both sources match** when both are published. If a system picks a single source of truth (such as a schema registry schema ID), avoid duplicating version unnecessarily; the more copies of the same metadata, the greater the risk of drift.

### 3.4. Correlation ID Differs from Event ID

`X-Correlation-Id` can be shared across multiple events in the **same workflow**, whereas `eventId` must identify **one specific event**. Never generate a new `eventId` when **retrying publish of the same logical event** if consumers rely on event ID to deduplicate. Similarly, when retrying an HTTP command with the same `requestId`, idempotency must be preserved per contract.

## 4. Distinguishing Identifier Types Used in Messaging

| Identifier | Represents | When to Keep Unchanged | Pitfalls |
| --- | --- | --- | --- |
| `eventId` | One logical event | When relay retries the same event | Generating a new ID on retry breaks consumer deduplication |
| `orderId` / aggregate ID | Business entity/aggregate | Across all events for the same order | Using a different Kafka key loses per-aggregate locality/ordering |
| `requestId` / idempotency key | One business command from caller | When caller retries the same intent | Retrying with a new key causes duplicate orders |
| `correlationId` | A processing flow or related journey | Across hops in the same flow per policy | Relay generating a new one breaks tracing |
| `causationId` | Event/command that directly caused this event | May be the parent event's ID | Confusing with workflow-wide correlation ID |
| `traceId` | Distributed trace | Spans belonging to the same trace | Using it as a business idempotency key is wrong |
| `spanId` | A single span | Usually changes across hops | Asserting outbound span ID equals inbound causes false failures |
| Kafka offset | Position in a topic partition | Durable per specific log/retention | Offset is not a business event ID |

A system may combine or rename some IDs, but must document their relationships clearly. For example, a saga shares a `correlationId`, has many distinct `eventId`s, and links `causationId`s in a tree.

### 4.1. Multi-Hop Illustration

```mermaid
sequenceDiagram
    participant H as HTTP / Order API
    participant DB as PostgreSQL / Outbox
    participant R as Relay
    participant K as Kafka
    participant I as Invoice Consumer
    H->>DB: POST /orders, requestId=R, correlationId=C
    Note over DB: Order ID=O, event ID=E
    DB->>R: Outbox E, order O, correlation C
    R->>K: key=O, eventId=E, correlation=C
    K-->>I: eventId=E, correlation=C
    I->>I: Deduplicate E, update read model
    Note over R,K: Retry publishing same E if ack uncertain
```

If the relay does not receive an acknowledgement due to a network timeout, the record may already have been accepted by the broker. Retrying with the **same `eventId`** lets the consumer distinguish redelivery from a new logical event. Kafka producer idempotence can prevent some duplicates during producer retries within one session, but **does not replace** business event IDs and consumer idempotency across relay restarts/replays.

## 5. Serialization: From Java Object to Bytes on the Broker

### 5.1. Flow Sequence

```text
Java OrderCreatedEvent
    -> Kafka value Serializer
    -> byte[]
    -> Kafka broker/topic
    -> byte[]
    -> Kafka value Deserializer
    -> Consumer object
    -> business handler
```

Bugs can occur at **any step**. A Mockito test verifying `kafkaTemplate.send(event)` only sees the Java object before serialization; it does not prove the real codec is configured properly.

### 5.2. Common Choices

| Format | Pros | Risks Requiring Tests |
| --- | --- | --- |
| UTF-8 JSON | Readable and easy to debug, broad runtime support | Field/type drift, numeric precision, unknown fields, strictness, date/time |
| Avro | Writer/reader schema resolution, suited for registry | Defaults, unions, field renames, subject strategy, registry availability |
| Protobuf | Compact binary, stable field numbers | Number reuse, unknown enums, presence, differing JSON/Proto mappings |
| Java native serialization | Easy for Java objects in narrow scopes | Class/version coupling, security risks, **unsuitable as a default cross-service contract** |
| Plain String / bytes | Minimal abstraction | Application must manage schema, charset, error handling itself |

There is no "JSON is always best" or "Avro is always right". Choose the codec based on consumer count, versioning needs, tooling, payload size, compatibility policy, and operability.

### 5.3. Spring Kafka `JsonSerializer` and Type Headers

Spring Kafka provides `JsonSerializer` and `JsonDeserializer`. Default configurations may add an internal header like `__TypeId__` describing the **Java class name** of the payload. This is convenient when services share type mappings, yet **you should not expose Java package names by default as a cross-language schema**.

For instance, if a producer refactors `com.example.order.OrderCreatedEvent` to a different package, a consumer relying on the old type header can fail even when JSON fields did not change.

Strategies:

- Pin type mapping aliases by policy between producer and consumer.
- Disable Java type-info headers at public boundaries and configure the consumer with an explicit **target event type**.
- Use Avro/Protobuf with an appropriate schema registry/IDL in multi-runtime environments.
- Test **real bytes, real headers, and real consumer decoders**, not just `ObjectMapper.writeValueAsString`.

### 5.4. Key Serializer Differs from Value Serializer

Producers typically need:

```text
key.serializer   = StringSerializer
value.serializer = JsonSerializer<OrderCreatedEvent>
```

If a consumer uses `StringDeserializer` for values, it can read JSON text without having **decoded it into an event DTO**. If the producer switches values to Avro binary while the consumer still expects JSON, the Kafka broker accepts the record, yet consumer deserialization fails.

To test the wire contract reliably, have a test consumer read **raw bytes** with `ByteArrayDeserializer` and then run the defined parser/schema validator. This separates **producer serialization** bugs from **consumer deserialization** bugs.

## 6. Schema: Valid Structure Is Not Enough for Correct Semantics

### 6.1. Illustrative JSON Schema for `OrderCreated`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedV1",
  "type": "object",
  "required": [
    "eventId", "orderId", "requestId", "sku",
    "quantity", "amountMinor", "currency",
    "schemaVersion", "occurredAt"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "format": "uuid"
    },
    "orderId": {
      "type": "string",
      "format": "uuid"
    },
    "requestId": {
      "type": "string",
      "format": "uuid"
    },
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "amountMinor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["USD"]
    },
    "schemaVersion": {
      "type": "integer",
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

The schema rejects missing fields, wrong types, negative quantities, or wrong `schemaVersion`. **Depending on the validator**, `format` may be an annotation only unless format validation is enabled. When UUID/date-time enforcement is needed, choose an appropriate validator/configuration or parse with dedicated APIs in tests.

The JSON Schema above **does not** know the authoritative price of `1500` per item, or whether the PostgreSQL order row committed. `amountMinor=1500` is still a non-negative integer, even though the right value is `2 × 1500 = 3000`.

### 6.2. Semantic Invariants Accompanying the Schema

| Invariant | How to Observe |
| --- | --- |
| `record.key == event.orderId` | Read real Kafka record; compare key with payload |
| `amountMinor == quantity × unitPriceMinor` | Oracle from authoritative fixture/catalog |
| `event.orderId` exists in DB after commit | Query PostgreSQL by `orderId` |
| `event.requestId` matches command idempotency key | HTTP request ↔ outbox ↔ Kafka |
| `header.schema-version == payload.schemaVersion` | Header + body |
| `header.event-type == "OrderCreated"` | Header + event contract |
| `correlationId` preserved through relay | HTTP/log/outbox header metadata |
| Event only emitted after order commit per policy | Outbox commit + relay/consumer test |
| Duplicate event does not duplicate invoice | Consumer idempotency + read model |
| Events for same order processed in required order | Kafka key, partition/order, and consumer state |

**Do not compare the event solely against the DB row if both copied the same wrong value.** Tests need an independent oracle from business fixtures, e.g., `unitPriceMinor=1500` and `quantity=2`.

### 6.3. Schema Evolution Is More Than Incrementing Version

When producer V2 adds an optional `promotionCode`, consumer V1 needs an unknown-fields policy. If the producer changes `amountMinor` from minor units to major units while keeping it a JSON integer, the schema validator may keep passing while the ledger consumer computes wrong totals.

Each change therefore requires:

1. Structural compatibility: fields/types/defaults/enums/reader-writer.
2. Semantic compatibility: units, meaning, idempotency, ordering.
3. Operational compatibility: schema registry, topic routing, rolling deployment, and older records still in the topic.
4. Consumer effect compatibility: read model, ledger, projection after deserialization.

## 7. Avro and Protobuf: Different Reader/Writer Versions

### 7.1. Avro Writer/Reader Schema Resolution

Schema V1:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
```

V2 adds an optional field with a default:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "promotionCode", "type": ["null", "string"],
     "default": null}
  ]
}
```

With proper schema resolution:

- **Reader V2 reads writer V1**: can supply default `null` for the absent `promotionCode`.
- **Reader V1 reads writer V2**: can ignore writer fields not requested by the reader, per Avro resolution rules.
- This **does not** guarantee consumer V1 interprets an `amountMinor` whose unit meaning changed.

If using a schema registry, compatibility tests must use **real serializers/deserializers** and the right registry schema ID/subject strategy; do not assume a JSON `schemaVersion` field is equivalent to schema registry validation.

### 7.2. Protobuf Field Numbers

```proto
syntax = "proto3";

package events;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;

  optional string promotion_code = 4;
}
```

To evolve safely:

- Never reuse a **field number** previously used for another meaning.
- When removing a published field, mark its number (and name if needed) as `reserved` historically.
- Verify presence/default and unknown enum behavior of **generated code** across supported versions.
- Be careful when messages pass through JSON gateways or DTO conversions, as unknown fields may not be preserved.
- Do not conclude compatibility solely because a binary parser does not throw; semantics/ordering still need tests.

### 7.3. Kafka Schema Registry Compatibility Modes

Registries may support `BACKWARD`, `FORWARD`, `FULL`, and `*_TRANSITIVE` variants depending on schema type and version. **Which mode is checked across which version scope must be specified explicitly.**

Tests should include "writer V1 / reader V2" and "writer V2 / reader V1" fixtures when rollouts allow bidirectional traffic. If Kafka retains V1 events for months, consumer V2 must still be able to **replay V1**, not only read new events on deploy day.

## 8. Headers: Useful Metadata, Never Unconditionally Trusted

### 8.1. Kafka Headers Are Multiple Key → `byte[]` Pairs

A Kafka record can hold **multiple headers with the same name**. APIs like `headers().lastHeader(name)` return the last header with that name, while `headers().headers(name)` returns all values.

This raises contract questions:

- Is only **one** `event-type` allowed, or are multiple accepted?
- If `X-Correlation-Id` is duplicated, take first/last or reject?
- Does `content-type` come from the producer or a proxy?
- Is schema ID/version determined by payload/registry or an external header?

Do not assume "having the right header name" is enough; verify **count, encoding, value, and duplicate-handling policy** for critical headers.

### 8.2. Do Not Trust Headers as Authorization Sources

Correlation ID, `event-type`, tenant ID, or `traceparent` can be forged by an untrusted producer. They **are not** access tokens and do not prove a user is authorized to create an order.

If a consumer handles multi-tenant messages:

- Authenticate/control producers via Kafka ACLs/SASL/mTLS or the corresponding trust mechanism.
- Verify domain tenant/aggregate/owner against authoritative data.
- Never use `X-Correlation-Id` or `traceparent` to grant permissions.
- Never forward raw JWTs, API keys, refresh tokens, or PII in Kafka headers for "convenient debugging".

### 8.3. W3C `traceparent` and Correlation ID

A W3C Trace Context header looks like:

```text
traceparent = 00-2c10db8f39bb4f07a198a4de156de21b-04857201d1c8a978-01
```

This header describes trace context and does not replace `eventId` or `requestId`. When a Kafka producer creates an outbound span, `trace-id` may remain the same while the span ID/parent ID changes per hop. Therefore, tests should not assert **byte-for-byte** equality between outbound `traceparent` and inbound `traceparent` when tracing instrumentation is enabled.

If using Micrometer Tracing/OpenTelemetry, prefer injecting/extracting trace context via a propagator instead of manually concatenating unvalidated request header strings. At the consumer, trace context should be restored according to instrumentation and trust policy. Tests can verify trace IDs and span relationships in a collector/test tracer when distributed tracing is in scope.

### 8.4. Correlation ID Should Flow Through the Outbox

If the application uses a transactional outbox, `correlation_id` should be saved alongside the event or outbox metadata inside the **order-creation transaction**. A relay replaying from the DB can still restore the correlation ID without needing access to the `ThreadLocal/MDC` of an already-finished HTTP request.

MDC is per-thread logging context and can be lost across schedulers, Kafka listeners, or executors. **Do not expect MDC to propagate automatically through the broker.** Propagation must be designed explicitly into message/headers or tracing infrastructure.

## 9. Spring Kafka: Example Contract and Serializer Configuration

### 9.1. Java Event DTO Used in Examples

```java
import java.util.UUID;

public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String requestId,
        String sku,
        int quantity,
        long amountMinor,
        String currency,
        int schemaVersion,
        String occurredAt
) {}
```

In production you may use `UUID`, `Instant`, and an explicit schema/IDL; the example uses strings so the JSON wire shape is easy to inspect. **Do not** make this standalone Java DTO the sole schema when consumers span multiple languages; a version-managed schema/contract file is needed.

### 9.2. Producer Explicitly Sending Key and Headers

```java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.springframework.kafka.core.KafkaTemplate;

public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreatedEvent> kafka;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreatedEvent> kafka) {
        this.kafka = kafka;
    }

    public void publish(
            OrderCreatedEvent event, String correlationId) {
        ProducerRecord<String, OrderCreatedEvent> record =
                new ProducerRecord<>(
                        "orders.events",
                        event.orderId(),
                        event);

        record.headers().add(
                "event-type",
                "OrderCreated".getBytes(StandardCharsets.UTF_8));
        record.headers().add(
                "schema-version",
                Integer.toString(event.schemaVersion())
                    .getBytes(StandardCharsets.UTF_8));
        record.headers().add(
                "content-type",
                "application/json".getBytes(StandardCharsets.UTF_8));
        record.headers().add(
                "X-Correlation-Id",
                correlationId.getBytes(StandardCharsets.UTF_8));

        kafka.send(record);
    }
}
```

**Note:** The method above does not await broker acknowledgement, handle send failures, or integrate with an outbox. It only illustrates **constructing a `ProducerRecord`**. In a production service, manage futures/error callbacks, retries, idempotency, and commit/ack policies. Simply calling `send(...)` and returning HTTP 201 does not allow concluding the record reached the broker.

### 9.3. Serializer Configuration Must Match the Contract

The producer uses `StringSerializer` for keys and `JsonSerializer` for values. To avoid leaking Java class metadata:

```java
JsonSerializer<OrderCreatedEvent> eventSerializer =
        new JsonSerializer<OrderCreatedEvent>().noTypeInfo();
```

This example uses the Spring Kafka API available in versions supporting `noTypeInfo()`. In other versions, configure `JsonSerializer.ADD_TYPE_INFO_HEADERS=false`. Do not turn off Java type headers while consumers still depend on them without migrating the contract first.

If the Kafka consumer wants to decode into `OrderCreatedEvent`, configure the target type/serializer explicitly rather than relying on an arbitrary Java class name injected by a new producer.

## 10. Integration Test: JUnit + Spring Boot + Kafka Testcontainers

The goal is verifying **real wire behavior**, without mocking `KafkaTemplate` or `ConsumerFactory`:

1. Spring creates a `KafkaTemplate` with `JsonSerializer`.
2. The test sends a `ProducerRecord` with published key and headers.
3. A real Kafka broker receives the record via Testcontainers.
4. An independent `KafkaConsumer<String, byte[]>` reads **raw payload bytes**.
5. The test checks that the bytes parse as JSON, along with fields/schema, business oracle, key, and headers.
6. No `Thread.sleep`; poll with a finite deadline and correlation ID.

### 10.1. Illustrative Dependencies

Spring Boot 3.x, Java 17+, and Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.kafka:spring-kafka")
    implementation("org.springframework.boot:spring-boot-starter-json")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.springframework.kafka:spring-kafka-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:kafka")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Testcontainers compatibility note:** Artifact/package names for the Kafka module changed across major versions. The test class below uses `org.testcontainers.containers.KafkaContainer` with a Confluent Kafka image compatible with the Testcontainers line supporting that class. In newer versions using `org.testcontainers.kafka.KafkaContainer`, adjust imports/dependencies to match the project's exact version; do not mix APIs from different major versions.

### 10.2. Full Wire-Contract Test Class Example

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.header.Headers;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.DefaultKafkaProducerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.serializer.JsonSerializer;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    classes = OrderKafkaWireIT.TestBootApp.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderKafkaWireIT {

    static final String TOPIC = "it.orders.events";

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer(
                    DockerImageName.parse(
                        "confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    // Minimal test application: avoids accidentally scanning
    // other services or connecting to databases outside wire-test scope.
    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(KafkaTestBeans.class)
    static class TestBootApp {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class KafkaTestBeans {

        @Bean
        NewTopic orderEventsTopic() {
            return TopicBuilder.name(TOPIC)
                    .partitions(1)
                    .replicas(1)
                    .build();
        }

        @Bean("orderEventsTemplate")
        KafkaTemplate<String, OrderCreatedEvent> orderEventsTemplate() {
            Map<String, Object> props = Map.of(
                ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers(),
                ProducerConfig.ACKS_CONFIG, "all");

            var factory =
                new DefaultKafkaProducerFactory<
                        String, OrderCreatedEvent>(
                    props,
                    new StringSerializer(),
                    new JsonSerializer<
                            OrderCreatedEvent>().noTypeInfo());

            return new KafkaTemplate<>(factory);
        }
    }

    @Autowired
    @Qualifier("orderEventsTemplate")
    KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate;

    @Autowired ObjectMapper mapper;

    // Read UTF-8 custom header. null makes missing-header assertions explicit.
    private static String header(
            Headers headers, String name) {
        Header found = headers.lastHeader(name);
        return found == null
                ? null
                : new String(found.value(), StandardCharsets.UTF_8);
    }

    @Test
    void serializesPayloadAndPreservesKeyAndHeaders()
            throws Exception {
        String orderId = UUID.randomUUID().toString();
        String eventId = UUID.randomUUID().toString();
        String requestId = UUID.randomUUID().toString();
        String correlationId = "it-flow-" + UUID.randomUUID();

        OrderCreatedEvent event = new OrderCreatedEvent(
            eventId,
            orderId,
            requestId,
            "BOOK-1",
            2,
            3000L,
            "USD",
            1,
            Instant.now().toString());

        // Separate group to avoid colliding with other tests' offsets/assignments.
        Properties consumerProps = new Properties();
        consumerProps.put(
                ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers());
        consumerProps.put(
                ConsumerConfig.GROUP_ID_CONFIG,
                "wire-" + UUID.randomUUID());
        consumerProps.put(
                ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
                "earliest");
        consumerProps.put(
                ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
                "false");
        consumerProps.put(
                ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        consumerProps.put(
                ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                ByteArrayDeserializer.class);

        try (KafkaConsumer<String, byte[]> consumer =
                     new KafkaConsumer<>(consumerProps)) {
            consumer.subscribe(List.of(TOPIC));

            ProducerRecord<String, OrderCreatedEvent> outbound =
                    new ProducerRecord<>(
                            TOPIC, orderId, event);

            outbound.headers().add(
                    "event-type",
                    "OrderCreated".getBytes(
                            StandardCharsets.UTF_8));
            outbound.headers().add(
                    "schema-version",
                    "1".getBytes(StandardCharsets.UTF_8));
            outbound.headers().add(
                    "content-type",
                    "application/json".getBytes(
                            StandardCharsets.UTF_8));
            outbound.headers().add(
                    "X-Correlation-Id",
                    correlationId.getBytes(
                            StandardCharsets.UTF_8));

            // Acknowledgement from broker under acks=all.
            kafkaTemplate.send(outbound)
                    .get(10, TimeUnit.SECONDS);

            ConsumerRecord<String, byte[]> observed = null;
            JsonNode observedBody = null;

            // Poll real broker with deadline, no Thread.sleep.
            long deadline =
                    System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(15);

            while (System.nanoTime() < deadline
                    && observed == null) {
                ConsumerRecords<String, byte[]> batch =
                        consumer.poll(Duration.ofMillis(250));

                for (ConsumerRecord<String, byte[]> record : batch) {
                    JsonNode candidate =
                            mapper.readTree(record.value());

                    // Correlate by business key from PAYLOAD,
                    // not by taking the first record seen in the topic.
                    if (requestId.equals(
                            candidate.path("requestId").asText())) {
                        observed = record;
                        observedBody = candidate;
                        break;
                    }
                }
            }

            assertThat(observed)
                    .as("event for requestId=" + requestId)
                    .isNotNull();
            assertThat(observedBody).isNotNull();

            // A. Kafka record metadata and key.
            assertThat(observed.topic()).isEqualTo(TOPIC);
            assertThat(observed.key()).isEqualTo(orderId);
            assertThat(observed.value()).isNotEmpty();

            // B. Custom headers: real bytes read back.
            assertThat(header(
                    observed.headers(), "event-type"))
                    .isEqualTo("OrderCreated");
            assertThat(header(
                    observed.headers(), "schema-version"))
                    .isEqualTo("1");
            assertThat(header(
                    observed.headers(), "content-type"))
                    .isEqualTo("application/json");
            assertThat(header(
                    observed.headers(), "X-Correlation-Id"))
                    .isEqualTo(correlationId);

            // Do not leak Java class name in __TypeId__.
            assertThat(observed.headers().lastHeader(
                    "__TypeId__")).isNull();

            // C. JSON type/schema assertions at the wire boundary.
            assertThat(observedBody.isObject()).isTrue();
            assertThat(observedBody.path("eventId").isTextual())
                    .isTrue();
            assertThat(observedBody.path("orderId").isTextual())
                    .isTrue();
            assertThat(observedBody.path("quantity")
                    .isIntegralNumber()).isTrue();
            assertThat(observedBody.path("amountMinor")
                    .isIntegralNumber()).isTrue();

            // D. Business semantics and correlation must be right.
            assertThat(observedBody.path("eventId").asText())
                    .isEqualTo(eventId);
            assertThat(observedBody.path("orderId").asText())
                    .isEqualTo(orderId);
            assertThat(observedBody.path("requestId").asText())
                    .isEqualTo(requestId);
            assertThat(observedBody.path("quantity").asInt())
                    .isEqualTo(2);
            assertThat(observedBody.path("amountMinor").asLong())
                    .isEqualTo(2 * 1500L);
            assertThat(observedBody.path("currency").asText())
                    .isEqualTo("USD");
            assertThat(observedBody.path("schemaVersion").asInt())
                    .isEqualTo(1);

            // E. DTO round-trip from the exact payload bytes.
            OrderCreatedEvent reloaded = mapper.treeToValue(
                    observedBody, OrderCreatedEvent.class);
            assertThat(reloaded.orderId()).isEqualTo(orderId);
            assertThat(reloaded.requestId()).isEqualTo(requestId);
        }
    }
}
```

### 10.3. Interpreting Results by Evidence Level

- **Real Kafka**: Real producer and consumer exchange records through the Testcontainers broker, without mocking `KafkaTemplate`.
- **Real serializer**: Producer uses `JsonSerializer`; consumer reads raw bytes delivered by Kafka rather than reusing an old Java object from memory.
- **Real key/headers**: Test verifies the Kafka key and custom headers from `ConsumerRecord`.
- **Schema-level**: Checks critical fields and JSON types. This is **partial** schema assertion and does not replace a full JSON Schema validator if the contract specifies additional enum/pattern/required/unknown-field rules.
- **Semantic-level**: Compares `amountMinor` against the independent oracle `2 × 1500`, `orderId` against the Kafka key, and `requestId` against the fixture.
- **DTO-level**: Parses back into `OrderCreatedEvent` to catch Jackson mapping mismatches.

**What is not yet proven:** Whether the real business consumer committed the read model, whether the Kafka message was published from an **outbox** in the right transaction, schema registry compatibility, or production Kafka cluster/TLS/ACLs. Those require dedicated tests.

### 10.4. Why Does the Consumer Group Start with `earliest`?

A consumer group with a fresh `group.id` has no committed offset yet. `auto.offset.reset=earliest` lets it read from the beginning of the partition when the group lacks an offset, even if the consumer receives partition assignments after the producer sends the record. In a suite sharing a topic, this can read older messages; therefore the test **filters by its own `requestId`** and enforces a deadline.

If a test must only read new events after a given point, use partition assignment/seek or an appropriate test consumer mechanism; never reuse a fixed group ID with stale committed offsets and conclude new messages were lost.

### 10.5. Why Not Assert Exactly One Record in Kafka?

Kafka may redeliver records during consumer rebalances/retries; outbox relays may also republish when acknowledgement is uncertain. A simple single-event wire test can assert the observed count within its scope, yet **"exactly one message exists forever"** is not a universal business guarantee.

When testing an at-least-once pipeline, assert **one logical event ID**, consumer idempotency, and **one final business effect**. If a contract requires no duplicate publishing in a specific situation, add a bounded-window count test under explicit conditions.

### 10.6. Adjustments per Spring/Kafka Version

- `NewTopic` is created by `KafkaAdmin` inside the app context; if the app disables auto-admin, manage topics explicitly before the test.
- `@DynamicPropertySource` points Spring to the Kafka container's bootstrap servers; never hardcode `localhost:9092` in CI.
- `JsonSerializer.noTypeInfo()` avoids internal Java class-name headers; if your Spring Kafka version uses another API, configure the producer equivalently and verify with a raw consumer.
- `KafkaContainer` imports differ across some Testcontainers versions; use a consistent dependency set.
- The test code above uses a **fixed topic inside a per-class container**. If a suite uses a shared broker, topics/groups must be namespaced per run/test to avoid cross-test data dependencies.
- `@DirtiesContext(AFTER_CLASS)` prevents Spring context caching from reusing a producer pointing to a container stopped after the class, at the cost of startup time.
- The `implementation("...")` lines illustrate a project using Gradle Kotlin DSL, not a requirement to run builds while authoring documentation.

## 11. Bringing the Real Consumer into the Test

Section 10 reads bytes to verify the producer wire contract. To prove the **real consumer application**:

1. Register `@KafkaListener` with the right topic, consumer group, and deserializer.
2. Emit V1 and V2 messages matching supported contracts.
3. Have the consumer validate the event, key/headers, and business invariants.
4. Have the consumer write the projection/read model to PostgreSQL in a transaction.
5. Have the test query the DB by `eventId` or `orderId` using **bounded polling**.
6. Replay the same `eventId` and verify no second business effect occurs.

### 11.1. Rightly Typed Deserializer

If the producer does not emit Java `__TypeId__` headers, the listener should configure the DTO/schema explicitly:

```java
Map<String, Object> consumerProps = Map.of(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    bootstrapServers,
    ConsumerConfig.GROUP_ID_CONFIG,
    "order-projection",
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class,
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    JsonDeserializer.class,
    JsonDeserializer.VALUE_DEFAULT_TYPE,
    "com.example.events.OrderCreatedEvent",
    JsonDeserializer.USE_TYPE_INFO_HEADERS,
    false
);
```

**This is a configuration sketch**: `bootstrapServers` is an environment value, and `com.example.events.OrderCreatedEvent` must be a **real class** in the application. Other Spring Kafka versions may require corresponding APIs/configs. Do not skip trusted packages or type validation; untrusted Kafka input remains an attack surface.

### 11.2. A Listener Should Verify Both Headers and Aggregate

```java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedListener {

    private final OrderProjectionService projection;

    OrderCreatedListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "order-projection")
    void onMessage(
            ConsumerRecord<String, OrderCreatedEvent> record) {
        OrderCreatedEvent event = record.value();

        Header typeHeader = record.headers()
                .lastHeader("event-type");
        Header correlationHeader = record.headers()
                .lastHeader("X-Correlation-Id");

        if (event == null
                || typeHeader == null
                || correlationHeader == null) {
            throw new IllegalArgumentException(
                    "Missing event or required header");
        }

        String eventType = new String(
            typeHeader.value(), StandardCharsets.UTF_8);
        String correlationId = new String(
            correlationHeader.value(), StandardCharsets.UTF_8);

        if (!"OrderCreated".equals(eventType)
                || !event.orderId().equals(record.key())
                || correlationId.isBlank()) {
            throw new IllegalArgumentException(
                    "Event metadata/payload mismatch");
        }

        projection.applyOnce(event, correlationId);
    }
}
```

**This is a skeleton** requiring `OrderProjectionService`, Kafka consumer deserializer, error handler/DLT, and an appropriate Spring context. When a message fails, do not catch the exception and silently treat it as processed; there must be a retry, DLT, or quarantine policy. If a message can trigger side effects, idempotency must live at the **business/DB processing layer**, not only in listener memory.

### 11.3. Checking Final State via Polling

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Integer processed = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM processed_events
            WHERE event_id = ?
            """, Integer.class, eventId);

        assertThat(processed).isEqualTo(1);

        Long amount = jdbc.queryForObject("""
            SELECT amount_minor
            FROM order_projection
            WHERE order_id = ?
            """, Long.class, orderId);
        assertThat(amount).isEqualTo(3000L);
    });
```

The snippet above is an **illustrative method body** for a Spring Boot test injecting `JdbcTemplate`, using Awaitility, with both projection tables created by migrations. Never conclude the consumer "definitely failed to process" merely because a query right after `send` returns 0—Kafka listeners are asynchronous.

### 11.4. DB Transaction and Kafka Offset Are Not the Same Transaction

When a listener processes a record:

```text
Kafka poll
    -> deserialize
    -> domain validation
    -> PostgreSQL transaction: projection + processed_events
    -> commit DB
    -> commit/ack Kafka offset per container policy
```

It can happen that the DB commits, yet the consumer crashes before committing the offset. On restart, Kafka redelivers the same event. If the DB enforces `UNIQUE(event_id)` and the handler is designed to be idempotent, the second delivery produces no duplicate effect.

Kafka "exactly-once processing" within Kafka transactions/Streams **does not automatically extend** into a distributed transaction guaranteeing exactly-once for PostgreSQL, email, payment providers, or external services.

## 12. Idempotent Consumer: `eventId` Is the Key, Not Offset

### 12.1. Minimal Schema

```sql
CREATE TABLE processed_events (
    event_id      UUID PRIMARY KEY,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_projection (
    order_id      UUID PRIMARY KEY,
    amount_minor  BIGINT NOT NULL,
    currency      CHAR(3) NOT NULL,
    last_event_id UUID NOT NULL
);
```

Depending on the model, you need version/ordering fields, tenant ID, last processed version, and domain-specific constraints. This example only illustrates deduplication.

### 12.2. Recording Processed Marker and Projection in One Transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderProjectionService {

    private final JdbcTemplate jdbc;

    OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(
            OrderCreatedEvent event, String correlationId) {
        UUID eventId = UUID.fromString(event.eventId());
        UUID orderId = UUID.fromString(event.orderId());

        int inserted = jdbc.update("""
            INSERT INTO processed_events(event_id)
            VALUES (?)
            ON CONFLICT (event_id) DO NOTHING
            """, eventId);

        if (inserted == 0) {
            return; // Same logical event already applied.
        }

        if (event.amountMinor() < 0
                || event.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order event");
        }

        jdbc.update("""
            INSERT INTO order_projection(
                order_id, amount_minor, currency, last_event_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                amount_minor = EXCLUDED.amount_minor,
                currency = EXCLUDED.currency,
                last_event_id = EXCLUDED.last_event_id
            """,
            orderId, event.amountMinor(),
            event.currency(), eventId);
    }
}
```

Because `processed_events` and the projection share **one PostgreSQL transaction**, an exception rolls back both writes. Crash retries can re-run much more safely than storing `eventId` in an in-process `HashSet`.

**Limitation:** This example only handles redelivery of the same event and does not fully solve **out-of-order updates**. If an `OrderUpdated` event with version 3 arrives before version 2, a simple upsert can overwrite newer state with older state. Aggregate versioning, expected sequence numbers, or an explicit conflict policy is needed to protect ordering.

### 12.3. Kafka Key Does Not Replace Idempotency

Kafka key `orderId` determines partitioning under the active partitioner, yet:

- Multiple distinct events can share the same key.
- A single event can be retried and receive multiple offsets.
- Offsets can change on republish.
- When partition count increases, the key → partition mapping can change depending on the partitioner, affecting cross-version ordering assumptions.

Therefore, use **`eventId`** as the deduplication key for the logical event and **`orderId`** as the aggregate correlation/ordering key; never use an offset as a permanent business identifier.

## 13. Transactional Outbox: Crossing the Database → Broker Boundary

### 13.1. The Dual-Write Problem

If `OrderService` directly executes:

```text
1. INSERT orders into PostgreSQL
2. kafkaTemplate.send(OrderCreated)
```

the two systems do not automatically share one transaction:

- DB commits, Kafka publish fails → order has no event.
- Kafka publish succeeds, DB rolls back → consumer sees an order that does not exist.
- Timeouts leave it unknown whether the publish reached the broker.

A transactional outbox mitigates this by writing **order + outbox row in a single DB transaction**, and having a relay publish outbox rows to Kafka asynchronously.

### 13.2. Suggested Outbox Schema

```sql
CREATE TABLE orders (
    id           UUID PRIMARY KEY,
    request_id   UUID NOT NULL UNIQUE,
    sku          VARCHAR(100) NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency     CHAR(3) NOT NULL
);

CREATE TABLE outbox_events (
    event_id       UUID PRIMARY KEY,
    aggregate_id   UUID NOT NULL REFERENCES orders(id),
    event_type     VARCHAR(100) NOT NULL,
    schema_version INTEGER NOT NULL,
    correlation_id VARCHAR(160) NOT NULL,
    payload        JSONB NOT NULL,
    published_at   TIMESTAMPTZ
);
```

Inside the order-creation transaction:

- Generate `orderId` and `eventId` **once**.
- Save `orders` and `outbox_events` in the same transaction.
- Payload, aggregate ID, correlation ID, and schema version are recorded together.
- After commit, the relay fetches unpublished rows and creates Kafka records.
- If the relay retries, keep **`eventId`/`correlationId`** from the original row.
- `published_at` or publish status reflects only relay policy; it does not prove the downstream consumer processed it.

### 13.3. Integration Test Path

```mermaid
flowchart LR
    HTTP["POST /orders<br/>requestId=R"] --> TX["OrderService<br/>DB transaction"]
    TX --> DB[("orders")]
    TX --> OB[("outbox_events<br/>E, R, C")]
    OB --> RELAY["Outbox relay"]
    RELAY --> K["Kafka record<br/>key=orderId"]
    K --> CON["Consumer"]
    CON --> PROJ[("projection + processed_events")]
    T["JUnit Test"] -. "assert after commit" .-> DB
    T -. "assert metadata" .-> K
    T -. "await deadline" .-> PROJ
```

Split assertions by boundary:

1. HTTP response has the right status, order ID/request ID.
2. After the response, PostgreSQL holds **order + outbox** with matching correlation/`eventId`.
3. Kafka record has matching `eventId`/`orderId`/`requestId` and right schema/version/headers.
4. Consumer reads the message and the projection converges properly; duplicates with the same `eventId` create no new effect.
5. When `OrderService` rolls back, no new order/outbox row exists for the business key. If the relay is asynchronous, tests must observe long enough per contract or stop the relay in a controlled way to prove the negative condition.

Never write "Order API HTTP 201 ⇒ Kafka consumer done" when the real architecture uses an asynchronous outbox.

## 14. Negative Tests: Malformed Format, Schema Mismatches, and Wrong Metadata

### 14.1. Error Matrix

| Case | Input/Record | Expected Outcome |
| --- | --- | --- |
| N01 | Value is not valid JSON | Deserializer/error handler classifies; projection not updated |
| N02 | JSON missing required `eventId` | Schema/domain validation fails; quarantine/DLT per policy |
| N03 | `amountMinor` changed from number to string | Contract test fails if integer type required |
| N04 | `schema-version` header differs from payload | Consumer rejects/logs error, never silently picks wrong decoder |
| N05 | Header `event-type=OrderCancelled` with `OrderCreated` payload | Not routed as `OrderCreated` |
| N06 | Kafka key does not match `orderId` | Consumer rejects or quarantines per contract |
| N07 | Missing `X-Correlation-Id` | Fails or creates tracking per fallback policy; do not falsely assume propagation |
| N08 | Two duplicate correlation headers with different values | Detects ambiguity per policy |
| N09 | Event has `amountMinor=1500` when right value is 3000 | Semantic assertion fails even though JSON Schema passes |
| N10 | V2 event adds a field | V1 consumer reads or fails per version contract |
| N11 | V2 consumer replays V1 event | Right reader/schema resolution, explicit missing/default semantics |
| N12 | Same `eventId` sent twice | Projection/idempotency effect applied only once |
| N13 | Version 3 event arrives before version 2 | Newer state is not overwritten by older state |
| N14 | Relay crashes after Kafka ack before marking published | Retries with same `eventId`; consumer stays safe |
| N15 | Token/secret injected into header/tracing baggage | Redaction/security test fails |
| N16 | DLT message loses safe tracing info | DLT policy test catches missing metadata |

### 14.2. Poison Messages and Infinite Retries

If a consumer fails to deserialize, a Kafka listener can retry the same record endlessly if the error handler only retries infinitely, blocking partition progress.

Policy must specify:

- **Classification**: transient (database unavailable, dependency timeout) vs permanent (invalid schema, missing required field).
- **Finite retry budget/backoff** for transient errors.
- **Dead-letter topic (DLT)** or quarantine after exceeding budget, with enough metadata for investigation.
- **No false success commits** for invalid messages.
- **No raw PII/secrets** in error headers/logs/DLT when prohibited by policy.
- **No lost business events** when moving to DLT: concrete replay path and ownership.

Spring Kafka provides `DefaultErrorHandler`, `DeadLetterPublishingRecoverer`, and `ErrorHandlingDeserializer` for many appropriate configurations, but APIs/behavior must be configured for the exact version and tested with a real broker. Never assume `@KafkaListener` automatically carries the desired retry/DLT policy.

### 14.3. Deserialization Failures Can Happen Before the Listener

If the value deserializer throws during `poll()`, the `@KafkaListener` method is never invoked. A `try/catch` solely inside the listener cannot catch that case.

Spring Kafka's `ErrorHandlingDeserializer` can attach deserialization exception info into the record/headers so the container error handler processes it per policy. Tests must send **real malformed bytes** through Kafka and observe the record entering DLT/quarantine, rather than only invoking the listener method directly with a Java object missing a field.

### 14.4. DLTs Have Contracts Too

When routing failed records to a DLT, define:

- Destination topic, key, value bytes, and replayability.
- Exception classification/error code (without leaking stack traces or secrets if policy forbids).
- Original topic/partition/offset preserved in appropriate metadata.
- Whether correlation ID/`eventId` remain traceable.
- Whether any DLT/quarantine consumer avoids triggering business side effects.

Never assume the DLT producer can use the same `JsonSerializer` on a record that **failed JSON parsing in the first place**; the DLT serializer must support the expected error representation (e.g., raw bytes).

## 15. Headers in Spring Kafka and Tracing: Common Confusions

### 15.1. Custom Headers Differ from Built-In Kafka Metadata

Topic, partition, offset, and record timestamp are **record metadata**, not automatically present as arbitrary `topic`/`offset` headers. Spring Kafka can map some metadata onto `KafkaHeaders` when using method arguments or Spring Messaging `Message<?>`, which is an **adapter layer**.

Never write tests checking `headers().lastHeader("offset")` and treat it as the broker offset if the contract never adds an `offset` header.

### 15.2. `KafkaHeaders.CORRELATION_ID` Is Not Always the Business Correlation ID

Spring Kafka has headers/mechanisms for request/reply correlation. Workflows using `ReplyingKafkaTemplate` use a correlation ID to match replies, which is not necessarily the ID assigned by an HTTP gateway.

Distinguish:

- **Request/reply correlation** for a simulated synchronous messaging interaction.
- **Business correlation** linking the entire order workflow.
- **Distributed trace context** observing spans.

If reusing the same header name, publish its semantics and test the respective components so one interceptor does not overwrite another layer's ID.

### 15.3. Duplicate Headers and Trust Boundaries

A producer can append two `X-Correlation-Id` headers. The Kafka API permits multiple values per key. If a consumer calls `lastHeader` on input from an untrusted producer, results can be controlled by append order.

For critical headers, choose a policy: **reject duplicates**, or specify precedence explicitly and check provenance. Write tests sending two different values to verify events are not misrouted or logged across tenants.

### 15.4. Avoid Putting Secrets into Traces

An HTTP request carries a Bearer JWT, whereas a Kafka event only needs a domain/audit-normalized actor ID and correlation ID. Never forward `Authorization`, cookies, refresh tokens, emails, or card numbers through Kafka `headers`, `baggage`, or `tracestate`.

Kafka supports retention/replay, multiple consumer groups, and observability tools; sensitive data embedded in events can outlive an HTTP request by far.

## 16. Ordering, Replay, and Versioning: Right Keys Still Need Domain Rules

### 16.1. Ordering Has a Defined Scope

Kafka provides record ordering **within the same partition** by offset. It does not provide total ordering across multiple partitions of a topic, nor does it guarantee business-ordered handler completion when the application introduces external concurrency/async work.

If `orderId` is the key and partition count/partitioner remain stable, events for the same order generally land in the same partition, preserving producer-append order. However:

- Multiple producers can race.
- Relay/outbox can emit events out of sequence if claiming/ordering is uncontrolled.
- Increasing partition counts can change key → partition mappings.
- Consumer handlers can dispatch asynchronously and complete out of order.

If business logic requires `OrderCreated → OrderPaid → OrderShipped`, aggregate sequence/versioning or state-machine validation is required—not just asserting the right key.

### 16.2. Replayed Old Messages Must Still Be Readable

When a new consumer deploys, Kafka retention may still hold events written in V1 schema. A test that only publishes V2 and reads V2 misses a critical path.

A compatibility test requires:

1. Wire-byte/schema fixtures from a released V1 producer.
2. The real V2 consumer.
3. Kafka Testcontainers with a dedicated group ID and appropriate starting offset.
4. Assertions on right deserialized fields/defaults and right projection semantics.
5. If V1 is unsupported, explicit routing/retention/deprecation policy preventing unintended V1 replay.

### 16.3. Schema Registry and `content-type` Do Not Replace Business Validation

A Kafka record carrying header `content-type=application/json` while its bytes are Avro will not be rejected automatically by the broker. Kafka stores bytes; the consumer/contract checker itself must decode and handle errors. Likewise, schema registry compatibility can pass when an integer stays an integer even though its business meaning changed.

Test **real behavior**, not merely nicely populated metadata.

## 17. CI Planning and Isolation Levels

### 17.1. Recommended Test Layers

| Layer | Tools | Verifies | Notes |
| --- | --- | --- | --- |
| Serializer/DTO test | Jackson/Avro/Protobuf codec | Object ↔ bytes, fields/types/defaults | Fast; does not prove broker |
| Producer wire test | Spring Kafka + Kafka Testcontainers | Key, bytes, headers, ack, schema | Example in section 10 |
| Consumer wire test | Kafka Testcontainers + real listener | Decoding, validation, error mapping | Needs error handler config |
| Producer/consumer compatibility | Old/new schemas/compiled artifacts | Writer/reader matrix, V1 replay | Fixtures must be independent of new implementation |
| Outbox integration | PostgreSQL Testcontainers + relay | Transaction, `eventId`/correlation, publish retries | Does not replace consumer effects |
| End-to-end projection | API + DB + Kafka + consumer | Post-commit/converged state | Expensive; select critical flows |
| Security/ACL/TLS | Kafka with SASL/mTLS or sandbox | Auth, producer permissions, network | Local broker does not replace full production |
| Failure/retry/DLT | Kafka + controlled faulty consumer | Poison handling, DLT, replay | Bounded retries/deadlines |

Not all of them need to run on every PR. However, any change to serializers, event schemas, header names, or consumer mappings must have **at least one corresponding test** on the risky boundary.

### 17.2. Topic and Consumer Group Isolation

- Use a **dedicated Kafka container** for tests requiring simple fixed topics.
- If using a shared broker, create topics/namespaces per run and separate consumer groups.
- Give each test its own `eventId`/`orderId`/`requestId`/`correlationId`.
- Never assume the first record in a topic belongs to your test; filter by business key.
- With a fresh group ID and `earliest`, you may encounter old events; enforce deadlines and bounds.
- Do not delete another runner's topics or mutate shared broker ACLs for test cleanup.
- Do not share a single static `BlockingQueue` across multiple tests without filtering/cleanup.

### 17.3. Polling Instead of `Thread.sleep`

Because consumers are asynchronous:

- Poll or use Awaitility with a **finite deadline**, e.g., 10–30 seconds depending on SLA/test environment.
- Base conditions on **specific `eventId`/`correlationId`**.
- Do not spin every 1ms overloading the broker/database.
- Do not swallow all infrastructure exceptions and wait until timeout only to print a generic error.
- Distinguish **broker readiness** from **message processing deadline**.
- When asserting "no event emitted", design a bounded observation window, or stop the relay/consumer in a controlled manner and prove the outbox has no row; never treat "one poll saw nothing" as absolute proof.

### 17.4. Spring Context Cache and Container Lifecycle

`static @Container` normally lives per test class. Spring TestContext may cache contexts longer, causing subsequent classes' `KafkaTemplate` or consumer factories to point at a stopped container's bootstrap servers.

You can use `@DirtiesContext(AFTER_CLASS)` as shown in the example, or design a shared Kafka container with an explicit lifecycle and isolated namespaces. Never mix lifecycles and then patch `Connection refused` with `Thread.sleep`.

### 17.5. Failure Diagnostics

A helpful CI report:

```text
Test: OrderKafkaWireIT.serializesPayloadAndPreservesKeyAndHeaders
Topic: it.orders.events
Producer serializer: JsonSerializer, no Java type-info header
Consumer deserializer: ByteArrayDeserializer
Event type: OrderCreated
Event ID: <synthetic UUID>
Order ID / Kafka key: <synthetic UUID>
Request ID: <synthetic UUID>
Correlation ID: <synthetic safe ID>
Expected schema version: 1
Expected amountMinor: 3000
Observed: <redacted summary>
Deadline: 15s
Failure category: topic / serializer / schema / header /
                  correlation / business invariant / timeout
```

Log synthetic identifiers and safe state; never dump JWTs, API keys, PII, or full sensitive payloads. If a bug only reproduces on CI, attach the **Kafka/serializer/schema versions and source configuration**, without needing full secrets.

## 18. Exercise: `EnrollmentCreated` Across API, Outbox, and Kafka

**Scenario:** A learning platform receives `POST /enrollments`. After PostgreSQL commits the enrollment, a transactional outbox relay publishes `EnrollmentCreated`. A consumer updates the read model.

### 18.1. Event Contract

```json
{
  "eventId": "621cd0a1-bc93-43ca-803c-026bccdfba29",
  "enrollmentId": "7b81d100-ea61-4ca2-a025-bc85f2f669aa",
  "learnerId": "learner-it-42",
  "courseId": "course-it-7",
  "state": "ENROLLED",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T08:30:00Z"
}
```

Kafka record:

```text
topic = enrollments.events
key   = enrollmentId

headers:
  event-type       = EnrollmentCreated
  schema-version   = 1
  content-type     = application/json
  X-Correlation-Id = it-enrollment-flow-42
```

### 18.2. Test Matrix

| Case | Action | Expected |
| --- | --- | --- |
| E01 | Valid POST, outbox relay emits | Key equals `enrollmentId`; payload/headers/correlation right |
| E02 | JSON has valid types, but `learnerId` differs from DB | Semantic assertion fails |
| E03 | Header `event-type` does not match body | Consumer rejects/quarantines |
| E04 | Missing correlation ID | Fails or uses designed fallback; do not assume complete tracing |
| E05 | Duplicate with same `eventId` | Projection updates only one logical time |
| E06 | Relay retry with same `eventId` | No double-counted enrollment |
| E07 | V2 consumer reads V1 event | Default/unknown-field policy behaves right |
| E08 | Malformed JSON | DLT/error handler runs; no wrong projection committed |
| E09 | Kafka key differs from `enrollmentId` | Rejects or flags aggregate identity mismatch |
| E10 | V2 event adds `completionDeadline` | V1 consumer reads per compatibility policy |
| E11 | `EnrollmentCancelled` event arrives after Created | State machine updates in right aggregate order |
| E12 | Consumer crashes after DB commit before offset ack | Replay creates no duplicate effect |
| E13 | Event carries raw bearer token in header | Security/redaction test fails |
| E14 | Two concurrent tests on one broker | Topic/group/key isolation, no mixed events |
| E15 | HTTP 201 before relay sends | Outbox has row; do not assert consumer finished prematurely |

### 18.3. Implementation Tasks

1. Write JSON Schema V1 or matching Avro/Protobuf, including required/type/version criteria.
2. Set up PostgreSQL + Kafka Testcontainers; run migrations creating `enrollments`, `outbox_events`, and projection tables.
3. Generate distinct `eventId`, `enrollmentId`, `requestId`, and correlation IDs per test.
4. Call HTTP `POST /enrollments` against a real server; query the DB after commit.
5. Use a real Spring Kafka producer/relay to emit records with published key/headers.
6. Use a consumer reading raw bytes and then run the deserializer/validator; assert key, schema, and headers.
7. Use the real listener to write the projection; poll the DB by `eventId` with a deadline.
8. Resend an event with the same ID; check processed-events uniqueness and ensure the projection does not double-increment.
9. Test malformed messages; verify DLT and ownership-based cleanup.
10. Test the V1/V2 producer–consumer matrix; explicitly document unsupported versions.
11. Verify no access tokens or PII are forwarded via messages/tracing baggage.
12. Compare expected values against authoritative fixtures, not just against two copies of a wrong payload.

### 18.4. Suggested Solution Outline

```text
Producer:
  enrollmentId = E
  eventId      = EV
  correlationId= C
  topic        = enrollments.events
  key          = E
  value        = serialized EnrollmentCreatedV1
  headers      = event-type, schema-version, content-type,
                 X-Correlation-Id=C

Wire test:
  Kafka consumer reads raw bytes under unique group
  validate UTF-8 headers + required JSON fields
  assert key == payload.enrollmentId
  assert header.version == payload.schemaVersion
  assert payload IDs == fixture IDs
  assert no Authorization/refresh token in headers

Consumer test:
  read V1 event with right decoder
  verify learnerId/courseId match business state
  BEGIN PostgreSQL TRANSACTION
    INSERT processed_events(eventId) ON CONFLICT DO NOTHING
    if newly inserted: UPSERT projection per domain rules
  COMMIT DB
  commit Kafka offset per container policy
  replay EV -> no duplicate business effect
```

### Self-Assessment Questions

1. **Why does `KafkaTemplate` send success not prove consumer processing?** It only confirms the publish/ack step per config, not downstream decoding or DB commit.
2. **How do Kafka key and `eventId` differ?** The key governs partitioning/aggregate locality; `eventId` identifies the logical event for deduplication.
3. **Why are headers `byte[]`?** The Kafka header API stores bytes; producer and consumer must agree on charset/encoding.
4. **Why can `JsonSerializer` `__TypeId__` be risky?** Cross-language consumers or Java package refactors may not recognize the class name.
5. **Does a passing JSON Schema check prove `amountMinor` is right?** No; you need a business oracle from price/quantity.
6. **Why not use correlation ID for authorization?** It is a tracing identifier that can be forged, not a credential.
7. **Why is `traceparent` not `requestId`?** Trace context describes spans; `requestId` identifies a business command/replay.
8. **Why must consumer V2 read event V1?** Kafka retention/replay can deliver historical records to a new consumer.
9. **Can duplicate events have different offsets?** Yes; retries/republishes create distinct records despite sharing the same logical `eventId`.
10. **Does Kafka exactly-once automatically guarantee PostgreSQL exactly-once?** No; DB-level idempotency/transactions are still needed.
11. **Why can a deserializer exception happen before the listener?** Decoding happens during consumer poll/container execution before the Java handler runs.
12. **Why not assert the first record?** A topic may hold messages from other tests or old offsets; filter by business key.
13. **Why is HTTP 401 not directly tied to Kafka ACLs?** HTTP tokens and broker authorization are distinct trust boundaries.
14. **Why can a new integer field still be breaking?** Meaning, units, or defaults can change even when binary/JSON types remain valid.
15. **When is a DLT needed?** When a message cannot be processed after the retry policy and needs explicit quarantine/diagnosis/replay.

## 19. Pre-Completion Checklist for Messaging Integration Tests

- [ ] I defined the boundary: producer wire, consumer deserializer, outbox, broker, or end-to-end projection.
- [ ] Events have a schema/version contract; Java class names alone are not used as the protocol.
- [ ] Kafka keys are chosen per aggregate/ordering policy, not arbitrarily.
- [ ] `eventId` differs from `requestId` and `correlationId` according to published semantics.
- [ ] Correlation ID flows through HTTP → DB/outbox → Kafka → consumer without regeneration on workflow retries.
- [ ] Custom headers have explicit names, UTF-8/value encoding, and duplicate-header policy.
- [ ] Do not rely on `KafkaHeaders.CORRELATION_ID` when business correlation is needed without documented semantics.
- [ ] `traceparent` is managed by instrumentation/propagators without brittle parent-child assertions.
- [ ] Producers use real serializers and tests inspect raw bytes through a real broker.
- [ ] Consumers use deserializers matching schema/type; JSON Schema/Avro/Protobuf compatibility is tested separately.
- [ ] If using `JsonSerializer`, an explicit decision exists for Java `__TypeId__` headers/type mappings.
- [ ] Required/type/enum/default fields are validated per schema version.
- [ ] Semantic invariants are verified via independent oracles: aggregate ID, amount, status, DB state—not types alone.
- [ ] `event-type`/`schema-version` headers align with payload/registry when required by contract.
- [ ] V1 events remain readable by V2 consumers if replay is possible.
- [ ] Key/topic/partitioning/version changes are evaluated for ordering and rollout impact.
- [ ] Kafka broker ack is not confused with consumer commit or PostgreSQL transactions.
- [ ] Outbox writes alongside the business row in one DB transaction, and relay retries preserve `eventId`.
- [ ] Consumers enforce idempotency with a durable store, not only an in-memory `HashSet`.
- [ ] Replaying the same `eventId` does not duplicate side effects; out-of-order events have explicit rules.
- [ ] Failing messages are classified transient/permanent with bounded retries/DLT policies.
- [ ] Deserialization failures are tested at the consumer container level, not only caught inside the listener.
- [ ] No logging/propagating JWTs, API keys, refresh tokens, or PII in headers/payloads/tracing unless permitted.
- [ ] JUnit tests have dedicated topic/group/event IDs or container isolation; shared data is never wiped.
- [ ] Consumer polling uses a deadline and filters by request/eventId, without fixed `Thread.sleep`.
- [ ] Spring TestContext cache and Testcontainers lifecycle do not leave producers/consumers pointing to stopped brokers.
- [ ] When testing PostgreSQL, fixtures commit before HTTP calls, and cleanup deletes only test-owned rows.
- [ ] CI reports state serializer/schema version/topic/key/correlation/error category without leaking secrets.
- [ ] Conclusions specify the exact level tested across **bytes, metadata, schema, semantics, and downstream effects**.

## Key Takeaway

**A Kafka message is more than a Java payload object.** It carries **key, value bytes, schema, headers, and delivery semantics** that must be verified across a real broker. `eventId` identifies and deduplicates a logical event; `orderId` acts as the aggregate key; `requestId` identifies the business command; `correlationId` links logs/workflows; and `traceparent` serves distributed tracing. These IDs may relate, yet should never be used interchangeably. Valid serialization/schema does not guarantee **right amounts, statuses, or DB state**, and Kafka acknowledgement does not guarantee **the consumer committed**. Combine **JUnit, Spring Kafka, Testcontainers, PostgreSQL/outbox, schema compatibility tests, and bounded polling**, alongside isolated fixtures and no-secret/no-duplicate criteria, to safeguard full message meaning in CI.
