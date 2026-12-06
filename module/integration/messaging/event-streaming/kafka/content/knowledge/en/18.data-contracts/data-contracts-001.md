# Choosing String, JSON, Avro, Protobuf, or Binary Data

## Lesson Objectives

Kafka stores keys and values as byte arrays. The producer is responsible for converting application data into bytes; the consumer is responsible for decoding bytes into data types that the application understands. Therefore, the format choice affects interoperability between services, payload size, performance, schema validation, and how data contracts evolve over time.

After this lesson, you will be able to:

- Explain that Kafka only stores bytes and that serializers/deserializers define how those bytes are interpreted.
- Distinguish between String, JSON, Avro, Protobuf, and custom binary formats.
- Choose a format based on compatibility requirements, schema evolution, performance, and ecosystem.
- Understand the role of schemas, Schema Registry, subjects, and compatibility policies.
- Write Java producer/consumer examples using String, JSON, Avro, and Protobuf.
- Identify schema changes that can break old consumers or old producers.
- Coordinate formats with Kafka Connect, Kafka Streams, and Spring Kafka.
- Build versioned data contracts, key/value rules, and safe rollout workflows.

## 1. What Does Kafka Store in a Topic?

Kafka does not store a Java object, a JSON object, or an Avro class in a language-specific structure. Fundamentally, a Kafka record contains a key and value as bytes, along with metadata such as topic, partition, offset, timestamp, and headers.

```text
Java application
    |
    | OrderCreated object
    v
Serializer / Converter
    |
    | byte[]
    v
Kafka record
  key bytes | value bytes | headers | timestamp
    |
    v
Deserializer / Converter
    |
    | Java object
    v
Consumer application
```

Producers and consumers must agree on how to encode and decode data. If a producer sends UTF-8 JSON but a consumer uses an Avro deserializer, the consumer cannot automatically understand the payload just because both read from the same topic.

A Kafka broker generally does not need to understand the structure of a business payload to store and forward records. Some systems add broker-side schema validation or plugins, but those are separate features, not the default behavior of writing records. Therefore, data contracts must be managed across producers, consumers, and integration tools.

### 1.1. Serializers and Deserializers

- **Serializer:** converts the application's key/value into bytes before sending.
- **Deserializer:** converts received bytes into the application's data types.
- **Converter:** in Kafka Connect, converts between the Connect data model and byte formats in Kafka.
- **Serde:** in Kafka Streams, a serializer/deserializer pair used when reading and writing data.

The key and value can use different formats. For example, the key can be a String containing `orderId`, while the value is Avro or Protobuf. Declare contracts separately for keys and values rather than assuming they must share the same format.

### 1.2. Format Does Not Replace Business Semantics

Avro, Protobuf, or JSON only describe how data is represented. They do not determine:

- Whether `orderId` is unique.
- Whether `amount` is in VND or USD.
- Whether a timestamp is UTC or local time.
- Whether an event represents something that already happened or a command requesting an action.
- Which fields are required by business rules.
- How a consumer is allowed to reprocess an event.

These rules must be documented clearly in the data contract alongside the technical schema.

## 2. Quick Comparison of Options

| Format | Representation | Strengths | Key Trade-offs |
|---|---|---|---|
| String | Text, usually UTF-8 | Simple, easy to debug, broad compatibility | No self-describing structure or schema |
| JSON | Structured text | Human-readable, widely supported, convenient for HTTP/web integration | Payloads are usually larger than binary; schemas and compatibility must be managed separately |
| Avro | Schema-based binary | Compact, strong schema evolution, popular in data platforms | Requires schemas and tooling; payload is not directly human-readable |
| Protobuf | Binary with message schemas | Compact, strong code generation, efficient across multiple languages | Requires managing field numbers and compatibility rules |
| Custom binary | Bytes following a team-defined protocol | Can optimize for specific needs and control layout | Must build your own versioning, validation, tooling, and interoperability |

There is no single best format for every topic. Choose based on the number of producers/consumers, schema lifecycle, implementation languages, debugging requirements, throughput, and long-term operational capabilities.

## 3. String: A Simple Choice for Text Data

### 3.1. When to Use String?

String is suitable when the payload is genuinely simple text, for example:

- Short identifiers or statuses.
- Log lines or text messages.
- Simple commands with a stable grammar.
- Content that already has a text format managed at another layer.

The Java Kafka client provides `StringSerializer` and `StringDeserializer`. They convert Strings to bytes and back using UTF-8 encoding.

### 3.2. Java Producer Example

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());

try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
        "order-status",
        "ORD-101",
        "PAID"
    );
    producer.send(record, (metadata, error) -> {
        if (error != null) {
            log.error("Publish failed", error);
        } else {
            log.info("Published to {}-{} offset {}",
                metadata.topic(), metadata.partition(), metadata.offset());
        }
    });
}
```

The consumer uses `StringDeserializer` for both key and value.

### 3.3. String Is Not a Complete Data Contract

If the value is `PAID`, the consumer needs to know whether it represents an order status, a payment status, or some other code. If the producer later sends `PAID|2026-11-20`, old consumers may fail to understand it.

A String can still carry JSON or another format as text. In that case, the Kafka-level serializer may still be `StringSerializer`, while the business payload format is JSON. You must distinguish the Java `String` type from the data structure represented inside the string.

## 4. JSON: Human-Readable and Broadly Integrated

### 4.1. Characteristics

JSON represents objects as text, including objects, arrays, strings, numbers, booleans, and null. It is widely supported in Java, JavaScript, Python, Go, REST APIs, and many monitoring tools.

Example payload:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "occurredAt": "2026-11-20T09:30:00Z",
  "orderId": "ORD-101",
  "customerId": "CUS-42",
  "totalAmount": 250000,
  "currency": "VND"
}
```

JSON is convenient for debugging because it can be read directly in consoles or logs. However, plain JSON does not inherently enforce a schema contract. Two parties can disagree on field names, data types, nullability, or unit semantics while still producing syntactically valid JSON.

### 4.2. Java Example with Jackson

You can serialize an object into a JSON String and send it using `StringSerializer`:

```java
ObjectMapper mapper = new ObjectMapper();

OrderCreated event = new OrderCreated(
    "evt-1001",
    "ORD-101",
    "CUS-42",
    250000,
    "VND"
);

String json = mapper.writeValueAsString(event);
ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",
    event.orderId(),
    json
);

producer.send(record);
```

The consumer receives the String and parses it:

```java
String json = record.value();
OrderCreated event = mapper.readValue(json, OrderCreated.class);
```

In this example, Kafka only sees the bytes of the JSON string. The broker does not automatically check whether the JSON matches the `OrderCreated` class.

### 4.3. JSON Schema

If structural validation is needed, JSON Schema can be managed alongside the payload. Conceptual schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["eventId", "eventType", "orderId", "currency"],
  "properties": {
    "eventId": {"type": "string"},
    "eventType": {"type": "string"},
    "orderId": {"type": "string"},
    "totalAmount": {"type": "integer", "minimum": 0},
    "currency": {"type": "string", "minLength": 3, "maxLength": 3}
  },
  "additionalProperties": false
}
```

JSON Schema can specify required fields, data types, ranges, and nested structures. Producers/consumers or Schema Registry must be configured to validate and manage the schema; merely placing a schema file next to source code does not automatically force every message in Kafka to comply with that schema.

### 4.4. Pros and Cons

Pros:

- Easy to read, debug, and inspect manually.
- Compatible with many languages and HTTP systems.
- Adding optional fields is fairly convenient if old consumers ignore unknown fields.
- Easy to integrate with logs, data lakes, and common tools.

Trade-offs:

- Field names and punctuation make payloads larger than binary formats in many cases.
- JSON numbers do not inherently distinguish integer width, decimal precision, or business units.
- No validation/compatibility enforcement without schema tooling.
- Consumers can break when a field changes type, is renamed, or changes from nullable to required.

## 5. Avro: Schema-Based Binary Format

### 5.1. Characteristics

Avro is a data serialization system that uses schemas to describe records. Data is typically encoded in binary, while the schema describes field names, data types, records, enums, arrays, maps, and unions.

Example Avro schema:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.orders",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "customerId", "type": ["null", "string"], "default": null},
    {"name": "totalAmount", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
```

The consumer needs the writer schema to interpret the written bytes and can use the current application's reader schema to read old data according to Avro's schema resolution rules.

### 5.2. Schema Registry

In the Kafka ecosystem, Avro is commonly used with Schema Registry. The producer registers or retrieves a schema, the serializer encodes the payload according to the schema, and writes schema-identifying metadata into the wire format. The consumer reads the schema ID, retrieves the corresponding schema from the registry/cache, and decodes the payload.

Conceptual flow:

```text
Producer object
      |
      v
Avro serializer ----> Schema Registry
      |                    |
      | bytes + schema ID  | schema/version
      v                    v
Kafka topic          Schema metadata
      |
      v
Avro deserializer ---> Schema Registry/cache
      |
      v
Consumer object
```

Schema Registry is a service for managing schemas/versions and compatibility; it does not live inside the Kafka broker, and the broker does not need to access the registry to store normal bytes. Producer/consumer serializers are the components that integrate with the registry.

### 5.3. Java Producer Example with Avro GenericRecord

Example using Confluent serializer and Schema Registry. Exact dependencies and configurations must match the project's client/registry versions.

```java
String schemaJson = """
    {
      \"type\": \"record\",
      \"name\": \"OrderCreated\",
      \"namespace\": \"com.example.orders\",
      \"fields\": [
        {\"name\": \"eventId\", \"type\": \"string\"},
        {\"name\": \"orderId\", \"type\": \"string\"},
        {\"name\": \"totalAmount\", \"type\": \"long\"}
      ]
    }
    """;

Schema schema = new Schema.Parser().parse(schemaJson);
GenericRecord value = new GenericData.Record(schema);
value.put("eventId", "evt-1001");
value.put("orderId", "ORD-101");
value.put("totalAmount", 250000L);

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    "io.confluent.kafka.serializers.KafkaAvroSerializer");
props.put("schema.registry.url", "http://localhost:8081");

try (KafkaProducer<String, GenericRecord> producer = new KafkaProducer<>(props)) {
    producer.send(new ProducerRecord<>("orders", "ORD-101", value));
}
```

In large applications, place schemas under source/version control and use generated `SpecificRecord` classes if you want strong compile-time type checking. `GenericRecord` is useful for examples or pipelines that need to handle schemas dynamically.

### 5.4. Avro Object Container File vs. Kafka Wire Format

Avro has an object container file format for storing multiple records along with their schema in a single file, typically with a header and blocks. When sending Avro over Kafka using a Schema Registry-integrated serializer, the payload uses a wire format designed for Kafka messages; do not confuse it with sending an entire Avro object container file inside the record value.

### 5.5. When to Use Avro?

Avro is suitable when:

- Multiple producers/consumers need clear schema evolution.
- The data platform ecosystem uses Kafka Connect, Kafka Streams, data lakes, or Avro-supporting tools.
- Relatively compact binary payloads are needed.
- The organization has a Schema Registry and schema governance workflow.
- Consumers written in multiple languages need a contract independent of Java classes.

## 6. Protobuf: Message Schemas and Code Generation

### 6.1. Characteristics

Protocol Buffers (Protobuf) describes messages using `.proto` files. A compiler generates classes for target languages. Each field has an identifying number (field number) encoded by wire type; field names are not the primary identifier in binary encoding.

Example:

```protobuf
syntax = "proto3";

package com.example.orders;

message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 total_amount = 3;
  string currency = 4;
}
```

### 6.2. Field Numbers Are Part of the Contract

Field numbers must remain stable across versions. When removing a field, never reuse its number for a different meaning. Mark removed numbers/names with `reserved`:

```protobuf
message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  reserved 3;
  reserved "legacy_amount";
  string currency = 4;
  int64 total_amount_minor = 5;
}
```

Changing a field number or reusing an old number can cause readers to misinterpret bytes. Renaming a field usually does not affect binary wire encoding if the number stays the same, though it can affect generated APIs and JSON mapping.

### 6.3. Java Producer Example

Assuming the Protobuf compiler has generated the `OrderCreated` class:

```java
OrderCreated value = OrderCreated.newBuilder()
    .setEventId("evt-1001")
    .setOrderId("ORD-101")
    .setTotalAmount(250000L)
    .setCurrency("VND")
    .build();

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    "io.confluent.kafka.serializers.protobuf.KafkaProtobufSerializer");
props.put("schema.registry.url", "http://localhost:8081");

try (KafkaProducer<String, OrderCreated> producer = new KafkaProducer<>(props)) {
    producer.send(new ProducerRecord<>("orders", "ORD-101", value));
}
```

Protobuf can be sent with a direct serializer following an application-defined protocol, but when using the Confluent Protobuf serializer, schema metadata and compatibility are managed through Schema Registry. Producers and consumers must use matching serializers/deserializers.

### 6.4. When to Use Protobuf?

Protobuf is suitable when:

- Code generation and clear data types across multiple languages are needed.
- Service-to-service systems already use Protobuf/gRPC.
- Small binary payloads and throughput are important factors.
- The team has discipline in managing field numbers, reserved fields, and schema evolution.

The trade-off is that payloads are not directly human-readable and require a compiler/tooling and `.proto` management processes. A syntactically valid schema can still introduce incompatible changes if field numbers or semantics are changed improperly.

## 7. Custom Binary Data

### 7.1. When Is a Custom Binary Format Needed?

A custom binary format may be appropriate when:

- A legacy protocol must be preserved as-is.
- Devices or embedded systems send payloads in a fixed layout.
- Data has highly specialized requirements for size, speed, or encoding.
- The team is capable of maintaining parsers/encoders across multiple versions and languages.

For example, a payload might contain a version byte, flags, timestamp, and data fields in a defined order.

### 7.2. Risks of Defining Your Own Format

Without a schema registry or clear contract, every producer/consumer must independently know:

- Which bytes represent which fields.
- Whether byte order is big-endian or little-endian.
- Whether field lengths are fixed or variable-length.
- How nulls, default values, and enums are represented.
- How to distinguish versions and read older payloads.
- How to detect corrupted or truncated payloads.
- How to change the format without breaking running consumers.

Do not choose a custom binary format merely because the payload is smaller than JSON in a short benchmark. The costs of debugging, compatibility, parser maintenance, and consumer upgrades are also part of the total cost.

### 7.3. Versioning and Payload Validation

If you must use a custom format, include an explicit version marker and define the contract in a reviewable form:

```text
Byte 0      : format version
Byte 1      : flags
Byte 2..9   : event timestamp (int64, big-endian)
Byte 10..11 : order ID length (uint16)
Byte 12..N  : order ID UTF-8 bytes
```

This is only an illustrative layout. You need size limits, length checks before reading, rejection of unsupported versions, and shared test vectors for producers/consumers across languages.

## 8. Schema Evolution and Compatibility

Data contracts outlive a single deployment. New producers may run concurrently with old consumers; old data remains in Kafka when new consumers are deployed. Therefore, schemas must be designed so multiple versions can coexist.

### 8.1. Backward Compatibility

A new schema can read data written using an old schema. For example, adding a new field with a valid default allows a new reader to read old records that lack that field.

### 8.2. Forward Compatibility

An old schema can read data written using a new schema. This usually requires old consumers to ignore new fields or parsers to handle unknown fields safely.

### 8.3. Full Compatibility

Full compatibility requires both backward and forward compatibility across schemas according to registry policy. It is useful when producers and consumers are deployed out of sync and data from both versions coexists.

### 8.4. Transitive Compatibility

Compatibility is typically checked between the new schema and the previous version; transitive mode checks against multiple or all historical versions in the subject according to registry policy. Transitive checks are important when multiple producer/consumer versions are running or topics retain data long-term.

Exact mode names and check details depend on the Schema Registry implementation. Verify the actual mode configured on the registry/subject.

### 8.5. Typically Safe vs. Unsafe Changes

| Change | JSON with Schema | Avro | Protobuf |
|---|---|---|---|
| Add optional/default field | Usually compatible if consumers handle unknown fields | Usually compatible when reader has an appropriate default | Usually compatible when using a new field number |
| Remove field | New consumers must tolerate old payloads; old consumers may not understand new payloads | Must consider reader/writer schemas and defaults | Should reserve field number and name; do not reuse |
| Rename field | May break consumers depending on old name | Usually a schema change requiring resolution/alias checks | Keeping field number preserves wire compatibility, but generated API/JSON names change |
| Change data type | May break validation and consumers | Safe only for certain supported promotions | May change wire type and corrupt reading |
| Change business meaning while keeping name/type | Syntax remains valid but semantics are wrong | Same | Same |

Compatibility tools cannot detect every semantic change. For example, changing `amount` from VND to USD while keeping it an integer can pass schema checks while breaking business logic. The contract must document units, timezones, ranges, enum lifecycles, and field meanings.

## 9. Schema Registry, Subjects, and Versions

### 9.1. What Does Schema Registry Manage?

Schema Registry stores schemas, versions, subjects, and compatibility policies. Serializers can register new schemas or fetch existing ones; deserializers fetch the corresponding schema to decode payloads.

The registry frees producers/consumers from hardcoding all schemas inside every application, while supporting compatibility checks before publishing new schemas.

### 9.2. Subject Naming Strategies

With Confluent Schema Registry, the serializer needs to determine which subject a schema belongs to. Common naming strategies:

- **TopicNameStrategy:** subject is based on topic name and key/value type, usually `<topic>-key` or `<topic>-value`.
- **RecordNameStrategy:** subject is based on the fully qualified record/message name.
- **TopicRecordNameStrategy:** combines topic name and record name.

The strategy choice affects the scope of schema sharing and compatibility. `TopicNameStrategy` creates per-topic contracts; `RecordNameStrategy` allows sharing record schemas across multiple topics, though compatibility must be managed carefully. Standardize the strategy across the entire system and avoid letting producers/consumers configure different strategies independently.

### 9.3. Registry as an Operational Dependency

When using registry-integrated serializers, producers may need the registry to register/fetch schemas; consumers need schemas or a cache to decode. You need to:

- Configure appropriate URLs, authentication, and TLS.
- Grant schema read/write permissions based on producer/consumer roles.
- Monitor registry availability and latency.
- Cache schema IDs to avoid unnecessary repeated requests.
- Maintain backup, migration, and compatibility policy management procedures.
- Never delete schemas/versions still referenced by data in Kafka.

Kafka can continue storing written bytes even if the Registry is temporarily unreachable, but producers/consumers relying on the registry may be unable to serialize/deserialize new messages or messages requiring uncached schemas.

## 10. Choosing a Format by Scenario

| Scenario | Usually Suitable Choice | Reason |
|---|---|---|
| Log lines or short statuses | String | Simple, easy to inspect |
| Events across web services needing direct debugging | JSON + JSON Schema | Human-readable, broadly supported, contract-manageable |
| Large domain events, multiple consumers, frequent schema evolution | Avro + Schema Registry | Schema resolution and Kafka data platform ecosystem |
| Polyglot services already using gRPC/Protobuf | Protobuf + Registry or managed `.proto` contracts | Code generation and compact wire format |
| Integrating legacy systems or devices | Binary format per published contract | Preserves compatibility with existing protocols |
| Kafka Connect loading data into warehouse/lake | Format and converter supported by the target connector | Reduces conversions and keeps schema metadata consistent |
| Kafka Streams processing typed events | Serde matching the topic's format | Ensures sources/sinks use the right encoding |

### 10.1. Evaluation Criteria

Before deciding, evaluate:

1. **Interoperability:** how many languages and frameworks are producers/consumers written in?
2. **Schema evolution:** are producers and consumers deployed together, or is multi-version compatibility needed?
3. **Payload size:** is throughput high enough that network/disk becomes a bottleneck?
4. **Latency/CPU:** how much CPU do serialization, compression, and parsing consume?
5. **Debuggability:** do operators need to read payloads directly during investigations?
6. **Tooling:** which formats do Kafka Connect, Streams, data lakes, and BI tools support?
7. **Governance:** who owns the schema, approves changes, and manages compatibility?
8. **Retention/replay:** can old consumers read data written by new producers over days/months?
9. **Security:** does the payload contain personal data, secrets, or require field-level encryption?
10. **Total cost:** what is the operational cost of schemas, registries, code generation, and migrations?

Do not pick binary based on size alone. Benchmark with real payloads, real record sizes, real compression, and expected partition counts.

## 11. Keys, Values, and Headers Are Also Part of the Contract

### 11.1. Keys Must Be Stable

Keys usually determine the partition when the producer uses the default partitioner. If `OrderCreated`, `OrderPaid`, and `OrderCancelled` events all use `orderId` as the key, they are typically routed to the same partition and preserve per-partition ordering.

Example:

```java
new ProducerRecord<>("orders", event.orderId(), eventValue);
```

Changing the key format or normalization can send events for the same entity to different partitions, affecting ordering and stateful processing. Keys therefore also need an explicit contract, not just values.

### 11.2. Headers Carry Auxiliary Metadata

Kafka record headers can carry metadata such as:

- `content-type`: for example `application/json` or an internal MIME type.
- `event-type`: event type.
- `schema-version`: logical version if defined by the system.
- `traceparent`: trace context.
- `correlation-id`: request correlation identifier.

Example:

```java
ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders", "ORD-101", jsonPayload
);
record.headers().add("content-type", "application/json".getBytes(UTF_8));
record.headers().add("event-type", "OrderCreated".getBytes(UTF_8));
producer.send(record);
```

Headers are simply metadata agreed upon by producer and consumer. Kafka does not automatically use `content-type` to pick a deserializer for every consumer. Applications still need appropriate configuration or routing.

### 11.3. Event Envelopes

A consistent envelope can hold common metadata and business payload:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "occurredAt": "2026-11-20T09:30:00Z",
  "producer": "order-service",
  "correlationId": "req-abc",
  "data": {
    "orderId": "ORD-101",
    "totalAmount": 250000,
    "currency": "VND"
  }
}
```

Envelopes help consumers process common metadata consistently. Avoid duplicating the same metadata in both headers and value unless the authoritative source is explicitly defined.

## 12. Spring Kafka, Kafka Connect, and Kafka Streams

### 12.1. Spring Kafka

Spring Kafka lets you configure serializers/deserializers via producer/consumer factories or `KafkaTemplate`/listener containers. For JSON, you can use `JsonSerializer` and `JsonDeserializer`; for String, use the Kafka client's serializer/deserializer.

Conceptual configuration example:

```yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
```

Class names and trusted packages/type mapping options depend on the Spring Kafka version. In production, manage type mappings explicitly and do not trust arbitrary packages just to work around deserialization errors.

### 12.2. Kafka Connect Converters

Kafka Connect uses converters to translate between the Connect data model and bytes in Kafka. Example:

```properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=io.confluent.connect.avro.AvroConverter
value.converter.schema.registry.url=http://schema-registry:8081
```

`StringConverter`, `JsonConverter`, `AvroConverter`, or Protobuf converters can be chosen depending on the connector/plugin and schema requirements. Connect converters are configured per connector/worker and must be compatible with the format used by other producers and consumers on the topic.

### 12.3. Kafka Streams Serdes

Kafka Streams needs Serdes to read keys/values from source topics and write keys/values to sink topics. String example:

```java
Consumed.with(Serdes.String(), Serdes.String());
Produced.with(Serdes.String(), Serdes.String());
```

If source topics contain Avro or Protobuf, use the corresponding Serde and configure Schema Registry properly. A topology can use different formats across sources, state stores, and sinks, but each boundary requires the matching serializer/deserializer.

## 13. Versioning and Safe Schema Rollouts

A contract change workflow can include:

1. Identify the topic owner and active producers/consumers.
2. Update the schema in source control with field descriptions, units, nullability, and semantics.
3. Run compatibility checks against the subject/registry policy.
4. Generate code or update models for producers/consumers.
5. Test new producers against old consumers and new consumers against old data.
6. Deploy consumers capable of reading both old and new data before producers emit the new schema, if required by the rollout.
7. Deploy producers emitting the new field/format.
8. Monitor deserialization errors, schema lookup failures, DLQ, and consumer lag.
9. Remove old fields only after all consumers no longer depend on them and retention/replay windows have been considered.

This is typically the expand-and-contract strategy: expand the schema compatibly, gradually transition consumers/producers, and only remove old parts in a later release.

## 14. Common Mistakes and Anti-Patterns

| Anti-Pattern | Consequence | Proper Approach |
|---|---|---|
| Assuming Kafka understands JSON/Avro automatically | Broker only stores bytes; consumers can decode incorrectly | Configure compatible serializers/deserializers |
| Producer sends JSON while consumer uses Avro deserializer | Deserialization failure | Standardize wire format or plan a topic migration |
| Using String for JSON without publishing a schema | Consumers guess fields and types | Manage JSON Schema or versioned contracts |
| Changing field type while keeping name | Old consumers may fail or misinterpret data | Compatibility checks and versioned rollouts |
| Reusing a removed Protobuf field number | Readers may misinterpret bytes | Reserve field number and field name |
| Removing an Avro field without checking defaults/reader schema | Consumers reading old records may fail | Check schema resolution and compatibility mode |
| Registering a new schema without compatibility checks | New producers can break old consumers | Enable appropriate policy and check before deploy |
| Deleting a Schema Registry version referenced by messages | Consumers cannot fetch schema to decode | Retain schema IDs/versions for the entire data lifecycle |
| Assuming Kafka headers auto-select the deserializer | Consumers may still use a fixed deserializer | Write explicit routing/config or use separate topics/serdes |
| Changing key encoding or key semantics arbitrarily | Partition mapping and ordering change | Treat keys as part of the contract and version deliberately |
| Using custom binary without a version marker | Hard to read old data after upgrades | Define wire version, test vectors, and compatible parsers |
| Benchmarking serialization alone while ignoring operations | Fast format that is hard to debug/migrate | Measure CPU, bytes, tooling, and schema governance cost |

## 15. Checklist for Choosing and Publishing a Data Contract

Before creating a topic or deploying a producer, verify:

- Key and value have clearly published formats.
- Text charset/encoding is agreed upon, usually UTF-8.
- Producers and consumers use compatible serializers/deserializers.
- The schema or payload contract has a version and owner.
- Fields have clear names, types, units, nullability, ranges, and business meanings.
- Backward/forward/full compatibility rules match the deployment lifecycle.
- Avro/Protobuf/JSON Schemas are managed via a registry or clear version-control workflow.
- Subject naming strategy is standardized if using Schema Registry.
- Keys are stable and match partition ordering requirements.
- Headers carry only auxiliary metadata and do not replace schemas.
- Kafka Connect converters and Kafka Streams Serdes match the topic format.
- Tests exist for new producers with old consumers and old data with new consumers.
- Observability and handling exist for deserialization errors/poison messages.
- Schemas/versions are never deleted while records can still be replayed.
- Payload size, CPU, compression, latency, and operational costs have been evaluated.

## 16. Self-Check Questions

1. Why is it said that Kafka stores bytes rather than Java objects or JSON objects?
2. What are the responsibilities of serializers and deserializers?
3. How does a String containing JSON differ from JSON Schema?
4. Does plain JSON guarantee that producers and consumers agree on field types?
5. How does Avro use writer and reader schemas when reading old data?
6. How does Schema Registry participate in the serialize/deserialize flow?
7. How does an Avro object container file differ from the Avro wire format sent over Kafka?
8. Why must Protobuf field numbers not be reused after removing a field?
9. How do backward, forward, and full compatibility differ?
10. Why can't compatibility checks detect every business semantic change?
11. How does the subject naming strategy affect schema management scope?
12. What roles do Kafka Connect converters and Kafka Streams Serdes play?
13. Why is the key also part of the data contract?
14. When should you choose String/JSON instead of Avro/Protobuf?
15. If a custom binary format is unavoidable, what information must be published to ensure compatibility?

## Conclusion

Kafka stores keys and values as bytes; String, JSON, Avro, Protobuf, and custom binary are different ways of encoding and interpreting those bytes. String/JSON are easy to inspect and integrate, Avro/Protobuf suit explicit schemas with multiple producer/consumer versions, and custom binary should only be used when there is a technical reason and capacity to maintain the contract. Format decisions must go hand in hand with serializers/serdes, schema evolution, keys, headers, registry, Connect/Streams, and rollout workflows. A good data contract documents both structure and business semantics, enabling Java/Spring Kafka services to exchange events reliably across many upgrades.
