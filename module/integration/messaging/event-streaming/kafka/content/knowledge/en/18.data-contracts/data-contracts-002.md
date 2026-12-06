# Serializers, Deserializers, and Cross-Language Compatibility

## Lesson Objectives

Kafka transmits and stores records as bytes. A producer must convert keys/values from application data types into bytes using a serializer; a consumer must decode bytes back into data types the application understands using a deserializer. When multiple services written in Java, Python, Go, or .NET exchange events, all parties must agree on the wire format and data contract. Being able to read the same bytes is not enough to guarantee that two applications interpret the same business meaning.

This lesson covers the role of serializers/deserializers, how to choose JSON, Avro, Protobuf, or JSON Schema, how to use Schema Registry to manage schemas and check compatibility, and versioning rules so producers and consumers can deploy independently without breaking data flows.

After this lesson, you will be able to:

- Describe the serialize and deserialize flow of a Kafka producer/consumer.
- Distinguish between wire format, schema, and data contract.
- Choose a suitable format for multi-language systems.
- Configure serializers/deserializers in the Kafka Java client and Spring Kafka.
- Explain Schema Registry, subjects, schema versions, and schema IDs.
- Distinguish backward, forward, full, and transitive compatibility modes.
- Safely evolve schemas for Avro, Protobuf, and JSON Schema.
- Test contracts between producers and consumers across multiple languages.

## 1. Where Do Serializers and Deserializers Fit in Kafka?

Applications work with objects or language-specific data types. Kafka brokers do not understand Java objects, Python classes, or Go structs. Producers serialize keys and values into bytes before sending; consumers deserialize bytes after fetching.

~~~mermaid
flowchart LR
    A[Java / Python / Go object] --> B[Serializer]
    B --> C[Key bytes + Value bytes]
    C --> D[Kafka broker]
    D --> E[Key bytes + Value bytes]
    E --> F[Deserializer]
    F --> G[Consumer object]
~~~

For example, a producer has an `OrderCreated` object. The serializer converts the object into bytes according to an agreed format. Kafka stores and replicates those bytes. The consumer uses a matching deserializer to read them back into an object or data structure.

Each component has distinct responsibilities:

| Component | Responsibility |
|---|---|
| Serializer | Converts key/value into bytes before sending |
| Deserializer | Converts bytes into application data types |
| Schema | Describes the structure and types of data |
| Schema Registry | Stores schemas, manages versions/subjects, and checks compatibility |
| Kafka broker | Stores, replicates, and distributes byte records |
| Data contract | Defines structure, semantics, compatibility rules, and event usage |

Kafka brokers normally do not deserialize payloads to validate business logic. If an organization enables broker-side schema ID validation or an additional validation mechanism, that is a separately configured feature; do not assume every broker validates schemas.

## 2. Wire Format, Schema, and Data Contract

These three concepts are related but not interchangeable:

- Wire format determines how bytes are encoded and transmitted over Kafka.
- Schema describes fields, data types, nested structures, and read/write rules.
- Data contract encompasses the schema along with business meaning, units of measure, timezones, nullability, versioning rules, ownership, and processing expectations.

For example, two services may both read a numeric `amount` field yet interpret it differently: one treats it as Vietnamese Dong, while the other treats it as cents/subunits. The schema types match, yet the data contract is still broken.

An event contract should specify at least:

| Element | Example |
|---|---|
| Event type | OrderCreated |
| Event identity | Unique, stable eventId |
| Aggregate key | orderId |
| Event time | occurredAt in UTC |
| Amount | Decimal with explicit currency |
| Optional fields | source may be absent |
| Versioning | Schema subject and compatibility mode |
| Semantics | Event indicates an order was just created, not its current state |

Do not use a Java class name as the sole contract. Class names, packages, and decimal/date representations in one language do not necessarily map directly to types in another language.

## 3. Choosing a Data Format

Common formats:

| Format | Representation | Strengths | Considerations |
|---|---|---|---|
| JSON | Structured text | Human-readable, ubiquitous, broad multi-language support | Payloads are usually larger than binary; types and schemas must be managed explicitly |
| Avro | Schema-driven binary encoding | Compact, supports schema evolution and reader/writer schemas | Requires schemas to decode; typically used with Schema Registry |
| Protobuf | Binary messages by field number | Efficient, clear contracts, multi-language support | Must carefully manage field numbers and reserved tags |
| JSON Schema | JSON described by a schema | Keeps JSON readability with schema validation | Compatibility rules depend on the schema and validator configuration |

Do not use Java native serialization (`ObjectOutputStream`) as a wire contract for topics shared across multiple languages. This format depends on Java classes, packages, and runtime details, is hard to interoperate with Python/Go/.NET, and carries risks when deserializing untrusted data. Choose a language-independent format such as JSON, Avro, or Protobuf.

### 3.1. When to Use JSON?

JSON is suitable when:

- Payloads need to be easily readable during debugging.
- Integrating systems already support JSON.
- Traffic volume and payload size are not primary constraints.
- The development team has its own schema verification workflow.

Simply using `StringSerializer`/`StringDeserializer` does not create a data contract. Producers and consumers must still agree on fields, types, timezones, UTF-8 encoding, null/missing semantics, and how unknown fields are handled.

### 3.2. When to Use Avro?

Avro is suitable when:

- Multiple producers/consumers share event schemas.
- Compact binary payloads are desired.
- Centralized schema evolution checks are needed.
- Multiple languages need to use the same schemas.

Avro has a writer schema and a reader schema. The consumer uses its reader schema to interpret data written with the writer schema; Avro resolution applies compatibility rules between the two schemas.

### 3.3. When to Use Protobuf?

Protobuf suits systems needing compact binary messages and code generation across multiple languages. Field numbers are part of the wire contract. When deleting a field, reserve its tag/name to avoid reusing old field numbers for different meanings.

### 3.4. When to Use JSON Schema?

JSON Schema is suitable when you want payloads to remain JSON while defining and versioning their structure. Pay attention to keywords like `required`, `type`, `enum`, and `additionalProperties`. A schema setting `additionalProperties=false` may reject new fields that old consumers do not yet know about.

## 4. Example Data Contract for OrderCreated

An event can be defined as follows:

~~~json
{
  "eventId": "evt-2026-000042",
  "eventType": "OrderCreated",
  "orderId": "order-42",
  "occurredAt": "2026-11-20T10:15:30Z",
  "amount": {
    "value": "125000.00",
    "currency": "VND"
  },
  "source": "checkout-web"
}
~~~

The contract should specify:

- `eventId` is a unique identifier that does not change on retries.
- `orderId` is the appropriate key to preserve event ordering per order.
- `occurredAt` uses ISO-8601 UTC; do not send local time without a timezone.
- `amount.value` is a decimal; do not use floating point for money.
- `amount.currency` uses an agreed currency code.
- `source` is an optional field if the producer lacks source information.

If a Java producer uses `BigDecimal`, Python uses `Decimal`, and Go uses a decimal library or decimal string, the contract remains consistent because the wire representation is defined independently of each language's internal type.

## 5. Avro Schemas and Schema Evolution

Example Avro schema for `OrderCreated`:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    { "name": "eventId", "type": "string" },
    { "name": "orderId", "type": "string" },
    {
      "name": "occurredAt",
      "type": { "type": "long", "logicalType": "timestamp-millis" }
    },
    {
      "name": "amount",
      "type": {
        "type": "bytes",
        "logicalType": "decimal",
        "precision": 12,
        "scale": 2
      }
    },
    { "name": "currency", "type": "string" },
    { "name": "source", "type": ["null", "string"], "default": null }
  ]
}
~~~

In this schema:

- `timestamp-millis` represents an instant in time as milliseconds since the epoch.
- `decimal` specifies precision and scale; each language needs serializers/deserializers that support logical types or perform explicit conversion.
- `source` is a nullable union with the `null` branch first and default `null`.

Do not infer meaning from Avro types alone. For example, `long` could be a counter, epoch milliseconds, or another quantity; logical types and the data contract clarify how to interpret it.

### 5.1. Writer Schema and Reader Schema

The producer writes records using the writer schema. The consumer decodes using its reader schema. If the two schemas are compatible, Avro can resolve differences such as a new field with a default or an old field no longer used by the reader.

For example, schema v1 has `eventId` and `orderId`. Schema v2 adds nullable `source` with default `null`. A consumer using v2 can read old v1 records because the reader schema supplies a default for the new field.

~~~mermaid
flowchart TD
    A[Producer using writer schema v1] --> B[Avro serializer]
    B --> C[Kafka record bytes + schema ID]
    C --> D[Consumer fetches writer schema v1]
    D --> E[Reader schema v2]
    E --> F[Avro schema resolution]
    F --> G[Object per schema v2]
~~~

### 5.2. Schema Changes Requiring Evaluation

| Change | Risk | Design Guidance |
|---|---|---|
| Add nullable field with default | Lower risk for new readers | Use valid defaults and check compatibility |
| Add required field without default | New readers may fail to read old records | Avoid or roll out in phases |
| Remove field | Old readers may still need the field | Evaluate both backward and forward compatibility |
| Change field type | May be incompatible | Check type promotions supported by the format |
| Rename field | May cause readers not to find the field | Use aliases if supported by the format and test thoroughly |
| Change business meaning while keeping same type | Schema checker may miss it | Create a new event/field or version the contract explicitly |

In Avro, adding a new field with a default usually supports backward compatibility because new readers can read old records. Removing a field can support backward compatibility because new readers ignore the old field, but forward compatibility depends on whether old readers can handle the missing field. Always verify the chosen compatibility direction.

## 6. Schema Registry, Subjects, and Schema IDs

Schema Registry stores schemas and versions, checks compatibility before registering new schemas, and provides schemas for serializers/deserializers to encode and decode records.

With the common Confluent wire format for Avro and JSON Schema, payloads begin with:

~~~text
byte 0: magic byte (0)
byte 1-4: schema ID (big-endian)
remaining bytes: encoded payload
~~~

With Protobuf, the section after the schema ID also includes message indexes to identify the message type within the schema file before the Protobuf payload. Exact wire format details must match the serializer/registry implementation and version in use.

The schema ID helps the deserializer look up the corresponding schema. It is neither the schema version nor the business event ID.

### 6.1. Subject Naming

A subject is the scope Schema Registry uses to manage versions and compatibility. The naming strategy must be standardized across producers, consumers, and languages.

Common strategies:

| Strategy | Typical Subject Created |
|---|---|
| TopicNameStrategy | orders-value or orders-key |
| RecordNameStrategy | Fully qualified record/type name |
| TopicRecordNameStrategy | Combination of topic and record/type |

`TopicNameStrategy` is usually the default in many Confluent integrations. If multiple record types share a single topic, evaluate other strategies and how consumers distinguish records. Do not change naming strategies arbitrarily between producers, as this can create different subjects and bypass existing compatibility history.

### 6.2. Registering and Reading Schemas

Producer flow:

1. The serializer determines the object's schema.
2. The serializer looks up the schema in cache or queries Schema Registry.
3. If needed, the schema is registered under the subject per the compatibility policy.
4. The serializer obtains the schema ID and encodes the payload.
5. The producer sends the byte record to Kafka.

Consumer flow:

1. The consumer fetches the byte record.
2. The deserializer reads the schema ID from the wire format.
3. The deserializer looks up the schema in cache or Schema Registry.
4. The deserializer decodes the payload using the writer schema and reader schema.
5. The application receives the corresponding object/record.

Schema Registry availability can affect producers/consumers when registering or looking up uncached schemas. Configure dedicated endpoints, TLS/authentication, timeouts, and monitoring for the Registry.

## 7. Compatibility Modes

Compatibility determines in which direction a new schema can work with data written using older schemas.

| Mode | General Meaning |
|---|---|
| BACKWARD | Consumers using the new schema can read data written with the previous schema |
| BACKWARD_TRANSITIVE | New schema must be backward compatible with all prior versions in the subject |
| FORWARD | Consumers using the previous schema can read data written with the new schema |
| FORWARD_TRANSITIVE | New schema must be forward compatible with all prior versions |
| FULL | Both backward and forward compatible with the previous version |
| FULL_TRANSITIVE | Compatible in both directions with all prior versions |
| NONE | No compatibility check performed when registering a schema |

The exact semantics of the checks depend on the format and implementation. Do not assume a JSON Schema change yields the same result as Avro or Protobuf.

### 7.1. Choosing a Mode by Deployment Strategy

- `BACKWARD` fits when new consumers are deployed to read old data; this is a common choice when upgrading consumers before producers.
- `FORWARD` fits when new producers are deployed while old consumers must still read new data.
- `FULL` fits when supporting both new consumers reading old data and old consumers reading new data during rolling deployments.
- `TRANSITIVE` modes check against the entire subject history, useful when old data persists for a long time or replays span multiple versions.
- `NONE` skips checks and should only be used when other strict controls are in place.

### 7.2. Safe Rollout Example

Suppose v1 has `eventId` and `orderId`, and v2 adds `source` as an optional field:

1. Register schema v2 and verify compatibility.
2. Deploy consumers capable of reading both v1 and v2.
3. Observe that new consumers operate stably.
4. Deploy producers to start writing `source`.
5. Maintain v1 reading capability while old data still exists.
6. Only drop v1 support once the retention/replay window and all consumers have been evaluated.

This workflow prevents producers from emitting fields that old consumers cannot accept.

## 8. Protobuf: Field Numbers Are the Wire Contract

In Protobuf, field names can change in certain source-level scenarios, but field numbers are the identifiers on the wire. Never reuse deleted field numbers because old consumers may interpret new data as the old field.

Example:

~~~protobuf
syntax = "proto3";

package com.example.events;

message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 occurred_at_epoch_ms = 3;
  string currency = 4;
  string source = 5;
}
~~~

If field 4 is removed, reserve number 4 and the old name:

~~~protobuf
message OrderCreated {
  reserved 4;
  reserved "currency";

  string event_id = 1;
  string order_id = 2;
  int64 occurred_at_epoch_ms = 3;
  string source = 5;
}
~~~

Practical rules:

- Do not change published field numbers.
- Do not reuse deleted tags; reserve tags/names.
- Add fields with new numbers.
- Consider unknown enum values and default semantics.
- Understand the difference between an absent field, a field with a default value, and an `optional` field with presence tracking.
- Check compatibility using tools/Schema Registry suitable for Protobuf.

## 9. JSON and JSON Schema: Optional, Null, and Missing

In JSON, the following three states can carry different meanings:

~~~json
{}
~~~

~~~json
{"source": null}
~~~

~~~json
{"source": ""}
~~~

- Missing: the producer did not send the field.
- Null: the producer sent the field with a `null` value.
- Empty string: the producer sent an empty string.

The data contract must specify how consumers interpret each case. Not every language or JSON binding maps missing and null identically.

JSON Schema uses `required` to specify mandatory fields. `additionalProperties` decides whether undeclared fields are allowed. If set to `false`, a consumer validator may reject events when a producer adds a new field.

Note: the `default` keyword in JSON Schema is primarily an annotation for applications/tooling; validators do not automatically insert default values into JSON instances just because the schema declares `default`. If defaults should be applied, the application must do so explicitly.

Example:

~~~json
{
  "type": "object",
  "required": ["eventId", "orderId"],
  "properties": {
    "eventId": { "type": "string" },
    "orderId": { "type": "string" },
    "source": {
      "type": ["string", "null"],
      "default": null
    }
  },
  "additionalProperties": true
}
~~~

In this example, `source` can be a string or null and is not required. `additionalProperties=true` permits other fields to appear; if the contract wants strictness, evaluate the impact of schema changes on running consumers.

## 10. Configuring Serializers/Deserializers in Kafka Java Client

### 10.1. String and JSON

For JSON text, applications can use `StringSerializer`/`StringDeserializer` and serialize objects with Jackson or another JSON library:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
~~~

Consumer:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
~~~

After receiving the String, the consumer uses `ObjectMapper` to parse JSON and validate against the contract. Explicitly handle malformed JSON, invalid fields, unknown fields, and unsupported versions.

### 10.2. Avro with Schema Registry

Producer configuration example:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;
import org.apache.avro.Schema;
import org.apache.avro.generic.GenericData;
import org.apache.avro.generic.GenericRecord;
import io.confluent.kafka.serializers.KafkaAvroSerializer;

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    KafkaAvroSerializer.class.getName());
props.put("schema.registry.url", "http://localhost:8081");
~~~

Example creating a `GenericRecord` and sending it with the configured producer:

~~~java
Schema schema = new Schema.Parser().parse(
    "{\"type\":\"record\",\"name\":\"OrderCreated\",\"fields\":["
        + "{\"name\":\"eventId\",\"type\":\"string\"},"
        + "{\"name\":\"orderId\",\"type\":\"string\"}]}"
);

GenericRecord event = new GenericData.Record(schema);
event.put("eventId", "evt-2026-000042");
event.put("orderId", "order-42");

try (KafkaProducer<String, GenericRecord> producer = new KafkaProducer<>(props)) {
    producer.send(new ProducerRecord<>("orders", "order-42", event)).get();
}
~~~

In this example, the schema is declared inline for illustration. Real projects should store schemas as versioned files/resources and include compatibility checks in CI. The producer sends a `GenericRecord`; the serializer registers or fetches the schema under the subject, prepends the schema ID to the wire format, and encodes the Avro payload.

Consumer example:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import io.confluent.kafka.serializers.KafkaAvroDeserializer;

Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    KafkaAvroDeserializer.class.getName());
props.put("schema.registry.url", "http://localhost:8081");
props.put("specific.avro.reader", true);
~~~

`specific.avro.reader=true` instructs the deserializer to return a generated `SpecificRecord` when the application has the corresponding generated Avro class. If using `GenericRecord`, omit this setting and handle records by dynamic schema.

The serializer/deserializer classes above belong to the Confluent serializer library. Dependency versions must be compatible with the project's Kafka client, Schema Registry, and Spring Kafka versions.

## 11. Spring Kafka and Multi-Language Configuration

Example `application.yml` for Avro:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: io.confluent.kafka.serializers.KafkaAvroSerializer
      properties:
        schema.registry.url: http://localhost:8081
    consumer:
      group-id: order-projection
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: io.confluent.kafka.serializers.KafkaAvroDeserializer
      properties:
        schema.registry.url: http://localhost:8081
        specific.avro.reader: true
~~~

For other languages, each client uses the corresponding serializer/deserializer from its ecosystem, but all must agree on:

- The same Kafka topic and key strategy.
- The same schema format and wire format.
- The same Schema Registry endpoint/context and subject naming strategy.
- The same authentication/TLS policy.
- The same schema compatibility policy.
- The same semantics for timestamps, decimals, enums, nulls, and missing fields.

For example, a Java producer writes Avro under subject `orders-value`. A Python consumer must use a library compatible with the wire format and Schema Registry to read the schema ID and decode Avro. If Python merely runs a JSON parser on Avro bytes, it cannot read the payload.

Similarly, a Go producer using Protobuf cannot send arbitrary Protobuf bytes and expect a Java Avro deserializer to read them. All parties must choose the same format and contract.

## 12. Subject Naming, Schema Registration, and Control Settings

Schema Registry often allows serializers to auto-register new schemas when sending. This is convenient in development, but production should consider an explicit schema management pipeline.

Common settings for Confluent serializers:

| Setting | Role |
|---|---|
| schema.registry.url | Schema Registry endpoint |
| auto.register.schemas | Allows serializer to auto-register new schemas |
| use.latest.version | Uses the latest schema version of the subject in supported flows |
| value.subject.name.strategy | How the subject for values is constructed |
| key.subject.name.strategy | How the subject for keys is constructed |
| specific.avro.reader | Returns generated Avro classes instead of GenericRecord |

If `auto.register.schemas=false`, schemas must be pre-registered or selected per the serializer's configuration. This helps control schema releases but requires CI/CD to include a schema publish/validate step.

Do not use `use.latest.version` blindly. The producer object must match the selected schema; the latest schema in the subject may not be the intended schema for the current producer version.

## 13. Testing Compatibility and Contracts

Do not test only whether code compiles. Verify that actual bytes emitted by one language can be decoded by clients in other languages.

A testing workflow should include:

1. Store versioned schemas in source control.
2. Validate schema syntax and compatibility in CI.
3. Generate code for the required languages.
4. Create golden test fixtures serialized by a reference producer.
5. Have Java, Python, Go, or other clients read the fixtures and compare values.
6. Test the reverse direction: serialize from other clients and read with the reference consumer.
7. Test optional fields, nulls, missing fields, unknown enums, timestamps, and decimals.
8. Test old producers with new consumers and new producers with old consumers per the chosen compatibility mode.
9. Test old data spanning the retention/replay window.
10. Block releases if schemas are incompatible or fixtures change unexpectedly.

### 13.1. Golden Fixtures

A golden fixture is a deliberately created and saved sample byte message with its schema ID or accompanying schema for cross-language verification. When serializer versions change, fixtures help catch wire format changes.

Do not compare JSON strings strictly by field order because JSON objects do not require key ordering. Parse and compare structure/values per the contract. For binary Avro/Protobuf, verify the semantic result after deserialization rather than expecting identical bytes when encoders may validly represent values differently.

### 13.2. Business Contract Testing

Beyond schema validation, verify:

- Is `eventId` unique and stable across retries?
- Is the key the right aggregate to ensure ordering?
- Are timestamps UTC and in the right unit?
- Do amounts have accurate decimals and currencies?
- Do new enum values break old consumers?
- Are missing and null fields handled as specified by the contract?
- Do consumers ignore unknown fields or reject messages?
- Are errors routed to retry/DLQ according to policy?

## 14. Handling Serialization and Deserialization Errors

| Error | Possible Cause | Resolution |
|---|---|---|
| SerializationException | Object does not match schema or serializer does not support type | Check schema, object, and logical types |
| Schema Registry unavailable | Registry unreachable or TLS/auth failure | Check URL, network, credentials, and cache |
| Schema not found | Schema ID does not exist in active Registry/context | Check cluster/context and published data |
| Incompatible schema | New schema violates subject compatibility policy | Fix schema or design migration |
| Unknown enum value | Producer sends a new enum unknown to consumer | Design fallback/unknown handling and rollout |
| Malformed JSON | Payload is not valid JSON | Validate producer, quarantine/DLQ per policy |
| Reused Protobuf tag | Schema change broke wire contract | Reserve tag/name, publish a new field |
| Wrong decimal/timestamp value | Scale, precision, or time unit mismatch across languages | Standardize contract and add cross-language fixtures |

Deserializer exceptions can occur before the listener receives the object. With Spring Kafka, configuring `ErrorHandlingDeserializer` and a suitable container error handler routes deserialization failures into a controlled error-handling flow. Do not silently drop failing messages, as this can corrupt consumer progress.

## 15. Security and Operations for Schema Registry

Schema Registry is a separate service from Kafka brokers. Producers/consumers may need separate credentials and TLS to access the Registry, even when already authenticated with the Kafka cluster.

Aspects to manage:

- Registry endpoints per environment.
- TLS certificates and hostname verification.
- Basic auth, bearer tokens, or platform-supported authentication mechanisms.
- Permissions to register schemas vs. read schemas.
- Compatibility modes at global or subject level.
- Backup/restore and schema metadata recovery procedures.
- Serializer/deserializer caching and timeouts.
- Monitoring registration errors, lookup latency, and Registry availability.

Never embed passwords or tokens in source control. Use a secret manager or the deployment platform's credential provisioning mechanism.

## 16. Data Contract Release Workflow

A release workflow can include:

1. Identify event owners and dependent consumers.
2. Update the schema along with semantics descriptions, nullability, and payload examples.
3. Run syntax validation and compatibility checks.
4. Run cross-language contract tests.
5. Register the schema version under the proper subject.
6. Deploy compatible consumers first if the change requires new consumers to read old data.
7. Deploy producers to start emitting the new schema.
8. Monitor deserialization errors, consumer lag, and DLQ.
9. Retain ability to read old schemas throughout the entire retention/replay window.
10. Remove old fields/schemas only after all producers/consumers have migrated and replay requirements are verified.

Schema Registry helps control structure and compatibility; it does not replace ownership, semantics documentation, testing, or rollout coordination.

## 17. Hands-On Exercises

### Exercise 1: JSON Between Java and Python

1. Create an `OrderCreated` contract with `eventId`, `orderId`, `occurredAt`, `amount`, and `source`.
2. Write a Java producer using a JSON serializer.
3. Write a Python consumer parsing the same payload.
4. Check timezone, decimal, missing, and null handling.
5. Add an optional field and verify old consumers handle it.

### Exercise 2: Avro and Schema Registry

1. Register schema v1 for `OrderCreated`.
2. Send records using `KafkaAvroSerializer`.
3. Read records using `KafkaAvroDeserializer`.
4. Add nullable `source` with default `null` to create v2.
5. Run a compatibility check.
6. Read v1 records using reader schema v2.

### Exercise 3: Protobuf Field Evolution

1. Create an `OrderCreated` message with fixed field numbers.
2. Send records from a Java producer.
3. Read with a Go or Python client using generated code.
4. Add a new field with an unused tag.
5. Remove an old field and reserve its tag/name.
6. Verify old and new consumers.

### Exercise 4: Compatibility Modes

1. Create schema v1 and register it under a subject.
2. Try adding a required field without a default.
3. Test `BACKWARD`.
4. Try adding an optional field with a default.
5. Compare `BACKWARD`, `FORWARD`, and `FULL`.
6. Document the appropriate producer/consumer deployment order.

## 18. Self-Check Questions

1. Why don't Kafka brokers understand Java or Python objects?
2. How does a serializer differ from a schema and a data contract?
3. How does the Avro/Confluent wire format help consumers locate the writer schema?
4. Is a schema ID the same as a schema version or an event ID?
5. How does `BACKWARD` differ from `FORWARD` compatibility?
6. Why is adding a field with a default usually more compatible than adding a required field?
7. Why must Protobuf never reuse deleted field numbers?
8. How can JSON missing, null, and empty string carry different meanings?
9. Why must Java and Python agree on decimal and timestamp representations?
10. Which cross-language bugs do golden fixtures help detect?
11. How can an unavailable Schema Registry affect serializers/deserializers?
12. Why must old schemas be kept throughout the retention/replay window?

When serializers, deserializers, schemas, and data contracts are aligned, Java, Python, Go, or .NET services can exchange the same events reliably. Compatibility checks and contract tests help detect changes that break wire formats or semantics before new producers/consumers are deployed to production.
