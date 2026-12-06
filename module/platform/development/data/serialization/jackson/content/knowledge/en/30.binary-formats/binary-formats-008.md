# Contract Testing Across Different Languages and Tools

When a Java system uses Jackson to write binary data, the resulting file or message may be read by a service written in Python, Go, JavaScript, Rust, or a data analytics tool. Being able to read Java's own output back in Java only proves that serialization and deserialization within the same stack are mutually compatible. It does not prove that other consumers understand the same structure, data types, nulls, enums, timestamps, and versioning rules.

To ensure interoperability, you must test the **wire contract**: the actual byte format sent by the producer and received by the consumer, along with the data interpretation rules across every language and tool participating in the system.

In the Jackson ecosystem, two common binary formats are **CBOR** and **Smile**. CBOR is standardized in RFC 8949 and has libraries for many languages, making it suitable when exchanging data across multiple platforms. Smile is a binary JSON format designed for Jackson; it is useful in ecosystems supporting Smile, though libraries and tools in other languages must be verified before choosing it as a cross-system contract.

A good contract test suite does more than run `writeValueAsBytes()` followed by `readValue()` on the same `ObjectMapper`. It requires independent byte fixtures, consumers/decoders from different implementations, schema evolution checks, boundary data, and handling of invalid messages.

## 1. What Is Interoperability?

Two applications are interoperable when they understand the same wire format and interpret data under the same contract. There are at least four layers to test:

1. **Encoding:** does the byte stream match the format and framing the consumer expects?
2. **Structure:** are objects, arrays, field names, tags, map keys, and nested values understood identically?
3. **Semantics:** do nulls, missing fields, numbers, enums, timestamps, binary data, and Unicode carry the same meaning?
4. **Evolution:** can producers and consumers on different versions continue communicating?

Example Java event write:

```java
public class OrderCreated {
    private String eventId;
    private String orderId;
    private long createdAtEpochMillis;
    private String status;
    private BigDecimal total;
    private byte[] document;

    // Constructors, getters, and setters
}
```

A Python consumer can read the same message into a dictionary. Yet if Java sends `createdAtEpochMillis` in milliseconds while Python interprets it as seconds, both sides parse without error but misinterpret the time. That is a contract error, not a syntax error.

Therefore, cross-language testing must verify both the byte format and the meaning of every field.

## 2. Choosing a Binary Format with a Suitable Ecosystem

Jackson supports multiple data formats through separate modules. For cross-language data exchange, distinguish self-describing formats from formats that depend on schemas/IDL.

| Format | Characteristics | When to consider |
|---|---|---|
| CBOR | Binary data model with map/array/scalar/tag structures; standardized in RFC 8949 | When a binary representation and multi-language libraries are needed |
| Smile | Binary JSON developed by Jackson; has JSON-like tokens and structures in byte form | When producer/consumer both have compatible Smile implementations, especially in Java/Jackson stacks |
| Avro | Schema-based binary format with writer/reader schemas and resolution rules | When the system needs schema evolution and the Avro ecosystem |
| Protocol Buffers | Schema/IDL and generated message types; binary wire format with field number rules | When contracts are managed via `.proto` and generated code across multiple languages |

CBOR and Smile can be used with `ObjectMapper` via dataformat modules. Avro and Protocol Buffers have their own schema compilers/runtimes; do not assume an ordinary `ObjectMapper` automatically generates compatible Avro or Protobuf byte streams.

### 2.1. CBOR Is Usually Better Suited for Polyglot Consumers

CBOR has an open standard and implementations across many ecosystems. Independent tools can decode CBOR without running the same Jackson version as the producer.

CBOR supports data types such as integers, floating-point numbers, byte strings, text strings, arrays, maps, booleans, null, and semantic tags. These capabilities are richer than some simple JSON models. Still, producer and consumer must agree on how to use them. For example, one side might send timestamps as ISO-8601 text while the other expects epoch numbers or CBOR tags.

### 2.2. Smile Requires Confirming Support in Every Consumer

Smile saves space and can serialize/deserialize efficiently in Jackson-based applications. However, do not choose Smile just because the Java producer can write the file.

Before making Smile a cross-language contract, confirm:

- Whether each consumer language has an actively maintained Smile library.
- Whether that library supports the exact Smile version/features needed.
- Whether observability, replay, message inspection, and data pipeline tools can read Smile.
- Whether operations teams can debug payloads without depending on the original Java application.

If a consumer lacks a reliable decoder, the contract is not interoperable even if Java round-trips succeed.

## 3. Setting Up the Jackson CBOR Mapper

Add the CBOR module matching the Jackson Core/Databind version line:

**Maven:**

```xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-cbor</artifactId>
    <version>${jackson.version}</version>
</dependency>
```

**Gradle:**

```groovy
implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-cbor:${jacksonVersion}")
```

Create the mapper:

```java
CBORFactory factory = new CBORFactory();
ObjectMapper cborMapper = new ObjectMapper(factory);
```

Serialize to a byte array:

```java
byte[] payload = cborMapper.writeValueAsBytes(event);
```

Deserialize:

```java
OrderCreated restored = cborMapper.readValue(payload, OrderCreated.class);
```

This is a basic Java round-trip. It is useful for checking mapper configuration and the model, but it is not yet a cross-language contract test. The next step must pass that exact `payload` through an independent decoder or a consumer written in another language.

### 3.1. Using a CBOR Tree to Inspect Structure

You can read CBOR into a `JsonNode`:

```java
JsonNode tree = cborMapper.readTree(payload);

assertEquals("ORD-100", tree.path("orderId").asText());
assertEquals("CREATED", tree.path("status").asText());
```

The tree model helps test fields and nested structures without immediately binding to a DTO. However, `JsonNode` is Jackson's tree model; it does not expose all semantic tags or specialized CBOR details. For special CBOR tags or types, verify using APIs/tools with full CBOR support.

### 3.2. Byte Strings and Binary Data

Java `byte[]` is typically represented by Jackson CBOR as a CBOR byte string. This is a notable difference from JSON, where byte arrays are typically represented as Base64 text under Jackson configuration.

Other consumers must know this field is a byte string, not UTF-8 text. If the contract requires a Base64 string for JSON compatibility, encode it explicitly to a string before serializing. Do not leave each language to guess the encoding of byte arrays.

## 4. Setting Up the Jackson Smile Mapper

Add the Smile module:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-smile</artifactId>
    <version>${jackson.version}</version>
</dependency>
```

Create the mapper:

```java
SmileFactory factory = new SmileFactory();
ObjectMapper smileMapper = new ObjectMapper(factory);
```

Serialize and deserialize:

```java
byte[] payload = smileMapper.writeValueAsBytes(event);

OrderCreated restored = smileMapper.readValue(payload, OrderCreated.class);
```

Smile is a binary format, so it cannot be read directly in a text editor like JSON. When debugging, use a Smile-aware decoder or a small Java utility to convert payloads into observable JSON/trees.

### 4.1. Do Not Confuse Smile with CBOR

Both are binary data formats usable through Jackson, yet their byte streams are incompatible with one another. A CBOR decoder cannot read a Smile payload and vice versa.

Specify the format explicitly in the protocol, content type, or message metadata. Do not rely on file extensions or having consumers "try reading" with multiple decoders to guess the format.

### 4.2. Smile Is Not Compressed JSON

Smile changes the representation into a binary token format; it is not simply gzipped JSON text. You cannot skip Smile decoding and pass the bytes to a JSON parser. If compression is needed, define an explicit compression layer and decompression/decoding order.

## 5. What Must a Wire Contract Define?

A binary message contract should specify at least the following items:

| Item | Contract example |
|---|---|
| Format | CBOR or Smile; never inferred from payload |
| Format version | Version/feature set supported by all sides |
| Framing | One message per body, length-prefix, record framing, or specific container |
| Root type | Map/object, array, or scalar |
| Field names | `orderId`, `createdAtEpochMillis`, `status` |
| Field presence | Required, optional, default, how absent and null differ |
| Numeric semantics | Integer width/range, decimal precision, float policy |
| Enum representation | Stable string identifier, independent of ordinal |
| Time semantics | ISO-8601 UTC, epoch seconds, or epoch milliseconds |
| Binary fields | Byte string, Base64, or another encoding |
| Unknown fields | Reject, ignore, or preserve extension fields |
| Evolution | Rules for adding, renaming, removing fields and enum values |
| Limits | Message size, string length, nesting depth, collection count |
| Error handling | Decode failure, unsupported version, invalid field |

Even without a separate schema file, the contract still needs documentation or executable test fixtures. "It is a Java object" is not enough for other languages to know how to decode it.

## 6. Testing with Independent Binary Fixtures

Golden fixtures are byte payloads stored in the repository, for example:

```text
src/test/resources/contracts/cbor/order-created-v1.cbor
src/test/resources/contracts/cbor/order-created-v2.cbor
src/test/resources/contracts/smile/order-created-v1.smile
```

Fixtures should be generated from a source independent of the test verifying them. For example:

- A CBOR fixture generated by Python `cbor2` or an independent CBOR tool.
- A Java test reads the fixture and deserializes it into a DTO.
- A Java producer creates a payload; a Python/Go consumer test reads that payload.
- Another consumer generates a fixture; the Java test reads that fixture.

If fixtures are always generated by the exact `ObjectMapper` and serializer under test, compatibility bugs can remain hidden because producer and consumer share the same wrong assumption.

### 6.1. Storing Fixtures as Binary Resources

Reading a fixture from the classpath:

```java
byte[] fixture;
try (InputStream input = getClass().getResourceAsStream(
        "/contracts/cbor/order-created-v1.cbor")) {
    if (input == null) {
        throw new IllegalStateException("Missing CBOR fixture");
    }
    fixture = input.readAllBytes();
}

OrderCreated event = cborMapper.readValue(fixture, OrderCreated.class);
```

Verifying semantics:

```java
assertEquals("evt-100", event.getEventId());
assertEquals("ORD-100", event.getOrderId());
assertEquals("CREATED", event.getStatus());
assertEquals(1_798_000_000_000L, event.getCreatedAtEpochMillis());
```

Fixtures should have an accompanying README or metadata documenting:

- Who generated the fixture and with which tool/version.
- Format and contract version.
- Schema/event version.
- Expected values after decoding.
- Edge cases represented by the fixture.

### 6.2. Do Not Assert Exact Byte Array Equality by Default

Two encoders can produce different byte streams representing the same data due to map ordering, integer encoding choices, floating-point representations, or encoder options. Unless the contract requires a canonical byte representation, tests should decode and compare semantics rather than asserting identical byte arrays.

If digital signatures, content-addressed storage, or deduplication require stable bytes, choose a canonical encoding profile and test the canonicalization rules precisely. Only when the contract specifies deterministic/canonical bytes should golden byte-for-byte assertions be the primary check.

## 7. Bidirectional Testing Between Producer and Consumer

An interoperability test should cover both directions:

```mermaid
flowchart TD
    A[Java producer + Jackson] -->|binary payload| B[Python / Go consumer]
    B --> C[Verify fields and semantics]
    D[Python / Go producer] -->|binary payload| E[Java consumer + Jackson]
    E --> F[Verify DTO and semantics]
    G[Independent decoder / CLI] --> H[Read fixture and verify format]
```

The Java → Python direction only tests whether the Java producer writes payloads Python understands. The Python → Java direction tests whether the Java consumer reads payloads created by another implementation. Both are required because an implementation can write correctly yet read incorrectly, or vice versa.

### 7.1. Python Consumer Example with CBOR

A Python consumer can use the `cbor2` library to decode CBOR:

```python
import cbor2

with open("order-created-v1.cbor", "rb") as source:
    event = cbor2.load(source)

assert event["eventId"] == "evt-100"
assert event["orderId"] == "ORD-100"
assert event["status"] == "CREATED"
```

This example assumes the Java producer writes fields as a CBOR map with text keys. If the contract uses integer map keys, tags, or byte strings, the Python test must verify the corresponding types.

### 7.2. Generating a CBOR Fixture from Python for Java to Read

```python
import cbor2

event = {
    "eventId": "evt-200",
    "orderId": "ORD-200",
    "createdAtEpochMillis": 1798000000000,
    "status": "CREATED",
    "total": "125.50",
}

with open("order-created-python.cbor", "wb") as target:
    cbor2.dump(event, target)
```

The Java test reads this file with `CBORFactory`/`ObjectMapper` and verifies the values. If `total` in the contract is a decimal string, the Java DTO should accept `String` or use an appropriate custom conversion. If the contract uses a CBOR decimal fraction tag, both sides must support that tag consistently.

### 7.3. Implementation Independence Matters More Than Language Independence

Two applications written in different languages that wrap the same C library or share the same encoder bug can still share the same defect. When risk is high, use a third independent decoder or standard/vendor test vectors to verify the wire format.

## 8. Testing Smile with Other Consumers/Tools

For Smile, the first test is confirming that all required consumers have an implementation capable of reading the format. Then use independent fixtures similarly to CBOR:

1. The Java producer writes a Smile fixture.
2. A Smile decoder from a different implementation reads the fixture and verifies the structure.
3. The external consumer creates a Smile fixture if its library supports writing.
4. Java `SmileFactory` reads the fixture and verifies the DTO.
5. Verify header/feature versions if the contract relies on specific Smile features.

If no maintained decoder from another implementation exists, create an integration test using the official tool/SDK of the actual consumer. Never call a Java-to-Java test cross-language verification.

If polyglot consumers are a hard requirement yet Smile lacks an adequate toolchain, consider CBOR or a schema-based format with code generators/runtimes across the required languages.

## 9. Comparing Semantics Instead of Only Comparing JSON Text

A useful technique is using a JSON tree as a common logical check model, while understanding its limitations.

Example:

```java
JsonNode expected = jsonMapper.readTree(expectedJson);
JsonNode actual = cborMapper.readTree(cborBytes);

assertEquals(expected.path("orderId").asText(),
             actual.path("orderId").asText());
assertEquals(expected.path("status").asText(),
             actual.path("status").asText());
```

This compares specific fields. For numbers, nulls, byte strings, tags, and time types, assert types/values explicitly rather than calling `asText()` or converting everything to `String`.

Example checking `null` separately from missing:

```java
assertTrue(actual.has("comment"));
assertTrue(actual.get("comment").isNull());
```

These two assertions differ from:

```java
assertFalse(actual.has("comment"));
```

In some binary formats, semantic tags or native binary types are not fully represented in a JSON tree. When they belong to the contract, test them with format-specific APIs or independent decoders.

## 10. Defining Message Schema and Version

Even for a self-describing format like CBOR, messages still need a contract version. The version can be placed inside the payload:

```json
{
  "schemaVersion": 2,
  "eventType": "OrderCreated",
  "eventId": "evt-100",
  "orderId": "ORD-100"
}
```

Or the version can be passed in transport message headers/envelopes. Pick a single source of truth and ensure consumers always know which version they are reading.

### 10.1. Version in Payload or Transport Metadata?

Putting the version in the payload makes stored files/messages self-describing when archived or replayed independently. Putting the version in transport headers lets brokers/routers route without decoding the body. Some systems use both to support routing and auditing.

If the version exists only in an external registry, long-lived stored fixtures must store the schema ID/version alongside the payload so they can be decoded later.

### 10.2. Contracts Must Have Owners

A schema without an owner or change process will quickly drift between producer and consumer. Define:

- The team owning the contract.
- How field/enum changes are proposed.
- Backward/forward compatibility rules.
- Versioning policy.
- How long old consumers are supported.
- How fixtures and consumer contract tests are updated.

## 11. Testing Schema Evolution

Suppose version 1 has:

```java
public class OrderCreatedV1 {
    private String eventId;
    private String orderId;
    private String status;
}
```

Version 2 adds a field:

```java
public class OrderCreatedV2 {
    private String eventId;
    private String orderId;
    private String status;
    private String source;
}
```

Scenarios to test:

| Writer | Reader | Question |
|---|---|---|
| V1 | V1 | Does the baseline work? |
| V2 | V2 | Does the new version work? |
| V1 | V2 | How does the new reader handle missing/default fields? |
| V2 | V1 | How does the old reader handle new fields? |

With ordinary Jackson POJOs, the old reader may fail on new fields if `FAIL_ON_UNKNOWN_PROPERTIES` is enabled. If the contract requires forward compatibility, configure ignoring or capturing unknown properties intentionally:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class OrderCreatedV1 {
    private String eventId;
    private String orderId;
    private String status;
}
```

Or use `@JsonAnySetter` if extension fields must be retained. Do not disable unknown-property failures system-wide without evaluating the impact; a misspelled field could also be silently ignored.

### 11.1. Adding New Fields

Adding optional fields is usually less risky than adding required fields. However, new readers must have explicit defaults when reading old messages:

```java
public class OrderCreatedV2 {
    private String source = "legacy";
}
```

Field initializers may be preserved when a field is absent in some binding modes; constructors/creators, setters, null values, and mapper settings can alter behavior. Test V1 fixtures against V2 readers rather than relying on assumptions.

### 11.2. Renaming Fields

Renaming a field can prevent old or new consumers from recognizing the property. One migration strategy is for the new reader to temporarily accept both old and new names:

```java
public class OrderCreatedV2 {
    @JsonAlias("order_number")
    private String orderId;
}
```

`@JsonAlias` supports alternative names during deserialization; during serialization, the primary property name is still used as configured. Confirm that aliases work with the Jackson version and dataformat module in use.

### 11.3. Removing Fields

When removing a field, determine whether older consumers still need it and whether historical data will be replayed. If events are stored long-term, keep compatible readers or versioned DTOs/migration paths so old messages can still be read.

### 11.4. Enum Evolution

Do not serialize enums by ordinal. Constant order can change across Java versions, causing data misinterpretation. Use stable string identifiers:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED,
    @JsonEnumDefaultValue UNKNOWN
}
```

Older consumers need a policy when encountering a new enum: reject, map to `UNKNOWN`, keep raw string, or route the message to a dead-letter flow. `UNKNOWN` is only safe when business logic can continue without knowing the exact state.

### 11.5. Numeric Evolution

Do not change a field from integer to decimal or from milliseconds to seconds without versioning semantics. Both representations may parse as valid numbers while having different meanings.

Document explicitly:

- Measurement units.
- Signed/unsigned range if format/consumer differs.
- Precision/scale for money and decimals.
- Whether exponent notation is accepted.
- Whether overflow is rejected or how it is handled.

## 12. Edge Cases Required in Contract Tests

A cross-language test suite should have fixtures for:

- All required fields present.
- Missing optional fields.
- Fields present with `null`.
- Empty strings and whitespace-only strings.
- Non-ASCII Unicode, emoji, and combining marks.
- Small integers, boundary integers, and negative numbers if permitted.
- Decimals with significant precision/scale.
- Boolean `true`/`false`.
- Empty, single-element, and multi-element arrays.
- Nested objects.
- Maps with Unicode keys or special keys if supported.
- Byte strings and empty/large binary data.
- Timestamps at timezone boundaries and epoch units.
- Unknown enum values.
- Unknown fields.
- Truncated or corrupted payloads.
- Messages exceeding size/depth/token limits.

Not every event type needs every fixture if shared contract tests already cover format rules. However, important field semantics of each message should be verified at least once in each producer/consumer direction.

## 13. Timestamps, Timezones, and Precision

Timestamps are a common source of cross-language bugs because Java, Python, JavaScript, and databases have different APIs and habits.

Do not write a numeric timestamp without defining its unit. For example:

```java
private long createdAtEpochMillis;
```

The property name suggests milliseconds, yet the contract should explicitly state UTC epoch milliseconds. If a consumer interprets it as epoch seconds, the result is off by a factor of a thousand.

For string timestamps, pick an explicit format such as ISO-8601 with offset/UTC:

```text
2026-11-12T10:30:00Z
```

Test:

- UTC `Z`.
- Non-UTC offsets.
- Fractional seconds.
- Pre-epoch and post-epoch timestamps if valid.
- Leap second policy if the system has special requirements.
- How precision is preserved or rounded.

CBOR has semantic tags related to date/time, but not every library maps them to the same host-language type. If using tags, specify the tag and expected representation in the contract, then verify every language's decoder.

## 14. Decimals, Floating-Point, and Currency

Do not use binary floating-point (`float`/`double`) for monetary amounts requiring exact decimal precision if the contract requires fixed scale.

Options to agree on:

- Integer minor units, such as cents.
- Decimal text with explicit scale.
- A decimal type/tag defined in the binary format.
- A structure containing amount and currency.

Example interoperable contract:

```json
{
  "amountMinor": 12550,
  "currency": "USD"
}
```

If using decimal strings:

```json
{
  "amount": "125.50",
  "currency": "USD"
}
```

Do not let one consumer parse as `float` and round while another keeps exact decimals. Golden fixtures should include values with multiple decimal places and rounding cases.

## 15. Null, Absent, and Default Values

In a contract, these three states can have different meanings:

- **Absent:** the field does not appear in the payload.
- **Null:** the field appears with value `null`.
- **Default:** the consumer assigns a default value when the field is absent or `null` per defined rules.

For example, in an update message:

```json
{}
```

may mean "do not change comment", whereas:

```json
{"comment": null}
```

may mean "clear comment". If a consumer turns both into Java `null`, presence information is lost.

When presence semantics matter, use wrappers/presence markers or dedicated patch DTOs. Include both cases in binary fixtures and verify consumers in all languages.

## 16. Framing and Message Boundaries

A binary encoder can produce one CBOR/Smile document, yet when transmitted over TCP, file streams, or brokers, consumers still need to know message boundaries.

The contract must define:

- Does each transport message contain exactly one binary document or multiple concatenated documents?
- Is there a length prefix or envelope?
- If the stream is truncated mid-payload, how does the consumer detect the error?
- Are there checksum, compression, or encryption layers?
- What is the order of decode/verify/decompress?
- Which `Content-Type` or message header identifies the format?

Do not concatenate multiple binary payloads into one stream and assume every decoder will find boundaries on its own. Use explicit framing such as broker message boundaries, length prefixes, or a defined container format.

### 16.1. Content Type and Format Identifier

Over HTTP, use the agreed content type/contract headers. With message brokers, headers such as:

```text
content-type: application/cbor
schema-version: 2
event-type: OrderCreated
```

can be used. Exact content type names must follow the chosen system/registry. Do not invent identifiers and expect all tools to understand them.

### 16.2. Compression Is a Separate Layer

If payloads are compressed with gzip/zstd before transmission, the contract must specify the compression algorithm and processing order. Consumers must decompress before decoding CBOR/Smile. Bound both compressed size and decompressed size to prevent small compressed payloads from expanding enormously.

## 17. Using Independent Tools to Debug Binary Payloads

Contract tests need inspection tools outside the original producer.

With CBOR:

- Use the consumer language's CBOR library to decode.
- Use tools supporting CBOR diagnostic notation to inspect structure.
- Keep raw `.cbor` fixtures alongside expected semantic JSON/descriptions.
- Use hex dumps only for byte-level investigation when needed; do not read them manually instead of a decoder.

With Smile:

- Use a Smile decoder compatible with the producer version.
- If the ecosystem lacks a CLI, build a small independent utility using the chosen Smile implementation.
- Verify payloads in CI pipelines using real consumers rather than only a helper sharing the same mapper.

A JSON diagnostic representation is a convenient presentation, yet it can drop details such as CBOR tags or binary-specific values. When contracts use those features, store separate expected representations.

## 18. Negative Contract Tests

Do not test only valid messages. Consumers must handle invalid inputs predictably:

- Wrong-format payload (for example, feeding Smile bytes to a CBOR decoder).
- Truncated payload.
- Unsupported header/version.
- Missing required field.
- Field with wrong type.
- Unknown enum value.
- Out-of-range integer.
- Nested structure exceeding limits.
- Message with trailing bytes beyond allowed framing.
- Compression flag mismatching the body.

Expected outcomes may be reject, dead-letter, retry per policy, or route to a versioned handler. Do not silently deserialize into a default object and continue processing transactions.

## 19. Organizing the Test Suite in the Repository

A structure you can use:

```text
src/test/
  java/
    contracts/
      CborProducerContractTest.java
      CborConsumerContractTest.java
      SmileContractTest.java
      SchemaEvolutionTest.java
  resources/
    contracts/
      cbor/
        order-created-v1.cbor
        order-created-v2.cbor
        invalid-truncated.cbor
      smile/
        order-created-v1.smile
      expected/
        order-created-v1.json
        order-created-v2.json
      README.md
```

The fixtures `README.md` should document the generator source, tool/version, contract version, and how to regenerate them. Never automatically regenerate golden fixtures on every test run; doing so updates expected output to match the implementation under test and loses the ability to catch breaking changes.

### 19.1. CI Matrix

With multiple consumers, run contract tests as a matrix:

| Producer | Consumer | Verification |
|---|---|---|
| Java/Jackson CBOR | Python CBOR library | Java bytes decode with exact semantics |
| Python CBOR library | Java/Jackson CBOR | Java reads independent fixture |
| Java/Jackson CBOR | Go/Rust consumer | Real consumer reads payload |
| Java/Jackson Smile | Smile consumer/tool | Smile implementations are compatible |
| V1 producer | V2 consumer | Backward compatibility |
| V2 producer | V1 consumer | Forward compatibility or intentional rejection |

If consumers live in separate repositories, publish fixture packages or run consumer contract tests via linked CI pipelines. Pin fixture versions so tests are reproducible.

## 20. Testing Schema-Based Formats Separately

If the system needs strong schema evolution, consider Avro or Protocol Buffers. These formats have their own schemas/IDL and compatibility rules.

With Avro:

- Test writer schema and reader schema resolution.
- Test field defaults, added/removed fields, and unions/nulls.
- Keep schema ID/version attached to payloads if using a schema registry.
- Use official Avro runtimes/tooling to generate fixtures and decode.

With Protocol Buffers:

- Use stable field numbers; never reuse removed field numbers.
- Mark removed fields as `reserved` per Protobuf rules.
- Test old/new generated code reading each other's payloads.
- Check unknown fields and scalar/default/presence semantics by syntax/version.

Jackson can still be used to convert Java data to JSON or `JsonNode` at application boundaries, but Avro/Protobuf codec/schema contracts should be managed by their respective runtimes. Do not serialize a POJO to CBOR and call it Avro/Protobuf merely because both are binary.

## 21. Security and Resource Limits

Binary does not mean a payload is safe or small. A valid payload can contain huge strings, maps with many entries, huge arrays, or deep nesting.

With Jackson, configure parser constraints on the factory actually in use:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(100)
    .maxStringLength(1_000_000)
    .maxNumberLength(128)
    .build();

CBORFactory factory = CBORFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper cborMapper = new ObjectMapper(factory);
```

Constraint APIs can vary by Jackson Core version; the example above requires a version supporting the corresponding builder methods. Beyond parser constraints, limit total message size, decompressed size, record counts, and processing time at the transport/application layer.

Do not enable broad polymorphic default typing for untrusted payloads just for convenience. Use type allowlists and stable contract discriminators when polymorphism is required.

## 22. Common Mistakes

**Only testing Java serialize followed by Java deserialize.** Both sides using the same implementation can share a misunderstanding of the contract. Add independent fixtures and other consumers/tools.

**Assuming all binary JSON formats are mutually compatible.** CBOR, Smile, and other formats have distinct wire encodings. Specify the format clearly in the protocol.

**Choosing Smile without checking other languages' decoders.** Producing a byte stream does not prove consumers can read it. Confirm toolchains before finalizing the contract.

**Asserting exact byte array equality when the encoder is not canonical.** Different bytes can carry identical semantics. Compare after decoding, unless canonical bytes are part of the contract.

**Using a JSON tree as proof for all CBOR features.** Trees may drop CBOR tags or binary-specific semantics. Test format-specific values with matching decoders/APIs.

**Failing to define null, absent, and default.** Languages can map them differently. Include each state in fixtures and assertions.

**Using enum ordinals.** Changing constant order can cause old data to be misinterpreted. Use stable string IDs or schema field numbers.

**Omitting timestamp units.** Seconds and milliseconds are both valid numbers with different meanings. Define UTC, epoch units, and precision.

**Not managing framing.** Concatenating binary documents without boundaries can cause consumers to misread messages. Use explicit transport boundaries or length prefixes.

**Auto-regenerating fixtures with the code under test.** Golden tests lose independence. Update fixtures only through deliberate review while recording their generator source.

**Assuming Jackson POJO mapping is automatically compatible with Avro/Protobuf.** Both formats have their own codecs and schemas. Use their official runtimes and contract tooling.

## 23. Process for Implementing Contract Tests

1. Identify all producers, consumers, languages, and tools to support.
2. Select a format with suitable decoders/runtimes across all systems; prefer multi-language standards when broad interoperability is required.
3. Define the wire contract: fields, types, presence, nulls, enums, timestamps, numeric precision, binary data, and framing.
4. Record format/version/schema identifiers in payloads or transport metadata.
5. Generate fixtures using independent implementations and store them in a versioned repository/package.
6. Test Java producer → non-Java consumer.
7. Test non-Java producer → Java/Jackson consumer.
8. Use independent decoders/tools to inspect structure and debug fixtures.
9. Test V1/V2 compatibility in both directions.
10. Test Unicode, null/absent, number boundaries, byte strings, timestamps, new enums, and malformed payloads.
11. Assert byte-for-byte equality only when the contract requires canonical/deterministic encoding.
12. Run the contract matrix in CI and review all fixture/schema changes.
13. Limit message size, parser depth/tokens, and compression expansion.
14. Keep older consumers during migration and define how unsupported message versions are handled.

## Conclusion

Cross-language contract testing must verify wire bytes, structure, and semantics using independent implementations. With Jackson, CBOR fits when a binary standard with a multi-language ecosystem is needed; Smile should be chosen only when all required consumers and tools have compatible decoders. Combine Java round-trips with golden binary fixtures, bidirectional producer/consumer tests, independent decoders, a schema evolution matrix, and edge cases such as nulls, absent fields, enums, timestamps, decimals, byte strings, framing, and corrupted payloads. Do not assume byte arrays must match unless the format requires canonical encoding; compare semantics after decoding. Contracts must be versioned, owned, run in CI, and protected by resource limits for untrusted data.

## References

- [RFC 8949 — Concise Binary Object Representation (CBOR)](https://www.rfc-editor.org/rfc/rfc8949) — defines the CBOR data model, encoding, tags, and diagnostic notation.
- [Jackson Dataformats](https://github.com/FasterXML/jackson-dataformats-binary) — Jackson's binary dataformat modules, including CBOR and Smile.
- [Jackson CBOR module](https://github.com/FasterXML/jackson-dataformats-binary/tree/2.x/cbor) — configuring and using CBOR with Jackson.
- [Jackson Smile module](https://github.com/FasterXML/jackson-dataformats-binary/tree/2.x/smile) — using Smile and format characteristics.
- [Apache Avro Specification](https://avro.apache.org/docs/) — Avro schema resolution and binary encoding.
- [Protocol Buffers Documentation](https://protobuf.dev/) — Protobuf schema/IDL, wire format, and compatibility rules.
