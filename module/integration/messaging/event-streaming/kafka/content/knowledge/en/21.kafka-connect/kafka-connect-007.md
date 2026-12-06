# Converters, Serializers, and Schema Boundaries

Kafka only stores keys and values as byte arrays. Brokers do not understand whether a byte array represents JSON, Avro, Protobuf, a string, or a business object. For systems to exchange structured data, producers and consumers must agree on how to encode and decode it.

In standard Kafka applications, Kafka clients use `Serializer` and `Deserializer`. Kafka Connect adds a separate layer called `Converter` to translate between Connect's internal data model and byte arrays stored in Kafka. The two concepts are related but do not directly substitute for one another.

Schemas also have clear boundaries. A schema may exist solely in Kafka Connect's memory, be embedded inside a JSON payload, or be stored in Schema Registry and referenced from an Avro/Protobuf/JSON Schema payload. If the schema is neither transmitted nor stored somewhere consumers can access, consumers only receive data without complete type information.

This lesson explains how to choose appropriate converters, serializers, and schemas for source connectors, sink connectors, and other Kafka applications; how to configure key/value/header converters; how to manage schema evolution; and how to diagnose errors caused by incompatible data formats.

## 1. Distinguishing Kafka client Serializer, Deserializer, and Converter

### 1.1. Kafka client Serializer and Deserializer

A Kafka producer must convert Java objects into byte arrays before sending records to brokers. The **Serializer<T>** interface performs this work. On the consumer side, **Deserializer<T>** converts received byte arrays back into Java objects.

Typical application flow:

~~~mermaid
flowchart LR
    A["Java object"] --> B["Serializer"]
    B --> C["byte[]"]
    C --> D["Kafka broker"]
    D --> E["byte[]"]
    E --> F["Deserializer"]
    F --> G["Java object"]
~~~

Example:

~~~java
props.put(
    ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);
props.put(
    ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);

props.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
props.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
~~~

Producers and consumers must agree on the wire format. If a producer uses an Avro serializer while a consumer uses a String deserializer, the consumer treats Avro bytes as UTF-8 text and will fail or produce meaningless output.

### 1.2. Kafka Connect Converter

Kafka Connect does not pass connector data directly through an application's Kafka client Serializer/Deserializer. Connectors work with Connect's internal data model, consisting of **Schema** and **Object**. Converters translate between that model and byte arrays.

Two main methods of the **Converter** interface:

- **fromConnectData(topic, schema, value):** converts Connect data into a byte array to write to Kafka.
- **toConnectData(topic, value):** converts a byte array read from Kafka into a **SchemaAndValue** for Connect.

Source connector flow:

~~~mermaid
flowchart LR
    A["Source system"] --> B["SourceTask"]
    B --> C["SourceRecord: Schema + Object"]
    C --> D["Converter.fromConnectData"]
    D --> E["byte[] key/value"]
    E --> F["Kafka topic"]
~~~

Sink connector flow:

~~~mermaid
flowchart LR
    A["Kafka topic"] --> B["byte[] key/value"]
    B --> C["Converter.toConnectData"]
    C --> D["SchemaAndValue"]
    D --> E["SinkRecord"]
    E --> F["SinkTask"]
    F --> G["Destination system"]
~~~

A converter is the bridge between the Connect data model and byte formats in Kafka. It is not simply a renamed Kafka client serializer.

### 1.3. Key differences

| Concept | Serializer/Deserializer | Kafka Connect Converter |
|---|---|---|
| Used by | Kafka producer/consumer application | Kafka Connect runtime |
| Encode input | Application object | Connect `Schema` and `Object` |
| Encode output | byte array | byte array |
| Decode input | byte array | byte array |
| Decode output | Application object | `SchemaAndValue` |
| Schema | Managed by serializer/application | Part of the Connect data model and may be represented in wire format by the converter |
| Configuration | `key.serializer`, `value.serializer`, `key.deserializer`, `value.deserializer` | `key.converter`, `value.converter`, `header.converter` |

A Java application may use **KafkaAvroSerializer** and **KafkaAvroDeserializer**, while Kafka Connect uses **AvroConverter**. Both can integrate with the same Schema Registry and the same data format, but they implement different interfaces and operate at different boundaries.

You cannot take the `KafkaAvroSerializer` class and assign it to `value.converter`; Kafka Connect requires a class implementing **org.apache.kafka.connect.storage.Converter**.

## 2. Kafka Connect internal data model

Converters operate on `Schema` and `Object`, so understanding the Connect data model is essential before choosing a format.

### 2.1. Schema describes data types

Connect `Schema` can describe:

- Primitive types: boolean, int8, int16, int32, int64, float32, float64, string, and bytes.
- Array: list of elements sharing the same schema.
- Map: keys and values each with their own schema.
- Struct: record with named fields.
- Optional: field or value that can be absent/null.
- Default value: default when data does not provide the field.
- Metadata: name, version, doc, and parameters.

Example schema for an order:

~~~java
Schema orderSchema = SchemaBuilder.struct()
    .name("com.example.orders.Order")
    .version(2)
    .doc("Order event")
    .field("orderId", Schema.STRING_SCHEMA)
    .field("customerId", Schema.STRING_SCHEMA)
    .field("amount", Decimal.schema(2))
    .field("note", Schema.OPTIONAL_STRING_SCHEMA)
    .build();
~~~

The schema specifies that `orderId` and `customerId` are required strings, `amount` is a logical decimal with scale 2, and `note` may be null.

### 2.2. Struct holds schemed data

With a `Struct` schema, data is constructed against the declared schema:

~~~java
Struct order = new Struct(orderSchema)
    .put("orderId", "ORD-1001")
    .put("customerId", "CUS-42")
    .put("amount", new BigDecimal("125000.00"))
    .put("note", null);
~~~

Field names and data types must match the schema. Calling `put("amount", "125000")` when the schema expects `Decimal` can cause Connect to throw a `DataException` or type error.

### 2.3. Schema and value are separate parts

**SchemaAndValue** wraps a schema and its corresponding value. A value can exist without a schema. This matters greatly for schema-less JSON.

| Schema | Value | Meaning |
|---|---|---|
| String schema | `"hello"` | Typed string |
| Struct schema | `Struct order` | Record with explicit fields and types |
| null schema | Map or primitive | Data without an accompanying Connect schema |
| Optional schema | `null` | Absent value permitted by schema |
| null schema, null value | `null` | Tombstone or null payload depending on context |

Never equate an optional field with a null Kafka record. An optional field is part of a schema inside a record; a tombstone is a Kafka record with a key and a `null` value.

### 2.4. Logical types

Some data has a simple physical type but carries specific business semantics:

| Logical type | Common physical type | Meaning |
|---|---|---|
| Decimal | bytes | Exact decimal number with scale |
| Date | int32 | Days since Unix epoch |
| Time | int32 | Milliseconds since midnight |
| Timestamp | int64 | Milliseconds since Unix epoch |

Logical types allow converters and connectors to preserve semantics. If a converter or connector looks only at the physical type and ignores schema name/parameters, data can be misinterpreted—for example, treating a timestamp as a unitless integer.

## 3. Where do converters sit in the Kafka Connect pipeline?

Connect handles keys, values, and headers independently. Alongside converters are Single Message Transforms (SMTs), which have a different role.

### 3.1. Source connector pipeline

~~~mermaid
flowchart LR
    A["SourceTask.poll()"] --> B["SourceRecord"]
    B --> C["Source SMT chain"]
    C --> D["Key/Value Converter"]
    D --> E["Kafka Producer"]
    E --> F["Kafka topic"]
~~~

The source task creates a **SourceRecord** containing key/value schemas and objects. Source SMTs can change the topic, add fields, filter, or modify records. Then converters serialize keys and values into byte arrays for Kafka Connect to write to the topic.

### 3.2. Sink connector pipeline

~~~mermaid
flowchart LR
    A["Kafka topic"] --> B["Kafka Consumer"]
    B --> C["Key/Value Converter"]
    C --> D["SinkRecord"]
    D --> E["Sink SMT chain"]
    E --> F["SinkTask.put()"]
    F --> G["Destination"]
~~~

The sink connector reads byte arrays from Kafka, converters reconstruct internal schemas/values, SMTs transform the records, and `SinkTask` writes to the destination.

### 3.3. A converter is not an SMT

| Converter | SMT |
|---|---|
| Converts Connect data to byte arrays and back | Transforms a record already in the Connect data model |
| Determines wire format | Determines content/routing changes of a record |
| Applies at the Kafka bytes ↔ Connect boundary | Applies inside the source or sink pipeline |
| Examples: `JsonConverter`, `StringConverter`, `AvroConverter` | Examples: `ReplaceField`, `MaskField`, `ExtractField`, `RegexRouter` |

If you need to change JSON to Avro, the converter is the choice at the serialization boundary. If you need to drop a field, rename a topic, or mask a field, an SMT is more appropriate.

Do not use SMTs to replace a schema registry or wire format. SMTs alone do not guarantee schema evolution across systems.

## 4. Key converter, value converter, and header converter

Kafka Connect allows choosing separate converters for keys and values. Headers have their own separate converter configuration.

| Configuration | Role |
|---|---|
| `key.converter` | Key format |
| `value.converter` | Value format |
| `header.converter` | Format of record header values |

Example using string keys and JSON values:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false
header.converter=org.apache.kafka.connect.storage.SimpleHeaderConverter
~~~

This is useful when the key is a simple ID while the value is a multi-field object.

### 4.1. Worker-level and connector-level configuration

A worker can declare default converters for connectors in the cluster:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=true
~~~

A connector can override its own converters if needed:

~~~json
{
  "name": "orders-sink",
  "config": {
    "connector.class": "com.example.OrdersSinkConnector",
    "tasks.max": "2",
    "topics": "orders",
    "key.converter": "org.apache.kafka.connect.storage.StringConverter",
    "value.converter": "org.apache.kafka.connect.json.JsonConverter",
    "value.converter.schemas.enable": "true"
  }
}
~~~

Worker configuration provides defaults. Connector configuration can override them for that connector. When investigating a record, check both worker config and connector config to see which converter is actually active.

### 4.2. Key and value converters do not need to match

A common choice:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=io.confluent.connect.avro.AvroConverter
value.converter.schema.registry.url=http://schema-registry:8081
~~~

The key uses plain strings, while the value uses Avro with Schema Registry. The two converters operate independently; the key does not have to use Avro as well.

### 4.3. Header converter is a separate boundary

**header.converter** translates header values between Connect headers and byte arrays. Kafka headers have a name and byte value; Connect headers have a name, schema, and object value.

Kafka 4.4 provides **SimpleHeaderConverter** to convert header values and infer certain types like numbers, booleans, arrays, or maps when reading. **StringConverter** also implements `HeaderConverter`, though it only supports strings.

If headers contain complex structures or require explicit schemas, choose an appropriate header converter. Do not assume key/value converters automatically determine how headers are encoded.

## 5. Common converters

### 5.1. Apache Kafka JsonConverter

Class:

~~~text
org.apache.kafka.connect.json.JsonConverter
~~~

**JsonConverter** is built into Apache Kafka and represents Connect data as JSON.

Two primary modes:

- **schemas.enable=true:** JSON includes both schema and payload.
- **schemas.enable=false:** JSON includes only data, without the Connect schema.

Schema-aware configuration example:

~~~properties
key.converter=org.apache.kafka.connect.json.JsonConverter
key.converter.schemas.enable=true
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=true
~~~

A payload with schema typically looks like:

~~~json
{
  "schema": {
    "type": "struct",
    "name": "com.example.orders.Order",
    "fields": [
      {"type": "string", "field": "orderId"},
      {"type": "string", "field": "customerId"},
      {"type": "string", "optional": true, "field": "note"}
    ],
    "optional": false
  },
  "payload": {
    "orderId": "ORD-1001",
    "customerId": "CUS-42",
    "note": null
  }
}
~~~

This is a JSON envelope containing `schema` and `payload`. It is not a plain business JSON object.

When **schemas.enable=false**, the payload contains only data:

~~~json
{
  "orderId": "ORD-1001",
  "customerId": "CUS-42",
  "note": null
}
~~~

The Connect schema is no longer carried in the envelope. Sink connectors receiving the data may see only a `Map` or schemaless value. Some connectors require a schema to create tables or map column types, so schema-less JSON may not satisfy sink requirements.

Do not toggle **schemas.enable** arbitrarily on a topic that already holds data. Changing it alters the wire format and can break older consumers reading new records.

### 5.2. StringConverter

Class:

~~~text
org.apache.kafka.connect.storage.StringConverter
~~~

**StringConverter** supports strings only. When serializing, it ignores the schema and uses `Object.toString()` to produce string bytes. When deserializing, it returns an optional string schema and the string or null.

Configuration:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.storage.StringConverter
~~~

Suitable when:

- The key is a simple ID or name.
- The value is text, log lines, or plain strings.
- The destination application handles parsing the content itself.

Do not use `StringConverter` on a `Struct`/`Map` expecting it to produce fielded JSON. `toString()` is not a JSON serializer and does not guarantee a stable format across classes.

### 5.3. ByteArrayConverter

Class:

~~~text
org.apache.kafka.connect.converters.ByteArrayConverter
~~~

**ByteArrayConverter** is a pass-through converter for byte array data. It is suitable when payloads are already encoded by another system and Connect only needs to forward bytes without interpreting structure.

Configuration:

~~~properties
key.converter=org.apache.kafka.connect.converters.ByteArrayConverter
value.converter=org.apache.kafka.connect.converters.ByteArrayConverter
~~~

Suitable for:

- Binary payloads.
- Pre-serialized data.
- Pipelines that must preserve exact byte representations.

The trade-off is that Connect does not understand schemas or fields inside the payload. SMTs requiring `Struct`/field schemas cannot directly manipulate byte payloads not yet decoded into the Connect data model.

### 5.4. AvroConverter, ProtobufConverter, and JsonSchemaConverter

These converters are typically provided by Confluent Platform or corresponding plugins, rather than being bundled by default in the Apache Kafka distribution.

| Converter | Format | Schema Registry |
|---|---|---|
| `io.confluent.connect.avro.AvroConverter` | Avro | Yes |
| `io.confluent.connect.protobuf.ProtobufConverter` | Protobuf | Yes |
| `io.confluent.connect.json.JsonSchemaConverter` | JSON Schema | Yes |

These converters translate Connect `Schema` to the respective schema format and register or look up schemas in Schema Registry.

Example Avro value and String key:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=io.confluent.connect.avro.AvroConverter
value.converter.schema.registry.url=http://schema-registry:8081
~~~

JSON Schema converter:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=io.confluent.connect.json.JsonSchemaConverter
value.converter.schema.registry.url=http://schema-registry:8081
~~~

Protobuf converter:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=io.confluent.connect.protobuf.ProtobufConverter
value.converter.schema.registry.url=http://schema-registry:8081
~~~

Workers must have the right converter plugin and required dependencies on all workers that can run connector tasks. Simply declaring a class name in config does not install the plugin into the Connect runtime.

### 5.5. Quick comparison

| Converter | Schema in Connect | Schema on wire | Use when |
|---|---|---|---|
| `JsonConverter` + `schemas=true` | Yes | Schema and payload in JSON envelope | Need human-readable JSON while keeping schema |
| `JsonConverter` + `schemas=false` | May exist in source, not sent on wire | JSON data only | Downstream accepts schema-less JSON |
| `StringConverter` | Ignored when encoding | Text bytes | Plain text |
| `ByteArrayConverter` | Does not interpret contents | Preserves byte payload | Binary pass-through |
| `AvroConverter` | Yes | Avro data with schema reference | Schema-governed contract with Schema Registry |
| `ProtobufConverter` | Yes | Protobuf data with schema reference | Protobuf contract |
| `JsonSchemaConverter` | Yes | JSON matching schema format and schema reference | JSON with contract/Schema Registry |

## 6. Schema Registry and schema boundaries

Schema Registry stores schema versions and metadata associated with subjects. Converters use the registry to register or look up schemas when serializing/deserializing.

### 6.1. A converter is not Schema Registry

The two components have distinct roles:

- Converters translate Connect data to byte arrays and back.
- Schema Registry stores schemas, versions, and compatibility policies.
- Brokers store byte arrays; brokers do not inspect or validate schemas inside payloads.

A Kafka topic can hold Avro, JSON, Protobuf, or any format bytes. Brokers do not verify whether a schema matches the payload or whether consumers understand the format.

### 6.2. Wire format may carry a schema ID

With Confluent Schema Registry SerDes, records typically carry a schema ID in the payload framing. Converters use that ID to fetch the schema from the Registry and reconstruct the Connect `Schema`/value.

Thus, whether a consumer can read records depends on:

- Matching converter format.
- Reachable Schema Registry.
- Existing and readable schema ID.
- Compatible converter/plugin versions.
- Proper subject/schema mapping.

If raw bytes are copied to another cluster without replicating the corresponding Schema Registry subjects/versions, consumers may fail with missing schema ID errors.

### 6.3. Schema registration configuration

Example:

~~~properties
value.converter=io.confluent.connect.avro.AvroConverter
value.converter.schema.registry.url=http://schema-registry:8081
value.converter.auto.register.schemas=false
~~~

**auto.register.schemas=false** disables automatic registration of new schemas. Required schemas must then be pre-registered via a schema governance workflow.

Some converters also support:

- **use.latest.version:** uses the latest schema of the subject rather than inferring a new schema from the object.
- **latest.compatibility.strict:** checks compatibility before using the latest schema in certain configurations.
- Subject naming strategy: determines how keys/values map to subjects.

Exact properties vary by converter/plugin. Do not apply an `AvroConverter` property to Apache Kafka's `JsonConverter` unless supported by the plugin docs.

### 6.4. Keys and values can have separate subjects

Key and value schemas are usually managed independently. For example, the `orders` topic has a subject for keys and a subject for values. Changing the value schema does not necessarily mean the key schema must change.

Subject naming strategy affects how schemas are registered and shared across topics. Choose a strategy matching your record-type sharing and organizational versioning workflow.

## 7. Schema evolution

Schema evolution is the process of changing event structure over time while keeping producers and consumers compatible within agreed bounds.

### 7.1. Common changes

| Change | Risk | Approach |
|---|---|---|
| Add optional field | Usually more compatible | Set appropriate optional/default |
| Add required field | Old consumers may not understand or old producers may not supply it | Check compatibility first |
| Remove field | Old consumers may still depend on the field | Keep field deprecated across transition period |
| Rename field | May be treated as delete + add | Use migration/versioned fields |
| Change data type | Usually incompatible | Introduce new field and transform |
| Change logical type | May alter semantics even with same physical type | Verify connector and downstream mapping |
| Change key schema | Can affect partitioning and ordering | Plan a separate migration |

### 7.2. Optional and default are not the same

`Optional` permits null values or omitted fields depending on format. `Default` supplies a fallback value per schema when data omits a field, depending on converter and connector handling.

Example:

~~~java
Schema orderSchema = SchemaBuilder.struct()
    .field("orderId", Schema.STRING_SCHEMA)
    .field("comment", SchemaBuilder.string().optional().build())
    .field("source", SchemaBuilder.string()
        .defaultValue("web")
        .build())
    .build();
~~~

`comment` can be null. `source` defaults to `"web"` if no value is provided. Do not use defaults to mask missing required data when business logic needs to distinguish "unknown" from "default".

### 7.3. Compatibility policy must be chosen per consumer needs

A new schema might be compatible with new consumers reading old data, or old consumers reading new data, or both. Schema Registry typically supports policies such as `BACKWARD`, `FORWARD`, `FULL`, and transitive variants.

| Policy | General meaning |
|---|---|
| `BACKWARD` | Consumers using the new schema can read data written with the previous schema |
| `FORWARD` | Consumers using the old schema can read data written with the new schema |
| `FULL` | Both backward and forward |
| `Transitive` | Checks against multiple prior versions rather than just the immediate previous version |

Choose a policy based on producer/consumer deployment order and data retention. If consumers can lag for days or replay historical data, transitive compatibility may matter more than checking only against the latest version.

### 7.4. Compatibility does not replace contract testing

Schema Registry checks structural compatibility, not every business invariant. For instance, `amount` remains a decimal while its unit changes from VND to USD; the schema has not changed, yet business meaning has.

Maintain contract tests, sample-data validation, and event versioning. Do not treat a successful schema registration as proof that event semantics are valid.

## 8. Key converter affects partitioning and ordering

Kafka producers typically select partitions from serialized key bytes when no explicit partition is specified. Thus, the key converter affects not only format, but also how records are partitioned.

Suppose two converter versions represent the same logical key with different bytes:

- Old converter serializes ID `42` as UTF-8 string `"42"`.
- New converter serializes ID as Avro or a different envelope.
- The hashes of key bytes may differ.
- Records for the same entity can land on different partitions after changing the converter.

Consequences:

- Key-based ordering can break between old and new records.
- Consumers processing the same entity may receive data across multiple partitions.
- Key-based log compaction may keep different byte keys as two separate keys.
- Stream joins based on serialized keys may fail to match.

Before changing a key converter, inspect existing key data, partitioners, compaction, and downstream consumers. Sometimes creating a new topic and performing a controlled migration is safer than changing converters in place.

Value converters also affect schemas and consumer compatibility, whereas key converters directly impact partition mapping when producers partition by key.

## 9. Null values, tombstones, and compacted topics

On topics with log compaction enabled, a record with a key and a `null` value can serve as a tombstone marking the key as deleted.

A tombstone differs from the JSON string `"null"`:

| Payload | Meaning |
|---|---|
| Kafka value = `null` | Tombstone / null payload |
| Bytes containing string `"null"` | A JSON/text string whose content is `"null"` |
| JSON object with field `value: null` | Record containing an object with one null field |
| Optional field null inside Connect `Struct` | Record exists; the field has a null value |

If a converter turns a tombstone into the string `"null"` or an empty object, compacted topics may fail to delete the key as expected. Explicitly test null handling of converters and connectors when using compacted topics or CDC delete events.

In CDC, some connectors represent deletes with tombstones and others with an envelope carrying an operation code. Do not assume every connector uses the same convention.

## 10. Practical configurations for common scenarios

### 10.1. String key, schemed JSON value

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=true
~~~

Use when you want JSON payloads with schema envelopes and string keys.

### 10.2. String key, plain JSON value

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=false
~~~

Use when downstream systems expect plain JSON objects and do not need Connect Schemas in the payload. Verify whether the destination connector accepts schema-less data.

### 10.3. String key, Avro value

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=io.confluent.connect.avro.AvroConverter
value.converter.schema.registry.url=http://schema-registry:8081
value.converter.auto.register.schemas=false
~~~

Use when schemas are centrally governed and registered via a release process. Ensure the `AvroConverter` plugin is installed on every worker.

### 10.4. Binary pass-through

~~~properties
key.converter=org.apache.kafka.connect.converters.ByteArrayConverter
value.converter=org.apache.kafka.connect.converters.ByteArrayConverter
~~~

Use when data is already serialized and Connect just forwards bytes. Field-level SMTs will be limited if payloads are not decoded into the Connect data model.

## 11. Managing converter plugins on workers

Third-party converters must be installed and discovered by the Kafka Connect runtime.

Check:

- Is the converter JAR inside the worker's `plugin.path`?
- Do all workers in the distributed cluster have the same plugin and version?
- Does the converter have transitive dependencies that must be added to the plugin directory?
- Can connector tasks assigned to another worker load the same class?
- Does the class name in config match the exact package and class name?
- If the runtime supports plugin version isolation, is the plugin version declared properly per deployment policy?

`ClassNotFoundException` may appear only when a task moves to another worker if plugins are installed inconsistently. Do not check only the worker initially hosting the connector.

Example `plugin.path` configuration:

~~~properties
plugin.path=/usr/share/java,/opt/kafka-connect-plugins
~~~

After installing a new plugin, run a worker restart/rollout according to your deployment architecture and confirm the plugin is discovered via Connect's REST endpoint.

Do not copy plugin libraries into an application's Kafka client folder assuming Connect will automatically pick them up. Connect workers have their own classloaders and plugin discovery.

## 12. Common errors when converters or schemas mismatch

| Symptom | Possible cause | What to check |
|---|---|---|
| `DataException` during serialization | Value does not match Connect `Schema` | Field types, required/optional, `Struct` schema |
| `Unknown magic byte` | Wrong converter for wire format or bytes lack expected framing | Producer serializer and Connect converter |
| Schema ID not found | Registry lacks schema or URL/credentials wrong | Schema Registry URL, schema replication, and access |
| JSON parse error | Payload is invalid JSON or schema envelope mode mismatched | `schemas.enable`, raw payload |
| Sink does not receive `Struct` | JSON converter running schema-less | `schemas.enable` and connector schema requirements |
| `ClassNotFoundException` converter | Plugin missing on worker or wrong class name | `plugin.path`, plugin JAR, and all workers |
| Value becomes Java object string | Using `StringConverter` for `Map`/`Struct` | Choose Json/Avro/Protobuf converter |
| Key lands in different partition | Serialized key bytes changed | Key converter, partitioner, key encoding |
| Tombstone fails to delete data | Null converted to string or object | Null handling and converter |
| Wrong decimal/date/time | Logical type or scale/units ignored | Schema parameters, converter, and sink mapping |
| One worker succeeds, another fails | Inconsistent plugins/dependencies | Plugin inventory across the entire cluster |
| Header loses type | `HeaderConverter` does not support the data type | `header.converter` and header schema |

### 12.1. Diagnostic workflow

1. Identify whether the record comes from a source connector or a topic read by a sink connector.
2. Determine the effective converter for key, value, and headers.
3. Inspect the byte payload using an appropriate consumer or raw-byte inspection tool.
4. Determine which `Serializer` and wire format the original producer used.
5. Check the schema envelope or schema ID inside the payload.
6. If using Schema Registry, verify URL, subject, schema ID, authentication, and compatibility.
7. Verify internal schema/value types match what the connector expects.
8. Verify converter plugins exist on every worker.
9. Test with a sample record before replaying a large backlog.

Do not try to fix errors by randomly swapping converters in production. Changing converters can give all new records a different wire format from existing data.

## 13. Lab: testing JSON converter and schema boundaries

Goal: observe the difference between JSON with a schema envelope, plain JSON, and `StringConverter`.

### Step 1: Configure the worker

Example worker properties:

~~~properties
bootstrap.servers=localhost:9092
group.id=connect-lab

key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
value.converter.schemas.enable=true
header.converter=org.apache.kafka.connect.storage.SimpleHeaderConverter

config.storage.topic=connect-lab-configs
offset.storage.topic=connect-lab-offsets
status.storage.topic=connect-lab-status

plugin.path=/usr/share/java,/opt/kafka-connect-plugins
~~~

Use dedicated internal topics for the lab. In production, internal topics must have appropriate replication, partitions, and ACLs.

### Step 2: Create a source connector producing Connect Struct data

Use a source connector that emits records with a schema and `Struct`, such as a sample connector or JDBC/CDC connector in the lab environment. Confirm records are published to the topic with the configured key/value converters.

If using `FileStreamSourceConnector`, remember it emits line contents as `String`; it does not automatically construct a `Struct` from JSON text. To test JSON schema envelopes, use a source connector that emits schemed data or a test connector capable of constructing a `Struct`.

### Step 3: Observe JSON with schema

Keep `value.converter.schemas.enable=true`. Read records and inspect that the payload has both `schema` and `payload` sections.

Confirm the schema accurately describes fields, types, optionality, and logical types.

### Step 4: Test schema-less JSON

In the isolated lab environment, set:

~~~properties
value.converter.schemas.enable=false
~~~

Restart the worker or update config per your deployment setup. Observe that the payload now contains only JSON data. Check whether a sink connector still works if it requires a schema.

Never toggle this setting on a production topic whose consumers depend on the old wire format.

### Step 5: Test StringConverter

Change the value converter to `StringConverter` and use a source record with a `String` value. Confirm the byte payload is text. Try passing a `Struct` and observe why `toString()` does not produce a JSON contract.

### Step 6: Test a Schema Registry converter

If the lab includes Confluent Schema Registry and the `AvroConverter` plugin:

~~~properties
key.converter=org.apache.kafka.connect.storage.StringConverter
value.converter=io.confluent.connect.avro.AvroConverter
value.converter.schema.registry.url=http://localhost:8081
~~~

Produce a record with a schema. Inspect the registered schema, subject/version, and schema ID. Test a sink converter reading that record to verify the schema is restored.

### Step 7: Test schema evolution

Add an optional field to a new schema. Verify compatibility policy and older consumers. Then test changing a field type or deleting a field in the lab to observe whether the Registry rejects or accepts it under the policy.

### Step 8: Record results

Record:

- Converter classes for key/value/header.
- Whether worker or connector is overriding the config.
- Actual wire format.
- Whether the schema lives in the payload or Registry.
- Schema subject/version.
- Sink connector outcome.
- Behavior with null/tombstone records.

## 14. Pre-production checklist

- [ ] Distinguished Kafka client `Serializer`/`Deserializer` from Kafka Connect `Converter`.
- [ ] Identified source and sink pipelines.
- [ ] Selected `key.converter` and `value.converter` independently.
- [ ] Defined `header.converter` when records carry important headers.
- [ ] Checked worker-level and connector-level overrides.
- [ ] Intentionally chose schema-aware vs. schema-less JSON.
- [ ] Identified where schemas are stored: envelope, Schema Registry, or schema-less.
- [ ] Verified converter support for logical types, optional fields, and default values.
- [ ] Avro/Protobuf/JSON Schema converter plugins exist on all workers.
- [ ] Schema Registry URL, authentication, subject strategy, and compatibility policy verified.
- [ ] Key serialization does not unintentionally alter partition mapping.
- [ ] Tombstone/null payloads preserve proper semantics.
- [ ] Sink connectors tested with exact Connect `Schema`/values.
- [ ] Contract tests exist across producers, Connect, and downstream consumers.
- [ ] Rollout procedure exists for wire format or schema changes.
- [ ] Logs/metrics exist to detect converter, schema, and plugin errors.

## 15. References

- [Apache Kafka 4.4 – Converter API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/storage/Converter.html)
- [Apache Kafka 4.4 – StringConverter API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/storage/StringConverter.html)
- [Apache Kafka 4.4 – HeaderConverter API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/storage/HeaderConverter.html)
- [Apache Kafka 4.4 – Connect Schema API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/data/Schema.html)
- [Apache Kafka 4.4 – Kafka Connect Configs](https://kafka.apache.org/44/configuration/kafka-connect-configs/)
- [Apache Kafka 4.4 – Kafka Connect User Guide](https://kafka.apache.org/44/kafka-connect/user-guide/)
- [Apache Kafka 4.4 – SourceRecord API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/source/SourceRecord.html)
- [Apache Kafka 4.4 – SinkRecord API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/sink/SinkRecord.html)
- [Confluent – Integrate Schemas from Kafka Connect](https://docs.confluent.io/platform/current/schema-registry/connect.html)
- [Confluent – Kafka Connect User Guide: Converters](https://docs.confluent.io/platform/current/connect/userguide.html)

Converters determine how Connect data is represented as byte arrays; application serializers determine how application objects are encoded. Consumers can only interpret schemas when schemas are transmitted with the data, looked up via a registry, or shared via a consistently governed out-of-band contract. Choose converters according to your data contract, verify keys/values/headers individually, and test schema evolution before changing formats on topics with production consumers.
