# Keeping Configurations and Data Types Representative When Measuring Performance

Measuring serialization performance is only meaningful when the benchmark accurately simulates the work the application actually performs. If a benchmark uses an overly simple DTO, a tiny payload, or a mapper instantiated on every call, the results can lead to wrong decisions about Jackson, JSON/Smile/CBOR formats, or mapper configuration.

A reliable measurement must keep two things realistic and stable: **serialization configuration** and **representative data types**. Configuration covers the mapper, modules, annotations, naming strategy, serializers/deserializers, features, and parser/generator creation. Representative data types cover DTOs, nested objects, collections, maps, numeric/date-time types, binary values, and a realistic production size distribution.

This lesson explains how to build repeatable benchmarks, measure with JMH, prepare fixtures outside the measured region, compare mappers on identical workloads, separate parse/bind/encode/transport costs, and read results alongside allocation/GC rather than staring at a single ops/second figure.

## 1. A Benchmark Must Answer a Specific Question

Before writing a benchmark, define the technical decision it needs to support. For example:

- Is JSON or Smile/CBOR more suitable for event messages?
- Is reading from a byte array faster than reading from a `String` in the current flow?
- Does a custom serializer introduce significant overhead?
- Does using a `record` vs. a mutable bean affect mapping?
- Does reusing `ObjectReader`/`ObjectWriter` change costs?
- Where do payloads with large nested collections cause allocations?
- Does upgrading Jackson alter throughput or allocation?

Each question requires a matching workload. To compare formats, use the same logical data and the same input/output handling. To compare DTO styles, keep format, mapper features, and payload distribution identical.

Do not bundle multiple changes into one benchmark and then try to deduce causality. For instance, switching JSON to CBOR, switching a mutable DTO to a `record`, enabling a custom serializer, and altering payload size all at once makes it impossible to tell which factor caused the difference.

A good benchmark varies one intentional variable, holds the remaining variables constant, and records exact measurement conditions.

## 2. Two Elements Must Be Representative: Configuration and Data Types

### 2.1. Serialization Configuration

Real-world configuration can include:

- Exact versions of Jackson Core, Databind, Annotations, and modules.
- Specific `ObjectMapper` and `JsonFactory`.
- `JavaTimeModule` or other datatype modules.
- Naming strategies and visibility settings.
- `SerializationFeature`, `DeserializationFeature`, and `MapperFeature`.
- Null handling, inclusion, and coercion rules.
- Custom serializers/deserializers and key serializers.
- Polymorphic typing, subtype resolvers, and type metadata.
- `StreamReadConstraints`/`StreamWriteConstraints` if used by the application.
- `ObjectReader`/`ObjectWriter` or the mapper call pattern used in production.
- Data path: `String`, byte array, `InputStream`, `OutputStream`, or direct parser/generator.

If production uses a Spring Boot auto-configured mapper with many modules and mix-ins, benchmarking a bare `ObjectMapper` may not reflect real cost. Conversely, adding modules to a benchmark that production never uses also makes results unrepresentative.

### 2.2. Data Types and Payload Distribution

A realistic DTO rarely contains only a few `String` fields. It may contain:

- Multi-level nested objects.
- `List`/`Set` collections with varying element counts.
- `Map` structures with many keys/values.
- `BigDecimal`, `BigInteger`, and large integers.
- `Instant`, `LocalDate`, `OffsetDateTime`.
- Enums and polymorphic subtypes.
- `byte[]` or binary contents.
- Null fields, missing fields, and fields with defaults.
- Short strings, long strings, repeated strings, or high-cardinality strings.
- Custom value objects such as `Money`, `EmailAddress`, or `CustomerId`.

Representative data types do not require copying raw sensitive production data. Anonymized fixtures or synthetic data matching real distributions work well.

## 3. Avoid Overly Simple DTO Benchmarks

An overly trivial example:

```java
public record Person(String name, int age) {}
```

and payload:

```json
{
  "name": "An",
  "age": 28
}
```

may be helpful to confirm the benchmark harness works, but is insufficient to draw conclusions about a system with large events, nested objects, lists, and custom types.

Example of a model closer to a business message:

```java
public record OrderEvent(
    String eventId,
    Instant occurredAt,
    CustomerSnapshot customer,
    List<LineItem> items,
    Map<String, String> attributes,
    BigDecimal total,
    byte[] attachment
) {}

public record CustomerSnapshot(
    String customerId,
    String displayName,
    String email,
    CustomerTier tier
) {}

public record LineItem(
    String sku,
    int quantity,
    BigDecimal unitPrice,
    List<String> labels
) {}

public enum CustomerTier {
    STANDARD,
    PREMIUM,
    ENTERPRISE
}
```

This model exercises diverse Databind paths: constructor/record binding, nested objects, collections, maps, enums, decimals, Java Time, and binary data.

Not every benchmark needs one huge model. Maintain multiple profiles: common small payloads, representative medium payloads, and large payloads near practical limits.

## 4. Keep Mapper Configuration Fixed Throughout Measurement

`ObjectMapper` is designed for reuse after configuration completes. Jackson caches serializers/deserializers and type metadata. Creating a fresh mapper on every benchmark call injects initialization cost and bypasses the cache benefits production normally gets.

Example unsuitable for measuring regular read/write cost:

```java
@Benchmark
public byte[] serializeBad() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.writeValueAsBytes(event);
}
```

This benchmark measures mapper creation, factory initialization, default configuration, and serialization combined. It answers a question about cold setup, not steady-state serialization cost.

A better pattern:

```java
@State(Scope.Thread)
public class MapperState {

    private ObjectMapper mapper;
    private OrderEvent event;

    @Setup(Level.Trial)
    public void setup() {
        mapper = createProductionLikeMapper();
        event = createRepresentativeEvent();
    }

    @Benchmark
    public byte[] serialize() throws Exception {
        return mapper.writeValueAsBytes(event);
    }
}
```

The mapper is created once during trial setup. The benchmark method performs only the work under measurement.

If you want to measure mapper initialization cost, write a dedicated benchmark with an explicit name and goal. Never mix startup benchmarks with throughput benchmarks.

## 5. Configuration Must Mirror Production

Example mapper with Java Time module, naming strategy, and features:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

If production uses a custom serializer for `Money` or `@JsonTypeInfo` for event subtypes, the benchmark must include them too. If production uses mix-ins, visibility overrides, or null policies, keep them.

Do not add modules just because you want to "test Jackson with everything." Every module can change selected serializers, startup metadata, or type handling. Configuration must be documented as part of the results.

When comparing two Jackson versions:

1. Keep the exact same DTOs and fixtures.
2. Keep equivalent features and modules.
3. Keep the same JDK, JVM options, and hardware.
4. Change only the library version under evaluation.
5. Verify output/semantic correctness before comparing speed.

If the new version alters behavior or APIs, document those differences. Do not force legacy settings onto a new version in a way that makes the two mappers non-equivalent.

## 6. Keep Type Resolution Identical

When benchmarking a DTO, use the exact target type in both setup and the timed method.

Example reading a generic list:

```java
List<OrderEvent> events = mapper.readValue(
    jsonBytes,
    new TypeReference<List<OrderEvent>>() {}
);
```

If production uses `JavaType`, the benchmark should construct the matching type and explicitly decide whether `JavaType` construction lies inside or outside the measured region.

You can pre-construct it:

```java
JavaType eventListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, OrderEvent.class);
```

and reuse it:

```java
List<OrderEvent> events =
    mapper.readValue(jsonBytes, eventListType);
```

These two approaches can have different costs if type construction occurs on every call. Do not benchmark pre-built types against per-call type construction without clearly stating they are different workloads.

Similarly, if production uses a pre-created `ObjectReader`:

```java
ObjectReader eventReader = mapper.readerFor(OrderEvent.class);
```

the benchmark should measure that reader. If production calls `mapper.readValue(bytes, OrderEvent.class)`, measure that exact path. Choose the API matching production rather than assuming one API is always faster.

## 7. Prepare Data Outside the Measured Region

Constructing fixtures costs time and allocations. If the goal is measuring deserialization, do not generate JSON inside the benchmark method before parsing; if the goal is measuring serialization, do not construct the object graph inside the measured region.

Prepare beforehand in `@Setup(Level.Trial)`:

```java
@Setup(Level.Trial)
public void setup() throws Exception {
    mapper = createProductionLikeMapper();
    event = createRepresentativeEvent();

    jsonBytes = mapper.writeValueAsBytes(event);
}
```

Then the read benchmark:

```java
@Benchmark
public OrderEvent readJson() throws Exception {
    return mapper.readValue(jsonBytes, OrderEvent.class);
}
```

Write benchmark:

```java
@Benchmark
public byte[] writeJson() throws Exception {
    return mapper.writeValueAsBytes(event);
}
```

The two benchmarks have distinct measured scopes:

- Read benchmark includes parser creation, token reading, object binding, and object-graph allocation.
- Write benchmark includes serializer, generator, buffering, and output byte creation.
- Neither includes setup fixture construction.

If production must load data from disk, read from a socket, or decompress before parsing, build a separate end-to-end benchmark for the entire pipeline. Name it clearly so parser-only numbers are not confused with transport-plus-parser numbers.

## 8. Use JMH Instead of Hand-Rolled `nanoTime` Loops

JMH (Java Microbenchmark Harness) addresses many pitfalls of JVM microbenchmarking:

- Warmup so the JIT compiles hot code.
- Multiple measurement iterations.
- JVM forks to reduce state carryover from prior runs.
- Coordinating benchmark methods and preventing certain dead-code optimizations.
- Providing modes for throughput, average time, and sample time.
- Supporting profilers for allocation and GC.

A hand-rolled loop:

```java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    mapper.writeValueAsBytes(event);
}

long elapsed = System.nanoTime() - start;
```

can be skewed by JIT, GC, dead-code elimination, warmup, CPU frequency scaling, background processes, and iteration count choice. `System.nanoTime()` is suitable for simple timing inside an application, not as a solid basis for JVM microbenchmark conclusions.

JMH does not eliminate all error. It gives a more controlled methodology; the author must still choose the right workload, state, mode, and environment.

## 9. Basic JMH Benchmark Configuration

Example benchmark class:

```java
import org.openjdk.jmh.annotations.*;

import java.util.concurrent.TimeUnit;

@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@State(Scope.Thread)
public class JacksonFormatBenchmark {

    // Mapper, fixtures, and benchmark methods
}
```

Meaning:

| Annotation | Purpose |
| --- | --- |
| `@BenchmarkMode(Mode.Throughput)` | Measures operations completed per unit of time |
| `@OutputTimeUnit(TimeUnit.SECONDS)` | Displays throughput per second |
| `@Warmup` | Lets JVM and JIT stabilize before collecting results |
| `@Measurement` | Number of iterations used for measurement |
| `@Fork(3)` | Runs multiple independent JVM forks |
| `@State(Scope.Thread)` | Each benchmark thread gets its own state |

These warmup/measurement/fork counts are starting points, not constants for every project. Longer benchmarks may need more iterations; very fast operations may need sufficient measurement duration.

Never run benchmarks inside an IDE while debugging or while heavy workloads compete for CPU. Run on a quiet machine, record JDK/JVM options, and hold conditions constant across comparisons.

## 10. Example Benchmarking JSON, Smile, and CBOR on the Same Data

To compare formats, prepare three mappers and three payloads from the exact same object. Example skeleton:

```java
@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class FormatBenchmark {

    private ObjectMapper jsonMapper;
    private ObjectMapper smileMapper;
    private ObjectMapper cborMapper;

    private OrderEvent event;

    private byte[] jsonBytes;
    private byte[] smileBytes;
    private byte[] cborBytes;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        jsonMapper = createJsonMapper();
        smileMapper = createSmileMapper();
        cborMapper = createCborMapper();

        event = createRepresentativeEvent();

        jsonBytes = jsonMapper.writeValueAsBytes(event);
        smileBytes = smileMapper.writeValueAsBytes(event);
        cborBytes = cborMapper.writeValueAsBytes(event);

        verifyEquivalentPayloads();
    }

    @Benchmark
    public OrderEvent readJson() throws Exception {
        return jsonMapper.readValue(jsonBytes, OrderEvent.class);
    }

    @Benchmark
    public OrderEvent readSmile() throws Exception {
        return smileMapper.readValue(smileBytes, OrderEvent.class);
    }

    @Benchmark
    public OrderEvent readCbor() throws Exception {
        return cborMapper.readValue(cborBytes, OrderEvent.class);
    }

    @Benchmark
    public byte[] writeJson() throws Exception {
        return jsonMapper.writeValueAsBytes(event);
    }

    @Benchmark
    public byte[] writeSmile() throws Exception {
        return smileMapper.writeValueAsBytes(event);
    }

    @Benchmark
    public byte[] writeCbor() throws Exception {
        return cborMapper.writeValueAsBytes(event);
    }
}
```

Key points:

- The exact same logical object is used across all three formats.
- Read fixtures are prepared before measurement begins.
- Mappers are created and configured in setup.
- Reads and writes are separate benchmark methods.
- Returned results are consumed by JMH to prevent code elimination.
- `verifyEquivalentPayloads()` runs outside the measured region to confirm all formats produce equivalent business data.

This is a skeleton for structuring benchmarks; helpers creating mappers, fixtures, and comparisons should be written to match your application's actual models.

## 11. Do Not Accidentally Measure Mapper Creation

If you want to measure startup, write a separate benchmark:

```java
@State(Scope.Thread)
public class MapperStartupBenchmark {

    @Benchmark
    public ObjectMapper createMapper() {
        return createProductionLikeMapper();
    }
}
```

This benchmark answers the cost of creating a mapper. It does not substitute for steady-state serialization/deserialization benchmarks.

In production, mappers are normally created once at startup and reused. If every request builds a new mapper, that is likely a design or dependency-injection issue. Never take startup benchmark numbers and claim Jackson serialization is slow.

## 12. Keep Payload Distribution Representative

A single payload cannot represent a workload spanning diverse sizes. Split profiles based on real data, for example:

| Profile | Illustrative Characteristics | Goal |
| --- | --- | --- |
| SMALL | Few fields, short lists, minimal nesting | Common everyday requests |
| MEDIUM | Multiple nested objects, moderate lists/maps | Typical workload |
| LARGE | Large collections, long strings/binary, deeper graphs | Large yet valid payloads |

You can use `@Param`:

```java
@Param({"SMALL", "MEDIUM", "LARGE"})
public String profile;
```

In setup, construct the corresponding fixture. Record exact item counts, string lengths, byte array sizes, and nesting levels so results remain reproducible.

If production has a distribution like 80% small, 18% medium, and 2% large, report each profile individually and add a weighted mixed workload approximating reality. Never take a simple arithmetic mean of throughputs across profiles if their real frequencies differ.

### 12.1. Synthetic Data Must Preserve Structure Distribution, Not Just Total Size

Two payloads with the exact same byte count can behave very differently:

- One huge string vs. thousands of short strings.
- One huge list vs. many nested objects.
- Repeated field names vs. high-cardinality field names.
- Binary payloads vs. Base64 text.
- An object full of nulls vs. an object with populated fields.
- A small map with complex keys vs. typical string-key maps.

If synthetic data matches total byte count while ignoring shape, benchmarks may be unrepresentative.

## 13. Data Types to Include in Workloads

Select types based on your application, though the following categories are often worth considering:

| Category | Examples | Costs to Observe |
| --- | --- | --- |
| Scalar | `String`, `int`, `boolean` | Token parsing, conversion |
| Decimal | `BigDecimal`, `BigInteger` | Number parsing, precision, allocation |
| Date/time | `Instant`, `LocalDate`, `OffsetDateTime` | Module lookup, parse/format |
| Enum | Enum codes, custom creators | String matching and lookup |
| Nested bean | `Customer`, `Address` | Object creation, property binding |
| Collection | `List`, `Set` | Item count, container allocation |
| Map | `Map<String, Value>` | Key parsing and map insertion |
| Binary | `byte[]` | Binary tokens or Base64 conversion |
| Polymorphic | Base type + subtypes | Type ID lookup and subtype creation |
| Custom value object | `Money`, `Identifier` | Custom serializer/deserializer |

Not every benchmark needs all of them. Include only types present in your target workload and note what is omitted.

## 14. Keep Nulls, Missing Fields, and Defaults Like Production

Null handling can affect both timing and semantics. A payload where every field is populated will not represent a system with many optional properties.

Determine proportions of:

- Always-present properties.
- Missing properties.
- Explicit `null` properties.
- Default-valued properties like `false`, `0`, or empty strings.
- Empty collections vs. `null` collections.

For read benchmarks, craft fixtures matching those distributions. For write benchmarks, build object graphs matching those null ratios.

Do not swap `null`s for empty strings just to simplify benchmark setup. Doing so can alter serializer branches and output sizes.

If you want to isolate a null-heavy edge case, name the benchmark explicitly instead of folding it into the average workload.

## 15. Retain Custom Serializers/Deserializers Used in Production

If production has:

```java
@JsonSerialize(using = MoneySerializer.class)
@JsonDeserialize(using = MoneyDeserializer.class)
private Money total;
```

then a benchmark omitting those annotations/modules measures a different workload.

Custom serializers can add:

- Null checks.
- Scale or currency conversions.
- Nested object writes.
- Temporary string creation.
- Multi-field parsing.
- Context or property-annotation lookups.

If custom code is part of the real data path, keep it in the benchmark. If the goal is measuring the custom serializer's overhead, build a controlled pair:

1. Mapper using default serializer or equivalent DTO.
2. Mapper using custom serializer.
3. Identical fixtures and identical contract.
4. Equivalent output verified prior to comparison.

Never include a custom serializer on only one side when claiming a general JSON vs. CBOR/Smile comparison.

## 16. Polymorphism and Generic Type Resolution

Some systems accept multiple subtypes through a base type:

```java
public sealed interface DomainEvent
    permits CustomerCreated, CustomerUpdated {
}

public record CustomerCreated(String customerId)
    implements DomainEvent {}

public record CustomerUpdated(String customerId, String name)
    implements DomainEvent {}
```

If production uses `@JsonTypeInfo`, subtype resolvers, or controlled default typing, benchmarks must keep those settings. Type ID lookup and construction can matter significantly.

For generic types, preserve exact `JavaType` or `TypeReference`. Reading raw `List.class` and casting afterward is not equivalent to deserializing `List<OrderEvent>` directly; it can produce nested `Map`/`List` instances instead of target objects.

If the application has multiple subtypes, match production subtype distributions. Benchmarking a single subtype misses real lookup and dispatch distribution costs.

## 17. Distinguish `byte[]`, `String`, and `InputStream`

The input/output path can shift results noticeably:

| Read Path | Work Included in Benchmark |
| --- | --- |
| `readValue(String, Type)` | Parser from `String`/character source and databinding |
| `readValue(byte[], Type)` | Parser from bytes and databinding |
| `readValue(InputStream, Type)` | Stream reads, parser, and databinding |
| Direct parser tokens | Token parsing, not necessarily object graph creation |
| `readTree(...)` | Parsing into tree nodes instead of DTO |

For JSON, reading from `String` can bypass byte-to-character decoding if upstream already produced a `String`. Yet production might receive request bodies as bytes/streams; benchmarks must follow the real path.

Likewise, `writeValueAsString` and `writeValueAsBytes` carry different output costs. Binary formats should use bytes or streams. Never compare JSON `String` output against Smile `byte[]` output and blame the serializer for the entire gap.

If you want to measure UTF-8 encoding, benchmark `String`-to-bytes conversion separately. If you want to measure the full HTTP path, measure request bytes to response bytes in a dedicated integration/load test.

## 18. Separate Parse-Only, Databind, and End-to-End

A read benchmark via `ObjectMapper.readValue` combines parser and Databind. To isolate bottlenecks, split:

1. **Token parsing**: create `JsonParser` and walk tokens.
2. **Tree binding**: read into `JsonNode`.
3. **POJO binding**: read into DTO.
4. **Custom mapping**: run specialized serializers/deserializers.
5. **Transport path**: receive bytes, decompress, parse, validate, and process.

Similarly for write:

1. Emit tokens with a direct generator.
2. Serialize POJO with Databind.
3. Serialize to byte buffer.
4. Write to stream/file.
5. Compress or frame message.

Never use parse-only numbers to claim an entire API is faster. Parse-only excludes object instantiation, validation, or transport, which may dominate production time.

## 19. Prevent Optimization Away or No-Op Benchmarks

Benchmarks must genuinely consume results.

Bad example:

```java
@Benchmark
public void readButIgnore() throws Exception {
    mapper.readValue(jsonBytes, OrderEvent.class);
}
```

JMH provides support for benchmark methods, though returning the result or passing multiple outputs to `Blackhole` is better:

```java
@Benchmark
public OrderEvent read() throws Exception {
    return mapper.readValue(jsonBytes, OrderEvent.class);
}
```

For benchmarks with multiple outputs:

```java
@Benchmark
public void readMany(Blackhole blackhole) throws Exception {
    for (byte[] payload : payloads) {
        blackhole.consume(
            mapper.readValue(payload, OrderEvent.class)
        );
    }
}
```

Do not wrap large manual loops inside benchmarks without reason. JMH already loops benchmark methods; batch benchmarks are only appropriate when production truly processes batches and invocation overhead should reflect that.

## 20. Warmup, Measurement, and Forks

The JVM uses a JIT compiler, profiling, and runtime optimizations. Early invocations do not represent steady state.

- Warmup lets the JVM execute class loading, profiling, and compilation.
- Measurement collects data after warmup.
- Forks run the benchmark in separate JVMs to limit state contamination.
- Multiple iterations reveal variance.

A single few-millisecond run is never enough evidence to draw conclusions.

If the application cares about startup latency or cold paths, measure them separately with an appropriate benchmark, such as single-shot or integration startup measurement. Never try to use a steady-state warmup suite to answer cold-start questions.

## 21. Measure Allocation and GC, Not Just Throughput

Serialization often creates many temporary objects: parsers, token buffers, `String`s, collections, DTOs, and output byte arrays. Two setups with nearly identical throughput can still have vastly different allocation rates.

Run JMH with the GC profiler:

```bash
java -jar target/benchmarks.jar FormatBenchmark -prof gc
```

Key metrics:

- `gc.alloc.rate`: allocation rate.
- `gc.alloc.rate.norm`: average bytes allocated per operation.
- `gc.count`: GC count during measurement.
- `gc.time`: total GC time.

If one format slightly reduces serialization time yet allocates substantially more, under concurrent load it can raise GC pressure and tail latency.

The JMH GC profiler reveals benchmark allocation/GC. It does not replace profiling production applications, where heap size, concurrency, request mix, and pause behavior may differ.

## 22. Measure Throughput, Latency, and Size Separately

Different metrics answer different questions:

| Metric | Meaning |
| --- | --- |
| Throughput | Operations completed per second |
| Average time | Mean duration of one operation |
| Sample time | Sampled latency distribution, providing percentiles |
| Allocation/op | Average memory allocated per operation |
| Output bytes | Serialized payload size |
| CPU utilization | CPU consumed during workload |
| End-to-end latency | Total time end-to-end in a real system |

Never infer smaller payloads from higher throughput. Measure output size separately:

```java
int jsonSize = jsonBytes.length;
int smileSize = smileBytes.length;
int cborSize = cborBytes.length;
```

When reporting, state output sizes for the exact same fixture. With compression, report uncompressed and compressed sizes separately; never merge binary serialization and compression into an undifferentiated conclusion.

## 23. Streaming Benchmarks Must Simulate the Real Sink

If production writes to an HTTP response or file, `writeValueAsBytes` may not be fully representative because it builds an in-memory byte array.

You can measure the stream path:

```java
@State(Scope.Thread)
public class StreamWriteState {

    private ObjectMapper mapper;
    private OrderEvent event;
    private ByteArrayOutputStream output;

    @Setup(Level.Trial)
    public void setup() {
        mapper = createProductionLikeMapper();
        event = createRepresentativeEvent();
        output = new ByteArrayOutputStream();
    }

    @Benchmark
    public int writeToBuffer() throws Exception {
        output.reset();
        mapper.writeValue(output, event);
        return output.size();
    }
}
```

This reuses the buffer, so it does not exhibit the same allocation pattern as `writeValueAsBytes`. That is valid if production also reuses buffers, provided it is explicitly noted. If production creates a new buffer per request, the benchmark must simulate that too.

Never use real networking inside basic microbenchmarks, because network latency, socket buffers, and server scheduling will mask serializer cost. Use JMH for encoding/decoding, then load/integration tests for end-to-end networking.

## 24. Compression Needs Separate Benchmarks or Pipelines

Smile/CBOR and gzip/zstd address different layers. To compare:

- Uncompressed JSON.
- JSON + gzip.
- Uncompressed Smile.
- Uncompressed CBOR.
- Smile + gzip.
- CBOR + gzip.

measure both encode/decode time and byte size. Compression can shrink payloads while increasing CPU and allocation. Already compact data may shrink very little after compression.

Build a compression-only benchmark if isolating algorithm cost. Then measure the end-to-end pipeline: serialize, compress, decompress, and deserialize. Keep compression level, dictionary, buffer size, and input data identical across comparisons.

Do not compare JSON + gzip against uncompressed CBOR and declare which format is faster without explaining trade-offs.

## 25. Beware Repeating a Single Payload Over and Over

Using a single identical payload across every invocation yields stable numbers, yet can create an unrealistically hot workload:

- Identical repeated field names.
- Identical repeated string values.
- Same subtype every time.
- Same list lengths.
- Same null/non-null branches.

Production likely sees diverse values. A fixed corpus of multiple representative fixtures is usually better than a single string.

You can prepare an array of payloads in setup and rotate through them. When using a cursor, ensure payload selection does not dominate cost and keep the selection strategy identical across benchmarks. For instance, use a power-of-two array length with a bit mask:

```java
private int cursor;

private byte[] nextPayload() {
    byte[] payload = payloads[cursor & (payloads.length - 1)];
    cursor++;
    return payload;
}
```

This fits when `payloads.length` is a power of two. Otherwise use modulo or another selector and note any overhead. Never alter payload distributions across formats.

## 26. Separate Hot Known Types from Dynamic Type Lookup

In standard applications, a mapper repeatedly reads a known set of types. Serializer/deserializer metadata is cached, making steady state fast.

Another workload may select types dynamically by message type:

```java
JavaType targetType = typeRegistry.resolve(eventType);
Object value = mapper.readValue(bytes, targetType);
```

If type-registry lookup or `JavaType` construction happens on every message, measure that cost in a separate dynamic-dispatch benchmark.

Distinguish:

- **Hot known type**: known target class/reader.
- **Generic known type**: pre-constructed target `JavaType`.
- **Dynamic type**: per-message registry lookup or target-type construction.
- **Polymorphic binding**: parser reads type ID and selects subtype.

Do not include type lookup in a format benchmark when the question is solely JSON vs. CBOR. Conversely, if production uses dynamic dispatch, do not omit it from end-to-end benchmarks.

## 27. Verify Correctness Outside the Measured Region

A fast benchmark that deserializes wrong data is worthless. Prior to measurement, verify each mapper writes and reads data accurately.

Verify critical fields:

```java
private void verifyEquivalentPayloads() throws Exception {
    OrderEvent fromJson =
        jsonMapper.readValue(jsonBytes, OrderEvent.class);

    OrderEvent fromSmile =
        smileMapper.readValue(smileBytes, OrderEvent.class);

    OrderEvent fromCbor =
        cborMapper.readValue(cborBytes, OrderEvent.class);

    assertEquivalent(event, fromJson);
    assertEquivalent(event, fromSmile);
    assertEquivalent(event, fromCbor);
}
```

The helper should compare semantics properly:

- `BigDecimal` via `compareTo` if scale is not part of the contract.
- `byte[]` via `Arrays.equals` or `assertArrayEquals`.
- `Instant`/`LocalDateTime` according to specified timezone/precision.
- `List` preserving order when order is meaningful.
- `Map` comparing keys/values per contract.
- `Enum` comparing external codes or domain values.

Never place heavy assertions inside benchmark methods because they alter the measured work. Correctness setup and benchmark measurement belong apart.

## 28. Keep Execution Conditions Identical

When comparing two versions or formats, keep these conditions as close as possible:

- Same JDK vendor and version.
- Same JVM options, heap size, and GC.
- Same CPU, memory, and power profile.
- Same OS and architecture.
- Same benchmark thread count.
- Same warmup, measurement, and forks.
- Same dataset and sensible execution order.
- No other heavy CPU tasks running concurrently.
- Same dependency graph outside the item under comparison.
- Semantically equivalent mapper configurations.

If running on shared CI runners, note environment variance. Never compare numbers from an idle laptop against a busy CI runner and conclude a library version regressed.

## 29. Interpret Results with Statistical Awareness

JMH output typically displays scores and error margins. Do not celebrate a few percent improvement from raw scores alone.

Check:

- Do error margins overlap?
- Are forks consistent?
- Is there high iteration-to-iteration variance?
- Did allocation/op change?
- Did output size or semantics change?
- Is the difference large enough to impact production workloads?

If the difference is smaller than environment noise, the right conclusion is that there is no clear evidence yet. Increase measurement duration, cut background load, add forks, or repeat on a quieter machine.

Avoid premature rounding or reporting only one flattering number. Keep raw JMH results so others can audit them.

## 30. Save Benchmark Configuration and Results

A benchmark report needs enough information for reproducibility:

| Group | Information to Save |
| --- | --- |
| Code | Commit hash, benchmark source version |
| Runtime | JDK, JVM flags, GC, heap |
| Dependencies | Jackson Core/Databind/module versions, JMH version |
| Mapper | Factory, modules, features, naming, custom serializers |
| Data | DTO schema, fixtures/profiles, item counts, payload sizes |
| Execution | Warmup, measurement, forks, threads, mode |
| Results | Score, error, allocation/op, GC, output bytes |
| Environment | CPU, RAM, OS, load conditions |
| Correctness | Test/fixture versions and semantic check outcomes |

You can save JMH JSON output:

```bash
java -jar target/benchmarks.jar FormatBenchmark -rf json -rff results.json
```

When re-running, use distinct filenames or organize by commit/version so old results are preserved. Reports should record the exact command and profiles run.

## 31. Common Mistakes

| Mistake | Why Results Skew | Fix |
| --- | --- | --- |
| Creating `ObjectMapper` in every op | Measures startup along with serialization | Create mapper in setup; benchmark startup separately |
| Using a two-field DTO | Unrepresentative of real workloads | Use nested DTOs and payload profiles |
| Using one tiny payload | Fails to reflect distribution | Include small/medium/large and diverse shapes |
| Omitting production modules | Serializer path differs | Keep production modules/config |
| Omitting custom serializers | Ignores real logic | Keep custom mappings or isolate overhead separately |
| Comparing `String` against binary bytes | Different I/O paths | Compare matching input/output paths |
| Building fixtures inside timed methods | Measures fixture generation | Prepare fixtures in setup |
| Not consuming results | May be optimized away or unrepresentative | Return results or use `Blackhole` |
| Omitting warmup/forks | JIT and JVM state distort numbers | Configure JMH appropriately |
| Looking only at throughput | Ignores allocation and GC | Use profilers and measure sizes separately |
| Putting assertions inside benchmarks | Adds validation work to measurement | Verify correctness outside measured region |
| Running alongside background load | CPU and GC contention | Run in a quiet, stable environment |
| Benchmarking a single subtype | Misses polymorphic dispatch distribution | Use representative subtype ratios |
| Benchmarking round-trip only | Hides separate read vs. write costs | Split read and write benchmarks |
| Merging compression into serialization | Obscures per-layer costs | Measure individual steps and pipeline separately |
| Comparing raw bytes across formats | Differing encodings are expected | Compare semantic values and sizes |

## 32. Practical Benchmarking Workflow

When preparing a Jackson measurement:

1. Write down the benchmark question and the engineering decision it supports.
2. Capture production mapper configuration, modules, and dependency versions.
3. Select representative DTOs covering the types that actually occur.
4. Prepare anonymized fixtures or synthetic data preserving real distributions.
5. Create mappers and fixtures in JMH setup outside the measured region.
6. Verify correctness and semantic equivalence prior to measurement.
7. Separate read, write, parse-only, streaming, and compression where needed.
8. Use JMH warmup, measurement, and forks.
9. Measure throughput/latency, allocation/GC, and output size.
10. Run small/medium/large profiles or a realistically weighted mix.
11. Keep JDK, JVM, hardware, threads, and dependencies stable.
12. Archive commands, configuration, raw results, and commit hashes.
13. Repeat runs when differences are small or results fluctuate.
14. Confirm via load/integration tests before making production decisions.

## 33. Comprehensive Hands-On Exercise

Build a small benchmark module with JMH and a model:

```java
public record PaymentEvent(
    String eventId,
    Instant occurredAt,
    BigDecimal amount,
    CustomerSnapshot customer,
    List<LineItem> items,
    Map<String, String> attributes,
    byte[] attachment
) {}
```

Execute:

1. Create a JSON mapper with `JavaTimeModule` and production-like configuration.
2. If the application uses Smile or CBOR, create matching mappers with identical modules and features.
3. Build `SMALL`, `MEDIUM`, and `LARGE` payload profiles using a fixed seed.
4. Ensure profiles include nested objects, collections, maps, decimals, enums, timestamps, and appropriate binary data.
5. Generate fixture bytes/strings in `@Setup(Level.Trial)`.
6. Write separate read benchmarks for JSON, Smile, and CBOR.
7. Write separate write benchmarks for each format.
8. Add an `InputStream` benchmark if production reads from streams.
9. Add a separate mapper-startup benchmark if cold initialization matters.
10. Verify deserialized values with a helper outside the measured region.
11. Run JMH with multiple warmups, measurements, and forks.
12. Run the GC profiler to measure allocation/op.
13. Record output sizes for every format.
14. Run an additional workload with a custom serializer if production uses one.
15. Run a polymorphic subtype distribution if production uses type IDs.
16. Save JMH JSON results, dependency versions, JDK, and commit hash.
17. Compare results across multiple runs and report error margins.
18. Confirm conclusions with integration/load tests when changes impact the system.

The exercise is complete when someone else can re-run the benchmark with the exact same configuration and fixtures, understands what portion of the pipeline each figure measures, and verifies that data across mappers preserves identical semantics.

## 34. Principles to Remember

- Benchmarks must answer a specific question and vary one factor intentionally.
- Keep mapper configuration, modules, features, and serializers faithful to production.
- Keep DTOs and data distributions representative: nested objects, collections, maps, decimals, dates/times, enums, nulls, and binary data.
- Create `ObjectMapper` once in setup for steady-state benchmarks; measure startup separately.
- Prepare fixtures outside timed methods.
- Use the exact target Java types, generic types, and `String`/byte/stream paths used in production.
- Use JMH for warmup, measurement, and forks; avoid drawing conclusions from hand-rolled `nanoTime` loops.
- Separate read, write, parse, bind, stream, and compression to isolate per-layer costs.
- Use return values or `Blackhole` so results are genuinely consumed.
- Verify correctness outside measured regions; avoid heavy assertions inside benchmark methods.
- Measure allocation/GC and output sizes alongside throughput/latency.
- Use multiple profiles and subtype distributions instead of a single repeated payload.
- Keep JDK, JVM, hardware, and dependencies steady during comparisons.
- Archive raw results, configurations, fixture versions, and commit hashes.
- Conclude only when differences exceed measurement noise on representative workloads; verify with integration/load tests when needed.

A benchmark number is only useful when you know exactly which mapper produced it, which data types were exercised, and which processing path was measured. Keep configuration and workloads representative, isolate each layer under test, and record enough detail for reproducibility; only then can numbers guide engineering performance decisions instead of producing a table of figures that fail to translate to production.
