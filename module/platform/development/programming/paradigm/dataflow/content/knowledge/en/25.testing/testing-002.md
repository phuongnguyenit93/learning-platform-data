# Checking Type, Schema, and Port Contracts

A dataflow graph executes correctly only when data flowing through every port has the exact shape and meaning expected by the downstream operator. Two nodes may connect cleanly at the technical level yet still be wrong at the business level: a producer sends `amount` in VND while the consumer interprets it in thousands of VND; a source emits timestamps in processing time while a downstream window assumes event time; or a producer adds a new enum value that an older consumer cannot handle.

Therefore, testing dataflow requires verifying multiple layers of contracts:

- **Type contract:** input/output data types that the compiler or runtime can check.
- **Schema contract:** field names, field types, required/optional status, nullability, defaults, enums, and versions.
- **Port contract:** conditions under which a producer's output port validly connects to a consumer's input port.
- **Connector contract:** how sources/sinks serialize, deserialize, acknowledge, retry, partition, order, and manage time.
- **Semantic contract:** units of measurement, keys, timezones, timestamps, null/error semantics, and business invariants.

This lesson belongs to the **Testing** chapter of the `DATAFLOW_PROGRAMMING` module. We will design these contracts, check compatibility before running the graph, validate data at boundaries, and build contract tests, schema tests, property tests, and integration tests to catch wiring bugs early.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish type, schema, port, connector, and semantic contracts.
2. Determine compatibility conditions between an output port and an input port.
3. Validate schema versions, required/optional fields, nullability, defaults, and enums.
4. Evaluate backward/forward compatibility during schema evolution.
5. Test serialization/deserialization and round-trips at connector boundaries.
6. Verify keys, partitions, timestamps, units, ordering, delivery, and error semantics.
7. Design static graph validation and runtime validation.
8. Write contract, negative, property-based, and end-to-end tests for graphs.

## 1. Why do type and schema contracts matter?

Consider a graph that receives order events, transforms them, and writes to a read model:

```mermaid
flowchart LR
    S["Order source"] --> P["Input port: OrderCreated"]
    P --> V["Validate schema and semantics"]
    V --> T["Transform order"]
    T --> Q["Output port: OrderView"]
    Q --> K["Read-model sink"]
```

If the source emits `OrderCreated` missing `orderId`, the transformer cannot build a stable key. If the sink expects `OrderViewV2` while the producer emits `OrderViewV1`, the graph may fail on deserialization or silently drop fields. If `amount` is a `double`, both sides may compile yet interpret units or rounding differently.

A good contract answers:

- What structure and version does the data have?
- Which fields are required, and which may be absent or null?
- Which values are valid within the business domain?
- Which schemas/versions can the producer emit?
- Which schemas/versions can the consumer read?
- Are the two ports compatible in type, schema, key, time, and error semantics?
- Does the connector preserve data across serialization and transport?

### Type safety does not mean semantic safety

The compiler can verify that a `long` connects to a `long`, but it cannot automatically know whether both values share the same unit. For instance, `durationMillis` and `amountMinorUnits` may both be `long`; miswiring them still compiles.

Use domain types/records to represent meaning:

```java
record DurationMillis(long value) {}
record MoneyMinor(long value, String currency) {}
record OrderId(String value) {}
```

Dedicated types make APIs harder to misuse and make contracts easier to read. However, domain ranges still need validation, such as non-negative duration, valid currency, and non-blank ID.

## 2. Type contracts and port contracts

### Type contract

A type contract defines the compile-time types that a stage accepts and returns. For simple dataflow functions:

```java
Function<OrderCreated, OrderView> transform = this::toView;
Predicate<OrderCreated> accepted = this::isValid;
```

The compiler can verify that `transform` takes `OrderCreated` and returns `OrderView`. Wiring a `Function<Customer, Invoice>` where `Function<OrderCreated, OrderView>` is expected is caught at compile time.

Generic types help verify structure at compile time, but Java type erasure removes certain generic information at runtime. For example, `List<Order>` and `List<Customer>` both have runtime class `List.class`; if a graph is configured dynamically, passing only `Class<?>` is insufficient to check the element type inside a collection.

### Port contract

A port is an input or output point of an operator. A port contract usually requires more than a Java class:

| Component | Details to specify |
| --- | --- |
| Payload type | Java type or logical record type. |
| Schema identity | Schema ID/name and version. |
| Nullability | Whether the port accepts null or nullable fields. |
| Cardinality | Single input, multiple inputs, single output, or multiple outputs. |
| Key/partition | Key expression and partitioning strategy. |
| Time semantics | Event time, processing time, timezone, watermark contract. |
| Delivery | At-most-once, at-least-once, or connector-specific guarantees. |
| Error channel | Exception, side output, dead-letter, or fail graph. |
| Flow control | Demand, buffer capacity, batch size, and concurrency. |

Two ports are compatible only when every mandatory requirement of the consumer is satisfied by the producer. Type assignability is one requirement, not the entire conclusion.

### Port connection conditions

A graph validator can check in sequence:

1. Can the producer's output type be accepted by the consumer's input type?
2. Is the writer schema compatible with the reader schema under the system's policy?
3. Can the producer emit nulls or absent fields that the consumer does not accept?
4. Do keys and partitioning satisfy keyed state/join requirements?
5. Are timestamps, timezones, event-time domains, and watermarks compatible?
6. Is the serialization format/codec supported by both connectors?
7. Do delivery, ordering, retry, and error semantics meet downstream requirements?
8. Does port cardinality/topology match the required number of branches or inputs?

```mermaid
flowchart TD
    O["Producer output port"] --> T{"Type compatible?"}
    T -->|"No"| E1["Reject graph"]
    T -->|"Yes"| S{"Schema compatible?"}
    S -->|"No"| E2["Reject or require adapter"]
    S -->|"Yes"| M{"Semantic and connector contracts match?"}
    M -->|"No"| E3["Require mapping/configuration"]
    M -->|"Yes"| C["Connection accepted"]
```

### Compile-time and runtime validation

If a graph is declared using Java generic types and static wiring, the compiler can catch many type errors. If a graph is loaded from YAML/JSON, plugins, or a schema registry at runtime, a validator must re-check metadata at runtime.

Do not rely on unchecked casts to force two incompatible ports into the same type. If conversion is needed, declare an adapter/mapper with explicit input/output schemas and test the adapter as an independent operator.

## 3. Schema contracts: structure and data rules

A schema describes record representation and the constraints shared by producer and consumer. A good schema defines at least:

- Schema name, namespace or subject, and version.
- Stable field names, data types, and nullability.
- Required/optional status, default values, and representation of absent fields.
- Enum symbols and behavior upon encountering unknown values.
- Logical types such as timestamp, decimal, UUID, or duration.
- Verifiable constraints such as min/max, pattern, range, and format.
- Rules for unknown fields and extension metadata.


Concise JSON Schema example:

```json
{
  "type": "object",
  "properties": {
    "eventId": { "type": "string", "minLength": 1 },
    "orderId": { "type": "string", "minLength": 1 },
    "sequence": { "type": "integer", "minimum": 0 },
    "amountMinor": { "type": "integer", "minimum": 0 },
    "currency": { "type": "string", "pattern": "^[A-Z]{3}$" },
    "occurredAt": { "type": "string", "format": "date-time" }
  },
  "required": ["eventId", "orderId", "sequence", "amountMinor", "currency", "occurredAt"],
  "additionalProperties": false
}
```

Here `amountMinor` stores money in the smallest currency unit as an integer, avoiding floating-point for money. `currency` has a three-letter pattern; if only a specific set of currencies should be accepted, the schema can use `enum` or business validation.

Note that JSON Schema `format` may merely be an annotation unless format assertion is enabled on the validator. Tests should configure the validator to actually check `date-time`, or add parsing/validation at the application boundary.

### Optional vs. nullable

Two frequently confused concepts:

- **Optional/absent:** the field does not appear in the payload.
- **Nullable:** the field appears, but its value may be `null`.

In JSON Schema, a field not listed in `required` may be absent; to accept null, the type must allow `null`, e.g., `{"type": ["string", "null"]}`. A field can be optional yet non-nullable when present, or required yet nullable. All four combinations should be tested.

### Default values need explicit semantics

Defaults may be applied when deserializing an absent field, depending on the format/serializer. Never assume that an absent field and a null field receive the same default. Verify the actual serializer and write separate tests for absent/null/default.

### Unknown fields

`additionalProperties: false` helps detect payloads containing fields outside the schema, but it can make compatibility harder when rolling out a new producer with an old consumer. Allowing unknown fields supports additive expansion, yet the consumer must still decide whether to ignore them or preserve metadata. This policy must be aligned between the schema validator and the serializer.

## 4. Schema evolution and compatibility

Schemas change over time. A new producer may emit a new version while old consumers are still running; therefore, schema checking is not merely comparing whether two schema files are identical.

### Three common compatibility directions

| Compatibility | Question | Deployment scenario |
| --- | --- | --- |
| **Backward** | Can a reader using the new schema read data written under the old schema? | Deploying a new consumer that reads older data still in a topic. |
| **Forward** | Can an old reader read data written by the new schema? | Deploying a new producer while old consumers are not yet upgraded. |
| **Full** | Both directions above are guaranteed under policy. | Producers/consumers upgraded independently during rolling deployments. |

Exact meaning depends on the format (Avro, Protobuf, JSON Schema), the schema registry, and compatibility settings. Do not infer behavior from policy names alone; test with the actual serializer/deserializer and real schema versions.

### Changes and risks

| Change | Risk | Common safe approach |
| --- | --- | --- |
| Add optional field | Old consumers may reject unknown fields if strict | Allow/ignore unknown fields or roll out under a verified policy. |
| Add required field | Old producers do not send it; new readers may fail on old records | Add as optional/with default first, then require after producers upgrade. |
| Remove field | Old consumers may still need it; historical data still contains it | Deprecate first, wait out retention/old consumers, then remove. |
| Rename field | Usually equivalent to delete + add; old mappings may break | Maintain aliases/dual-read or an adapter during transition. |
| Widen type | May be safe in some formats but not for all consumers | Check format promotion rules and runtime target types. |
| Narrow type | Risk of overflow/truncation or deserialization failure | Do not perform without proving value ranges and migration. |
| Add enum symbol | Old consumers may encounter an unknown symbol | Have unknown/default handling or upgrade consumers before producers. |
| Change meaning/unit | Schema may still validate while business results are wrong | Use a new field/type or new version; never change meaning silently. |

### Rollout rules

A common workflow:

1. Upgrade consumers to accept both old and new schemas (dual-read).
2. Upgrade producers to emit the new schema or dual-write during transition.
3. Monitor record ratios by version and deserialization/validation errors.
4. Wait for old consumers and old data to expire per retention policy.
5. Remove compatibility code after confirming no old readers/writers remain.

For incompatible changes, use a versioned topic/port or an adapter/upcaster. Never change a field's meaning while keeping the same name/version, because consumers can parse it successfully yet misinterpret it.

## 5. Connector contracts at source and sink

Connectors are the boundary between the graph and external systems such as Kafka, databases, HTTP APIs, files, or object storage. Type/schema validation must be paired with connector protocol checks.

### Source contract

A source contract should specify:

- Record format and schema/version deserialized.
- Behavior on malformed payloads, missing fields, or incompatible schemas.
- Event ID, key, partition, and offset/sequence.
- Which timestamp is used: event time or ingestion/processing time.
- Delivery semantics and when acknowledgement/offset commit occurs.
- Retries, poison records, dead-lettering, and replay.
- How the source reacts to downstream backpressure or graph cancellation.

### Sink contract

A sink contract should specify:

- Accepted schema/version and serialization format.
- Key/partition or unique constraints used to write data.
- When commit/ack is determined.
- Whether writes are idempotent or can create duplicates on retry.
- Batch size, transaction boundaries, and ordering guarantees.
- Timeouts, retryable/permanent errors, and dead-letter policy.
- How partial batch failures and ambiguous commit outcomes are handled.

### Acknowledgement does not equal processing success

A connector might acknowledge when a record enters a buffer, when it is sent to a broker, when the broker confirms, or when a sink transaction commits. These points carry different guarantees. The contract must state what ack represents to avoid committing source offsets too early.

For example, if a source commits its offset right after enqueuing into an in-memory queue and the process crashes before the sink finishes writing, the record may be lost. If the source commits only after the sink commits, replay may occur when the sink has written but the acknowledgement is lost; the sink needs idempotency to avoid duplicate effects.

### Connector compatibility matrix

| Source/producer | Sink/consumer | What to check |
| --- | --- | --- |
| JSON source | JSON sink | Field mapping, null, numeric precision, date/time format. |
| Avro source | Java record operator | Schema resolution, logical types, enum evolution. |
| Kafka source | Database sink | Key/offset, transaction/ack boundary, idempotent upsert. |
| HTTP source | Reactive processor | Request cancellation, response schema, timeout, and demand. |
| File source | Object storage sink | Encoding, delimiters, partial files, atomic rename/commit. |

## 6. Semantic contracts: meaning beyond schema

Two records with the same Java class and the same schema can still be semantically incompatible. The following rules must be written into contracts and tested.

### Keys and partitions

- Producer and consumer must agree on the same key expression.
- Null or changing keys can shift records across partitions, affecting ordering and keyed state.
- Repartitioning can change relative order across partitions; only promise ordering within the defined scope.
- Joins must define key normalization, equality, and behavior when one side has no match.

### Time semantics

- Specify whether timestamps represent event time, ingestion time, or processing time.
- Specify epoch units (seconds/milliseconds/microseconds), timezone, and precision.
- Specify null/invalid timestamps, late events, and watermark policy.
- Test window boundaries, daylight saving/timezone conversions, and clock skew if applicable.

### Units and numeric semantics

- Monetary values must carry currency and unit (minor unit/major unit); avoid floating-point for amounts requiring exactness.
- Durations must specify millis/seconds/nanos.
- Test overflow, rounding mode, decimal scale, and serialization precision.
- Do not rely solely on field names like `amount`, `time`, or `value` to infer units.

### Null, missing, and error semantics

- Distinguish null, absent, empty string, empty collection, and zero.
- Specify whether schema-invalid records are rejected, routed to a side output, or fail the whole graph.
- Error envelopes must retain event ID, stage, error code, retryability, and correlation ID.
- Consumers must know whether a fallback/default is a real business value or not.

### Delivery, ordering, and idempotency

- Specify at-most-once, at-least-once, or exactly-once effect within a defined scope.
- Specify global, per-partition, per-key, or unordered delivery.
- Retries can cause records to reappear; event IDs and sink idempotency must align.
- Do not infer exactly-once solely from schema compatibility or connector type.

## 7. Static graph validation before execution

The graph validator checks structure and contracts before the scheduler begins execution. This is the right place to reject misconfigurations early, with errors pinpointing the producer port, consumer port, and incompatible condition.

### Validation steps

1. **Resolve node/port:** every node and port ID in the graph exists.
2. **Check cardinality:** required inputs have enough connections; outputs have the right subscriber count per policy.
3. **Check type:** output type is assignable to input type.
4. **Check schema:** writer schema is compatible with reader schema per direction and registry policy.
5. **Check nullability:** producer does not emit null if consumer does not accept it.
6. **Check semantics:** key, partition, timestamp, unit, ordering, and delivery satisfy requirements.
7. **Check codec:** serializer/deserializer and logical types are supported at both ends.
8. **Check capabilities:** connectors support transactions, replay, cancellation, backpressure, or batch semantics required by the graph.
9. **Check topology:** cycles are allowed only when the runtime supports feedback loops with progress conditions; accidental cycles causing deadlocks must be forbidden.
10. **Emit diagnostics:** report errors including node ID, port name, schema/version, and remediation.

### Good diagnostics

A `type mismatch` message is too vague. Report specifics:

```text
Connection rejected:
  producer: order-source.output
  writer type: OrderCreatedV1
  writer schema: order-created-v1
  consumer: invoice-builder.input
  reader type: InvoiceRequested
  reason: payload types are not assignable
  suggestion: add an OrderCreatedV1 -> InvoiceRequested adapter
```

If schemas are compatible but semantic contracts mismatch, diagnostics should name the field and domain: for example, `amountMinor` is integer VND while the consumer requires `MoneyMinor<USD>`; or the producer emits processing timestamps while the window requires event timestamps.

## 8. Java 17: representing and checking port contracts

The following example models ports with payload type, schema ID, and nullability. Generic types catch mismatches during static wiring; the dynamic validator checks metadata when graphs are configured from files or a registry.

```java
import java.util.Objects;

public class PortContractDemo {
    record Port<T>(String name, Class<T> payloadType,
                   String schemaId, boolean nullable) {
        Port {
            Objects.requireNonNull(name);
            Objects.requireNonNull(payloadType);
            Objects.requireNonNull(schemaId);
        }
    }

    static <T> void connect(Port<? extends T> output, Port<T> input) {
        validateDynamic(output, input);
    }

    static void validateDynamic(Port<?> output, Port<?> input) {
        if (!input.payloadType().isAssignableFrom(output.payloadType())) {
            throw new IllegalArgumentException("incompatible payload types: "
                    + output.payloadType().getName() + " -> "
                    + input.payloadType().getName());
        }
        if (output.nullable() && !input.nullable()) {
            throw new IllegalArgumentException("nullable output connected to non-null input");
        }
        if (!schemaCompatible(output.schemaId(), input.schemaId())) {
            throw new IllegalArgumentException("incompatible schema: "
                    + output.schemaId() + " -> " + input.schemaId());
        }
    }

    static boolean schemaCompatible(String writer, String reader) {
        return writer.equals(reader)
                || (writer.equals("order-created-v1")
                    && reader.equals("order-created-v2"));
    }

    public static void main(String[] args) {
        Port<OrderCreated> output = new Port<>(
                "orders", OrderCreated.class, "order-created-v1", false);
        Port<OrderCreated> input = new Port<>(
                "invoice-input", OrderCreated.class, "order-created-v2", false);

        connect(output, input);

        Port<Integer> wrongInput = new Port<>(
                "wrong-input", Integer.class, "integer-v1", false);
        try {
            validateDynamic(output, wrongInput);
        } catch (IllegalArgumentException expected) {
            System.out.println(expected.getMessage());
        }
    }

    record OrderCreated(String orderId, long amountMinor) {}
}
```

`schemaCompatible` in the example is a policy illustration for a specific version pair, not a general-purpose algorithm. Both ports use the same domain type `OrderCreated` because a codec/upcaster has already normalized schemas V1 and V2 into a single internal type before entering the graph. If the consumer uses a different domain type, an adapter with its own contract is required. A production validator must call a schema registry/format-specific resolver or versioned adapter. `Class<T>` also cannot describe nested generic types; if a port carries `List<OrderCreated>` or `Map<String, Money>`, you need `Type`, `TypeToken`, a schema ID, or a dedicated descriptor.

### Compile-time generic checking

For two ports with concrete types, `connect(Port<? extends T>, Port<T>)` allows an output with a subtype of the input type, while rejecting unrelated types such as connecting `Port<OrderCreated>` to `Port<Integer>`. If a graph is loaded dynamically via raw types, reflection, or a plugin registry, runtime validation like `validateDynamic` is required and unchecked warnings must not be ignored.

## 9. Serialization and deserialization contracts

A graph may be type-safe inside the JVM yet receive data from external bytes. Serialization boundaries must test both encoding and decoding because errors can arise from field names, enum mappings, number precision, charsets, timestamp formats, or schema versions.

### Round-trip test

For payloads where the format supports lossless round-trips, check:

```java
interface Codec<T> {
    byte[] encode(T value) throws IOException;
    T decode(byte[] bytes) throws IOException;
}

OrderCreated original = new OrderCreated("O-100", 250_000L);
byte[] bytes = codec.encode(original);
OrderCreated decoded = codec.decode(bytes);

assertEquals(original, decoded);
```

Round-trip equality must be defined semantically. For timestamps with lower precision in the wire format, comparison may need to normalize precision; for maps without guaranteed iteration order, compare by key/value rather than byte-for-byte.

### Golden payloads and compatibility fixtures

Store representative payloads for each schema version to test:

- Minimal valid payload and full-field payload.
- Absent optional field, null nullable field, and applied default.
- Old and new enum symbols.
- Timestamps with timezone/offset and boundary timestamps.
- Large amounts, forbidden negative numbers, decimal scale, and overflow boundaries.
- Payloads from older versions that the current reader must decode.

Golden fixtures must carry clear provenance/schema versions; when updating a schema, never alter old fixtures to make tests pass if the goal is protecting backward compatibility.

### Testing invalid data

Deserialization tests must verify diagnosable errors: schema ID/version, field/path, error category, and event ID if available. Never log entire payloads containing secrets or sensitive data solely to aid debugging.

## 10. Runtime validation at boundaries

Static validation catches graph bugs before running; runtime validation protects when live data enters from connectors, plugins, or external systems. There is no need to repeat full schema validation at every operator if the graph is already type-safe and introduces no new boundaries.

Boundaries to validate:

- Source ingress: bytes -> decoded record -> schema/semantic validation.
- Dynamic adapter: converting legacy schema/type versions into the canonical internal type.
- External service responses: payloads from HTTP/database/plugins.
- Sink egress: whether outputs satisfy the schema and constraints required by the sink.

### Fail fast or quarantine?

| Violation type | Common appropriate behavior |
| --- | --- |
| Unparseable schema | Reject/quarantine record; retain error metadata. |
| Missing required field or wrong type | Reject; prevent record from entering business operators. |
| Invalid semantic value (negative amount, unsupported currency) | Business rejection or error side output. |
| Incompatible schema version | Halt deploy/graph activation or route to a compatibility adapter. |
| Repeated poison record | DLQ/quarantine with retry budget; do not stall a partition indefinitely. |

Validation errors must be distinguished from infrastructure errors. Invalid payloads should not be retried infinitely; network timeouts can be retried per policy. Proper classification preserves liveness and prevents backlog growth.

### Validation should not become silent coercion

Do not automatically convert `"123"` into an integer, swap currencies, or replace null with zero unless allowed by the contract. Coercion can mask producer bugs and allow bad data to pass schema checks. If migration/coercion is needed, place it in an explicitly versioned, metered, and tested adapter.

## 11. Contract testing layers

No single test type covers all type, schema, and connector bugs. Layer tests so each defect is caught closest to its root cause.

| Test layer | Target | Bugs caught |
| --- | --- | --- |
| Compile-time/type test | Generic types, function signatures, port API | Miswired Java types, wrong mapper/handler signatures. |
| Schema compatibility test | Writer and reader schemas by version | Incompatible field/type/enum evolution. |
| Port/graph validation test | Output/input connections and topology | Wrong type/schema/nullability/key/time/capability. |
| Serialization contract test | Codecs and payload fixtures | Misencoded/decoded fields, precision, timestamps, or versions. |
| Connector contract test | Source/sink adapters | Wrong ack, retry, offset, key, partition, ordering, and error mapping. |
| Property-based test | Automatically generated records | Invariants broken at boundary values or data combinations. |
| Integration test | Graph with real or containerized connectors | Cross-system wiring, protocols, backpressure, and side effects. |
| End-to-end test | Source to sink | Observable behavior deviating from the full-graph contract. |

### Producer and consumer contract tests

Producer contracts confirm every emitted output adheres to published schemas and semantic rules. Consumer contracts confirm the consumer accepts all payloads the producer is allowed to emit under the version/compatibility policy.

A test matrix should include:

| Writer | Reader | Expected outcome |
| --- | --- | --- |
| Current schema | Current reader | Accept valid payloads. |
| Old schema | New reader | Accept if backward compatibility is promised. |
| New schema | Old reader | Accept if forward compatibility is promised. |
| Incompatible schema | Current reader | Reject before running business transformations. |
| Payload violating required field | Current reader | Validation failure identifying specific field/path. |
| Payload with unknown enum | Current reader | Default/unknown handling or reject per policy. |

### Consumer-driven contracts

When a consumer has specific requirements, it can publish contract tests covering the field/key/time/ordering/error semantics it relies on. Producers run that contract suite before release. This helps when independent teams evolve together, though you should avoid locking every implementation detail into the contract; lock only the guarantees the consumer genuinely depends on.

## 12. Java 17 example: payload validation at ingress

The following example validates an event immediately after deserialization. Record types clarify structure; the validator checks business invariants that Java types cannot express.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class OrderContractValidation {
    record OrderCreated(
            String eventId,
            String orderId,
            long sequence,
            long amountMinor,
            String currency) {}

    record ValidationResult<T>(T value, List<String> errors) {
        boolean valid() { return errors.isEmpty(); }
    }

    static ValidationResult<OrderCreated> validate(OrderCreated event) {
        List<String> errors = new ArrayList<>();
        if (event == null) {
            errors.add("event is required");
            return new ValidationResult<>(null, List.copyOf(errors));
        }
        if (event.eventId() == null || event.eventId().isBlank()) {
            errors.add("eventId is required");
        }
        if (event.orderId() == null || event.orderId().isBlank()) {
            errors.add("orderId is required");
        }
        if (event.sequence() < 0) {
            errors.add("sequence must be non-negative");
        }
        if (event.amountMinor() < 0) {
            errors.add("amountMinor must be non-negative");
        }
        if (event.currency() == null || !event.currency().matches("[A-Z]{3}")) {
            errors.add("currency must be a three-letter uppercase code");
        }
        return new ValidationResult<>(event, List.copyOf(errors));
    }

    static OrderCreated requireValid(OrderCreated event) {
        ValidationResult<OrderCreated> result = validate(event);
        if (!result.valid()) {
            throw new IllegalArgumentException(String.join("; ", result.errors()));
        }
        return Objects.requireNonNull(result.value());
    }
}
```

In production, `currency` may need checking against a supported currency catalog rather than just a pattern. If a schema validator already checks structure at ingress, this function focuses on business invariants; avoid parsing and validating the same payload redundantly at every stage.

## 13. Property-based and boundary-value testing

Example-based tests verify selected cases. Property-based tests generate many inputs to verify invariants across a broader data domain.

### Properties to check

- Every accepted event has non-blank `eventId` and `orderId`.
- `amountMinor` is non-negative and currency belongs to the supported set.
- Encoding then decoding preserves logical values within the precision contract.
- Adapter from schema V1 to V2 preserves event ID, key, amount, and timestamp.
- Port validator rejects connecting a nullable output to a non-null input.
- Records with the same key route to the same partition per the published partitioning strategy.
- Rejecting one record does not alter state/offsets of other records outside the contract.

Pseudocode property examples:

```text
forAll(validOrderCreatedEvents):
    decoded = codec.decode(codec.encode(event))
    assert equivalentByContract(decoded, event)

forAll(invalidOrderCreatedEvents):
    assert validate(event).valid == false
```

### Boundary values

| Field | Boundaries to test |
| --- | --- |
| `eventId`/`orderId` | null, empty, whitespace, max length, Unicode. |
| `sequence` | 0, 1, max value, overflow on increment. |
| `amountMinor` | 0, 1, max value, negative, overflow when aggregating. |
| `currency` | valid code, lowercase, wrong length, unsupported code. |
| `occurredAt` | epoch boundary, timezone offset, leap day, precision, invalid format. |
| Optional field | absent, null, empty, default, and normal value. |

### Metamorphic testing

You can verify relationships across runs:

- Adding an optional field unused by the consumer does not change business outputs.
- Running an adapter twice produces the same result as running it once if the adapter is designed to be idempotent.
- Changing serialization whitespace/field order does not alter the logical object for formats that allow it.
- Changing batch size does not change the set of committed events if the contract does not depend on batch boundaries.
- Replaying the same event ID produces no extra business effects if the sink promises idempotency.

## 14. Connector contract tests

Connector tests must verify protocol and commit/ack timing, not merely that `serialize()` returns a byte array.

### Source tests

- Read valid payloads and emit records with the right type/schema.
- Invalid-schema payloads are rejected/quarantined per policy.
- Key, partition, offset, and timestamp are mapped accurately.
- Offsets are not committed before the processing/commit boundary required by the contract.
- Retries/replays do not drop records; duplicates are recognized by event ID.
- Cancel/close releases resources and stops reading per connector semantics.

### Sink tests

- Serialize with the right schema/version and logical types.
- Key/partition/ordering are sent accurately.
- Ack occurs only at the defined commit point.
- Retry after timeout/ack loss creates no duplicate effects if the sink is idempotent.
- Partial batch failures clearly report which records committed or failed.
- Transaction rollback/commit and close/shutdown have clear semantics.

### Failure injection tests

Inject faults at boundary points:

1. After the source reads a record but before the operator processes it.
2. After state update but before offset commit.
3. After sink commit but before acknowledgement returns.
4. Between items within a batch.
5. When the schema registry/codec is temporarily unreachable.
6. When the downstream queue is full or the connector is cancelled.

After each scenario, inspect observable state, offsets, outputs, and side effects. The goal is proving the contract still holds during replay or recovery, not just proving the process can restart.

## 15. Integration and end-to-end graph tests

Integration tests verify nodes, ports, codecs, and connectors when genuinely wired together. End-to-end tests verify behavior from source to sink against the full-graph contract.

### Graph wiring tests

- Valid graphs compile/activate with the right connection count.
- Port type/schema mismatches fail graph activation before receiving data.
- Missing required inputs or miswired outputs produce clear diagnostics.
- Adapters are inserted at the right points and schema versions convert per contract.
- Feedback cycles are accepted only if supported by the runtime with termination/backpressure policies.

### End-to-end data tests

1. Feed fixture events into the source connector.
2. Verify ingress decoding and schema validation.
3. Pass events through necessary transformations/filters/joins/windows.
4. Verify key, timestamp, ordering, and output schema at the sink.
5. Verify ack/offset/side effects per delivery contract.
6. Send invalid payloads and verify error side outputs/DLQ/failure paths.
7. Replay events or restart the graph and verify idempotency/recovery.

### Schema rollout tests

Run old/new producer versions with old/new consumer versions across the compatibility matrix. Do not test only the latest producer with the latest consumer; many bugs surface only during rolling deployments when two versions coexist.

## 16. Common testing pitfalls

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Testing only Java classes, not wire schemas | Serialization may change fields/types even when unit tests pass | Add schema fixtures and round-trip tests. |
| Comparing only schema version strings | Misses field compatibility, logical types, and enum behavior | Use format-aware compatibility checkers and real serializers. |
| Assuming same Java type implies same semantics | Units, timezones, keys, or timestamps are misinterpreted | Use domain types and semantic contract assertions. |
| Testing only new producer with new consumer | Rolling deploys can break old consumers | Test backward/forward matrix per deployment mode. |
| Not testing absent and null separately | Default/nullability bugs appear in production | Test required, optional, nullable, and default independently. |
| Silent coercion on deserialization | Producer bugs are hidden and bad data flows deep into the graph | Reject or use a versioned, metered adapter. |
| Testing only the happy path | Poison records, replays, and partial commits go undetected | Add negative tests, fault injection, and recovery tests. |
| Validating at every operator indiscriminately | Increases CPU without proportional coverage | Validate at ingress, dynamic adapters, and egress; check internal invariants appropriately. |
| Ignoring acknowledgement semantics | Premature offset commits lose records or retries cause duplicates | Test commit/ack boundaries and idempotency. |
| Using record ID as a metric label | Unbounded cardinality growth | Put IDs in traces/logs; use bounded labels for metrics. |

## 17. Pre-production graph checklist

**Types and ports**

- [ ] Every node/port ID exists and cardinality is correct.
- [ ] Output types are compatible with input types; no unexplained unchecked casts.
- [ ] Generic payloads have runtime descriptors if the graph is loaded dynamically.
- [ ] Nullability and required inputs are checked.

**Schemas and semantics**

- [ ] Schema names/versions and compatibility directions are defined.
- [ ] Required, optional, nullable, default, enum, and unknown field policies are explicit.
- [ ] Keys, partitions, event time, timezones, units, precision, and ordering are aligned.
- [ ] Semantic changes are versioned or adapted; field meanings never change silently.

**Connectors and execution**

- [ ] Codecs/serializers/deserializers are tested with realistic fixtures.
- [ ] Source offsets, sink acks, transactions, and retry boundaries are verified.
- [ ] Backpressure, buffers, batches, cancellation, and shutdown are bounded.
- [ ] Errors, quarantine, DLQ, replay, and idempotency are defined.

**Testing and operations**

- [ ] Compile-time/type tests, schema compatibility tests, and graph validation tests exist.
- [ ] Round-trip, golden payload, negative, and boundary-value tests exist.
- [ ] Connector/integration/end-to-end tests and failure injection exist.
- [ ] Metrics exist for schema rejections, deserialization failures, connector lag, retries, and DLQ.
- [ ] A rollout/rollback plan exists for new schema versions.

## 18. Self-check exercises

**Question 1.** Both ports have payload type `long`. Why might they still be incompatible?

**Answer:** Because semantics may differ, such as amount minor units vs. duration milliseconds. Domain types/unit metadata and semantic validation are needed.

**Question 2.** How does an optional field differ from a nullable field?

**Answer:** Optional may be absent; nullable may be present with a null value. These two properties are independent and must be tested separately.

**Question 3.** What question does backward compatibility answer?

**Answer:** Whether a new reader/schema can read data written by an old writer/schema, according to format/registry semantics.

**Question 4.** Why can adding an enum symbol break old consumers?

**Answer:** Old consumers/decoders may not recognize the new symbol and reject payloads; unknown/default handling or upgrading consumers before producers is required.

**Question 5.** Is type checking with `Class<?>` sufficient to verify `List<Order>`?

**Answer:** No. Java type erasure makes the runtime class just `List`; a `TypeToken`/schema descriptor or equivalent generic metadata is required.

**Question 6.** Why must connector tests verify acknowledgement boundaries?

**Answer:** Premature ack can lose records on crash; late ack or lost responses can cause replay/duplicates. Sinks need clear commit semantics and idempotency.

**Question 7.** When should you use an adapter instead of modifying producer and consumer simultaneously?

**Answer:** When supporting rolling deployments or multiple coexisting versions; the adapter converts legacy schemas to the canonical new type with its own contract/version/tests.

**Question 8.** Does declaring `format: date-time` in JSON Schema always guarantee the validator rejects invalid timestamps?

**Answer:** Not necessarily. Some validators treat `format` as an annotation; format assertion must be enabled or validated with a separate parser.

**Question 9.** How are property-based tests helpful compared to a few example-based tests?

**Answer:** They generate many input/boundary combinations to find broken invariants in unexpected cases; example tests are still needed for key business cases.

**Question 10.** Why should you not change a field's meaning while keeping the same schema version?

**Answer:** Consumers may parse it successfully yet misinterpret it; a new field/type/version or explicitly migrated adapter is needed.

## Takeaways

- **Type contracts** check compile-time types; **schema contracts** check wire data structure and versions; **port contracts** check connections; **connector contracts** check source/sink protocols.
- Type compatibility does not guarantee semantic compatibility: units, currency, keys, timestamps, timezones, precision, and ordering must be specified.
- Optional/absent differs from nullable; default and unknown-field behavior depends on the format/serializer.
- Backward/forward/full compatibility must be verified against the schema format, registry policy, and deployment direction.
- Graph validators must check types, schemas, nullability, semantics, codecs, capabilities, cardinality, and topology before activation.
- Place runtime validation at ingress, dynamic adapters, and egress; avoid silent coercion that lets bad data flow deeper into the graph.
- Connector tests must verify serialization, keys/partitions, ack/commit, retries, replay, cancellation, and partial failures.
- Combine compile-time, contract, round-trip, golden fixture, property, negative, integration, and end-to-end tests.
- Every schema evolution needs a rollout/rollback plan and observability for versions, rejections, deserialization errors, and connector lag.

A graph is genuinely wired correctly only when **data types, schemas, semantics, and connector protocols are all compatible**. Checking contracts at build/activation time and guarding again at runtime boundaries catches errors before they turn into corrupted data or hard-to-recover side effects.
