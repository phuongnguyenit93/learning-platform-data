# Evaluating JSON, CBOR, and Protobuf by Encoding Cost and Size

Payload format directly affects the number of bytes transmitted over the network, CPU spent on encoding/decoding, object allocations, and interoperability between client and server. JSON is human-readable and has a broad ecosystem; CBOR represents data in binary form while preserving a flexible data model; Protobuf uses schemas and field numbers to produce compact payloads, suited to strictly managed contracts.

In the `INTEGRATION_REALTIME_RSOCKET` module, client and server can exchange payloads via Request-Response, Fire-and-Forget, Request-Stream, and Request-Channel. Choosing JSON, CBOR, or Protobuf requires evaluating the entire realtime workload: small or large payloads, send frequency, subscriber count, ability to share schemas, browser/native clients, CPU, memory, and contract evolution requirements. No single format is always the fastest or smallest in every scenario.

## 1. Where Data Format Affects RSocket

RSocket carries data and metadata inside payloads. Before sending, the application converts DTOs or business objects into bytes; the receiving side decodes bytes into corresponding types. This process sits at the codec layer, above RSocket framing and transport.

```text
Application DTO
      |
      v
Encoder (JSON / CBOR / Protobuf)
      |
      v
Encoded data bytes + RSocket metadata
      |
      v
RSocket frames
      |
      v
TCP or WebSocket
      |
      v
RSocket frames
      |
      v
Decoder (matching MIME type / schema contract)
      |
      v
Application DTO
```

Data format does not change the interaction model. Request-Stream remains an opening request followed by multiple responses; Request-Channel still exchanges payloads bidirectionally. The codec only determines how payload contents are represented.

RSocket SETUP carries default MIME type information for the connection's data and metadata. With Spring `RSocketRequester`, `dataMimeType(...)` declares the data MIME type; metadata MIME type is configured separately. Client and server must agree on MIME types and register matching codecs. Do not set data MIME type to JSON/CBOR/Protobuf and confuse it with routing MIME type or composite metadata.

## 2. JSON: Readable and Easy to Integrate

JSON is a text format representing objects, arrays, strings, numbers, booleans, and null. A telemetry payload might look like:

```json
{
  "deviceId": "device-42",
  "sequence": 1200,
  "temperature": 23.5,
  "active": true
}
```

### 2.1. Encoding Cost and Size

JSON typically carries several costs:

- Field names are repeated in every message.
- Braces, commas, colons, and quotes consume extra bytes.
- Numbers are represented as text, requiring parsing into numeric types on the receiving side.
- Binary data usually must be Base64-encoded or represented in another text encoding, increasing size.
- The decoder must parse syntax and map field names to object properties.

For small messages with few fields, the overhead may be negligible compared to connection, TLS, and RSocket framing costs. For streams with millions of structurally repetitive messages, sending field names in every message can raise total bytes significantly.

### 2.2. Strengths and Limitations

| Strengths | Limitations |
|---|---|
| Easy for humans to read and debug. | Usually larger than equivalent binary formats. |
| Broad support across browsers, Java, mobile, and external systems. | Text parsing and type conversion can consume CPU. |
| No schema compiler required. | Field/type contracts must be managed by convention or separate schemas. |
| Easy to integrate with REST APIs, logs, and observability tools. | Binary data, large integers, and numeric precision require care. |

JSON is often a good choice when compatibility, debuggability, and development velocity matter more than shaving off every possible byte.

### 2.3. Data Type Considerations

- JavaScript `Number` does not accurately represent all integers larger than `2^53 - 1`. 64-bit IDs or sequences passing through browsers should consider string representation or appropriate Protobuf JSON conventions.
- Monetary values should not arbitrarily use binary floating point; use integer smallest-unit values or decimals with explicit rules.
- Distinguish missing fields, `null`, default values, and empty values.
- Standardize timestamp formats, timezones, enums, and naming conventions.
- Enforce body size, object nesting depth, and array element count limits when decoding untrusted data.

## 3. CBOR: Binary Representation of a Flexible Data Model

CBOR (Concise Binary Object Representation) represents data types such as integers, floating-point numbers, byte strings, text strings, arrays, maps, booleans, and null in binary form. It keeps a general data model similar to JSON without serializing to JSON text.

With the same example data, a CBOR map can contain text keys like `deviceId`, `sequence`, `temperature`, and `active`; numeric values are encoded in binary rather than character strings. CBOR also supports integer keys, though applications must agree on a schema/contract to take advantage of them.

### 3.1. Cost and Size

- Small integers can be encoded very compactly using variable-length encoding.
- Floating-point numbers are represented in binary; length depends on the chosen precision.
- Byte strings carry binary data directly, avoiding Base64.
- Maps using text keys still transmit key names, though their encoding may be more compact than JSON.
- Using integer keys via a schema can shrink size further at the expense of self-description and debuggability.

CBOR often reduces size compared to JSON for payloads containing many numbers, booleans, or binary data. However, outcomes depend on map structure, keys, numeric types, libraries, and configuration. Never assume every CBOR message is smaller or faster to encode than JSON.

### 3.2. Strengths and Limitations

| Strengths | Limitations |
|---|---|
| Binary, often more compact than JSON for structured data. | Harder to read directly when debugging. |
| Native byte strings for binary data. | Text map keys still incur repeated overhead. |
| No mandatory schema compiler. | Contracts and optional-field handling still require conventions. |
| Supports richer types than plain JSON. | Codec support and cross-client compatibility must be verified. |

CBOR fits when you need lower overhead than JSON while keeping a flexible data model, particularly for devices, gateways, or clients with binary payloads.

## 4. Protobuf: Schema-First with a Compact Wire Format

Protocol Buffers (Protobuf) use `.proto` schemas to define messages. Each field has a field number and wire type; field names are not repeated inside every message. Code generated from the schema provides strongly typed structures for client and server.

Example schema:

```protobuf
syntax = "proto3";

package telemetry.v1;

option java_multiple_files = true;
option java_package = "com.example.telemetry.v1";

message TelemetryReading {
  string device_id = 1;
  int64 sequence = 2;
  double temperature = 3;
  bool active = 4;
  bytes raw_sample = 5;
}
```

After generating Java classes, the application constructs messages:

```java
TelemetryReading reading = TelemetryReading.newBuilder()
    .setDeviceId("device-42")
    .setSequence(1200L)
    .setTemperature(23.5)
    .setActive(true)
    .setRawSample(ByteString.copyFrom(sampleBytes))
    .build();

byte[] encoded = reading.toByteArray();
TelemetryReading decoded = TelemetryReading.parseFrom(encoded);
```

### 4.1. Why Protobuf Is Usually Compact

- Fields are identified by numbers instead of string names.
- Tags combine the field number and wire type.
- Integers can use varint encoding, so small values take fewer bytes.
- Strings and bytes use length-delimited encoding.
- Repeated scalars can be packed-encoded.
- Default-valued fields in proto3 are typically omitted from the wire when explicit presence is not enabled.

Protobuf is particularly effective for messages with many repeated fields, integers, enums, and formalized schemas. However, not every field is tiny: `double`/`fixed64` takes 8 bytes, `fixed32` takes 4 bytes, strings/bytes require a length prefix, and nested messages need tags and lengths. For very small messages or complex schemas, overhead still needs measurement.

### 4.2. Strengths and Limitations

| Strengths | Limitations |
|---|---|
| Typically small wire format and efficient decoding. | Requires schema management and code generation. |
| Explicit data types and contracts. | Harder to inspect directly without schemas/tooling. |
| Clear schema compatibility rules when adding/removing fields properly. | Changing or reusing field numbers can break compatibility. |
| Supports bytes, repeated fields, nested messages, oneof, and enums. | Browser clients need matching runtimes/generated code. |

Protobuf suits service-to-service communication or systems with high-frequency repetitive messages, versioned schemas, and teams equipped with code-generation workflows.

## 5. Comparing the Same Payload

Suppose the application sends a telemetry record containing `deviceId`, `sequence`, `temperature`, `active`, and `rawSample`.

| Property | JSON | CBOR | Protobuf |
|---|---|---|---|
| Field names on the wire | Yes, typically repeated | Yes if using text map keys; integer keys are possible | No; uses field numbers |
| Integers | Decimal text | Binary integer | Varint or fixed-width per type/schema |
| Floating point | Decimal text | Binary float | `float`/`double` per wire type |
| Binary data | Usually Base64 | Native byte string | Length-delimited `bytes` |
| Schema compiler | Not required | Not required | Typically `.proto` and code generation |
| Visual debugging | Easy | Requires decoder/tool | Requires schema/tool |
| Evolution | Flexible, relies on contract | Flexible, relies on contract | Field number/presence/unknown field rules |
| Browser compatibility | Very wide | Requires CBOR library | Requires Protobuf runtime/generated code |

Common tendencies:

- JSON is larger due to keys and text syntax, yet compresses very well when keys repeat.
- CBOR reduces text overhead and natively supports binary; gains depend on keys and map layout.
- Protobuf is typically very compact when schemas contain many fields with long/repeated names, small varint integers, repeated scalars, or binary fields. For `double`/`fixed64`, each value still requires 8 bytes; CBOR may use shorter floats if values and encoder permit, so you cannot assume Protobuf is always smallest for every numeric payload.

These are tendencies, not fixed benchmark results. A tiny JSON payload can rival CBOR/Protobuf; well-compressed gzip JSON can approach binary wire sizes. Decisive numbers must come from real payloads and production settings.

## 6. Configuring MIME Type and Codecs in Spring RSocket

`RSocketRequester.Builder` lets you configure `RSocketStrategies` and the data MIME type. The server also needs matching encoders/decoders. The data MIME type must match the byte format used by both sides.

| Format | Common MIME type | Common Spring codecs |
|---|---|---|
| JSON | `application/json` | `Jackson2JsonEncoder` / `Jackson2JsonDecoder` |
| CBOR | `application/cbor` | `Jackson2CborEncoder` / `Jackson2CborDecoder` |
| Protobuf | `application/x-protobuf` | `ProtobufEncoder` / `ProtobufDecoder` |

Supported class/package names and MIME types must be verified against your project's Spring Framework version and codec dependencies. Both sides must share the same MIME contract; changing only the MIME string without registering the corresponding codec will fail encoding/decoding.

### 6.1. JSON

In Spring Boot with Jackson on the classpath, JSON is typically supported by default strategies:

```java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .connectTcp("rsocket-service", 7000)
    .block();
```

Example route call:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class);
```

### 6.2. CBOR

When your Spring version and dependencies support Jackson CBOR codecs, register the encoder/decoder and select `application/cbor`:

```java
RSocketStrategies cborStrategies = RSocketStrategies.builder()
    .encoders(encoders -> encoders.add(new Jackson2CborEncoder()))
    .decoders(decoders -> decoders.add(new Jackson2CborDecoder()))
    .build();

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(cborStrategies)
    .dataMimeType(MimeTypeUtils.parseMimeType("application/cbor"))
    .connectTcp("rsocket-service", 7000)
    .block();
```

The server side needs the corresponding CBOR decoder/encoder in `RSocketStrategies`. Over WebSocket, only the transport URI changes; the codec and MIME contract stay the same.

### 6.3. Protobuf

With Spring Protobuf codecs and classes generated from `.proto`, register the encoder/decoder:

```java
RSocketStrategies protobufStrategies = RSocketStrategies.builder()
    .encoders(encoders -> encoders.add(new ProtobufEncoder()))
    .decoders(decoders -> decoders.add(new ProtobufDecoder()))
    .build();

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(protobufStrategies)
    .dataMimeType(MimeTypeUtils.parseMimeType("application/x-protobuf"))
    .connectTcp("rsocket-service", 7000)
    .block();
```

Example sending a generated message:

```java
Mono<DeviceAck> ack = requester
    .route("devices.telemetry.publish")
    .data(reading)
    .retrieveMono(DeviceAck.class);
```

If using Fire-and-Forget, replace `retrieveMono(...)` with `.send()` per the business contract. The Protobuf encoder/decoder must receive generated message types; arbitrary Java DTOs do not automatically become Protobuf messages.

### 6.4. Metadata MIME Type Is Configured Separately

Spring RSocket routes usually live inside routing metadata/composite metadata. A data MIME type of `application/json`, `application/cbor`, or `application/x-protobuf` does not alter the routing metadata MIME type. When customizing metadata, keep the route/authentication contract intact and only change data codecs when justified.

## 7. Schema Evolution and Client/Server Compatibility

Performance is not the sole criterion. A good format allows clients and servers deployed at different versions to still understand the data.

### 7.1. JSON

- Adding optional fields is usually backward-compatible if decoders ignore unknown fields.
- Removing or renaming fields can cause older clients to lose data or mis-decode.
- Changing data types, such as number to string, requires versioning or migration.
- Policies are needed for missing fields, `null`, defaults, and unknown properties.

### 7.2. CBOR

CBOR does not mandate schemas, yet applications still require contracts around keys, types, and field semantics. Adding keys can remain compatible if decoders ignore unknown keys; renaming keys or altering types can still break older clients. If using integer keys to save bytes, maintain a stable key registry.

### 7.3. Protobuf

- Never change published field numbers.
- Never reuse field numbers of deleted fields; mark deleted numbers/names with `reserved`.
- Adding new fields is generally compatible when designed with appropriate optional/default semantics.
- Watch out for presence: in proto3, default scalars may not distinguish "omitted" from "sent default value" unless using `optional`, `oneof`, or wrapper messages appropriately.
- Never change field types arbitrarily just because two types share a wire type; wire compatibility does not equal semantic compatibility.
- Adding enum values requires handling unknown enums on older clients.

Example reserving a removed field:

```protobuf
message TelemetryReading {
  string device_id = 1;
  int64 sequence = 2;

  reserved 3;
  reserved "legacy_temperature";

  double temperature_celsius = 4;
}
```

Never reuse number `3` for a new field. A schema registry or `.proto` review process can automatically check for breaking changes before publishing.

## 8. Compression Can Change Comparison Outcomes

Serialized size is not necessarily the final byte count on the wire. TLS, RSocket framing, WebSocket framing, and compression can add or remove bytes.

- JSON has repeating keys and syntax, so it usually compresses well with gzip/deflate.
- CBOR and Protobuf are already denser in many structures; extra compression may yield smaller gains depending on the data.
- For tiny messages, compression headers and overhead can exceed saved bytes.
- Compression costs CPU and can add latency; do not enable it by default for every payload.
- Proxy compression, WebSocket per-message compression, and application-layer compression operate at different layers; verify exactly which layer is enabled.

Measure three numbers separately: bytes after codec, bytes after compression, and bytes on the transport. Do not compare compressed JSON against uncompressed Protobuf to declare a winner.

## 9. Designing a Fair Benchmark

Benchmarks must use the same dataset and the same semantic requirements across all three formats. If JSON omits fields while Protobuf sends them all, size comparisons are invalid.

### 9.1. Preparing Representative Payloads

Build a corpus covering multiple categories:

- **Small messages:** a few scalar fields, like status/ack.
- **Typical messages:** average real telemetry or command payloads.
- **Large messages:** nested objects, arrays, or many fields.
- **Binary-heavy:** bytes/images/chunks or binary blobs.
- **Numeric-heavy:** sequences, timestamps, metrics, and repeated values.
- **Sparse/optional:** many absent or default-valued fields.
- **Worst case:** payloads near maximum allowed size and nesting depth.

Each group must have identical values and semantics. For Protobuf, build messages from the schema; for JSON/CBOR, build equivalent objects. Verify round-trip business equivalence before measuring speed.

### 9.2. Isolating Encode/Decode with JMH

JMH fits well for measuring codec cost inside the JVM. Example benchmark harness:

```java
@State(Scope.Thread)
@BenchmarkMode({Mode.Throughput, Mode.AverageTime})
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class SerializationBenchmark {

    private ObjectMapper jsonMapper;
    private ObjectMapper cborMapper;
    private TelemetryDto dto;
    private byte[] jsonBytes;
    private byte[] cborBytes;
    private TelemetryReading protobufMessage;
    private byte[] protobufBytes;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        jsonMapper = new ObjectMapper();
        cborMapper = new ObjectMapper(new CBORFactory());
        dto = sampleDto();
        jsonBytes = jsonMapper.writeValueAsBytes(dto);
        cborBytes = cborMapper.writeValueAsBytes(dto);
        protobufMessage = toProtobuf(dto);
        protobufBytes = protobufMessage.toByteArray();
    }

    @Benchmark
    public byte[] jsonEncode() throws Exception {
        return jsonMapper.writeValueAsBytes(dto);
    }

    @Benchmark
    public TelemetryDto jsonDecode() throws Exception {
        return jsonMapper.readValue(jsonBytes, TelemetryDto.class);
    }

    @Benchmark
    public byte[] cborEncode() throws Exception {
        return cborMapper.writeValueAsBytes(dto);
    }

    @Benchmark
    public TelemetryDto cborDecode() throws Exception {
        return cborMapper.readValue(cborBytes, TelemetryDto.class);
    }

    @Benchmark
    public byte[] protobufEncode() {
        return protobufMessage.toByteArray();
    }

    @Benchmark
    public TelemetryReading protobufDecode() throws Exception {
        return TelemetryReading.parseFrom(protobufBytes);
    }
}
```

`TelemetryDto`, `sampleDto()`, and `toProtobuf(...)` are benchmark fixtures. Declare JMH, Jackson CBOR, and Protobuf dependencies in the benchmark project. This example is a skeleton; verify compilers, generated classes, and codec versions in use.

Do not instantiate `ObjectMapper`, `CBORFactory`, or schema descriptors inside each benchmark invocation. Initialize them in setup to measure encode/decode rather than configuration construction. Use JMH `Blackhole` or return results to avoid dead-code elimination; run the GC profiler to measure allocations.

### 9.3. Metrics to Collect

| Metric | Meaning |
|---|---|
| Encoded bytes/message | Size after serialization. |
| Encode time/op | CPU/time to convert object to bytes. |
| Decode time/op | CPU/time to convert bytes to object. |
| Throughput | Messages processed per second. |
| Allocation bytes/op | Memory allocated per message. |
| GC frequency/pause | Impact of allocations on garbage collection. |
| p50/p95/p99 end-to-end | Real latency over RSocket and transport. |
| CPU and memory under concurrent load | Cost when many streams/subscribers are active. |

Do not report averages alone. Realtime workloads are often sensitive to tail latency and GC pauses; p95/p99 can matter more than peak throughput.

## 10. Integration Benchmarking Over RSocket

JMH only measures codecs inside the JVM, not the full transmission path. After microbenchmarking, run load tests over RSocket TCP and/or WebSocket with the same server, routes, payloads, and concurrency.

Test plan:

1. Run JSON, CBOR, and Protobuf on the same JVM version, CPU, heap, and network.
2. Use the same payload set and meaningful field count.
3. Use the same transport, TLS, compression, and RSocket interaction model.
4. Generate concurrent client/stream counts close to production.
5. Measure wire bytes, CPU, heap/direct memory, GC, and p50/p95/p99 latency.
6. Run Request-Response and Request-Stream/Channel separately due to distinct send/receive patterns.
7. Verify backpressure when producer is faster than consumer.
8. Warm up sufficiently, repeat multiple times, and compare under identical conditions.
9. Record Spring, RSocket, Jackson, CBOR library, Protobuf runtime, JDK versions, and compression settings.

Do not compare an unoptimized reflection-based JSON codec against warmed-up generated Protobuf code and claim the difference comes purely from the format. Tune all three implementations reasonably and keep semantics equivalent.

### 10.1. Example Results Table to Fill After Measurement

| Format | Bytes/message | Encode µs/op | Decode µs/op | Allocation B/op | p99 end-to-end |
|---|---:|---:|---:|---:|---:|
| JSON | Measure | Measure | Measure | Measure | Measure |
| CBOR | Measure | Measure | Measure | Measure | Measure |
| Protobuf | Measure | Measure | Measure | Measure | Measure |

Do not populate synthetic benchmark numbers into documentation. Results must come from your system's actual payloads and deployment environment.

## 11. How Payload Characteristics Guide Format Selection

| Workload characteristic | Option to benchmark first | Reason |
|---|---|---|
| Internal APIs, small payloads, fast debugging needed | JSON | Simple and observable; overhead may be negligible. |
| Diverse browser clients, frequently changing contracts | JSON | Broad parser ecosystem and no code generation required. |
| Payloads with binary data or heavy numerics | CBOR or Protobuf | Native binary avoids Base64 and reduces text parsing. |
| Many services sharing stable schemas, high message rates | Protobuf | Field numbers, generated code, and compact wire format. |
| Gateways/IoT needing flexible yet compact format | CBOR | Binary without requiring a schema compiler. |
| External partners needing direct readability | JSON | Easy cross-platform integration and debugging. |
| Browsers and backend sharing a Protobuf contract | Protobuf if suitable generated JS/runtime exists | Reduces schema drift, though increases browser tooling requirements. |

These are starting points for benchmarking, not rigid rules. If JSON already meets SLOs and network cost is low, migrating to binary may not justify the added schema, debugging, and compatibility overhead.

## 12. Common Serialization Optimization Mistakes

- **Picking Protobuf assuming it is always fastest:** outcomes depend on message shape, runtime, and codecs.
- **Measuring only payload size:** ignores CPU, allocations, GC, TLS, framing, and compression.
- **Comparing non-equivalent data:** missing fields or differing precision invalidate comparisons.
- **Creating mappers per request:** measures initialization cost instead of codec work and creates unnecessary allocations.
- **Ignoring field presence:** JSON `null`, missing fields, and Protobuf defaults can carry different meanings.
- **Changing Protobuf field numbers:** breaks contracts with older clients.
- **Using CBOR integer keys without managed schemas:** saves bytes yet makes contracts opaque and prone to collisions.
- **Compressing every message:** compression CPU and framing can exceed gains on small payloads.
- **Benchmarking only on localhost:** ignores proxies, TLS, WebSocket, and production concurrency.
- **Forgetting MIME types:** client sending CBOR while server decodes JSON fails even though bytes arrive intact.

## 13. Security and Decoding Limits

JSON, CBOR, and Protobuf are data formats, not security mechanisms. Use TLS to protect data in transit and authentication/authorization to enforce access control. Binary does not imply data is encrypted or trusted.

For untrusted payloads:

- Limit message size and repeated element counts.
- Limit nested object depth and map/array entry counts.
- Set decode/validation timeouts where needed.
- Validate ranges, enums, string lengths, and business invariants after decoding.
- Do not deserialize into arbitrary classes or enable uncontrolled polymorphic typing.
- Check unknown fields/unknown enums per compatibility policy.
- Track decode errors and rejected payload rates without logging sensitive raw payloads.

Protobuf schemas enforce types and fields, yet do not replace business validation. Flexible JSON/CBOR also require parser and input bounds.

## 14. Pre-Selection Checklist

- Actual payloads and send rates identified per interaction model.
- Post-codec size and post-compression size measured separately.
- Encode/decode CPU, allocations, GC, and p95/p99 latency measured.
- Client and server agree on data MIME type in RSocket SETUP.
- `RSocketStrategies` configured with matching encoders/decoders on both sides.
- Metadata MIME type and routing metadata kept on their own contract.
- Schema/field evolution has compatibility rules and version testing.
- Browser clients have appropriate parsers/runtimes if using CBOR or Protobuf.
- Payload and parser limits enforced for untrusted input.
- Tested over TCP/WebSocket and realistic infrastructure.
- Switch formats only when measured gains serve performance or operational goals.

## 15. Conclusion

JSON prioritizes readability, integration, and rapid development; CBOR provides a flexible binary representation with native byte strings; Protobuf uses schemas and field numbers for a compact wire format suited to stable contracts and high message rates. Actual size and speed depend on payload structure, codecs, runtime, compression, and transport. In RSocket, configure the right data MIME type and codecs on both client and server, keep metadata MIME types separate, and benchmark fairly using JMH and load tests over real transports. Choose the format that meets SLOs with the lowest compatibility and operational cost, rather than assuming one format always wins.
