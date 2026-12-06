# Choosing a Format Based on Interoperability and Storage Needs

Jackson does not only handle JSON. The Jackson ecosystem includes modules for many formats, including binary formats such as CBOR, Smile, Avro, Protobuf, and Ion. BSON also frequently appears in systems using MongoDB. Each format differs in its data model, degree of schema dependence, interoperability, and how data is organized on the wire or in files.

No binary format is universally better than JSON. A binary payload may be smaller or faster in a specific workload, yet harder to debug, require a separate schema, be difficult to integrate with common clients, or incur conversion overhead in other systems. The right format depends on who will read the data, whether the data is transmitted or stored, how the schema evolves, whether querying/indexing is needed, and what operational cost is acceptable.

When choosing a format, start from the contract between producer and consumer. If multiple languages, tools, and humans need to read payloads directly, JSON is usually the simplest choice. If a standardized binary representation is needed, CBOR can be considered. If the system primarily uses Jackson and wants a binary form close to JSON, Smile may fit. If data is schema-governed and needs explicit evolution, Avro or Protobuf is often worth considering. If data belongs to the MongoDB ecosystem, BSON has natural advantages. Only then should you measure size, speed, CPU, and storage cost on real data.

## 1. Data Format and Binary Encoding Are Related Decisions

JSON, XML, and YAML are text formats. CBOR, Smile, Avro, Protobuf, BSON, and binary Ion are formats with binary representations. However, binary does not automatically mean the data is compressed, encrypted, or fully self-describing.

Distinguish the concepts:

| Concept | Role | Examples |
|---|---|---|
| Data format | Defines data structure and types | JSON, CBOR, Avro, Protobuf |
| Serialization | Converts objects into a format's representation | Jackson serializer |
| Compression | Reduces byte count via compression algorithms | gzip, zstd, lz4 |
| Encryption | Protects confidentiality | TLS in transit, AES-GCM at rest |
| Framing | Defines message boundaries in a stream | HTTP body, length prefix, record container |
| Schema | Describes field structure and types | Avro schema, .proto, JSON Schema, XSD |

For example, CBOR is a binary data format; it does not automatically compress the entire payload like gzip. Protobuf is a schema-based wire format; it does not automatically encrypt data over the network. A Smile file still needs framing rules if multiple documents are combined into one stream. These decisions must be designed separately.

## 2. Criteria to Determine Before Choosing a Format

### 2.1. Interoperability

Identify the actual consumers:

- Are there only Java services using Jackson?
- Are there JavaScript, Python, Go, .NET, or mobile clients?
- Are there external systems that must read data without Jackson?
- Do operational tools, users, or analysts need to open payloads directly?
- Is exchange required over a published protocol or standard?

A format with a good library in one language may not have an equivalent experience in others. Interoperability also depends on parties agreeing on schema, type mapping, timestamps, decimals, enums, unknown fields, and framing.

### 2.2. Storage Needs

For long-lived stored data, ask:

- Will it need to be read years later across many application versions?
- Does the schema or schema ID need to be kept alongside the data?
- Is querying individual fields without deserializing entire records required?
- Does the system need to append many records to a single file?
- Are random access, partitioning, or block compression needed?
- Do humans need to inspect data directly during incidents?

A format suitable for RPC between two services is not necessarily suitable for long-term archival storage. Conversely, a format optimized for a data lake is not necessarily suitable for small request/response payloads.

### 2.3. Performance and Size

Measure at least:

- Payload size before compression.
- Size after compression if the system compresses data.
- Serialization and deserialization throughput.
- p50/p95/p99 latency at realistic message sizes.
- CPU, allocation rate, and peak memory.
- Cost of creating/reading schemas and framing.

JSON is often heavier than some binary formats due to field names and text number representations. However, gzip or zstd can compress JSON very well, especially when many records repeat the same property names. Therefore, comparing based solely on uncompressed size can lead to the wrong decision.

### 2.4. Schema Evolution

Producers and consumers may be deployed at different times. Determine:

- Can old consumers read new fields?
- Do new fields have defaults?
- Are field renames or deletions permitted?
- How are new enum values handled?
- Can field numbers or type IDs be reused?
- Are a schema registry and compatibility checks required?

A schema-first format like Avro or Protobuf has explicit evolution rules, but is only safe if teams follow those rules. A schema-less format like JSON or CBOR is more flexible, but applications must define their own unknown/missing/null policies.

## 3. Quick Comparison of Options

| Format | Characteristics | Interoperability | When suitable |
|---|---|---|---|
| JSON | Text, universal, human-readable | Very broad | Public APIs, debugging, multi-tool integration |
| CBOR | Standardized binary data model, close to JSON with additional types/tags | Broader than single-framework formats; verify tag support | IoT, small messages, protocols needing standard binary |
| Smile | Jackson binary format, close to JSON model | Good in systems with Smile libraries; less universal than JSON/CBOR | Java/Jackson service-to-service, internal logs or messages |
| Avro | Schema-based binary encoding | Broad in data ecosystems with Avro | Event pipelines, data platforms, storing records with schema evolution |
| Protobuf | Compact wire format based on field numbers and schema | Broad in systems using Protocol Buffers/gRPC | RPC, service-to-service, mobile, and polyglot systems |
| BSON | Binary document with extended types, tied to MongoDB | Good in the MongoDB ecosystem | Exchanging/storing documents with BSON types |
| Ion | Typed data model with text and binary representations | Good in ecosystems supporting Amazon Ion | Data needing decimals, timestamps, symbols, and type richness |

This table is a guide, not a benchmark. Actual interoperability also depends on language, library versions, and the subset of the format supported by each implementation.

## 4. JSON: The Default Choice When Easy Integration Matters

JSON is the standard choice for REST APIs, webhooks, configuration, and messages with diverse consumers. Payloads can be read in browsers, curl, log viewers, and nearly every programming language.

Example:

`````````json
{
  "eventId": "evt-104",
  "eventType": "OrderCreated",
  "occurredAt": "2026-11-12T09:30:00Z",
  "order": {
    "id": "ord-17",
    "total": 129.50,
    "currency": "USD"
  }
}
`````````

Advantages:

- Easy to read and debug.
- Broad library ecosystem.
- Does not require distributing schema compilers to consumers.
- Easy integration with browsers, API gateways, and operational tools.
- Allows adding new fields if consumers are designed to ignore unknown properties.

Limitations:

- Repeated field names in every object increase size.
- Numbers and timestamps require explicit representation conventions.
- JSON has no dedicated syntax-level date, decimal, bytes, or enum types.
- Does not by itself guarantee schema compatibility or business validation.

Jackson Databind uses JSON via `ObjectMapper`:

`````````java
ObjectMapper mapper = new ObjectMapper();

byte[] jsonBytes = mapper.writeValueAsBytes(event);
Event restored = mapper.readValue(jsonBytes, Event.class);
`````````

If JSON is already fast enough and its size after compression is acceptable, switching to a binary format can add operational complexity without delivering sufficient benefit.

## 5. CBOR: Standardized Binary Format Close to the JSON Model

CBOR (Concise Binary Object Representation) is standardized in RFC 8949. It represents maps, arrays, strings, byte strings, integers, floating-point numbers, booleans, null, and tags using binary structures. CBOR fits when compact payloads are needed while still wanting a flexible data model without requiring an external schema for every message.

Example JSON-equivalent structure:

`````````json
{
  "deviceId": "sensor-7",
  "temperature": 23.75,
  "active": true,
  "sample": "AQID"
}
`````````

In CBOR, byte strings can be represented as binary values rather than being Base64-encoded into JSON strings. CBOR also has tags for extended data types; producer and consumer must agree on how tags are interpreted.

### 5.1. Using CBOR with Jackson

Add the `jackson-dataformat-cbor` module matching the version of Jackson Databind:

`````````xml
<dependency>
  <groupId>com.fasterxml.jackson.dataformat</groupId>
  <artifactId>jackson-dataformat-cbor</artifactId>
  <version>VERSION_FROM_JACKSON_BOM</version>
</dependency>
`````````

Then create a mapper using `CBORFactory`:

`````````java
import com.fasterxml.jackson.dataformat.cbor.CBORFactory;
import com.fasterxml.jackson.databind.ObjectMapper;

CBORFactory factory = new CBORFactory();
ObjectMapper cborMapper = new ObjectMapper(factory);

byte[] payload = cborMapper.writeValueAsBytes(event);
Event restored = cborMapper.readValue(payload, Event.class);
`````````

Databind annotations such as `JsonProperty`, `JsonIgnore`, custom serializers, and other modules can continue participating depending on configuration. The main change is that the factory/parser/generator produces a CBOR representation instead of JSON text.

### 5.2. When to Choose CBOR?

CBOR is worth considering when:

- Payloads require a binary representation, yet consumers span multiple languages.
- IoT devices or clients have constrained bandwidth/memory.
- Byte strings or typed tags need to be represented.
- You do not want to depend on a schema registry for every message.
- Parties can agree on a CBOR profile and type mapping rules.

CBOR does not solve schema evolution on its own. If a producer adds keys, consumers still need rules for handling unknown keys, missing fields, and defaults. Support for CBOR tags can also vary across libraries; test interoperability across real implementations rather than only testing Jackson reading data written by Jackson.

## 6. Smile: Binary JSON in the Jackson Ecosystem

Smile is a binary format designed for the JSON data model and the Jackson ecosystem. It stores object/array structures and scalars as binary tokens; certain repeated field names or strings can be referenced via a shared table within the stream.

Smile works well when producer and consumer control libraries supporting Smile. It can reduce size and parsing cost compared to JSON in some workloads, but is not as widely adopted as JSON and you should not assume every language has equivalent support.

### 6.1. Using Smile with Jackson

Add the `jackson-dataformat-smile` module matching the Jackson version:

`````````xml
<dependency>
  <groupId>com.fasterxml.jackson.dataformat</groupId>
  <artifactId>jackson-dataformat-smile</artifactId>
  <version>VERSION_FROM_JACKSON_BOM</version>
</dependency>
`````````

Create a mapper:

`````````java
import com.fasterxml.jackson.dataformat.smile.SmileFactory;
import com.fasterxml.jackson.databind.ObjectMapper;

SmileFactory factory = new SmileFactory();
ObjectMapper smileMapper = new ObjectMapper(factory);

byte[] payload = smileMapper.writeValueAsBytes(event);
Event restored = smileMapper.readValue(payload, Event.class);
`````````

This usage mirrors a JSON `ObjectMapper`, except output is Smile bytes. Do not convert the byte array to a `String` using UTF-8 to log or transmit as text; payloads can contain bytes invalid for text encoding. If debugging is needed, decode using a Smile-aware tool or produce a separate JSON diagnostic representation.

### 6.2. Interoperability of Smile

Smile is a good choice when services all use Jackson or have compatible Smile libraries. When there are consumers outside that ecosystem, verify:

- Is there a Smile implementation for that language?
- Does the implementation support the exact version/features needed?
- Can it read shared string references and type metadata?
- Are there shared test fixtures confirming byte-level interoperability?
- Are operational tools available to inspect payloads during incidents?

If most consumers do not support Smile, size benefits may not outweigh adapter and debugging costs.

## 7. Avro: Schema-First for Records and Event Pipelines

Avro is a schema-based serialization system. A schema describes records, fields, types, unions, arrays, maps, and defaults. Binary encoding usually does not repeat field names for each record because the schema defines the structure.

Avro has two common storage approaches:

- Raw datum encoding: data is encoded according to an externally known schema.
- Object Container File (OCF): a file with a header containing the schema and metadata, followed by blocks of records; containers can use compression codecs.

These two forms are not interchangeable. A raw Avro datum byte array does not by itself contain the full schema for an arbitrary consumer to decode. OCF carries the schema in the file header, making it more convenient for stored files and batch processing.

### 7.1. Writer and Reader Schemas

Avro supports schema resolution. The producer writes data using the writer schema; the consumer reads using the reader schema. Avro can resolve certain compatible changes, such as a new field having a default in the reader schema or a field no longer used by the reader.

Example schema:

`````````json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.events",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "source", "type": ["null", "string"], "default": null}
  ]
}
`````````

The `source` field is a union of `null` and `string`. A default of `null` matters when the reader schema needs to handle records written under an older schema lacking that field. Union branch order and default rules must follow Avro schema rules.

### 7.2. Jackson Avro

Jackson has the `jackson-dataformat-avro` module and a specialized `AvroMapper`. This module allows using Databind mechanisms for supported Java types alongside an Avro schema. However, Avro is schema-first; writer/reader schemas must be explicitly identified, and raw Avro bytes should not be treated as self-describing.

Illustrative example generating a schema from a Java type and using it for writer/reader:

`````````java
AvroMapper avroMapper = new AvroMapper();
AvroSchema schema = avroMapper.schemaFor(OrderCreated.class);

byte[] datum = avroMapper.writer(schema)
    .writeValueAsBytes(event);

OrderCreated restored = avroMapper.readerFor(OrderCreated.class)
    .with(schema)
    .readValue(datum);
`````````

Detailed APIs depend on the `jackson-dataformat-avro` version; with independently managed schemas, use the corresponding schema provided by the application/registry rather than regenerating arbitrarily from classes.

If an Object Container File is needed, use the corresponding Avro container writer/reader. Do not assume `writeValueAsBytes` automatically creates an OCF header or schema registry metadata. Verify what payload type the producer emits.

### 7.3. When to Choose Avro?

Avro fits when:

- Data consists of records/events in pipelines.
- Producer and consumer need rule-governed schema evolution.
- Many records are stored into files/containers.
- The system has a schema registry or schema distribution mechanism.
- Consumers need to read data with differing writer and reader schemas.

If there is only a small REST API with a few consumers and no need for schema governance, Avro's schema lifecycle overhead may outweigh its benefits.

## 8. Protobuf: Compact Wire Format for Schema-Backed Messages

Protocol Buffers (Protobuf) is a serialization format based on `.proto` schemas. Each field has a stable number; the binary wire format carries field numbers and wire types rather than field names. This keeps messages compact and supports multiple languages through code generation.

Example:

`````````protobuf
syntax = "proto3";

message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 occurred_at_epoch_ms = 3;
  optional string source = 4;
}
`````````

Consumers need a compatible schema/descriptor to interpret fields. Never reuse a previously published field number for a different meaning; when removing a field, reserve its number/name according to Protobuf rules so old and new schemas do not misinterpret data.

### 8.1. Schema Evolution

Protobuf allows adding fields with new numbers that older consumers can usually ignore. However, rules must be followed:

- Do not change field numbers of published fields.
- Do not reuse reserved numbers or names.
- Choose scalar types compatible with wire types and semantics.
- Consider presence when distinguishing default values from unset fields.
- Enum changes must account for new values unknown to old consumers.
- Use `oneof` when fields are mutually exclusive by contract.

Protobuf runtimes may preserve or drop unknown fields differently depending on APIs and conversion steps. Do not assume Jackson mapping or converting through POJOs preserves all unknown fields. If forwarding unknown fields is required, test directly with the chosen Protobuf runtime.

### 8.2. Jackson and Protobuf

Jackson provides the `jackson-dataformat-protobuf` module supporting mapping against Protobuf schemas. This module has its own API and limitations; for systems already using generated Protobuf `Message` types and gRPC, the official Protobuf library is usually the natural path for serializing messages. Only add Jackson Protobuf when integrating with Databind/POJOs or existing pipelines and after confirming supported types/schemas.

Do not confuse Protobuf's JSON mapping with the binary wire format. Protobuf JSON mapping has specific rules for field names, enums, bytes, and special well-known types; it is not simply an arbitrary JSON serializer for POJOs.

### 8.3. When to Choose Protobuf?

Protobuf fits when:

- Service-to-service communication needs an explicit schema and compact payloads.
- Multiple languages are involved and code generation is acceptable.
- Using gRPC or the Protocol Buffers ecosystem.
- Stable field number contracts and controlled evolution are needed.

It is less convenient than JSON when payloads need direct visual inspection or when consumers want to handle fields freely without a schema. Tooling such as `protoc`, descriptors, and schema compatibility checks are part of operations.

## 9. BSON: Document Format for the MongoDB Ecosystem

BSON (Binary JSON) is a binary document representation designed for the MongoDB ecosystem. BSON supports types such as `ObjectId`, `Date`, binary subtypes, `Decimal128`, and other specialized types beyond basic JSON.

Example JSON document:

`````````json
{
  "_id": "65f1...",
  "createdAt": "2026-11-12T09:30:00Z",
  "total": 129.50
}
`````````

In BSON, the corresponding fields can use BSON `ObjectId`, `Date`, and `Decimal128` instead of ordinary JSON strings/numbers. This is a real data type difference, not merely compressed JSON.

BSON fits when data enters or leaves MongoDB and BSON semantics must be preserved. For cross-platform public APIs, JSON is usually easier to integrate. When using Jackson to map BSON, choose a BSON module/implementation compatible with the version and BSON types in use; do not assume every Jackson module supports all BSON special types or MongoDB driver behaviors.

A BSON document has its own structure and length, but storing multiple documents in a file/stream still requires appropriate framing/containers. BSON does not natively provide full schema evolution like Avro or Protobuf.

## 10. Ion: Typed Data Model with Both Text and Binary

Amazon Ion is a data format with a typed value model supporting both text and binary representations. Beyond basic types, Ion has decimals, timestamps, symbols, blobs/clobs, lists, s-expressions, and structs. This is useful when data needs richer semantics than JSON.

Ion can fit in ecosystems using Amazon Ion or when producers/consumers need types like exact decimals, timestamps, and symbols. Jackson has the `jackson-dataformat-ion` module for Databind integration, though implementation version and feature support must be verified.

Ion should not be chosen merely because it is called binary. If consumers lack Ion libraries, inspection tools, or shared contracts, interoperability costs can be high. If data consists only of objects/arrays/strings/numbers/booleans/null, CBOR or JSON may be simpler.

## 11. Comparison by Use Case

### 11.1. Public APIs and Multi-System Integration

Prefer JSON when:

- Clients can be in any language.
- Users need to debug requests/responses.
- API gateways, proxies, and observability tools need to read payloads.
- Size/latency already meet requirements.

CBOR can be an option if the public contract accepts binary, client libraries are sufficiently broad, and small payloads are a strong requirement. Smile should only be used when clients are confirmed to support it.

### 11.2. Internal RPC

If all services have schemas and code generation, Protobuf is often a strong candidate, especially with gRPC. If services already rely on Jackson and want migration with minimal changes, Smile or CBOR may be a more suitable step.

Do not change formats just because a microbenchmark appears faster. Measure end-to-end across network, compression, parser, validation, allocation, and business processing time.

### 11.3. Event Streaming and Data Pipelines

Avro often fits event records and pipelines with a schema registry. Protobuf can also fit when systems already use Protobuf schemas/descriptors. JSON retains advantages when flexible consumers and simple debugging are needed.

When storing events long-term, retain the schema ID or writer schema along with compatibility policies. You cannot rely on current Java classes to interpret data written years ago.

### 11.4. IoT and Resource-Constrained Devices

CBOR is worth considering when a standard binary format and small payloads are needed. Protobuf also fits if schemas/code generation are managed. Measure on actual devices, including parser memory, battery/CPU, frame size, and firmware upgrade capability.

### 11.5. Long-Term Storage and Archival

Avro OCF has advantages when storing many records sharing a schema with block compression. JSON/JSONL are easy to inspect and compress well. CBOR/Smile fit when storage consumers know the format and have reading tools. For column-oriented analytical queries, consider a columnar format like Parquet rather than forcing a Jackson object serialization format to do the job of analytical storage.

### 11.6. Storing Documents in MongoDB

BSON is MongoDB's natural format. If `ObjectId`, `Date`, `Decimal128`, or binary subtypes must be preserved, use BSON-aware drivers/mappings. Do not convert through intermediate JSON if doing so loses types or precision.

## 12. Schema-Less vs. Schema-First: Choosing by Contract Governance

A useful grouping:

| Schema-less or schema-optional | Schema-first |
|---|---|
| JSON | Avro |
| CBOR | Protobuf |
| Smile | |
| BSON at document level | |
| Ion can use external schemas but does not require one for every document | |

Schema-less does not mean no contract is needed. It only means the format does not require an external schema for every decode. Applications still need rules for fields, types, versions, null, and unknown properties.

Schema-first does not mean every change is safe. Avro and Protobuf have specific compatibility rules. Validate schemas before deployment and confirm producer/consumer compatibility in the backward/forward directions required by the system.

## 13. Versioning and Schema Evolution

### 13.1. With JSON, CBOR, and Smile

These formats can represent similar properties. Evolution rules typically reside in the application contract:

- Add optional fields and specify defaults.
- Old consumers ignore new fields if policy permits.
- Do not change the type of an existing in-use field.
- Use a new version or event type when semantics change significantly.
- Distinguish missing, null, and empty if they have different meanings.

With Smile/CBOR, binary encoding does not remove the need for versioning. Consumers must still understand key names, types, and semantics.

### 13.2. With Avro

Maintain writer and reader schemas. Adding fields requires appropriate defaults so old/new readers resolve according to the desired compatibility direction. Removing/renaming fields requires aliases or migration per Avro schema rules. Do not change schema registry subject compatibility without understanding the impact on running consumers.

### 13.3. With Protobuf

Field numbers are part of the wire contract. Do not reuse previously used numbers; reserve numbers/names when deleting fields. Adding new fields is generally safer than changing types or changing semantics of old fields. Test unknown enum values and field presence on the actual runtime.

### 13.4. With BSON and Ion

BSON documents typically need an application-level version field or dedicated contract to manage evolution. Ion has a rich type system, yet producers and consumers still must agree on schema and semantics. A flexible data format does not solve migration automatically.

## 14. Jackson: Using Mappers/Factories per Format

Jackson Core provides parsers/generators; Databind provides `ObjectMapper`. Dataformat modules typically provide factories or specialized mappers to create parsers/generators for the corresponding representation.

Example with multiple mappers:

`````````java
ObjectMapper jsonMapper = new ObjectMapper();
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());
ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());
`````````

Do not use a JSON `ObjectMapper` and expect output to automatically become CBOR or Smile. The format is determined by the factory/parser/generator bound to the mapper.

### 14.1. Using the Same DTO When Semantics Are Compatible

A simple DTO can be serialized with multiple mappers:

`````````java
byte[] json = jsonMapper.writeValueAsBytes(event);
byte[] cbor = cborMapper.writeValueAsBytes(event);
byte[] smile = smileMapper.writeValueAsBytes(event);
`````````

However, using the same DTO does not guarantee identical byte representations or semantics. Modules may support data types, tags, numbers, binary data, or polymorphism differently. Test the contract on each format and each consumer.

### 14.2. Using Compatible Modules and Versions

Dependencies such as `jackson-dataformat-cbor`, `jackson-dataformat-smile`, `jackson-dataformat-avro`, `jackson-dataformat-protobuf`, and `jackson-dataformat-ion` should be managed on the same version line as Jackson Core/Databind, typically via the Jackson BOM.

Example Maven version management with BOM:

`````````xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.fasterxml.jackson</groupId>
      <artifactId>jackson-bom</artifactId>
      <version>VERSION_FROM_JACKSON_BOM</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
`````````

Then declare the module without specifying a separate version:

`````````xml
<dependency>
  <groupId>com.fasterxml.jackson.dataformat</groupId>
  <artifactId>jackson-dataformat-cbor</artifactId>
</dependency>
`````````

Artifact names and availability may depend on the module/version. Verify official repositories and the project's dependency tree before adding. Do not upgrade a single module to a different version from core/databind without confirming compatibility.

### 14.3. Separating Mappers by Format and Boundary

If an application needs multiple formats, configure mappers cleanly:

`````````java
@Configuration
public class SerializationConfiguration {

    @Bean
    ObjectMapper jsonMapper() {
        return JsonMapper.builder()
            .findAndAddModules()
            .build();
    }

    @Bean
    ObjectMapper cborMapper() {
        return new ObjectMapper(new CBORFactory());
    }

    @Bean
    ObjectMapper smileMapper() {
        return new ObjectMapper(new SmileFactory());
    }
}
`````````

This is a conceptual configuration example; production applications must align date/time modules, naming, null policies, polymorphism, and security settings across mappers sharing a contract. Configure mappers before concurrent use and reuse configured instances.

## 15. Binary Payloads Over HTTP

If an endpoint supports multiple formats, use content negotiation:

- Client sends `Content-Type` to declare the request format.
- Client sends `Accept` to declare the desired response format.
- Server only accepts published media types and returns clear errors if a format is unsupported.

Illustrative example:

`````````http
POST /events
Content-Type: application/cbor
Accept: application/json

[binary request body]
`````````

`application/cbor` is the registered media type for CBOR. For Smile, Avro, Protobuf, or BSON, the media type used can depend on conventions and ecosystems; publish a consistent value in the API contract rather than guessing.

Do not send binary payloads as ordinary UTF-8 strings. HTTP bodies are bytes; preserve byte arrays or streams. If binary must be embedded in JSON, Base64 is required:

`````````java
String encoded = Base64.getEncoder().encodeToString(binaryPayload);
`````````

Base64 increases data size by roughly one third before JSON overhead. If the protocol permits, transmitting binary directly avoids this encode/decode step.

## 16. Framing: Where Does One Payload End?

A byte stream may contain multiple consecutive messages. Parsers need to know the boundary of each message.

Common approaches:

- One HTTP request/response body per message.
- Length-prefix: write the length before the payload.
- Format-specific delimiters/framing if supported by the format and contract.
- Container formats with headers/blocks/record boundaries, such as Avro OCF.
- Message brokers providing per-message boundaries.

Do not arbitrarily concatenate multiple CBOR or Smile documents into one stream and assume consumers know where each document ends. Use parser sequence support if available, or explicitly defined framing. For Avro raw datums, schema and boundaries must be supplied separately; OCF is a container with record/block structure.

## 17. Storage: File Format, Record Format, and Querying

When writing files, distinguish:

| Need | What to choose |
|---|---|
| Single object in a file | Serialization format and schema/version metadata |
| Multiple records appended continuously | Framing/container and recovery on partial writes |
| Block compression | Codec, block size, CPU, and ability to read per block |
| Query by field | Index or query-supporting storage engine |
| Long-term archive | Schema retention, compatibility, checksums, and migration |
| Debugging/incident response | Inspection tools or diagnostic text copies |

A CBOR/Smile file containing objects does not automatically become a database queryable by field. If document querying is needed, use an appropriate storage engine. If column-oriented analytical scans are needed, columnar formats like Parquet may fit better than Avro/Protobuf object serialization.

For archives, store necessary metadata alongside data:

- Format and version/profile.
- Schema or schema ID if the format depends on schemas.
- Application/event version.
- Compression codec and framing/container version.
- Timestamp and checksum if integrity is required.

Do not rely on Java class names or current code versions to interpret old binary files. Store schemas/contracts independently of implementation.

## 18. Compression: Benchmark Compressed Data Too

Binary formats can reduce size by avoiding repeated field names and using binary numbers. However, JSON text often compresses very well because property names repeat many times. CBOR/Smile also have repeating structures, while Avro/Protobuf save field names via schemas.

Compare equivalent configurations:

| Measurement | Question |
|---|---|
| Raw bytes | Which format produces a smaller payload before compression? |
| Compressed bytes | Which format is smaller after gzip/zstd? |
| Encode CPU | How much CPU is spent serializing and compressing? |
| Decode CPU | How much CPU is spent decompressing and deserializing? |
| Latency | How does end-to-end p95/p99 change? |
| Memory | What are peak heap and allocation rate? |

If the network already applies compression at HTTP/broker level, do not add another compression layer without measuring. Compressing twice can increase CPU and latency while saving very few bytes.

## 19. Debugging and Observability with Binary Formats

Binary payloads cannot be read directly in a text editor. When moving from JSON to binary, prepare investigation capabilities:

- Tools to decode payloads by format.
- Logging correlation ID, event type, schema ID, and byte length.
- Optionally storing sanitized JSON diagnostic views.
- Binary test fixtures for comparing across versions.
- Procedures to replay old messages with corresponding schemas.

Do not log raw binary as UTF-8. Invalid bytes may be replaced or make logs unreadable. Do not log full payloads if they contain personal data, tokens, or sensitive information.

Binary formats are also not encryption. If confidentiality in transit is required, use TLS; if stored files need protection, use encryption at rest with proper key management.

## 20. Notes on Type Mapping

Formats do not share identical type systems:

| Java type/semantics | JSON | CBOR/Smile | Avro/Protobuf | BSON/Ion |
|---|---|---|---|---|
| String | String | Text string | String/bytes per schema | String/symbol |
| byte[] | Usually base64 string | Binary byte string or format-specific | Bytes | Binary/blob |
| BigDecimal | Usually number or string per policy | May need tag/representation per implementation | Avro decimal logical type; Protobuf usually needs convention/message | BSON Decimal128; Ion decimal |
| Date/time | Usually string/number per convention | Tag or convention | Logical type/convention | BSON Date; Ion timestamp |
| Enum | Usually string name | Name or configured representation | Avro enum; Protobuf enum number/name mapping | Depends on format/mapper |
| Null/optional | `null` or missing field | `null` or missing field | Union/default/presence semantics | Null type or missing field |

Pay special attention to:

- `BigDecimal` can lose precision if routed through floating-point.
- Timestamps need agreed timezone, unit, and precision.
- `byte[]` can become Base64 in JSON but binary in CBOR/BSON/Ion.
- New enums may be unknown to older consumers.
- Missing and explicit `null` are not identical across all formats.
- Polymorphic type metadata needs allowlists and stable contracts.

Do not use a JSON test as proof that every format preserves identical semantics. Test each important type with each mapper.

## 21. Security When Deserializing Binary

Binary does not mean safe. Input can still contain:

- Oversized messages or excessively deep nesting.
- Huge numbers of collection/map entries.
- Strings or byte strings exceeding limits.
- Disallowed type IDs or schemas.
- Misframed or truncated payloads.
- Values causing overflow or excessive allocation.

Set request byte limits at the transport layer, parser/token limits if supported by the module, element count limits in custom deserializers, and enforce domain invariants. For schema-first formats, accept only trusted schema IDs/descriptors; do not fetch arbitrary schemas from client-supplied addresses.

Do not enable broad polymorphic typing for untrusted input just because you switched to binary. Risks related to class selection, custom deserializers, and side effects still apply.

## 22. Designing a Fair Benchmark

Create benchmarks from representative data:

1. Small, frequently sent messages.
2. Large messages with deeply nested objects.
3. Long collections with repeated fields.
4. Long strings or Unicode content.
5. Decimals, timestamps, binary bytes, and enums.
6. Payloads with optional/unknown fields to measure compatibility paths.

Run the same semantics on each format. Do not compare JSON containing Base64 against CBOR byte strings if the application does not need Base64 in the JSON contract; that is a real difference, but it must be explicitly noted. Nor should you compare an Avro raw datum against a JSON object container with metadata and conclude based solely on bytes; compare the exact framing used in production.

A results table should record:

| Format | Raw size | Compressed size | Encode ops/s | Decode ops/s | p95 latency | Allocation/op |
|---|---:|---:|---:|---:|---:|---:|
| JSON | measure | measure | measure | measure | measure | measure |
| CBOR | measure | measure | measure | measure | measure | measure |
| Smile | measure | measure | measure | measure | measure | measure |
| Avro | measure | measure | measure | measure | measure | measure |
| Protobuf | measure | measure | measure | measure | measure | measure |

Do not fill in numbers from generic Internet benchmarks in place of your application's workload. Results depend on models, library versions, JVM, schemas, compression, payload distribution, and hardware.

## 23. Process for Selecting a Format

1. List producers, consumers, languages, and tools that must read the data.
2. Determine whether the data is for APIs, RPC, event streaming, archives, or query/analytics.
3. Decide whether a schema is mandatory and who governs schemas/versions.
4. If broad interoperability and debugging take priority, start with JSON.
5. If a standardized, flexible binary format with broad implementations is needed, evaluate CBOR.
6. If parties primarily use Jackson and need binary JSON-like payloads, evaluate Smile.
7. If schema resolution for events/record files is needed, evaluate Avro.
8. If generated contracts and polyglot RPC are needed, evaluate Protobuf.
9. If preserving BSON types in MongoDB is needed, use BSON-aware integration.
10. If Ion's typed data model is needed, confirm the consumer ecosystem supports Ion.
11. Define media types, framing, schema IDs, compression, and versioning.
12. Measure raw/compressed size, CPU, latency, and memory using representative payloads.
13. Test interoperability across different implementations, not just Jackson writing and Jackson reading.
14. Prepare debugging tools, replay, schema retention, and migration before rollout.

Choosing a format is a decision about data contracts and operational lifecycles. JSON optimizes for ubiquity and observability; CBOR provides a standard binary representation; Smile fits the Jackson ecosystem; Avro and Protobuf put schemas at the center; BSON serves documents in the MongoDB ecosystem; Ion offers a rich type model. Choose based on consumers, schema evolution, and storage needs first, then use real benchmarks to confirm size and performance benefits.
