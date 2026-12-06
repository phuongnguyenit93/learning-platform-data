# The Role of CBOR and Smile Modules

Jackson is commonly used to serialize Java objects into JSON text, but in some systems, data needs to be transmitted or stored in binary form. Binary formats can reduce payload size, avoid text representation overhead, and directly support certain data types such as byte strings. Within the Jackson ecosystem, two modules commonly mentioned for this purpose are CBOR and Smile.

CBOR is a binary format standardized in RFC 8949. It describes values such as integers, byte strings, text strings, arrays, maps, tags, booleans, null, and floating-point numbers. Because it has an independent specification, CBOR is suitable when exchanging data with systems not written in Java or not using Jackson.

Smile is a JSON-like binary format designed for the Jackson ecosystem. It represents object, array, and scalar structures as binary tokens that are more compact than JSON text; it has a mechanism for sharing field names and certain repeated strings within a document to reduce duplicate data. Smile is useful when both sides can use a library that supports Smile, especially in internal communication or for storing Jackson payloads.

Both modules connect to Jackson databind. Applications can continue using familiar DTOs, records, Maps, collections, annotations, serializers/deserializers, and the Tree Model. The main changes lie in the factory/parser/generator and the bytes transmitted over the wire.

## 1. Where Do Binary Formats Fit in the Jackson Architecture?

Jackson is divided into multiple layers:

| Component | Role |
|---|---|
| jackson-core | Streaming API, parser, generator, and tokens |
| jackson-annotations | Annotations describing property and type mappings |
| jackson-databind | ObjectMapper, serializer, deserializer, Tree Model, and data binding |
| jackson-dataformat-cbor | CBORFactory, parser, and generator for CBOR |
| jackson-dataformat-smile | SmileFactory, parser, and generator for Smile |

Dataformat modules provide a way to convert binary syntax into tokens that Jackson understands. Databind continues converting tokens into Java objects or converting Java objects into tokens.

~~~text
Java object / DTO / JsonNode
             |
             v
       Jackson Databind
             |
             v
       JsonGenerator API
             |
       +-----+------+
       |            |
       v            v
   CBORFactory   SmileFactory
       |            |
       v            v
   CBOR bytes    Smile bytes
       |            |
       +-----+------+
             |
       Network / File
             |
       +-----+------+
       |            |
       v            v
   CBORParser    SmileParser
       |            |
       +-----+------+
             |
             v
       Jackson Databind
             |
             v
       Java object / JsonNode
~~~

Because they share Jackson databind, most business code does not need to know whether a payload is encoded with CBOR or Smile. The transport layer and mapper configuration determine the actual format.

## 2. The Role of CBOR

CBOR stands for Concise Binary Object Representation. This format is standardized in RFC 8949 and is designed to represent JSON-like data structures using compact binary codes.

CBOR has the following main data groups:

| CBOR Group | Meaning |
|---|---|
| Unsigned integer | Non-negative integer |
| Negative integer | Negative integer |
| Byte string | Binary byte sequence |
| Text string | Unicode string |
| Array | Ordered sequence of elements |
| Map | Collection of key/value pairs |
| Tag | Attaches additional semantics to a value |
| Simple value | Boolean, null, and simple values |
| Floating-point | Floating-point number |

Example JSON data:

~~~json
{
  "device": "sensor-17",
  "temperature": 24.75,
  "active": true
}
~~~

A corresponding CBOR representation contains the same values but encoded into bytes according to CBOR rules. You cannot read that payload as ordinary UTF-8 text and expect to see field names or JSON braces.

### 2.1. CBOR Is Suitable for Cross-System Exchange

CBOR is advantageous when:

- Both sides use different languages or runtimes.
- One side does not use Jackson.
- The protocol requires a binary format with a public specification.
- The data includes byte strings or tag semantics.
- IoT systems, resource-constrained devices, or binary protocols need compact payloads.
- A format is needed that can be verified by multiple independent implementations.

CBOR does not depend on Java class names, packages, or Jackson-specific metadata. However, both sides still need to agree on a schema: key names, data types, tags used, value ranges, and field semantics.

### 2.2. CBOR Does Not Equal a Schema

CBOR defines how data items are encoded. It does not by itself define that the key `temperature` must be in decimal Celsius or what kind of identifier the key `device` must be.

The application contract still needs to describe:

- Required keys.
- Data types and value ranges.
- Units of measurement.
- Tag semantics, if any.
- Payload version.
- Unknown field policy.
- Compatibility rules between producer and consumer.

CBOR solves encoding. Schema and validation solve data meaning.

### 2.3. CBOR Map Keys Are More Flexible Than JSON Object Keys

In CBOR, map keys can be many types of data items, not just text strings. Traditional JSON objects use string property names.

When binding POJOs, Jackson databind typically works with property names and key serializers/deserializers according to Jackson's model. Therefore, CBOR's ability to represent general map keys does not mean every CBOR map with complex keys can be bound directly into a Java bean.

If a protocol uses non-string keys, check the CBOR module's API and serializers, then write independent fixtures for that exact map shape.

## 3. The Role of Smile

Smile is a binary format designed for Jackson to represent JSON-like data compactly and efficiently. It has its own parser/generator and integrates with databind via `SmileFactory`.

Smile focuses on familiar structures:

- Objects and field names.
- Arrays.
- Strings.
- Integers and floating-point numbers.
- Booleans and null.
- Binary payloads.
- Type/metadata according to the capabilities of the format and Jackson.

One advantage of Smile is that it can share field names and certain repeated string values within the same document. When objects have many records with the same keys such as `id`, `type`, `timestamp`, repeated names can be encoded more shortly after their first appearance.

Example JSON with multiple objects:

~~~json
[
  {"type": "reading", "device": "sensor-1", "value": 21.5},
  {"type": "reading", "device": "sensor-2", "value": 22.1},
  {"type": "reading", "device": "sensor-3", "value": 20.9}
]
~~~

Smile can leverage repeated field names and strings to reduce duplicated data in the encoding. Actual effectiveness depends on payload structure and content.

### 3.1. Smile Typically Fits the Jackson Ecosystem

Smile is useful when:

- Both producer and consumer use Jackson or a Smile-compatible implementation.
- Payloads have many repeated field names/strings.
- The system wants to reduce the overhead of transmitting JSON text.
- Data is stored in caches or internal messages.
- Existing DTOs and databind configurations need to be reused.

Smile is not a JSON text format that can be read directly in a text editor. It is also not a universal binary standard equivalent to CBOR. When communicating with external systems, you must confirm the consumer has a compatible Smile parser.

### 3.2. Smile Is Not a General-Purpose Compression Algorithm

Smile has compact encoding and in-document string/name sharing, but it should not be treated like gzip, zstd, or an arbitrary compression algorithm.

If a payload contains large blobs, images, or already-compressed data, Smile may not reduce size significantly. If transport compression is needed, consider protocol-level compression and measure total CPU, latency, memory, and byte size.

## 4. Comparing CBOR and Smile

| Criterion | CBOR | Smile |
|---|---|---|
| Specification | Standardized in RFC 8949 | Binary format of the Jackson ecosystem |
| Goal | Cross-system binary data model exchange | Compact JSON-like representation for Jackson |
| Interoperability | Many implementations outside Java | Depends on consumer supporting Smile |
| Structure | Integer, byte/text string, array, map, tag, simple value | Object, array, scalar, and binary tokens per Smile |
| Map keys | Can be data items of multiple types | Follows Smile's object/field model |
| Repeated fields/strings | Encoded per CBOR rules | Has mechanism to share field names/strings within a document |
| Jackson integration | CBORFactory and databind | SmileFactory and databind |
| Visual debuggability | Low, requires decoder/tool | Low, requires decoder/tool |
| Cross-language usage | Suitable if both sides agree on schema | Requires a library supporting Smile |
| When to choose | Public binary protocols, cross-system exchange | Internal communication using Jackson |

No format is always faster or smaller in every scenario. Small payloads, heavily repeated structures, large binary fields, or numeric data can yield different results. Benchmark using data representative of your application.

## 5. Adding Dependencies for CBOR and Smile

CBOR module:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-cbor</artifactId>
</dependency>
~~~

Smile module:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-smile</artifactId>
</dependency>
~~~

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-cbor")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-smile")
}
~~~

If using the Jackson BOM, you do not need to declare a separate version for each module included in the BOM. Example Maven dependency management:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>...</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The coordinates of the BOM and modules must be verified against the major line chosen by the project. Do not mix Jackson modules from different major lines just because the artifact names look similar.

### 5.1. Synchronizing Versions

CBOR/Smile modules depend on Jackson core and integrate with databind. If the module, core, and databind are incompatible, linkage errors such as `NoSuchMethodError`, `NoClassDefFoundError`, or parser/generator errors may occur.

After adding dependencies, check the resolved graph:

Maven:

~~~bash
mvn dependency:tree
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Check both the runtime classpath and the final artifact. Do not just verify that the dependency appears in the build file.

## 6. Creating a CBOR Mapper

The Jackson CBOR module provides `CBORFactory`. You can create an `ObjectMapper` using this factory:

~~~java
import com.fasterxml.jackson.dataformat.cbor.CBORFactory;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper cborMapper =
    new ObjectMapper(new CBORFactory());
~~~

From here, you can use the databind API:

~~~java
byte[] payload = cborMapper.writeValueAsBytes(event);

OrderEvent restored =
    cborMapper.readValue(payload, OrderEvent.class);
~~~

`writeValueAsBytes()` returns a byte array containing the CBOR encoding. `readValue(byte[], Class)` reads those bytes into a Java object.

Do not use `writeValueAsString()` to transport CBOR. CBOR data is binary; converting it into a String using a standard charset can corrupt the byte sequence.

### 6.1. Using ObjectReader/ObjectWriter

~~~java
ObjectWriter writer = cborMapper.writerFor(OrderEvent.class);
ObjectReader reader = cborMapper.readerFor(OrderEvent.class);

byte[] payload = writer.writeValueAsBytes(event);
OrderEvent restored = reader.readValue(payload);
~~~

`ObjectWriter` and `ObjectReader` allow fixing the target/source type and per-operation configuration. They are useful when a mapper serves multiple message types.

## 7. Creating a Smile Mapper

The Smile module provides `SmileFactory`:

~~~java
import com.fasterxml.jackson.dataformat.smile.SmileFactory;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper smileMapper =
    new ObjectMapper(new SmileFactory());
~~~

Usage is similar:

~~~java
byte[] payload = smileMapper.writeValueAsBytes(event);

OrderEvent restored =
    smileMapper.readValue(payload, OrderEvent.class);
~~~

Jackson databind still handles POJOs and annotations. `SmileFactory` handles binary encoding/decoding.

Do not read Smile bytes using `new String(payload, UTF_8)`. If logging is needed for debugging, deserialize into an object or `JsonNode` and then write a safe, controlled text representation.

### 7.1. Headers and Document Boundaries

Smile has its own format-specific framing/header rules. Jackson's parser and generator handle them according to configuration and module version. If another system reads Smile, both sides must agree on format options and how documents are recognized.

Do not manually add or strip header bytes using string manipulation. Configure `SmileFactory` or the corresponding module API and test with real payloads.

## 8. Using the Same DTO for JSON, CBOR, and Smile

Example DTO:

~~~java
public record TelemetryEvent(
    String eventId,
    String deviceId,
    Instant occurredAt,
    BigDecimal value,
    boolean active
) {}
~~~

A JSON, CBOR, and Smile mapper can use the same model:

~~~java
ObjectMapper jsonMapper = new ObjectMapper();

ObjectMapper cborMapper =
    new ObjectMapper(new CBORFactory());

ObjectMapper smileMapper =
    new ObjectMapper(new SmileFactory());
~~~

Creating payloads:

~~~java
TelemetryEvent event = new TelemetryEvent(
    "evt-100",
    "sensor-17",
    Instant.parse("2026-11-12T08:30:00Z"),
    new BigDecimal("24.75"),
    true
);

byte[] cborBytes = cborMapper.writeValueAsBytes(event);
byte[] smileBytes = smileMapper.writeValueAsBytes(event);
String jsonText = jsonMapper.writeValueAsString(event);
~~~

The three outputs differ in encoding but can represent the same logical data. Consumers use the corresponding mapper to read them:

~~~java
TelemetryEvent fromCbor =
    cborMapper.readValue(cborBytes, TelemetryEvent.class);

TelemetryEvent fromSmile =
    smileMapper.readValue(smileBytes, TelemetryEvent.class);

TelemetryEvent fromJson =
    jsonMapper.readValue(jsonText, TelemetryEvent.class);
~~~

Using the same DTO does not mean the three formats produce the same bytes. Nor does it guarantee every JSON feature has the same semantics in binary formats. Check special types, custom serializers, type metadata, binary values, and map keys.

## 9. Configuring Java Time and Additional Modules

If a DTO contains `Instant`, `LocalDate`, `Optional`, or Java types requiring additional modules, register the corresponding modules on the binary mappers just as on the JSON mapper.

Example:

~~~java
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());
cborMapper.registerModule(new JavaTimeModule());
cborMapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());
smileMapper.registerModule(new JavaTimeModule());
smileMapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

Specific date/time configuration depends on the contract. If one system expects an epoch timestamp while another expects an ISO-8601 string, do not assume the same DTO will automatically produce identical semantics if mapper configurations differ.

You can create a shared configuration helper for registering required modules, but do not share a `JsonFactory` across formats. Each mapper needs a factory matching its format.

## 10. CBOR and Binary Data Types

A notable difference between JSON text and CBOR is that CBOR has byte string as a native data type. JSON has no byte string primitive; applications typically represent `byte[]` as a Base64 string or a numeric structure.

Example DTO:

~~~java
public record Attachment(
    String fileName,
    byte[] content
) {}
~~~

When using a JSON mapper, `byte[]` is typically represented as a Base64 string by Jackson's default serializer. With CBOR, the module can write `byte[]` as a CBOR byte string, which is more suitable for binary data.

~~~java
Attachment attachment = new Attachment(
    "sample.bin",
    new byte[] { 1, 2, 3, 4, 5 }
);

byte[] cbor = cborMapper.writeValueAsBytes(attachment);
Attachment restored =
    cborMapper.readValue(cbor, Attachment.class);
~~~

Verify the actual representation with tests and check with non-Jackson consumers. If the contract requires Base64 text even in CBOR, configure an appropriate serializer rather than relying on defaults.

Do not use CBOR solely to avoid Base64 if the payload still has to pass through a system that only accepts JSON. Binary benefits only exist when the entire transmission path supports the proper media type and byte payload.

## 11. CBOR Tags and Semantics Beyond JSON

CBOR supports tags to attach additional meaning to data items. For example, RFC 8949 defines tags for bignum, decimal fraction, bigfloat, date/time, and other data types.

Tags do not automatically turn into a Java type with exact semantics in every Jackson module. The ability to parse, write, and map tags depends on the CBOR module version and how the application uses the Streaming API or databind.

If a protocol relies on tags:

- Document the tag numbers and semantics explicitly in the schema.
- Verify whether the producer/consumer implementations support those tags.
- Check whether tags are preserved, interpreted, or ignored when passing through `JsonNode`/POJOs.
- Create independent CBOR byte fixtures.
- Test round-trips across different implementations.
- Do not assume tags are preserved when converting CBOR to JSON or Smile.

In particular, when converting a CBOR document with tags into a `JsonNode`, some semantics may no longer be representable in a general JSON tree. If a tag carries business meaning, an explicit mapping is required.

## 12. Smile and Field Name / String Sharing

Smile optimizes JSON-like payloads by encoding field names and string values according to its own rules. Repeated field names can be referenced via a shared table instead of being written in full multiple times.

This benefits record-like payloads:

~~~json
[
  {"eventType": "reading", "deviceId": "sensor-1", "status": "ok"},
  {"eventType": "reading", "deviceId": "sensor-2", "status": "ok"},
  {"eventType": "reading", "deviceId": "sensor-3", "status": "ok"}
]
~~~

In JSON text, the strings `eventType`, `deviceId`, `status`, and `reading`, `ok` appear repeatedly. Smile can encode certain repeated strings more compactly within document scope.

The benefit depends on the data:

- Objects with many repeated field names often have opportunities to reduce bytes.
- Payloads consisting mostly of binary blobs may not benefit much.
- A single small object may not yield significant savings.
- Random, non-repeating strings may not benefit from sharing.

Do not conclude that Smile is always smaller than CBOR or JSON. Benchmark with a representative set of real payloads.

## 13. Tree Model with CBOR and Smile

Both mappers can read data into a `JsonNode`:

~~~java
JsonNode cborTree = cborMapper.readTree(cborBytes);
JsonNode smileTree = smileMapper.readTree(smileBytes);
~~~

You can inspect fields:

~~~java
String deviceId = cborTree.path("deviceId").asText();
BigDecimal value = cborTree.path("value").decimalValue();
~~~

After creating a tree, you can write it to another format:

~~~java
String json = jsonMapper
    .writerWithDefaultPrettyPrinter()
    .writeValueAsString(cborTree);
~~~

Or convert a JSON tree into CBOR:

~~~java
JsonNode jsonTree = jsonMapper.readTree(jsonText);
byte[] cborPayload = cborMapper.writeValueAsBytes(jsonTree);
~~~

This is conversion through the data model. Semantics not present in a general `JsonNode`, such as certain CBOR tags or format-specific metadata, may be lost. Do not use tree conversion if all binary details or tags must be preserved.

## 14. Streaming API for CBOR and Smile

When payloads are large or the application needs token-level control, you can use the factory to create a `JsonParser`/`JsonGenerator`.

CBOR:

~~~java
CBORFactory factory = new CBORFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        // Process each token.
    }
}
~~~

Smile:

~~~java
SmileFactory factory = new SmileFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        // Process each token.
    }
}
~~~

Both parsers emit Jackson `JsonToken` values so streaming code can use the same processing model. If you need to create a generator:

~~~java
try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    generator.writeStartObject();
    generator.writeStringField("deviceId", "sensor-17");
    generator.writeNumberField("value", 24.75);
    generator.writeEndObject();
}
~~~

A generator created from `CBORFactory` writes CBOR; a generator from `SmileFactory` writes Smile. There is no need to manually encode headers or tokens.

Streaming is useful when:

- Data is large and you do not want to hold the entire object graph.
- You want to process record by record.
- Memory must be bounded.
- Only certain fields in the payload are needed.
- You want to control token write order or handle errors early.

## 15. Sending Binary Payloads Over HTTP

When using CBOR or Smile over HTTP, `Content-Type` must indicate the format. Common media types:

| Format | Common media type |
|---|---|
| JSON | application/json |
| CBOR | application/cbor |
| Smile | application/x-jackson-smile |

The media type must be agreed upon by both sides, and the framework must have a corresponding converter/codec. For public APIs, check the media type conventions supported by partner systems.

Example sending CBOR bytes via an HTTP client:

~~~java
byte[] body = cborMapper.writeValueAsBytes(event);

HttpRequest request = HttpRequest.newBuilder(uri)
    .header("Content-Type", "application/cbor")
    .POST(HttpRequest.BodyPublishers.ofByteArray(body))
    .build();
~~~

The receiving side reads the bytes:

~~~java
OrderEvent event =
    cborMapper.readValue(requestBodyBytes, OrderEvent.class);
~~~

The example above illustrates raw payload bytes. In real applications, the HTTP framework can automatically select a converter based on `Content-Type` and `Accept`. Verify that the converter is registered and do not accidentally send binary byte payloads under a JSON `Content-Type`.

### 15.1. Content Negotiation

An endpoint can support multiple representations:

- `application/json`
- `application/cbor`
- `application/x-jackson-smile`

The client sends `Accept` to request the desired format; the server returns the matching `Content-Type`. If the server does not support the format, it must return an appropriate error rather than sending binary bytes under a JSON label.

Do not silently fall back to another format without indicating it. The client may attempt to parse the bytes according to the received media type.

## 16. Transport Over Message Brokers and Storage

Binary payloads can be sent over Kafka, RabbitMQ, or other message brokers as byte arrays. Producer and consumer need to agree on:

- Format identifier or `Content-Type`.
- Schema/version.
- Encoding and framing.
- Message key and partitioning, if applicable.
- Compression at the broker/transport layer.
- Retention and replay compatibility.
- How to handle payloads from older producers.

Example envelope metadata:

~~~text
content-type: application/cbor
schema-version: 2
payload: <binary bytes>
~~~

Do not rely on file extensions or guessing the format from bytes if explicit metadata can be passed.

When saving files, use appropriate extensions and metadata, such as `.cbor` or `.smile`. Do not open binary files in a text editor and edit them directly.

If payloads need long-term storage, manage schema versions and keep readers compatible with versions that may still be replayed. Changes to DTOs or serializers can make old payloads unable to bind.

## 17. Compatibility and Versioning

CBOR and Smile are encoding formats, not replacements for schema versioning. A payload can still change semantics when fields are renamed, change types, or change meaning.

There should be a way to identify the version:

~~~json
{
  "schemaVersion": 2,
  "eventType": "telemetry"
}
~~~

With binary formats, the version can live in a message envelope or inside the data model itself. Do not confuse the format version of Smile/CBOR with the application's schema version.

Changes to evaluate:

| Change | Risk |
|---|---|
| Add optional field | Usually easy to stay compatible if consumers ignore unknown fields |
| Add required field | Can prevent older consumers from binding |
| Rename field | Breaking change if aliases are not supported |
| Change integer to string | Changes data type |
| Change decimal precision/scale | Can change semantics |
| Change enum code | Older consumers may reject it |
| Change discriminator | May fail to resolve subtype |
| Change CBOR tag | Can change semantics outside `JsonNode` |
| Change format from JSON to Smile | Consumers need a Smile parser and new media type |

Keep byte fixtures of older versions and verify that newer consumers can read them if policy requires backward compatibility.

## 18. CBOR and Smile Do Not Provide Security by Themselves

Binary formats do not automatically encrypt, authenticate, or protect payloads from tampering. CBOR/Smile bytes can still contain untrusted data.

You must still apply:

- TLS when transmitting over the network.
- Authentication and authorization at the transport/application layer.
- Request/message size limits.
- Parser constraints and nesting limits where supported.
- Range, precision, and schema validation.
- Not enabling broad polymorphic typing for external input.
- Using logical subtype IDs and allowlists if polymorphism is needed.
- Updating Jackson and parser dependencies according to advisories.
- Not deserializing into arbitrary types controlled by the payload.
- Limiting processing time and record counts.

CBOR tags or Smile metadata are not authorization mechanisms. A binary format also does not make data safe merely because a human cannot open it in a text editor.

### 18.1. Controlling Polymorphic Deserialization

If using `@JsonTypeInfo`, prefer logical type IDs and explicitly declared subtypes. Do not let the payload choose arbitrary Java class names.

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = SensorReading.class, name = "reading"),
    @JsonSubTypes.Type(value = SensorAlert.class, name = "alert")
})
public interface SensorEvent {}
~~~

Test unknown type IDs and missing discriminators. If input comes from external devices or partners, only accept allowed subtypes.

### 18.2. Parser and Payload Limits

If your Jackson version supports `StreamReadConstraints`, configure appropriate nesting, string, and number limits. Also limit body size at the HTTP gateway or broker consumer.

CBOR and Smile can contain large binary payloads or deeply nested structures. Do not assume binary format means small payloads or that the parser cannot be exhausted of resources.

## 19. Performance and Choosing a Format via Benchmarks

When comparing JSON, CBOR, and Smile, measure all of:

- Payload size in bytes.
- Serialization time.
- Deserialization time.
- CPU and allocations.
- Peak memory.
- Throughput under high concurrency.
- Compression cost, if applicable.
- Rate of malformed or incompatible payloads.
- Debuggability and operational readiness.

Example of a simple measurement to run on representative data:

~~~java
byte[] json = jsonMapper.writeValueAsBytes(event);
byte[] cbor = cborMapper.writeValueAsBytes(event);
byte[] smile = smileMapper.writeValueAsBytes(event);

System.out.println("JSON bytes: " + json.length);
System.out.println("CBOR bytes: " + cbor.length);
System.out.println("Smile bytes: " + smile.length);
~~~

This only measures the size of a single payload, not a complete performance benchmark. To measure throughput/latency, use JMH or an appropriate harness, warm up the JVM, repeat many iterations, and use the same data and equivalent mapper configurations.

Do not draw conclusions from a single payload. A structure with many repeated field names can behave differently from a payload consisting mainly of long strings or byte arrays.

### 19.1. Operational Trade-offs

| Factor | JSON text | CBOR | Smile |
|---|---|---|---|
| Visual debuggability | Easy | Hard | Hard |
| Common tooling | Broad | Ecosystem-dependent | Narrower |
| Interoperability | Very broad | Broad per RFC | Requires Smile support |
| Binary values | Usually Base64/string or other structure | Has byte string | Has binary token |
| Compact payload | Can be larger | Usually compact | Can be compact when strings repeat |
| Schema | Requires separate contract | Requires separate contract | Requires separate contract |
| Security | Requires controls | Requires controls | Requires controls |

If observability and broad compatibility matter more than a few percent of payload size, JSON may still be the best choice. If a cross-system protocol needs a binary standard, consider CBOR. If both sides control Jackson and want compact encoding, consider Smile.

## 20. Round-Trip Testing for CBOR and Smile

A basic test:

~~~java
@Test
void cborRoundTripPreservesEvent() throws Exception {
    TelemetryEvent source = sampleEvent();

    byte[] bytes = cborMapper.writeValueAsBytes(source);

    TelemetryEvent restored =
        cborMapper.readValue(bytes, TelemetryEvent.class);

    assertEquals(source, restored);
}
~~~

Smile:

~~~java
@Test
void smileRoundTripPreservesEvent() throws Exception {
    TelemetryEvent source = sampleEvent();

    byte[] bytes = smileMapper.writeValueAsBytes(source);

    TelemetryEvent restored =
        smileMapper.readValue(bytes, TelemetryEvent.class);

    assertEquals(source, restored);
}
~~~

Round-trip testing confirms the mapper can read back data it wrote itself. However, it does not prove interoperability with other implementations or a published schema.

### 20.1. Comparing the Data Model Instead of Bytes

Two serializations of the same object can produce different bytes due to property ordering, generator options, or format-specific encoding. Do not assert byte array equality unless the contract requires deterministic/canonical encoding and it has been properly configured.

You can read payloads into `JsonNode` and compare structures:

~~~java
JsonNode expected = jsonMapper.valueToTree(source);

JsonNode fromCbor = cborMapper.readTree(cborBytes);
JsonNode fromSmile = smileMapper.readTree(smileBytes);

assertEquals(expected, fromCbor);
assertEquals(expected, fromSmile);
~~~

This checks the data model seen by the mappers. It does not check tags or format-specific metadata that may have been dropped.

### 20.2. Independent Interoperability Testing

If CBOR is exchanged with an implementation in another language:

- Obtain CBOR fixtures generated by that implementation.
- Read the fixtures with Jackson.
- Write payloads with Jackson and read them with the partner implementation.
- Verify map keys, integer ranges, decimals, byte strings, tags, and nulls.
- Keep fixtures organized by schema version.

With Smile, verify that producer and consumer use supported Jackson versions and compatible configurations. Do not assume non-Jackson consumers have a Smile parser available.

## 21. Testing Binary Payloads and Special Types

You should have fixtures for:

- Empty byte arrays and large byte arrays.
- Integers at boundaries.
- `BigInteger`/`BigDecimal` if used by the contract.
- Timestamps and timezones.
- Enums and unknown enums.
- Polymorphic subtypes.
- Null/missing/empty collections.
- Map keys.
- Unknown fields.
- Truncated payloads or invalid bytes.
- CBOR tags if used by the protocol.
- Binary format headers/framing if applicable.

Testing `byte[]`:

~~~java
@Test
void preservesBinaryAttachment() throws Exception {
    Attachment source = new Attachment(
        "sample.bin",
        new byte[] { 1, 2, 3, 4, 5 }
    );

    byte[] bytes = cborMapper.writeValueAsBytes(source);
    Attachment restored =
        cborMapper.readValue(bytes, Attachment.class);

    assertArrayEquals(source.content(), restored.content());
}
~~~

Tests should not rely solely on object equality if the class uses arrays, because default `equals()` on arrays compares identity. Use `assertArrayEquals` to compare byte contents.

## 22. Common Pitfalls

| Pitfall | Cause | Resolution |
|---|---|---|
| Reading CBOR with a JSON mapper | Wrong factory/parser | Use `CBORFactory` |
| Reading Smile with a CBOR mapper or vice versa | Mixing up binary formats | Select mapper matching `Content-Type`/format id |
| Converting binary bytes to UTF-8 String | Binary payload is not text | Keep `byte[]` or `InputStream` |
| Upgrading only the dataformat module | Core/databind version mismatch | Use BOM and check dependency tree |
| Thinking CBOR/Smile have a built-in schema | Confusing encoding with contract | Define schema/version separately |
| Assuming Smile is compatible with every parser | Smile is not as universal as CBOR | Confirm consumer has a Smile implementation |
| Assuming CBOR tags always map to Java types | Tag support depends on module | Test specific tags and specify mappings |
| Assuming binary is always smaller than JSON | Payload depends on content | Benchmark with real data |
| Using Tree Model to preserve all tags | `JsonNode` does not carry all format semantics | Keep format-specific representation when needed |
| Not sending the right `Content-Type` | Consumer selects wrong parser | Agree on media type and content negotiation |
| Not versioning payloads | Old consumers cannot read new messages | Add schema version and keep old fixtures |
| Not limiting payloads | Parsers can still exhaust resources | Limit request size, tokens, and time |
| Asserting absolute byte output | Encodings may differ even for the same data model | Compare `JsonNode` or verify canonical encoding |
| Round-trip passes but partner cannot read | Both sides used the same implementation | Test independent fixtures/interoperability |

## 23. Process for Choosing CBOR or Smile

1. Identify producers and consumers, and the language/runtime of each side.
2. If an open binary standard is needed, evaluate CBOR first.
3. If both sides use Jackson and need compact JSON-like encoding, evaluate Smile.
4. Check module and dependency compatibility via BOM.
5. Define schema, media type, and payload version.
6. Test special types such as `byte[]`, `BigInteger`, `BigDecimal`, date/time, and polymorphism.
7. Benchmark size, latency, CPU, and memory on real payloads.
8. Configure a dedicated mapper/factory per format.
9. Test round-trips and independent fixtures from other implementations if applicable.
10. Verify HTTP/broker adapters transmit bytes and `Content-Type` properly.
11. Limit input, control subtypes, and keep dependencies updated.
12. Keep old fixtures/versions to protect replay and backward compatibility.

## 24. Principles to Keep in Mind

- CBOR is a binary format standardized in RFC 8949.
- Smile is a JSON-like binary format tied to the Jackson ecosystem.
- Both modules provide dedicated factory/parser/generator implementations while reusing Jackson databind.
- Use CBOR when interoperability with independent implementations is needed.
- Use Smile when producer/consumer support Smile and compactness gains are measured.
- CBOR/Smile are encodings; they do not automatically define a business schema.
- Use `byte[]` or streams to transmit binary data; do not arbitrarily convert bytes to UTF-8 Strings.
- Use the matching `CBORFactory` or `SmileFactory` for each payload.
- Align modules with Jackson core/databind using a BOM or dependency constraints.
- Verify byte strings, tags, map keys, and large numbers against the actual contract.
- Do not assume the Tree Model preserves every CBOR-specific semantic.
- Agree on `Content-Type`, schema version, and framing at the transport layer.
- Binary formats do not automatically encrypt, authenticate, or protect data.
- Benchmark on real payloads instead of assuming a format is always faster or smaller.
- Test round-trips alongside independent fixtures and interoperability when partners are outside Jackson.

CBOR and Smile extend Jackson to binary formats while retaining most of the familiar databind experience. CBOR fits when an encoding with a public specification and multi-implementation exchange is required; Smile fits when all sides support Jackson's format and want to leverage compact encoding for JSON-like data. The choice should be based on interoperability, schema, media type, actual data types, security, and benchmarks, and then safeguarded with fixtures and contract tests.
