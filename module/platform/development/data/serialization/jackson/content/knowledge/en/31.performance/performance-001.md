# Measuring Read, Write, and Object Allocation Costs

When optimizing Jackson, measuring the time of a single `writeValueAsString()` or `readValue()` call usually does not reveal whether the system is actually fast or slow. Results can be skewed by un-warmed JIT compilation, class loading, unpopulated serializer caches, garbage collection, payload size, how inputs are generated, and accidentally including I/O or logging in the benchmark.

A useful measurement must clearly answer three questions:

1. **How long does reading (deserialization) take?** From JSON text/bytes/stream to a Java object.
2. **How long does writing (serialization) take?** From a Java object to JSON text/bytes/stream.
3. **How much memory does each operation allocate?** How many bytes/objects are created, how frequent is GC, and which components cause the allocations?

In Java, JMH is the appropriate tool for microbenchmarks because it handles warmup, measurement iterations, forks, and JVM optimizations in a controlled manner. When you need to understand allocation and GC, combine the JMH GC profiler with Java Flight Recorder (JFR) or an appropriate profiler. Afterward, verify with integration benchmarks or load tests on real application flows.

## 1. Define Exactly What to Measure

Serialization and deserialization are two different directions of work:

~~~text
Serialization:
Java object -> Jackson serializer -> JSON tokens -> String / byte[] / OutputStream

Deserialization:
String / byte[] / InputStream -> JSON parser -> Jackson deserializer -> Java object
~~~

Do not collapse both directions into a single number. A payload may serialize quickly but deserialize slowly due to constructors, collections, polymorphic type resolution, or custom deserializers. Conversely, reading may be fast while writing incurs heavy allocation due to creating a large `String` or byte buffer.

It is also necessary to distinguish the measurement scope:

| Scope | Includes | Question Answered |
|---|---|---|
| Jackson core mapping | Parser/generator and Java type mapping | How fast does Jackson itself process the payload? |
| Converting to String/byte[] | Mapping plus creating output representation | How much does the current API cost for the in-memory output? |
| Reading from/writing to stream | Mapping plus parser/generator and I/O buffering | What overhead does the application's stream usage introduce? |
| End-to-end request | Mapping, validation, business logic, network, compression, framework | What latency/throughput do users or services experience? |

A benchmark that only measures `writeValueAsString()` does not represent the time to send an HTTP response. An endpoint load test also cannot isolate Jackson's specific cost. Measure each layer to find the right place to optimize.

## 2. Why You Should Not Use a Simple System.nanoTime Loop

A hand-rolled benchmark often looks like this:

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    mapper.writeValueAsString(value);
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

This approach is easy to write, but the results are usually unreliable because:

- The JVM may be compiling code while the loop is running.
- Initial serializer/deserializer creation and caching have different costs than subsequent calls.
- Results can be optimized away if not consumed properly.
- GC may occur mid-measurement and make one iteration abnormally long.
- A single-threaded benchmark may not reflect multi-threaded load.
- There is no standard mechanism to separate warmup from measurement.
- Measuring only once makes it impossible to assess variance or stability.

`System.nanoTime()` is still useful for measuring an interval inside an application or a small controlled benchmark. However, to compare library/Jackson performance, use JMH instead of writing your own timing loop.

## 3. What Is JMH?

JMH (Java Microbenchmark Harness) is a benchmarking framework for the JVM. JMH provides:

- Warmup iterations so the JVM optimizes code before collecting results.
- Measurement iterations to gather metrics.
- Forks to run the benchmark in separate JVM processes, reducing state interference from other benchmarks.
- Throughput, average time, sample time, and single-shot modes.
- State and setup to prepare data outside the measured region.
- Blackhole/return values to prevent dead-code elimination.
- Built-in profilers, including a GC profiler.

JMH is well suited for comparing ways of invoking Jackson under controlled conditions. It does not replace load testing for production APIs, but it helps systematically identify the relative cost of each operation.

## 4. Creating a JMH Benchmark for Jackson

A benchmark should prepare the `ObjectMapper`, DTOs, and JSON input in `@Setup`, and then perform only the operation being measured inside the `@Benchmark` method.

Example DTO:

~~~java
public record OrderItem(
        long productId,
        String productName,
        int quantity,
        BigDecimal unitPrice
) {}

public record OrderEvent(
        String orderId,
        Instant createdAt,
        String customerId,
        List<OrderItem> items,
        Map<String, String> attributes
) {}
~~~

Shared state for benchmark methods:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.openjdk.jmh.annotations.*;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
public class JacksonBenchmarkState {
    ObjectMapper mapper;
    ObjectWriter writer;
    ObjectReader reader;

    OrderEvent event;
    String json;
    byte[] jsonBytes;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .build();

        writer = mapper.writerFor(OrderEvent.class);
        reader = mapper.readerFor(OrderEvent.class);

        event = new OrderEvent(
                "ORD-2026-001",
                Instant.parse("2026-11-12T10:30:00Z"),
                "CUS-100",
                List.of(
                        new OrderItem(
                                501L,
                                "Keyboard",
                                2,
                                new BigDecimal("49.90")
                        ),
                        new OrderItem(
                                502L,
                                "Mouse",
                                1,
                                new BigDecimal("19.50")
                        )
                ),
                Map.of(
                        "source", "web",
                        "campaign", "autumn"
                )
        );

        json = writer.writeValueAsString(event);
        jsonBytes = json.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

The key point is that the mapper, writer, reader, source object, and JSON input are created before measurement. If you create `new ObjectMapper()` or construct the payload inside each invocation, the benchmark will measure setup cost instead of only the operation being compared.

## 5. Measuring Serialization Time

Benchmark writing JSON as a `String`:

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class JacksonWriteBenchmark {

    @Benchmark
    public String writeString(JacksonBenchmarkState state)
            throws JsonProcessingException {
        return state.writer.writeValueAsString(state.event);
    }
}
~~~

The method returns `String` so JMH observes the result; there is no need to print to the console. If a benchmark only calls the method and discards the result, the JIT may eliminate or transform part of the work in applicable cases.

You can measure byte output:

~~~java
@Benchmark
public byte[] writeBytes(JacksonBenchmarkState state)
        throws JsonProcessingException {
    return state.writer.writeValueAsBytes(state.event);
}
~~~

These two measurements answer two different questions:

- `writeValueAsString()` creates a Java `String`.
- `writeValueAsBytes()` creates a byte representation using the encoding Jackson uses for the writer.

If the real application sends HTTP bodies as bytes, benchmarking bytes is usually closer to reality. If the application needs a `String` for further processing, benchmarking `String` is more appropriate. Do not compare the two numbers and conclude one API is always better when output representations and downstream requirements differ.

## 6. Measuring Deserialization Time

Use JSON prepared beforehand in setup:

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class JacksonReadBenchmark {

    @Benchmark
    public OrderEvent readString(JacksonBenchmarkState state)
            throws IOException {
        return state.reader.readValue(state.json);
    }

    @Benchmark
    public OrderEvent readBytes(JacksonBenchmarkState state)
            throws IOException {
        return state.reader.readValue(state.jsonBytes);
    }
}
~~~

This benchmark separates reading JSON from creating the JSON input. If you construct the `String`/`byte[]` inside the benchmark method, the measurement will include encoding or data preparation costs.

When comparing `readValue(String, ...)` and `readValue(byte[], ...)`, clearly document which form the real application receives. Byte input can avoid some `String` conversion steps, but results also depend on charset, parser, payload size, and how data arrives from the network/file.

## 7. Measuring Time with JMH Modes

`@BenchmarkMode` determines the meaning of the measurement:

| Mode | Unit / Meaning | When Appropriate |
|---|---|---|
| Throughput | Operations per unit of time | When you want to know maximum processing capacity |
| AverageTime | Average time per operation | Comparing the cost of a single read/write |
| SampleTime | Samples operation durations | Viewing latency distribution and tail behavior in the benchmark |
| SingleShotTime | Measures a single run per iteration | Investigating cold paths or rare operations |

Example measuring throughput:

~~~java
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class JacksonThroughputBenchmark {
    @Benchmark
    public OrderEvent read(JacksonBenchmarkState state)
            throws IOException {
        return state.reader.readValue(state.jsonBytes);
    }
}
~~~

Throughput and average time are not merely two ways of writing the same number. Under single-threaded load with a stable workload, they are closely related; under multi-threaded load or contention, you cannot simply take the reciprocal of one metric to deduce overall system behavior.

## 8. Warmup, Measurement, and Fork

The JVM is a runtime with a JIT compiler, class loading, inline caches, and many dynamic optimization mechanisms. First-call results are often very different from steady state.

Commonly used annotations:

~~~java
@Warmup(
        iterations = 5,
        time = 1,
        timeUnit = TimeUnit.SECONDS
)
@Measurement(
        iterations = 8,
        time = 1,
        timeUnit = TimeUnit.SECONDS
)
@Fork(3)
~~~

Meaning:

- Warmup runs the benchmark without using those iterations in the main result.
- Measurement collects metrics after warmup.
- Fork runs the benchmark across multiple separate JVM processes, helping avoid dependence on a single JVM state.

These numbers are only starting points. Heavy benchmarks may need longer iterations; very short benchmarks may need more iterations to reduce noise. Inspect stability and the error/confidence interval in the JMH output.

Do not run only one fork and conclude a small difference is significant. If two measurements differ by less than the variance across forks, you need more data or a more realistic workload.

## 9. Measuring Allocation and GC with the JMH Profiler

Fast execution time does not necessarily mean low memory cost. A serializer may run faster while creating many temporary objects, causing GC to run more frequently as traffic increases.

Run the benchmark with the GC profiler:

~~~bash
java -jar target/benchmarks.jar JacksonWriteBenchmark -prof gc
~~~

Important metrics:

| Metric | Meaning |
|---|---|
| `gc.alloc.rate` | Memory allocation rate, usually reported in MB/s |
| `gc.alloc.rate.norm` | Average bytes allocated per operation |
| `gc.count` | Number of GC cycles during the measurement window |
| `gc.time` | Total GC time recorded by the profiler |
| `gc.churn.*` | Allocation/churn across pools when provided by the profiler |

In many cases, `gc.alloc.rate.norm` is the easiest metric to compare: it answers roughly how many bytes of allocation a single serialize/deserialize creates.

Illustrative example output, not measurements from a specific application:

| Benchmark | Score | gc.alloc.rate.norm |
|---|---:|---:|
| writeString | 18.2 µs/op | 8.4 KB/op |
| writeBytes | 16.7 µs/op | 7.1 KB/op |
| readString | 21.5 µs/op | 5.8 KB/op |
| readBytes | 19.9 µs/op | 5.1 KB/op |

Do not treat illustrative table figures as performance targets. Allocation depends on DTOs, payloads, JDK, Jackson version, modules, configuration, string sizes, and benchmark design.

## 10. Why Measure Bytes/Op Instead of Just Looking at Heap After a Benchmark?

Heap usage at a single point in time does not tell you how much each operation allocated. Many objects may have been created and collected before you inspect the heap. Conversely, the heap may be large because objects are still referenced, not because the allocation rate is high.

Distinguish between:

- **Allocation rate:** the rate at which new objects/bytes are created.
- **Live set:** objects still reachable after GC.
- **Retained heap:** amount of memory held alive by an object graph.
- **GC pressure:** the degree to which allocation causes the collector to run frequently.

A benchmark with 10 KB/op running at 20,000 operations/second allocates roughly 200 MB/second before accounting for other components. This multiplication helps visualize allocation pressure, not directly predict GC pause time.

An object can be allocated heavily yet be very short-lived. Generational and modern collectors can handle such allocations fairly efficiently, but if the allocation rate is too high, CPU spent on GC can still become significant.

## 11. Measure String, byte[], and Stream Separately

An API can produce different representation layers:

~~~text
Java object
   |
   +-- writeValueAsString -> String + buffer/temporary objects
   |
   +-- writeValueAsBytes  -> byte[] + buffer/temporary objects
   |
   +-- writeValue(OutputStream) -> stream writes + internal buffers
~~~

`writeValueAsString()` must create the resulting `String`. `writeValueAsBytes()` must create the byte array. `writeValue(OutputStream, value)` writes through a stream and can avoid holding the entire output as an application-created `String`/byte array, though it still involves internal buffers and I/O costs.

Example stream benchmark:

~~~java
@State(Scope.Thread)
public class StreamWriteState {
    ObjectWriter writer;
    OrderEvent event;
    ByteArrayOutputStream output;

    @Setup(Level.Trial)
    public void setup() {
        ObjectMapper mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .build();
        writer = mapper.writerFor(OrderEvent.class);
        event = createRepresentativeEvent();
        output = new ByteArrayOutputStream(4096);
    }
}

@Benchmark
public int writeToStream(StreamWriteState state)
        throws IOException {
    state.output.reset();
    state.writer.writeValue(state.output, state.event);
    return state.output.size();
}
~~~

This example reuses one `ByteArrayOutputStream` throughout the trial and resets its contents before each write. It measures the path with a reused buffer. If production creates a new stream/buffer per request, benchmark creating it inside the method separately to include that allocation cost.

For network/file streams, measure I/O as well in integration benchmarks. Do not mix in-memory stream measurements with slow network measurements and attribute the entire difference to Jackson.

## 12. Measure ObjectMapper Creation Cost Separately from Operation Cost

`ObjectMapper` has initialization and configuration costs. The mapper also builds/caches serializers and deserializers when processing a type for the first time.

Two questions must be separated:

1. How long does the application take to initialize the mapper and how much does it allocate?
2. How long does an already configured and warmed-up mapper take per JSON?

Steady-state benchmarks should create the mapper once in `@Setup(Level.Trial)` and reuse it. If the goal is to measure startup/cold paths, create a separate benchmark and use `SingleShotTime` or a dedicated startup measurement program.

Do not create `new ObjectMapper()` per request just to "make sure it is fresh." Jackson recommends reusing a configured mapper; the mapper is thread-safe once configuration is completed before use. `ObjectReader` and `ObjectWriter` are immutable configuration objects suitable for reuse per target type or use case.

Example:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();

ObjectReader orderReader = mapper.readerFor(OrderEvent.class);
ObjectWriter orderWriter = mapper.writerFor(OrderEvent.class);
~~~

Configure the mapper once at application startup. Avoid registering modules or changing features after the mapper has started serving requests.

## 13. Serializer/Deserializer Caching Affects Measurements

Jackson caches built serializers and deserializers for types. Therefore, the first time a type is processed may include:

- Class/property introspection.
- Resolving annotations and mix-ins.
- Creating serializers/deserializers.
- Creating or looking up serializers for nested types.
- Initializing caches and auxiliary structures.

Steady-state benchmarks usually warm up these paths. If you want to measure cold start, design a different measurement, typically using a new process per sample or measuring application startup.

Do not clear caches or create a new mapper on every steady-state iteration if production uses a shared mapper. That makes the benchmark measure a different workload.

## 14. Measuring Different Read Targets: POJO, Map, and JsonNode

The same JSON can be read into different structures:

~~~java
OrderEvent event = mapper.readValue(json, OrderEvent.class);

Map<String, Object> map = mapper.readValue(
        json,
        new TypeReference<Map<String, Object>>() {}
);

JsonNode tree = mapper.readTree(json);
~~~

These targets have different allocation costs and purposes:

| Target | Typical Allocations | When Appropriate |
|---|---|---|
| POJO/record | DTO, collections, `String`, and domain objects | The application knows the schema and executes business logic |
| `Map<String, Object>` | Map, entries, lists, and scalar wrappers | Flexible data without a fixed model |
| `JsonNode` | Nodes for objects, arrays, scalars, and tree structure | Need to dynamically inspect/transform JSON |
| Streaming parser | Parser/token state and consumer-created objects | Only need partial reads or token-by-token processing |

`Map` and `JsonNode` generally require more generic intermediate structures than a specific DTO. However, there is no rule that they are always slower for every payload; custom serializers/deserializers and data structure can change the outcome. Benchmark the actual downstream work: if reading a `Map` is followed by converting it into a DTO, measure that entire pipeline.

## 15. Tree Model Can Create Many Objects

`readTree()` builds a tree of nodes. With deeply nested JSON and many fields, the tree can contain many object nodes and scalar nodes.

Example:

~~~json
{
  "order": {
    "items": [
      {"id": 1, "quantity": 2},
      {"id": 2, "quantity": 1}
    ]
  }
}
~~~

Tree model is convenient for dynamic access:

~~~java
JsonNode root = mapper.readTree(json);
int itemCount = root.path("order").path("items").size();
~~~

However, if the application only needs a known DTO, reading directly into the POJO can avoid building a generic tree and then converting it. If you only need a few fields in a large payload, a streaming parser can avoid building the entire tree.

The benchmark must include the processing the application actually needs. Comparing bare `readTree()` against `readValue()` while omitting tree traversal/DTO conversion is not a fair comparison if production always performs that step.

## 16. Streaming API When You Need to Reduce Allocation

The Jackson Streaming API lets you read tokens directly with `JsonParser` and write tokens with `JsonGenerator`, without building a full object graph or tree.

Example reading a single field:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME
                && "orderId".equals(parser.currentName())) {
            parser.nextToken();
            String orderId = parser.getValueAsString();
            processOrderId(orderId);
        }
    }
}
~~~

Streaming is useful when:

- Only a few fields in a large JSON payload are needed.
- Array elements can be processed as they are read.
- Holding the entire object graph in memory is unnecessary.
- Precise control over tokens and data flow is required.

In return, streaming code must manually manage state, nested structures, field ordering if logic depends on order, validation, and error handling. It is not automatically faster in every scenario. If you still must construct the full domain object, allocation gains may be smaller than the added complexity.

Always compare two implementations that have the same semantics and do the same amount of work.

## 17. Measure Small, Medium, and Large Payloads

Do not benchmark only a single sample JSON. Payload size and shape affect the parser, mapping, and allocation.

A workload suite should include at least:

| Workload | Characteristics | What to Observe |
|---|---|---|
| Small | A few scalar fields | Fixed per-operation overhead |
| Medium | Nested DTOs, a few collections | Typical mapping and allocation cost |
| Large | Many records/fields, large strings | Throughput, allocation rate, GC, and memory |
| Deep | Deeply nested object graph | Parser depth, object count, stack/CPU |
| Wide | Many properties at the same level | Introspection/cache and field count |
| Sparse/null-heavy | Many nulls or missing properties | Inclusion/null handling |
| Polymorphic | Multiple subtypes/discriminators | Type resolution and subtype construction |

Use representative data rather than just generating JSON with thousands of identical fields. Production payloads typically have varied distributions of string lengths, element counts, nulls, and subtypes.

## 18. Control Benchmark Data

A benchmark can be skewed if payloads are unrepresentative or simply repeat one trivial value.

Define:

- JSON size in bytes and in characters.
- Number of properties, nesting depth, and collection element counts.
- Average and maximum string length.
- Number of null/missing fields.
- Number of concrete types/subtypes.
- Number types, `BigDecimal` precision, and date/time formats.
- Ratio of valid/invalid payloads if the application handles errors.
- Mix of small/medium/large payloads matching real traffic.

If a benchmark repeats the exact same JSON, CPU caches and data caches can make results look better than workloads with varied payloads. If production handles varying payloads, use a multi-sample benchmark dataset. Sample selection/indexing cost should also be intentionally included or excluded and documented.

Do not use real sensitive data in benchmarks unless necessary. Generating synthetic data that preserves size and distribution characteristics is sufficient for most measurements.

## 19. Measuring Allocation by Target Type

You can use JMH with a fixed JSON state to compare DTO, tree, and map:

~~~java
@State(Scope.Thread)
public class ReadTargetBenchmark {
    ObjectMapper mapper;
    String json;
    byte[] bytes;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        mapper = new ObjectMapper();
        json = loadRepresentativeJson();
        bytes = json.getBytes(StandardCharsets.UTF_8);
    }

    @Benchmark
    public OrderEvent readPojo() throws IOException {
        return mapper.readValue(bytes, OrderEvent.class);
    }

    @Benchmark
    public JsonNode readTree() throws IOException {
        return mapper.readTree(bytes);
    }

    @Benchmark
    public Map<String, Object> readMap() throws IOException {
        return mapper.readValue(
                bytes,
                new TypeReference<Map<String, Object>>() {}
        );
    }
}
~~~

`loadRepresentativeJson()` here is a fixture-preparation helper in setup, not a Jackson API. In a real project, you can read a fixture once or construct the payload inside `@Setup`.

Run:

~~~bash
java -jar target/benchmarks.jar ReadTargetBenchmark -prof gc
~~~

Compare both time and bytes/op. If tree/map is faster in the parser measurement but the application must convert it onward to a DTO, add a benchmark covering the entire pipeline.

## 20. Using JFR to Find Which Objects Are Allocated

The JMH GC profiler shows overall allocation per operation. To find the specific classes causing allocations, you can use Java Flight Recorder.

Example running the application/benchmark with a recording:

~~~bash
java -XX:StartFlightRecording=filename=jackson.jfr,settings=profile,dumponexit=true -jar target/benchmarks.jar
~~~

After running, open the recording file with JDK Mission Control or the corresponding JFR tool. Depending on the JDK version and recording settings, you can inspect:

- Allocation in new TLAB.
- Allocation outside TLAB.
- Hot methods.
- CPU samples.
- Garbage collection events.
- Object allocation samples and stack traces.

Classes that may appear in a profile depending on workload include: `byte[]`, `char[]`, `String`, collection implementations, `LinkedHashMap`, `ArrayList`, Jackson node classes, DTOs, and internal buffers. These are only examples of allocations you might encounter; the actual profile determines the hotspots.

JFR allocation sampling is sampling-based and does not always record every individual object allocation. Use it to guide investigation, then cross-check with `gc.alloc.rate.norm` and controlled benchmarks.

## 21. Analyzing GC and Heap

If the allocation rate is high, check whether GC actually affects latency/throughput. Questions to answer:

- How many GC cycles occur during measurement?
- Are there long pauses coinciding with latency spikes?
- Is there very high young-generation churn?
- Do objects live long and get promoted?
- Are objects retained because caches or queues hold references?
- Does increasing throughput cause the allocation rate to grow too fast?

Do not look only at total heap or a single GC cycle to draw conclusions. A short benchmark may not generate enough pressure to expose production issues. For long-running workloads, run long enough and keep JVM flags, heap size, GC, and CPU aligned with the target environment.

Do not call `System.gc()` between iterations to "clean up" a benchmark. That alters the workload and can make measurements unrepresentative.

## 22. Measuring ObjectMapper, ObjectReader, and ObjectWriter Costs

Mapper reuse is a critical performance decision. Compare two separate scenarios:

**Steady-state reuse:**

~~~java
@State(Scope.Benchmark)
public class ReusedMapperState {
    ObjectMapper mapper;
    ObjectReader reader;
    String json;

    @Setup(Level.Trial)
    public void setup() throws JsonProcessingException {
        mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .build();
        reader = mapper.readerFor(OrderEvent.class);
        json = mapper.writeValueAsString(createRepresentativeEvent());
    }
}

public class MapperReuseBenchmark {
    @Benchmark
    public OrderEvent read(ReusedMapperState state) throws IOException {
        return state.reader.readValue(state.json);
    }

    @Benchmark
    public OrderEvent readWithNewMapper(ReusedMapperState state)
            throws IOException {
        ObjectMapper mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .build();
        return mapper.readValue(state.json, OrderEvent.class);
    }
}
~~~

`createRepresentativeEvent()` is a benchmark fixture builder called only in setup; the read is measured in `read()`. `readWithNewMapper` intentionally includes mapper creation cost to contrast the anti-pattern.
A benchmark that creates a new mapper can be useful for quantifying the anti-pattern or initialization cost, but should not represent an application designed to share a mapper.

In normal applications, create the mapper once, register modules/features before use, and reuse it. You can create `ObjectReader`/`ObjectWriter` instances for specific types or configurations and reuse them.

## 23. Configuration Factors That Can Change Measurements

For fair comparisons, keep configuration consistent across benchmarks:

- Same Jackson version and JDK.
- Same modules, mix-ins, and custom serializers/deserializers.
- Same property naming strategy.
- Same date/time format and timezone behavior.
- Same polymorphic type configuration.
- Same inclusion and null policy.
- Same pretty printing or compact output.
- Same sorting/order requirements.
- Same target Java types and validation steps.

Pretty printing, property sorting, custom date formatters, or polymorphic resolution can alter CPU and allocation. If production enables those features, the benchmark must enable them accordingly.

Do not compare a minimal mapper against a production mapper with many modules and attribute the entire difference to Jackson core.

## 24. Measuring Multi-Threading and Throughput

JMH can run benchmarks with multiple threads:

~~~java
@Threads(4)
@Benchmark
public OrderEvent read(JacksonBenchmarkState state)
        throws IOException {
    return state.reader.readValue(state.jsonBytes);
}
~~~

Or select thread count via runtime arguments. With a configured and reused mapper, Jackson supports concurrent reads/writes according to the mapper's thread-safe design once configuration is complete.

However, multi-threaded benchmarks are also affected by:

- Physical/logical core count.
- CPU frequency scaling and thermal throttling.
- Memory bandwidth.
- GC concurrency.
- Shared state or locks added by the benchmark itself.
- Whether source objects are concurrently mutated by multiple threads.

Use `@State(Scope.Thread)` when each thread needs its own input/output. Use `Scope.Benchmark` only when state is genuinely shared safely and you want to simulate a shared mapper. Never let multiple threads concurrently mutate a DTO being serialized.

Measuring throughput across multiple thread counts helps detect saturation points. Throughput does not scale linearly forever with thread count; if allocation or memory bandwidth becomes the bottleneck, adding threads may not help.

## 25. Measuring Latency and Tail Latency

Average time can hide abnormally slow operations. JMH `SampleTime` samples durations and reports percentiles in output, which is useful for micro-level benchmarks:

~~~java
@BenchmarkMode(Mode.SampleTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 10)
@Fork(3)
public class JacksonLatencyBenchmark {
    @Benchmark
    public OrderEvent read(JacksonBenchmarkState state)
            throws IOException {
        return state.reader.readValue(state.jsonBytes);
    }
}
~~~

When you need HTTP request p95/p99, use load testing or application-level telemetry. JMH measures methods in a harness; it does not automatically simulate production queueing, networking, connection pools, thread pools, and backpressure.

To compare tail latency meaningfully, use the same request mix, concurrency, warmup, and run duration. Monitor throughput, error rate, CPU, allocation, and GC together.

## 26. Measuring Parser/Generator Separately from Mapping

If you need to know parser/generator cost compared to object mapping, create a separate benchmark for the streaming API.

Example reading and scanning tokens:

~~~java
@Benchmark
public int scanTokens(JacksonBenchmarkState state)
        throws IOException {
    int fields = 0;

    try (JsonParser parser = state.mapper.getFactory()
            .createParser(state.jsonBytes)) {
        while (parser.nextToken() != null) {
            if (parser.currentToken() == JsonToken.FIELD_NAME) {
                fields++;
            }
        }
    }

    return fields;
}
~~~

This benchmark does not construct `OrderEvent`; it measures parsing/scanning tokens. Comparing it with `readValue` can indicate the additional cost of databinding, but the two methods perform different amounts of work. Do not call the difference exact pure overhead if the parser scan and POJO mapping do not execute the same logic.

Similarly, you can measure `JsonGenerator` writing tokens manually versus a bean serializer. In doing so, ensure both produce the exact same JSON contract, including nulls, number formatting, escaping, and field order if field order is a requirement.

## 27. Do Not Let I/O, Logging, or Setup Dominate the Measurement

Common benchmark mistakes:

- Writing JSON to disk/network when the goal is only mapping.
- Printing JSON to the console in every operation.
- Reading fixtures from disk on every invocation even though production already has the payload in memory.
- Creating source DTOs and collections inside the serialize method.
- Creating an `ObjectMapper` per operation while comparing against a warmed mapper.
- Converting `String` to `byte[]` in one benchmark while omitting that step in another.
- Benchmarking only tiny payloads when production sends large payloads.
- Sharing a mutable object and modifying it from multiple threads.
- Running benchmarks alongside builds, antivirus scans, or heavy CPU tasks.

If you need to measure I/O, measure it separately or design an intentional integration benchmark. Document clearly which setup lies outside the measurement and which is included in the operation.

## 28. Reading JMH Results Properly

JMH typically reports score, error/confidence interval, and unit. Illustrative example:

~~~text
Benchmark                 Mode  Cnt   Score   Error  Units
writeString               avgt   24  18.20 ± 0.60  us/op
readBytes                 avgt   24  19.90 ± 0.70  us/op
~~~

Reading the results:

- Mode: measurement type, e.g., `avgt` is average time.
- Cnt: number of measurement samples/iterations aggregated in the output.
- Score: average result in the specified unit.
- Error: error margin reported according to JMH's aggregation.
- Units: units such as `us/op`, `ops/s`.

When comparing, inspect both score and error. If two benchmarks have significantly overlapping error margins, a small difference may not justify choosing a different implementation.

Do not cherry-pick the fastest run. Report results alongside JDK, Jackson version, CPU, OS, GC, heap flags, payload size, thread count, and execution command.

## 29. Calculating Allocation Rate from Bytes/Op and Throughput

If a benchmark shows:

- Average allocation: 6 KB/op.
- Throughput: 15,000 op/s.

Approximate allocation rate:

~~~text
6 KB/op × 15,000 op/s = 90,000 KB/s ≈ 87.9 MiB/s
~~~

This is the amount of memory allocated over time, not the live heap size. If throughput doubles while bytes/op stays unchanged, the allocation rate also roughly doubles.

General formula:

~~~text
allocation_rate ≈ allocated_bytes_per_operation × operations_per_second
~~~

Use consistent byte and second units when calculating. The result helps estimate allocation pressure at expected load, though actual GC time depends on the collector, heap, object lifetimes, CPU, and load distribution.

## 30. Comparing Streaming, Tree, and Databinding Fairly

A good comparison must accomplish the same business goal. For example, if the goal is to extract `orderId` and total item count:

- POJO: deserialize the full `OrderEvent`, then read the two fields.
- Tree: `readTree`, then access the two nodes.
- Streaming: scan tokens and extract only the required fields.

Do not compare `readTree()` alone against `readValue()` if afterward one side must traverse the tree while the other does not need that step.

If the goal is to construct the entire domain object, the streaming implementation must build an equivalent object graph and perform the same validation as the POJO path. Otherwise, the results simply reflect different amounts of work.

## 31. Benchmarking Custom Serializers/Deserializers

A custom serializer can increase or decrease allocation depending on how it is implemented. For example, a serializer that builds an intermediate string:

~~~java
gen.writeString(value.getCurrency() + " " + value.getAmount());
~~~

may allocate a new `String`. Writing tokens/fields directly can avoid some intermediate `String` objects:

~~~java
gen.writeStartObject();
gen.writeStringField("currency", value.getCurrency());
gen.writeNumberField("amount", value.getAmount());
gen.writeEndObject();
~~~

These are only examples of two different shapes, not equivalent outputs. To compare performance, keep the JSON contract identical and change only the implementation.

For deserializers, measure token parsing, object creation, number/date/string parsing, validation, enum/subtype lookup, and collection/nested-object creation separately. Never remove validation from one implementation just to make it measure faster if production requires that validation.

## 32. Validating Results with Integration Benchmarks

After microbenchmarking, confirm the gains in a production-like flow:

1. Use the application's actual mapper bean and modules.
2. Use a payload distribution close to real traffic.
3. Measure request throughput, latency, and error rate.
4. Monitor CPU, allocation, GC, and memory.
5. Verify response bytes and semantics remain unchanged.
6. Run with concurrency and resource limits similar to the deployment environment.

An optimization that makes `writeValueAsBytes()` 10% faster may not speed up an endpoint if the database/network dominates request time. Conversely, reducing allocation/op by 20% can be very valuable when an endpoint is called tens of thousands of times per second.

## 33. Common Performance Measurement Pitfalls

| Symptom | Cause | How to Improve |
|---|---|---|
| First run slow, later runs fast | Class loading, JIT, and caches not warmed up | Use JMH warmup and forks |
| High variance in results | Short iterations, GC, CPU contention | Increase duration, use separate forks, reduce background tasks |
| Abnormally fast measurements | Result not consumed or dead-code elimination | Return result or use `Blackhole` |
| Write benchmark fast but API still slow | Measuring in-memory `String`, production uses network/stream | Add integration benchmarks |
| Heap does not grow but GC runs often | Temporary objects created and collected rapidly | Measure bytes/op and allocation rate |
| Map/tree consumes a lot of memory | Generic structures and many nodes/entries created | Compare DTO or streaming as needed |
| New mapper much slower | Including initialization/cache cost | Separate startup benchmark from steady-state |
| Multi-threading does not increase throughput | CPU, memory bandwidth, GC, or shared state saturated | Measure across thread counts and profile |
| Two implementations differ in speed and output | Non-equivalent workloads/semantics | Compare identical contracts and validation |
| Results not reproducible | Different JDK/Jackson/config/flags | Record environment and pin dependencies |

## 34. Workflow for Measuring a Jackson Change

When changing serializers, modules, configuration, or target types, follow this process:

1. Define the question: latency, throughput, allocation/op, or cold start.
2. Choose the scope: pure mapping, `String`/byte, stream, or end-to-end.
3. Prepare representative payloads and fixed fixtures.
4. Create JMH state; initialize mapper, reader, writer, and inputs outside measurement.
5. Separate read benchmarks and write benchmarks.
6. Run warmup, measurement, and multiple forks.
7. Run the GC profiler to collect bytes/op and GC metrics.
8. If needed, use JFR to locate classes/methods causing allocations or CPU hotspots.
9. Compare output semantics and validation across implementations.
10. Run integration/load tests before deciding an optimization benefits production.

Keep benchmark results in the repository or CI artifacts together with environment metadata. Do not set overly tight absolute thresholds across arbitrary build machines if hardware and runtime are not fixed; use benchmark regression trends on stable runners instead.

## 35. Key Takeaways

Measuring Jackson performance requires separating read time, write time, and allocation cost. Use JMH to control warmup, measurement, forks, and dead-code elimination. Prepare the mapper, DTOs, and JSON in setup; benchmark `String`, `byte[]`, and stream separately according to the exact representation your application uses.

Use `-prof gc` to inspect allocation bytes/op, allocation rate, and GC. Use JFR when you need to find the classes or stack traces allocating objects. Compare POJO, `Map`, `JsonNode`, and streaming only when they perform the same amount of work. Reuse a configured `ObjectMapper`, and benchmark startup/cold paths separately if that is a concern.

Microbenchmarks explain Jackson's cost; integration benchmarks and load tests show how those gains affect real requests. Always keep payloads, mapper configuration, JDK, Jackson version, thread count, and execution environment consistent when comparing.
