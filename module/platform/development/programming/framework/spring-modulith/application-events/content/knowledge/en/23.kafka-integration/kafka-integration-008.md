# Kafka Schemas

## Objectives

When Spring Modulith application events are forwarded to Kafka, producers and consumers may be deployed at different times, run different application versions, and even be written in different languages. If the payload is simply a Java structure serialized according to the current class, changing a field or data type can prevent older consumers from reading published messages.

A **Kafka schema** is a contract describing the structure and data types of messages sent across a topic. Schemas help producers and consumers interpret the same payload, control changes by version, and catch incompatible changes early. In a Spring Modulith system, integration event schemas should be governed as inter-system contracts; they are independent of internal classes used to process application events.

After this lesson, you will be able to:

- Design stable Kafka event contracts with event types, schema versions, and metadata.
- Choose JSON, Avro, or Protobuf based on system requirements.
- Understand the role of a Schema Registry and compatibility modes.
- Evolve schemas safely when producers and consumers deploy out of sync.
- Integrate Spring Modulith application events with Kafka while preserving module boundaries.
- Test schemas, serialization, deserialization, and producer/consumer upgrade paths.

## 1. Why Does Kafka Need Schemas?

Kafka stores messages as byte arrays for keys and values, optionally accompanied by headers. The broker does not inherently know what fields `OrderPlaced` has or whether `amount` is a decimal or string. Producers are responsible for serializing data into bytes; consumers must deserialize those bytes according to a compatible contract.

Suppose the producer sends:

```json
{
  "orderId": "ORD-1001",
  "customerId": "CUS-42",
  "totalAmount": 125000,
  "currency": "VND"
}
```

A new consumer version might need an additional `salesChannel` field. If the producer starts sending the new field, older consumers may ignore it or fail depending on the serializer/deserializer and configuration. If the producer changes `totalAmount` from an integer to an object or turns `orderId` into a nested structure, older consumers may be unable to read the message.

A schema specifies:

- Field names and data types.
- Required fields, optional fields, and default values.
- Enums, nested structures, logical types, and conventions for representing time/currency.
- Contract versions and how consumers read older versions.
- Compatibility rules when producers or consumers are upgraded.

Schemas do not replace business validation. A message can be schema-valid yet still contain a non-existent `orderId`, a negative amount, or a disallowed state. Schemas validate structure; business modules validate semantic meaning and data validity.

## 2. Designing Integration Event Contracts

Do not expose JPA entities or internal domain objects directly to Kafka. Define a dedicated integration event containing only the data consumers need, able to evolve independently of internal implementations.

Conceptual contract example:

```java
public record OrderPlacedV1(
        UUID eventId,
        String orderId,
        String customerId,
        long totalAmountMinor,
        String currency,
        Instant occurredAt,
        String correlationId) {}
```

Guiding principles:

- Use a stable `eventId` to deduplicate when messages are redelivered.
- Use an explicit `eventType` name independent of Java packages/classes.
- Include a `schemaVersion` or identify version via schema subject/version.
- Represent money in minor units or decimals with a defined scale; avoid floating-point numbers for currency.
- Use UTC for timestamps and standardize timestamp precision.
- Include `aggregateId`, `correlationId`, and `causationId` when process tracing is needed.
- Include only necessary data; avoid emitting personal data or secrets without a business justification.

Metadata can live in a payload envelope or Kafka headers. Pick one clear convention so consumers know where `eventType`, schema version, content type, correlation ID, and message ID reside. Avoid duplicating the same metadata across multiple places without defining which source is authoritative.

Example JSON envelope:

```json
{
  "eventId": "3d842a47-c21c-4d5f-bb84-06b4e5cc2b92",
  "eventType": "com.example.orders.order-placed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T10:15:30Z",
  "aggregateId": "ORD-1001",
  "correlationId": "b4c55f1d-90f2-4c2c-9c8d-82a8bbfbe8bd",
  "payload": {
    "customerId": "CUS-42",
    "totalAmountMinor": 125000,
    "currency": "VND"
  }
}
```

In practice, envelopes can be represented with Avro/Protobuf or another format rather than JSON. What matters is that metadata and payloads follow stable, documented, and tested rules.

## 3. Choosing a Serialization Format

Kafka does not enforce a single schema format. The choice depends on your ecosystem, performance needs, compatibility guarantees, and organizational tooling.

| Format | Characteristics | Best Suited When |
| --- | --- | --- |
| JSON | Human-readable, easy to debug, ubiquitous; requires custom schema/validation conventions or JSON Schema Registry. | Simple integrations, moderate throughput, many systems needing direct readability. |
| Avro | Explicit schema, supports writer/reader schemas and is commonly paired with Schema Registry; compact binary payload. | Kafka ecosystems needing schema management and multi-version compatibility. |
| Protobuf | Message and field-number definitions, efficient, multi-language support. | Polyglot systems needing typed contracts and code generation. |

Do not choose a format solely based on message size. Consider debuggability, tooling, schema review workflows, readability of historical messages, and consumer teams' familiarity.

### JSON and JSON Schema

JSON by itself only describes data and does not force consumers to validate structure. JSON Schema can define fields, types, required properties, enums, and constraints. When using a Schema Registry supporting JSON Schema, producers/consumers can register and look up schemas by subject/version. Syntax and keyword support depend on the registry version.

Compact JSON Schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["eventId", "orderId", "currency"],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "orderId": { "type": "string", "minLength": 1 },
    "currency": { "type": "string", "minLength": 3, "maxLength": 3 },
    "totalAmountMinor": { "type": "integer", "minimum": 0 }
  },
  "additionalProperties": false
}
```

`additionalProperties: false` can cause adding a new field to break older consumer validators on new payloads. Therefore, evaluate this constraint alongside your compatibility strategy. A consumer that must ignore unknown fields typically needs to allow additional properties or upgrade schemas/validators in coordination.

### Avro

Avro describes records, fields, and defaults in a schema. Example:

```json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "com.example.orders.events",
  "fields": [
    { "name": "eventId", "type": "string" },
    { "name": "orderId", "type": "string" },
    { "name": "customerId", "type": "string" },
    { "name": "totalAmountMinor", "type": "long" },
    { "name": "currency", "type": "string" },
    { "name": "salesChannel", "type": ["null", "string"], "default": null }
  ]
}
```

In Avro, a union of `null` and `string` with default `null` allows reading the new field when older messages omit it under appropriate compatibility modes. The default is part of schema resolution rules during reads, not an automatic mutation of historical messages.

### Protobuf

Protobuf uses field numbers to identify fields on the wire. Once published, field numbers must be treated as immutable; when removing a field, mark both its number and name as `reserved` to prevent accidental reuse.

```proto
syntax = "proto3";

package com.example.orders.events.v1;

message OrderPlaced {
  string event_id = 1;
  string order_id = 2;
  string customer_id = 3;
  int64 total_amount_minor = 4;
  string currency = 5;
  string sales_channel = 6;
}
```

Never repurpose a field number to change its meaning or data type. Some changes may remain wire-compatible while changing business semantics; therefore, verify both technical compatibility and semantic compatibility.

## 4. Schema Registry and Kafka

A Schema Registry is a service that manages schemas and schema versions used by producers and consumers. It typically stores schemas under *subjects*, checks compatibility when registering new schemas, and supplies schemas to serializers/deserializers.

A Schema Registry is not a built-in component of every Kafka cluster and is not synonymous with a Kafka broker. It is an additional infrastructure service; deployment and APIs depend on the vendor. Some ecosystems support Avro, JSON Schema, and Protobuf; verify the serializer, deserializer, and compatibility features of the registry you use.

### Subjects and Versions

A subject defines a group of schemas managed together. With several common serializers, the default subject for a value follows `<topic>-value` and keys follow `<topic>-key`. Other subject-naming strategies may use the record name or combine topic and record name. Exact rules depend on the serializer and configuration.

Example:

- Topic `orders.events` has value subject `orders.events-value`.
- The topic's key can have its own subject `orders.events-key`.
- If multiple event types share a single topic, a record-name subject strategy may fit better than topic-only, provided producers and consumers align.

Do not change subject-naming strategies arbitrarily across services. Changing strategies can cause the registry to treat the schema as a different subject, bypassing compatibility checks against prior versions or preventing consumers from finding schemas as expected.

### Serializers and Deserializers

Producers use serializers to convert objects into bytes and may attach a schema identifier according to the serializer's wire format. Consumers use corresponding deserializers to fetch the schema and convert bytes back into objects. With Avro, a reader schema can read data written with a writer schema; the registry and deserializer coordinate to resolve the required schemas.

A Schema Registry helps enforce contracts, though it does not replace business-layer payload validation, publish authorization checks, or delivery guarantees. The registry itself must also be protected with TLS, authentication, and appropriate access controls.

## 5. Compatibility During Schema Evolution

Producers and consumers rarely deploy at the exact same moment. During a rollout, a new producer may coexist with an old consumer, or an old producer with a new consumer. Compatibility modes define which upgrade paths are permitted.

| Mode | General Meaning |
| --- | --- |
| BACKWARD | Consumers using the new schema can read data written with the old schema. |
| FORWARD | Consumers using the old schema can read data written with the new schema. |
| FULL | Supports both BACKWARD and FORWARD compatibility. |
| *_TRANSITIVE | Checks compatibility against all prior versions in the subject rather than only the most recent one. |
| NONE | No automatic compatibility checks applied; development teams bear full responsibility for managing changes. |

Exact definitions depend on the schema format and registry implementation. Read the semantics of your actual registry; a change accepted by the registry does not automatically mean every consumer interprets the new business meaning properly.

### Compatible Change Example

Suppose V1 has `orderId` and `totalAmountMinor`. V2 adds `salesChannel` as an optional field with a default appropriate for the schema format. A new consumer can read V1 messages and receive the default for the new field if the schema format/reader handles it properly. This is typically a friendly change for rolling deployments.

Changes requiring extra caution:

- Removing required fields or renaming fields.
- Changing data types, units of measure, or field meanings.
- Adding required fields without defaults for historical data.
- Changing enums in ways older consumers cannot recognize new values.
- Changing Protobuf field numbers or reusing deleted numbers.
- Changing subject-naming strategies or serialization formats without a migration.

A change can be syntactically compatible yet semantically incompatible. For instance, `totalAmountMinor` remains `long`, yet the producer starts sending major currency units instead of the specified minor units; consumers deserialize cleanly yet miscalculate money. Contracts must specify units, timezones, precision, and field semantics—not merely data types.

### Schema Rollout Process

1. Design the new schema under the agreed compatibility mode.
2. Run compatibility checks in CI before registering/publishing the schema.
3. Upgrade consumers so they can read both old and new schemas.
4. Wait for new consumers to roll out sufficiently and monitor deserialization errors.
5. Upgrade producers to begin emitting the new schema.
6. Monitor consumer lag, errors, DLQ, and message ratios by version.
7. Remove old schema support only after retention/replay windows and announced support periods expire.

When an incompatible change is needed, consider a new topic/version or a time-bounded dual-read/dual-publish phase. Never dual-publish indefinitely, as that increases the number of contracts to maintain and can create duplicate side effects.

## 6. Keys, Partitions, and Headers

The value schema describes the event's body; keys and headers are also important parts of the Kafka contract.

- **Keys** typically determine partition assignment and affect message ordering within a partition. Use `aggregateId` as the key when events for the same aggregate must remain ordered.
- **Headers** suit metadata such as correlation IDs, trace context, content types, or event types, provided the organization follows consistent conventions.
- **Partitions** govern parallelism and ordering scope. Kafka does not guarantee global order across partitions.
- **Null values/tombstones** carry special meaning in compacted topics; do not confuse tombstones with ordinary event payloads.

Changing key schemas or partition calculation can send messages of the same aggregate to different partitions and alter observed order. Treat key changes as contract changes, especially when consumers rely on ordering to update state.

## 7. Integrating Kafka with Spring Modulith

Spring Modulith helps modules communicate via application events while preserving module boundaries. When events need to go to Kafka, they can be marked for externalization with corresponding integration configuration. Conceptual example:

```java
@Externalized("orders")
public record OrderPlaced(
        UUID eventId,
        String orderId,
        long totalAmountMinor,
        String currency,
        Instant occurredAt) {}
```

The `orders` target is mapped via externalization configuration and the Kafka integration module matching your Spring Modulith version. Events are converted/serialized according to the configured serializer and chosen schema contract. Exact annotation names, integration capabilities, and settings must match your project's dependency version; do not copy configuration from a different version without checking.

Responsibilities should stay clearly separated:

1. The business module emits an application event describing what happened.
2. Spring Modulith manages the publication and tracks publication state via the Event Publication Registry when configured.
3. The integration adapter converts the event into a Kafka record, selecting topic/key/headers and serializer.
4. The serializer uses the schema/Schema Registry per integration contract.
5. External consumers deserialize under a compatible schema and process the event according to an idempotency policy.

**The Event Publication Registry and Schema Registry solve two different problems:**

| Component | Responsibility |
| --- | --- |
| Spring Modulith Event Publication Registry | Tracks publications to Spring Modulith-managed listeners/externalization and publication completion state. |
| Kafka Schema Registry | Manages schemas, subjects, versions, and compatibility of message keys/values. |

The Event Publication Registry does not validate Avro/JSON/Protobuf schemas. The Schema Registry has no knowledge of which internal listeners processed an application event or which publications remain incomplete. The two mechanisms complement each other but do not replace each other.

When an event is published to Kafka, clearly define when the publication is considered complete under the active integration, what broker acknowledgments mean, and how to handle cases where publishing succeeds yet updating registry state fails. This is a crash window that can produce duplicates; consumers should be idempotent by event ID.

### Keep External Schemas from Leaking into the Domain Model

A module can emit an internal `OrderPlaced` with rich domain types, and then a mapper translates it to a stable-schema `OrderPlacedIntegrationV1`. This allows the domain model to evolve without forcing all external consumers to update simultaneously.

```java
public record OrderPlacedIntegrationV1(
        String eventId,
        String orderId,
        long totalAmountMinor,
        String currency,
        Instant occurredAt) {}

@Component
class OrderIntegrationEventMapper {

    OrderPlacedIntegrationV1 toV1(OrderPlaced event) {
        return new OrderPlacedIntegrationV1(
                event.eventId().toString(),
                event.orderId().toString(),
                event.totalAmountMinor(),
                event.currency().getCurrencyCode(),
                event.occurredAt());
    }
}
```

The mapper is the translation boundary between the internal contract and the integration contract. Test the mapper thoroughly to avoid mistakes with currency units, timezones, null/defaults, or dropped correlation metadata.

## 8. Schema Governance in CI/CD

Schemas should be reviewed like code. A CI pipeline may include:

1. Storing schemas in version control alongside event contract documentation.
2. Validating schema syntax and linting.
3. Comparing new schemas against published versions under the compatibility mode.
4. Generating code or verifying serializers/deserializers if the format supports code generation.
5. Running contract tests against sample payloads of supported versions.
6. Verifying consumers can read old messages and producers emit valid new-schema messages.
7. Registering new schemas in the registry only after checks and reviews pass.

Do not let arbitrary developers change compatibility modes or delete subjects/versions. Permissions to register production schemas, alter compatibility, and delete schemas should be controlled. Record schema IDs/versions alongside build metadata to trace which producer version emitted a message.

## 9. Security and Data Governance

Both the Schema Registry and Kafka sit inside the integration boundary that must be secured. Configure TLS, authentication, topic ACLs, and registry permissions following least privilege. Producers should only register/write schemas within granted permissions; consumers only need read access to relevant schemas and topics.

Do not put tokens, passwords, or unnecessary personal data into events. Messages in Kafka may persist for the retention period, be replayed, or be copied to other systems. Before adding sensitive fields, define their purpose, access controls, retention duration, and how data-deletion requests are handled. If anonymizing or encrypting fields is required, explicitly define encryption/decryption responsibilities and key management.

The Schema Registry does not guarantee a payload came from an authorized sender or is business-valid. Consumers still need to authenticate senders per security architecture, validate inputs, and bound message size and complexity.

## 10. Testing Schemas and Kafka Integration

Test across multiple layers:

| Test Type | What to Verify |
| --- | --- |
| Schema validation | Schema is valid; fields/types/defaults/enums match the contract. |
| Compatibility test | New schema satisfies the compatibility mode against prior versions. |
| Serialization test | Producer serializes objects into messages according to the chosen schema. |
| Deserialization test | Consumer reads payloads from all still-supported schema versions. |
| Contract test | Sample payloads between producer and consumer agree on field meanings, units, and timestamps. |
| Integration test | Topic, key, headers, serializer, deserializer, and registry work together. |
| Failure test | Schema Registry unavailable, missing schema ID, malformed payload, unsupported message version. |
| Rollout test | New consumer reads old messages; old consumer handles new messages per compatibility contract. |

Mapper test example:

```java
@Test
void mapsInternalEventToStableIntegrationContract() {
    OrderPlaced event = new OrderPlaced(
            eventId,
            orderId,
            125000L,
            Currency.getInstance("VND"),
            occurredAt);

    OrderPlacedIntegrationV1 result = mapper.toV1(event);

    assertThat(result.eventId()).isEqualTo(eventId.toString());
    assertThat(result.orderId()).isEqualTo(orderId.toString());
    assertThat(result.totalAmountMinor()).isEqualTo(125000L);
    assertThat(result.currency()).isEqualTo("VND");
    assertThat(result.occurredAt()).isEqualTo(occurredAt);
}
```

Beyond unit tests, archive sample payloads of published versions and run consumer compatibility tests against them. When using a real Schema Registry or container, also test authentication configuration, subject-naming strategy, compatibility mode, and behavior when the registry is temporarily unreachable. Do not only verify that the producer registers the schema successfully; prove that real consumers can read the data.

## 11. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Serializing entities/domain objects directly | Internal changes break consumer contracts. | Create dedicated integration event schemas and mappers. |
| No schema version/compatibility policy | Skewed producer/consumer deployments cause failures. | Version schemas and check compatibility in CI. |
| Changing field type or meaning while keeping the name | Consumers deserialize successfully yet misinterpret data. | Treat semantic compatibility as part of contract review. |
| Reusing Protobuf field numbers | Old data can be misinterpreted. | Reserve deleted field numbers and names. |
| Changing subject-naming strategy arbitrarily | Compatibility history fragments or consumers resolve wrong schemas. | Standardize subject strategy per topic/event contract. |
| Confusing Event Publication Registry with Schema Registry | One of the two required tracking states gets overlooked. | Separate publication tracking from schema governance. |
| Testing only the producer | Real consumers may fail to read payloads. | Test deserialization and historical payloads as well. |
| Putting sensitive data into events unchecked | Expands exposure across retention and replays. | Minimize payloads and enforce access controls. |

## 12. Adoption Workflow

When designing Kafka schemas for application events in Spring Modulith:

1. Identify business events to externalize and their external consumers.
2. Create a dedicated integration contract with event ID, event type, schema version, and correlation metadata.
3. Choose JSON/JSON Schema, Avro, or Protobuf based on tooling and compatibility needs.
4. Pick a subject-naming strategy and compatibility mode; document rules in the contract docs.
5. Build a mapper from application events to integration events to protect the domain model.
6. Configure serializers/deserializers and Schema Registry matching your actual integration version.
7. Test compatibility, historical payloads, keys/headers, publication transactions, and consumer idempotency.
8. Deploy consumers before producers emit a new schema when rolling out compatible updates.
9. Monitor schema versions, serialization/deserialization errors, consumer lag, DLQ, and publication status.
10. Manage retention, security, schema registration permissions, and deprecation of old versions.

A Kafka schema is a long-term contract between producers and consumers. When schemas are versioned, compatibility-checked, and decoupled from domain models via dedicated integration events, Spring Modulith modules can externalize application events while letting each system evolve independently and process historical messages safely.
