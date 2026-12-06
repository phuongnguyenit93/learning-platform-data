# Evaluating Data Size, Speed, and Observability

## 1. Why Evaluate Binary Formats?

JSON is a text format that is easy to read, easy to debug, and broadly supported. However, in high-volume data exchange systems, JSON can produce relatively verbose payloads because it carries field names, braces, commas, and text representations of numbers.

Jackson supports binary formats such as Smile and CBOR. They represent data using binary tokens or types, which can reduce transmitted byte counts and reduce parse/formatting cost in certain workloads.

Yet switching to binary does not automatically make a system faster or cheaper. Results depend on:

- Data shape: objects with many fields, large arrays, long strings, or small messages.
- Frequency of repeated field names and string values.
- How mappers configure serializers/deserializers.
- Compression at the HTTP, message broker, or storage layer.
- CPU, allocations, garbage collection, and network speed.
- How operations teams need to view logs, inspect messages, and investigate incidents.

Evaluating a format requires looking at three dimensions together: **size**, **performance**, and **observability**. A format that saves bytes yet is hard to debug or incompatible with existing consumers can increase total operational cost.

## 2. Formats to Compare

In the Jackson ecosystem, two binary formats commonly considered are Smile and CBOR.

| Format | Characteristics | Points to consider |
|---|---|---|
| JSON | Text, readable, ubiquitous | Field names and syntax punctuation lengthen payloads; requires text parsing |
| Smile | Token-oriented binary format designed for JSON-like data and the Jackson ecosystem | Convenient integration with Jackson; tooling outside the ecosystem may be less common |
| CBOR | Standardized binary format representing maps, arrays, scalars, and byte strings | Has an ecosystem outside Jackson; verify compatibility across implementations |

Smile is designed to encode JSON-style data efficiently. It can leverage mechanisms such as binary token representations and document-scoped name/string references to reduce repetition. This is advantageous when many objects share identical field names or repeated text values.

CBOR (Concise Binary Object Representation) is a binary format independent of Jackson. It has representations for integers, floating-point numbers, byte strings, text strings, arrays, maps, booleans, and null; CBOR also has features like tags to represent data with extended semantics. When using Jackson, remember that exact mappings still depend on how Jackson Databind and the CBOR module map Java types.

JSON has major advantages in human readability and ease of integration. Smile can fit Java/Jackson systems needing compact payloads and mapper integration. CBOR fits when an independently standardized binary format with consumers in multiple languages is needed.

Do not choose based solely on the label "binary". Check libraries on every communicating side, real data types, and operational tooling.

## 3. Binary Does Not Mean Always Smaller

Binary formats generally avoid writing numbers and structures as text. For example, integers can be encoded in one or a few bytes instead of character strings. Field names can be encoded more efficiently or reused within a document.

However, binary has its own overhead:

- Headers or format-identification markers.
- Metadata for certain types or structures.
- Cost of representing field names if they are not shortened or reused.
- Some small payloads may not be large enough to offset initial overhead.

For a very small message, JSON can be shorter than a specific binary format. For many objects repeating the same schema, binary can save significantly more. Results must be measured on representative data.

Example JSON:

~~~json
{
  "eventId": "E-100",
  "eventType": "order-created",
  "quantity": 12,
  "active": true
}
~~~

If a payload contains thousands of events sharing the names `eventId`, `eventType`, `quantity`, and `active`, the cost of repeating field names in JSON occurs on every object. Smile or CBOR can encode the structure more efficiently depending on implementation and payload.

If JSON is compressed with gzip or Brotli, repeated field names and punctuation compress very well. Therefore, compare all three:

1. Payload size before compression.
2. Payload size after compression.
3. CPU and latency cost to serialize, compress, transmit, decompress, and deserialize.

Comparing only raw JSON bytes against raw binary bytes may not reflect actual network traffic.

## 4. Speed Depends on the Entire Pipeline

Serialization performance is not just the duration of calling `writeValueAsBytes()`. A request may go through:

~~~text
Java object
    |
    v
Serialize
    |
    v
Compress (optional)
    |
    v
Network / broker / storage
    |
    v
Decompress (optional)
    |
    v
Deserialize
    |
    v
Java object
~~~

Binary can reduce text parsing time or reduce bytes to transmit. Yet end-to-end results also depend on:

- Serialization and deserialization CPU.
- Number of temporary objects allocated.
- Compression/decompression cost.
- Network bandwidth and latency.
- Buffering, byte array copying, and I/O.
- GC when processing large message volumes.
- Backpressure and concurrency level.

If a system is CPU-bound, faster binary parsing can help. If a system is network-bound, reducing payload size can bring larger gains. If data is already heavily compressed and the network is not a bottleneck, size differences may matter less.

The best format is the one that improves the existing bottleneck without creating higher operational costs elsewhere.

## 5. At Which Layers Should Size Be Measured?

State clearly which data layer each measurement represents:

| Metric | Meaning |
|---|---|
| Serialized bytes | Byte count after mapper serialization, before compression |
| Compressed bytes | Byte count after gzip, Brotli, or the codec in use |
| Framed bytes | Byte count after adding message headers, length prefixes, or envelopes |
| Wire bytes | Actual bytes transmitted on the protocol, potentially including framing and protocol overhead |
| Stored bytes | Bytes stored in a broker, file, or object storage after encoding/compression layers |

A system might use CBOR yet wrap the payload in a JSON envelope or Base64. In that case, actual size can differ substantially from the initial CBOR byte count.

Base64 encodes binary into text to traverse a text-only channel. It expands data by roughly one-third before other overhead. If the transport already supports binary byte payloads, avoid Base64 just to keep a text format unless there is a specific compatibility requirement.

When reporting sizes, state explicitly whether headers, envelopes, compression, encryption, and Base64 are included.

## 6. Speed Is Not Just Throughput

A benchmark reporting only messages/second can hide tail latency or resource cost.

Measure:

- **Throughput:** messages or bytes processed per unit of time.
- **Latency:** time to process a single message; inspect p50, p95, p99.
- **CPU/op:** CPU consumed per serialize/deserialize call.
- **Allocation/op:** bytes or objects allocated per operation.
- **GC:** pause frequency and duration.
- **Peak memory:** peak memory when processing batches or large messages.
- **Error rate:** rate of unreadable or misconverted payloads.

A format with higher throughput but worse p99 latency may not fit interactive APIs. A format with smaller payloads but higher allocations can increase GC under high traffic.

Especially for large messages, measure peak memory and streaming capability. A benchmark that only serializes whole objects into `byte[]` may not reflect real streaming pipelines.

## 7. Configuring Jackson for JSON, Smile, and CBOR

Jackson uses different factories to select formats. Databind can still work with the same DTOs:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.smile.SmileFactory;
import com.fasterxml.jackson.dataformat.cbor.CBORFactory;

ObjectMapper jsonMapper = new ObjectMapper();
ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());
~~~

Corresponding Maven dependencies:

~~~xml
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
</dependencies>
~~~

Use the Jackson BOM or your framework's dependency management to align versions across Core, Databind, and dataformat modules.

Example serializing the same object:

~~~java
byte[] json = jsonMapper.writeValueAsBytes(event);
byte[] smile = smileMapper.writeValueAsBytes(event);
byte[] cbor = cborMapper.writeValueAsBytes(event);

System.out.println("JSON bytes: " + json.length);
System.out.println("Smile bytes: " + smile.length);
System.out.println("CBOR bytes: " + cbor.length);
~~~

This measures serialized payload size in memory. It does not yet measure compression, framing, network, or storage.

## 8. Use the Same Data and the Same Contract

A fair comparison must ensure the mappers produce the same data meaning:

~~~java
public class Event {
    private String eventId;
    private String eventType;
    private Instant occurredAt;
    private int quantity;
    private boolean active;
    private List<String> tags;

    // getters/setters
}
~~~

If one mapper has `JavaTimeModule` while another does not, results can differ in readability or timestamp format. If one mapper enables different inclusion settings, payloads can be smaller simply by omitting null fields.

Before comparing, align:

- Same DTOs and same object graphs.
- Same custom serializers/deserializers.
- Same null inclusion and default values.
- Same representation of dates/times, decimals, enums, and binary data.
- Same property naming rules.
- Same validation level and type metadata.

Do not let one mapper emit timestamps as numbers while another emits ISO-8601 strings and then conclude the size difference is solely due to the format.

## 9. Basic Size and Round-Trip Benchmark

Example measuring size and verifying deserialization:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

public class FormatSizeExample {
    static void measure(
            String name,
            ObjectMapper mapper,
            List<Event> events
    ) throws Exception {
        byte[] bytes = mapper.writeValueAsBytes(events);
        List<Event> restored = mapper.readValue(
                bytes,
                mapper.getTypeFactory()
                        .constructCollectionType(List.class, Event.class)
        );

        if (restored.size() != events.size()) {
            throw new IllegalStateException("Round-trip record count mismatch");
        }

        System.out.printf(
                "%s: %d bytes for %d events%n",
                name,
                bytes.length,
                events.size()
        );
    }
}
~~~

The snippet above only checks size and element count. Production benchmarks must verify field values or compare domain objects after round-trips, because two payloads with the same record count can still drop data.

Do not measure time with a single simple loop and treat it as a reliable benchmark. The JVM needs warmup; JIT compilation, class loading, and GC can make initial results far different from steady state.

## 10. Using JMH to Measure Performance

JMH (Java Microbenchmark Harness) is suited for measuring small operations like serialization and deserialization. A benchmark should:

- Create the mapper once in setup, not inside every operation.
- Prepare payloads before the benchmark.
- Separate serialize and deserialize benchmarks.
- Include warmup and multiple measurement iterations.
- Use multiple forks to reduce JVM state bias.
- Avoid dead-code elimination by returning results or using `Blackhole`.
- Measure allocations if needed using JMH profilers.

Example structure:

~~~java
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class SerializationBenchmark {
    private ObjectMapper mapper;
    private Event event;
    private byte[] payload;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        mapper = createMapper();
        event = createRepresentativeEvent();
        payload = mapper.writeValueAsBytes(event);
    }

    @Benchmark
    public byte[] serialize() throws Exception {
        return mapper.writeValueAsBytes(event);
    }

    @Benchmark
    public Event deserialize() throws Exception {
        return mapper.readValue(payload, Event.class);
    }

    @Benchmark
    public void roundTrip(Blackhole blackhole) throws Exception {
        byte[] bytes = mapper.writeValueAsBytes(event);
        Event restored = mapper.readValue(bytes, Event.class);
        blackhole.consume(restored);
    }
}
~~~

This is a benchmark skeleton; `createMapper` and `createRepresentativeEvent` must be provided per format. It is better to have a dedicated benchmark state or class for JSON, Smile, and CBOR, keeping other settings identical.

Measuring allocations as well:

~~~text
java -jar benchmarks.jar SerializationBenchmark -prof gc
~~~

JMH's GC profiler provides relevant allocation and GC metrics. When interpreting results, record JDK version, Jackson version, CPU, heap, GC, flags, and benchmark settings.

## 11. Designing Representative Workloads

A single payload does not represent the entire system. Create multiple groups:

| Workload | Characteristics | What to learn |
|---|---|---|
| Small command | Few fields, small messages | Do headers/overhead make up a large share? |
| Repeated records | Many objects with the same schema | How efficiently are repeated field names encoded? |
| Text-heavy | Long strings, free-form content | How do text encoding and compression affect results? |
| Numeric-heavy | Many integers/decimals | What benefit does binary number encoding bring? |
| Nested objects | Many levels of objects/arrays | How do parser and mapper handle nesting? |
| Large arrays | Thousands or millions of elements | Throughput, memory, and streaming |
| Sparse records | Many nulls/missing fields | How do inclusion and metadata affect size? |
| Binary values | Byte arrays or small image data | How do native byte strings and Base64 differ? |

Payloads should come from sanitized production data or be generated following realistic distributions. If generating data, faithfully model string lengths, null rates, field counts, and value repetition.

Do not use real data containing personal information or secrets in shared benchmarks. Use anonymized fixtures or synthetic data.

## 12. Comparing with Compression

JSON generally compresses well because field names, braces, and repeated strings have patterns. Smile/CBOR already encode binary structures, yet can still be compressed further depending on the payload.

A basic measurement:

~~~java
static byte[] gzip(byte[] input) throws IOException {
    ByteArrayOutputStream output = new ByteArrayOutputStream();
    try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
        gzip.write(input);
    }
    return output.toByteArray();
}
~~~

Measuring:

~~~java
byte[] raw = mapper.writeValueAsBytes(events);
byte[] compressed = gzip(raw);

System.out.printf(
        "raw=%d bytes, gzip=%d bytes%n",
        raw.length,
        compressed.length
);
~~~

Run the same algorithm and compression level for each format. Also measure compression/decompression time and CPU; do not compare compressed size alone.

If the transport already compresses automatically, do not compress a second time without reason. Double compression can burn CPU while reducing size very little.

For small payloads, gzip headers can outweigh the savings. Some systems only compress when payloads exceed a size threshold.

## 13. Measuring End-to-End Instead of Only the Mapper

Microbenchmarks answer which serializer is faster inside a single JVM. They do not directly answer which system serves requests faster.

An end-to-end benchmark should include:

1. Creating or fetching objects from the source.
2. Serializing.
3. Compression if used in production.
4. Framing and network/broker if needed.
5. Decompression.
6. Deserializing.
7. Validation and representative downstream processing.

If the goal is reducing network cost, run over an environment with production-like bandwidth and latency. If the goal is reducing CPU, measure CPU per message at expected concurrency.

Record durations per stage separately to see where binary helps. If serialization gets faster while downstream remains database-bound, changing formats may not increase overall system throughput.

## 14. Observability: What Advantages Does JSON Have?

JSON can be read directly by humans and by most tools:

- Log viewers.
- Terminals.
- HTTP clients.
- Message broker UIs.
- Diff tools.
- `jq` or JSONPath tools.
- Dashboards and tracing systems.

When errors happen, engineers can open a payload, locate fields, and compare two messages without a specialized decoder.

Binary payloads usually render as unreadable bytes or garbled characters. Logging raw bytes can make logs useless, bloated, or break encoding. Base64-encoding entire payloads makes logs larger and still requires decoding to understand.

Observability is a real cost of binary formats. Before choosing, determine who will debug, which tools they use, and whether decoders are readily available.

## 15. Designing Observability for Binary Payloads

You do not need to log entire payloads to operate well. You can log structured metadata:

~~~json
{
  "messageId": "M-100",
  "format": "cbor",
  "schemaVersion": 2,
  "payloadBytes": 1840,
  "compressedBytes": 920,
  "recordCount": 25,
  "serializationMs": 0.42,
  "correlationId": "C-123"
}
~~~

Useful fields:

- Message ID or correlation ID.
- Payload format: `json`, `smile`, or `cbor`.
- Schema version.
- Byte counts before and after compression.
- Record count or message type.
- Serialization/deserialization duration.
- Processing outcome and error code.
- Producer/consumer version.

Avoid logging raw payloads, tokens, passwords, personal information, or sensitive business data. If payloads must be stored for investigation, use storage with proper access controls, encryption, retention, and auditing.

Metrics should be aggregated by format and message type. Do not put unique message IDs into high-cardinality metric labels; keep IDs in logs or traces.

## 16. Decoders and Diagnostic Tools

When using binary, operations teams need a way to turn payloads into readable form. You can build an internal tool:

~~~text
binary payload
      |
      v
Select format from metadata
      |
      v
SmileFactory / CBORFactory
      |
      v
Read into JsonNode
      |
      v
Pretty-print JSON
~~~

Example decoding CBOR:

~~~java
ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());
JsonNode tree = cborMapper.readTree(cborBytes);

ObjectMapper jsonMapper = new ObjectMapper();
String readable = jsonMapper
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(tree);
~~~

For Smile:

~~~java
ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());
JsonNode tree = smileMapper.readTree(smileBytes);

String readable = new ObjectMapper()
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(tree);
~~~

Decoders must know the exact format and version/schema. Do not try parsing a payload with every factory until one happens not to throw an error; data can be misinterpreted. Store format identifiers alongside messages or identify formats via trustworthy content types.

If data uses custom serializers, polymorphic type IDs, or schemas outside the JSON data model, `JsonNode` may not capture full semantics. The decoder should run compatible application versions and modules matching the producer.

## 17. Content Type and Framing When Exchanging Binary

When sending over HTTP, brokers, or files, consumers must know which format the payload uses. Do not guess from the first byte if the protocol does not define an identification scheme.

Content types or envelope metadata can distinguish formats:

- `application/json`
- `application/cbor`
- Smile media type per system convention, commonly `application/x-jackson-smile`

Confirm that media types are agreed upon and documented by all sides. With message brokers, message headers such as `contentType`, `schemaVersion`, and `encoding` can be used.

Binary streams also need framing to determine message boundaries:

- An HTTP request body usually provides message boundaries.
- Brokers usually provide per-message boundaries.
- Files can hold one document or multiple consecutive documents per protocol.
- TCP streams do not guarantee each `read` corresponds to one message.

If multiple payloads are concatenated on a single stream, an explicit length prefix or framing protocol is needed. Do not rely on a single socket read to collect a full message.

## 18. Compatibility and Schema Evolution

Smile and CBOR generally retain the JSON-like data model: objects/maps, arrays, strings, numbers, booleans, and null. They do not automatically solve all schema evolution issues.

If a producer renames a property, changes a type, or removes a field, consumers are still subject to Jackson's compatibility rules:

- Unknown properties may be ignored or cause errors depending on configuration.
- New fields may need defaults when reading old payloads.
- Aliases can help accept old names during migration.
- New enums can cause older consumers to fail.
- Polymorphic type IDs must be recognized by consumers.

Binary does not mean payloads carry a complete self-contained schema. Smile and CBOR can self-describe token structures, yet cannot know on their own that `quantity` must exceed `0` or what enum `PAID` means.

If you need a schema registry, stable numeric field IDs, centrally governed contract compatibility, or polyglot code generation, evaluate schema-based formats like Avro or Protocol Buffers separately. They have different models and trade-offs from Smile/CBOR; do not treat them as merely another Jackson configuration.

## 19. Security and Parser Limits

Binary does not make data more trustworthy. Payloads can still contain:

- Excessively deep nesting.
- Huge arrays or maps.
- Excessively long strings/byte strings.
- Numeric values outside application ranges.
- Disallowed type metadata.
- Content causing excessive CPU or memory consumption.

You should:

- Limit request/message size before parsing.
- Configure `StreamReadConstraints` appropriate to your Jackson version.
- Limit record counts and business depth.
- Enable polymorphic typing only with proper validators/allowlists.
- Validate types, value ranges, and authorization after deserializing.
- Never log sensitive payloads.
- Update Jackson and dataformat modules according to your project's dependency policy.

When storing binary payloads, protect integrity and message provenance using system-appropriate mechanisms, such as TLS, message authentication, or signatures over an explicitly canonicalized representation. Do not sign a byte stream in a way where two serializers could emit different bytes for the same data unless the protocol defines canonical encoding.

## 20. Factors That Skew Benchmarks

Common mistakes:

### Creating ObjectMapper Inside Every Measurement

Mapper initialization and serializer caching costs get mixed into serialization cost. In applications, mappers are typically reused. Create the mapper in setup.

### Measuring Only One Payload

A small object does not represent large batches or string-heavy data. Use multiple workloads.

### Comparing Mappers with Different Configurations

Differences in null inclusion, date formats, custom serializers, and modules can change size or speed.

### Skipping JVM Warmup

JIT compilation and class loading make initial measurements unstable. Use JMH warmup and multiple forks.

### Measuring Only Raw Bytes

Production may use compression, Base64, framing, or encryption. Measure compressed/wire sizes as well.

### Ignoring Allocations and GC

High throughput in short benchmarks can come with heavy allocations and GC pauses in long runs.

### Measuring Serialization While Skipping Deserialization

Both producer and consumer pay costs. A format with fast serialization yet slow deserialization may be unsuitable.

### Using Overly Clean Data

Production has nulls, long strings, Unicode, missing fields, empty arrays, and boundary values. Fixtures must reflect those cases.

### Skipping Round-Trip Verification

A small or fast payload is useless if data changes or drops fields.

## 21. Example Benchmark Results Table

Do not enter fabricated numbers into reports. Measure and record values from the target environment:

| Format | Raw bytes/message | Compressed bytes/message | Serialize µs | Deserialize µs | Allocation bytes/op | p99 end-to-end |
|---|---:|---:|---:|---:|---:|---:|
| JSON | Measure actual | Measure actual | Measure actual | Measure actual | Measure actual | Measure actual |
| Smile | Measure actual | Measure actual | Measure actual | Measure actual | Measure actual | Measure actual |
| CBOR | Measure actual | Measure actual | Measure actual | Measure actual | Measure actual | Measure actual |

Additional columns can include:

- CPU utilization at target concurrency.
- GC pauses and allocation rate.
- Error rate.
- Throughput in messages/second.
- Peak heap on large batches.
- Time to inspect payloads during an operational drill.

Record dataset, run count, JDK, Jackson version, hardware, compression level, and mapper configuration. Without this context, others cannot reproduce or interpret results.

## 22. Rolling Out Binary to Production Step by Step

You do not need to switch the entire system at once. A controlled rollout path:

1. Pick one message stream with a representative workload.
2. Add format support in producer and consumer.
3. Publish explicit content type/schema versions.
4. Keep JSON fallback while consumers or operational tools lack binary support.
5. Run shadow/canary traffic to compare byte size, latency, CPU, and errors.
6. Verify decoders, metadata logging, and incident response procedures.
7. Increase traffic share only after round-trip and contract tests pass.
8. Monitor infrastructure cost and debuggability after rollout.
9. Maintain a rollback path to JSON or the previous version.

If producer and consumer upgrade independently, do not change the default format while old consumers still do not understand the new content type. Use content negotiation or versioned topics/endpoints when a gradual transition is needed.

## 23. When Should You Choose JSON, Smile, or CBOR?

| Condition | Usually sensible choice |
|---|---|
| Public APIs, diverse clients, direct debugging needed | JSON |
| Java services using Jackson, high volume, wanting smaller payloads | Evaluate Smile |
| Need binary format with independent standard, polyglot consumers | Evaluate CBOR |
| Payloads already gzip well and network is not the bottleneck | Keeping JSON may make sense |
| Very small messages | Measure overhead before choosing binary |
| Operations tooling lacks a decoder | JSON is easier to observe; build decoder before switching |
| Need schema registry and stable field IDs | Evaluate Avro/Protobuf separately |
| Data needs direct human editing | JSON or YAML is usually more convenient |

This is initial guidance, not a conclusion replacing benchmarks. Measure on your real workload and infrastructure.

## 24. Pre-Decision Evaluation Checklist

Before switching formats, confirm:

- [ ] Representative workloads chosen covering small messages, large messages, repeated fields, text-heavy, and nested data.
- [ ] Raw size and compressed size compared.
- [ ] Serialize, deserialize, and round-trip measured.
- [ ] Throughput, p50/p95/p99 latency, allocations, and GC measured.
- [ ] Mappers and modules have equivalent versions/configurations.
- [ ] Round-trips preserve business values.
- [ ] Content types and framing documented.
- [ ] Consumers in all languages have compatible libraries.
- [ ] Decoders and binary payload investigation procedures exist.
- [ ] Logs contain only necessary metadata and never leak sensitive data.
- [ ] Schema evolution policy and multi-version test fixtures exist.
- [ ] Size, depth, and element count limits are enforced.
- [ ] Canary, per-format metrics, and rollback plan are in place.

## 25. Conclusion

Smile and CBOR can reduce size or parsing overhead compared to JSON in some workloads, but binary is not automatically smaller or faster once compression, framing, CPU, allocation, and network are accounted for. Measure raw bytes, compressed bytes, throughput, tail latency, CPU, memory, and GC using the same data, equivalent configuration, and warmed-up benchmarks. JSON has a clear advantage in observability; when using binary, you need proper content types, decoders, metadata logging, and diagnostic tools. Smile is convenient in the Jackson ecosystem; CBOR has an independent standard and suits polyglot systems if implementations are compatible. Both still require schema evolution, validation, and parser limits. Switch formats only when end-to-end measurements prove the benefit outweighs integration and operational costs.
