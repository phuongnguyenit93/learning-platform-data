# Separating Data Structure from Wire Encoding

When an application serializes a Java object, two distinct decisions are often conflated into one: **what structure and meaning the data has**, and **which bytes that structure is encoded into for transmission**. Separating these two layers makes it possible to replace JSON with a binary format, optimize messages, or upgrade Jackson without accidentally changing the data contract.

For example, a business event might consist of an event ID, occurrence timestamp, monetary amount, and a list of labels. That logical structure can be represented as plain JSON text, Jackson Smile, or CBOR. The three formats have different byte encodings, yet the application can preserve the same business meaning if the mapping is properly designed and tested.

Jackson supports this approach through Databind and format modules. Databind maps Java objects into structured data; each format's factory/parser/generator is responsible for reading or writing the representation on the wire.

## 1. Two Concepts to Keep Separate

**Data structure** describes the meaningful components in a message:

- What fields does the object have?
- Does a field have type string, number, boolean, array, object, or binary data?
- Is the list ordered?
- Which values are required, nullable, or have defaults?
- What identifier does a Map key represent?
- What business meaning do dates/times, currencies, and enums carry?

**Wire encoding** describes how that structure is represented as bytes:

- Are text characters or binary tokens used?
- Are field names written directly or via a shared table?
- How are numbers, strings, and binary values encoded?
- How is data length represented?
- How are messages framed and how is the format identified?

Example of the same logical structure:

```text
Event
 ├── eventId: string
 ├── occurredAt: timestamp
 ├── amount: decimal
 └── labels: array<string>
```

which can be written as JSON:

```json
{
  "eventId": "evt-1001",
  "occurredAt": "2026-11-12T10:30:00Z",
  "amount": 19.95,
  "labels": ["payment", "mobile"]
}
```

or as bytes in Smile/CBOR. The byte sequences are not identical, but the meaning of `eventId`, `occurredAt`, `amount`, and `labels` can be preserved.

Do not use file size or successful deserialization as the sole proof that two payloads share the same structure and semantics.

## 2. Where Each Layer Sits in Jackson

The serialization flow can generally be viewed in layers:

```text
Domain object / DTO
        │
        ▼
Jackson Databind
  - selects serializer by Java type
  - reads properties and values
  - applies annotations/modules
        │
        ▼
Jackson streaming API
  - object / array / field name
  - string / number / boolean / null / binary
        │
        ▼
Format factory + generator
  - JSON, Smile, or CBOR
  - converts tokens into bytes or text
        │
        ▼
Transport / file / message broker
```

The reading direction goes in reverse:

```text
Transport bytes
        │
        ▼
Format factory + parser
        │
        ▼
Jackson token stream
        │
        ▼
Databind deserializer
        │
        ▼
DTO / domain object
```

`ObjectMapper` coordinates Databind with a `JsonFactory`. When using JSON, the default factory handles JSON. When using Smile or CBOR, you pass the corresponding factory into `ObjectMapper`.

The key point is that the format factory changes how data is read/written on the wire. It does not by itself determine all business meaning. Meaning still comes from DTOs, serializers/deserializers, modules, annotations, and the application's data contract.

## 3. How Do JSON, Smile, and CBOR Differ?

Jackson provides popular binary format modules:

| Format | Library/factory | Characteristics |
| --- | --- | --- |
| JSON | jackson-core | Human-readable text, easy to debug, common in HTTP APIs |
| Smile | jackson-dataformat-smile, SmileFactory | Binary format in the Jackson ecosystem, represents JSON-like data with compact tokens |
| CBOR | jackson-dataformat-cbor, CBORFactory | Binary format with an independent standard, supports multiple basic data types and is used outside Jackson |

Smile is designed to encode JSON-style data in a compact binary form. It can leverage sharing of repeated field names or strings to reduce representation overhead in certain payloads.

CBOR is a binary format standardized independently of Jackson. It has major types for integers, byte strings, text strings, arrays, maps, tags, and several scalar forms.

Neither format is "compressed JSON". They have their own encoding rules. Compression is a separate step, such as gzip or zstd, which can be additionally applied at the transport layer if appropriate.

Switching to Smile/CBOR does not automatically guarantee smaller payloads or faster processing. Effectiveness depends on the data, repeated field names, strings, numbers, byte arrays, implementation details, and consumer overhead. Benchmark on representative payloads.

## 4. The Same DTO Can Use Multiple Format Factories

Suppose we have a model:

```java
public record Event(
    String eventId,
    Instant occurredAt,
    BigDecimal amount,
    List<String> labels,
    byte[] payload
) {}
```

Create a mapper for each format:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.dataformat.smile.SmileFactory;
import com.fasterxml.jackson.dataformat.cbor.CBORFactory;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper jsonMapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

ObjectMapper smileMapper = new ObjectMapper(new SmileFactory())
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

ObjectMapper cborMapper = new ObjectMapper(new CBORFactory())
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

The three mappers share the same DTO and Java Time module, but each mapper has a different factory. Configuring `WRITE_DATES_AS_TIMESTAMPS` in this example causes timestamps to be represented as ISO-8601 text in this mapping; if the contract wants a different form, it must be specified and tested separately.

Serialize:

```java
Event event = new Event(
    "evt-1001",
    Instant.parse("2026-11-12T10:30:00Z"),
    new BigDecimal("19.95"),
    List.of("payment", "mobile"),
    new byte[] { 10, 20, 30, 40 }
);

String json = jsonMapper.writeValueAsString(event);

byte[] smileBytes = smileMapper.writeValueAsBytes(event);
byte[] cborBytes = cborMapper.writeValueAsBytes(event);
```

JSON output is directly readable text. Smile and CBOR are binary bytes; they should not be treated as UTF-8 strings.

Deserialize:

```java
Event fromJson = jsonMapper.readValue(json, Event.class);
Event fromSmile = smileMapper.readValue(smileBytes, Event.class);
Event fromCbor = cborMapper.readValue(cborBytes, Event.class);
```

Each mapper must use the factory matching the input bytes. Do not feed Smile bytes into a JSON mapper or CBOR bytes into a Smile mapper and expect Jackson to guess the format automatically.

## 5. Logical Structure Can Match Even When Bytes Differ

Suppose the same `Event` is serialized through the three mappers:

| Component | JSON | Smile | CBOR |
| --- | --- | --- | --- |
| eventId | JSON string | Binary string/token | Text string |
| occurredAt | Per Java Time serializer | Per Java Time serializer and Smile generator | Per Java Time serializer and CBOR generator |
| amount | JSON number | Smile token/number | Number per CBOR encoding |
| labels | JSON array | Binary array/token | CBOR array |
| payload (byte[]) | Usually Base64 string | May use binary token | May use CBOR byte string |

This table describes common Jackson Databind mappings. Exact representations still depend on serializers, module versions, and configuration. Especially for decimals, dates/times, and byte arrays, verify actual values after reading them back.

For `byte[]`, JSON has no dedicated byte string type, so Jackson typically writes the contents as a Base64 string. Smile/CBOR are capable of representing binary values in binary form. This means the same Java property can have different wire types between JSON and binary formats while still mapping back to the same `byte[]`.

Do not compare byte sequences across the three formats to evaluate whether data is identical. Compare business values after deserializing with the corresponding mappers.

## 6. Using the Right API for Binary Output

For JSON, String-based APIs are convenient:

```java
String json = jsonMapper.writeValueAsString(event);
Event restored = jsonMapper.readValue(json, Event.class);
```

For Smile/CBOR, prefer byte or stream APIs:

```java
byte[] bytes = smileMapper.writeValueAsBytes(event);

Event restored = smileMapper.readValue(bytes, Event.class);
```

When working with files or network streams:

```java
try (OutputStream output = Files.newOutputStream(path)) {
    cborMapper.writeValue(output, event);
}

try (InputStream input = Files.newInputStream(path)) {
    Event restored = cborMapper.readValue(input, Event.class);
}
```

Do not use `writeValueAsString()` to obtain output from a binary mapper. Nor should you do:

```java
String text = new String(smileBytes, StandardCharsets.UTF_8);
```

and expect readable content. The bytes can contain invalid UTF-8 sequences, control bytes, or binary tokens. If bytes need to be displayed in logs or a JSON wrapper, deliberately use Base64; this adds another text encoding layer and is no longer the raw Smile/CBOR payload.

## 7. Binary Format Does Not Equal Compression, Encryption, or Schema

Four concepts must be distinguished:

- **Binary serialization**: converting a data structure into a byte sequence according to a format like Smile/CBOR.
- **Compression**: reducing byte size using algorithms such as gzip/zstd.
- **Encryption**: encrypting to protect content confidentiality, requiring key management and authentication by design.
- **Schema**: describing fields, types, requiredness, versions, and data meaning.

Smile/CBOR do not automatically encrypt data for confidentiality and do not replace TLS or encryption at rest. They also do not automatically compress the entire payload like gzip.

A CBOR payload may be self-describing at the data-type level, but that does not mean it contains a complete business schema such as "the `amount` field is VND currency, scale 2, required in event version 3." Applications still need a separate contract or schema.

Similarly, serializing a Java class to Smile/CBOR does not mean the class name, package, or Java schema is embedded into the bytes for the consumer to reconstruct the object automatically. The consumer still needs to know the target type and mapping rules. Type metadata is only written when the application explicitly configures polymorphic typing or a corresponding serializer.

## 8. Choosing a Format Based on Consumers and Contracts

Choose a format based on the entire data path:

| Criterion | JSON | Smile | CBOR |
| --- | --- | --- | --- |
| Human readability | Very good | Low | Low |
| Broad support outside Java | Very broad | Depends on Smile ecosystem support | Broad thanks to CBOR standard |
| Binary payload | Usually represented via Base64 | Has binary token | Has byte string |
| Interoperability | Universal | Requires consumer Smile support | Consumers need CBOR support |
| Manual debugging | Easy | Requires decoder/tool | Requires decoder/tool |
| Business schema | Needs separate contract | Needs separate contract | Needs separate contract |

JSON is usually suitable for public HTTP APIs, configuration, and integrations requiring manual readability. Smile can fit when both producer and consumer use the Jackson ecosystem and need a compact binary format. CBOR fits when a binary format with an independent standard and multi-platform implementations is needed.

Do not choose Smile just because the application already uses Jackson; nor choose CBOR just because it is a standard. Consumers, observability tooling, versioning, media types, throughput, and operational requirements determine the choice.

## 9. Media Types and Format Negotiation

When transmitting over HTTP, producer and consumer must agree on the format via headers or a defined protocol.

For example:

- JSON typically uses `application/json`.
- CBOR typically uses `application/cbor`.
- Smile uses a media type agreed upon by the system and consumers; a common value is `application/x-jackson-smile`.

Requests can use `Content-Type` to indicate the body format; `Accept` can express the response formats the client accepts.

Do not guess formats by trying multiple mappers sequentially on the same bytes. That introduces ambiguity, wastes resources, and can cause a parser to misinterpret data. Identify the format via media type, message header, protocol envelope, or channel configuration.

If a broker has separate topics per format, document this clearly in the schema registry/topic documentation. If the same topic carries multiple formats, require an explicit format header and a policy for handling mismatches between the header and bytes.

## 10. Framing and Message Boundaries Are Transport Responsibilities

A byte stream does not automatically tell a consumer where one message ends. When transmitting binary data over TCP, sockets, or continuous streams, the system needs framing rules:

- Length prefix.
- A format-safe message delimiter.
- The broker's frame protocol.
- HTTP body boundaries.
- A container/envelope with a defined length.

Do not assume one parser call always corresponds to one message across all transports. Know whether the transport delivers a complete message, a frame, or a stream containing multiple values.

For example, a business envelope can carry version and payload:

```json
{
  "schemaVersion": 2,
  "eventType": "customer.updated",
  "payload": {
    "customerId": "cus-1042",
    "displayName": "Nguyen An"
  }
}
```

This logical envelope can be encoded in JSON, Smile, or CBOR. The transport must still determine message boundaries and the format of each frame.

If multiple consecutive messages need to be read from a stream, use a defined framing protocol and test cases with concatenated messages, truncated mid-frame messages, and trailing data after a frame.

## 11. Field Names and Map Keys Do Not Automatically Keep the Same Wire Representation

JSON objects require property names to be strings. Jackson Databind typically handles property names and `Map` keys through field-name/key serializers.

At the format level, CBOR allows map keys of more types than text strings. However, do not deduce that `Map<K, V>` used with Jackson Databind will automatically write every Java key as a typed CBOR-native key. Standard mapping still relies on the field-name API and key serializers.

For example:

```java
Map<CurrencyCode, BigDecimal> rates = ...;
```

If the key is a custom domain type, define a key serializer/deserializer per the contract and test it separately with each format factory. Do not assume a custom key serializer behaves identically if a format does not support the same kind of field names.

When you need maps with non-string keys conforming strictly to the CBOR data model, check the API of the `jackson-dataformat-cbor` version in use and consider using the CBOR tree/token API or a specialized data model. Do not rely on CBOR specification capabilities to conclude that every Databind mapping path supports the same types.

## 12. Numeric Types and Precision

JSON represents numbers as text. CBOR has binary integer and floating-point types; Smile also has dedicated numeric tokens. Jackson Databind decides which serializer is used for a Java type, while the format generator decides how to write that token.

For business data, pay special attention to:

- `int`/`long` may be constrained by the consumer's range.
- `BigInteger` needs to preserve full magnitude.
- `BigDecimal` needs defined precision and scale.
- `double`/`float` have binary representation error.
- Non-Java consumers may use different numeric types or lose precision.

Monetary example:

```java
BigDecimal amount = new BigDecimal("19.9500");
```

If scale is part of the business meaning, test scale as well. If only numeric value matters, compare with `compareTo` instead of `equals`:

```java
assertEquals(0, expectedAmount.compareTo(actualAmount));
```

Do not coerce `BigDecimal` into `double` just to use a common serializer. Choose the appropriate representation and test through the exact mapper/consumer.

## 13. Dates, Times, and Enums Still Need Explicit Rules

Binary encoding does not automatically resolve timezones or enum versioning. If `Instant` is written as an ISO string, Smile/CBOR still encode the string value using the format's string mechanism. If the serializer writes numeric timestamps, consumers need to know the unit and epoch.

Similarly, enums may be written by constant name or external code depending on configuration. Renaming an enum in Java should not change public codes if the contract requires stability.

Explicitly specify:

- Whether timestamps are epoch seconds, milliseconds, or ISO-8601.
- Whether timezone/offset is included.
- Which scale decimals use.
- How enum codes can be extended.
- Whether unrecognized values are rejected, kept as raw codes, or mapped to `UNKNOWN`.

These rules belong to the schema/contract layer, not properties automatically obtained by using a binary format.

## 14. Schema Evolution: Binary Does Not Make Contracts Automatically Stable

A message can be serialized as Smile or CBOR and still suffer breaking changes when:

- Renaming a field.
- Changing a field's type.
- Removing a field that older consumers still need.
- Changing `null` to omitted.
- Changing the unit of a number.
- Changing an enum code.
- Changing an object structure into an array.
- Changing business meaning while keeping the same field name.

Use an envelope or metadata to identify the schema version:

```java
public record EventEnvelope<T>(
    int schemaVersion,
    String eventType,
    T payload
) {}
```

When deserializing a generic envelope, preserve full generic type information using `TypeReference` or `JavaType`:

```java
JavaType type = mapper.getTypeFactory()
    .constructParametricType(EventEnvelope.class, CustomerUpdated.class);

EventEnvelope<CustomerUpdated> envelope =
    mapper.readValue(bytes, type);
```

Having `schemaVersion` does not perform migration automatically. The application must select readers/DTOs by version, support old payloads during transition periods, and test consumers accordingly.

Do not confuse the Smile/CBOR format version with the business schema version. Format version is about how to decode bytes; schema version is about message structure and meaning.

## 15. Dependencies Must Be Synchronized

Format modules are separate dependencies. Maven example using the Jackson BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.x.y</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-smile</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-cbor</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
```

Replace `2.x.y` with the Jackson 2.x release chosen by the project. The BOM keeps Jackson artifacts on the same release train. If a framework manages Jackson versions, follow the version set supported by that framework.

Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.x.y"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-smile")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-cbor")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
```

Verify dependency resolution to prevent Core, Databind, and format modules from drifting out of sync. Do not inspect only the compile classpath; the runtime classpath is what actually runs parsers/generators.

## 16. Testing Semantics Instead of Comparing Bytes Across Formats

A good compatibility test creates an independent expected object, serializes it through each format, and deserializes it using the corresponding mapper.

Example:

```java
Event expected = new Event(
    "evt-1001",
    Instant.parse("2026-11-12T10:30:00Z"),
    new BigDecimal("19.9500"),
    List.of("payment", "mobile"),
    new byte[] { 10, 20, 30, 40 }
);

byte[] smile = smileMapper.writeValueAsBytes(expected);
byte[] cbor = cborMapper.writeValueAsBytes(expected);

Event fromSmile = smileMapper.readValue(smile, Event.class);
Event fromCbor = cborMapper.readValue(cbor, Event.class);

assertEquals(expected.eventId(), fromSmile.eventId());
assertEquals(expected.eventId(), fromCbor.eventId());

assertEquals(expected.occurredAt(), fromSmile.occurredAt());
assertEquals(expected.occurredAt(), fromCbor.occurredAt());

assertEquals(0, expected.amount().compareTo(fromSmile.amount()));
assertEquals(0, expected.amount().compareTo(fromCbor.amount()));

assertEquals(expected.labels(), fromSmile.labels());
assertEquals(expected.labels(), fromCbor.labels());

assertArrayEquals(expected.payload(), fromSmile.payload());
assertArrayEquals(expected.payload(), fromCbor.payload());
```

Use `assertArrayEquals` for `byte[]`. If `Event` is a record, the default `equals` on a record compares array fields by identity; therefore, do not rely solely on `assertEquals(expected, restored)` to verify byte array contents.

If `BigDecimal` scale is part of the contract, add an assertion on scale rather than comparing values with `compareTo` alone.

### 16.1. Why Not Compare Bytes?

Formats use different encodings, so differing bytes are expected. Even within the same format, changing property order, features, or serializer versions can change bytes while logical data remains equivalent.

Compare byte-for-byte only when the contract genuinely requires a canonical byte representation, such as digital signatures or hashes computed over the exact bytes. In that case, specify canonicalization explicitly; do not assume the default mapper always generates identical byte sequences across all versions.

### 16.2. Limitations of Tree Comparison

For data consisting only of objects, arrays, strings, numbers, booleans, and null, you can read payloads into `JsonNode` to compare logical structure.

However, `byte[]` is an example of a difference: JSON usually represents it as Base64 text, whereas CBOR/Smile may return a binary token. The tree nodes of two mappers can differ in node type even though binding back to `byte[]` yields the same result.

Therefore, choose the comparison strategy according to the contract:

- Compare trees for data portions sharing the same logical wire types.
- Compare domain objects for business meaning.
- Compare raw bytes when byte-level encoding is part of the contract.
- Compare schemas when verifying published structure and types.

## 17. Storing Binary Fixtures and Testing Interoperability

Sample Smile/CBOR payloads can be stored in `src/test/resources`:

```text
src/test/resources/contracts/
  event-v1.json
  event-v1.smile
  event-v1.cbor
  event-v1-invalid.cbor
```

Binary fixtures are not human-readable, so also store documentation describing:

- Format and library version that generated the fixture.
- Schema version and event type.
- Meaning of the sample payload.
- Edge cases being tested.
- How to regenerate the fixture if needed.

Tests read fixtures with the corresponding mapper:

```java
Event event = smileMapper.readValue(
    resourceBytes("contracts/event-v1.smile"),
    Event.class
);
```

Or CBOR:

```java
Event event = cborMapper.readValue(
    resourceBytes("contracts/event-v1.cbor"),
    Event.class
);
```

To test real interoperability, include payloads produced by an independent consumer/producer or standard-compliant fixtures, not only payloads generated by the mapper under test itself. If both sides share the same encoding bug/assumption, internal round-trip tests can mask the issue.

## 18. Testing Missing Data, Null, Unknown Fields, and Wrong Types

Binary formats do not eliminate the need to test schema edge cases.

For each format, test:

- Missing required fields.
- Nullable fields with `null` value.
- Fields with default values.
- Unknown fields.
- Fields with the wrong type.
- Numbers exceeding range or precision.
- Excessively long strings.
- Empty, null, and multi-element collections.
- Empty and large binary payloads.
- Older message versions.

The same `DeserializationFeature` can be used across mappers of different formats, but parsers and modules still have format-specific behaviors. Configure and test each mapper individually rather than assuming JSON tests automatically cover Smile/CBOR.

Example enabling strict unknown-property handling:

```java
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory())
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

If consumers need forward compatibility and must ignore new fields, choose a lenient policy intentionally. If extension fields must be preserved, use `Map`/`JsonNode` or a dedicated extension model rather than discarding unknown data.

## 19. Streaming and Payload Size

Binary serialization can still produce very large payloads. A compact format does not replace resource limits.

For large objects, you can write directly to an `OutputStream`:

```java
try (OutputStream output = Files.newOutputStream(path)) {
    cborMapper.writeValue(output, largeEvent);
}
```

When reading:

```java
try (InputStream input = Files.newInputStream(path)) {
    Event event = cborMapper.readValue(input, Event.class);
}
```

Distinguish between:

- Total message size.
- Nesting depth.
- Number of elements in an array.
- Length of each string/byte string.
- Parse time.
- Concurrent message count.
- Memory required to materialize objects.

If millions of records must be processed, consider streaming item by item rather than deserializing the entire payload into a `List<Event>`. If the transport has frame limits, validate frame size before building object graphs.

## 20. Logging and Observing Binary Payloads

Do not log bytes by converting them directly to UTF-8. Such logs can contain garbage characters, truncate data, or cause the logging pipeline to mishandle encoding.

Safer observation approaches:

- Log metadata such as format, event type, schema version, byte length, and correlation id.
- Deserialize using the format-appropriate mapper and log selected redacted fields.
- Use a Smile- or CBOR-aware decoder/tool when investigating payloads.
- Only Base64-encode bytes when attaching a small sample to a text-only sink; protect sensitive data and cap log size.

Binary formats do not make payloads inherently safe. Data can still contain tokens, personal information, or secrets. Apply redaction and access control policies just as with JSON.

## 21. Common Errors When Switching from JSON to Binary Formats

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Reading bytes with JSON mapper fails | Bytes are encoded with Smile/CBOR | Use a mapper with the matching format factory |
| Binary output turns into garbled text | Using String API or arbitrary UTF-8 decoding | Use `writeValueAsBytes`/`OutputStream` |
| Consumer cannot receive payload | Consumer does not support format or media type mismatches | Align format, header, and decoder |
| Payload is not as small as expected | Data is unsuitable or format overhead is high | Benchmark representative payloads; measure compression if used |
| Byte array differs in tree comparison | JSON Base64 string differs from binary node | Bind to `byte[]` and compare contents |
| Map key type is not preserved | Databind uses field-name/key serializers | Define key mapping and test per format |
| Numbers lose precision | Consumer or serializer uses unsuitable numeric type | Specify decimal/integer and test range/scale |
| Old consumer cannot read message | Schema changed even though format is valid | Version schemas and keep compatibility fixtures |
| Mapper cannot find factory/module | Missing format dependency | Add the corresponding module and align Jackson BOM |
| Runtime method/class errors | Core, Databind, and format module versions differ | Inspect runtime dependency tree |
| Logs contain garbage characters | Binary bytes treated as UTF-8 | Log metadata or decode with matching mapper |
| Parser misreads frames | Transport boundaries undefined | Use explicit framing/message boundaries |

## 22. Design and Format Migration Process

When considering switching JSON to Smile or CBOR:

1. Define the business structure independently of the format.
2. Write DTOs/schemas and representative sample payloads.
3. Verify whether consumers support Smile/CBOR.
4. Select a format based on interoperability, tooling, performance, and operational needs.
5. Add the corresponding format module and synchronize Jackson versions.
6. Create dedicated mappers with format-specific factories.
7. Specify media types, message headers, and framing.
8. Test binary values, decimals, dates/times, enums, and `Map` keys.
9. Define schema version separately from format version.
10. Write fixtures and semantic compatibility tests.
11. Benchmark size, throughput, latency, and memory on real payloads.
12. Switch consumers only once both sides support the format and a transition plan is ready.
13. Keep the JSON path during migration if clients cannot switch simultaneously.
14. Monitor decode errors, payload sizes, and version mismatches after rollout.

Do not change formats solely because of a small microbenchmark. Measure the entire pipeline, including encoding, transmission, decoding, mapping, logging, and consumer operations.

## 23. Comprehensive Practice Exercise

Create an event:

```java
public record PaymentEvent(
    String eventId,
    Instant occurredAt,
    BigDecimal amount,
    List<String> labels,
    byte[] rawPayload
) {}
```

Carry out the following:

1. Create an `ObjectMapper` for JSON.
2. Create a mapper using `SmileFactory`.
3. Create a mapper using `CBORFactory`.
4. Register `JavaTimeModule` on all three mappers.
5. Configure timestamp serialization consistently.
6. Serialize the same event into a JSON string, Smile bytes, and CBOR bytes.
7. Read each output using the corresponding mapper.
8. Compare `eventId`, `occurredAt`, `amount`, `labels`, and the contents of `rawPayload`.
9. Use `assertArrayEquals` for the byte array.
10. Verify `BigDecimal` by value and scale according to the contract.
11. Read binary fixtures generated by another producer if available.
12. Try using the wrong mapper to observe format mismatch errors.
13. Send payloads over a transport with explicit media types/headers.
14. Test message framing and truncated payloads.
15. Benchmark JSON, Smile, and CBOR on a real payload set.
16. Record size, serialization/deserialization time, and memory usage.
17. Change the schema version and test old/new consumers.
18. Confirm logs do not arbitrarily convert binary bytes into UTF-8.

The exercise is complete when you can prove the three mappers produce different bytes while preserving the specified business values, and consumers know precisely how to identify and decode each payload.

## 24. Key Takeaways

- Data structure describes fields, types, and meaning; encoding describes how that structure becomes bytes.
- Databind maps Java objects; the format factory/parser/generator determines how JSON, Smile, or CBOR is read/written.
- The same DTO does not imply identical bytes or wire shapes.
- Smile is a binary format in the Jackson ecosystem; CBOR is a binary format with an independent standard.
- Binary serialization is not automatically compression, encryption, or a schema registry.
- Use `writeValueAsBytes`/`OutputStream` for binary output and the matching mapper when reading.
- Do not convert Smile/CBOR bytes to UTF-8 to inspect contents.
- `byte[]` can be a Base64 string in JSON and a binary value in binary formats.
- CBOR supports broader map keys at the standard level, but do not assume Databind `Map<K,V>` automatically uses every native key type.
- Specify number precision, timestamp timezone, enum codes, and `null` semantics.
- Format version differs from schema version; consumers still need to know the target type and contract.
- Use media types/headers and framing to identify formats and message boundaries.
- Compare semantics after deserialization, not bytes across formats unless canonical bytes are part of the contract.
- Use independent fixtures to test interoperability, not just round-trips within the same mapper.
- Align Jackson Core, Databind, and format modules using a BOM.
- Benchmark on real payloads and control size, element count, depth, memory, and concurrency.

Define data structure and meaning first, then choose an encoding suited to consumers. When the two layers are separated and backed by dedicated fixtures and contract tests, applications can switch between JSON, Smile, and CBOR without confusing byte changes with business data changes.
