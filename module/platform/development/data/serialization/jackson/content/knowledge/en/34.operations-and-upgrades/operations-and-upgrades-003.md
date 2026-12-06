# Monitoring Input Size, Latency, and Memory Usage

Jackson frequently sits on the processing path for requests, messages, events, or data files. A small change in payload, DTO, custom serializer, or mapper configuration can increase read/write time, allocate far more objects, or spike heap usage under concurrent requests. Therefore, operating Jackson requires monitoring three signal groups directly tied to serialization: data size, latency, and memory usage.

These three groups are interrelated but do not replace one another. Large payloads generally consume more CPU and memory, yet a small payload can still cause slowdowns if it contains deep nesting, many tokens, expensive custom deserializers, or external resource calls. Heap growth can stem from high concurrency, retaining objects after deserialization, buffering full outputs, or building a large `JsonNode` tree. A single timer cannot identify the root cause.

The goal of observability is to measure cost at the exact read/write boundary, separate Jackson cost from network and business logic time, detect trends before system overload, and provide enough diagnostic data without logging sensitive payload contents.

## 1. The Three Core Operational Signals

When monitoring a Jackson pipeline, start with three questions:

| Signal | Question | Example Metric |
|---|---|---|
| Input/output size | How many bytes does each read or write process? | **serialization.payload.bytes** |
| Latency | How long does Jackson take to parse, bind, or write data? | **serialization.duration** |
| Memory | How much heap is the JVM using, how many objects are allocated, and how is GC behaving? | **jvm.memory.used**, allocation rate, GC pause |

Separate the read and write directions:

- Deserialize: wire bytes or text parsed and bound into Java objects.
- Serialize: Java objects converted into wire bytes or text.

The two directions have different cost profiles. Deserialization can spend time creating object graphs and converting types. Serialization can spend CPU on getters, custom serializers, date/time formatting, string escaping, and writing output.

Beyond the three primary signals, observe success/failure counts, in-flight request counts, queue depths, and the rate of payloads rejected by size limits.

## 2. Placing Measurement Boundaries in the Right Spot

An HTTP request can include multiple stages:

~~~text
Client
  |
  v
Receive bytes from network
  |
  v
Decompress / decode transport
  |
  v
Read JSON/XML/binary with Jackson
  |
  v
Validate and run business logic
  |
  v
Serialize response with Jackson
  |
  v
Compress / write bytes to network
  |
  v
Client
~~~

If you only measure time from request arrival to response dispatch, that metric is end-to-end latency. It does not show how much time Jackson spent.

Measure separately:

1. Time to receive the body or read a message from the broker.
2. Decompression time if applicable.
3. Jackson deserialization time.
4. Validation and business processing time.
5. Jackson serialization time.
6. Compression and output write time.

Measure at the actual boundary where the application invokes `ObjectMapper`, `ObjectReader`, `ObjectWriter`, `XmlMapper`, or parser/generator. Do not wrap an entire controller in a timer and label it Jackson time.

## 3. Distinguishing Parse Time from Bind Time

A single call:

~~~java
Order order = mapper.readValue(inputStream, Order.class);
~~~

usually performs both parsing and databinding in one operation. The parser reads tokens, while databind instantiates objects, invokes constructors/setters, converts scalars, and populates collections.

For deeper analysis, `JsonParser` can measure parts individually:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    while (parser.nextToken() != null) {
        // Read or process tokens according to application structure.
    }
}
~~~

However, a hand-written streaming parser can change semantics compared to databinding, so do not alter production code just to split parse/bind timers. Typically, measure total deserialization time in production, then use a profiler or dedicated benchmark to dissect parser vs. binding cost.

## 4. Measuring Size in Bytes, Not Just Character Count

Payload size on the wire and in memory can differ:

- UTF-8 uses variable byte counts per character.
- Java `String` stores data in the JVM's internal representation, which does not always equal UTF-8 byte count.
- JSON may be compressed with gzip or brotli in transit.
- An `InputStream` may already carry decompressed data.
- Binary formats like Smile/CBOR have no equivalent character length.

Clearly label which size type a metric measures:

| Metric | Meaning |
|---|---|
| Compressed bytes | Bytes received from the network before decompression |
| Decompressed bytes | Bytes after decompression, fed into the parser |
| Text characters | Character count if the application specifically needs text length |
| Serialized bytes | Bytes written by Jackson before or after compression depending on measurement point |

Do not use a generic name like `payload size` without specifying whether it is compressed bytes or bytes seen by the parser.

## 5. Measuring Byte Array Size

If the application already holds the body as a byte array:

~~~java
byte[] payload = requestBody;
int payloadBytes = payload.length;

Order order = mapper.readValue(payload, Order.class);
~~~

Record the size before deserializing. No extra copy is needed just to measure.

If a payload could exceed Java array `int` limits, holding the entire payload in a `byte[]` is already unsuitable. For large data, use `InputStream` and enforce size limits at the transport/parser layer.

## 6. Measuring String Size

`String.length()` returns UTF-16 code units, not UTF-8 bytes. For example:

~~~java
String json = "{\"name\":\"Nguyễn\"}";

int utf16Units = json.length();
int utf8Bytes = json.getBytes(StandardCharsets.UTF_8).length;
~~~

If the metric needs to reflect UTF-8 wire size, measure bytes at the encoding layer or from the actual byte body. Do not call `getBytes()` on every request just to measure if creating new byte arrays increases allocation and CPU.

If the application only has a `String` without the original bytes, estimate UTF-8 via an encoder or count during serialization into a counting stream. Document clearly that the metric is recalculated UTF-8 size, not received network bytes.

## 7. Measuring `InputStream` Size

`InputStream` has no general total length. Do not call `available()` to infer total payload size; per the stream contract, `available()` only reports bytes readable immediately without blocking.

You can count bytes as the parser reads through a counting stream:

~~~java
final class CountingInputStream extends FilterInputStream {
    private long count;

    CountingInputStream(InputStream input) {
        super(input);
    }

    @Override
    public int read() throws IOException {
        int value = super.read();
        if (value != -1) {
            count++;
        }
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length)
            throws IOException {
        int read = super.read(buffer, offset, length);
        if (read > 0) {
            count += read;
        }
        return read;
    }

    long getCount() {
        return count;
    }
}
~~~

Usage:

~~~java
CountingInputStream counted = new CountingInputStream(input);
try {
    Order order = mapper.readValue(counted, Order.class);
    recordPayloadSize(counted.getCount());
    return order;
}
finally {
    // Handle stream closing per caller ownership.
}
~~~

This example illustrates counting bytes consumed by the parser. Verify whether Jackson reads ahead past the document boundary and who owns closing the stream. If the stream may contain multiple sequential messages, bytes consumed by the parser may not equal the total transport frame size.

In production, use a standardized library counting wrapper or counters at the HTTP/message broker layer. Avoid stacking multiple wrappers if the framework already provides accurate byte counts.

## 8. Measuring Output with a Counting `OutputStream`

When Jackson writes directly to an `OutputStream`, you can count emitted bytes:

~~~java
final class CountingOutputStream extends FilterOutputStream {
    private long count;

    CountingOutputStream(OutputStream output) {
        super(output);
    }

    @Override
    public void write(int value) throws IOException {
        out.write(value);
        count++;
    }

    @Override
    public void write(byte[] buffer, int offset, int length)
            throws IOException {
        out.write(buffer, offset, length);
        count += length;
    }

    long getCount() {
        return count;
    }
}
~~~

Usage:

~~~java
CountingOutputStream counted = new CountingOutputStream(output);
mapper.writeValue(counted, response);
recordSerializedSize(counted.getCount());
~~~

Counting streams illustrate measuring bytes Jackson writes into a stream. If the underlying stream is a compressor, wrapper placement determines the metric:

- Wrapper inside the compressor measures pre-compression bytes.
- Wrapper outside the compressor measures post-compression bytes.

Name metrics according to placement to avoid comparing two different quantities.

## 9. Do Not Buffer Everything Just to Know the Size

A simple but memory-expensive approach:

~~~java
byte[] bytes = mapper.writeValueAsBytes(response);
int size = bytes.length;
output.write(bytes);
~~~

This holds the entire output in a byte array before writing further. With large payloads and high concurrency, those byte arrays can create significant heap pressure.

If the next layer accepts a stream, write directly:

~~~java
CountingOutputStream counted = new CountingOutputStream(output);
mapper.writeValue(counted, response);
~~~

Buffer only when you need replay, whole-payload signatures, retries, or to pass to an API that only accepts a byte array. If buffering is required, set size limits and measure actual memory/latency impact.

## 10. Distinguishing Payload Size from Object Graph Size

A 1 MB JSON payload does not mean the deserialized Java object graph takes 1 MB. Object graphs carry overhead:

- Object headers and alignment.
- Object references.
- Array/list backing storage.
- `String` objects and character/byte storage.
- `HashMap` tables and entries/nodes.
- Wrapper objects for primitives.
- Nested objects and collection elements.

A payload with many small properties can allocate vast numbers of objects. A payload with one long string may allocate fewer objects while consuming large memory for the string/array.

Thus, payload bytes are a useful input signal, not a measure of heap size. To know how much memory an object graph consumes, use profiling or dedicated measurements on representative objects.

## 11. Measuring Latency with `Timer`

Avoid manually recording timestamps in multiple places with `System.currentTimeMillis()` when accuracy and metric integration are needed. Micrometer `Timer` is a common choice in Spring and JVM applications.

Example:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    return mapper.readValue(payload, Order.class);
}
catch (IOException ex) {
    outcome = "error";
    throw ex;
}
finally {
    sample.stop(registry.timer(
        "serialization.duration",
        "format", "json",
        "operation", "deserialize",
        "message_type", "order",
        "outcome", outcome
    ));
}
~~~

`Timer` collects sample counts and total duration; depending on registry configuration, it can export histograms/percentiles. Place the timer around the exact Jackson operation, excluding request ingestion or business processing if you want to isolate serialization.

Metric names and tags must be stable. Do not generate new metric names per arbitrary class name or per URL/request ID.

## 12. Measure Serialize and Deserialize Separately

Do not combine both directions into a single timer:

~~~text
serialization.duration
  format=json
  operation=deserialize

serialization.duration
  format=json
  operation=serialize
~~~

The two directions can trend differently. For example:

- Deserialization slows down after adding many nested DTOs.
- Serialization slows down after a custom serializer formats a large field.
- An endpoint reads a small payload but returns a huge response.

Separate metrics reveal which direction causes latency and which message type has issues.

## 13. Measuring Latency by Percentiles

Average latency can hide tail latency. For example:

| Metric | Duration |
|---|---:|
| p50 | 4 ms |
| p90 | 9 ms |
| p95 | 18 ms |
| p99 | 240 ms |

Most requests are fast, but 1% are drastically slower. At high request volumes, tail latency can significantly impact user experience and downstream timeouts.

Track:

- p50 for typical experience.
- p90/p95 to spot the slow request cohort.
- p99 for tail latency.
- Max to investigate spikes, but do not use raw max alone as an SLO.

Histograms are generally appropriate when aggregating percentiles across multiple instances. Client-side percentiles computed per instance cannot always be accurately aggregated into a cluster-wide percentile.

## 14. Histograms and Buckets

With Micrometer, percentile histograms can be enabled on a `Timer`:

~~~java
Timer.builder("serialization.duration")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(5),
        Duration.ofMillis(10),
        Duration.ofMillis(25),
        Duration.ofMillis(50),
        Duration.ofMillis(100)
    )
    .register(registry);
~~~

Buckets should reflect SLOs and actual distributions. Avoid defining excessive buckets or enabling histograms on hundreds of unnecessary metrics, as that increases time series count and monitoring costs.

Keep bucket definitions consistent across instances for the same metric. If instances have different configurations, aggregated histograms are hard to interpret.

## 15. Measuring Size with `DistributionSummary`

Payload size is a numeric distribution, not a duration. Micrometer `DistributionSummary` is a better fit than `Timer`:

~~~java
DistributionSummary.builder("serialization.payload.bytes")
    .baseUnit("bytes")
    .publishPercentileHistogram()
    .register(registry)
    .record(payloadBytes);
~~~

You can tag by format and operation:

~~~java
DistributionSummary.builder("serialization.payload.bytes")
    .tag("format", "json")
    .tag("operation", "deserialize")
    .tag("message_type", "order")
    .register(registry)
    .record(payloadBytes);
~~~

Tracking size p50/p95/p99 reveals growing payloads. An average can conceal a handful of huge payloads causing memory pressure.

## 16. Measuring Success and Failure Counts

While a `Timer` records count on stop, a dedicated `Counter` can represent outcomes clearly:

~~~java
Counter.builder("serialization.operations")
    .tag("format", "json")
    .tag("operation", "deserialize")
    .tag("outcome", "success")
    .register(registry)
    .increment();
~~~

Record an error outcome when the parser or databind fails. Do not use the exception message as a tag because messages may contain dynamic property names, input values, or varying strings, creating very high cardinality.

Group errors using a finite set:

- `syntax_error`
- `mapping_error`
- `input_too_large`
- `timeout`
- `unsupported_type`
- `validation_error`
- `other_error`

Keep error categories stably identifiable. Do not try to parse every exception into overly granular labels if it makes metrics unwieldy.

## 17. A Reusable Read/Write Measurement Wrapper

Instrumentation can be centralized in one component so services do not write inconsistent timers:

~~~java
public final class InstrumentedJackson {
    private final ObjectMapper mapper;
    private final MeterRegistry registry;

    public InstrumentedJackson(
            ObjectMapper mapper,
            MeterRegistry registry) {
        this.mapper = mapper;
        this.registry = registry;
    }

    public <T> T read(
            byte[] payload,
            Class<T> type,
            String messageType) throws IOException {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        recordSize(payload.length, "deserialize", messageType);

        try {
            return mapper.readValue(payload, type);
        }
        catch (IOException | RuntimeException ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(operationTimer(
                "deserialize", messageType, outcome
            ));
        }
    }

    private void recordSize(
            long bytes,
            String operation,
            String messageType) {
        DistributionSummary.builder("serialization.payload.bytes")
            .tag("format", "json")
            .tag("operation", operation)
            .tag("message_type", messageType)
            .register(registry)
            .record(bytes);
    }

    private Timer operationTimer(
            String operation,
            String messageType,
            String outcome) {
        return Timer.builder("serialization.duration")
            .tag("format", "json")
            .tag("operation", operation)
            .tag("message_type", messageType)
            .tag("outcome", outcome)
            .register(registry);
    }
}
~~~

This is an illustrative example for `byte[]` and JSON. In real applications, cache `Timer`/`DistributionSummary` instances or use a registry cache over finite tag sets instead of constructing builders on every request if profiling shows significant lookup overhead. Also add `write` methods and handle `InputStream`/`OutputStream` according to caller ownership.

## 18. Do Not Create High-Cardinality Metric Tags

Good tags have small, stable value sets:

- `format`: `json`, `xml`, `cbor`, `smile`.
- `operation`: `serialize`, `deserialize`.
- `message_type`: `order`, `user`, `payment`.
- `outcome`: `success`, `error`.

Bad tags:

- `request_id`.
- `user_id`.
- `email`.
- raw URLs containing path IDs.
- exception messages.
- payload hashes if every request differs.
- unbounded tenant names if the system has hundreds of thousands of tenants.

Every tag combination creates a time series. High cardinality increases memory, CPU, and storage costs in the monitoring system, sometimes turning the metrics pipeline itself into a major load source.

If you need to trace a specific request, use a trace/span ID in tracing or controlled logs—do not put it in metric labels.

## 19. Monitoring Memory at the JVM Level

Jackson runs inside the JVM, so observe:

- Heap used.
- Heap committed.
- Heap max.
- Non-heap memory.
- Garbage collection count and pause duration.
- Allocation rate.
- Thread count.
- Direct buffer/native memory if using NIO or transports with off-heap buffers.

Micrometer commonly integrates JVM metrics such as:

- `jvm.memory.used`
- `jvm.memory.committed`
- `jvm.memory.max`
- `jvm.gc.pause`
- `jvm.threads.live`

Exact names and tags depend on Micrometer version/registry. Check what metrics your dashboard actually receives rather than assuming every runtime exposes the exact same set.

`Heap used` is a JVM-wide metric. It does not indicate how many bytes of objects a specific deserialization call created.

## 20. Do Not Measure Heap Before and After Each Request and Blame Jackson for the Delta

An unreliable measurement pattern:

~~~java
long before = runtime.totalMemory() - runtime.freeMemory();
Order order = mapper.readValue(payload, Order.class);
long after = runtime.totalMemory() - runtime.freeMemory();
long difference = after - before;
~~~

The delta can be affected by:

- Other threads allocating objects.
- GC running between the two reads.
- JIT compilation and class loading.
- Buffers or caches initialized for the first time.
- Objects retained or immediately reclaimed after the operation.
- JVM expanding or shrinking the heap.

This delta is not Jackson's memory allocation and must not be recorded as an accurate per-request metric.

To measure allocation, use JFR, a profiler, or dedicated benchmarks. For operations, monitor JVM-level heap/GC and correlate with throughput, payload size, and concurrency.

## 21. Allocation Rate and Garbage Collection

Jackson can allocate many objects during binding:

- DTOs and nested DTOs.
- `String`s.
- `ArrayList`, `HashMap`, and backing arrays.
- Scalar wrappers.
- `BigDecimal`/`BigInteger`.
- `JsonNode` trees.
- Token buffers or intermediate representations.

If throughput rises, allocation rate can increase even if average heap used stays flat because GC collects quickly. When GC must run more often, CPU available to the application shrinks and tail latency can climb.

Watch these signals together:

| Signal | What It May Indicate |
|---|---|
| Increasing allocation rate | More objects allocated per second |
| Increasing Young GC | Many short-lived objects created |
| Continuously rising Old generation | Long-lived objects retained; possible cache or leak |
| Increasing GC pause p99 | Requests may experience longer pauses |
| Rising post-GC heap occupancy | Live set is growing |

Do not conclude there is a memory leak solely from short-term heap used growth. Inspect post-GC trends and live set over time.

## 22. Measuring Allocations with Java Flight Recorder

JFR can collect allocation, GC, thread, and CPU data with overhead generally suitable for production investigation when configured appropriately.

Example starting a recording with JDK tooling:

~~~text
jcmd <pid> JFR.start name=jackson-profile settings=profile duration=60s filename=jackson-profile.jfr
~~~

Exact option names and file-writing capabilities depend on the JDK/runtime. You can run continuous JFR recordings with suitable settings or start a recording when a spike is detected.

In JDK Mission Control, inspect:

- Allocation in new TLAB.
- Allocation outside TLAB.
- Hot methods.
- Garbage collection pauses.
- Thread contention.
- CPU samples.

Look for stack traces involving Jackson parsers, databind, serializers, or custom converters. Correlate with message types and peak-load timestamps.

JFR identifies where allocations happen; it does not automatically attribute every allocation to a specific request unless the application attaches suitable trace/context events.

## 23. Profiling Allocations with Dedicated Tools

When deeper analysis is needed, use:

- Java Flight Recorder / JDK Mission Control.
- Async-profiler.
- YourKit or JProfiler.
- VisualVM in appropriate environments.
- Heap dumps and dominator trees.

An investigation workflow:

1. Reproduce with a representative payload.
2. Record a CPU/allocation profile.
3. Find hot paths inside Jackson and custom serializers.
4. Check which object types dominate allocations.
5. Inspect which objects remain retained after the request.
6. Compare before and after DTO or configuration changes.

Do not optimize based solely on object counts in a single snapshot. Allocation rate, object lifetime, and retained heap are three distinct concepts.

## 24. How Does Payload Size Affect Memory?

A single deserialization from `byte[]` can simultaneously hold:

- The original byte array.
- The parser's internal buffers.
- Temporary string/number tokens.
- The constructed Java object graph.
- Additional buffers or caches.

If the body was copied through multiple wrappers, multiple byte copies may exist. If read into a `JsonNode`, the entire JSON tree is also kept on the heap.

In some flows, peak memory can be several times the payload size. This multiplier is not fixed; it depends on content, encoding, target classes, collections, `String`s, and the parser.

Measure with representative payloads rather than relying on a rule of thumb such as "JSON always takes 3x memory".

## 25. `ObjectMapper.readValue` Does Not Mean Streaming the Object Graph

Calling:

~~~java
Order order = mapper.readValue(inputStream, Order.class);
~~~

lets the parser read from a stream without forcing the application to hold a `byte[]` of the entire payload. However, Databind still constructs the complete `Order` object graph before returning.

If `Order` has millions of line items, that list still consumes memory even though the input came from an `InputStream`.

A streaming parser:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    // Process each token and retain only necessary data.
}
~~~

can reduce intermediate objects and avoid materializing entire collections, but requires token-handling code. Merely switching `byte[]` to `InputStream` does not automatically turn binding a large collection into streaming processing.

## 26. `JsonNode` Trees Often Retain More Data in Memory

Reading:

~~~java
JsonNode root = mapper.readTree(inputStream);
~~~

usually builds a node tree representing the document. Then, if the tree is converted to a POJO:

~~~java
Order order = mapper.treeToValue(root, Order.class);
~~~

the application may hold both the `JsonNode` tree and the object graph simultaneously. With large payloads, peak heap can rise substantially.

The Tree Model is useful when dynamic field access or structural manipulation is required. If you only need to bind a known DTO, reading directly into the DTO typically avoids an intermediate tree.

If you must retain a `JsonNode` to forward or inspect, define when references are released and avoid caching entire trees longer than needed.

## 27. Streaming Elements of a Large Collection

Suppose JSON contains a large array:

~~~json
{
  "items": [
    {"id": 1, "amount": 10},
    {"id": 2, "amount": 20}
  ]
}
~~~

If bound into:

~~~java
OrderBatch batch = mapper.readValue(input, OrderBatch.class);
~~~

the entire `List` of items is instantiated.

If business logic can process each item independently, use a streaming parser to read each object, process it, and drop its reference before reading the next. Ensure transaction logic, mid-stream failures, ordering, and retries are designed accordingly.

Streaming lowers peak memory when you do not need all elements in memory at once. It is not free: code is more complex, random access is hard, and whole-document validation may change.

## 28. Streaming Large Output

Serializing to a `String`:

~~~java
String json = mapper.writeValueAsString(largeResponse);
response.getWriter().write(json);
~~~

can simultaneously hold a huge `String` and HTTP response buffers.

If the framework permits, write directly:

~~~java
mapper.writeValue(responseOutputStream, largeResponse);
~~~

This avoids allocating an intermediate `String`. However, the `largeResponse` object graph still sits on the heap; streaming output only reduces buffering of serialized bytes.

If the response is compressed, monitor both pre-compression and post-compression bytes. Output that looks small after gzip may still require substantial memory/CPU to generate and compress.

## 29. Measuring Concurrency and In-Flight Operations

A single 5 MB deserialization request may be acceptable on its own. That same payload can overwhelm the system when 100 requests run concurrently.

Monitor:

- Number of Jackson operations currently running.
- Requests waiting to read body.
- Requests waiting for a processing slot.
- Thread pool active/queue sizes.
- Throughput by format/message type.
- Payload size p95/p99.

A simple gauge can use `AtomicInteger`:

~~~java
AtomicInteger inFlight = new AtomicInteger();

Gauge.builder(
    "serialization.in_flight",
    inFlight,
    AtomicInteger::get
).register(registry);
~~~

Wrap the operation:

~~~java
inFlight.incrementAndGet();
try {
    return mapper.readValue(payload, Order.class);
}
finally {
    inFlight.decrementAndGet();
}
~~~

The gauge reflects only concurrent operations inside the instrumented block. If you need queue wait or full-request concurrency, measure separately at the executor/server layer.

## 30. Enforcing Input Size Limits at the Transport Layer

Do not wait until Jackson finishes parsing to discover a body is too large. Place limits at ingress:

- HTTP server request body limit.
- API gateway or reverse proxy.
- Message broker max message size.
- File upload limit.
- Application-level bounded stream.

If the application reads the body into a `byte[]` before checking length, it has already allocated memory for the entire payload. Enforce limits while reading or before buffering the whole body.

Set limits per use case and per message type if their sizes differ. A file-upload endpoint may need a different limit than a small-event endpoint.

## 31. Distinguishing Compressed and Decompressed Limits

A compressed payload can be very small yet decompress into huge data. Therefore, wire byte limits alone are insufficient.

For example:

~~~text
Compressed body:   200 KB
Decompressed body: 80 MB
~~~

Monitor:

- compressed bytes.
- decompressed bytes.
- decompression ratio.
- decompression time.
- Jackson parse time after decompression.

Enforce limits on both sizes and the compression ratio where appropriate. Do not measure only the post-decompression body without knowing how many bytes arrived over the network.

## 32. Parser Limits for Deep Structures or Oversized Tokens

Beyond total size, a payload can consume excessive resources through:

- Deeply nested objects/arrays.
- Very long string tokens.
- Very long number tokens.
- Many small fields or elements.
- Structures expensive to parse or bind.

Modern Jackson Core versions provide `StreamReadConstraints` to cap several input characteristics. Example:

~~~java
StreamReadConstraints constraints =
    StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxStringLength(1_000_000)
        .maxNumberLength(1_000)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

APIs and defaults can vary by Jackson version. Check the Javadoc for the version in use; do not copy settings from another version without verifying method availability.

These limits complement body size limits. They do not replace request limits, timeouts, or business-level element limits.

## 33. Measuring Token or Element Counts When Needed

Byte size cannot fully capture structural complexity. Two 1 MB payloads can behave very differently:

- One payload has a single long string field.
- One payload has tens of thousands of tiny objects.

When investigation is needed, measure token or element counts via parser instrumentation in benchmark/diagnostic paths. However, do not add a second parsing pass to every request just to count tokens; that can nearly double CPU usage.

You can obtain counts from business objects after binding, such as the number of items in a `List`. If exact token counts are needed, collect them during the single streaming parser pass or from profiles/samples.

## 34. Monitoring Nested Structures and Collection Sizes

A DTO can contain a large collection:

~~~java
public class Order {
    private List<OrderLine> lines;
}
~~~

Tracking item counts can help explain latency:

- payload bytes increase.
- line counts increase.
- deserialization duration increases.
- allocation/GC increases.

Item counts should be recorded via a `DistributionSummary` or separate histogram if actually needed. Do not put item count values into tags because each value creates a new time series.

If there are multiple collections, monitor only those relevant to performance. Do not instrument every field in a DTO without a concrete operational question.

## 35. Separating Jackson Latency from I/O Latency

When calling:

~~~java
mapper.readValue(inputStream, Order.class);
~~~

the measured duration includes the parser reading the stream. If the stream comes from the network or storage, the timer may include I/O wait time.

If your goal is to measure Jackson CPU/binding cost:

- Use an in-memory payload in benchmarks.
- Or measure body read time separately before deserializing.
- Or use a profiler to separate CPU time from wall-clock time.

In production, keep a timer around the end-to-end `InputStream` operation because that is the latency the service experiences. Just name and interpret it accurately: it is read-and-bind time from the stream, which may include I/O.

## 36. Distinguishing Wall-Clock Latency from CPU Time

Wall-clock time measures elapsed time:

- May include I/O wait.
- May be affected by thread scheduling.
- May spike during GC pauses.
- May increase under CPU contention.

CPU time measures actual CPU time consumed by the thread/process. It helps tell whether an operation is compute-bound or waiting on resources, though it does not replace client-observed latency.

Micrometer `Timer` normally measures wall-clock duration. To analyze CPU time, use JFR, a profiler, or `ThreadMXBean` as appropriate.

## 37. Do Not Log Payloads to Investigate Latency

Logging full JSON/XML helps reproduce bugs, yet it can:

- Expose personal data or secrets.
- Increase log I/O and storage cost.
- Create extra `String` allocations.
- Slow down requests.
- Produce huge log events.

Instead, log bounded metadata:

- format.
- operation.
- message type.
- payload size.
- duration.
- outcome/error category.
- trace ID.
- schema version if available.

Do not log raw payloads, tokens, passwords, emails, or sensitive field values. If samples are required for debugging, use sampling with controlled redaction and retention.

## 38. Structured Error Logs with Size Bounds

A useful log event:

~~~text
event=serialization_failed
format=json
operation=deserialize
message_type=order
payload_bytes=1048576
duration_ms=32
error_category=mapping_error
trace_id=...
~~~

Do not concatenate full exception messages into metric tags. Log stack traces according to policy and prevent parser exceptions from printing entire payloads if library/configuration behavior might include input snippets.

For errors due to oversized payloads, log the observed size and the enforced limit. There is no need to log the rejected content.

## 39. Using Tracing to Correlate Latency with Requests

Metrics show overall trends; tracing helps investigate a specific request.

You can structure spans as:

~~~text
HTTP request
  ├── request body read
  ├── jackson deserialize
  ├── validation
  ├── business service
  ├── jackson serialize
  └── response write
~~~

Span attributes may include:

- `serialization.format`.
- `serialization.operation`.
- `serialization.message_type`.
- `serialization.payload_bytes`.
- `serialization.outcome`.

Add only attributes with bounded values or necessary figures. Do not put payloads, customer identifiers, or sensitive field values into spans.

Configure tracing sampling to retain enough slow/error requests if the system supports tail-based sampling. Do not create separate spans for every field or token.

## 40. Dashboards Should Place Signals Side by Side

A Jackson operations dashboard can include:

| Panel | Metric | How to Read |
|---|---|---|
| Input payload | p50/p95/p99 bytes | Are payloads growing or showing outliers? |
| Output payload | p50/p95/p99 bytes | Are responses/events bloating? |
| Deserialize latency | p50/p95/p99 | Cost of reading/binding |
| Serialize latency | p50/p95/p99 | Cost of writing |
| Error rate | success/error counters | Mapping/parser failures |
| In-flight | gauge | Concurrency level |
| JVM heap | used/committed/max | Overall heap pressure |
| GC pause | count/time/percentiles | Garbage collection impact |
| Allocation rate | bytes per second | Object creation pressure |
| Throughput | operations per second | Actual load |

A single panel is rarely enough. For instance, latency rising alongside payload size may indicate larger data loads; latency rising while payloads remain flat and GC pauses grow may point to memory pressure or allocation.

## 41. Reading Correlations Among Payload, Latency, and Memory

Common patterns:

| Observation | What to Investigate |
|---|---|
| Payload p95 up, latency p95 up | Larger payloads or more complex structure |
| Payload flat, latency up | Mapper config, custom serializer, CPU contention, or GC |
| Throughput up, allocation rate up | More objects allocated proportional to load |
| Post-GC heap steadily rising | Growing live object set, cache, or object retention |
| Latency p99 up with GC pauses | GC may be contributing to tail latency |
| Output bytes up after release | Serializer added fields, format changed, or nested data grew |
| Only one message type slow | That type's DTO/custom handler or payload profile |
| Only deserialize slow | Parser, conversion, or object instantiation |
| Only serialize slow | Getters, custom serializer, output buffering, or escaping |

These are hypotheses for investigation, not automatic conclusions. Confirm with traces/profiles and representative data.

## 42. Measure a Baseline Before Optimizing

Before making a change:

1. Select representative payloads for p50, p95, and large cases.
2. Measure deserialization latency.
3. Measure serialization latency.
4. Measure throughput.
5. Record allocation rate and GC.
6. Record output size.
7. Record JDK, Jackson, and module versions.
8. Fix mapper configuration and benchmark hardware.

Do not compare two runs if one used a smaller payload, different JDK, different GC, or different mapper configuration.

## 43. Benchmarking Jackson with JMH

JMH is well-suited for micro-level benchmarks:

- Deserializing a payload into a DTO.
- Serializing a DTO to bytes.
- Reading `JsonNode` vs. POJO.
- Streaming parser vs. databind.
- Custom serializer A vs. B.

Example skeleton:

~~~java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class JacksonBenchmark {

    private ObjectMapper mapper;
    private byte[] payload;
    private Order order;

    @Setup
    public void setup() throws Exception {
        mapper = new ObjectMapper();
        payload = Files.readAllBytes(
            Path.of("src/test/resources/order.json")
        );
        order = mapper.readValue(payload, Order.class);
    }

    @Benchmark
    public Order deserialize() throws Exception {
        return mapper.readValue(payload, Order.class);
    }

    @Benchmark
    public byte[] serialize() throws Exception {
        return mapper.writeValueAsBytes(order);
    }
}
~~~

This is a skeleton; configure JMH dependencies, forks, warmup, measurement iterations, and appropriate profilers. Do not draw performance conclusions from a single IDE run.

## 44. Avoiding Faulty Benchmarks from Warmup and Dead-Code Elimination

JVM benchmarks require:

- Warmup so JIT compiles hot code.
- Multiple measurement iterations.
- JVM forks to reduce interference from prior state.
- Consuming results to avoid dead-code elimination.
- Not creating fixtures or mappers outside the measured target inside the benchmark method.

JMH handles many of these when annotations and runners are used properly. Do not write manual `nanoTime` loops and compare two approaches from a single run.

## 45. Measuring Allocation in JMH

JMH can attach profilers to observe allocations. For example, using JMH's GC profiler:

~~~text
java -jar benchmarks.jar JacksonBenchmark -prof gc
~~~

Results such as allocation rate or bytes/op help compare two implementations. Note that benchmarks can be affected by payload shape, object reuse, and mapper warmup.

If a benchmark serializes the same immutable object repeatedly, it does not represent cases where each request constructs new objects. Set up state matching real workloads.

## 46. Benchmarks Must Use Representative Payloads

Create multiple data profiles:

- Small, common payloads.
- Medium payloads.
- Payloads near size limits.
- Payloads with many nested objects.
- Payloads with large collections.
- Payloads with long/Unicode strings.
- Payloads with `BigDecimal` or date/time conversions.
- Payloads with polymorphic subtypes.

A synthetic payload with only a few scalar fields can make benchmarks overly optimistic. Use structures similar to production without sensitive data.

## 47. Load Testing to Observe Concurrency Effects

JMH measures isolated operations. Load tests evaluate the service under concurrent load:

- Many requests deserializing simultaneously.
- Many responses serializing simultaneously.
- Payload sizes matching production distributions.
- Compression enabled/disabled like production.
- Similar thread pools and connection pools.
- Similar GC/JVM flags as the deployment environment.

Monitor throughput, p95/p99, heap, allocation, GC pauses, and error rate. A serialization technique that is faster on one thread may allocate more and reduce throughput as concurrency scales.

## 48. Do Not Benchmark Only with Fully Cached Data If Production Differs

A `byte[]` payload sitting in heap can behave differently from:

- Reading from the network.
- Reading from a file.
- Reading from a message broker.
- Decompressing before parsing.
- Data copied across multiple buffers.

Separate pure mapper microbenchmarks from integration/load tests of the actual path. The two answer different questions.

## 49. Monitoring After Upgrading Jackson

When upgrading Jackson Core, Databind, or dataformat modules:

- Record old and new versions.
- Keep the same fixture set.
- Run read/write contract tests.
- Run benchmarks on the same JDK and payloads.
- Compare payload bytes, latency, and allocations.
- Check error rates and new exception logs.
- Monitor the production canary after rollout.

An upgrade can change parser behavior, buffer strategy, coercion, serializers, or binary encoding. Do not conclude safety from release notes alone; measure on your application's workload.

## 50. Comparing Mapper Configuration as a Performance Variable

Several choices can affect cost:

- Reading into POJO vs. `JsonNode`.
- Using Afterburner/Blackbird if suitable for the version and runtime.
- Custom serializers/deserializers.
- Naming strategies and annotation introspection.
- Date/time modules.
- Pretty printing.
- Output buffering.
- Streaming vs. databinding.

Do not enable an optimization module based solely on its name. Benchmarks and contract tests must verify both performance and wire compatibility.

Pretty printing increases output size and can increase encoding cost. For payloads sent over the network, usually enable it only for debugging or human-readable files, not by default on high-throughput message paths without reason.

## 51. Reusing `ObjectMapper`

`ObjectMapper` is designed to be configured once and reused. Creating a new mapper per request incurs configuration, introspection cache, and module registration overhead.

Common pattern:

~~~java
@Bean
ObjectMapper objectMapper() {
    return JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
}
~~~

Once the mapper is in use, avoid mutating global configuration. If multiple profiles are needed, create separate pre-configured mappers or use `ObjectReader`/`ObjectWriter` for per-operation options.

Do not create a new `ObjectMapper` on every service call without a specific isolation requirement.

## 52. Reusing `JsonFactory` and Buffer Recyclers

Jackson Core manages buffers to reduce allocations during parsing and generation. How recyclers behave depends on version and factory configuration.

Recommended practices:

- Reuse factories/mappers per Jackson guidance.
- Do not retain internal buffers outside public APIs.
- Do not share an active `JsonParser` or `JsonGenerator` across threads.
- Close parsers/generators according to ownership.
- Check recycler configuration if the application uses multiple classloaders or specialized container environments.

Do not write code depending on buffer recycler implementation details just to shave a few allocations without profiler evidence.

## 53. Parsers and Generators Must Not Be Shared Concurrently

`ObjectMapper` can be shared across threads after configuration is complete. However, `JsonParser` and `JsonGenerator` represent a single read/write stream and must not be shared concurrently across requests.

Create a dedicated parser/generator per operation from the factory, or let `ObjectMapper` manage them inside read/write APIs. Close resources according to ownership.

Sharing a parser causes interleaved data, token corruption, or hard-to-reproduce race conditions.

## 54. Backpressure and Concurrency Limits

If large payloads cause deserialization to consume heavy CPU/heap, expanding thread pools indefinitely will not make the system healthier. Concurrent operations can create peak memory pressure:

~~~text
Peak memory approx.
  concurrent operations
  x payload memory amplification
  + live application state
  + buffers and runtime overhead
~~~

This is a mental model, not an exact prediction formula. Measure consumption under realistic load.

Mitigations:

- Limit request/message sizes.
- Cap concurrent heavy parse operations.
- Use bounded queues.
- Apply backpressure in brokers/reactive pipelines.
- Set stream read timeouts.
- Reject oversized payloads early.
- Separate large-file processing from latency-sensitive request paths.

Do not raise concurrency to improve throughput if heap/GC is the bottleneck.

## 55. Tracking Queue Wait and Execution Time Separately

An operation can be slow because it waited for an executor slot rather than because of Jackson:

~~~text
Request arrives
   |
   v
Queue wait
   |
   v
Jackson deserialize
   |
   v
Business processing
~~~

Measure:

- Queue wait duration.
- Jackson duration.
- Business duration.
- End-to-end duration.

If queue wait rises while Jackson duration stays stable, adding workers or tuning the mapper may not address the root cause. Check CPU saturation, thread pools, and downstream dependencies.

## 56. Timeouts for Streams and Payload Processing

A small payload can still arrive very slowly if the stream stalls or a producer trickles bytes. Wall-clock timers around an `InputStream` may include that wait time.

Set timeouts at the transport/stream layer; do not rely on the Jackson parser to manage all network timeouts.

If the parser reads local files, network timeouts may matter less, yet large jobs still need total time bounds. Distinguish:

- Read timeout.
- Decompression timeout.
- Deserialization execution time.
- Overall request deadline.

## 57. Alerting by SLO Rather Than Arbitrary Thresholds

Useful alerts:

- p95/p99 deserialization latency exceeding SLO for a sustained window.
- Sudden spike in error rate.
- p99 payload bytes exceeding baseline or approaching hard limit.
- Post-GC heap approaching critical threshold.
- Increasing p99 GC pause.
- Sustained allocation rate increase at constant throughput.
- In-flight serialization exceeding concurrency budget.

Base thresholds on baselines, capacity, and SLOs. A single large payload may be normal; alerts should distinguish brief spikes from sustained trends.

Do not alert solely on momentary high `heap used` if GC has not had a chance to run. Observing post-GC heap and live-set trends is more informative.

## 58. Separating Hard Limits from Performance Alerts

Hard limits protect resources:

- Body exceeds maximum size.
- Nesting depth exceeds limit.
- String/number token exceeds limit.
- Element count exceeds business limit.
- Stream exceeds deadline.

Performance alerts detect when the system is running slower than baseline:

- p95 latency rising.
- GC pauses rising.
- Throughput dropping.
- Queue wait rising.

Hard limits should normally reject requests immediately per policy. Performance alerts trigger investigation, scaling, or rollback as appropriate.

## 59. Message Type Metrics Need a Finite List

If the system handles multiple message types, a `message_type` tag can help:

~~~text
serialization.duration{message_type="order"}
serialization.duration{message_type="payment"}
serialization.duration{message_type="user"}
~~~

Use only controlled type names. Do not use class names from input or arbitrary headers if clients can generate unbounded types.

With a generic event envelope, map external event types to a finite set of metric groups while keeping detailed event names in controlled logs/traces.

## 60. Monitoring Format and Content Encoding Separately

If a service accepts JSON, XML, Smile, or CBOR, separate the format:

- `json`.
- `xml`.
- `smile`.
- `cbor`.
- `avro`.
- `protobuf`.

Content encoding is a separate dimension:

- `identity`.
- `gzip`.
- `br`.

Do not merge content encoding into format. A gzipped JSON payload is still `json` at the serialization layer and `gzip` at the transport layer.

You can monitor:

~~~text
serialization.payload.bytes{format="json", operation="deserialize"}
transport.body.bytes{content_encoding="gzip"}
~~~

This clarifies whether payload growth comes from schema changes or shifting compression ratios.

## 61. Monitoring Size Limit and Parser Constraint Rejections

When rejecting input:

- Record an error category such as `input_too_large` or `nesting_limit`.
- Record byte count if known.
- Record the enforced limit.
- Record format and message type.
- Record trace ID.

Do not log the entire payload. If a body exceeds the limit, stop reading early; do not read to completion just to get an exact total size if doing so adds load.

For early-terminated streams, the byte count metric represents bytes read up to rejection, not total message size. Name and describe the metric accurately for those semantics.

## 62. Comparing Input and Output Sizes Under Matching Conditions

If you measure input after gzip and output before gzip, the input/output ratio is not directly meaningful.

Record:

- Input compressed bytes.
- Input decompressed bytes.
- Jackson output bytes.
- Output compressed bytes.

If computing a compression ratio:

~~~text
compression_ratio =
    compressed_bytes / decompressed_bytes
~~~

Specify which direction the ratio uses. Some dashboards use `decompressed / compressed` to express expansion factor; name metrics clearly.

## 63. Monitoring Output Size to Detect Schema Bloat

Output bytes can grow after:

- Adding response fields.
- Adding metadata or trace context.
- Changing enums to objects.
- Enabling pretty printing.
- Writing null/default fields.
- Changing date formats.
- Adding collections or nested objects.

Monitoring p95/p99 output bytes by message type spots wire contract changes before clients or brokers are impacted.

If output size jumps after a release, compare fixtures/golden outputs and traces to locate new fields or duplicated structures.

## 64. Measuring Performance of Custom Serializers and Deserializers

Custom handlers may invoke:

- Locale-dependent formatters.
- External databases or services.
- Reflection.
- Regular expressions.
- Crypto/hashing.
- Secondary parsers.
- `BigDecimal` or date/time conversions.

Do not perform network I/O or database queries inside serializers/deserializers. Jackson mapping should be pure data conversion with predictable execution time.

If a custom handler has notable cost, benchmark it separately and profile stack traces. You can add a dedicated span or timer for critical handlers, while avoiding per-property instrumentation on tiny fields.

## 65. Do Not Add Metrics per Field

A DTO can have hundreds of fields. Per-property metrics typically:

- Create too many time series.
- Increase instrumentation overhead.
- Become hard to maintain as schemas evolve.
- Fail to answer overall operational questions.

Monitor by message type, operation, format, and outcome first. If a specific field becomes a bottleneck, use a profiler or targeted diagnostic benchmark instead of always-on per-request metrics.

## 66. Observing Caches and Mapper Initialization

`ObjectMapper` caches serializer/deserializer and introspection metadata. Repeatedly creating new mappers discards cache benefits and increases CPU/allocation.

If latency is high only on the first request after startup or upon encountering a new type, inspect:

- Class loading.
- Serializer/deserializer resolution.
- Module registration.
- Cache warmup.
- JIT warmup.

Do not warm up every DTO by sending fake requests into production if side effects exist. When warmup is needed, invoke safe serialization paths with sample objects that produce no external writes.

## 67. Measuring Startup and Mapper Initialization Time

In services with many mappers/modules, startup time can grow due to:

- Module scanning/registration.
- Reflection and annotation introspection.
- Schema loading.
- Custom serializer construction.
- Class initialization.

Measure startup separately from request latency. Do not fold startup time into p95 deserialization.

If Avro schemas or Protobuf descriptors are loaded per request, consider caching/loading them once if lifecycle permits. Never fetch schemas over the network on each serialization call.

## 68. Separating Schema Compilation Time from Encode/Decode Time

Some formats use schemas or generated serializers:

- Avro schema parsing.
- Protobuf descriptor loading.
- `SpecificRecord` generated code.
- XML schema validation.

If a schema is parsed or a validator created on every request, cost can be very high. Create/cache shared objects per an appropriate lifecycle while ensuring non-thread-safe objects are not mutated.

Encode/decode benchmarks should use pre-prepared schemas when measuring pure serialization. If you want to measure cold start/schema loading, write a separate benchmark.

## 69. Monitoring File and Batch Processing

For batch/file workloads:

- Total file bytes.
- Record/item count.
- Parse time.
- Per-batch processing time.
- Peak heap.
- Error/skipped record count.
- Bytes read before failure.

A large file can inflate heap if read entirely into a `String`, `byte[]`, or `JsonNode`. For multi-record files, consider streaming and batch commits.

If retries are required, define checkpoints and semantics for mid-file failures. Do not optimize memory at the expense of recoverability.

## 70. Monitoring Queue Consumers and Message Brokers

In consumers:

- Message bytes.
- Deserialization duration.
- Processing duration.
- Serialization duration if emitting output events.
- Consumer lag.
- In-flight messages.
- Retry/DLQ counts.

If deserialization is slow, lag grows even when business logic is fast. With large payloads, broker fetch batches can increase memory because multiple messages are held simultaneously.

Tune fetch size, batch size, and concurrency based on memory budget, not throughput alone. An oversized batch can spike peak heap even when every individual message is within limits.

## 71. Monitoring Buffers and Direct Memory

Some transports/clients use off-heap direct `ByteBuffer`s. Heap dashboards do not show all native/direct memory.

If process RSS grows while `heap used` remains stable, inspect:

- Direct buffer pools.
- Native memory tracking.
- Thread stacks.
- Metaspace.
- Mapped files.
- TLS/compression buffers.

Jackson primarily allocates Java objects and buffers via parsers/generators, while transport paths may retain direct buffers. Do not attribute all memory growth to Jackson merely because it occurs alongside deserialization.

## 72. Distinguishing a Heap Leak from Intentional Cache Growth

If post-GC heap grows:

- Inspect the heap histogram.
- Capture a heap dump when safe.
- Use the dominator tree to locate retained objects.
- Check which `Map`/cache/list holds references.
- Verify whether requests/DTOs are being stored in static collections, sessions, or queues.

Jackson object graphs can be retained by the application after deserialization. The cause is usually object lifecycle in application code, not the parser.

Do not enable automatic heap dumps on every error in environments with sensitive data without evaluating storage location, access control, and retention. Heap dumps can contain payloads and personal data.

## 73. Alerts and Runbook When Latency Spikes

When p95/p99 deserialization rises:

1. Check payload size distribution.
2. Identify affected message types/formats.
3. Check throughput and in-flight counts.
4. Check CPU saturation and queue wait.
5. Check GC pauses and allocation rate.
6. Compare recent releases and configuration changes.
7. Use traces to locate representative slow requests.
8. Profile an equivalent synthetic payload.
9. Inspect custom deserializers and nested collections.
10. Roll back or optimize once root cause is identified.

Do not immediately scale thread pools or heap before knowing the bottleneck. Increasing heap may temporarily reduce GC while masking object retention or unbounded payloads.

## 74. Runbook When Heap and GC Rise

When heap occupancy or GC pauses rise:

1. Inspect heap used, committed, max, and post-GC occupancy.
2. Compare throughput and in-flight operation counts.
3. Inspect payload size p95/p99.
4. Check allocation rate.
5. Check batch sizes and queue depths.
6. Check for large `JsonNode` trees or `byte[]` buffers.
7. Use JFR or a profiler to inspect allocation hot spots.
8. If needed, capture a heap dump and inspect retained objects.
9. Check recent releases for newly added fields, lists, or copies.
10. Apply limits/backpressure or roll back if necessary.

Do not call `System.gc()` as a remedy for memory pressure. It does not address the root cause and can introduce pauses.

## 75. Runbook When Payload Size Spikes Unexpectedly

When p99 payload bytes increase:

- Compare input vs. output.
- Compare compressed vs. decompressed bytes.
- Check schema version and message type.
- Check for new fields or nested collections.
- Check whether clients are sending repeated fields or unusual metadata.
- Check whether pretty printing or null/default writing is enabled.
- Check compression ratios.
- Verify hard body limits and parser constraints.

If payload size increases from a specific client or message type, group by bounded metadata. Do not log raw payloads to find the culprit.

## 76. Runbook When Output Size Increases After a Release

Compare:

- Before and after golden fixtures.
- Number of serialized properties.
- Null inclusion.
- Collection cardinality.
- Naming strategy/root wrapping.
- Date/number formatting.
- Pretty printing.
- Compression ratio.

If the output change is intentional, assess impact on bandwidth, broker limits, and client parsing. If unintended, roll back or fix the serializer.

## 77. Setting Operational Thresholds per Message Type

Not every message shares the same size and latency budget. Example:

| Message type | Illustrative Input Limit | Illustrative Latency Target |
|---|---:|---:|
| `UserUpdated` | 64 KB | p95 under 10 ms |
| `OrderCreated` | 256 KB | p95 under 20 ms |
| `BulkImportRowBatch` | 5 MB | Measure by batch, do not use small-request SLO |

These are examples of categorization, not universal recommended values. Actual thresholds must be derived from schemas, load, infrastructure, SLOs, and capacity testing.

A large-file endpoint should not be compared against a small-JSON endpoint. Use workload-appropriate metrics and alerts.

## 78. Defining SLOs for Serialization

SLOs can express:

- Percentage of deserialization operations completing under a latency threshold.
- Percentage of serialization operations completing under a latency threshold.
- Percentage of valid payloads processed within resource limits.
- System-caused mapping error rate, separated from invalid client input.

Distinguish client input errors from internal errors:

- Malformed JSON from a client may be a `4xx`.
- Schema mismatch from an internal producer may be a contract error.
- OOM or timeout from an overloaded service is an operational error.

Do not lump all exceptions into a single error rate if you want to understand mapper reliability.

## 79. Do Not Derive Cluster-Wide Percentiles from Per-Instance Percentiles

Suppose instance A serves 10 requests and instance B serves 10. Per-instance p99 values cannot be summed or averaged to produce the cluster p99.

If you need system-wide percentiles, use aggregatable histogram buckets or a telemetry system supporting proper aggregation. Keep histogram configurations consistent across instances.

Per-instance client-side percentiles are still useful for spotting hot nodes, but distinguish them from fleet-wide percentiles.

## 80. Keep Instrumentation Overhead Low

Instrumentation also consumes CPU and memory:

- Timer lookups and tag allocations.
- `DistributionSummary` recording.
- Trace span creation.
- Counting stream wrappers.
- Payload hashes or checksums.
- Logging.

Measure overhead with benchmarks/load tests. Cache meters over finite tag sets, avoid allocating unnecessary tag objects, and never parse a payload a second time just to measure it.

Sampling can suit heavy tracing or profiling. Basic counters and timers should generally be recorded for all requests as long as overhead is low and metric cardinality is controlled.

## 81. Verify Metrics Are Actually Exported

After adding instrumentation:

- Confirm meters are registered in the right registry.
- Confirm the scrape endpoint exposes the metrics.
- Check tag values.
- Check histogram buckets/percentiles.
- Check units (`ms`/`seconds`/`bytes`).
- Confirm dashboards do not double-count series.
- Verify metrics on both failure and success paths.

A timer that exports only counts without histograms may fail to support p95/p99 queries. A `DistributionSummary` recording bytes whose dashboard renders kilobytes can mislead if unit conversion is unclear.

## 82. Documenting the Metric Contract

Every metric should document:

- Name.
- Unit.
- Meter type (`counter`/`timer`/`summary`/`gauge`).
- Exact semantics.
- Start/end measurement boundaries.
- Tags and allowed value domains.
- Whether it measures compressed or decompressed bytes.
- Whether it includes I/O.
- Owner or related dashboard.

Example:

~~~text
Name: serialization.payload.bytes
Type: DistributionSummary
Unit: bytes
Meaning: bytes consumed by Jackson parser
Tags: format, operation, message_type
Excludes: compressed network bytes, unless parser reads compressed stream
~~~

This documentation prevents services from reusing the same metric name while measuring different quantities.

## 83. Combining Metrics with Version and Deployment Metadata

When performance shifts, know what is running:

- application version.
- Jackson Core/Databind version.
- dataformat module version.
- JDK version.
- container/resource limits.
- mapper profile/config revision.

Version info should usually live in deployment metadata or dashboard variables rather than becoming a tag on every metric if doing so inflates cardinality.

After an upgrade, compare canary against stable under matching payload distributions and traffic profiles.

## 84. Operational Checklist

When promoting a Jackson flow to production:

- Measure deserialize and serialize separately.
- Measure input/output bytes at clear boundaries.
- Distinguish compressed and decompressed bytes.
- Track p50/p95/p99 latency.
- Track success/error counts.
- Track in-flight, queue wait, and throughput.
- Track heap, allocation, and GC pauses at the JVM level.
- Enforce body size limits at the transport layer.
- Configure version-appropriate parser constraints.
- Use streaming for large collections/files when business logic allows.
- Avoid unnecessary whole-payload buffering/copying.
- Do not measure per-request heap deltas as exact allocation.
- Do not put sensitive payloads in logs/metrics/traces.
- Avoid high-cardinality tags.
- Benchmark with JMH and load test with realistic payloads.
- Re-measure after every Jackson/JDK upgrade.
- Maintain runbooks for latency, memory, and payload growth.

## 85. Workflow for Investigating a Latency Increase

A concise, repeatable workflow:

1. Identify which metric increased: deserialize, serialize, or end-to-end.
2. Check whether payload size p50/p95/p99 changed.
3. Group by format and message type.
4. Check concurrency, queue wait, and CPU.
5. Check GC pauses, post-GC heap, and allocation rate.
6. Use traces to find a few representative slow requests.
7. Profile an equivalent synthetic payload using JFR/JMH.
8. Determine whether the cause lies in I/O, parser, databind, custom handlers, or object retention.
9. Test changes in benchmarks/load tests.
10. Roll out a canary and compare before/after metrics.

~~~text
Latency increased
    |
    v
Did payload size increase?
    | yes                    | no
    v                        v
Check schema,           Check CPU, GC,
collections, limits     queue, and mapper config
    |                        |
    +-----------+------------+
                |
                v
          Profile/JFR
                |
                v
        Confirm root cause
                |
                v
       Benchmark and canary
~~~

## 86. Practical Principles

- Measure at the exact Jackson boundary instead of labeling the whole request as serialization latency.
- Separate deserialization and serialization.
- Label sizes explicitly as compressed bytes, decompressed bytes, or UTF-8 bytes.
- Do not use `String.length()` in place of byte counts.
- Do not use `InputStream.available()` to measure total size.
- Use counting streams or transport byte counts where appropriate.
- Avoid buffering entire outputs just to get length.
- Remember payload bytes do not equal object graph size.
- Monitor p50/p95/p99 instead of averages alone.
- Use histograms with SLO-aligned buckets.
- Track heap, allocation rate, GC, and concurrency together.
- Do not measure before/after request heap deltas as exact memory allocation.
- Use JFR/profilers to find allocations and retained objects.
- Distinguish `readValue(InputStream)` from per-object streaming.
- Enforce limits on request size, decompressed size, and parser constraints.
- Apply backpressure to heavy workloads.
- Do not log sensitive payloads or emit high-cardinality tags.
- Use JMH for microbenchmarks and load tests for concurrency.
- Verify changes after upgrades using fixtures, benchmarks, and canaries.
- Document metric units, semantics, and measurement points.

Monitoring input size, latency, and memory usage reveals both the cost of individual Jackson operations and overall JVM pressure. Size indicates data volume flowing through, timers indicate processing duration, and heap/allocation/GC show runtime impact. By measuring at the right boundaries, using percentiles and histograms, capping payloads, distinguishing buffering from streaming, and profiling when needed, operations teams can pinpoint root causes rather than reacting blindly to an isolated latency or heap number.
