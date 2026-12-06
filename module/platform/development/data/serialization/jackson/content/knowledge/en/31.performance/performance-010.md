# Distinguishing Format Optimization from Data Transfer Optimization

When an application uses Jackson to send data over HTTP, message brokers, or file streams, performance depends on several sequential stages: object creation, serialization, message framing, compression, network transfer, decompression, and deserialization. Two optimization tracks frequently conflated are **data format optimization** and **data transfer optimization**.

Format optimization focuses on representation and codecs: JSON, CBOR, Smile, or a schema-based format can produce payloads of different sizes and carry different encode/decode costs. Transfer optimization focuses on how payloads travel through the system: compression, connection reuse, protocols, batching, streaming, buffering, backpressure, and framing.

These two tracks complement each other but are not interchangeable. Switching JSON to CBOR can shrink byte count yet will not create connection pooling or reduce round trips. Turning on gzip can reduce transmitted bytes yet does not shrink the object model or eliminate serialization cost. Choosing the right solution requires measuring codec cost, payload size, network time, and total end-to-end latency separately.

## 1. Viewing the Entire Data Path

A request/response typically passes through these steps:

```text
Java object
    |
    v
Jackson serializer
    |
    v
JSON / CBOR / Smile bytes
    |
    v
Compression (optional)
    |
    v
HTTP / broker framing and headers
    |
    v
Connection, TLS, network and queues
    |
    v
Receiver reads and decompresses
    |
    v
Jackson parser/deserializer
    |
    v
Java object at consumer
```

Each step can become a different bottleneck:

- Serializer consumes excessive CPU or allocates many temporary objects.
- Large payloads slow down network transfer.
- Compression reduces bytes while consuming CPU.
- New connections per request increase handshakes and latency.
- Too many tiny requests create excessive round trips and header overhead.
- Receiver reads the entire body into a huge byte array, causing memory pressure.
- Consumer processes slowly while producer lacks backpressure, swelling queues.

Measuring only total request time makes it very difficult to know which step needs optimization. Separate the components first and measure them using the same representative dataset.

## 2. What Is Data Format Optimization?

Format optimization means choosing the data representation and how the codec converts between objects and byte streams. With Jackson, common choices include:

| Format | Characteristics | Typical Impacts to Measure |
|---|---|---|
| JSON text | Human-readable, broad tooling support, easy debugging | Text size, parse/serialize CPU, numeric and string costs |
| CBOR | Binary representation per the CBOR data model, supports rich types | Binary size, encode/decode CPU, interoperability |
| Smile | Binary JSON format within the Jackson ecosystem | Size, codec speed, consumer/tool support |
| Avro/Protobuf | Separate schema/IDL and runtime, often with generated types or schema resolution | Schema management, encoding cost, compatibility, and tooling |

Changing formats can affect:

- Payload byte count before compression.
- CPU used to encode and decode.
- Allocation and garbage collection.
- Representation of byte strings, decimals, timestamps, enums, and map keys.
- Debuggability and external client/tool support.
- How schemas are versioned and kept compatible between producers and consumers.

No single format is fastest in all cases. Outcomes depend on data shape, field name lengths, string/number/binary ratios, key repetition, mapper settings, consumer libraries, and hardware.

### 2.1. JSON Is Not Necessarily Slower Than Binary Across Every Workload

JSON can generate larger payloads than CBOR/Smile when data has many repeated field names or text-encoded numbers. However, JSON parsers are heavily optimized, proxies and tools natively understand JSON, and compression can strip much of the payload redundancy.

A gzipped JSON body can be smaller than uncompressed CBOR. In that scenario, comparing "JSON vs. CBOR" without accounting for compression misrepresents the production wire path.

### 2.2. Binary Is Not Automatically Faster

A binary format can shrink byte counts while taking more CPU to encode/decode, or requiring consumers to perform complex type conversions. If a system is CPU-bound on a very fast network, shrinking payload size might not improve latency.

Conversely, if an application ships huge volumes over a slow network or pays per byte transferred, shrinking payloads can pay off even if the codec uses slightly more CPU.

### 2.3. Format Is a Contract, Not Just a Performance Flag

Switching JSON to CBOR/Smile affects both producer and consumer. Both sides must align on content types/format identifiers, schemas, versions, nulls, enums, timestamps, decimals, and framing. You cannot simply swap `ObjectMapper` on one side and expect all clients to keep reading payloads.

## 3. Creating Mappers for Jackson Formats

JSON:

```java
ObjectMapper jsonMapper = new ObjectMapper();
```

CBOR:

```java
CBORFactory cborFactory = new CBORFactory();
ObjectMapper cborMapper = new ObjectMapper(cborFactory);
```

Smile:

```java
SmileFactory smileFactory = new SmileFactory();
ObjectMapper smileMapper = new ObjectMapper(smileFactory);
```

The `jackson-dataformat-cbor` and `jackson-dataformat-smile` modules must align with the compatible release train of `jackson-core` and `jackson-databind`. If the project uses the Jackson BOM, let the BOM manage versions.

Serialize to byte arrays:

```java
byte[] jsonBytes = jsonMapper.writeValueAsBytes(event);
byte[] cborBytes = cborMapper.writeValueAsBytes(event);
byte[] smileBytes = smileMapper.writeValueAsBytes(event);
```

These byte arrays can be used to compare pre-compression payload sizes. When measuring, use identical objects, identical semantics, and compatible library versions.

### 3.1. Do Not Compare Mappers with Different Configurations

If the JSON mapper has `JavaTimeModule`, custom serializers, and a naming strategy while the CBOR mapper lacks them, results will differ in both semantics and cost. Before benchmarking, ensure mappers represent the same data under the same contract.

Factors to hold constant:

- Modules and custom serializers/deserializers.
- Property naming strategies and annotations.
- Null/inclusion policies.
- Enum representations.
- Timestamp formats and timezones.
- Polymorphic type configurations.
- Parser constraints and related features.

If a format does not support a type identically, define an explicit conversion prior to comparison.

## 4. Measure Payload Size Before Optimizing

Measuring payload size is straightforward, yet layers must be distinguished:

- **Serialized size:** byte count after Jackson encoding, before compression.
- **Compressed size:** byte count after gzip/zstd or another compression algorithm.
- **Application body size:** body bytes transmitted by HTTP/broker.
- **Wire bytes:** actual bytes traversing the network, which may include protocol headers, TLS records, framing, and retransmissions.

Example:

```java
byte[] json = jsonMapper.writeValueAsBytes(event);
byte[] cbor = cborMapper.writeValueAsBytes(event);
byte[] smile = smileMapper.writeValueAsBytes(event);

System.out.printf("JSON:  %d bytes%n", json.length);
System.out.printf("CBOR:  %d bytes%n", cbor.length);
System.out.printf("Smile: %d bytes%n", smile.length);
```

This snippet compares serialization sizes only. It measures neither compression, HTTP headers, TLS, nor transfer time.

### 4.1. Calculating Size Reduction Percentage

If the original payload has size $S_0$ and the new payload has size $S_1$, the percentage reduction is:

\[
\text{Reduction}(\%) = \frac{S_0-S_1}{S_0}\times 100
\]

For example, 100 KB JSON and 72 KB CBOR:

\[
\frac{100-72}{100}\times100=28\%
\]

CBOR is 28% smaller in that sample. That does not mean latency drops by 28%, since total time also depends on compression, network, queues, CPU, and how clients read data.

### 4.2. Use Representative Payloads

A benchmark using one small object can mislead decisions. Pick a corpus close to production:

- Small objects sent frequently.
- Large responses with many repeated fields.
- Lists of many records.
- Payloads heavy in strings/Unicode.
- Payloads heavy in numbers and decimals.
- Payloads containing byte arrays or incompressible content.
- Sparse payloads with many null/absent fields.

Record actual size distributions rather than a single average payload. p95/p99 can matter more than average when the system produces large responses.

## 5. Is Compression a Representation or Transport Optimization?

Compression sits between codec and transport. It takes a serialized byte stream and emits a smaller byte stream for transmission. Thus compression can be viewed as optimizing the payload on the wire, though it does not replace choosing the data format.

Example gzipping JSON:

```java
byte[] jsonBytes = jsonMapper.writeValueAsBytes(event);

ByteArrayOutputStream compressed = new ByteArrayOutputStream();
try (GZIPOutputStream gzip = new GZIPOutputStream(compressed)) {
    gzip.write(jsonBytes);
}

byte[] gzipBytes = compressed.toByteArray();
```

Decompressing:

```java
byte[] restoredJson;
try (GZIPInputStream gzip = new GZIPInputStream(
        new ByteArrayInputStream(gzipBytes))) {
    restoredJson = gzip.readAllBytes();
}

Event event = jsonMapper.readValue(restoredJson, Event.class);
```

In production HTTP, frameworks/clients/servers commonly support `Content-Encoding: gzip` automatically. When using HTTP-layer compression, let the HTTP stack manage headers and bodies; do not gzip the body manually and also turn on auto-compression.

### 5.1. Comparing Formats With and Without Compression

Measure at minimum:

| Variant | Pre-Compression Payload | Post-Compression Payload | Encode/Decode + Compression CPU |
|---|---:|---:|---:|
| JSON | Yes | Yes | Yes |
| JSON + gzip | Yes | Yes | Yes |
| CBOR | Yes | Yes | Yes |
| CBOR + gzip | Yes | Yes | Yes |
| Smile | Yes | Yes | Yes |
| Smile + gzip | Yes | Yes | Yes |

A binary format may be smaller than JSON before compression while losing its lead after gzip because JSON carries plenty of easily compressible redundancy. Conversely, for payloads containing already-compressed binary data, extra compression may yield negligible size reduction.

### 5.2. Compression Has CPU and Latency Costs

Compression usually creates a trade-off:

- Fewer bytes, cutting network time and bandwidth cost.
- Extra CPU at the producer to compress.
- Extra CPU at the consumer to decompress.
- Potential extra buffering and latency before the first byte leaves.
- Potentially higher memory if extra intermediate byte arrays are allocated.

Compression helps when time saved by sending fewer bytes exceeds compression/decompression cost. For small payloads, compression can cost more than it saves. You can set a size threshold or apply compression policies per endpoint/message type.

### 5.3. Avoid Compressing Already-Compressed Data Unnecessarily

JPEG, PNG, ZIP, gzip, zstd, and many media formats are already compressed. Re-compressing them yields virtually no size reduction while spending CPU and adding framing. Measure on real data before enabling compression globally.

### 5.4. Choose Compression Algorithms by Workload

Gzip is ubiquitous and widely supported. Zstandard (zstd) can provide favorable speed/ratio trade-offs in certain workloads, though support must be confirmed across all consumers and proxies. Never pick solely from generic benchmarks; measure with your real corpus, compression level, CPU, and network.

## 6. What Is Data Transfer Optimization?

Transport optimization changes how data moves from producer to consumer without necessarily altering the payload's internal representation.

Common directions:

- Connection reuse and connection pooling.
- HTTP/2 or suitable multiplexing protocols.
- Reducing round trips via batching or bulk APIs.
- Streaming instead of buffering entire bodies.
- Bounded buffering to coalesce small writes.
- Async I/O and backpressure so producers do not overrun consumers.
- Explicit framing and message boundaries.
- Transport-layer compression.
- Tuning timeouts, retries, and concurrency.

For example, a service making 1,000 sequential small requests may spend most of its time on round trips. Combining them into a batch request can lift throughput dramatically without switching JSON to CBOR.

Conversely, if a single response is 20 MB and drops to 5 MB after changing representation/compression, batching does not solve the core issue.

## 7. Reusing Connections and Reducing Handshakes

Opening a new connection per request adds overhead:

- TCP connection establishment.
- TLS handshake and certificate processing.
- DNS lookups if caching is ineffective.
- Authentication/session negotiation depending on protocol.
- Socket resources and ephemeral ports.

HTTP clients with connection pools and keep-alive reuse connections. This is a transport optimization; it does not depend on JSON or CBOR.

Principles:

- Use HTTP clients designed for connection reuse.
- Size pools according to concurrency and server capacity.
- Set explicit connect/read/request timeouts.
- Avoid constructing a new HTTP client inside every method call.
- Monitor connection reuse, pending acquisitions, and connection churn.

Do not inflate pool sizes blindly. Too many concurrent connections can overload servers, databases, or proxies and worsen tail latency.

## 8. HTTP/2, Multiplexing, and Round Trips

HTTP/2 allows multiple streams to share a single connection, reducing the cost of opening many connections and supporting multiplexing. It can improve workloads with high concurrent request counts, yet does not itself shrink JSON payloads.

When considering HTTP/2:

- Verify clients, servers, load balancers, and proxies all support it.
- Measure actual concurrency and requests per connection.
- Inspect flow control and stream-level behavior.
- Watch tail latency when one stream carries a large response.
- Do not confuse multiplexing with batching: they address different costs.

HTTP/2 can cut connection overhead without guaranteeing every workload beats HTTP/1.1. A single small request on an already warm connection may show little difference.

## 9. Batching to Reduce Overhead for Many Small Messages

When a producer sends many small records, batching reduces API calls, headers, and round trips.

For example, instead of sending events one by one:

```java
for (Event event : events) {
    httpClient.send(buildRequest(event));
}
```

send a batch:

```java
byte[] payload = jsonMapper.writeValueAsBytes(events);
sendBatch(payload);
```

Batching involves trade-offs:

- Fewer requests and amortized header/connection overhead.
- Throughput can increase.
- Large batches can raise latency for the first record waiting on batch accumulation.
- One bad element complicates retries and idempotency.
- Large batches raise memory usage and parse/validation time.

Cap batches by both record count and total bytes. Flush when reaching the record limit, byte limit, or a maximum wait deadline.

### 9.1. A Batch Does Not Have to Be a Mandatory JSON Array

A batch can be a JSON array, CBOR array, Smile sequence, or dedicated envelope. Choose a representation matching the contract and per-record processing needs. If consumers process records independently, an envelope with record IDs and per-item error results may work better than a bare metadata-free array.

### 9.2. Designing Retries for Batches

If a batch has 100 events and 3 fail, retrying the entire batch risks reprocessing the 97 successful events. Use idempotency keys, per-record results, or subset retries. Transport optimizations must not break delivery semantics.

## 10. Streaming Instead of Buffering Entire Payloads

`writeValueAsBytes()` materializes the entire output into an in-memory byte array. This is convenient for small payloads or when body length is needed upfront, yet can cause significant allocation for large payloads.

Jackson can write directly to an `OutputStream`:

```java
try (OutputStream output = connection.getOutputStream()) {
    jsonMapper.writeValue(output, largeReport);
}
```

With modern HTTP clients, you can use the client's streaming/body-publisher API to supply an `InputStream` or `OutputStream` depending on the framework. The objective is having the serializer stream data to the transport without retaining the whole serialized body in one large `byte[]`.

### 10.1. Streaming Reduces Memory Without Shrinking Bytes

Streaming alters how data is produced and consumed. If payload and format remain unchanged, total byte count stays the same. Primary benefits are:

- Lower peak memory.
- Ability to start transmitting before the whole object finishes serializing, depending on transport.
- Avoiding repeated copies across `String`, byte arrays, and buffers.
- Supporting incremental processing of large data.

Streaming does not necessarily lower encode/decode CPU; it optimizes memory and pipeline behavior.

### 10.2. Reading via Streaming with Jackson

For large JSON arrays, use `MappingIterator`:

```java
try (MappingIterator<Event> iterator = jsonMapper
        .readerFor(Event.class)
        .readValues(inputStream)) {

    while (iterator.hasNextValue()) {
        Event event = iterator.nextValue();
        process(event);
    }
}
```

For sequence output, use `SequenceWriter`:

```java
ObjectWriter writer = jsonMapper.writerFor(Event.class);
try (SequenceWriter sequence = writer.writeValues(outputStream)) {
    for (Event event : events) {
        sequence.write(event);
    }
}
```

`SequenceWriter` writes a sequence of root values per generator/format rules. Confirm the framing your consumer expects; concatenated root values do not automatically form a single JSON array. If consumers require a JSON array, use a collection writer or a generator writing array start/end markers.

### 10.3. Streaming and Backpressure

Streaming only helps when producers respect consumption rates. If producers emit data faster than consumers drain it, buffers/queues can still grow unboundedly.

Backpressure caps upstream pace based on downstream capacity. Depending on stack, use reactive streams, bounded queues, demand signaling, or transport flow control. Do not switch to reactive APIs merely because they sound fast; determine first whether the bottleneck is memory, concurrency, or throughput.

## 11. Buffering and Flush Policies

Writing tiny chunks can trigger excessive system calls or tiny frames. Buffering coalesces small writes:

```java
try (OutputStream buffered = new BufferedOutputStream(outputStream, 32 * 1024)) {
    jsonMapper.writeValue(buffered, event);
}
```

Buffering cuts small write calls, yet large buffers raise memory across concurrent connections/requests. Furthermore, flushing too often negates batching; flushing too late increases latency.

Choose buffer sizes via benchmarks and track:

- Throughput.
- Write/flush counts.
- Peak memory across concurrency.
- Time-to-first-byte.
- End-to-end latency.

If the HTTP framework already manages buffering, do not stack another large buffer without measuring its effect.

## 12. Compression, Streaming, and Jackson Generators

You can combine streaming and compression to avoid intermediate byte arrays:

```java
try (GZIPOutputStream gzip = new GZIPOutputStream(outputStream)) {
    jsonMapper.writeValue(gzip, largeReport);
}
```

Data flow:

```text
Java object
   |
   v
Jackson JsonGenerator
   |
   v
GZIPOutputStream
   |
   v
Network OutputStream
```

For HTTP, if compressing the body manually, set `Content-Encoding: gzip` and ensure the server/client does not compress or decompress a second time. If the HTTP framework provides compression, prefer one unified mechanism at that layer.

### 12.1. Streaming Compression Can Delay the First Byte

Compression streams buffer data and write headers/trailers. Some compressors hold data to match compression blocks. Thus even while streaming, time-to-first-byte may increase. Measure both TTFB and total completion time.

### 12.2. Flushing Compression Streams

Calling `flush()` too often can force compressors to terminate blocks or degrade compression ratios depending on implementation. Never flush after every field or every byte. Flush at meaningful batch/chunk boundaries or let the framework manage it.

## 13. Avoid Unnecessary Conversions Between `String` and `byte[]`

An inefficient pipeline might do:

```java
String json = mapper.writeValueAsString(event);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
```

If transport needs UTF-8 bytes, use:

```java
byte[] bytes = mapper.writeValueAsBytes(event);
```

Or write directly to the output stream:

```java
mapper.writeValue(outputStream, event);
```

Similarly on the read side, if you already have an `InputStream`, avoid reading it all into a `String` and calling `readValue(String, ...)` when text inspection is unnecessary. Use `readValue(InputStream, Type.class)` so the parser reads directly from the stream.

`String`/`byte[]` conversions can allocate large copies, increasing allocation and GC. However, do not refactor APIs solely to save a tiny allocation without measuring the real impact.

## 14. HTTP Compression and Content Negotiation

HTTP negotiates compression via headers:

```http
Accept-Encoding: gzip
```

Servers can respond with:

```http
Content-Encoding: gzip
Content-Type: application/json
```

`Content-Type` describes the representation format after decompression; `Content-Encoding` describes additional encoding applied on the wire. For instance, a gzipped JSON body is still JSON that has been gzipped, not a new JSON format.

If using CBOR:

```http
Content-Type: application/cbor
Content-Encoding: gzip
```

Consumers must decompress first and then decode CBOR. Exact media type names must follow the contract and infrastructure in use.

### 14.1. Do Not Confuse `Content-Type` with `Content-Encoding`

- `Content-Type`: whether the payload is JSON, CBOR, XML, or another format.
- `Content-Encoding`: how the payload is compressed or transformed in transit, e.g., gzip.

If a server sends CBOR while declaring `application/json`, clients invoke the wrong parser. If a body is gzipped without `Content-Encoding`, clients will not know to decompress it.

### 14.2. Compression Thresholds

Compressing tiny bodies can increase overhead. Many servers allow setting a threshold so only bodies larger than a cutoff get compressed. Choose thresholds based on payload sizes, CPU, and real networking.

### 14.3. Beware Secrets and Compression Side-Channels

In certain protocols, compressing secrets alongside attacker-controlled input and observing ciphertext size can expose side-channels. For responses combining secrets and untrusted input, evaluate compression side-channel risks and enforce appropriate policies. Never enable compression blindly across all responses if your threat model includes this risk.

## 15. Message Brokers and Transport Batching

With message brokers, serialization format sits in the message body; broker transport introduces its own costs:

- Batch publishing and batch fetching.
- Batch/message-level compression.
- Message size limits.
- Acknowledgement modes.
- Prefetch/consumer concurrency.
- Retries and dead-letter routing.
- Partition/key distribution.

If a producer emits many tiny messages, batch publishing can boost throughput. Yet large batches raise memory and can lengthen send latency.

If a consumer processes slowly, raising prefetch can swell internal queues and increase wait times. Monitor consumer lag, unacked message counts, and per-message processing time.

Do not pack unrelated events into one giant binary blob if the broker needs per-message routing, retries, auditing, or independent processing. Transport optimizations must preserve delivery semantics and observability.

## 16. Framing: Message Boundaries Must Be Explicit

A `byte[]` from `writeValueAsBytes()` typically represents one payload. Yet if multiple payloads are written sequentially into the same stream, the consumer must know where each payload ends.

Framing options:

- One HTTP body or broker message holds exactly one document.
- Length prefix before each payload.
- Container/sequence format specified by contract.
- Record boundaries provided by transport.

Do not assume binary formats automatically detect boundaries inside a raw TCP byte stream. TCP is a byte stream, not a message protocol. When sending multiple messages over TCP, the application must define framing.

Framing also touches performance: length prefixes allow exact buffer allocation/reading, though length bounds must be checked prior to allocation. If length prefixes are untrusted, an attacker can declare a huge size and cause memory pressure.

## 17. Measure CPU, Network, and Latency Separately

A useful benchmark measures at least:

| Metric | What It Shows |
|---|---|
| Serialize time | CPU/latency to create the payload |
| Deserialize time | CPU/latency to parse and instantiate objects |
| Uncompressed bytes | Size produced by the format |
| Compressed bytes | Actual size after compression |
| Compression/decompression time | CPU cost of compression |
| Time-to-first-byte | When the first byte is sent/received |
| Network transfer time | Time moving the body across transport |
| End-to-end latency | Total time from producer to consumer |
| Throughput | Messages/records/bytes per second |
| Allocation/GC | Memory pressure from encoding, buffering, and decoding |
| p50/p95/p99 | Latency distribution, especially tail latency |

Do not look only at averages. A change might improve p50 while degrading p99 due to large batches, GC, or queueing.

### 17.1. Use Identical Payloads and Semantics

Format comparisons must use the same dataset, object semantics, and runtime conditions. If JSON output carries fields that CBOR output drops, a smaller size is not a valid optimization.

### 17.2. Separate Codec Benchmarks from Transport Benchmarks

In-process codec benchmarks measure serialization/deserialization and allocation without network noise.

Integration/load tests measuring transport must exercise real connections, compression, proxies, brokers, and production-like consumers. Never use microbenchmark numbers to directly predict network latency.

## 18. Benchmarking Jackson with JMH

JMH is well suited for benchmarking in-JVM codec operations. Example benchmark skeleton:

```java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class SerializationBenchmark {
    private final ObjectMapper jsonMapper = new ObjectMapper();
    private final ObjectMapper cborMapper = new ObjectMapper(new CBORFactory());
    private final ObjectMapper smileMapper = new ObjectMapper(new SmileFactory());

    private Event event;
    private byte[] jsonBytes;
    private byte[] cborBytes;
    private byte[] smileBytes;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        event = TestData.largeRepresentativeEvent();
        jsonBytes = jsonMapper.writeValueAsBytes(event);
        cborBytes = cborMapper.writeValueAsBytes(event);
        smileBytes = smileMapper.writeValueAsBytes(event);
    }

    @Benchmark
    public byte[] serializeJson() throws Exception {
        return jsonMapper.writeValueAsBytes(event);
    }

    @Benchmark
    public Event deserializeJson() throws Exception {
        return jsonMapper.readValue(jsonBytes, Event.class);
    }

    @Benchmark
    public byte[] serializeCbor() throws Exception {
        return cborMapper.writeValueAsBytes(event);
    }

    @Benchmark
    public Event deserializeCbor() throws Exception {
        return cborMapper.readValue(cborBytes, Event.class);
    }

    @Benchmark
    public byte[] serializeSmile() throws Exception {
        return smileMapper.writeValueAsBytes(event);
    }

    @Benchmark
    public Event deserializeSmile() throws Exception {
        return smileMapper.readValue(smileBytes, Event.class);
    }
}
```

This skeleton needs JMH dependencies, a benchmark runner, and realistic test data. JMH requires proper warmup, measurement iterations, forks, and JVM flags. Avoid writing simple `System.nanoTime()` loops and treating them as reliable benchmarks.

### 18.1. Avoid Bad Benchmarks

- Do not create a new `ObjectMapper` on every invocation if production reuses mappers.
- Do not benchmark a single payload if production handles diverse message types.
- Do not discard return values; JMH must consume results to avoid dead-code elimination.
- Do not benchmark while the machine is under uncontrolled load.
- Do not compare a warmed format against an unwarmed format.
- Do not return a cached byte array to measure serialization.
- Do not ignore allocation/GC and look only at average time.

### 18.2. Measure Compression in Separate Benchmarks

Compression benchmarks should record both output size and compression/decompression duration. Dedicated JMH methods can cover gzip, zstd, or selected algorithms. Hold input bytes constant to separate compression cost from Jackson codec cost.

## 19. End-to-End Load Testing

After microbenchmarking, run load tests over realistic paths:

1. Producers use the same clients/connection pools as production.
2. Payloads flow through real gateways/servers or brokers in a test environment.
3. Enable matching compression/protocols.
4. Consumers run real decoders and process payloads.
5. Collect latency, throughput, error rate, CPU, memory, network bytes, and queue lag.

Scenarios to include:

- Warm connections and cold connections.
- Single requests and high concurrency.
- Small, medium, and large payloads.
- Compression enabled/disabled.
- Small/large batch sizes.
- Slow consumers to observe backpressure.
- Network latency/bandwidth constrained close to production.

Measure at least p50, p95, p99, and sustained throughput. Short tests may miss GC pressure or queue buildup over longer runs.

## 20. Choose Optimizations Matching the Real Bottleneck

| Symptom | What to Inspect First | Potentially Suitable Optimization |
|---|---|---|
| High producer CPU during serialization | Profile serializers, allocations, custom serializers | Optimize object mapping, cut unnecessary conversions, benchmark other formats |
| High consumer CPU during parsing | Profile parsers/deserializers and object creation | Optimize DTOs, custom deserializers, test other codecs |
| Large payloads with spare CPU headroom | Measure bytes before/after compression | Compression or binary format |
| Network bandwidth is the bottleneck | Wire bytes, link throughput, retransmissions | Compression, smaller format, batching, or pruning fields |
| Many small requests and high latency | Round trips, connection churn, header overhead | Connection pooling, HTTP/2, batching |
| High peak memory | `byte[]`/`String` copies, body buffering, queues | Streaming, bounded buffers, backpressure |
| Rising consumer lag | Processing rate, prefetch, queue depth | Controlled batching/concurrency, scale consumers |
| p99 spikes with large batches | Queue waits, batch flush times, GC | Smaller batches, deadline-based flushing, bounded queues |

Do not apply every optimization at once. Change one factor at a time to identify what helps and what causes regressions.

## 21. Example Choosing Among JSON, CBOR, and JSON + Gzip

Suppose benchmarks on a representative corpus show:

| Option | Serialized Bytes | Post-Compression Bytes | Serialize + Compress CPU |
|---|---:|---:|---:|
| JSON | 500 KB | 90 KB | 2.0 ms |
| JSON + gzip | 500 KB | 90 KB | 3.1 ms |
| CBOR | 360 KB | 105 KB | 2.4 ms |
| CBOR + gzip | 360 KB | 95 KB | 3.6 ms |

These figures are purely illustrative. In this hypothetical case:

- CBOR is smaller than JSON before compression.
- Gzipped JSON is smaller than gzipped CBOR.
- CBOR uses more CPU without cutting wire bytes after compression.

If network is the bottleneck and consumers already support gzipped JSON, switching to CBOR may offer no benefit. If encode CPU is the bottleneck or CBOR native types are required, the decision may differ. Conclusions must rest on end-to-end load tests and semantic contracts.

## 22. Optimizations Usually Worth Avoiding Before Measuring

**Switching JSON to binary solely because binary is "faster."** Measure payloads, CPU, and consumer support first.

**Enabling compression on every body.** Small or already-compressed bodies may lose out.

**Creating a new mapper per request.** Mappers carry setup and metadata caching costs; reuse configured mappers.

**Converting objects to `String` before UTF-8 encoding.** Use `writeValueAsBytes()` or stream directly when suitable.

**Buffering huge payloads just to call a convenience API.** Consider streaming and memory bounds.

**Accumulating unbounded batches.** Huge batches inflate latency, memory, and retry costs.

**Raising concurrency without monitoring queues.** Extra requests can overload consumers/servers and worsen p99.

**Optimizing format while neglecting framing.** Unframed concatenated binary payloads still cause consumer read failures.

**Comparing benchmarks with mismatched semantics.** Smaller payloads achieved by dropping fields or precision are not valid optimizations.

## 23. Controlled Optimization Workflow

1. Map the real path from producer object to consumer object.
2. Measure serialization, deserialization, payload bytes, compressed bytes, CPU, network, queues, and end-to-end latency.
3. Pinpoint the primary bottleneck: codec, payload size, connections, round trips, buffering, or consumer throughput.
4. If codec/payload is the bottleneck, benchmark JSON, CBOR, Smile, or schema-based formats with identical semantics.
5. If wire bytes are the bottleneck, measure compression algorithms and thresholds on real payloads.
6. If connections/round trips are the bottleneck, examine connection pooling, keep-alive, HTTP/2, and batching.
7. If memory is the bottleneck, strip unnecessary `String`/`byte[]` copies and adopt streaming and bounded buffers.
8. If consumers are slow, design backpressure, bounded queues, and appropriate concurrency.
9. Keep framing, content types, schema versions, and error handling explicit.
10. Run integration/load tests capturing p50/p95/p99, throughput, CPU, memory, and network.
11. Change one factor at a time, compare against baseline, and verify semantics remain intact.
12. Document results, benchmark conditions, and trade-offs so future optimizations can reproduce them.

## Conclusion

Format optimization focuses on how Jackson represents objects as bytes and back: JSON, CBOR, Smile, or schema-based formats can differ in size, CPU, allocation, and interoperability. Data transfer optimization focuses on the byte path: compression, connection reuse, HTTP/2, batching, streaming, buffering, framing, and backpressure. Compression bridges both layers because it shrinks transmitted payloads at a CPU cost. No single option is universally fastest; measure codecs separately, then run end-to-end load tests with identical semantics and representative payloads. Pick optimizations matching actual bottlenecks, keep contracts explicit, and track throughput alongside tail latency, memory, and operational cost.

## References

- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — `ObjectMapper`, `ObjectWriter`, streaming, and data binding APIs.
- [Jackson Dataformats Binary](https://github.com/FasterXML/jackson-dataformats-binary) — CBOR and Smile modules.
- [JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh) — JVM benchmarking framework with warmup, forks, and measurement iterations.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — HTTP representation and content negotiation semantics.
- [HTTP/2 — RFC 9113](https://www.rfc-editor.org/rfc/rfc9113) — multiplexed streams, framing, and flow control.
