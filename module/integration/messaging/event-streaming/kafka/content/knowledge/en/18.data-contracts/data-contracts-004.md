# Schema IDs, Subjects, and Schema Registration Conventions

In a Kafka system with multiple producers and consumers, all parties must agree on the structure of keys and values. A producer might add a field, change a data type, or publish a new event type while several consumer versions are still running. If each application alters payloads without shared conventions, compatibility failures often surface only when an old consumer receives new data.

Schema Registry helps manage schemas, versions, and compatibility rules for exchanged data. To use it properly, distinguish three concepts: **schema ID** identifies a registered schema, **subject** defines the scope for management and compatibility checks, and **version** numbers each schema registration within a subject. These three concepts are related but not interchangeable.

## 1. Where Does Schema Registry Fit in Kafka Architecture?

Schema Registry is a data contract management service, usually deployed alongside Kafka. It stores schema definitions, subjects, versions, and compatibility policies, and allows serializers/deserializers to look up schemas. Kafka brokers still store records in topics; brokers do not automatically understand or validate schema contents in every record.

Basic flow:

1. The development team defines a schema for an event or message.
2. The schema is registered under a subject in Schema Registry and checked against the subject's compatibility policy.
3. The producer uses a compatible serializer to obtain the schema ID and encode the record.
4. The record is written to the Kafka topic with the serialized key/value.
5. The consumer uses a deserializer to read the schema ID from the payload, fetch the corresponding schema from the registry or cache, and decode the data.

```mermaid
flowchart LR
    S[Schema in source control] --> R[CI checks compatibility]
    R -->|Valid| SR[Schema Registry]
    P[Producer] --> SER[Serializer]
    SR <--> SER
    SER -->|Record with schema ID| K[Kafka topic]
    K --> DES[Deserializer]
    SR <--> DES
    DES --> C[Consumer]
```

Schema Registry does not replace Kafka, does not store business messages, and does not automatically ensure every producer obeys the schema. Producers must use appropriate serializers or dedicated validation mechanisms. An application that serializes JSON manually and sends raw bytes can still write contract-violating payloads to a topic.

The examples below use the common concepts and wire format of Confluent Schema Registry. Other registries may support compatible APIs, though details regarding IDs, wire formats, subject strategies, and serializer configurations can differ. Do not assume schema IDs or byte formats are universal across all implementations.

## 2. Distinguishing Schema ID, Subject, and Version

Suppose topic `orders` holds `OrderCreated` events. An Avro schema is first registered under subject `orders-value`, then updated when adding a `source` field.

| Concept | Meaning | Example |
|---|---|---|
| Schema | Definition of record structure and data types | Avro record `com.example.OrderCreated` |
| Subject | Scope name the registry uses to manage schemas and check compatibility | `orders-value` |
| Version | Sequential number of a schema registered within a subject | Version `1`, `2` |
| Schema ID | ID assigned by the registry for serializers/deserializers to look up a schema | ID `42` |

### Schema ID

A schema ID is an identifier attached to serialized data so the deserializer knows which schema to load. In Confluent Schema Registry, IDs are assigned within the corresponding registry/context scope and are not the subject's version number. The same schema definition can be used across multiple subjects; the registry may reuse the ID for an identical schema. Therefore, never use a schema ID to infer a subject or evolution order.

A schema ID is also not an event, topic, partition, or record ID. Many different records can share the same schema ID, and a single schema ID can appear across multiple topics if those topics use the same schema definition.

### Subject

A subject is the scope for registering schemas and applying compatibility policies. One subject can have multiple versions. Subject names are usually generated automatically from the topic and data type, though this can be changed via the subject naming strategy.

Keys and values are independent contracts. With the default naming strategy, topic `orders` typically has two subjects:

- `orders-key` manages the schema of the record key.
- `orders-value` manages the schema of the record value.

If the key uses a plain string serializer, registering a key schema is unnecessary; a key subject only appears when an application uses a schema-backed serializer for keys.

### Version

A version is a sequential number within a single subject. For example, `orders-value` has versions 1, 2, and 3. Version 2 of this subject does not necessarily correspond to version 2 of another subject. Even if the same schema is registered across multiple subjects, each subject maintains its own version history.

A concrete way to inspect Confluent Schema Registry is to list versions of a subject or look up a schema by ID. Common API examples:

```text
GET /subjects/orders-value/versions
GET /subjects/orders-value/versions/2
GET /schemas/ids/42
```

Querying by subject/version returns details of a registration within that subject. Querying by ID returns the schema corresponding to that ID. When investigating a record, capture the topic, key/value, subject strategy, and schema ID; looking at the ID alone is not enough to know which compatibility policy was applied.

## 3. How Does a Schema ID Appear in a Kafka Record?

With the common wire format of Confluent serializers, payloads begin with a magic byte, followed by a 4-byte schema ID, and then the serialized data. For Avro, what follows the ID is Avro binary data. For Protobuf, the serializer also includes message index info before the message bytes to identify the message type within the schema file.

```text
+----------------+----------------------+---------------------------+
| Magic byte     | Schema ID             | Serialized payload        |
| 1 byte         | 4 bytes               | Format-dependent          |
+----------------+----------------------+---------------------------+
```

The deserializer reads the ID and looks up the schema in the registry. Clients typically cache looked-up schemas to avoid calling the registry for every record. If the registry is temporarily unavailable while a schema is cached, some operations can continue; uncached schemas may fail to decode until the registry becomes reachable again.

The schema ID resides inside the key or value bytes per the corresponding serializer, not in default Kafka headers and not in offset metadata. Some serializers/formats have optional mechanisms, so verify the actual wire format before inspecting raw bytes.

Do not manually strip the first 5 bytes and assume the remainder is JSON. The payload may be Avro binary or Protobuf, not text. Use the proper deserializer or Schema Registry-aware tools to read records.

## 4. Subject Naming Strategies and Choosing a Subject

The subject naming strategy determines how a serializer constructs the subject name. With Confluent serializers, three common strategies are:

| Strategy | Subject Name | When Suitable |
|---|---|---|
| `TopicNameStrategy` | `<topic>-key` or `<topic>-value` | Each topic has its own key/value contract; this is the common default |
| `RecordNameStrategy` | Fully qualified record name, e.g. `com.example.OrderCreated` | The same record type is used across multiple topics and shares a compatibility boundary by record type |
| `TopicRecordNameStrategy` | `<topic>-<record-name>` | Distinguishes record types per topic when a single topic can hold multiple record types |

### TopicNameStrategy

With `TopicNameStrategy`, every value record in topic `orders` is checked under subject `orders-value`, regardless of the Avro record name. This fits when a topic represents a single stable contract. If a topic holds multiple different record types with separate evolution histories, a shared subject can make compatibility policies hard to enforce.

### RecordNameStrategy

With `RecordNameStrategy`, the subject is based on the fully qualified record name. The same `com.example.OrderCreated` record sent to multiple topics shares the same subject. This allows sharing schemas and compatibility policies for the same record type across multiple streams, though schema changes also affect every topic using that record.

### TopicRecordNameStrategy

With `TopicRecordNameStrategy`, the subject combines the topic name and record name, for example `orders-com.example.OrderCreated`. A single topic can hold multiple event types, each with its own compatibility history within that topic.

No single strategy fits every system. Choose based on the contract boundary your organization wants to manage: per topic, per record type system-wide, or per record type within each topic. Subject strategy is part of the contract; changing strategies after data already exists can make serializers look up a different subject and start a separate compatibility history. Plan a migration rather than changing configurations arbitrarily.

## 5. Compatibility Policies Control Schema Changes

Schema Registry can reject a new schema registration if it violates the policy active on the subject. The goal is to catch changes that could prevent producers or consumers on other versions from reading data.

Common policies:

| Policy | General Meaning |
|---|---|
| `BACKWARD` | New schema can read data written with the most recent prior schema |
| `BACKWARD_TRANSITIVE` | New schema can read data from all prior versions in the subject |
| `FORWARD` | Consumers using the prior schema can read data written with the new schema |
| `FORWARD_TRANSITIVE` | Forward condition must hold across all prior versions |
| `FULL` | Guarantees both backward and forward with the most recent prior version |
| `FULL_TRANSITIVE` | Guarantees both backward and forward across all prior versions |
| `NONE` | No automatic compatibility checks applied |

These definitions describe compatibility directions at the reader/writer level. Exact outcomes also depend on the schema format and serializer/registry rules. "Transitive" means checking against the entire prior version history rather than only the most recent version. `NONE` does not mean a schema is safe; it merely disables the compatibility guardrail.

Rollout examples:

- With backward compatibility, deploy new consumers first so they can read old data; then new producers start writing the new schema.
- With forward compatibility, deploy new producers first if old consumers can read the new data; then deploy new consumers.
- With full compatibility, the new schema must support both directions for greater rollout flexibility.

When a system retains data long-term and may replay from months back, transitive checks are often more important than checking only the latest version. A schema compatible with the current version might still fail to read very old data in the topic or archive.

## 6. Schema Evolution Rules by Format

Compatibility policies do not replace understanding the rules of each schema format.

### Avro

Avro distinguishes between writer schemas and reader schemas. When a consumer reads a record, the writer schema describes the written data; the reader schema describes the structure the application wants to receive. Default values in the reader schema can be supplied when old data lacks a new field.

Initial schema example:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "double"}
  ]
}
```

When adding `source` backward-compatibly, a default can be provided:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "double"},
    {"name": "source", "type": ["null", "string"], "default": null}
  ]
}
```

A consumer using the new schema can read old records lacking `source` and receive the default value. Adding a required field without a default can prevent the new reader schema from reading old records.

### Protobuf

Protobuf uses field numbers in its wire format. When changing schemas, never reuse deleted field numbers because old data could be misinterpreted as the new field. Declare `reserved` for removed field numbers and names:

```protobuf
message OrderCreated {
  string order_id = 1;
  double amount = 2;

  reserved 3;
  reserved "legacy_source";

  string source = 4;
}
```

Protobuf compatibility rules also depend on wire types, cardinality, enums, and generated client code. Do not change a field type just because two types look similar in a programming language. Check compatibility with the registry and test against old messages before releasing.

### JSON Schema

JSON Schema describes JSON structure using `type`, `properties`, `required`, `additionalProperties`, and other constraints. For example, adding an optional property is generally less risky than adding a required property that old producers/consumers do not send. However, `additionalProperties: false`, enum changes, or tightened constraints can make previously valid data invalid.

Compatibility depends on the dialect, registry settings, and how validators interpret schemas. Use the actual validator/registry in your pipeline and test representative payloads from both old and new versions.

## 7. Schema Registration Conventions

A registration workflow should define the subject, format, compatibility policy, and schema ownership upfront. Do not let each application invent subjects arbitrarily without platform team conventions.

A common workflow:

1. Keep schemas in source control alongside producer/consumer source code or in a shared contract repository.
2. Choose the schema format and subject naming strategy.
3. Define compatibility policies at the global level or with explicit subject overrides.
4. Run syntax, lint, and compatibility checks in CI before merging/releasing.
5. Register the new schema under the subject after checks pass.
6. Configure producers to use the registered schema and corresponding serializer.
7. Deploy consumers in the rollout order matching the compatibility direction.
8. Monitor serialization/deserialization errors and compatibility when replaying old data.

In Confluent Schema Registry, registering a schema via the REST API typically submits the schema to a specific subject. Example request:

```http
POST /subjects/orders-value/versions
Content-Type: application/vnd.schemaregistry.v1+json

{
  "schemaType": "AVRO",
  "schema": "{\"type\":\"record\",\"name\":\"OrderCreated\",\"namespace\":\"com.example.events\",\"fields\":[{\"name\":\"orderId\",\"type\":\"string\"}]}"
}
```

If the schema violates the compatibility policy, the registry rejects registration. If registration succeeds, the response returns the schema ID. To pre-check without creating a new version, use the compatibility check endpoint provided by the registry. Verify exact endpoints and permissions against your deployed registry version.

### Who Is Allowed to Register Schemas?

In development environments, auto-registration can be convenient. In production, it is usually better for CI/CD or a contract governance team to register schemas after verification; runtime applications only use approved schemas. This prevents a new instance from unexpectedly creating subjects/versions.

With Confluent serializers, `auto.register.schemas` controls whether the serializer automatically registers missing schemas. Set it to `false` when deployment pipelines pre-register schemas. The schema sent by the application must then match one recognized by the registry under that subject; otherwise serialization may fail. Settings like `use.latest.version` alter how the serializer selects schemas and should be used deliberately and tested.

## 8. Java and Spring Kafka Configuration

Example Spring Boot producer configuration using the Avro serializer:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: io.confluent.kafka.serializers.KafkaAvroSerializer
      properties:
        schema.registry.url: http://localhost:8081
        auto.register.schemas: false
        value.subject.name.strategy: io.confluent.kafka.serializers.subject.TopicNameStrategy
```

Corresponding consumer using the Avro deserializer:

```yaml
spring:
  kafka:
    consumer:
      group-id: order-projection
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: io.confluent.kafka.serializers.KafkaAvroDeserializer
      properties:
        schema.registry.url: http://localhost:8081
        specific.avro.reader: true
```

`specific.avro.reader=true` instructs the deserializer to return generated `SpecificRecord` instances if the application has the matching Avro classes. If using `GenericRecord`, configuration and received data types will differ. Confluent serializer/deserializer dependencies must be included in the build, and their versions must be compatible with the project's Kafka client/Spring Kafka.

If keys also use Avro or Protobuf, configure the corresponding key serializer/deserializer and set `key.subject.name.strategy` separately if needed. Key and value subjects must be registered independently under their respective strategies.

In production environments, Schema Registry usually requires authentication and TLS. Do not hardcode credentials in committed YAML files; use a secret manager or environment variables and apply least-privilege permissions for producers/consumers. Runtime producers may only need read access to registered schemas if the registry supports granular ACLs; schema registration pipelines need write access.

## 9. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Schema registration rejected | New schema is incompatible with the subject's policy | Check subject, policy, and diff between versions; run compatibility check |
| Serializer reports schema not found | Schema not registered or auto-registration disabled | Check subject naming strategy, schema, and registration status |
| Consumer fails to fetch schema by ID | Registry unreachable, wrong URL/auth, or ID missing in active registry/context | Check URL, permissions, context, cache, and schema ID from payload |
| Producer and consumer pick different subjects | Inconsistent naming strategy or topic/key-value mapping | Compare both sides' serializer configs and actual subjects |
| Consumer fails reading old records | New schema incompatible or old data lacks required schema | Check ID, subject/version, compatibility policy, and replay support |
| Runtime unexpectedly creates versions | `auto.register.schemas` is enabled | Disable auto-registration in production and move registration to CI/CD |

When investigating, record the topic, partition, offset, key/value, schema ID, serializer/deserializer version, and subject naming strategy. Avoid logging raw payloads if they contain sensitive data; logging the schema ID and metadata is usually enough to start looking up the issue.

## 10. Governance and Operational Conventions

A practical set of conventions should standardize:

- Topic names and event owners, e.g., `orders` owned by Order Service.
- Chosen schema format per stream: Avro, Protobuf, or JSON Schema.
- Subject naming strategy applied to keys/values; avoid arbitrary changes across services.
- Compatibility policy at the global level and subject overrides.
- Versioning rules: versions are managed by the registry; do not embed subject version numbers as schema IDs.
- CI/CD workflows for schema review, compatibility checks, registration, and release.
- Auto-registration policies across local, test, staging, and production.
- Registry read/write permissions, TLS, credentials, and schema change auditing.
- Data retention and accessibility of old schemas when replay is needed.

Do not delete old schemas simply because producers have moved to a new version. Historical records in Kafka may still require old schemas to be read. Deleting subjects or schemas must follow your organization's retention policies, migration procedures, and data recovery requirements.

Schema IDs help deserializers locate the right schema definition; subjects define management and compatibility boundaries; versions record schema history within a subject. By choosing suitable naming strategies, setting compatibility policies deliberately, and placing schema registration inside controlled pipelines, producers and consumers can evolve independently while preserving data contracts for both live Kafka streams and historical data.
