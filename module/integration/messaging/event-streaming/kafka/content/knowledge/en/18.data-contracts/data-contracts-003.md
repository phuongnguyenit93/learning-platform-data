# Role of Schema Registry and Its Boundary with Apache Kafka

Kafka stores and transports records between producers and consumers. At a fundamental level, the broker receives keys/values as byte arrays, writes them to partition logs, replicates them to followers, and serves consumers by offset. Kafka does not inherently understand that a JSON string has an `orderId` field or what business meaning an Avro record or Protobuf message carries.

**Schema Registry** addresses structural data management: storing schemas, managing versions, checking compatibility when schemas change, and supplying schemas to serializers/deserializers. It is typically integrated with Kafka clients on the producer/consumer side, yet it is a separate service with its own API, storage, authentication, and operational lifecycle. Understanding this boundary avoids expecting brokers to validate payloads automatically, while enabling safe development and deployment workflows for data contracts.

## 1. Kafka and Schema Registry Solve Two Different Problems

Kafka focuses on storing and streaming data as a distributed log:

- Topics and partitions organize record streams.
- Offsets locate records within each partition.
- Producers write records and consumers read records.
- Replication and ISR support fault tolerance.
- Retention and compaction manage data lifecycles in the log.

Schema Registry focuses on structural data contracts:

- Storing schema definitions such as Avro, Protobuf, or JSON Schema.
- Managing subjects and schema versions.
- Checking whether a new schema is compatible with registered schemas according to policy.
- Issuing schema IDs for serializers to attach to data and deserializers to look up when reading.
- Facilitating contract sharing across multiple producer and consumer applications.

| Component | Primary Responsibility | Does Not Automatically Handle |
|---|---|---|
| Kafka broker | Receives byte records, writes partition logs, replicates, serves fetches, and manages offsets | Does not parse JSON/Avro/Protobuf by default or understand business field semantics |
| Kafka producer/consumer client | Serializes/deserializes records, sends/receives bytes, manages retries and offsets | Does not automatically enforce governance or shared compatibility rules without integrating appropriate tools |
| Schema Registry | Stores schemas, versions, subjects, compatibility policies, and serves schemas by ID | Does not replace Kafka brokers, store event logs, or process business events |
| Business application | Defines field semantics, business validation, ordering, and side effects | Should not maintain unversioned schema copies independently per service |

In a typical flow, a producer uses a Registry-integrated serializer to register or fetch a schema, serializes the object into bytes, and sends the bytes to Kafka. The broker stores the bytes. The consumer retrieves bytes from the broker, and the deserializer uses the schema ID to fetch the corresponding schema, then constructs the object for the application.

```mermaid
flowchart LR
    A[Producer application] --> B[Avro / Protobuf / JSON Schema serializer]
    B <--> C[Schema Registry]
    B -->|Serialized bytes| D[Kafka broker / topic partition]
    D -->|Serialized bytes| E[Kafka consumer]
    E --> F[Deserializer]
    F <--> C
    F --> G[Consumer application]
```

The Registry does not sit in the per-byte data path through the broker in the sense of the broker calling the Registry for every record. Serializers/deserializers are the components that typically interact with the Registry; the schema ID and serialized payload are stored inside the Kafka record.

## 2. Why JSON or Java Classes Alone Are Not Enough

A producer might send JSON like this:

```json
{
  "orderId": "ORD-2048",
  "amount": 1250000,
  "currency": "VND"
}
```

The Kafka broker only sees a byte array. If another producer sends `amount` as a string, or renames `orderId` to `id`, the broker can still store the record as long as the request is valid at the Kafka protocol level. Errors only surface when consumers parse or process the data.

If each service defines its own Java classes and serializes JSON independently, services can gradually drift apart:

- A producer renames a field while old consumers still expect the old name.
- A field changes from integer to string without a migration plan.
- A producer adds a required field that breaks old consumers.
- One service interprets `amount` in VND while another interprets it in cents.
- One service uses UTC while another sends local time without a timezone.

Schema Registry helps enforce structural changes that can be checked automatically. However, the Registry does not inherently understand all business rules. For instance, changing the meaning of `amount` from VND to USD can preserve the `long` type and pass structural compatibility checks. Thus, data contracts must document field meaning, units, timezones, nullability, keys, ordering, and business rules.

## 3. Schemas, Subjects, Versions, and Schema IDs

Concepts in Schema Registry are related but not synonymous:

| Concept | Meaning |
|---|---|
| Schema | Definition of record structure and data types |
| Subject | Logical name used to manage a group of schema versions sharing a compatibility scope |
| Version | Sequential number of a schema registered under a subject |
| Schema ID | Schema identifier that serializers can embed in serialized payloads for deserializers to look up |
| Compatibility policy | Rule determining in which direction a new schema must remain compatible with old schemas |

One schema can be referenced by multiple subjects depending on configuration and registration. Versions belong to a subject; a schema ID identifies a schema within the Registry. Do not assume version 3 always has schema ID 3, or that schema IDs match across different Registry environments.

For example, a subject might have these versions:

```text
Subject: orders-value
  Version 1 -> schema ID 17
  Version 2 -> schema ID 23
  Version 3 -> schema ID 31
```

The numbers above are illustrative. When a producer sends a record using schema version 3, the serializer can embed schema ID 31 in the payload framing. The consumer does not need to guess the version from the topic; it reads the ID and requests the matching schema from the Registry.

## 4. Subject Naming Strategies

A subject defines an important boundary for the Registry to determine which schemas are compared against a new schema during compatibility checks. With Confluent Schema Registry and its corresponding serializers, common naming strategies include:

| Strategy | How Subject Is Named | When Suitable |
|---|---|---|
| `TopicNameStrategy` | `<topic>-key` or `<topic>-value` | Common default; a topic's value schema is managed together under one subject |
| `RecordNameStrategy` | Fully qualified record/schema name | The same record type is used across multiple topics and compatibility is managed by record name |
| `TopicRecordNameStrategy` | Combination of topic and record name | One topic holds multiple record types and needs separate compatibility per record type within the topic |

Example for topic `orders.events`:

- Default key subject: `orders.events-key`.
- Default value subject: `orders.events-value`.

If a topic contains multiple event types such as `OrderPlaced` and `OrderCancelled`, using a single shared value subject may force them to share one schema/compatibility lineage. When multiple record types are needed, you can choose another strategy or split topics by event type. This decision affects schema evolution capabilities and contract management.

The naming strategy must be aligned between producers and schema registration workflows. If CI registers a schema under one subject while the runtime producer uses a different strategy, build-time compatibility checks may not reflect the schema actually registered by the serializer.

## 5. What Does a Schema Registry-Integrated Serializer Do?

A serializer typically performs these steps:

1. Receives a Java object or schema-backed record.
2. Determines the subject according to the naming strategy.
3. Looks up an existing registered schema or registers a new schema per configuration.
4. Obtains the schema ID from the Registry.
5. Serializes the object into a byte payload according to the format.
6. Wraps the schema ID together with the payload in the serializer's wire format.
7. Returns the byte array to the Kafka producer to send to the broker.

In the common Confluent wire format for Avro and JSON Schema, payloads usually start with a magic byte, followed by a 4-byte schema ID, and then the serialized data. Protobuf includes additional message index information in the framing to identify the message type inside the schema file. This is framing specific to that serializer/Registry, not a mandatory record format of the Apache Kafka protocol.

Conceptual illustration:

```text
+----------------+----------------------+--------------------------+
| Magic byte     | Schema ID            | Serialized payload       |
| 1 byte         | 4 bytes              | Avro/JSON/... bytes      |
+----------------+----------------------+--------------------------+
```

The Kafka broker stores the entire byte array as the record value. The broker does not need to understand the schema ID to append the record. The consumer deserializer receives the byte array, reads the framing, extracts the schema ID, checks its cache or calls the Registry, and deserializes it into an object.

Do not manually strip or construct framing unless implementing a serializer fully compatible with the chosen format. Formats and framing can differ across vendors; do not treat the Confluent wire format as a universal standard for every Schema Registry.

## 6. Deserializers and Schema Caching

The deserializer reads the schema ID from the payload and fetches the corresponding schema from the Registry. To avoid calling the Registry for every record, serializers/deserializers typically cache schemas by ID and cache subject/version info. Once a schema is cached, subsequent records can be deserialized without extra network requests.

Situations that can cause deserialization to fail:

- The consumer cannot reach Schema Registry and the schema ID is not yet cached.
- The schema ID does not exist in the Registry configured for the consumer.
- The producer used a different wire format or serializer than the deserializer.
- The consumer classpath lacks generated classes or the appropriate Protobuf/Avro runtime.
- The payload is corrupted, truncated, or improperly framed.
- The schema parses, but the application cannot handle the business values.

Schema Registry is therefore a runtime dependency of producers/consumers whenever uncached schemas must be looked up. Deploy the Registry with appropriate availability, configure client timeouts/retries, and test behavior when the Registry is temporarily unreachable.

## 7. Common Schema Formats

| Format | Characteristics | Notes |
|---|---|---|
| Apache Avro | Explicit schemas, compact binary encoding, strong schema evolution | Often used with Avro records and generated `SpecificRecord` or `GenericRecord` |
| Protocol Buffers (Protobuf) | Explicit messages/types, strong code generation, multi-language friendly | `.proto` schemas; field numbers must be kept stable; never reuse deleted field numbers |
| JSON Schema | Describes JSON structure with schemas, human-readable and JSON-system friendly | Compatibility depends on dialect, rules, and how the serializer/Registry interprets schemas |

No single format is best for every system. Choose based on language ecosystem, performance requirements, readability/debugging needs, code generation, and data evolution workflows. Regardless of format, align serializers/deserializers and compatibility policies across services.

## 8. What Is Schema Compatibility?

A compatibility policy checks whether a new schema can work with data produced by older schemas in a defined direction. Common modes:

| Mode | Compatibility Direction | Question Answered |
|---|---|---|
| `BACKWARD` | Consumers using the new schema read old data | Can a new reader read records written with the previous schema? |
| `FORWARD` | Consumers using the old schema read new data | Can an old reader read records written with the new schema? |
| `FULL` | Both backward and forward | Are both directions satisfied per the format's rules? |
| `NONE` | No compatibility check | Allows schema registration without applying compatibility checks |

The `BACKWARD_TRANSITIVE`, `FORWARD_TRANSITIVE`, and `FULL_TRANSITIVE` variants check the new schema against multiple prior versions in the subject rather than only the most recent version. Comparison details depend on the format and Registry implementation.

### Why Does Transitive Matter?

Suppose a schema evolves through V1 → V2 → V3. V3 might be compatible with V2 yet incompatible with V1. If the policy only checks against the latest version, the Registry might accept V3 even though a very old consumer is still reading V1 data. Transitive policies catch this by checking against the entire version history in the corresponding mode.

Do not pick `FULL_TRANSITIVE` mechanically. Overly strict policies can block valid changes; overly loose policies can break old consumers. Know the lifespan of old consumers, topic retention, replay capabilities, and rollout strategies.

## 9. Avro Schema Evolution Example

Suppose V1 has this schema:

```json
{
  "type": "record",
  "name": "Order",
  "namespace": "com.example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "long"}
  ]
}
```

V2 adds the `currency` field with a default:

```json
{
  "type": "record",
  "name": "Order",
  "namespace": "com.example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string", "default": "VND"}
  ]
}
```

In Avro, a default on a new field lets a reader using schema V2 read old records written under V1 that lack `currency`. This is a classic example of backward-compatible evolution.

If a new field is added without a default, a V2 reader may fail to construct that field when reading V1 records. When changing a field's type or renaming it, check compatibility against Avro resolution rules and the actual policy rather than guessing from field names alone.

### Practical Rules for Avro

- New fields should usually have a default if new readers must read old data.
- Do not change the meaning of an existing field without versioning the business contract.
- When renaming a field, consider aliases and verify compatibility.
- When removing a field, determine whether old consumers still read new data.
- Never reuse an old field name/meaning for different data.

## 10. Protobuf and JSON Schema Examples

### Protobuf

```proto
syntax = "proto3";

package com.example.orders;

message OrderEvent {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;
}
```

In Protobuf, field numbers serve as identifiers on the wire format. When deleting a field, mark the used field number and name as `reserved` to prevent reuse:

```proto
message OrderEvent {
  reserved 2;
  reserved "amount_minor";

  string order_id = 1;
  string currency = 3;
}
```

Never reuse published field numbers. Changing types also requires checking wire compatibility; some types share the same wire type yet still alter meaning or cause data loss.

### JSON Schema

JSON Schema describes JSON properties, types, required fields, and constraints. Condensed example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "orderId": {"type": "string"},
    "amount": {"type": "integer", "minimum": 0},
    "currency": {"type": "string", "default": "VND"}
  },
  "required": ["orderId", "amount"]
}
```

Do not assume the `default` keyword automatically populates payload values in every JSON Schema serializer. In JSON Schema, `default` is typically an annotation; value-filling behavior depends on the application/validator. Distinguish schema validation from serializer field-population mechanisms.

## 11. Integrating Kafka Java Producer with Avro and Schema Registry

With Confluent serializers, the producer must declare the serializer and Registry address. Configuration example:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        KafkaAvroSerializer.class.getName());
props.put("schema.registry.url", "http://localhost:8081");
```

Example creating a `GenericRecord`:

```java
Schema schema = new Schema.Parser().parse("""
    {
      "type":"record",
      "name":"Order",
      "namespace":"com.example.events",
      "fields":[
        {"name":"orderId","type":"string"},
        {"name":"amount","type":"long"},
        {"name":"currency","type":"string","default":"VND"}
      ]
    }
    """);

GenericRecord order = new GenericData.Record(schema);
order.put("orderId", "ORD-2048");
order.put("amount", 1_250_000L);
order.put("currency", "VND");

ProducerRecord<String, GenericRecord> record =
        new ProducerRecord<>("orders.events", "ORD-2048", order);
producer.send(record);
```

This snippet is illustrative; add Avro and Confluent Kafka Avro Serializer dependencies compatible with your project's Kafka client version, along with full imports and `KafkaProducer` lifecycle management. When configured for automatic schema registration, the serializer can register the schema under the appropriate subject if it does not exist and Registry permissions allow it.

In production, consider disabling runtime auto-registration and registering schemas via CI/CD before deploying producers. This enables schema review, compatibility checks, and restricts contract modification rights in live environments.

## 12. Java Consumer Reading Avro Records

The consumer needs the matching deserializer and the same Registry address:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        KafkaAvroDeserializer.class.getName());
props.put("schema.registry.url", "http://localhost:8081");
props.put("specific.avro.reader", false);
```

With `specific.avro.reader=false`, the consumer typically receives `GenericRecord`. If using generated Avro classes and wanting `SpecificRecord`, enable `specific.avro.reader=true` and ensure the corresponding classes are on the classpath.

The deserializer uses the schema ID in the payload to fetch the schema. Cached schemas can still be used during brief Registry outages, but uncached new schemas may fail to deserialize if the Registry is unreachable. Therefore, do not treat the Registry as a build-time-only dependency.

## 13. Spring Kafka and Spring Boot

With Spring Boot, the producer can configure the Confluent Avro serializer as follows:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    properties:
      schema.registry.url: http://localhost:8081
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: io.confluent.kafka.serializers.KafkaAvroSerializer
```

Corresponding consumer:

```yaml
spring:
  kafka:
    consumer:
      group-id: order-projection
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: io.confluent.kafka.serializers.KafkaAvroDeserializer
      properties:
        specific.avro.reader: false
    properties:
      schema.registry.url: http://localhost:8081
```

Property names, inheritance of `spring.kafka.properties`, and serializer classes depend on Spring Boot/Spring Kafka and Confluent serializer versions. Verify actual configuration when a project uses multiple distinct `ProducerFactory` or `ConsumerFactory` beans.

Confluent serializer dependencies are not necessarily managed by the Spring Boot BOM. Pick artifact versions compatible with your Kafka client and Avro runtime; do not mix arbitrary Confluent serializer versions within the same application.

## 14. Compatibility Policies and Schema Registration Workflow

Schema Registry usually supports configuring compatibility at the global or subject level. Development workflows should:

1. Change schemas in source control alongside producer/consumer code.
2. Run syntax/schema lint checks.
3. Submit the new schema to a test Registry or compatibility check API.
4. Identify the exact subject and naming strategy.
5. Check backward/forward/transitive compatibility according to actual consumer lifecycles.
6. Run contract tests with sample data from old and new versions.
7. Register the schema in the production Registry via a controlled pipeline.
8. Deploy consumers capable of reading old/new data first or via an expand-contract strategy.
9. Deploy producers to start emitting the new schema.
10. Remove old fields/consumers only after migration and required replay windows have elapsed.

For example, Confluent Schema Registry's compatibility check API has a per-subject endpoint; exact request syntax should be verified against your Registry version. Vendor CLI/tools can check this in pipelines rather than letting production services modify schemas ad hoc on startup.

### Expand-Contract

A common safe strategy is:

- **Expand:** add new fields compatibly; upgrade consumers to understand both old and new data.
- **Migrate:** producers start emitting the new fields; monitor consumers and data.
- **Contract:** remove old fields only once all consumers have migrated and old data replay is no longer needed.

Compatibility checks do not replace rollout strategies. A schema accepted by the Registry can still break an application if consumer business logic depends on old fields or inappropriate defaults.

## 15. Schema Registry Does Not Validate Every Record at the Broker

A common misconception is that registering a schema in the Registry makes Kafka brokers automatically reject non-conforming records. With standard serializer integrations, validation/serialization happens in the producer client:

- The producer serializer checks the object against the schema and serializes it.
- The Kafka broker receives a byte array and stores the record.
- The consumer deserializer decodes according to the schema ID.

If a producer uses `ByteArraySerializer` or a custom serializer and sends malformed JSON, the broker will usually still store those bytes as long as the request satisfies protocol limits. The Registry does not automatically intercept every `ProduceRequest` to parse payloads.

Some platforms/versions or add-ons may offer broker-side schema validation, rule enforcement, or integrated policies. These are dedicated features that must be configured and verified; never assume a basic Apache Kafka broker performs payload validation simply because Schema Registry exists in the architecture.

To enforce contracts at system boundaries, combine:

- Granting topic write permissions only to managed producer services.
- Using standard serializers and disabling arbitrary ones.
- CI compatibility checks and contract tests.
- Schema validation at API ingress or inside the producer application.
- Broker-side validation if supported by your platform and tested.
- Monitoring deserialization failures and invalid schema IDs on consumers.

## 16. Schema Registry and Kafka Have Separate Operational Lifecycles

Schema Registry is an important dependency, but it does not store event log data. Operate it as an independent service:

- **Availability:** deploy multiple instances per supported architecture, with health checks and load balancing.
- **Persistence:** protect the Registry's backing store/metadata per vendor guidelines; never wipe the store to fix temporary issues.
- **Security:** configure TLS, authentication, and authorization for producers/consumers/CI.
- **Network:** allow required services to access the Registry; brokers do not necessarily need Registry access in the client-side serializer model.
- **Compatibility policies:** manage policies explicitly per subject and environment.
- **Backup/restore:** back up metadata/schemas and test recovery.
- **Monitoring:** track API latency, error rates, registration failures, storage, and cache behavior.
- **Environment separation:** manage dev/test/prod schemas deliberately; do not assume schema IDs are identical across different Registries.

If the Registry is temporarily unreachable, producers may continue serializing with cached schemas depending on serializer/configuration, though registering new schemas may fail. Consumers can deserialize records with cached schema IDs, while records with unknown schema IDs may fail. Exact behavior depends on the client and cache; test Registry-unavailable scenarios.

## 17. What Schema Registry Does Not Solve

Schema Registry controls structure and partial compatibility, but does not automatically guarantee:

- That business meanings of fields are accurate.
- That producers send accurate values or units.
- That events are delivered in the right order.
- That event IDs are unique or consumers never process duplicates.
- That consumers process side effects exactly-once.
- That topics have proper replication factors/retention.
- That sensitive data is encrypted or hidden from unauthorized readers.
- That old consumers were upgraded before producers changed contracts.

Those requirements demand separate data governance, application validation, Kafka configuration, security policies, and release workflows.

## 18. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Producer reports unable to connect to Schema Registry | URL, DNS, TLS, authentication, or Registry unavailable | Check URL, certificates, credentials, and Registry health |
| New schema registration rejected | Violates subject compatibility policy | Inspect compatibility error details, adjust schema or rollout strategy |
| Consumer reports schema ID does not exist | Producer and consumer point to different Registries, ID not replicated/migrated, or bad payload framing | Verify Registry context, schema ID, and record source |
| Consumer cannot deserialize old records | Incompatible generated classes/runtime or failed schema resolution | Check schema version, Avro/Protobuf runtime, and classpath |
| Producer sends bad JSON yet broker accepts it | Broker only accepts bytes; serializer does not validate against schema | Enforce standard serializers or ingress/broker validation features if available |
| CI passes but runtime registers under a different subject | Naming strategy mismatch between CI and serializer | Align subject naming strategies and contract tests |
| Schema version differs from schema ID | Confusing version within a subject with global schema ID | Query subject/version and schema ID separately |
| Field changed without compatibility error | Structural change is valid, but business meaning changed | Review semantic contract; version the event or add a new field |
| Registry outage breaks consumers reading new records | Schema ID not yet cached | Restore Registry, inspect caching and retry/deserializer behavior |
| Multiple record types sharing a subject are hard to evolve | Naming strategy unsuited to multi-type topic | Choose a fitting strategy or split topics/subjects per contract |

## 19. Production Schema Registry Design Checklist

- Choose Avro, Protobuf, or JSON Schema based on ecosystem and data requirements.
- Standardize subject naming strategy between runtime and CI.
- Select compatibility mode based on consumer longevity, retention, and replay horizon.
- Consider transitive compatibility when old consumers may read data from many versions back.
- Store schemas alongside source code and review changes like API contracts.
- Validate new schemas in CI before deployment.
- Deploy compatible consumers before producers emit new schemas when necessary.
- Use matching serializers/deserializers and keep dependency versions consistent.
- Configure Registry URL, TLS, authentication, and authorization.
- Separate schema registration permissions from produce/consume permissions where appropriate.
- Do not rely on the assumption that brokers validate payloads automatically.
- Test Registry unavailable, unknown schema ID, and schema cache miss scenarios.
- Monitor compatibility failures, registration errors, and deserialization failures.
- Back up Registry metadata and maintain a recovery procedure.
- Document semantic contracts: units, timezones, nullability, keys, ordering, and field meanings.

## 20. Takeaways

Kafka is responsible for storing and streaming byte records by topic, partition, and offset. Schema Registry manages schemas, subjects, versions, schema IDs, and compatibility policies so producers/consumers can serialize/deserialize data under a unified contract. Serializers typically register or look up schemas and attach schema IDs to payloads; brokers store bytes and do not parse schemas by default.

Compatibility modes such as `BACKWARD`, `FORWARD`, `FULL`, and their transitive variants help govern structural evolution, though they do not guarantee business semantics or application rollouts are always right. Standardize naming strategies, validate schemas in CI, deploy consumers/producers with compatible strategies, and operate the Registry as a separate service. A clear boundary between Kafka, Schema Registry, and applications allows event-streaming systems to evolve data contracts safely without overloading brokers beyond their design.
