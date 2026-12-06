# Declaring Format When Sending and Receiving to Avoid Misreading Content

Jackson supports many data formats beyond plain JSON text, including binary formats such as CBOR, Smile, BSON, and Avro. These formats can help reduce payload size, speed up processing, or satisfy a specific system's contract. However, bytes of one format cannot be arbitrarily read by a parser of another format. If the sender produces CBOR while the receiver uses a JSON `ObjectMapper`, the result is usually a parse error or misinterpreted data.

To avoid that error, both communicating sides must agree on the wire format and declare it explicitly in protocol metadata. With HTTP, the request `Content-Type` describes the format of the sent body; `Accept` describes the response format the client wants to receive. With message brokers or files, equivalent metadata such as content type, schema ID, schema version, and file format is needed. On the Java side, select the matching Jackson factory/mapper for the validated metadata before deserializing.

An important principle: **format metadata, the chosen parser, and the actual bytes must be consistent**. Do not guess formats from filenames or the first few bytes in a public API, do not convert binary bytes to a UTF-8 `String`, and do not treat `Content-Encoding` as the data format name.

Examples use Jackson 2.x. Exact modules and media type names may depend on format/version or system conventions; publish a clear contract for both producer and consumer.

## 1. What Is a Wire Format?

A wire format is how data is represented as bytes for transmission or storage. The same Java object can be encoded into many different forms:

```text
Java object
    |
    +-- JSON mapper --> UTF-8 JSON bytes
    |
    +-- CBOR mapper --> CBOR binary bytes
    |
    +-- Smile mapper -> Smile binary bytes
    |
    +-- BSON mapper --> BSON document bytes
    |
    +-- Avro mapper --> Avro encoded bytes + schema contract
```

Example object:

```java
public record DeviceEvent(
        String deviceId,
        long sequence,
        boolean active) {
}
```

JSON can represent it as:

```json
{
  "deviceId": "sensor-17",
  "sequence": 42,
  "active": true
}
```

CBOR or Smile represents the same information as binary byte sequences. The logical content is identical, but the bytes do not look like JSON text and require the corresponding parser.

### 1.1. Distinguishing Data Format from Encoding and Compression

Three concepts are often confused:

| Concept | Answers the question | Examples |
|---|---|---|
| Data format / media type | What format structures the payload? | `application/json`, `application/cbor`, `application/x-jackson-smile` |
| Character encoding | Under which character set are text bytes decoded into characters? | UTF-8 for JSON/XML/YAML text |
| Content encoding | How has the payload been compressed or transformed at the transport layer? | `gzip`, `br` |

For example, an HTTP body can be gzip-compressed CBOR:

```http
Content-Type: application/cbor
Content-Encoding: gzip
```

`Content-Type` still states that the body after decoding content coding is CBOR. `Content-Encoding` indicates that decompression is required before passing bytes to the CBOR parser. Gzip does not turn CBOR into JSON and does not change which mapper must be used.

For binary formats, do not mechanically append `charset=UTF-8` as done for text. CBOR/Smile/BSON/Avro are binary representations; a charset does not describe how to parse their structure.

## 2. Common Binary Formats in Jackson

Jackson provides separate dataformat modules. Add the matching module and create a mapper using that format's factory.

| Format | Commonly used Jackson module | Factory/mapper | Common media type or convention |
|---|---|---|---|
| CBOR | `jackson-dataformat-cbor` | `CBORFactory` / `CBORMapper` | `application/cbor` |
| Smile | `jackson-dataformat-smile` | `SmileFactory` / `ObjectMapper` | `application/x-jackson-smile` in the Jackson ecosystem |
| BSON | `jackson-dataformat-bson` | `BsonFactory` / `ObjectMapper` | Commonly `application/bson`; verify with target system |
| Avro | `jackson-dataformat-avro` | `AvroFactory` / `AvroMapper` | Media type/schema contract defined by protocol or platform |
| Ion | `jackson-dataformat-ion` | `IonFactory` / corresponding mapper | `application/ion` in systems using Amazon Ion |

Media type names must be agreed upon by both parties. For formats with registered media types, prefer the standard name. For specialized formats or custom packaging, use a documented vendor media type or internal media type; do not invent unnecessary aliases.

Not all binary formats share the same properties. CBOR and Smile can carry JSON-style structured data; BSON has its own document model and data types; Avro generally requires a matching schema to read binary payloads. Declaring `Content-Type` does not supply a missing schema by itself.

## 3. Selecting the Right Jackson Factory for Bytes

For JSON:

```java
ObjectMapper jsonMapper = new ObjectMapper();
```

For CBOR:

```java
import com.fasterxml.jackson.dataformat.cbor.CBORFactory;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());
```

For Smile:

```java
import com.fasterxml.jackson.dataformat.smile.SmileFactory;

ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());
```

Creating bytes:

```java
DeviceEvent event = new DeviceEvent("sensor-17", 42L, true);

byte[] cborBytes = cborMapper.writeValueAsBytes(event);
byte[] smileBytes = smileMapper.writeValueAsBytes(event);
byte[] jsonBytes = jsonMapper.writeValueAsBytes(event);
```

Reading bytes with the corresponding mapper:

```java
DeviceEvent fromCbor = cborMapper.readValue(cborBytes, DeviceEvent.class);
DeviceEvent fromSmile = smileMapper.readValue(smileBytes, DeviceEvent.class);
DeviceEvent fromJson = jsonMapper.readValue(jsonBytes, DeviceEvent.class);
```

Do not do the following:

```java
// Wrong: CBOR bytes are not JSON text.
String text = new String(cborBytes, StandardCharsets.UTF_8);
DeviceEvent event = jsonMapper.readValue(text, DeviceEvent.class);
```

Converting binary bytes to a `String` using UTF-8 can produce garbage characters, lose bytes, or accidentally create a string that looks valid while corrupting the payload. Use `byte[]`, `InputStream`, or `ByteBuffer` per the transport API; only decode to `String` when the payload is genuinely text with a known charset.

## 4. Configuring Mappers by Declared Media Type

The receiving side needs to map a media type to an appropriate parser. You can build a fixed registry:

```java
public final class WireMappers {
    public static final String JSON = "application/json";
    public static final String CBOR = "application/cbor";
    public static final String SMILE = "application/x-jackson-smile";

    private final Map<String, ObjectMapper> readers;

    public WireMappers() {
        Map<String, ObjectMapper> configured = new HashMap<>();
        configured.put(JSON, new ObjectMapper());
        configured.put(CBOR, new ObjectMapper(new CBORFactory()));
        configured.put(SMILE, new ObjectMapper(new SmileFactory()));
        this.readers = Map.copyOf(configured);
    }

    public ObjectMapper readerFor(String normalizedMediaType) {
        ObjectMapper mapper = readers.get(normalizedMediaType);
        if (mapper == null) {
            throw new UnsupportedPayloadFormatException(normalizedMediaType);
        }
        return mapper;
    }
}
```

In production code, parse media types using the HTTP library/framework instead of manually splitting header strings. Headers can include parameters such as `charset` or `version`; compare type/subtype after normalization and apply an explicit policy for parameters.

Example handling a request:

```java
MediaType mediaType = MediaType.parseMediaType(contentTypeHeader);
String key = mediaType.getType() + "/" + mediaType.getSubtype();

ObjectMapper mapper = wireMappers.readerFor(key);
DeviceEvent event = mapper.readValue(requestBodyBytes, DeviceEvent.class);
```

The snippet uses `org.springframework.http.MediaType`; if not using Spring, use the media type parser of your HTTP framework. Do not use the raw unnormalized header as a lookup key if parameters or case differences may occur.

### 4.1. The Registry Must Be an Allowlist

Do not take a class/factory name from a header and instantiate it via reflection. Unsafe example:

```java
String className = request.getHeader("X-Mapper-Class");
Class<?> factoryClass = Class.forName(className);
```

Instead, permit only a fixed set of server-configured media types. Headers only select an entry from the registry; they must never install plugins, load classes, or mutate mapper options.

### 4.2. Do Not Reconfigure Mappers Per Request

`ObjectMapper` should be completely configured before concurrent use. Create one mapper for JSON, one for CBOR, and one for Smile, then reuse them. Do not toggle default typing, swap modules, or modify subtype registries based on client-sent media types.

If two endpoints have different policies, create separately configured mappers/readers for each use case. Do not take a mapper actively serving requests and change its factory between calls.

## 5. HTTP `Content-Type` Describes the Uploaded Body Format

When a client sends a request with a body, `Content-Type` describes the media type of that body:

```http
POST /events HTTP/1.1
Host: api.example.test
Content-Type: application/cbor
Content-Length: 84

<binary CBOR bytes>
```

The server reads the header, checks that the media type is supported, picks the matching mapper, and deserializes the bytes. If the body is Smile while the header claims CBOR, the server picks the wrong parser and will typically report a mapping/parse error.

`Content-Type` is not trustworthy proof that the bytes actually conform to the format. It is metadata declared by the sender. The server must still parse and reject invalid bytes under the selected parser.

### 5.1. Missing or Unsupported `Content-Type`

For endpoints supporting multiple formats, require an explicit `Content-Type`. If the header is missing or unsupported, return an error per HTTP contract instead of guessing from the body.

Common HTTP status codes:

- `415 Unsupported Media Type`: the server does not support the request body's media type.
- `400 Bad Request`: the media type is supported, but the body is malformed or cannot be mapped.

If an API has a default convention when the header is missing, documentation must state it clearly, e.g. "missing `Content-Type` is treated as JSON." Do not guess inconsistently across endpoints.

### 5.2. Do Not Use File Extensions as the Source of Truth

A filename like `event.cbor` is a hint for humans, not proof that the bytes are actually CBOR. Files can be renamed, misuploaded, or created by a different version. Rely on upload metadata (an accepted media type), the right parser, and appropriate schema/version checks; file extensions only assist user experience.

## 6. HTTP `Accept` Describes the Response Format the Client Wants

`Accept` is a response negotiation header. It does not describe the format of the request body.

Example where a client sends JSON but wants CBOR back:

```http
POST /events HTTP/1.1
Content-Type: application/json
Accept: application/cbor

{"deviceId":"sensor-17","sequence":42,"active":true}
```

The server reads the request with a JSON mapper, processes the event, then serializes the response with a CBOR mapper and returns:

```http
HTTP/1.1 200 OK
Content-Type: application/cbor

<binary CBOR bytes>
```

The two headers serve different roles:

| Header | Question |
|---|---|
| `Content-Type` | Which format encodes the body I just sent? |
| `Accept` | Which formats can the response I want to receive use? |
| Response `Content-Type` | Which format did the server actually use for the returned body? |

If the server cannot produce any representation listed in `Accept`, HTTP typically uses `406 Not Acceptable`. If multiple representations match, the server selects according to q-values, preference order, and API policy.

### 6.1. Client Accepts Multiple Formats

Example:

```http
Accept: application/cbor, application/json;q=0.8
```

The client prefers CBOR, yet still accepts JSON at lower priority. The server can choose JSON if CBOR is unsupported or disallowed by policy.

When responses vary by `Accept`, intermediate caches must know the representation depends on this header. For HTTP caching, servers generally need to send `Vary: Accept` where appropriate to avoid serving a cached JSON response to a request negotiating CBOR.

### 6.2. Never Return the Wrong `Content-Type`

If the server serializes using `CBORFactory`, the response must declare the agreed CBOR media type. Do not return `Content-Type: application/json` just because the DTO is a Java object or because an earlier endpoint used JSON.

Clients typically pick parsers from response headers. A wrong header can cause the client to try parsing binary bytes as JSON text and fail in hard-to-diagnose places.

## 7. Spring MVC Example with `consumes` and `produces`

In Spring MVC, mappings can declare accepted and returned media types:

```java
@PostMapping(
        path = "/events",
        consumes = "application/cbor",
        produces = "application/cbor"
)
public EventResponse receive(@RequestBody DeviceEvent event) {
    return eventService.handle(event);
}
```

`consumes` constrains the request media type; `produces` describes the response representation the endpoint can provide. However, annotations do not automatically install a CBOR converter. The application must register an HTTP message converter using `CBORFactory`/CBOR mapper, and that converter must support the declared media type.

If the same endpoint must support both JSON and CBOR, register converters for both and test content negotiation:

```java
@PostMapping(
        path = "/events",
        consumes = {"application/json", "application/cbor"},
        produces = {"application/json", "application/cbor"}
)
public EventResponse receive(@RequestBody DeviceEvent event) {
    return eventService.handle(event);
}
```

The framework chooses converters based on request `Content-Type` and response `Accept`. Verify converter ordering and supported media types; do not assume the default JSON converter will automatically accept CBOR.

In non-Spring applications, the same principle applies in JAX-RS, servlet filters, or HTTP handlers: check media types, pick configured readers/writers, and return accurate response headers.

## 8. Client Example Sending CBOR and Reading a CBOR Response

Java client side:

```java
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());

byte[] body = cborMapper.writeValueAsBytes(
        new DeviceEvent("sensor-17", 42L, true));

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/events"))
        .header("Content-Type", "application/cbor")
        .header("Accept", "application/cbor")
        .POST(HttpRequest.BodyPublishers.ofByteArray(body))
        .build();
```

When receiving the response:

```java
HttpResponse<byte[]> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofByteArray());

if (response.statusCode() / 100 != 2) {
    throw new RemoteApiException(response.statusCode());
}

String responseContentType = response.headers()
        .firstValue("Content-Type")
        .orElseThrow(() -> new IllegalStateException("Missing Content-Type"));

MediaType responseType = MediaType.parseMediaType(responseContentType);
if (!responseType.isCompatibleWith(MediaType.parseMediaType("application/cbor"))) {
    throw new IllegalStateException("Unexpected response media type: " + responseType);
}

EventResponse result = cborMapper.readValue(
        response.body(), EventResponse.class);
```

This example assumes the client only accepts a CBOR response. If the client sends multiple options in `Accept`, select the mapper based on the actual response `Content-Type`, not merely the format preferred in the request.

In production code, validate status code, content type, content encoding, body size, and timeout before deserializing. Do not read an unbounded response body into `byte[]` if a remote server could return an enormous payload.

## 9. Content-Encoding and Compressing Binary Payloads

A binary format can be compressed before transmission:

```http
Content-Type: application/cbor
Content-Encoding: gzip
```

Logical processing order:

```text
HTTP body bytes
      |
      v
Decode Content-Encoding (gzip)
      |
      v
CBOR bytes
      |
      v
CBORFactory / CBOR mapper
      |
      v
Java object
```

Do not pass gzip bytes directly into `CBORFactory`; decompress according to content encoding first. Conversely, do not declare `Content-Encoding: gzip` if the bytes are uncompressed.

When supporting compression, bound all of:

- Size of compressed bytes received over the network.
- Size of decompressed bytes after decompression.
- Compression ratio and decompression time.
- Number of requests decompressed concurrently.

If you only limit compressed size, a payload with a very high compression ratio can expand into huge amounts of data. That is why post-decompression limits are needed before parsing.

## 10. Binary Payloads Have No Charset

For JSON text, UTF-8 is standard and mandated in modern JSON interchange. For CBOR/Smile/BSON/Avro, bytes are not plain UTF-8 text.

Do not do:

```java
String payload = new String(bytes, StandardCharsets.UTF_8);
```

to "peek at" a CBOR document. The conversion can corrupt the byte sequence and insert replacement characters.

Pass bytes directly:

```java
DeviceEvent event = cborMapper.readValue(bytes, DeviceEvent.class);
```

If a system only permits text transport, binary bytes can be wrapped as Base64 inside JSON:

```json
{
  "format": "cbor",
  "payloadBase64": "..."
}
```

In that case, the outer message is JSON (`Content-Type: application/json`); the `payloadBase64` field is a Base64 string holding the binary payload. The receiver must decode Base64, check size, and pick a parser from a format ID allowlist. Never label the outer body `application/cbor` when it is actually JSON containing Base64.

## 11. BSON and Binary Document Formats

BSON is a binary representation for documents with JSON-like structure but distinct data types and encoding. Jackson has `jackson-dataformat-bson` with `BsonFactory`.

Example mapper initialization:

```java
import com.fasterxml.jackson.dataformat.bson.BsonFactory;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper bsonMapper = new ObjectMapper(new BsonFactory());
byte[] bson = bsonMapper.writeValueAsBytes(event);
DeviceEvent restored = bsonMapper.readValue(bson, DeviceEvent.class);
```

When transmitting BSON, both sides must agree on media type, framing, and schema/model. BSON can contain types without a one-to-one equivalent in ordinary JSON scalars. Do not assume every BSON document can be replaced with JSON without losing semantics.

The media type `application/bson` is used in some systems; check the target system's protocol/SDK instead of applying it arbitrarily. If a media type is not standardized in an internal contract, publish an explicit vendor media type and version.

## 12. Avro Requires a Matching Schema

Avro is a binary serialization format commonly used in data pipelines and event streaming. Unlike more self-describing formats, Avro binary data generally requires the writer schema to decode properly.

With the Jackson Avro module, applications can use `AvroMapper`/schema APIs. General example:

```java
AvroMapper avroMapper = new AvroMapper();
AvroSchema schema = avroMapper.schemaFor(DeviceEvent.class);

byte[] bytes = avroMapper.writer(schema).writeValueAsBytes(event);
DeviceEvent restored = avroMapper.readerFor(DeviceEvent.class)
        .with(schema)
        .readValue(bytes);
```

Exact APIs may differ by Jackson Avro version; check the Javadoc for the module in use. The key point is that the schema used for writing must be discoverable when reading. Simply declaring `Content-Type` as `application/avro` is insufficient if the consumer does not know the writer schema.

In message brokers, Avro is usually accompanied by a schema registry or a schema ID/version in headers/envelopes. Consumers use the schema ID to retrieve the writer schema, then deserialize and optionally apply a reader schema to resolve evolution.

Do not pass untrusted payload-supplied schema IDs into arbitrary class/schema loaders. Schema registry access must be controlled and permit only valid subjects/versions.

## 13. Binary Formats May Require Schema Version or Framing

Media type answers "what is the format?", but may not answer everything:

- Which schema was used?
- Which payload version was written?
- Does one body contain a single record or multiple records?
- Is there a length prefix, checksum, or message envelope?
- Is compression applied?
- Is there application-layer encryption/signing?

Example message envelope:

```text
Transport headers:
  content-type: application/avro
  content-encoding: gzip
  schema-id: 1042
  schema-version: 3

Body:
  gzip(Avro binary bytes encoded with writer schema 1042)
```

CBOR/Smile may also need `schemaVersion` if both sides evolve field semantics over time. Do not rely on Java class names or field ordering to infer schema versions.

## 14. Message Brokers: Sending Format Alongside Messages

In message brokers, the body is typically just bytes. Consumers need metadata to choose a parser. Depending on the broker, metadata can reside in properties or headers:

```text
Message:
  contentType = application/cbor
  schemaVersion = 2
  correlationId = ...
  body = <CBOR bytes>
```

With Kafka, record headers can carry content type/schema metadata; with AMQP, message properties have a content-type field; other platforms have their own envelopes. Exact header names must be standardized across the system.

Producers must set metadata matching the serializer that produced the body. Consumers must inspect metadata before deserializing. If content type is missing, apply an explicit policy: reject, route to a known legacy handler, or use a documented default version. Never guess by trying every parser on every message.

### 14.1. Do Not Rely Solely on Topic Names

A topic like `events-cbor` can be a helpful convention, but consumers should still verify message metadata or the topic contract. A misconfigured producer can publish JSON into a CBOR topic.

Topic names, schema registry subjects, and content types should be consistent. If a topic accepts only one format, document that in the schema/contract and monitor for format mismatches.

### 14.2. Dead-Lettering and Format Errors

If a consumer cannot parse bytes:

- Do not infinitely retry an unfixable malformed payload.
- Record content type, schema ID/version, and correlation ID.
- Route the message to dead-letter/quarantine per policy.
- Do not log raw binary bytes or secrets.
- Distinguish format errors, schema errors, and business processing errors.

Retries are appropriate for transient errors like schema registry unavailability; malformed payloads usually need quarantine or producer fixes.

## 15. Files and Object Storage: Storing Metadata with Bytes

When storing binary payloads as files or in object storage, keep media type and schema metadata alongside the object:

```text
Object key: events/2026/11/12/evt-100.cbor
Content-Type: application/cbor
Content-Encoding: (none)
Metadata:
  schema-version: 2
  producer: telemetry-service
Body: <CBOR bytes>
```

If only bytes are stored without format/version, future consumers may not know which parser or schema to use. File extensions can help humans, but object metadata or a manifest should be the primary source of format truth.

For user-imported files, do not blindly trust the browser-sent `Content-Type`. Verify with the appropriate parser, enforce byte limits, and reject mismatches. If the application accepts multiple formats, users must choose the format explicitly or the system needs a validated manifest.

## 16. Should Format Be Auto-Detected from Bytes?

Jackson provides format detection mechanisms such as `DataFormatDetector` for factories that support recognition. These can be useful when processing legacy file archives with a known set of candidate formats.

However, auto-detection should not be the default policy for public APIs:

- Not every format has a unique magic header or enough signal to distinguish in all cases.
- Prefix bytes can be truncated or payloads corrupted.
- Some formats can share leading bytes or detectors rely on heuristics.
- Trying multiple parsers increases CPU usage and introduces ambiguous behavior.
- Detection does not replace authentication, schema validation, or resource limits.

If forced to support legacy auto-detection, try only a fixed list of factories, cap the number of inspected bytes, enforce parser resource limits, and reject ambiguous results. After detection, still validate schema/contract and never use bytes to choose arbitrary classes.

For new protocols, send an explicit media type or format ID.

## 17. When Media Type and Bytes Do Not Match

For example, a server receives:

```http
Content-Type: application/json
```

but the body is CBOR bytes. The server picks the JSON mapper per the header and parsing fails. Do not automatically fall back to CBOR after the JSON parser fails, as that creates ambiguity and hides producer bugs.

Scenarios and responses:

| Metadata | Actual bytes | Response |
|---|---|---|
| JSON | Valid JSON | Read with JSON mapper |
| CBOR | Valid CBOR | Read with CBOR mapper |
| Smile | CBOR | Reject mismatch |
| JSON | CBOR | Reject mismatch; require producer to fix header |
| No type | Any binary | Reject or route via known legacy contract |
| Avro + valid schema ID | Avro bytes matching schema | Fetch writer schema then deserialize |
| Avro + nonexistent schema ID | Avro bytes | Report schema metadata error; do not guess schema |

Do not "try JSON, if it fails try CBOR, if it fails try Smile" on every request. A payload with an unclear format should be treated as invalid under the contract.

## 18. Versioning and Compatibility Between Producer and Consumer

Binary formats do not automatically guarantee schema compatibility. For instance, if a producer adds a required field, changes `sequence` from integer to string, or alters the semantics of `active`, old consumers may fail to read or misread data.

Manage:

- Format/media type.
- Schema version or schema ID.
- Rules for adding/removing/changing fields.
- Default values and nullable semantics.
- Enum evolution.
- Compatibility policy between writer and reader schemas.
- Support window for older payload versions.

With Avro, use writer and reader schemas to perform schema resolution per Avro rules. With CBOR/Smile, use envelopes or headers with schema versions and versioned DTOs. With BSON, align data types and semantics with consumers.

Do not use Java class names as versions. Package refactoring should not alter wire contracts.

## 19. Do Not Use One Mapper for All Formats

A mapper built from a JSON factory creates JSON parsers/generators. Renaming the variable to `cborMapper` does not make it read CBOR:

```java
ObjectMapper mapper = new ObjectMapper();
// this mapper still uses the JSON factory.
```

Mappers must be created with the proper factory:

```java
ObjectMapper jsonMapper = new ObjectMapper();
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());
ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());
```

Shared configuration can be applied via helpers or modules, but each format needs its own factory. Verify that custom serializers/deserializers, naming strategies, subtypes, and features work properly on each mapper.

Do not assume every annotation or module works identically across every dataformat. Binary formats can have limitations around types, root values, object IDs, or native type support depending on module/version.

## 20. Using `ObjectReader` and `ObjectWriter` by Format and Type

After creating a format-specific mapper, you can create immutable readers/writers for target types:

```java
ObjectReader cborEventReader = cborMapper.readerFor(DeviceEvent.class);
ObjectWriter cborEventWriter = cborMapper.writerFor(DeviceEvent.class);

byte[] bytes = cborEventWriter.writeValueAsBytes(event);
DeviceEvent restored = cborEventReader.readValue(bytes);
```

This encapsulates target types and per-use-case features. `ObjectReader`/`ObjectWriter` do not change the mapper's dataformat factory; a reader created from a JSON mapper remains a JSON reader.

If an endpoint needs strict trailing-data checks or a specific view, configure it on the corresponding reader/writer instead of mutating a global mapper after it is in use.

## 21. Checking Framing and Trailing Bytes

An ordinary HTTP body typically represents one document or message under the contract. Some binary formats/transports may support sequences or multi-record framing.

Determine:

- Does one body contain exactly one object or a sequence?
- Is there a length prefix or message boundary?
- Is there a schema ID/header prefix?
- Is there a checksum or signature?
- Are trailing bytes after the first object rejected?

For single-value contracts, enable `FAIL_ON_TRAILING_TOKENS` if supported by the parser/format and test trailing bytes. For sequences, use a streaming reader/parser and limit record counts. Never slice payloads at an assumed offset if framing is not specified.

## 22. Charset, BOM, and Text Formats

Some Jackson formats are text (JSON, XML, YAML); some are binary. For text formats, agree on encoding, usually UTF-8 for HTTP JSON. For binary formats, do not apply a charset as if decoding text.

If a payload is UTF-8 JSON, use `application/json` and UTF-8 bytes. If a payload is CBOR, use the CBOR media type and CBOR bytes. Do not use `application/octet-stream` for everything if the server needs to know which parser to select; use generic binary only when the protocol has an envelope or other metadata identifying the format.

If accepting `application/octet-stream`, require a separate contract such as an allowlisted `X-Payload-Format` header, a validated manifest, or a self-describing container format. Never obtain class/factory names from arbitrary metadata.

## 23. Handling Media Type Parameters

Media types can include parameters:

```http
Content-Type: application/json; charset=utf-8
```

Or an internal protocol might specify:

```http
Content-Type: application/vnd.example.event+cbor; version=2
```

When selecting a parser:

1. Parse the header into a media type using a standard library.
2. Normalize type/subtype according to media type rules.
3. Validate supported parameters.
4. Select the mapper from a fixed allowlist.
5. Check separate schema/version metadata if required.

Do not blindly strip all parameters. `charset` may be irrelevant for binary formats, whereas `version` or `profile` can be part of the contract. API documentation must state which parameters are permitted and their meanings.

## 24. Defining Custom Media Types for Internal Contracts

If using Smile or a custom binary profile, you can publish a vendor media type:

```http
Content-Type: application/vnd.example.device-event+smile; version=1
Accept: application/vnd.example.device-event+smile; version=1
```

This is an example organization-defined media type, not a mandatory Jackson default name. Register/document it internally, specifying:

- Whether bytes use Smile/CBOR/BSON or a specific profile.
- Compatible Jackson module/version.
- Schema version.
- Compression/framing.
- Compatibility and error rules.

Vendor media types are useful when the body represents a specific domain contract rather than a general binary representation. Do not invent a new media type for every Java class unless there is a genuine versioning need.

## 25. End-to-End Testing with Real Bytes

The best test serializes with the producer mapper, keeps the exact bytes, and deserializes with an independent consumer mapper. Do not test only with the same mapper in both directions if production runs two different services/versions.

```java
@Test
void producerAndConsumerAgreeOnCborWireFormat() throws Exception {
    ObjectMapper producer = new ObjectMapper(new CBORFactory());
    ObjectMapper consumer = new ObjectMapper(new CBORFactory());

    DeviceEvent original = new DeviceEvent("sensor-17", 42L, true);
    byte[] wireBytes = producer.writeValueAsBytes(original);

    DeviceEvent restored = consumer.readValue(wireBytes, DeviceEvent.class);

    assertEquals(original, restored);
}
```

Testing mismatches:

```java
@Test
void doesNotTreatCborBytesAsJson() throws Exception {
    ObjectMapper cbor = new ObjectMapper(new CBORFactory());
    ObjectMapper json = new ObjectMapper();

    byte[] bytes = cbor.writeValueAsBytes(
            new DeviceEvent("sensor-17", 42L, true));

    assertThrows(JsonProcessingException.class,
            () -> json.readValue(bytes, DeviceEvent.class));
}
```

This test illustrates that a wrong-format mapper must not be used as a substitute. For certain byte sequences, the wrong parser may throw different errors; what matters is that the application picks the parser from metadata and does not fall back arbitrarily.

## 26. Testing HTTP Content Negotiation

Integration tests should verify:

- Requests with `Content-Type` JSON are read by the JSON converter.
- Requests with `Content-Type` CBOR are read by the CBOR converter.
- Unsupported media type headers return `415`.
- Malformed bodies under a declared format return `400`.
- `Accept` CBOR returns a CBOR response with the proper response header.
- `Accept` containing only unsupported formats returns `406`.
- A client sending a JSON body with `Accept` CBOR has its request read as JSON and receives a CBOR response.
- `Content-Encoding` gzip is decompressed properly before parsing, if the endpoint supports it.

Do not assert only status codes; inspect the response `Content-Type` and parse response bytes with the matching mapper to verify the actual representation.

## 27. Testing Schema/Version and Message Broker Metadata

For Avro or messages with schema IDs, tests should verify:

- Producer writes the right content type.
- Schema ID/version is attached to the message.
- Consumer retrieves the right writer schema.
- Payloads violating the schema are rejected.
- Unsupported schema versions are handled explicitly.
- Schema registry timeouts are distinguished from malformed payloads.
- Messages with missing or conflicting metadata follow the error/quarantine policy.

For CBOR/Smile without a schema registry, still test version envelopes or schema version headers if models evolve.

## 28. Observing and Diagnosing Format Errors

When a consumer fails to read a payload, log helpful metadata:

- Producer/service and topic/endpoint.
- Received media type.
- Content encoding.
- Schema ID/version if applicable.
- Payload byte length.
- Correlation/message ID.
- Parser/mapping exception type and location if available.

Avoid logging full binary bytes or converting them to strings for debugging. If payloads must be retained for investigation, store them in a quarantine area with proper access controls, retention, and encryption.

Metrics to track:

- Message count by media type.
- Parse error rate by producer/format/version.
- Requests rejected due to unsupported media types.
- Average/p95/p99 payload sizes.
- Compression ratio and decompressed size.
- Schema lookup errors and unsupported versions.

Metrics help detect producers sending the wrong format or clients still using outdated schemas.

## 29. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| CBOR bytes cannot be read by JSON mapper | Parser/factory has wrong format | Select mapper matching declared media type |
| Client reports UTF-8 character errors reading binary | Binary bytes were converted to String | Transmit `byte[]`/streams directly |
| Server misparses request even though client serialized correctly | `Content-Type` does not match body | Fix header or producer serializer |
| Response body is CBOR but client tries to parse JSON | Wrong response `Content-Type` or client ignores header | Return/read proper response media type |
| Endpoint declares `consumes` CBOR but still fails converter lookup | CBOR HTTP message converter not registered | Configure converter with CBOR mapper |
| Sent `Accept: application/cbor` but got JSON response | Server does not negotiate or lacks CBOR writer | Register converter and check `produces`/`Accept` |
| Avro bytes cannot be decoded | Missing or wrong writer schema/schema ID | Attach schema metadata and resolve proper schema |
| Gzip payload cannot be read | Compressed bytes passed straight to mapper | Decompress per `Content-Encoding` before parsing |
| Used file extension to pick parser and misread | Filename does not reflect bytes | Use media type/manifest and validate with parser |
| Auto-detection chose wrong format | Ambiguous detection or truncated data | Prefer explicit metadata, restrict detector |
| Producer and consumer use different format versions | Unmanaged schema/version | Define versions and compatibility policies |
| Consumer tries multiple parsers until one succeeds | Fallback masks mismatch | Allowlist by media type and reject mismatches |

## 30. Process for Designing Binary Payload Exchange

When building an API or message contract with binary formats, follow this sequence:

1. Select the format based on interoperability, schema, size, and consumer ecosystem requirements.
2. Select a standard media type or a documented vendor media type.
3. Define schema ID/version, framing, and compression if applicable.
4. Producer serializes with the matching Jackson factory/mapper.
5. Producer attaches `Content-Type` or message metadata matching the bytes.
6. Consumer inspects metadata and picks a mapper from a fixed allowlist.
7. Consumer decodes `Content-Encoding` before parsing if present.
8. Consumer reads bytes via `byte[]`/streams without converting binary to String.
9. Consumer validates schema, types, resource limits, and business rules.
10. Consumer rejects unsupported media types, malformed bytes, or conflicting metadata.
11. Test both producer/consumer directions, mismatches, negotiation, and schema evolution.
12. Monitor error metrics by format/version and never log sensitive raw payloads.

## 31. Takeaways

Binary formats only work properly when producer, transport metadata, and consumer are aligned. Jackson requires the format-specific factory/mapper: JSON, CBOR, Smile, BSON, or Avro cannot be substituted for one another merely by renaming a mapper variable. With HTTP, `Content-Type` describes the request body, `Accept` describes the response the client wants, and the response `Content-Type` must match the actual bytes. With brokers/files, store content type alongside schema ID/version and required framing.

Separate data format from charset and compression; keep binary payloads as bytes/streams; pick mappers from an allowlist registry; never let headers or payloads instantiate arbitrary classes; and reject mismatches instead of trying parsers at random. When media types, schemas/versions, and bytes are declared consistently, both sides can deserialize content accurately and format errors become far easier to detect and diagnose.
