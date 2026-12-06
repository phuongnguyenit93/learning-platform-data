# Single Message Transforms and Predicates

## Objectives

Kafka Connect moves data between Kafka and external systems via source connectors and sink connectors. In many pipelines, data only needs small modifications before being written to Kafka or before being forwarded to a destination system: adding metadata, renaming fields, re-selecting keys, flattening structures, renaming topics, or dropping unneeded records. **Single Message Transforms (SMTs)** allow performing those modifications directly inside Kafka Connect without writing a separate stream processor.

Predicates apply an SMT only when a record matches a condition—for example, masking data only for the `customers` topic, adding headers only to records with a value, or skipping tombstones. Combining transforms and predicates properly keeps connector configs concise, reusable, and easier to control.

After this lesson, you will be able to:

- Explain where SMTs run in source connectors and sink connectors.
- Distinguish SMTs from converters, serializers, and Kafka Streams.
- Build an SMT chain in the proper execution order.
- Select transforms for keys, values, headers, or topics.
- Configure predicates and `negate` to scope transforms.
- Handle schema-aware records, schemaless data, null values, and tombstones.
- Test SMT configurations before deploying connectors.
- Recognize when logic should move to Kafka Streams or a dedicated application.

## 1. What is an SMT?

An SMT is an operation that transforms one Kafka Connect record at a time. Each transform takes a record and returns a modified record, or `null` to drop the record. SMTs are usually configured directly on the connector using `transforms` and `transforms.<alias>.*` properties.

An SMT can modify:

- The key or value of a record.
- The schema and data within the key/value.
- Kafka headers.
- Topic name, partition, or timestamp metadata of a record.
- Whether to keep or drop the record.

SMTs fit small, stateless transformations across individual records. Examples include renaming `customer_name` to `name`, adding a `source_system` field, masking an `email` field, or routing records from `orders.raw` to `orders.normalized`.

### 1.1. Where do SMTs sit in the pipeline?

A source connector produces a `SourceRecord`; Kafka Connect applies the SMT chain before the converter translates the record to wire format and the producer sends it to Kafka. A sink connector receives records from Kafka; the converter turns bytes into the Connect data model, SMTs are applied, and then the sink task receives the transformed record.

```mermaid
flowchart LR
    subgraph Source[Source connector]
        A[Database / API] --> B[Source task]
        B --> C[SourceRecord]
        C --> D[Source SMT chain]
        D --> E[Converter]
        E --> F[Kafka producer]
    end
    F --> G[(Kafka topic)]
    subgraph Sink[Sink connector]
        G --> H[Kafka consumer]
        H --> I[Converter]
        I --> J[Sink SMT chain]
        J --> K[Sink task]
        K --> L[Database / Search / Storage]
    end
```

SMTs execute inside the Kafka Connect worker, on the connector task's processing thread. Therefore, CPU-heavy or misconfigured transforms can lower task throughput. An SMT is not an independent service and does not create a separate consumer group.

### 1.2. How do source SMTs and sink SMTs differ?

| Position | Input record to transform | Where result is used | Examples |
|---|---|---|---|
| Source SMT | Record created by source task | Before record is written to Kafka | Add `source_system`, rename topic, drop sensitive fields before publishing |
| Sink SMT | Record read from Kafka and decoded by converter | Before record is passed to sink task | Rename fields to match DB schema, filter records, extract key/value for sink |

Source SMTs do not retroactively alter data already in Kafka. Sink SMTs do not write transformed records back into the source topic; they only alter the record handed to the sink connector. To persist transformed records into another topic, use a source pipeline, Kafka Streams, or a connector/application with explicit publishing behavior.

## 2. Distinguishing SMT, converter, and Kafka Streams

These three mechanisms are often confused because all three can change how data is represented.

| Mechanism | Primary responsibility | Processing scope |
|---|---|---|
| Converter | Translates between Kafka Connect data model and Kafka byte format | Record serialization/deserialization |
| SMT | Transforms a Connect record within the connector pipeline | One record at a time, stateless across records |
| Kafka Streams | Implements stream processing such as filter, join, aggregate, window, state store | Record streams, stateful and multi-topic capable |

Converters such as `JsonConverter`, `AvroConverter`, or `ProtobufConverter` define how records are encoded/decoded. SMTs receive Connect `Schema` and `Struct`, or schemaless data like `Map`; they do not directly manipulate wire-format byte payloads.

SMTs fit local, simple changes. If you need to join two topics, aggregate by key, window over time, enrich from state, or execute multi-branch logic, use Kafka Streams or a dedicated processing application.

## 3. Configuring an SMT chain

A connector declares a list of aliases in the `transforms` property. Each alias has a `type` and its own configuration properties.

```properties
transforms=AddSource,MaskEmail,RouteOrders

transforms.AddSource.type=org.apache.kafka.connect.transforms.InsertField$Value
transforms.AddSource.static.field=source_system
transforms.AddSource.static.value=order-service

transforms.MaskEmail.type=org.apache.kafka.connect.transforms.MaskField$Value
transforms.MaskEmail.fields=email

transforms.RouteOrders.type=org.apache.kafka.connect.transforms.RegexRouter
transforms.RouteOrders.regex=^orders\.raw$
transforms.RouteOrders.replacement=orders.normalized
```

The order of aliases in `transforms` is the execution order. In the example, `InsertField` runs first, `MaskField` runs next, and finally `RegexRouter` renames the topic. If an earlier transform alters record structure, subsequent transforms see the new structure.

Aliases are arbitrary names chosen by the configurator; `AddSource`, `MaskEmail`, and `RouteOrders` are not Java class names. `type` identifies the SMT implementation.

### 3.1. Connector configuration example via REST API

The Kafka Connect REST API accepts connector configs as JSON. Values inside `config` are typically strings, including lists and numbers:

```http
POST /connectors
Content-Type: application/json
```

```json
{
  "name": "orders-source",
  "config": {
    "connector.class": "com.example.OrderSourceConnector",
    "tasks.max": "2",
    "topic": "orders.raw",
    "transforms": "AddSource,RouteOrders",
    "transforms.AddSource.type": "org.apache.kafka.connect.transforms.InsertField$Value",
    "transforms.AddSource.static.field": "source_system",
    "transforms.AddSource.static.value": "order-service",
    "transforms.RouteOrders.type": "org.apache.kafka.connect.transforms.RegexRouter",
    "transforms.RouteOrders.regex": "^orders\\.raw$",
    "transforms.RouteOrders.replacement": "orders.normalized"
  }
}
```

Replace `connector.class`, topic, and plugin-specific properties with those of an actual connector. When using the REST API, endpoints, authentication, and TLS must match the Connect cluster configuration. Never put passwords/tokens in committed config files; use a `ConfigProvider` or secret management deployed for Connect workers.

### 3.2. Alias naming rules

- Use descriptive names expressing intent: `MaskPII`, `AddSource`, `RouteOrders`.
- Do not use dots inside aliases because dots separate configuration properties.
- Each alias appears once in the `transforms` list.
- Every alias must have a valid `transforms.<alias>.type`.
- Verify spelling of aliases in `predicate` and related properties.

## 4. Common built-in SMTs

Kafka Connect includes many SMTs in the `org.apache.kafka.connect.transforms` package. Class names and `$Key`/`$Value` variants must be spelled accurately.

| SMT | Effect | Use case |
|---|---|---|
| `InsertField` | Adds a field from topic/partition/offset/timestamp or static value | Adds source and metadata into value |
| `ReplaceField` | Selects, excludes, or renames fields | Standardizes schema for destination system |
| `MaskField` | Replaces selected field values with an appropriate mask value | Reduces sensitive data exposure in pipeline |
| `ExtractField` | Extracts one field as the new key or value | Unwraps an envelope or picks a single attribute |
| `ValueToKey` | Builds key from one or more value fields | Selects business key for partitioning |
| `HoistField` | Wraps entire key/value into a field | Creates a simple envelope |
| `Flatten` | Flattens nested structures | Fits sinks with nested-field limitations |
| `Cast` | Changes type of one or more fields | Standardizes data types |
| `RegexRouter` | Changes topic using a regular expression | Routes topics by naming rules |
| `TimestampRouter` | Generates target topic from timestamp | Splits data by day/month |
| `SetSchemaMetadata` | Sets schema name or version | Standardizes schema metadata |
| `InsertHeader` | Adds header with static configured value | Adds transport metadata |
| `HeaderFrom` | Copies/moves fields between key/value and headers per supported config | Moves metadata between payload and headers |
| `Filter` | Drops record when transform is applied | Discards records matching a predicate |

These SMTs transform per record. Read the documentation for your running Kafka Connect version to confirm properties, schema support, and null behavior for each transform.

## 5. Choosing `$Key` and `$Value` variants

Several SMTs provide variants to operate on keys or values:

```properties
transforms.RenameValue.type=org.apache.kafka.connect.transforms.ReplaceField$Value
transforms.RenameKey.type=org.apache.kafka.connect.transforms.ReplaceField$Key
```

- `$Key` transforms the record's key.
- `$Value` transforms the record's value.
- Some SMTs operate on topics or headers and have no suffix, such as `RegexRouter`, `TimestampRouter`, `InsertHeader`, and `Filter`.

Configuring `$Key` instead of `$Value` by mistake can cause type errors or transform the wrong part of the record. Always inspect the record key/value structure before choosing an SMT.

## 6. Adding metadata with `InsertField`

`InsertField` adds fields to the key or value. Common value sources include static values and Kafka Connect record metadata.

Example adding source system name and source topic to the value:

```properties
transforms=AddMetadata
transforms.AddMetadata.type=org.apache.kafka.connect.transforms.InsertField$Value
transforms.AddMetadata.static.field=source_system
transforms.AddMetadata.static.value=crm
transforms.AddMetadata.topic.field=source_topic
```

The transformed record might look like:

```json
{
  "customerId": "CUS-1001",
  "name": "An",
  "source_system": "crm",
  "source_topic": "customers.raw"
}
```

New fields must not collide with existing fields. If schemas are enabled, the transform updates the schema accordingly. If source values can be null, use a predicate or design the pipeline so the transform is not invoked on tombstones.

## 7. Selecting fields with `ReplaceField`

`ReplaceField` supports three main operations:

- `include`: keeps only the listed fields.
- `exclude`: drops the listed fields.
- `renames`: renames fields via `old:new` pairs.

Example dropping internal fields and renaming fields:

```properties
transforms=NormalizeCustomer
transforms.NormalizeCustomer.type=org.apache.kafka.connect.transforms.ReplaceField$Value
transforms.NormalizeCustomer.exclude=internalNote,debugToken
transforms.NormalizeCustomer.renames=customer_name:name,created_on:createdAt
```

If using `include`, confirm every field required by the sink is kept. When renaming, update schemas and related consumer contracts. Do not drop a field just because the current sink does not use it if other consumers on the topic depend on that field.

## 8. Masking data with `MaskField`

`MaskField` replaces selected field values with a default or type-appropriate replacement value. If the default replacement is `null`, the field in the schema must allow null; for required fields, configure a valid type-matching replacement. It helps reduce data exposure in a pipeline, though it is not a complete security solution.

```properties
transforms=MaskPII
transforms.MaskPII.type=org.apache.kafka.connect.transforms.MaskField$Value
transforms.MaskPII.fields=email,phoneNumber
```

Before/after example:

```json
// Before
{"customerId":"CUS-01","email":"an@example.com","phoneNumber":"0900000000"}

// After (illustrative; mask value depends on data type and configuration)
{"customerId":"CUS-01","email":null,"phoneNumber":null}
```

Check masking behavior for strings, numbers, booleans, optional fields, and schemas. The JSON example above illustrates optional fields accepting `null`; with required fields in a schema, configure a type-matching replacement rather than null. If you need partial string masking per business rules, built-in SMTs may be insufficient; use a custom SMT or process data before it enters Kafka.

Do not rely on sink SMTs to protect data already written to Kafka. If sensitive data is already present in the source topic, other consumers can still read it. Enforce data minimization and ACLs at the source boundary.

## 9. Building keys with `ValueToKey` and `ExtractField`

`ValueToKey` takes one or more fields from the value to build the key. Key selection affects partition routing and ordering.

```properties
transforms=CreateCustomerKey,KeepCustomerId
transforms.CreateCustomerKey.type=org.apache.kafka.connect.transforms.ValueToKey
transforms.CreateCustomerKey.fields=customerId

transforms.KeepCustomerId.type=org.apache.kafka.connect.transforms.ExtractField$Key
transforms.KeepCustomerId.field=customerId
```

After `ValueToKey`, the key is a Connect `Struct`/`Map` containing `customerId`. `ExtractField$Key` then extracts the `customerId` value itself as a simple key. If only one key field is needed and the serializer supports the struct, you can stop after the first transform; chaining both steps makes the key a scalar.

Choose only stable, meaningful keys—typically aggregate/business IDs. Do not use fields that change over time if events for the same entity must stay on the same partition.

## 10. Changing structure with `HoistField` and `Flatten`

### 10.1. `HoistField`

`HoistField` wraps the entire current key/value inside a new field. Example:

```properties
transforms=WrapPayload
transforms.WrapPayload.type=org.apache.kafka.connect.transforms.HoistField$Value
transforms.WrapPayload.field=payload
```

Value before:

```json
{"orderId":"ORD-1001","status":"CREATED"}
```

Value after:

```json
{"payload":{"orderId":"ORD-1001","status":"CREATED"}}
```

### 10.2. `Flatten`

`Flatten` turns nested structures into flat fields. A delimiter can be configured:

```properties
transforms=FlattenOrder
transforms.FlattenOrder.type=org.apache.kafka.connect.transforms.Flatten$Value
transforms.FlattenOrder.delimiter=__
```

Value before:

```json
{
  "orderId":"ORD-1001",
  "customer":{"id":"CUS-01","region":"south"}
}
```

Value after (illustrative):

```json
{
  "orderId":"ORD-1001",
  "customer__id":"CUS-01",
  "customer__region":"south"
}
```

Flattening can cause colliding field names if the source structure is poorly designed. Choose a delimiter that does not clash with existing field names and verify the sink's schema/column mapping.

## 11. Changing data types with `Cast`

`Cast` converts one or more fields to new types. The `spec` property declares fields and target types:

```properties
transforms=CastAmounts
transforms.CastAmounts.type=org.apache.kafka.connect.transforms.Cast$Value
transforms.CastAmounts.spec=quantity:int32,totalAmount:int64
```

Supported target types include primitive types defined by the Connect data model such as `int8`, `int16`, `int32`, `int64`, `float32`, `float64`, `boolean`, and `string` (depending on the transform/version). Check source types, null values, and overflow or parse failure risks.

Do not use `Cast` to change semantics. For example, converting `amount` from VND to USD is not a type cast; it requires business currency conversion with exchange rates and separate metadata.

## 12. Changing topics with `RegexRouter` and `TimestampRouter`

### 12.1. `RegexRouter`

`RegexRouter` uses Java regular expressions to modify the topic name:

```properties
transforms=RouteByPrefix
transforms.RouteByPrefix.type=org.apache.kafka.connect.transforms.RegexRouter
transforms.RouteByPrefix.regex=^sales\.(.*)$
transforms.RouteByPrefix.replacement=archive.$1
```

For example, `sales.orders` becomes `archive.orders`. This SMT alters the record's topic metadata; it does not copy records to a destination topic with a separate producer. Kafka Connect publishes the transformed source record to the new topic, or the sink task receives the record with the altered topic.

When routing to a new topic, ensure the target topic exists or broker auto-create is permitted by policy. Verify target topic ACLs and retention. If the regex does not match, the topic remains unchanged.

### 12.2. `TimestampRouter`

`TimestampRouter` generates topic names based on the record's timestamp:

```properties
transforms=RouteByDay
transforms.RouteByDay.type=org.apache.kafka.connect.transforms.TimestampRouter
transforms.RouteByDay.topic.format=events-${timestamp}
transforms.RouteByDay.timestamp.format=yyyyMMdd
```

For example, a record with a timestamp on 2026-11-20 can be routed to `events-20261120`. The outcome depends on the record timestamp and configured format. If timestamps can be null or unexpected, define the behavior and policy for that connector.

Splitting topics by day can rapidly multiply topic and partition counts. Account for retention, metadata overhead, ACLs, topic provisioning, and how consumers subscribe (e.g., patterns) before picking this strategy.

If formatting depends on timezone, synchronize Connect worker timezones and explicitly document UTC/local time conventions in the contract. Do not let workers with different timezones generate different topic names for the same instant.

## 13. Headers: `InsertHeader` and `HeaderFrom`

Headers suit transport metadata such as correlation IDs, content types, or record provenance. Avoid putting large payloads or secrets into headers.

### 13.1. `InsertHeader`

Adds a header with a configured value:

```properties
transforms=AddEnvironment
transforms.AddEnvironment.type=org.apache.kafka.connect.transforms.InsertHeader
transforms.AddEnvironment.header=environment
transforms.AddEnvironment.value=staging
```

The header `environment=staging` is added to the record. This is a static config value, not automatically inferred from the runtime environment unless configured accordingly.

### 13.2. `HeaderFrom`

`HeaderFrom` copies or moves fields between key/value and headers according to `fields`, `headers`, and `operation`. Example moving/copying `correlationId` from the value into a header:

```properties
transforms=CopyCorrelation
transforms.CopyCorrelation.type=org.apache.kafka.connect.transforms.HeaderFrom$Value
transforms.CopyCorrelation.fields=correlationId
transforms.CopyCorrelation.headers=correlation-id
transforms.CopyCorrelation.operation=copy
```

`copy` keeps the field in the value and creates the header; `move` transfers the field per transform semantics. When using `move`, downstream consumers will no longer see the field in the payload. Check mapping behavior when configuring multiple fields and when schemas are enabled.

## 14. What is a predicate?

A predicate is a boolean condition evaluated on a Connect record. Predicates do not transform records themselves; they decide whether an SMT is applied.

Kafka Connect includes several built-in predicates, commonly:

| Predicate | Match condition | Example |
|---|---|---|
| `TopicNameMatches` | Topic name matches regex | Apply transform only to `customers.*` |
| `HasHeaderKey` | Record has the specified header key | Process only records carrying header `pii` |
| `RecordIsTombstone` | Record value is null | Identify tombstones in compacted topics |

Predicates are declared by alias in `predicates`, then attached to a transform via `transforms.<alias>.predicate`. `transforms.<alias>.negate=true` inverts the match condition for that transform.

### 14.1. Configuring a topic predicate

Example masking email only when records come from `customers.raw`:

```properties
predicates=IsCustomerTopic
predicates.IsCustomerTopic.type=org.apache.kafka.connect.transforms.predicates.TopicNameMatches
predicates.IsCustomerTopic.pattern=^customers\.raw$

transforms=MaskEmail
transforms.MaskEmail.type=org.apache.kafka.connect.transforms.MaskField$Value
transforms.MaskEmail.fields=email
transforms.MaskEmail.predicate=IsCustomerTopic
```

Records from other topics do not match the predicate, so `MaskEmail` does not run. The predicate checks only the topic name; it does not inspect `customerId` or payload contents.

### 14.2. Inverting conditions with `negate`

To mask across all topics except `customers.raw`, use:

```properties
transforms.MaskEmail.predicate=IsCustomerTopic
transforms.MaskEmail.negate=true
```

When the predicate matches, `negate=true` causes the transform to be skipped; when the predicate does not match, the transform runs. `negate` belongs to the transform configuration, not the shared predicate configuration. One predicate can be reused by multiple SMTs with different `negate` settings.

### 14.3. Header predicate

Example routing only records that carry the `route-to-archive` header:

```properties
predicates=MarkedForArchive
predicates.MarkedForArchive.type=org.apache.kafka.connect.transforms.predicates.HasHeaderKey
predicates.MarkedForArchive.name=route-to-archive

transforms=ArchiveRoute
transforms.ArchiveRoute.type=org.apache.kafka.connect.transforms.RegexRouter
transforms.ArchiveRoute.regex=^orders\.raw$
transforms.ArchiveRoute.replacement=orders.archive
transforms.ArchiveRoute.predicate=MarkedForArchive
```

`HasHeaderKey` only checks whether the header key is present, not the header's value. If routing decisions affect security or tenant isolation, validate header values and origins at an appropriate layer; built-in predicates alone may be insufficient.

### 14.4. Tombstone predicate

In compacted topics, a tombstone is a record with a key and a null value. Use `RecordIsTombstone` to apply a transform only to tombstones, or combine with `negate` to skip tombstones when a transform does not handle null values.

```properties
predicates=IsTombstone
predicates.IsTombstone.type=org.apache.kafka.connect.transforms.predicates.RecordIsTombstone

transforms=SomeTransform
transforms.SomeTransform.type=org.apache.kafka.connect.transforms.InsertHeader
transforms.SomeTransform.header=record-kind
transforms.SomeTransform.value=normal
transforms.SomeTransform.predicate=IsTombstone
transforms.SomeTransform.negate=true
```

The example above applies `InsertHeader` only to non-tombstone records. Tombstones are preserved intact, avoiding accidentally altering null values or breaking key-deletion semantics in compacted topics.

### 14.5. Dropping records with `Filter`

`Filter` returns `null` when applied, dropping the record from the connector pipeline. Attach a predicate to drop only targeted records:

```properties
predicates=IsInternalTopic
predicates.IsInternalTopic.type=org.apache.kafka.connect.transforms.predicates.TopicNameMatches
predicates.IsInternalTopic.pattern=^internal\\..*$

transforms=DropInternal
transforms.DropInternal.type=org.apache.kafka.connect.transforms.Filter
transforms.DropInternal.predicate=IsInternalTopic
```

In this example, records from topics starting with `internal.` are dropped at this SMT position. For a source connector, dropped records are not written to Kafka; for a sink connector, records are not delivered to the sink task. If using `negate=true`, `Filter` runs on records *not* matching the predicate and could drop almost all data outside the selected scope. Test both matching and non-matching cases before deploying.

## 15. Combining multiple predicates and transforms

Each SMT can attach one predicate. If you need compound conditional logic like `topic=A AND header=B AND value.field=C`, you can:

- Chain multiple transforms, each with its own predicate.
- Write a custom SMT with specialized predicate logic.
- Move complex logic into Kafka Streams or a dedicated application.

Do not assume you can write arbitrary boolean expressions inside the `predicate` property. Built-in predicates are simple conditions of supported types. If complex AND/OR/NOT logic is needed, design the combinations explicitly and test every branch.

Example chain:

```properties
predicates=IsOrderTopic,HasTenantHeader
predicates.IsOrderTopic.type=org.apache.kafka.connect.transforms.predicates.TopicNameMatches
predicates.IsOrderTopic.pattern=^orders\..*$
predicates.HasTenantHeader.type=org.apache.kafka.connect.transforms.predicates.HasHeaderKey
predicates.HasTenantHeader.name=tenant-id

transforms=AddSource,MaskPII,RouteArchive

transforms.AddSource.type=org.apache.kafka.connect.transforms.InsertField$Value
transforms.AddSource.static.field=source_system
transforms.AddSource.static.value=erp
transforms.AddSource.predicate=IsOrderTopic

transforms.MaskPII.type=org.apache.kafka.connect.transforms.MaskField$Value
transforms.MaskPII.fields=customerEmail
transforms.MaskPII.predicate=HasTenantHeader

transforms.RouteArchive.type=org.apache.kafka.connect.transforms.RegexRouter
transforms.RouteArchive.regex=^orders\.history$
transforms.RouteArchive.replacement=orders.archive
transforms.RouteArchive.predicate=IsOrderTopic
```

In the example, each transform has its own condition. `AddSource` runs only for topics starting with `orders.`; `MaskPII` runs only if header `tenant-id` is present; `RouteArchive` runs on topics matching `IsOrderTopic`, and its anchored regex only renames `orders.history`. Because `RouteArchive` comes after `AddSource` and `MaskPII`, its condition is evaluated against the record at the moment that transform executes. If an earlier transform alters the topic or headers, later predicates observe the modified values.

## 16. Schema-aware and schemaless records

Kafka Connect's internal data model represents records using a schema and a value. Depending on converters and connectors, the value can be a schemed `Struct` or schemaless data like a `Map`.

SMTs must match the actual data representation:

- Schemed `Struct`: transforms typically update both schema and value.
- Schemaless `Map`: transforms manipulate the map; there is no schema for runtime type checking.
- Primitive/scalar: only SMTs supporting that type can apply.
- `null` value: may be a tombstone, not equivalent to an empty object.

If the converter uses `schemas.enable=true` with JSON, values typically carry the schema/payload envelope in Connect JSON format. If using `schemas.enable=false`, records are usually represented schemaless. An SMT configuration built for `Struct` may fail on `Map`, and vice versa.

### 16.1. Checking schemas before and after transforms

When adding/removing/renaming fields, verify:

- Does the new schema have fields with the expected names and types?
- Are optional/default attributes preserved properly?
- Is a removed field still referenced by the sink mapping?
- Do Avro/Protobuf converters require schema evolution / Registry compatibility?
- Do downstream consumers still depend on the old schema?

An SMT alters the record's Connect schema inside the pipeline; it does not automatically register new schemas in every Schema Registry or guarantee compatibility with external consumers. Serializers/converters and schema management must still be configured properly.

## 17. Null values, tombstones, and safe predicates

A tombstone is a record with a key and a null value, typically used to delete keys from compacted topics. Never turn a tombstone into an empty object or insert values when the goal is to preserve deletion semantics.

Some SMTs require non-null values. If records can be tombstones, use `RecordIsTombstone` to skip incompatible transforms:

```properties
predicates=IsTombstone
predicates.IsTombstone.type=org.apache.kafka.connect.transforms.predicates.RecordIsTombstone

transforms=FlattenValue
transforms.FlattenValue.type=org.apache.kafka.connect.transforms.Flatten$Value
transforms.FlattenValue.delimiter=.
transforms.FlattenValue.predicate=IsTombstone
transforms.FlattenValue.negate=true
```

The predicate matches tombstones, and `negate=true` ensures `FlattenValue` runs only on non-tombstone records. Tombstones pass through the chain untouched by Flatten.

If a connector or custom transform fails to preserve null semantics, compacted sinks may fail to delete data as expected. Test both regular records and tombstones.

## 18. Custom SMTs

When built-in transforms do not meet requirements, you can write a custom Java SMT using the Kafka Connect API. An SMT typically implements `Transformation<R extends ConnectRecord<R>>`, providing `configure()`, `apply()`, `config()`, and `close()`.

Skeleton example adding a header:

```java
import java.util.Map;

import org.apache.kafka.common.config.ConfigDef;
import org.apache.kafka.connect.connector.ConnectRecord;
import org.apache.kafka.connect.header.ConnectHeaders;
import org.apache.kafka.connect.header.Headers;
import org.apache.kafka.connect.transforms.Transformation;

public class AddSourceHeader<R extends ConnectRecord<R>>
        implements Transformation<R> {

    private String headerName;
    private String headerValue;

    @Override
    public void configure(Map<String, ?> configs) {
        this.headerName = (String) configs.get("header.name");
        this.headerValue = (String) configs.get("header.value");
    }

    @Override
    public R apply(R record) {
        Headers headers = new ConnectHeaders(record.headers());
        headers.addString(headerName, headerValue);
        return record.newRecord(
                record.topic(), record.kafkaPartition(),
                record.keySchema(), record.key(),
                record.valueSchema(), record.value(),
                record.timestamp(), headers);
    }

    @Override
    public ConfigDef config() {
        return new ConfigDef()
                .define("header.name", ConfigDef.Type.STRING,
                        ConfigDef.Importance.HIGH, "Header name")
                .define("header.value", ConfigDef.Type.STRING,
                        ConfigDef.Importance.HIGH, "Header value");
    }

    @Override
    public void close() {
        // Release resources if the transform opened any.
    }

    @Override
    public String version() {
        return "1.0.0";
    }
}
```

This is an illustrative skeleton; production classes must validate configs are non-null/non-empty, decide policy when headers already exist, and test schema/header behavior on the target Kafka Connect version. The example constructs a new `ConnectHeaders` and calls `newRecord()` to avoid mutating the input record's headers in place. Generic wrappers or separate key/value classes can be used depending on the transform. Package the plugin as a JAR, install it in the plugin path of every worker in the Connect cluster, and perform a rolling restart per deployment procedure.

Custom SMTs must be lightweight, thread-safe in the way Kafka Connect uses instances, and hold no business state across records. If caching, network calls, or stateful processing are required, consider a separate service or Kafka Streams.

## 19. Performance and operations

SMTs execute synchronously inside connector tasks, so the cost of each transform adds to pipeline latency and CPU usage. A long chain with complex regexes, repeated JSON parsing, or heavy operations can degrade task throughput.

Recommendations:

- Configure only transforms that are genuinely needed.
- Order transforms so the same data is not parsed or transformed multiple times.
- Avoid overly broad regexes or catastrophic backtracking.
- Never make HTTP or database calls from an SMT.
- Use predicates to avoid running unnecessary transforms on every record.
- Test large payloads, complex schemas, and tombstones.
- Monitor task errors, throughput, batch sizes, record processing latency, and worker CPU/GC.
- Ensure every worker has the same plugin JAR and version when using custom SMTs.

Predicates skip running a transform on non-matching records, though the predicate itself is still evaluated per record. Do not build dozens of intricate predicates if an explicit routing or stream processing stage is clearer.

## 20. Hands-on: normalizing and routing records conditionally

The lab uses a mock source connector or a JDBC/HTTP connector in a test environment. The goal is to add metadata, mask sensitive fields, apply only to the customer topic, and change the output topic.

### 20.1. Source connector configuration

```properties
name=customers-source
connector.class=org.example.CustomersSourceConnector
tasks.max=1
topic=customers.raw

predicates=CustomerTopic
predicates.CustomerTopic.type=org.apache.kafka.connect.transforms.predicates.TopicNameMatches
predicates.CustomerTopic.pattern=^customers\.raw$

transforms=AddSource,MaskPII,RouteCustomers

transforms.AddSource.type=org.apache.kafka.connect.transforms.InsertField$Value
transforms.AddSource.static.field=source_system
transforms.AddSource.static.value=crm
transforms.AddSource.predicate=CustomerTopic

transforms.MaskPII.type=org.apache.kafka.connect.transforms.MaskField$Value
transforms.MaskPII.fields=email,phone
transforms.MaskPII.predicate=CustomerTopic

transforms.RouteCustomers.type=org.apache.kafka.connect.transforms.RegexRouter
transforms.RouteCustomers.regex=^customers\.raw$
transforms.RouteCustomers.replacement=customers.normalized
transforms.RouteCustomers.predicate=CustomerTopic
```

`org.example.CustomersSourceConnector` is a placeholder; substitute a real connector in the lab. Confirm the connector emits source records with schemas/values compatible with the SMTs.

### 20.2. Verifying output

Read the `customers.normalized` topic and verify:

- Records were routed from `customers.raw`.
- Field `source_system` has value `crm`.
- `email` and `phone` have been masked as configured.
- Records not matching the predicate were not altered by `MaskPII`.
- Keys, timestamps, and headers were not altered unexpectedly.

### 20.3. Testing negated predicates

Change:

```properties
transforms.MaskPII.negate=true
```

Test on a connector capable of emitting records from both `customers.raw` and another topic. Observe that the transform runs only on records not matching `CustomerTopic`. If the connector only emits `customers.raw`, the predicate always matches and `negate=true` prevents `MaskPII` from running on any record. Note clearly that this tests condition inversion, not a production security policy.

### 20.4. Testing tombstones

Send a record with key `CUS-01` and a null value into a compacted topic. Confirm the value transform was skipped by the predicate and the tombstone retained its null value. If using a console producer, use the proper flags for sending null values in your CLI version; verify the actual record using an appropriate consumer.

## 21. Checking configurations and troubleshooting

Kafka Connect provides a REST API to inspect connector/task status and configurations:

```bash
curl http://localhost:8083/connectors/customers-source/config
curl http://localhost:8083/connectors/customers-source/status
```

Common errors:

| Symptom | Cause | Resolution |
|---|---|---|
| Connector fails to start, class not found | SMT plugin missing on worker/plugin path or wrong `type` | Check class name, JARs, and plugin discovery on every worker |
| `Invalid value` or config error | Wrong property, alias, or value type | Check config reference for your exact Kafka version |
| Transform does not run | Predicate does not match, wrong predicate alias, or `negate` inverted condition | Check topic/header/value at the moment the transform executes |
| Transform runs on unintended topics | Regex too broad or missing start/end anchors | Use `^`/`$` and test against actual topic names |
| `DataException` when modifying fields | Record schema/value does not match SMT expectations | Check converters, schemas, `Struct`/`Map`, and null values |
| Sink misses field after rename | SMT removed/renamed a field still referenced by sink mapping | Update sink mapping and contract |
| Tombstone disappears or is altered | Transform fails to handle null properly | Use `RecordIsTombstone` predicate and test compaction semantics |
| Throughput drops after adding SMT | Heavy chain or CPU-intensive regex/serialization | Measure each transform, remove redundant steps, or move logic to a stream processor |
| One worker works, another fails | Inconsistent plugin JARs/versions | Synchronize plugin path and rolling-restart workers |
| Target topic missing or unwritable | Missing provisioning/ACL or auto-create disabled | Create topic, grant permissions, and check routing |

When investigating, inspect the connector config, connector/task status, worker logs, and sample records before/after transforms. Do not log sensitive payloads while debugging.

## 22. When are SMTs no longer appropriate?

Move logic to Kafka Streams or a dedicated application when you need:

- Joining multiple topics or enriching from reference tables.
- Aggregations, windows, or state stores.
- Stateful time-based deduplication.
- Multi-branch business rules needing independent versioning and testing.
- Calling external services or executing workflows with separate retries.
- Heavy computation or scaling/monitoring independent of connector tasks.
- Emitting multiple output records from one input based on complex logic.

SMTs work best when transformations are short, local, deterministic, and simple to configure. Keeping SMTs small keeps connectors operable and prevents connector configs from turning into hidden business applications.

## 23. Production checklist

- [ ] Identified whether SMTs run at the source or sink boundary.
- [ ] Distinguished converters from SMTs and selected the right data model.
- [ ] `transforms` list is in the right order with unique aliases.
- [ ] Every alias has a valid `type` and required properties.
- [ ] Used `$Key`/`$Value` matching the record part to transform.
- [ ] Predicate aliases are declared in `predicates` and referenced accurately.
- [ ] Tested `negate` on both matching and non-matching cases.
- [ ] Regexes are anchored and tested against real topic names.
- [ ] Both schema-aware and schemaless records verified if the pipeline supports both.
- [ ] Null values/tombstones preserve proper semantics.
- [ ] Sensitive fields are handled at the right boundary; sink SMTs do not replace source ACLs/data minimization.
- [ ] Target topics have appropriate retention, partitions, and ACLs.
- [ ] Custom SMT plugin JARs are installed uniformly on every worker.
- [ ] Pre/post-transform record tests exist and task errors/throughput are monitored.
- [ ] Stateful or complex logic has been moved to Kafka Streams or an appropriate application.

## 24. Self-check questions

1. Where do SMTs execute in a source connector and in a sink connector?
2. Why does a converter not replace an SMT?
3. How does the declaration order in `transforms` affect the output?
4. When do you use `ReplaceField$Value` versus `ExtractField$Key`?
5. How does `ValueToKey` alter partition routing?
6. How does `RegexRouter` differ from copying records to a new topic with a producer?
7. Do predicates modify records themselves?
8. How does `negate=true` alter when a transform applies?
9. When should `RecordIsTombstone` be used?
10. Why are sink SMTs insufficient to protect PII already written into a source topic?
11. How do schema-aware records differ from schemaless records when running SMTs?
12. When should logic be moved from SMTs to Kafka Streams?

## References

- [Apache Kafka — Kafka Connect: Transformations](https://kafka.apache.org/documentation/#connect_transforms): list of built-in SMTs, transform configurations, and predicates.
- [Apache Kafka — Kafka Connect User Guide](https://kafka.apache.org/documentation/#connect): source/sink connectors, converters, workers, and REST API.
- [Apache Kafka — Connect Data API](https://kafka.apache.org/documentation/#connect_development): `ConnectRecord`, `Schema`, `Struct`, and `Transformation` API.
- [Confluent — Single Message Transforms](https://docs.confluent.io/platform/current/connect/transforms/overview.html): using SMTs, source/sink transforms, and configs.
- [Confluent — Predicates](https://docs.confluent.io/platform/current/connect/transforms/predicates.html): built-in predicates, application conditions, and negate.

> SMTs process one record at the connector boundary; predicates decide which records trigger a transform. Keep chains short, order explicit, protect tombstones/schemas, and test both matching and non-matching branches before deployment.
