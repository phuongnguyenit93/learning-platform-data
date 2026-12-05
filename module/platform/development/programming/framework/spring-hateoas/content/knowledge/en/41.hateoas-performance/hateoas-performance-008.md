# Measuring Serialization Time

A Spring HATEOAS response goes through several stages before reaching the client: the controller fetches data, the assembler builds a `RepresentationModel`, links are added, an HTTP message converter selects the format, and Jackson serializes the representation into JSON and writes it to the response stream. When an endpoint is slow, you need to know which part takes the time. Measuring the entire request only tells you total latency; it does not isolate serialization cost.

This lesson focuses on measuring the time to convert models such as `EntityModel`, `CollectionModel`, and `PagedModel` into HAL JSON. There are two distinct goals:

- **Benchmarking in a controlled environment:** comparing the serialization cost of DTOs, HATEOAS models, collections, and pages using JMH.
- **Observing in a running application:** recording converter/serializer durations with Micrometer to track trends, percentiles, and the impact of real data.

Measuring the right boundary avoids optimizing the wrong layer. If the assembler takes 40 ms to build links while Jackson takes only 2 ms to serialize, replacing the serializer will not solve the root cause.

## Where Does a HATEOAS Response Spend Time?

With Spring MVC, a controller typically returns an object annotated with `@ResponseBody` or wrapped in `ResponseEntity`. Spring selects an `HttpMessageConverter` based on body type and media type; the JSON converter uses Jackson to write the representation to the response. Spring HATEOAS registers specialized Jackson configuration so `Link`, `EntityModel`, `CollectionModel`, and `PagedModel` serialize according to the selected hypermedia format.

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller and service]
    B --> C[Assembler builds representation]
    C --> D[Add links, embedded resources, affordances]
    D --> E[Spring selects HttpMessageConverter]
    E --> F[Jackson JsonMapper + HATEOAS module]
    F --> G[JSON bytes]
    G --> H[Write response stream]
    H --> I[Client]
```

Each stage has its own cost:

| Stage | Work Performed | Appropriate Measurement |
|---|---|---|
| Query and business logic | Database, remote calls, mapping | Timer at service/repository or tracing span |
| Assembly | Creating DTOs, `EntityModel`, collections, pages | Timer around assembler or factory |
| Link generation | Computing URIs, relations, URI templates, affordances | Separate timer when justified; usually grouped in assembly |
| Serialization | Jackson traversing object graph and generating JSON tokens/bytes | JMH or timer around `JsonMapper`/converter |
| Writing response | Writing bytes to servlet output stream, subject to backpressure | Measure converter write and request latency; account for network/container |
| Full request | From receiving request to completing response | `http.server.requests` or distributed tracing |

`http.server.requests` is a useful metric for monitoring API latency, but it encompasses all the stages above. Its value should not be treated as serialization time.

## What Does HATEOAS Serialization Add?

A plain DTO typically contains only data fields. A HATEOAS representation may also include:

- `_links`: `self` links, collection links, navigation links, custom relations, and URI templates.
- `_embedded`: nested resources, each potentially carrying its own fields and links.
- `page`: pagination metadata in `PagedModel`.
- `_templates`: templates and properties describing affordances in HAL-FORMS.
- CURIEs and relation mappings: relation names may need compaction or expansion.
- Media-type-specific serializers and handlers.

Cost does not depend only on field count. A 20-item collection where each item has 4 links can instantiate many more objects and execute more serialization steps than a DTO with the same number of business fields. Deeply nested embedded resources, rich affordances, or URI templates can also enlarge the representation.

To understand which factors drive cost, benchmark distinct variants rather than measuring only one composite endpoint:

| Variant | What to Observe |
|---|---|
| DTO without links | Baseline for business data |
| `EntityModel` without links | Representation wrapper overhead |
| `EntityModel` with a few links | Cost of serializing relations and `href` |
| `CollectionModel` with 10/50/100 items | Impact of embedded item count |
| `PagedModel` | Overhead of metadata and pagination links |
| HAL-FORMS | Overhead of `_templates` and affordances |
| Nested embedded resources | Impact of object graph depth |

## Distinguishing Serialization Time from Response Write Time

There are two common measurement boundaries:

**Measuring Jackson directly:** call `JsonMapper.writeValueAsBytes(model)`. The measured duration covers Jackson serializing the object and producing a UTF-8 byte array. This fits serializer benchmarks because neither database nor network sits inside the measured scope.

**Measuring the message converter:** measure around `HttpMessageConverter.write(...)`. This duration covers serialization plus writing the body to `HttpOutputMessage`; it reflects server-side MVC response writing more closely, though it can be influenced by the output stream or container.

Do not use `ResponseBodyAdvice.beforeBodyWrite(...)` to infer when serialization finished. That callback executes after the converter is selected but right before the converter writes the body. It is suitable for inspecting or modifying the body before serialization, not as an end-of-serialization callback.

To compare Jackson in isolation, use a direct benchmark. To understand real MVC converter time, measure around `write(...)`. To know how long clients wait, measure request latency and inspect network/container behavior separately.

## Use the Exact JsonMapper Configured for HAL

Spring Boot provides auto-configuration for Spring HATEOAS. With Spring Boot 4 and Jackson 3, the application receives a `tools.jackson.databind.json.JsonMapper` bean preconfigured with hypermedia support. Spring HATEOAS registers modules and serializers so `RepresentationModel` renders as HAL.

When benchmarking, use the mapper from the application configuration or configure the benchmark identically to production. Do not instantiate a bare `new JsonMapper()` to measure `EntityModel`; an unconfigured mapper lacks HAL configuration, so results will not reflect real responses.

Example service using an injected mapper:

```java
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

@Component
public class RepresentationSerializer {

    private final JsonMapper mapper;

    public RepresentationSerializer(JsonMapper mapper) {
        this.mapper = mapper;
    }

    public byte[] toHalJson(Object representation) throws JacksonException {
        return mapper.writeValueAsBytes(representation);
    }
}
```

This example illustrates an application flow that explicitly serializes to a byte array. In standard Spring MVC controllers, return `EntityModel` or `PagedModel` so `HttpMessageConverter` writes the response. There is no need to call this service from every controller solely to collect metrics.

For Spring Boot 3 / Spring HATEOAS projects using Jackson 2, the mapper type is `com.fasterxml.jackson.databind.ObjectMapper`. Do not mix Jackson 2 `ObjectMapper` with Jackson 3 `JsonMapper` in the same configuration. Benchmarking principles remain the same, while imports and converters must match the project's actual version.

## Benchmarking Serialization with JMH

JMH (Java Microbenchmark Harness) is designed to measure small operations on the JVM. It manages warm-up, measurement iterations, JVM forks, and measurement modes. Do not replace JMH with a `System.nanoTime()` loop in JUnit, because results are easily skewed by JIT compilation, GC, class loading, CPU scheduling, and the test runner.

### Prepare Data Outside the Benchmark Scope

Build representations inside `@Setup(Level.Trial)`. Constructing models, generating links, and booting a Spring context must not sit inside `@Benchmark` methods if the goal is to measure serialization alone.

The example below boots a minimal Spring Boot context to obtain a `JsonMapper` configured for HATEOAS. `BenchmarkApplication` is the benchmark's application configuration, sharing the same Spring HATEOAS auto-configuration and Jackson customizers as the real application.

```java
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.TearDown;
import org.openjdk.jmh.annotations.Warmup;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

@State(Scope.Benchmark)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
public class HalSerializationBenchmark {

    private ConfigurableApplicationContext context;
    private JsonMapper mapper;

    private OrderView order;
    private EntityModel<OrderView> entityModelWithoutLinks;
    private EntityModel<OrderView> entityModel;
    private CollectionModel<EntityModel<OrderView>> collectionModel;
    private PagedModel<EntityModel<OrderView>> pagedModel;

    @Setup(Level.Trial)
    public void setUp() {
        context = new SpringApplicationBuilder(BenchmarkApplication.class)
                .web(WebApplicationType.SERVLET)
                .properties("server.port=0")
                .run();

        mapper = context.getBean(JsonMapper.class);

        order = new OrderView(
                "ORD-1001",
                "OPEN",
                List.of(
                        new OrderLine("SKU-01", 2, 120_000),
                        new OrderLine("SKU-02", 1, 85_000)
                )
        );

        entityModelWithoutLinks = EntityModel.of(order);

        entityModel = EntityModel.of(
                order,
                Link.of("/api/orders/ORD-1001", "self"),
                Link.of("/api/orders/ORD-1001/customer", "customer"),
                Link.of("/api/orders/ORD-1001/cancellation", "cancel")
        );

        List<EntityModel<OrderView>> items = IntStream.range(0, 20)
                .mapToObj(index -> {
                    String id = "ORD-" + (1000 + index);
                    OrderView item = new OrderView(
                            id, "OPEN", order.lines());
                    return EntityModel.of(
                            item,
                            Link.of("/api/orders/" + id, "self")
                    );
                })
                .toList();

        collectionModel = CollectionModel.of(
                items,
                Link.of("/api/orders", "self")
        );

        pagedModel = PagedModel.of(
                items,
                new PagedModel.PageMetadata(20, 0, 200, 10),
                Link.of("/api/orders?page=0&size=20", "self"),
                Link.of("/api/orders?page=1&size=20", "next")
        );
    }

    @TearDown(Level.Trial)
    public void tearDown() {
        if (context != null) {
            context.close();
        }
    }

    @Benchmark
    public byte[] serializePlainDto() throws JacksonException {
        return mapper.writeValueAsBytes(order);
    }

    @Benchmark
    public byte[] serializeEntityModelWithoutLinks() throws JacksonException {
        return mapper.writeValueAsBytes(entityModelWithoutLinks);
    }

    @Benchmark
    public byte[] serializeEntityModel() throws JacksonException {
        return mapper.writeValueAsBytes(entityModel);
    }

    @Benchmark
    public byte[] serializeCollectionModel() throws JacksonException {
        return mapper.writeValueAsBytes(collectionModel);
    }

    @Benchmark
    public byte[] serializePagedModel() throws JacksonException {
        return mapper.writeValueAsBytes(pagedModel);
    }

    public record OrderView(
            String id,
            String status,
            List<OrderLine> lines
    ) {}

    public record OrderLine(String sku, int quantity, long unitPrice) {}
}
```

`BenchmarkApplication` should be a lightweight Spring Boot configuration with `spring-boot-starter-hateoas` along with any `JsonMapperBuilderCustomizer` or hypermedia configuration used in production. The benchmark starts a servlet context on a random port to trigger the same Spring MVC/HATEOAS auto-configuration; no HTTP requests are sent inside benchmark methods. If the application enables `@EnableHypermediaSupport` or a custom `HalConfiguration`, include that exact configuration in the benchmark. The context starts once in `@Setup(Level.Trial)`, outside the timed scope of each serialization call.

Benchmark methods return `byte[]` so the serialized output is consumed and JMH cannot eliminate the work as dead code. `writeValueAsBytes` also includes byte array allocation cost, which is normally part of real serialization. If the goal is to measure a different boundary, define a separate benchmark and state clearly what it includes.

### Running the Benchmark

Place benchmarks in a dedicated JMH source set/module and configure the JMH annotation processor per OpenJDK guidelines. Once the build produces the benchmark jar, run:

```bash
java -jar target/benchmarks.jar HalSerializationBenchmark
```

To inspect allocations and GC:

```bash
java -jar target/benchmarks.jar HalSerializationBenchmark -prof gc
```

Jar names and paths depend on the project's build tool and plugins. JMH recommends a separate benchmark project or official archetype so the annotation processor and generated harness are configured properly. Avoid treating runs executed directly inside an IDE as authoritative numbers.

### Reading Results

With `Mode.AverageTime` and `OutputTimeUnit(MICROSECONDS)`, JMH reports average time per operation. You can also use `Mode.SampleTime` to observe sample latency distributions or `Mode.Throughput` to measure operations per unit of time. Do not compare numbers across different modes as if they shared the same unit.

When reviewing results, check:

- Time per operation and variance across forks.
- Allocation bytes/op from `-prof gc`.
- GC count/time and signs of allocation pressure.
- Serialized output byte size for each representation.
- Item count, link count, field count, and embedded depth in the benchmark data.

If you need payload size, serialize each representation once during `@Setup` and record `bytes.length` outside benchmark methods. Do not add `println`, logging, or file writes inside `@Benchmark` methods, because I/O distorts measurements.

## Designing Measurements for Meaningful Comparisons

A benchmark is valuable only when alternatives differ solely in the factor being compared. Key principles:

1. Use the same HAL-configured `JsonMapper` across all variants.
2. Build data in `@Setup`; never query databases or generate random UUIDs inside benchmark methods.
3. Keep business field counts identical when comparing DTOs with `EntityModel`.
4. Increase link counts progressively to measure relation/`href` cost.
5. Increase embedded item counts progressively to observe scaling with collection size.
6. Benchmark `PagedModel` separately because it also serializes page metadata and pagination links.
7. If using HAL-FORMS, run benchmarks with the corresponding media type/configuration and models containing affordances.
8. Keep JVM, Java version, heap, CPU, OS, and dependency versions fixed when comparing.
9. Run warm-ups and multiple forks; never draw conclusions from a single run.
10. Run `-prof gc` to check whether time optimizations increase allocations.

Use data representative of real endpoints: an order with an average line count, collections with typical page sizes, realistic relation counts, and production-like embedded depth. A benchmark with only 1 link and 1 field does not predict collections containing hundreds of resources.

## Measuring Serialization Time in the Application with Micrometer

JMH answers "how long does the serializer take in a controlled environment?" Production requires answering "how long is serialization taking with real traffic and real data?" Micrometer `Timer` is well-suited for recording durations of short, frequent operations.

If the application has an explicit serialization path using `JsonMapper`, it can measure directly:

```java
import org.springframework.stereotype.Component;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

@Component
public class TimedRepresentationSerializer {

    private final JsonMapper mapper;
    private final MeterRegistry registry;
    private final Timer serializationTimer;

    public TimedRepresentationSerializer(
            JsonMapper mapper,
            MeterRegistry registry,
            Timer serializationTimer
    ) {
        this.mapper = mapper;
        this.registry = registry;
        this.serializationTimer = serializationTimer;
    }

    public byte[] serialize(Object representation) throws JacksonException {
        Timer.Sample sample = Timer.start(registry);
        try {
            return mapper.writeValueAsBytes(representation);
        } finally {
            sample.stop(serializationTimer);
        }
    }
}
```

`Timer.Sample` captures the start timestamp and stops the timer in `finally`, so even calls where serialization throws an exception are recorded in count and duration. The `Timer` is configured as a bean and injected once rather than creating a new meter per request.

This example measures strictly the `JsonMapper.writeValueAsBytes` call and byte array creation. It does not measure database, assembler, controller, or network time. If the application returns objects directly for Spring MVC to serialize automatically, this service is not on the execution path and cannot represent real converter durations.

### Measuring Around HttpMessageConverter in Spring MVC

To measure close to real MVC responses, wrap a timer around `HttpMessageConverter.write(...)` on the converter writing HAL responses. The core of a converter decorator can be implemented as follows:

This snippet assumes the decorator already has `MeterRegistry registry`, `Timer serializationTimer`, and a Spring-configured `HttpMessageConverter<Object> delegate` field; a real generic implementation must preserve the wrapped converter's type parameter `T`.

```java
void writeWithTiming(
        Object body,
        MediaType contentType,
        HttpOutputMessage outputMessage
) throws IOException {
    Timer.Sample sample = Timer.start(registry);
    try {
        delegate.write(body, contentType, outputMessage);
    } finally {
        sample.stop(serializationTimer);
    }
}
```

This is the core logic of the decorator, not a complete converter. A real converter must also preserve `canRead`, `canWrite`, supported media types, generic type support, and converter ordering. If wrapping a converter loses `GenericHttpMessageConverter` or generic type handling, responses such as `PagedModel<EntityModel<Order>>` may be matched incorrectly or serialized differently.

Time around `delegate.write(...)` includes serialization and writing the body through the output message. It is closer to response-body cost than measuring `JsonMapper` directly, though it can still include buffering and output stream behavior. Name the metric according to the boundary measured, such as `api.hateoas.converter.write`, instead of claiming it is pure Jackson CPU time.

`ResponseBodyAdvice` cannot measure the end of `write(...)` on its own: its callback runs before the converter writes the body. If you only need to know whether the whole request is fast or slow, use Spring Boot/Actuator request metrics and tracing without replacing converters.

## Track Latency Distributions Instead of Averages Alone

Micrometer's `Timer` records at least count and total time. Depending on the registry and configuration, it can publish histograms, max, or percentiles. For APIs, p95 and p99 are usually more informative than averages because a few large collection responses can spike tail latency even when the average stays low.

You can enable percentile histograms and SLO buckets for the metric:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

@Configuration
class SerializationMetricsConfiguration {

    @Bean
    Timer serializationTimer(MeterRegistry registry) {
        return Timer.builder("api.hateoas.serialization")
                .description("HATEOAS serialization duration")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(1),
                        Duration.ofMillis(5),
                        Duration.ofMillis(10),
                        Duration.ofMillis(25),
                        Duration.ofMillis(50)
                )
                .register(registry);
    }
}
```

This configuration assumes `registry` is an injected `MeterRegistry`. Histograms increase time-series count and memory usage; choose buckets based on real SLOs and ranges instead of enabling all percentiles across every metric indiscriminately. When the monitoring backend supports aggregatable histogram percentiles, they are usually preferable to client-side percentiles across multiple instances.

### Use Low-Cardinality Tags

You can split timers by format and representation kind:

| Tag | Example Values |
|---|---|
| `format` | `hal`, `hal-forms` |
| `model` | `entity`, `collection`, `paged` |
| `outcome` | `success`, `error` |

Do not put high-cardinality values into tags:

- Full URLs or resource IDs.
- User IDs, tenant IDs, or correlation IDs.
- Arbitrary client-supplied relation names.
- Individual DTO class names if there are many classes.

High-cardinality tags create excessive meters and time series, driving up memory usage and monitoring costs. If you need to analyze specific endpoints, use sampled tracing or logs instead of dynamic tags for every URI.

## Measure Payload Size Alongside Duration

Serialization time and JSON size are related but not identical. A serializer can be fast yet emit a huge payload; a response can serialize quickly yet take a long time over the network.

When serializing to a byte array, record size with `DistributionSummary`:

```java
import io.micrometer.core.instrument.DistributionSummary;

DistributionSummary payloadSize = DistributionSummary.builder("api.hateoas.payload.size")
        .description("Serialized HATEOAS response size")
        .baseUnit("bytes")
        .tag("format", "hal")
        .register(registry);

byte[] body = serializer.serialize(model);
payloadSize.record(body.length);
```

Call `record(body.length)` after serialization succeeds. When measuring a converter that writes directly to the HTTP response stream, knowing body size requires a separate byte-counting mechanism; it cannot be inferred accurately from converter duration.

When reading metrics, inspect simultaneously:

- p50/p95/p99 of the serialization timer.
- bytes/op or payload size.
- allocation bytes/op and GC.
- items per collection and average links per item.
- total request latency and network response size.

If p95 rises together with payload size, the cause may be large collections or deep embedded graphs. If time rises while payload size remains nearly flat, inspect allocations, custom serializers, CPU contention, or computation inside serializers.

## Factors That Commonly Slow Down Serialization

| Factor | Why It Takes Time | Where to Investigate |
|---|---|---|
| Large collections | Many items and links to serialize | Limit page size, review pagination |
| Deeply nested embedded resources | Large object graphs, many serializers invoked | Reduce embedded depth or embed only client-needed data |
| Too many links per item | Creates many JSON objects for relations and `href` | Check which relations are genuinely necessary |
| Rich affordances/HAL-FORMS | Must serialize templates, methods, and property metadata | Compare HAL vs. HAL-FORMS on identical data |
| CURIEs and custom relations | Adds relation mapping logic | Measure before optimizing; keep relation contract clear |
| Custom Jackson serializers | May perform repeated reflection, mapping, or lookups | Profile the serializer and eliminate repeated work |
| Pretty printing | Emits extra whitespace and bytes | Disable indentation in production if unneeded |
| Object graphs with computed getters | Getters may run logic when Jackson reads properties | Avoid getters with I/O or heavy computation |
| Mapper configuration differing from production | Benchmark does not reflect the real serializer | Use the application's exact `JsonMapper` and modules |

Do not remove a link just to save a few microseconds if that link is part of a client workflow. Optimization must preserve the semantics and discoverability committed by the API.

## Reading Results and Deciding What to Optimize

Suppose a benchmark reports:

| Representation | Average Time | Output Size |
|---|---:|---:|
| Plain DTO | 8 µs | 420 bytes |
| `EntityModel` with 3 links | 12 µs | 690 bytes |
| `CollectionModel` 20 items | 95 µs | 13 KB |
| `PagedModel` 20 items | 108 µs | 13.8 KB |

These are illustrative numbers to explain interpretation, not benchmark results from a real application. In this example, cost increases mainly as embedded item count grows. The gap between collection and page is smaller than between a single DTO and a collection; therefore, review page size and payload before optimizing the serializer for page metadata.

An investigation workflow can follow these steps:

1. Pick an endpoint with high p95/p99 or CPU based on production metrics.
2. Record media type, item count, link count, embedded depth, and payload size.
3. Measure assembly and serialization separately to find where time is spent.
4. Build a JMH benchmark with similar representations and the exact `JsonMapper`.
5. Use `-prof gc` to identify allocations and GC pressure.
6. Test one change at a time, such as reducing embedded depth or removing a repeated lookup in a custom serializer.
7. Re-run the benchmark with the same JVM, data, forks, and environment.
8. Verify JSON output and link contracts remain valid after optimization.
9. Roll out via canary or monitor production to confirm p95/p99 improves.

If serialization accounts for only a tiny fraction of request latency, optimizing it may produce no noticeable change in client-observed response time. Prioritize the stage consuming the largest share of time.

## Common Measurement Mistakes

| Mistake | Why Results Are Wrong | How to Fix |
|---|---|---|
| Measuring the whole controller and calling it serialization time | Includes service, database, and assembly | Separate timers by boundary |
| Creating a new `JsonMapper` on every measurement | Measures mapper construction and module setup | Reuse the configured mapper |
| Building representations inside `@Benchmark` | Measures object/link assembly too | Build data in `@Setup` |
| Using JUnit with `System.currentTimeMillis()` | Coarse resolution and heavy JVM noise | Use JMH for microbenchmarks |
| Running a benchmark once | JIT and GC skew results | Use warm-up, multiple measurements, and forks |
| Running benchmarks inside an IDE and drawing conclusions | Uncontrolled environment | Run the benchmark jar in a stable environment |
| Comparing DTO and HAL with different mappers | Non-equivalent serializer configuration | Use the same production-configured mapper |
| Ignoring allocations and payload size | Optimizing latency alone can increase memory/bytes | Also measure `-prof gc` and payload size |
| Putting request IDs into metric tags | Causes high cardinality | Only use tags with bounded value sets |
| Using `ResponseBodyAdvice` as a serialization-end timer | Advice runs before converter write | Measure around converter `write(...)` or mapper |
| Removing links to benchmark faster | Alters the hypermedia contract | Use representative data and preserve semantics |

## Checklist for Measuring Serialization Time

1. Define the boundary to measure: mapper, converter, or full request.
2. Use the application's exact `JsonMapper`/`ObjectMapper` and hypermedia modules.
3. Prepare representative `EntityModel`, `CollectionModel`, `PagedModel`, and test data.
4. Use JMH with warm-up, measurement iterations, and forks.
5. Compare baseline DTOs against representations with links and embedded resources.
6. Record output size and allocations alongside duration.
7. Use Micrometer `Timer` to monitor production p50/p95/p99.
8. Use low-cardinality tags; never put dynamic IDs or URIs into metrics.
9. Compare serializer time against assembly time and `http.server.requests`.
10. Verify the hypermedia contract after each optimization.

## Conclusion

Measuring serialization time in Spring HATEOAS requires cleanly separating assembly cost, Jackson serialization, response writing, and full-request latency. JMH fits isolated benchmarking of `EntityModel`, `CollectionModel`, `PagedModel`, and HAL variants using the properly configured mapper. Micrometer `Timer` tracks real-world durations and percentiles in production, while payload size and allocations help explain why latency shifts. When benchmark data reflects real item counts, link counts, affordances, and embedded depth, measurements reveal whether to optimize the serializer, the representation, or another stage while preserving API navigability.

## References

- [Spring HATEOAS Reference – Configuration](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#configuration): registering hypermedia support and Jackson modules for `RepresentationModel`.
- [Spring Boot – Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html): auto-configuration and `JsonMapper` configured for hypermedia.
- [Spring Framework – @ResponseBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responsebody.html): response bodies written via `HttpMessageConverter`.
- [Spring Framework – HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html): JSON converters and Jackson mapper usage.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmark harness, project setup, and samples.
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration, count, total time, histograms, and `Timer.Sample`.
- [Micrometer – Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): configuring percentile histograms and SLO buckets.
