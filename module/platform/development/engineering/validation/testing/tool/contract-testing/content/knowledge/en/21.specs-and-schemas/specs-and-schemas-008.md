# Avro and Compatibility Policies in Schema Registry

## 1. Objectives and Context

In Java/Spring systems using Kafka, producers and consumers are often deployed at different times. A new producer may emit messages while an old consumer is still running; a new consumer may also replay data written days or multiple versions earlier. If message structure changes without compatibility rules, errors may surface only when a service deserializes a real record.

**Apache Avro** is a schema-based data format commonly used to serialize messages into a compact binary representation. **Schema Registry** stores and manages schema versions, assigns schema identifiers, and checks changes against compatibility policies. In the Confluent ecosystem, `KafkaAvroSerializer`/`KafkaAvroDeserializer` work with Schema Registry so producers and consumers exchange versioned Avro records.

This lesson belongs to the **Specs and Schemas** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module teaches practical contract testing automation in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, contract version management, and CI/CD.

This lesson focuses on Avro writer and reader schemas; Schema Registry subjects, versions, and schema IDs; `BACKWARD`, `FORWARD`, `FULL`, and `TRANSITIVE` modes; the impact of adding/removing fields, defaults, unions, enums, and type promotions; Java/Spring Kafka configuration; checking compatibility in CI; and safely rolling out producers and consumers.

After this lesson, you will be able to select compatibility policies based on how data is read and replayed, evolve Avro schemas under control, and understand the limits of relying solely on a successful schema registration.

## 2. How Do Avro Schemas Describe Data Structure?

Avro schemas are typically written in JSON. A schema can describe primitive types, records, enums, arrays, maps, unions, and logical types.

Example `OrderCreated` event:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.acme.events",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "status", "type": "string"},
    {
      "name": "occurredAt",
      "type": {
        "type": "long",
        "logicalType": "timestamp-millis"
      }
    },
    {
      "name": "note",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
~~~

A record schema includes `type=record`, `name` and `namespace` to identify the Avro type, `fields` listing field names and types, `logicalType` to interpret a primitive with higher-level semantics, and `default` for the value a reader uses when the writer schema lacks that field.

Avro is not JSON Schema. JSON is used to write the schema and may serve as a display format for payloads, yet Avro records are typically serialized into binary encoding. Do not inspect a JSON example and assume the byte stream on Kafka is JSON text.

## 3. Writer Schema and Reader Schema

When a producer serializes a record, it uses the **writer schema**. When a consumer deserializes, it may use its own **reader schema**. Avro performs schema resolution to transform data written under the writer schema into the structure expected by the reader schema.

~~~text
Producer
  |
  | record + writer schema v1
  v
Avro serialization
  |
  v
Kafka record (bytes + schema identity)
  |
  v
Consumer
  |
  | writer schema v1 + reader schema v2
  v
Avro schema resolution
  |
  v
Object matching reader schema v2
~~~

Compatibility does not merely ask whether two schema files match. It asks whether a reader using one schema can read data written using the other schema.

For example:

- Old producer writes records under `v1`.
- New consumer reads old records using reader schema `v2`.
- If `v2` adds a new field without a `default`, the reader does not know what value to supply when `v1` records omit that field. Reading can fail.

Conversely, if a new writer adds a field that an older reader does not know, Avro can ignore the extra field during resolution. The direction of reading dictates the required compatibility mode.

## 4. Subject, Schema Version, and Schema ID in Schema Registry

Schema Registry organizes schemas by **subject**. A subject can hold multiple versions. Each registered schema receives a schema ID referenced by serializers and deserializers.

| Concept | Meaning | Example |
| --- | --- | --- |
| Subject | Group of schemas versioned and checked for compatibility together | `orders-value` |
| Subject version | Sequential version number of a schema within a subject | `version 3` |
| Schema ID | Global/registry-assigned schema identifier | `184` |
| Schema content | Avro schema definition | `OrderCreated v2` |
| Compatibility policy | Rule Registry applies when checking new schemas | `BACKWARD` |

Do not confuse **schema ID** with **subject version**. The ID identifies a schema within the Registry; the version is the sequence number of a schema under a specific subject. A schema ID is not a version number that consumers should increment manually.

The subject is the critical boundary: compatibility is evaluated per subject. If two producers share a subject, their schemas must obey the same policy. Choosing a different subject strategy alters the compatibility boundary.

~~~text
Subject: orders-value
  version 1 -> schema ID 101 -> OrderCreated v1
  version 2 -> schema ID 184 -> OrderCreated v2
  version 3 -> schema ID 206 -> OrderCreated v3
~~~

Registry stores version history and metadata. Producers serialize records with the chosen schema; consumers use the schema ID to fetch the writer schema required for deserialization.

## 5. Subject Naming Strategies Affect Compatibility Scope

In Confluent Kafka serializers, the subject naming strategy determines the name under which a schema is registered. Three common strategies:

| Strategy | Typical subject | When appropriate |
| --- | --- | --- |
| `TopicNameStrategy` | `<topic>-key` or `<topic>-value` | Schema evolution is managed per topic key or value. |
| `RecordNameStrategy` | Fully qualified record name | Multiple topics use the same record type and share one subject by record. |
| `TopicRecordNameStrategy` | `<topic>-<record-name>` | Schemas must be separated by both topic and record type. |

`TopicNameStrategy` is typically the default in Confluent serializer configuration. The exact subject name also depends on whether serializing keys or values.

Example:

~~~text
Topic: orders
Value subject under TopicNameStrategy: orders-value
Record: com.acme.events.OrderCreated
Subject under RecordNameStrategy: com.acme.events.OrderCreated
~~~

Changing the naming strategy across services or environments can register schemas under a different subject. When that happens, the compatibility policy on the old subject does not protect the new subject.

**Choosing a naming strategy is a governance decision**, not just a line of serializer config. Align subject naming across producers, consumers, schema registration, and CI.

## 6. `BACKWARD` Compatibility

**`BACKWARD`** means a reader using the new schema can read data written with the previous schema. In deployment terms: new consumers can read old messages.

~~~text
Old producer -> writes v1
                     |
                     v
              stored Kafka record
                     |
                     v
New consumer (reader v2) reads old v1 data
~~~

During compatibility checks, the new schema acts as reader and the previous schema acts as writer. With Avro, changes that generally satisfy `BACKWARD` include:

- Adding a new field to the reader schema if it has a `default`;
- Removing a field from the reader schema: older fields written by the writer that the reader no longer declares are ignored;
- Changing a type in a direction where the reader supports a valid Avro promotion from the writer, such as writer `int` and reader `long`.

Example `v1`:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"}
  ]
}
~~~

`v2` adds `available` with a default:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"},
    {"name": "available", "type": "int", "default": 0}
  ]
}
~~~

Consumer `v2` reading old records lacking `available` receives the default value `0`.

### `BACKWARD` Does Not Guarantee All Historical Versions Are Readable

In non-transitive mode, the Registry typically checks the new schema only against the most recent prior version per policy. If a topic retains data long-term and new consumers must replay records across many historical versions, plain `BACKWARD` may be insufficient. Consider `BACKWARD_TRANSITIVE` in that case.

## 7. `FORWARD` Compatibility

**`FORWARD`** means a reader using the previous schema can read data written with the new schema. In deployment terms: old consumers can read new messages.

~~~text
New producer -> writes v2
                     |
                     v
                Kafka record
                     |
                     v
Old consumer (reader v1) reads new v2 data
~~~

During compatibility checks, the previous schema acts as reader and the new schema acts as writer.

Suppose `v1` has field `sku`. `v2` adds field `source`:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"},
    {"name": "source", "type": "string"}
  ]
}
~~~

Reader `v1` does not know `source`. Avro ignores extra fields written by the writer, so the old reader still reads the new data. However, if a change makes the new writer omit a field that the old reader requires without a default, the old reader can fail.

`FORWARD` is useful when new producers must deploy before new consumers, yet you must carefully check every field required by old readers.

## 8. `FULL` Compatibility

**`FULL`** requires both directions:

- New readers can read old data (`BACKWARD`);
- Old readers can read new data (`FORWARD`).

~~~text
v1 writer data ---> v2 reader       PASS
v2 writer data ---> v1 reader       PASS
~~~

`FULL` fits scenarios where producers and consumers upgrade in either order, or where old and new versions run concurrently during rollouts.

For example, adding an optional field with a default usually satisfies both directions:

~~~json
{
  "name": "source",
  "type": ["null", "string"],
  "default": null
}
~~~

New readers have a default when reading old data missing the field. Old readers ignore the new field when reading data written by new writers.

`FULL` does not guarantee compatible business semantics. Two schemas can be structurally compatible while a producer changes `amount` from major currency units to minor units while keeping `long`; Registry cannot understand that unit shift automatically.

## 9. `TRANSITIVE` Modes

Three policies carry the `TRANSITIVE` suffix:

- `BACKWARD_TRANSITIVE`;
- `FORWARD_TRANSITIVE`;
- `FULL_TRANSITIVE`.

They expand the check scope from only the latest prior version to **all prior versions in the subject**.

| Policy | Comparison scope | Question protected |
| --- | --- | --- |
| `BACKWARD` | New version against immediate previous version | Can new consumers read data from the immediate prior version? |
| `BACKWARD_TRANSITIVE` | New version against every prior version | Can new consumers read historical data from all prior versions? |
| `FORWARD` | Immediate previous version against new writer | Can the immediate prior consumer read new messages? |
| `FORWARD_TRANSITIVE` | Every prior reader version against new writer | Can all relevant older consumer versions read new messages? |
| `FULL` | Both directions against immediate previous version | Can rollouts between two adjacent versions proceed in either order? |
| `FULL_TRANSITIVE` | Both directions against all prior versions | Is two-way compatibility preserved across the subject's full history? |

### Why Transitivity Matters for Kafka

Kafka retains messages according to retention policies. Consumers can reset to older offsets, replay entire topics, recover from snapshots, create new consumer groups reading from `earliest`, or backfill historical data.

If compatibility only covers the immediately preceding version, a new consumer can still fail upon encountering records from an older version. For data requiring long-term replay, choose policies matching the actual historical span needed.

## 10. Producer/Consumer Rollout Matrix

Compatibility policies guide rollout ordering:

| Policy | Typical rollout order | Reason |
| --- | --- | --- |
| `BACKWARD` | New consumer first, new producer second | New consumers read old data; prevents new producers emitting data old consumers cannot read. |
| `FORWARD` | New producer first, new consumer second | Old consumers continue reading new messages during transition. |
| `FULL` | Can deploy in either order | Both old and new readers read data from old and new writers within policy scope. |

This is rollout guidance based on data readability; it does not replace checking deployment topology, retention, and consumer lag. With multiple consumer groups or deep historical replay, evaluate all active versions.

### `BACKWARD` Example

~~~text
Step 1: Deploy consumer v2 (reads v1 and v2)
Step 2: Verify all consumer instances are running v2
Step 3: Deploy producer v2
~~~

### `FORWARD` Example

~~~text
Step 1: Deploy producer v2
Step 2: Consumer v1 continues reading v2 messages
Step 3: Deploy consumer v2
~~~

### `FULL` Example

Because both old and new consumers can read data produced by both old and new producers, rollouts are more flexible. Still, if business semantics or external side effects change, a migration plan is still required.

## 11. Summary Table of Read Directions

| Writer schema | Reader schema | Meaning | Related policy |
| --- | --- | --- | --- |
| `v1` | `v2` | New consumer reads old records | `BACKWARD` |
| `v2` | `v1` | Old consumer reads new records | `FORWARD` |
| `v1` | `v2` | New consumer reads old records | `BACKWARD` |
| `v2` | `v1` | Old consumer reads new records | `FORWARD` |
| `v1` and `v2` | `v2` and `v1` | Both directions checked | `FULL` |

Always state compatibility in terms of writer/reader rather than merely saying "the new schema is compatible". Saying "the new schema is compatible" leaves ambiguous whether the new side is reader or writer.

## 12. Adding Fields: `default` Is the Key to `BACKWARD`

An Avro reader schema needs a value for any field absent from the writer schema. If the reader declares a new field without a `default`, resolution can fail when reading older records.

### Adding a Field Without a `default`

`v1`:

~~~json
{
  "type": "record",
  "name": "Order",
  "fields": [
    {"name": "orderId", "type": "string"}
  ]
}
~~~

`v2`:

~~~json
{
  "type": "record",
  "name": "Order",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "priority", "type": "string"}
  ]
}
~~~

Typical outcomes:

- `BACKWARD`: incompatible, because reader `v2` needs `priority`, writer `v1` did not write it, and the reader has no `default`;
- `FORWARD`: compatible, because reader `v1` ignores the `priority` field added by writer `v2`;
- `FULL`: incompatible because `BACKWARD` fails.

### Adding a Field with a `default`

~~~json
{
  "name": "priority",
  "type": "string",
  "default": "NORMAL"
}
~~~

Reader `v2` can read `v1` records and apply `"NORMAL"`. Reader `v1` can also ignore `priority` sent by writer `v2`. This is usually compatible in both directions.

`default` is not a value the producer automatically injects into every new record. In Avro, `default` is primarily used when a reader schema requires a field that the writer schema did not supply.

## 13. Removing Fields: Check `default` in the Old Reader

Suppose `v1` has:

~~~json
{"name": "legacyCode", "type": "string", "default": ""}
~~~

`v2` removes `legacyCode`.

- Reader `v2` reading `v1` data: the extra writer field is ignored; `BACKWARD` typically passes.
- Reader `v1` reading `v2` data: new writer omits `legacyCode`, yet reader `v1` has a `default` and can apply it; `FORWARD` typically passes.

If `legacyCode` has no `default` in reader `v1`, old consumers can fail when reading records created by writer `v2`. In that case, removing the field is `BACKWARD`-compatible but not `FORWARD`-compatible.

Before removing a field, beyond Registry compatibility, check whether consumers still use it in business logic. A field having an empty string default in Avro does not mean business logic accepts an empty string.

## 14. Renaming Fields and `aliases`

Avro matches fields primarily by name. Renaming a field directly can prevent readers from finding the corresponding field.

One migration aid is declaring an alias in the new reader schema:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"},
    {
      "name": "available",
      "type": "int",
      "aliases": ["quantityAvailable"]
    }
  ]
}
~~~

`aliases` indicates that the new field can be resolved from the old name during schema resolution under Avro rules. Verify support across your toolchain, generated classes, and Registry compatibility checker.

Never rename simultaneously across producer, consumer, and schema without testing against previously written data. Tests must pair the old writer schema with the new reader schema to prove historical data resolves properly.

## 15. Type Promotion in Avro

Avro supports specific read-time promotions, including:

- `int` can promote to `long`, `float`, or `double`;
- `long` can promote to `float` or `double`;
- `float` can promote to `double`;
- `string` and `bytes` have mutual promotion rules per the Avro specification.

Example changing a field from `int` to `long`:

~~~json
// v1
{"name": "quantity", "type": "int"}

// v2
{"name": "quantity", "type": "long"}
~~~

A `long` reader can read `int` writer data via promotion, so `BACKWARD` typically passes. An `int` reader cannot read `long` writer data in reverse; `FORWARD` fails.

| Writer -> reader change | Read direction | Typical outcome |
| --- | --- | --- |
| `int` -> `long` | `long` reader reads `int` writer | Promoted |
| `long` -> `int` | `int` reader reads `long` writer | Not promoted |
| `float` -> `double` | `double` reader reads `float` writer | Promoted |
| `double` -> `float` | `float` reader reads `double` writer | Not promoted |

Do not judge solely by Java types. Avro type resolution is governed by Avro schemas and the Avro specification, not whether the Java compiler allows a cast.

## 16. Unions and Optional Fields

Unions allow a field to hold multiple types. A common pattern:

~~~json
{
  "name": "note",
  "type": ["null", "string"],
  "default": null
}
~~~

Meaning: `note` can be `null` or `string`; `default` is `null` so new readers can read old records omitting `note`.

In Avro, a union's `default` must match the **first branch** of the union per Avro rules. That is why `["null", "string"]` with `"default": null` is standard. Never swap to `["string", "null"]` while keeping `"default": null` without checking that rule.

### Schema-Optional Does Not Mean Business-Optional

A field with a `null`/`string` union can deserialize cleanly, yet a consumer may still require `note` to be non-null for a specific event type. Schemas validate types; business validation must enforce invariants.

## 17. Union Changes Can Affect Old Consumers

Unions can be expanded so writers emit an additional branch. New readers can support both old and new branches, yet old readers may not know how to decode the new branch if writers actually emit values of that branch.

Example:

~~~json
// v1
{"name": "reference", "type": ["string", "long"]}

// v2
{"name": "reference", "type": ["string", "long", "null"]}
~~~

Adding a `null` branch can behave differently from adding an optional field. Check both reader/writer directions and actual values emitted by the producer.

If a new branch is added yet the producer never emits it, some tests may pass; once the producer starts sending it, old readers can still fail. Compatibility policies inspect schema resolution, while runtime tests must exercise actual values.

## 18. Enums and New Symbols

An Avro enum lists symbols:

~~~json
{
  "type": "enum",
  "name": "OrderStatus",
  "symbols": ["PENDING", "CONFIRMED", "CANCELLED"]
}
~~~

If a new producer adds `PROCESSING`, older readers may not recognize the symbol. Some Avro versions support an enum `default` so readers map unknown symbols to a fallback value, provided the toolchain and generated code support it properly.

New schema example:

~~~json
{
  "type": "enum",
  "name": "OrderStatus",
  "symbols": ["PENDING", "CONFIRMED", "CANCELLED", "PROCESSING"]
}
~~~

Never assume adding an enum symbol is always safe. If a consumer uses a Java `switch` over the enum without a fallback, the new value can trigger errors or enter an unexpected branch.

When adding symbols, check the subject's compatibility mode, verify whether old readers have an appropriate enum default, add consumer handling, test real payloads carrying the new symbol, and roll out consumers and producers in a compatible order.

## 19. Logical Types and Semantic Shifts

Avro logical types attach semantics onto primitive types, such as `date` on `int`, `time-millis` on `int`, `timestamp-millis`/`timestamp-micros` on `long`, or `decimal` on `bytes`/`fixed` with precision and scale.

Two schemas sharing the same underlying primitive type with different logical meanings may pass certain structural checks while causing consumers to misinterpret data.

~~~json
{
  "type": "long",
  "logicalType": "timestamp-millis"
}
~~~

If a producer begins writing `timestamp-micros` while consumers still interpret it as milliseconds, timestamps shift by a factor of one thousand. This is semantic drift, not merely type drift.

`decimal` requires special attention to `precision` and `scale`. Changing `scale` from `2` to `4` alters monetary interpretations even though both remain `bytes`/`decimal`. Registry compatibility does not replace checking business units and serialization behavior.

## 20. Confluent Wire Format and Schema ID

With Confluent Avro serializers, Kafka record values typically use this framing:

~~~text
+----------------+-------------------------+----------------------+
| Magic byte     | Schema ID               | Avro binary payload  |
| 1 byte         | 4 bytes (big-endian)    | variable length      |
+----------------+-------------------------+----------------------+
~~~

The magic byte is typically `0` in the serializer's current wire format. The schema ID enables deserializers to fetch the writer schema from Schema Registry; the remainder is Avro binary data.

Key facts to remember:

- Kafka brokers store bytes; they do not automatically understand subjects/versions from JSON schema files.
- The schema ID inside a message is not the subject version.
- Consumers need access to the corresponding Registry to resolve schema IDs.
- If a consumer cannot fetch the writer schema, deserialization fails even though the bytes sit in the topic.
- Never parse bytes assuming JSON text when records are serialized with Avro.

Schema Registry and Kafka brokers are separate components: brokers store messages, while Registry stores schemas and metadata so serializers/deserializers can interpret messages.

## 21. Configuring `KafkaAvroSerializer` in Spring Boot

A Spring Boot configuration using Confluent serializers might look like:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    properties:
      schema.registry.url: http://localhost:8081
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: io.confluent.kafka.serializers.KafkaAvroSerializer
    consumer:
      group-id: order-projection
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: io.confluent.kafka.serializers.KafkaAvroDeserializer
      properties:
        specific.avro.reader: true
~~~

This is an illustrative configuration. Projects need Confluent serializer/deserializer dependencies compatible with their Kafka client/Spring Kafka versions and environment's Schema Registry URL.

### `SpecificRecord` and `GenericRecord`

- **`SpecificRecord`:** strongly typed Java class generated from an Avro schema.
- **`GenericRecord`:** flexible record accessing fields dynamically via runtime schema.

With `specific.avro.reader: true`, consumers typically use generated classes:

~~~java
@KafkaListener(topics = "orders.v1", groupId = "order-projection")
public void onOrderCreated(OrderCreated event) {
    projection.apply(event.getOrderId(), event.getStatus());
}
~~~

The `OrderCreated` class must be generated from the Avro schema and present on the classpath. When using `GenericRecord`, the listener receives `GenericRecord` and accesses fields by schema.

### Do Not Confuse Registry URL with Kafka Bootstrap Servers

| Setting | Role |
| --- | --- |
| `bootstrap-servers` | Connects to Kafka brokers to publish/consume records |
| `schema.registry.url` | Connects to Schema Registry to register/lookup schemas |

A cluster may be able to reach Kafka yet fail to reach Registry; serialization/deserialization will still fail in that state.

## 22. Producer Sending `SpecificRecord`

~~~java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event) {
        return kafkaTemplate.send(
            "orders.v1",
            event.getOrderId(),
            event
        );
    }
}
~~~

Using `orderId` as the key can preserve per-aggregate ordering on Kafka depending on partitioner and topic configuration. The value is a `SpecificRecord` serialized by `KafkaAvroSerializer` per its schema.

Producers can auto-register schemas if `auto.register.schemas` is enabled. In production environments, many organizations disable runtime auto-registration and allow only CI/release pipelines to register schemas after compatibility checks pass. Serializers then reference pre-registered schemas per configuration.

## 23. Where Are Subject Compatibility Policies Configured?

Compatibility can be configured globally or overridden per subject depending on Registry governance. A specific subject can apply its own policy when its lifecycle or schema needs differ from others.

Desired policy example:

~~~text
Subject: orders-value
Compatibility: BACKWARD_TRANSITIVE
~~~

Meaning: new schemas must be able to read data from all prior versions in the subject.

Do not rely on implicit defaults from another environment's Registry. Explicitly declare and inspect actual policies per subject and keep policies under versioned governance/configuration.

Examples:

| Subject | Policy | Reason |
| --- | --- | --- |
| `orders-value` | `BACKWARD_TRANSITIVE` | New consumers must replay order history. |
| `audit-value` | `FULL_TRANSITIVE` | Multiple old/new consumers read long-retained data. |
| `metrics-value` | `BACKWARD` | Short-lived data; new consumers read only recent versions by design. |

These are illustrative choices; never copy policies based on topic name without examining retention, replay, and rollouts.

## 24. Registering New Schemas and Checking Compatibility

Safe workflow before publishing a new producer:

1. Determine the subject name using the actual naming strategy.
2. Read the compatibility policy active on that subject.
3. Submit the proposed schema to a compatibility check against Registry.
4. If passing, register the new schema version per release process.
5. Generate/update Java classes from the schema.
6. Run serialization/deserialization tests.
7. Run producer/consumer contract tests.
8. Release producer and consumer in the appropriate rollout order.

Never simply call the register API and treat it as a compatibility check. If policy is `NONE` or the schema registers under a different subject, registration can succeed without protecting intended consumers.

### Subject Naming Strategy Must Match Production

If production serializers use `TopicNameStrategy` while CI checks under `RecordNameStrategy`, CI validates the wrong subject. The same schema content can have different compatibility histories across subjects.

## 25. Testing Writer/Reader Resolution Directly with Avro

A schema evolution test should encode a record with the old writer schema and decode it with the new reader schema. This directly verifies `BACKWARD` compatibility.

~~~java
Schema writerSchema = new Schema.Parser().parse(oldSchemaJson);
Schema readerSchema = new Schema.Parser().parse(newSchemaJson);

GenericRecord oldRecord = new GenericData.Record(writerSchema);
oldRecord.put("sku", "SKU-123");

ByteArrayOutputStream output = new ByteArrayOutputStream();
BinaryEncoder encoder =
    EncoderFactory.get().binaryEncoder(output, null);
new GenericDatumWriter<GenericRecord>(writerSchema)
    .write(oldRecord, encoder);
encoder.flush();

BinaryDecoder decoder = DecoderFactory.get()
    .binaryDecoder(output.toByteArray(), null);
GenericRecord resolved = new GenericDatumReader<GenericRecord>(
    writerSchema,
    readerSchema
).read(null, decoder);

assertEquals("SKU-123", resolved.get("sku").toString());
assertEquals("NORMAL", resolved.get("priority").toString());
~~~

This example assumes `readerSchema` defines `priority` with default `"NORMAL"`. Ensure both JSON schemas match the fixtures under test. The snippet illustrates Avro resolution at the library level; it does not test Schema Registry subject policies or Kafka serializer framing.

To test `FORWARD` compatibility, reverse the roles: use the new schema as writer and old schema as reader, encode a new record with new fields/values, decode with the old reader, and verify the old reader receives the fields it supports.

## 26. Checking Compatibility via Schema Registry in CI

A CI job can:

~~~text
Checkout proposed Avro schema
        |
        v
Resolve subject name + compatibility mode
        |
        v
Check proposed schema against Registry history
        |
        +-- incompatible --> fail build
        |
        +-- compatible --> register/publish approved version
                              |
                              v
                     Generate SpecificRecord classes
                              |
                              v
                     Run serialization tests
                              |
                              v
                     Run consumer/provider tests
~~~

Separate **compatibility checking** from **schema registration** if your workflow requires review/approval before mutating Registry. Never allow arbitrary local developer builds to register schemas into production subjects.

CI should pin the Schema Registry endpoint/environment, subject naming strategy, compatibility mode, schema content and references, Avro compiler/plugin versions, Confluent serializer/deserializer versions, and Java/Spring Kafka dependency versions.

If these versions drift freely, the same schema may be checked with different toolchains locally and in CI.

## 27. Practical Compatibility Matrix

The table below provides common guidance for Avro record changes; final outcomes must still be confirmed with your active Avro resolver and Registry version:

| Change | `BACKWARD` | `FORWARD` | `FULL` | Notes |
| --- | --- | --- | --- | --- |
| Add field with `default` | Usually passes | Usually passes | Usually passes | New reader uses default on old records; old reader ignores new field. |
| Add field without `default` | Fails | Usually passes | Fails | New reader lacks value for field absent in old records. |
| Remove old field that had `default` in old schema | Usually passes | Usually passes | Usually passes | Old reader uses default when new writer omits field. |
| Remove old field without `default` | Usually passes | Fails | Fails | Old reader requires field omitted by new writer. |
| `int` changed to `long` | Usually passes | Fails | Fails | `long` reader promotes `int` writer; no reverse promotion. |
| `long` changed to `int` | Fails | Usually passes | Fails | `int` reader cannot read `long` writer. |
| Add enum symbol | Usually passes | Conditional | Conditional | Old reader needs enum `default` to handle unknown symbol. |
| Add union branch | Usually passes if new reader supports old branches | Conditional | Conditional | Old reader may fail to read new branch if writer emits it. |
| Rename field | Conditional | Conditional | Conditional | Consider `aliases` and toolchain support. |
| Change logical type while keeping primitive | May pass structurally | May pass structurally | May pass structurally | Semantics can still break. |

Do not use this table as a substitute for Registry checks. Unions, enums, aliases, defaults, and logical types have nuanced resolution rules; always validate specific schemas with the exact toolchain version used in release environments.

## 28. Transitive Compatibility and Long-Term Replay Data

Suppose a subject has three versions:

~~~text
v1: orderId, status
v2: orderId, status, priority (default NORMAL)
v3: orderId, status, priority, channel (default WEB)
~~~

If `v3` is checked only against `v2`, it may pass `BACKWARD` yet still fail to read `v1` records if changes between `v1` and `v2`/`v3` broke transitive compatibility.

For example, `v2` might have altered a type or semantics in a way that leaves `v3` compatible only with `v2`. A new consumer reading from `earliest` will encounter `v1` records and may fail.

`BACKWARD_TRANSITIVE` forces new schemas to check against every prior version. This is better suited when Kafka retention is long, new consumer groups may read from `earliest`, replay/backfill happens, archived data is reloaded, or multiple producer versions wrote into the same topic.

Transitive compatibility can constrain schema evolution speed, which is an intentional trade-off to protect historical data.

## 29. Schema Registry Does Not Replace Message Contract Testing

Schema Registry checks schema evolution under Avro resolution rules. It does not automatically understand all consumer business behavior.

For example, the schema still defines `amount` as `long`, yet the producer switches semantics from major currency units to cents. The type remains `long` and schemas remain compatible, yet consumers miscalculate money.

| Tool/layer | What it protects |
| --- | --- |
| Schema Registry compatibility | Writer/reader schema evolution per Avro rules |
| Avro serialization tests | Serializers/deserializers produce and read bytes accurately |
| Spring Kafka integration tests | Topic, headers, keys, serializers, and listener wiring |
| Pact message contracts | Message content/metadata required by consumers |
| Spring Cloud Contract messaging | Producer/consumer message behavior per SCC DSL |
| Business tests | Semantics such as currency units, state transitions, idempotency |

Schema Registry does not verify destinations/topics, consumer groups, retries, DLQs, or business side effects. Those behaviors need tests at the appropriate layer.

## 30. Testing Java/Spring Producers and Consumers

Producer tests should verify messages publish to the right topic, keys/headers match contract requirements, values serialize with the intended schema, schema subject/version are right, and compatible consumers can decode the generated bytes.

Consumer tests should verify deserializers resolve writer schemas, reader schemas/`SpecificRecord` match, listeners receive expected fields/types/defaults, events are handled properly, and malformed messages follow retry/DLQ policies.

~~~java
@KafkaListener(topics = "orders.v1")
public void consume(OrderCreated event) {
    orderProjection.apply(
        event.getOrderId(),
        event.getStatus()
    );
}
~~~

A unit test calling `consume(event)` directly checks only the business method. To verify the Avro boundary, pass bytes/records through `KafkaAvroSerializer` and `KafkaAvroDeserializer` or run an integration test with Kafka and an appropriate Schema Registry.

## 31. Testing Against a Real Schema Registry or a Mock?

| Level | Components | What it catches |
| --- | --- | --- |
| Unit schema resolution | Avro Parser/`GenericDatumReader` | Basic reader/writer compatibility |
| Registry client test | `MockSchemaRegistryClient` or suitable fake registry | Serializer/subject logic within mock scope |
| Registry integration test | Dedicated test Schema Registry instance | Subjects, registration, compatibility API, and schema IDs |
| Kafka integration test | Kafka + Schema Registry in test environment | End-to-end serialization, transport, and listeners |

Mock registries help keep tests fast, yet they do not prove REST configuration, authentication, subject naming, or policies on a real Registry. When releases depend on Schema Registry, run integration tests in the pipeline against an appropriate service instance.

Never use a production Registry to test unreviewed schemas. Use ephemeral/test subjects or a dedicated test registry environment.

## 32. Common Pitfalls with Avro and Schema Registry

| Symptom | Common cause | Remediation |
| --- | --- | --- |
| Schema registration rejected | New schema violates compatibility policy | Identify reader/writer direction and adjust fields. |
| Consumer reports missing required field | New reader added field without `default` | Add `default` or design a proper migration. |
| Old consumer fails on new enum | Old reader does not recognize symbol | Add fallback/`default` if supported or roll out consumers first. |
| Consumer fails to resolve schema ID | Wrong Registry URL/auth/network | Check Registry connectivity and credentials. |
| Schema passes locally, fails in CI | Different subject naming or policy | Align strategy and policy. |
| Record reads wrong timestamp | Differing logical type/unit | Check primitive, `logicalType`, and unit semantics. |
| Schema version increments, unexpected ID | Confused schema ID with subject version | Read Registry metadata per subject. |
| Record does not bind to `SpecificRecord` | Missing generated class or specific reader config | Check code generation and deserializer properties. |
| Consumer historical replay fails | Policy checked backward only against immediate prior version | Consider `BACKWARD_TRANSITIVE` and test all old versions. |
| New producer emits field, old reader fails | Change is not `FORWARD`-compatible | Roll out per policy or preserve old producer behavior. |
| Registry passes yet business logic fails | Schema compatibility does not verify semantics | Add business invariant tests. |
| Schema valid yet message on wrong topic | Registry does not validate destination | Add Spring Kafka/SCC messaging tests. |

## 33. Governance: Who May Register Schemas?

Schema governance should define subject owners, who can create new versions, per-subject compatibility policies, naming strategies, schema review and approval, how shared schema references are managed, rollback procedures, retention/replay policies, breaking-change handling, and tracking which consumer versions use which schemas.

Never allow producers to auto-register arbitrary schemas into a production Registry without passing a compatibility gate. A new schema can be syntactically valid while breaking running consumers.

### Schema Deletion and Cleanup

Deleting schema versions or subjects is a governance operation, not a fix for compatibility failures. Older Kafka records may still carry schema IDs pointing to registered schemas; improper deletion can prevent consumers from resolving writer schemas. Perform cleanup only when understanding soft delete, hard delete, references, and Registry retention.

## 34. Breaking-Change Strategy

When a new schema is incompatible under the active policy:

1. Identify which consumers still read the old version;
2. Determine whether historical data requires replay;
3. Try extending the schema compatibly first;
4. If impossible, introduce a new version/event type/topic per convention;
5. Deploy consumers supporting the new version;
6. Cut over producers according to a rollout plan;
7. Monitor lag, DLQ, and error rates;
8. Retire the old version after its support window ends.

Example:

~~~text
orders.v1 -> OrderCreatedV1
orders.v2 -> OrderCreatedV2
~~~

A new topic is not always required. You can share a topic across schema versions if consumers dispatch safely, though you must evaluate ordering, retention, replay, and multiple consumer groups.

## 35. Practical Example: Adding Field `deliveryMethod`

Schema `v1`:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.acme.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "status", "type": "string"}
  ]
}
~~~

Schema `v2`:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.acme.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "status", "type": "string"},
    {
      "name": "deliveryMethod",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
~~~

Analysis:

- Consumer `v2` reading `v1` records: `deliveryMethod` defaults to `null`.
- Consumer `v1` reading `v2` records: new field is ignored.
- Change typically satisfies `FULL` compatibility.
- If new consumers require `deliveryMethod` to be non-null for every event, schema `default: null` does not enforce that business rule; separate validation/tests are needed.

CI should check `v2` under the right subject, run `writer v1 -> reader v2` and `writer v2 -> reader v1`, serialize/deserialize with real serializers, and test consumer behavior when `deliveryMethod` is `null`.

## 36. Compatibility Analysis Exercise

A subject `payments-value` currently has schema `v1`:

~~~json
{
  "type": "record",
  "name": "PaymentAuthorized",
  "fields": [
    {"name": "paymentId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
~~~

The team proposes `v2`:

~~~json
{
  "type": "record",
  "name": "PaymentAuthorized",
  "fields": [
    {"name": "paymentId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "merchantCategory", "type": "string"}
  ]
}
~~~

### Task A

Analyze `BACKWARD`, `FORWARD`, and `FULL`.

**Guidance answer:** `BACKWARD` fails because reader `v2` requires `merchantCategory`, writer `v1` omits it, and `v2` provides no `default`. `FORWARD` typically passes because reader `v1` ignores extra fields sent by writer `v2`. `FULL` fails because one direction fails.

### Task B

Revise `v2` to aim for `FULL`:

~~~json
{
  "name": "merchantCategory",
  "type": ["null", "string"],
  "default": null
}
~~~

Reader `v2` can read `v1` and old reader `v1` can ignore the new field. However, consumers requiring `merchantCategory` for business logic must handle `null` or wait for migration.

### Task C

If Kafka retains `v1` messages for 90 days and new consumers replay from `earliest`, choose `BACKWARD` or `BACKWARD_TRANSITIVE`?

**Answer:** `BACKWARD_TRANSITIVE` if consumers must read every schema version still present in retention, not solely the immediate prior version.

### Task D

If the producer must deploy before the consumer while guaranteeing older consumers can read new records, which policy fits?

**Answer:** `FORWARD` or `FULL` depending on overall requirements. `FORWARD` protects old readers reading new writers; still evaluate new consumers reading old data if rollouts and replays can happen.

### Self-Check Questions

1. How do writer schemas and reader schemas differ?
2. Why is adding a field without a default usually not `BACKWARD`-compatible?
3. Why does adding a field with a default typically support `FULL`?
4. What does `BACKWARD_TRANSITIVE` protect beyond `BACKWARD`?
5. Is a schema ID the same as a subject version?
6. How does the subject naming strategy affect compatibility?
7. Does a passing Registry check prove `amount` semantics are right?
8. Why does a test calling a listener directly fail to test Avro serialization?

**Answers:** (1) Writer describes the written bytes; reader describes the object the consumer wants to receive. (2) New readers do not know what value to use for the missing field in old records. (3) New readers have a default and old readers ignore the new field. (4) Ability to read all prior versions, valuable for replay. (5) No. (6) It determines which subject holds the history and policy being checked. (7) No. (8) It bypasses serializers, wire framing, schema IDs, and deserializers.

## 37. Checklist Before Publishing an Avro Schema

- [ ] Avro schema parses and compiles cleanly.
- [ ] Record name/namespace and field names are stable.
- [ ] Writer/reader directions are stated when evaluating compatibility.
- [ ] Subject name follows the production naming strategy.
- [ ] Compatibility policy is set on the exact target subject.
- [ ] Non-transitive vs. transitive is chosen based on retention and replay needs.
- [ ] New fields specify `default` if new consumers must read old records.
- [ ] Union defaults match the first union branch.
- [ ] New enum symbols have a strategy for old readers.
- [ ] Type promotions follow Avro rules.
- [ ] Logical types, precision, scale, and unit semantics were not silently altered.
- [ ] Aliases are tested with old writer schemas and new reader schemas.
- [ ] Schema Registry compatibility checks run against the right subject.
- [ ] Schema IDs are never confused with subject versions.
- [ ] Producers and consumers point to the right Registry environment.
- [ ] Kafka serializer/deserializer versions are pinned.
- [ ] `SpecificRecord` classes are generated from approved schemas.
- [ ] `writer v1 -> reader v2` and `writer v2 -> reader v1` are tested per policy.
- [ ] Kafka integration tests verify bytes, topic, keys, and required headers.
- [ ] Consumer replay/history handling is tested if required.
- [ ] Business invariants are tested outside schema compatibility.
- [ ] Rollout order aligns with `BACKWARD`/`FORWARD`/`FULL`.
- [ ] CI does not auto-register schemas into production without approval.
- [ ] Secrets/credentials are absent from schemas and test artifacts.
- [ ] Migration and retirement plans exist for legacy schemas/topics.

## 38. Summary

**Avro compatibility is a writer/reader resolution problem managed by subject and version in Schema Registry.** `BACKWARD` protects new readers reading old data; `FORWARD` protects old readers reading new data; `FULL` protects both directions. `TRANSITIVE` policies extend validation across all prior versions, which is particularly valuable when Kafka retains data long-term or consumers replay history.

~~~text
Avro schema change
      |
      v
Resolve subject + compatibility policy
      |
      v
Check new schema against Registry history
      |
      +-- incompatible --> revise / migrate / version
      |
      +-- compatible
             |
             v
       Register approved schema version
             |
             v
       Generate SpecificRecord classes
             |
             v
       Test writer/reader + Spring Kafka
             |
             v
       Roll out producer/consumer in safe order
~~~

Three principles to remember:

1. **Always specify the read direction.** Compatibility states whether a new or old reader is reading data written by which writer.
2. **Choose policies for the data lifecycle.** If consumers can replay multiple older versions, consider `TRANSITIVE`.
3. **Schema compatibility does not replace business contracts.** Registry does not check topic routing, idempotency, currency semantics, ordering, or side effects.

Combining subject governance, Avro resolution tests, Schema Registry compatibility checks, and Spring Kafka integration tests lets teams evolve message schemas more safely, preserve consumer compatibility, and catch breaking changes before new producers emit records into the system.
