# Encoding Data with JSON, CBOR, Protobuf, or Custom Formats

RSocket transmits data as binary payloads. Applications must agree on how to turn Java objects into bytes for sending and how to restore bytes back into objects on the receiving side. The choice of encoding format directly affects payload size, CPU cost, readability during debugging, compatibility across versions, and ease of integration with other systems.

Common choices are JSON, CBOR, Protocol Buffers (Protobuf), and application-defined binary formats. No single format is best for every situation. Choose based on data characteristics, actual workload, compatibility requirements, and the tooling of the ecosystem in use.

## 1. An RSocket Payload Consists of Data and Metadata

An RSocket `Payload` has two independent byte regions:

- **Data** contains business content, such as an order lookup request, sensor state, or processing result.
- **Metadata** contains information describing or controlling how processing should happen, such as route, authentication info, tracing, or contextual data.

Both regions are binary data. RSocket does not inherently know whether a byte array is JSON, CBOR, or Protobuf; both ends of the connection must agree on MIME types and codecs to decode properly.

```text
Sending application
    Java object
         |
         v
       Encoder
         |
         v
    byte[] / ByteBuf
         |
         v
    RSocket Payload
      +--------+----------------+
      |  data  |    metadata    |
      +--------+----------------+
         |
         v
    RSocket transport
         |
         v
    Receiving payload
         |
         v
       Decoder
         |
         v
    Java object
```

The data MIME type and metadata MIME type are declared during RSocket connection setup. For example, a connection can choose `application/json` as its data MIME type. Both sides then use matching codecs to read and write the data portion. Metadata can use a separate MIME type; with composite metadata, each metadata entry also carries its own MIME type.

Within a single connection, do not assume each payload can arbitrarily pick a different data MIME type. If a connection uses `application/cbor`, both sides must interpret data according to the agreed CBOR convention. If an application truly needs multiple data formats on the same connection, it must establish an application-level convention to distinguish them or design separate connections with matching MIME types; never change the codec on only one side.

## 2. JSON: Readable and Easy to Integrate

JSON is a text format based on objects, arrays, strings, numbers, booleans, and null. It is a convenient choice when clients and servers use multiple languages, when payloads need to be inspected with standard tools, or when schemas evolve fairly flexibly.

Example JSON content for an order lookup request:

```json
{
  "orderId": "ORD-2026-0018",
  "includeItems": true,
  "locale": "vi-VN"
}
```

With Jackson, you can encode and decode objects as follows:

```java
ObjectMapper mapper = new ObjectMapper();

byte[] encoded = mapper.writeValueAsBytes(command);
FindOrderCommand decoded = mapper.readValue(encoded, FindOrderCommand.class);
```

In Spring RSocket, `Jackson2JsonEncoder` and `Jackson2JsonDecoder` handle converting between objects and JSON when the codecs are registered in `RSocketStrategies`.

**Advantages:**

- Human-readable and easy to inspect via logs or JSON tooling.
- Broadly supported across Java, JavaScript, Python, Go, and many other platforms.
- New fields can be added while older clients continue working if the decoding policy allows ignoring unknown fields.
- Easy to create fixtures for tests and API examples.

**Limitations:**

- Field names and punctuation make payloads typically larger than binary formats.
- Text parsing can consume CPU and allocate temporary objects.
- JSON has no dedicated byte type; binary data usually must be represented via Base64 or another convention.
- Numbers do not distinguish integer, long, and decimal across all ecosystems; conventions must be agreed upon for currency, timestamps, and high-precision numbers.

JSON suits public APIs, polyglot integrations, systems requiring high observability, or workloads that do not yet require strict byte-level optimization. For currency, use decimal types and explicit scale conventions; do not rely on JSON floating-point numbers to represent exact financial values.

## 3. CBOR: More Compact Binary Representation

CBOR (Concise Binary Object Representation) represents JSON-like data structures in a binary format. CBOR directly supports multiple data types such as byte strings, integers, arrays, maps, and numeric values; consequently, payloads are often more compact than JSON, especially when data has many repeated fields or contains bytes.

With Jackson, you can use `jackson-dataformat-cbor`:

```java
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());

byte[] encoded = cborMapper.writeValueAsBytes(command);
FindOrderCommand decoded =
        cborMapper.readValue(encoded, FindOrderCommand.class);
```

In Spring, `Jackson2CborEncoder` and `Jackson2CborDecoder` can be registered as codecs. The data MIME type must be agreed upon by both sides, typically using `application/cbor`.

**Advantages:**

- Data is represented in binary, typically saving bandwidth compared to JSON.
- Has direct byte string and numeric types, avoiding Base64 conversion for bytes.
- Retains a familiar map/array model, making it easy to map to application objects.
- Useful when you want to reduce message size while keeping flexible data structures.

**Limitations:**

- Not directly human-readable; debugging requires decoding tools or logging in converted form.
- Both sides must still agree on type mapping rules, fields, missing values, and timestamps.
- Smaller size does not automatically mean faster; results depend on the data, codec, and allocation overhead.
- If stable signatures or hashes over bytes are needed, appropriate canonical encoding rules must be specified; two encodings of the same structure do not necessarily produce identical byte sequences.

CBOR is well-suited for devices, bandwidth-constrained networks, data with many byte strings, or systems wanting flexible structures with reduced text overhead.

## 4. Protobuf: Explicit Schema and Efficiency

Protocol Buffers is a schema-based binary format. Development teams define messages in `.proto` files, then use `protoc` to generate classes for the target languages. Each field has a numeric identifier (field number); the wire format stores field numbers and wire types instead of repeating field names in every message.

Example schema for an order event:

```protobuf
syntax = "proto3";

package example.orders;

message OrderEvent {
  string order_id = 1;
  int64 created_at_epoch_ms = 2;
  optional string source = 3;
}
```

After generating Java classes, the application can serialize and parse messages:

```java
OrderEvent event = OrderEvent.newBuilder()
        .setOrderId("ORD-2026-0018")
        .setCreatedAtEpochMs(System.currentTimeMillis())
        .setSource("checkout")
        .build();

byte[] encoded = event.toByteArray();
OrderEvent decoded = OrderEvent.parseFrom(encoded);
```

Spring provides `ProtobufEncoder` and `ProtobufDecoder` for Protobuf messages. Applications need to add the Protobuf runtime library, generate code from schemas, and agree on a MIME type, commonly `application/x-protobuf`.

**Advantages:**

- Payloads are typically small and fast to decode for messages with suitable schemas.
- Schemas define explicit types and structures, helping multiple services share a contract.
- Code generation tools exist for many languages.
- Supports schema evolution when compatibility rules are followed.

**Limitations:**

- Requires managing `.proto` files, code generation workflows, and schema versions.
- Harder to inspect directly during debugging because payloads are binary.
- Adding or changing fields must follow wire compatibility rules; arbitrary changes can cause older clients to misread data.
- Data types in schemas must be designed carefully, especially for currency, time, optional values, and enums.

When modifying Protobuf schemas, follow these principles:

1. Never change published field numbers, even when renaming fields.
2. Never reuse removed field numbers; mark those numbers with `reserved`.
3. Only add new fields with unused numbers and compatible types per Protobuf rules.
4. When removing a field, consider reserving its name as well to prevent accidental reuse in the future.
5. Never change wire types arbitrarily; verify compatibility between old and new schemas with tooling or contract tests.
6. Design enums with a safe default value, usually starting with `UNSPECIFIED` or equivalent.

Example when retiring an old field:

```protobuf
message OrderEvent {
  reserved 4;
  reserved "legacy_status";

  string order_id = 1;
  int64 created_at_epoch_ms = 2;
  optional string source = 3;
}
```

Protobuf suits internal communication across multiple services, systems with centrally managed schemas, large messages, or high-load workloads needing bandwidth and CPU optimization.

## 5. Custom Formats: Use Only with Specific Justification

Some systems require custom formats to meet constraints on size, speed, hardware devices, or specialized data structures. For example, a telemetry application might use a fixed binary record containing device ID, timestamp, sensor type, and measurements.

A custom format must clearly specify its byte layout. An illustrative header example:

```text
+------------+---------+----------+----------------+----------------+
| magic (2B) | version | flags    | length (4B)     | payload bytes  |
+------------+---------+----------+----------------+----------------+
```

This is only a layout example; the application must precisely define field sizes, byte order (*endianness*), number encoding, flag meanings, and length limits. The decoder must validate the header, version, and length before allocating memory or reading content.

If building a custom format, include at minimum:

- **Dedicated MIME type:** e.g., `application/vnd.example.telemetry-v1` so both ends pick the right codec.
- **Version:** rules for identifying the version and compatibility policy.
- **Byte rules:** specify endianness, signed/unsigned, lengths, string encoding, null handling, and field order.
- **Size limits:** reject negative lengths, lengths exceeding bounds, or structures causing excessive allocation.
- **Error handling:** define behavior for truncated bytes, invalid magic, unsupported versions, or invalid fields.
- **Documentation and fixtures:** store canonical byte examples so Java and other language implementations can cross-test.
- **Security testing:** test truncated data, random bytes, boundary values, and cases that could trigger abnormal CPU or memory consumption.

Do not invent a custom format simply because JSON looks verbose. The cost of designing, maintaining, debugging, and coordinating multiple versions usually outweighs the saved bandwidth. Choose a custom format only when benchmarks or device constraints prove standard formats cannot meet requirements.

## 6. Comparison and How to Choose

| Criterion | JSON | CBOR | Protobuf | Custom |
| --- | --- | --- | --- | --- |
| Representation | Text | Binary | Schema-based binary | By design |
| Direct readability | High | Low | Low | Usually low |
| Typical size | Larger | More compact than JSON | Usually very compact | Can be highly optimized |
| Schema | Flexible, often implicit | Flexible, often implicit | Declared via `.proto` | Defined by application |
| Multi-language | Very broad | Broad | Broad | Must be self-implemented |
| Data evolution | By field conventions | By field conventions | By field-number rules | Must be self-designed |
| Operational effort | Low | Medium | Medium | High |

You can start choosing based on these scenarios:

- Choose **JSON** when readability, debugging, and integration matter more than byte-level optimization.
- Choose **CBOR** when you need compact binary data, flexible structures, and codec support on both sides.
- Choose **Protobuf** when you need explicit schemas, automatic code generation, a shared contract across many services, and predictable performance.
- Choose a **custom format** when measured specialized requirements exist and the team can maintain the codec and byte contract long term.

Do not choose solely based on generic benchmarks on the Internet. Measure with actual payloads: field count, string lengths, byte-string ratio, messages per second, average size, and upper percentiles. Measure encode/decode time, allocations, CPU, frame size, and end-to-end latency.

## 7. Configuring Codecs in Spring RSocket

Spring RSocket uses `RSocketStrategies` to assemble encoders and decoders. Registered codecs must match the object types controllers accept/return and the data MIME type used by the connection.

Example registering JSON, CBOR, and Protobuf codecs:

```java
RSocketStrategies strategies = RSocketStrategies.builder()
        .encoders(encoders -> {
            encoders.add(new Jackson2JsonEncoder());
            encoders.add(new Jackson2CborEncoder());
            encoders.add(new ProtobufEncoder());
        })
        .decoders(decoders -> {
            decoders.add(new Jackson2JsonDecoder());
            decoders.add(new Jackson2CborDecoder());
            decoders.add(new ProtobufDecoder());
        })
        .build();
```

CBOR classes require the Jackson CBOR module; Protobuf codecs require the corresponding Protobuf library. Depending on the Spring version, codec constructors and configuration may vary; use the API of the Spring Framework version in your project.

The client selects the data MIME type when building the requester. The example below chooses CBOR for the connection:

```java
RSocketRequester requester = RSocketRequester.builder()
        .dataMimeType(MimeType.valueOf("application/cbor"))
        .rsocketStrategies(strategies)
        .connectTcp("localhost", 7000)
        .block();
```

You can then send and receive objects over a route:

```java
Mono<OrderView> response = requester
        .route("orders.find")
        .data(new FindOrderCommand("ORD-2026-0018"))
        .retrieveMono(OrderView.class);
```

The server side needs compatible codecs configured and a handler declared:

```java
@MessageMapping("orders.find")
Mono<OrderView> find(FindOrderCommand command) {
    return orderService.find(command.orderId());
}
```

This example illustrates how Spring maps objects through codecs. If the client picks `application/cbor` while the server only has a JSON decoder, the request may fail to decode. Similarly, if the server emits a type lacking a matching encoder, the response cannot be encoded properly. Configure both sides as a shared contract and test over a real connection.

In a system with multiple clients, clearly publish the data MIME type, metadata MIME type, schemas or DTOs, and change policy. Do not rely on both sides happening to share the same Java class; the wire contract must be independent of package organization in each application.

## 8. Should Metadata Also Use JSON or Protobuf?

Metadata is a separate byte region in `Payload`, not a continuation of data. You can use an appropriate MIME type to encode application metadata, but RSocket metadata also has standardized formats for protocol features.

When using composite metadata, a payload can carry multiple metadata entries, each with its own MIME type and content. For example, a payload can combine routing metadata with authentication metadata or tracing metadata. These entries follow their respective metadata formats; do not replace them with an arbitrary JSON object if the library or peer expects a standard format.

Distinguish three layers:

1. **Data MIME type:** indicates how to decode the payload's data region, e.g., JSON, CBOR, or Protobuf.
2. **Metadata MIME type:** indicates how to interpret the metadata region. If using composite metadata, each entry has its own MIME type identifier.
3. **Business metadata:** application-defined information such as tenant, correlation ID, or locale; requires conventions for names, types, limits, and trust policies.

Authentication credentials or tenant identifiers in metadata are still data coming from the peer. The server must authenticate and check permissions on the server side; a client sending a `tenantId` value does not prove the client is allowed to access that tenant. Avoid logging tokens, passwords, and sensitive data in payload logs.

## 9. Testing Codecs and Compatibility

A codec must do more than round-trip successfully within the same version. It needs to work with real data, legacy data, and invalid input cases.

For each format, test:

- **Round-trip:** encoding then decoding an object must preserve all business-significant fields.
- **Golden fixtures:** use saved sample byte sequences or JSON payloads to catch unintended codec changes.
- **Version compatibility:** old client with new server, and new client with old server, handling added or removed fields as expected.
- **Boundary values:** empty strings, missing fields, null, negative numbers, very large numbers, timestamps, and binary data.
- **Malformed data:** truncated bytes, invalid JSON syntax, malformed CBOR, invalid Protobuf, and unsupported MIME types.
- **Resource limits:** oversized payloads, deeply nested structures, or excessive element counts must be rejected cleanly.
- **RSocket integration tests:** verify data MIME type, metadata MIME type, route, and codecs over a real TCP or WebSocket connection.

For Protobuf, old/new schema compatibility tests are mandatory for rolling deployments. For JSON and CBOR, test policies for unknown fields, missing fields, and changed data types. For custom formats, maintain byte fixtures per version and test across multiple implementations if multiple languages are involved.

Do not enable arbitrary polymorphic type decoding on untrusted data. Limit payload sizes before parsing, validate data after decoding, and avoid deserialization mechanisms capable of instantiating arbitrary classes. Binary encoding does not by itself make payloads safe; authentication, authorization, and connection protection must still be implemented separately.

## 10. Process for Rolling Out a Format to Production

When introducing a new format in an RSocket system, you can follow this sequence:

1. Identify data types, message sizes, send rates, and clients/servers that need support.
2. Choose the format and agree on the data MIME type; if using application metadata, agree on the metadata MIME type and entry structure.
3. Define the schema or byte format specification, including versioning rules and size limits.
4. Configure encoders/decoders on both client and server; verify dependencies and library versions.
5. Write round-trip, fixture, compatibility, and malformed-data tests.
6. Benchmark with representative load, measuring CPU, allocations, payload size, and latency.
7. Roll out in phases so clients and servers can upgrade without disrupting active connections.

The encoding format is part of the communication contract. When changing it, consider MIME types, codecs, schemas, metadata, and peer deployment lifecycles together. Making these factors explicit allows RSocket to transmit data efficiently while preserving compatibility and safe operation over TCP or WebSocket.
