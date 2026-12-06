# Evaluating Reflection, Serializer Cache, and First-Use Initialization Costs

Jackson is designed to reuse built metadata and converters, so the cost of the first serialization or deserialization often differs significantly from subsequent calls. When a Java type is used for the first time, Jackson must analyze the class, discover properties, read annotations, resolve nested types, and build an appropriate serializer or deserializer. Created handlers can be stored in the mapper's cache for reuse.

To evaluate performance accurately, distinguish three parts: **introspection/handler-construction cost**, **per-object property access cost**, and **actual data-processing cost** such as token parsing, type conversion, byte writing, object allocation, and I/O. The serializer cache reduces repeated handler construction; it does not cache JSON results and does not eliminate every getter call or parser operation.

This lesson explains where reflection cost appears in the Jackson pipeline, how serializer/deserializer caches work, why cold start differs from steady state, how to reuse `ObjectMapper`/`ObjectReader`/`ObjectWriter`, and how to measure with JMH to decide whether accessor optimization is needed.

## 1. Three Cost Groups to Separate

A serialize operation can include:

1. Looking up a serializer matching the Java type.
2. If absent, introspecting the class and building a serializer.
3. Traversing the object graph and reading each property.
4. Converting values into JSON/YAML/CSV tokens.
5. Writing tokens via a generator to a byte stream or writer.

Deserialization follows a similar structure: look up deserializer, build metadata if needed, read tokens, convert types, invoke constructors/setters, and construct the object graph.

~~~text
                    ObjectMapper
                         |
             +-----------+-----------+
             |                       |
        Serializer path         Deserializer path
             |                       |
       Lookup cache              Lookup cache
             |                       |
        Cache hit?                Cache hit?
          /   \                    /   \
        yes   no                  yes   no
         |     |                   |     |
         |  Introspect           |  Introspect
         |  Build handler        |  Build handler
         |     |                   |     |
         +-----+                   +-----+
             |                       |
       Read properties          Read input tokens
       and write tokens         and create objects
             |                       |
          Output                  Java graph
~~~

Costs can be divided into three groups:

| Group | Timing | Examples |
|---|---|---|
| Initialization/introspection | First time a type or new configuration is used | Scanning getters/fields, reading annotations, building property metadata |
| Property access and binding | Every time an object is processed | Calling getters, setters/constructors, converting scalars |
| Format processing and I/O | Every time a payload is processed | Parsing tokens, escaping strings, UTF-8 encoding, writing streams |

Caching primarily reduces the first group. For large payloads, parsing/formatting, allocation, and I/O can dominate execution time even when serializers are cached.

## 2. Where Does Reflection Appear in Jackson?

Jackson Databind needs to understand Java class structure to map properties. During introspection, it may inspect:

- Getters such as `getName()` or `isEnabled()`.
- Setters such as `setName(...)`.
- Fields if visibility/configuration allows.
- Constructors and factory methods.
- Annotations such as `JsonProperty`, `JsonIgnore`, `JsonCreator`, `JsonFormat`.
- Generic types such as `List<OrderLine>` or `Map<String, BigDecimal>`.
- Naming strategies, visibility, and mix-ins.
- Polymorphic metadata and custom serializers/deserializers.

This information is used to build the property model and handlers. For a typical bean, a serializer may hold a list of property writers; a deserializer may hold corresponding property setters/creators.

### 2.1. Introspection Does Not Repeat in Full on Every Request

When a mapper encounters a type for the first time, Jackson must analyze metadata and construct the serializer/deserializer. Once built, handlers are typically cached so subsequent calls look them up and reuse them.

Therefore, do not imagine Jackson re-scans entire classes via reflection from scratch on every request. Introspection usually resides on the cold path and is amortized across many uses of the same mapper.

### 2.2. Property Access Still Happens for Every Object

Serializer caching does not mean Jackson caches an object's property values. For every instance serialized, Jackson still has to retrieve property values:

~~~java
String name = user.getName();
int age = user.getAge();
~~~

Depending on the accessors and modules in use, access may go through reflection-based accessors or another optimization mechanism. Jackson still must convert values into tokens and write them to the generator.

If a batch has one million objects, getters and write operations still occur per object. Caching only avoids rebuilding the serializer structure for each element.

### 2.3. Reflection Cost Does Not Equal Total Serialization Cost

A payload with many long strings, nested collections, or custom serializers may spend most of its time traversing the graph, escaping characters, encoding, and allocating. Optimizing reflection in that scenario may yield only a small improvement.

Measure with realistic workloads before concluding reflection is the bottleneck.

## 3. How Is a Serializer Built?

On the serialization side, Jackson uses a serializer factory to locate or build a serializer for the type to write. For a bean, the general flow includes:

1. Resolving the `JavaType` and matching serializer.
2. Introspecting the bean to obtain `BeanDescription`/property metadata.
3. Discovering serializable properties.
4. Creating `BeanPropertyWriter`s for each property.
5. Applying annotations, mix-ins, modifiers, and custom serializers if present.
6. Building the bean serializer.
7. Caching the serializer if the handler is cacheable per Jackson rules.

A built bean serializer can be reused across many instances of the same type. If the object graph contains multiple types, Jackson continues looking up or building serializers for child types.

### 3.1. A Serializer Is Not Just One Reflection Call

A built serializer contains metadata on properties, ordering, types, and required handlers. When serializing an object, it uses that structure to read values and write output.

Some properties have dedicated serializers, such as:

- String serializers.
- Number serializers.
- Enum serializers.
- Date/time serializers.
- Collection serializers.
- Map serializers.
- Custom serializers registered via modules or annotations.

The root bean serializer can delegate to serializers for nested types. As graphs involve many types, the cache accumulates handlers for those types over time.

## 4. How Is a Deserializer Built?

On the read side, Jackson also must introspect the target type:

1. Resolving `JavaType` from a class or `TypeReference`.
2. Finding the corresponding deserializer.
3. Analyzing properties, constructors, and creator parameters.
4. Building settable properties or creator metadata.
5. Linking deserializers for nested types.
6. Applying contextualization, annotations, and custom deserializers.
7. Caching reusable handlers.

Example:

~~~java
Order order = mapper.readValue(json, Order.class);
~~~

The first time `Order` is read, Jackson may need to build deserializers for `Order` and related types like `Customer`, `Address`, or `OrderLine`. Subsequent calls can retrieve handlers from cache.

The deserializer still must process actual tokens, convert types, and instantiate new objects on every read. The cache does not reuse previously deserialized object instances.

### 4.1. Generic Types Are Part of the Target Type

These types have different structures:

~~~java
List<Order> orders;
List<Invoice> invoices;
Map<String, Payment> payments;
~~~

Jackson needs generic information to select the right element deserializer. When reading collections, supply the full `JavaType` via `TypeReference` or `TypeFactory` instead of passing raw `List.class`:

~~~java
List<Order> orders = mapper.readValue(
        json,
        new TypeReference<List<Order>>() {}
);
~~~

Passing raw `List.class` may turn elements into `LinkedHashMap` or unexpected types. That is a type-information and correctness issue, not a cache optimization trick.

## 5. What Does the Serializer Cache Save?

Jackson Databind maintains a cache for built serializers. When a type is requested for serialization later, the provider can look up the matching serializer instead of re-running the entire introspection and construction pipeline.

Main benefits:

- Fewer repeated class and annotation analyses.
- Fewer repeated `BeanPropertyWriter` constructions.
- Reuse of handlers for nested types.
- Reduced allocations during serializer construction.
- Lower latency on subsequent calls once the mapper is warm.

The serializer cache caches handlers by type/configuration, not JSON content.

For example, if the same `User` instance is serialized twice, Jackson still reads its properties and writes output both times. If the `User` instance's name changes between calls, the second JSON reflects the new value. The cache does not retain old JSON.

### 5.1. The Serializer Cache Belongs to the Mapper/Provider

The cache is managed inside the mapper's serializer provider/cache infrastructure. Independent mappers have independent caches; creating a new mapper means rebuilding handlers for the types used in that mapper.

Consequently, if an application creates a new `ObjectMapper` per request, cache benefits are largely lost. Creating mappers also increases allocations and may repeat module/configuration registration.

### 5.2. Not Every Handler Is Cached Identically

Jackson has cacheable handlers and handlers whose state depends on property/context. A serializer can declare cacheability; some serializers are contextualized by property, annotation, or format.

Therefore, do not assume every serializer has a single cache entry for every situation. Property-level configuration, generic types, polymorphism, or custom handlers can produce different handler variants.

### 5.3. Cache Hits Still Have Costs

Even when a serializer is already cached, Jackson still must:

- Look up the handler.
- Traverse the object graph.
- Fetch property values.
- Handle nulls/inclusion/filters.
- Convert scalars and write tokens.
- Allocate output buffers or intermediate objects if any.

Caching improves cold setup and lookup; it does not turn serialization into an $O(1)$ operation or eliminate payload-size scaling.

## 6. Deserializer Cache and Root Deserializer Cache

On the deserialization side, Jackson also caches deserializers for reuse. `ObjectMapper` in Jackson 2.x additionally maintains a dedicated cache for root deserializers keyed by `JavaType`. This allows repeated `readValue()` calls with the same root type to avoid resolving the entire handler graph from scratch.

Example:

~~~java
Order first = mapper.readValue(firstJson, Order.class);
Order second = mapper.readValue(secondJson, Order.class);
~~~

The first read may trigger deserializer construction. Subsequent reads typically reuse the cached root deserializer.

### 6.1. Root Cache Is Not a Result Cache

Two different JSON inputs still produce two distinct objects. The cache stores how to read the `Order` type, not the `Order` instance from the previous read.

### 6.2. Caching Can Depend on `JavaType`

Root type `List<Order>` differs from `List<Invoice>`. Same raw class with different generic parameters can require different handlers. When evaluating cache behavior, use the application's real types.

### 6.3. Custom Deserializers and Cacheability

Custom deserializers can be reused if designed to be stateless or hold immutable configuration. If a deserializer needs per-property configuration, Jackson can contextualize it to create an appropriate instance.

Do not store parsers, request contexts, or data from previous deserializations in mutable fields of a deserializer. Handlers are cached and can be invoked across multiple requests/threads.

## 7. Caches Are Not Data Caches and Do Not Guarantee Zero Allocation

Distinguish three kinds of caches:

| Kind | What Is Held | Provided by Default Jackson Databind? |
|---|---|---|
| Serializer/deserializer cache | Handlers to convert a `JavaType` | Yes |
| Object/data cache | Previously read objects or written JSON | Not the role of serializer cache |
| Application cache | Business results, responses, lookups | Designed by the application |

Example:

~~~java
String json1 = mapper.writeValueAsString(user);
String json2 = mapper.writeValueAsString(user);
~~~

Jackson can reuse the serializer, yet still generates output for both `json1` and `json2`. If you want to cache serialized response bytes, the application needs its own cache with invalidation, keys, access control, and freshness handling.

Do not confuse the serializer cache with an HTTP response cache or database cache.

## 8. Where Does First-Use Initialization Spend Time?

The cold path can include multiple costs simultaneously:

- Initializing `ObjectMapper` and factory.
- Registering modules and configuration.
- First-time class loading and dependency loading.
- Bean and annotation introspection.
- Building the serializer/deserializer graph.
- Resolving subtypes, generic types, and custom handlers.
- Initializing parser/generator buffers or symbol tables.
- JVM JIT compilation and class initialization.

Not all of this cost happens in the `ObjectMapper` constructor. Many serializers/deserializers are built lazily when the application first uses the corresponding type.

Therefore, timing `new ObjectMapper()` does not fully represent the cold cost of the first serialization.

### 8.1. Cold Start Differs from Steady State

Consider a service starting up and receiving its first request:

~~~text
Startup
  |
  v
Create/configure ObjectMapper
  |
  v
First request for Order
  |
  +-- introspect Order
  +-- build Order serializer/deserializer
  +-- resolve nested types
  +-- populate caches
  |
  v
Subsequent requests
  |
  +-- cache lookup
  +-- process values/tokens
  |
  v
Steady state
~~~

If a system has many rarely used payload types, cold costs can surface sporadically throughout the application's lifetime as each type is first encountered, not solely right after startup.

### 8.2. Warm-Up Can Reduce First-Request Latency

If several critical types are almost certain to be used, the application can proactively serialize/deserialize a small fixture after configuring the mapper to trigger handler creation.

Example:

~~~java
void warmUp(ObjectMapper mapper) throws JsonProcessingException {
    mapper.writerFor(Order.class)
            .writeValueAsBytes(new Order());

    mapper.readerFor(Order.class)
            .readValue("{\"id\":\"warmup\"}");
}
~~~

This snippet only illustrates the idea; warm-up JSON must be valid for real DTOs. Warm-up should run before readiness marks the service ready for traffic if startup latency permits.

Warm-up incurs CPU and allocation at startup. If there are thousands of rarely used types, warming up all of them can prolong startup and raise memory usage. Warm up only critical root types identified by measurement.

## 9. Why Reuse ObjectMapper?

`ObjectMapper` is the configuration and coordination hub for serializer/deserializer caches. Creating new mappers repeatedly deprives the application of handler reuse and duplicates configuration cost.

A common pattern:

~~~java
public final class JsonSupport {
    private static final ObjectMapper MAPPER =
            JsonMapper.builder()
                    .addModule(new JavaTimeModule())
                    .build();

    private static final ObjectWriter ORDER_WRITER =
            MAPPER.writerFor(Order.class);

    private static final ObjectReader ORDER_READER =
            MAPPER.readerFor(Order.class);

    private JsonSupport() {
    }

    public static byte[] writeOrder(Order order)
            throws JsonProcessingException {
        return ORDER_WRITER.writeValueAsBytes(order);
    }

    public static Order readOrder(byte[] json)
            throws IOException {
        return ORDER_READER.readValue(json);
    }
}
~~~

Once the mapper is fully configured, Jackson permits reusing it across multiple threads. `ObjectReader` and `ObjectWriter` are immutable configuration objects suitable for holding and reusing for specific types/operations.

### 9.1. Finish Configuration Before Use

Do not:

~~~java
ObjectMapper mapper = sharedMapper;
mapper.registerModule(new JavaTimeModule());
~~~

if `sharedMapper` is already being used by other requests. Mutating mapper configuration after use begins can lead to unpredictable behavior and caches inconsistent with expectations.

Register modules, mix-ins, visibility, naming strategies, serializers/deserializers, and features before publishing the mapper to threads.

### 9.2. Do Not Create Mappers Inside Record-Processing Loops

Bad example:

~~~java
for (Event event : events) {
    ObjectMapper mapper = new ObjectMapper();
    output.add(mapper.writeValueAsString(event));
}
~~~

Better example:

~~~java
ObjectMapper mapper = sharedConfiguredMapper;

for (Event event : events) {
    output.add(mapper.writeValueAsString(event));
}
~~~

With the mapper reused, `Event` and related serializers have the chance to be cached after the first call.

### 9.3. `ObjectMapper.copy()` Also Creates a New Mapper

Copying a mapper can be useful when independent configuration is required, but do not call `copy()` per request expecting shared caches. A copied mapper has its own lifecycle/cache. If multiple policies are needed, create a fixed set of mappers per trust boundary or format, configure them once, and reuse them.

## 10. `ObjectReader` and `ObjectWriter` Pin Type and Configuration

`ObjectReader`/`ObjectWriter` allow preparing specific read/write configurations:

~~~java
ObjectReader orderReader = mapper.readerFor(Order.class);
ObjectWriter orderWriter = mapper.writerFor(Order.class);

Order order = orderReader.readValue(json);
byte[] bytes = orderWriter.writeValueAsBytes(order);
~~~

They are immutable and thread-safe, so they can be shared. They help:

- Avoid repeatedly creating readers/writers at every call site.
- Pin the root type explicitly.
- Separate formats/configurations by use case.
- Make serialization/deserialization contracts easy to review.
- Combine with schemas, views, or specific features without changing the global mapper.

Creating a new `ObjectReader`/`ObjectWriter` is usually lighter than creating a new `ObjectMapper`, though if a configuration is used repeatedly, retaining the instance keeps code clear and avoids unnecessary object creation.

## 11. Multiple Mappers Can Fragment Caches

An application might have mappers for JSON, YAML, and CSV:

~~~java
ObjectMapper jsonMapper = JsonMapper.builder().build();
XmlMapper xmlMapper = new XmlMapper();
YAMLMapper yamlMapper = new YAMLMapper();
CsvMapper csvMapper = new CsvMapper();
~~~

These mappers/format factories maintain separate configurations and caches. If the same DTO is used across multiple mappers, each mapper may need to build its own handlers for the respective format.

This is normal because JSON generators, XML token adapters, YAML backends, and CSV schemas behave differently. Do not attempt to share a single serializer cache across formats.

However, do not create multiple mappers for the same format merely because each service wants a couple of different features. Use `ObjectReader`/`ObjectWriter` or configure mappers per boundary to minimize the number of mappers retained.

## 12. Reflection and Accessor Optimization

Once a serializer is built and cached, reading properties can still contribute to per-object cost. Jackson can use reflection-based accessors; optimization modules can alter how getters/setters are invoked.

Two modules used in the Jackson ecosystem:

- **Afterburner:** generates bytecode to support faster property access for certain bean types.
- **Blackbird:** uses `MethodHandle` mechanisms on modern JVMs to optimize property access where applicable.

Support and effectiveness depend on Jackson version, JDK, class visibility, module system, model types, and workload. Do not register an optimization module simply because a generic benchmark from another project showed improvement.

### 12.1. Example Registering Afterburner

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new AfterburnerModule())
        .build();
~~~

### 12.2. Example Registering Blackbird

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new BlackbirdModule())
        .build();
~~~

These two examples are alternatives to evaluate based on your application's dependencies and JDK. Do not register both together by default. Check compatibility documentation for the chosen module and measure results with real models.

### 12.3. Limitations to Check

Accessor optimization can be affected by:

- Non-public classes or members.
- Packages/modules not opened for required access.
- Environment security and class-loading constraints.
- Native image or AOT compilation.
- Special constructor/record/creator patterns.
- Custom serializers/deserializers that already replace default access paths.
- Module version incompatibilities with Jackson core/databind.

If an optimization module cannot access a member, it may fall back or throw an error depending on module/version. Run integration tests on the exact production JDK and runtime.

### 12.4. Optimizing Accessors Does Not Remove Formatting Costs

Even when getters/setters are faster, Jackson still must handle tokens, escaping, number formatting, buffers, and I/O. If the bottleneck lies in output size or allocation, accessor modules may yield little noticeable improvement.

## 13. Mapper Features and Reflection

Some `MapperFeature` settings affect how Jackson discovers and accesses properties, for example:

- `AUTO_DETECT_FIELDS`.
- `AUTO_DETECT_GETTERS`.
- `AUTO_DETECT_IS_GETTERS`.
- `AUTO_DETECT_SETTERS`.
- `USE_ANNOTATIONS`.
- `CAN_OVERRIDE_ACCESS_MODIFIERS`.
- `OVERRIDE_PUBLIC_ACCESS_MODIFIERS`.

These features primarily control introspection and visibility contracts. Disabling auto-detection can reduce the number of members examined in a model, yet that change can also make properties disappear from JSON. Never change them solely hoping for speed without verifying the schema.

Example explicit visibility configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .visibility(PropertyAccessor.ALL, JsonAutoDetect.Visibility.NONE)
        .visibility(PropertyAccessor.FIELD, JsonAutoDetect.Visibility.ANY)
        .build();
~~~

This configuration switches to broad field visibility. It changes the access contract and can access private fields depending on configuration/modules. Use it when you intentionally want a field-based model contract, not as a general micro-optimization.

### 13.1. Reflection and the Java Module System

On modern JDKs, strong encapsulation can restrict reflective access into certain packages/modules. `CAN_OVERRIDE_ACCESS_MODIFIERS` or calling `setAccessible` does not guarantee crossing module boundaries.

If Jackson cannot access constructors, fields, or methods, check:

- Are classes and members appropriately public?
- Do packages need opening via `module-info` or runtime options?
- Can the DTO use a public constructor/creator instead?
- Are you relying on private members of a third-party library?

Do not add broad `--add-opens` flags merely to hide a hard-to-access DTO design when a cleaner constructor/property API can be provided.

## 14. Cache Size and Memory Trade-Offs

Serializer/deserializer caches trade memory to save CPU on handler creation by retaining metadata and handlers. When an application uses many `JavaType`s, generic specializations, or dynamic models, cache entries can grow.

Key points to understand:

- Caches belong to each mapper/provider, not a JVM-wide cache shared across all `ObjectMapper`s.
- Frequently used types are likely to be reused.
- Non-cacheable or context-dependent handlers behave differently.
- Specific cache implementations and limits can change across Jackson versions.
- A long-lived mapper may retain metadata for many encountered types.
- Creating many mappers fragments caches and increases total memory.

Do not rely on a hardcoded cache capacity number taken from documentation for another version. If memory is a concern, measure the heap and check the exact Jackson version in use.

### 14.1. Dynamic Types and Cache Cardinality

If an application continuously generates proxy classes or dynamically specialized types, the cache may encounter many distinct `JavaType`s. A typical application with fixed DTOs rarely runs into major issues, whereas frameworks/plugin systems or runtime-generated classes can put pressure on caches.

Do not generate dynamic DTOs/classes per request just to represent data. Use stable structures like `Map`, `JsonNode`, or predefined models if the schema is genuinely dynamic.

### 14.2. Do Not Build Custom Serializer Caches at the Application Layer

Normally there is no need to write your own `Map<Class<?>, JsonSerializer<?>>` to cache handlers Jackson already manages. Self-caching risks breaking generic types, contextualization, thread safety, or classloader retention.

Build an application-level cache only for a concrete requirement where profiling proves Jackson's cache is insufficient. First, reuse the mapper properly.

## 15. Measuring Cold Start and Steady State with JMH

To evaluate reflection, caching, and first-use costs, use JMH instead of writing `System.nanoTime()` loops. JMH handles warmup, forks, measurements, and JVM optimization pitfalls better than manual benchmarks.

Measure at least:

1. Mapper construction.
2. First serialization/deserialization of a type.
3. Steady-state serialization/deserialization with a warmed mapper.
4. Workloads with nested graphs or batches.
5. Allocation and GC.
6. Small/large payloads matching real data.

### 15.1. Steady-State Benchmark

~~~java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class JacksonWarmBenchmark {

    private ObjectMapper mapper;
    private ObjectWriter writer;
    private ObjectReader reader;
    private Order sample;
    private byte[] json;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        mapper = configuredMapper();
        sample = sampleOrder();

        writer = mapper.writerFor(Order.class);
        reader = mapper.readerFor(Order.class);

        json = writer.writeValueAsBytes(sample);

        // Trigger handler creation before measurement begins.
        reader.readValue(json);
    }

    @Benchmark
    public byte[] serializeWarm() throws Exception {
        return writer.writeValueAsBytes(sample);
    }

    @Benchmark
    public Order deserializeWarm() throws Exception {
        return reader.readValue(json);
    }
}
~~~

The mapper and reader/writer are created in setup, and handlers are triggered before measurement. This benchmark approximates steady state rather than the first request.

### 15.2. Benchmarking Mapper Creation Plus First Write

~~~java
@State(Scope.Thread)
public class JacksonColdMapperBenchmark {

    private Order sample;

    @Setup(Level.Trial)
    public void setup() {
        sample = sampleOrder();
    }

    @Benchmark
    public byte[] createMapperAndWriteFirstTime() throws Exception {
        ObjectMapper mapper = configuredMapper();
        return mapper.writeValueAsBytes(sample);
    }
}
~~~

This benchmark measures mapper construction, configuration, and first serialization combined. Do not label the result "reflection cost only," as many other costs are included in the measurement.

### 15.3. Isolating First-Use Handler Cost with a Fresh Mapper

You can create a new mapper in invocation setup and measure the first write:

~~~java
@State(Scope.Thread)
public class JacksonFirstUseBenchmark {

    private ObjectMapper mapper;
    private Order sample;

    @Setup(Level.Trial)
    public void setupSample() {
        sample = sampleOrder();
    }

    @Setup(Level.Invocation)
    public void resetMapper() {
        mapper = configuredMapper();
    }

    @Benchmark
    public byte[] firstWriteForFreshMapper() throws Exception {
        return mapper.writeValueAsBytes(sample);
    }
}
~~~

In this approach, invocation setup time is excluded from the benchmark method per JMH rules, while the first serialization is measured. However, per-invocation setup can affect CPU caches, GC, and overall harness overhead. Clearly document this as a first-use benchmark, not an end-to-end startup latency substitute.

If you need to measure first deserialization, create a new mapper per invocation and read the same valid JSON fixture.

### 15.4. Do Not Mix Cold and Warm in a Single Number

If a benchmark runs multiple iterations on the same mapper without resetting caches, only the first iteration may be cold; later iterations are already warm. The average will accurately represent neither cold start nor steady state.

Name benchmarks clearly, use appropriate state/setup, and report each category separately.

## 16. Designing Fair Benchmarks

A useful benchmark must keep comparison conditions equivalent:

- Same JDK, Jackson version, and dependencies.
- Same models and input data.
- Same modules and feature configuration.
- Same payload size.
- Same output type (`byte[]` vs `String`).
- Same record count and object graph depth.
- Same warmup/fork/measurement settings.
- Run on a relatively idle machine.
- Record JVM flags and hardware.

When comparing the default mapper with Afterburner/Blackbird, change only the accessor module and keep all other factors identical.

### 16.1. Measure Allocation, Not Only Time

Use JMH's GC profiler:

~~~text
java -jar target/benchmarks.jar JacksonWarmBenchmark -prof gc
~~~

Allocation/op and GC metrics reveal whether an optimization module reduces execution time at the cost of allocating extra objects. A faster run with sharply higher allocation can cause heap pressure in production.

### 16.2. Avoid Unrepresentative Benchmarks

Common mistakes:

- Serializing a tiny object and extrapolating to large payloads.
- Using a fresh mapper in a steady-state benchmark.
- Using a warmed mapper in a cold-start benchmark.
- Failing to consume results so the JVM optimizes away the work.
- Timing manually with a loop and `nanoTime` without warming up the JVM.
- Running benchmarks concurrently with builds or heavy CPU tasks.
- Looking only at averages while ignoring tail latency and allocation.
- Comparing two configurations with unintended differences in modules/features.

JMH addresses several harness pitfalls, yet it still cannot pick the right workload for your application. Payloads and models must still represent reality.

## 17. Reading Results: Cold Latency, Throughput, and Allocation

A result table should separate:

| Metric | Meaning | Used to Evaluate |
|---|---|---|
| First-use latency | Time of first use for a type | Startup/first request |
| Average time | Average time per operation | Steady-state cost |
| Throughput | Operations/second | Batch or service capacity |
| p50/p95/p99 | Latency distribution | Production tail latency |
| Allocation/op | Bytes allocated per operation | Heap/GC pressure |
| GC count/time | GC frequency and duration | Long-running impact |
| Mapper startup time | Time to create/configure mapper | Application startup |

JMH microbenchmarks provide averages and throughput; production request tail latency should be measured at the service layer with appropriate telemetry. Do not extrapolate production p99 from a microbenchmark alone.

### 17.1. Interpreting Results

- High cold, low warm: handler construction/introspection may be notable; consider warming up critical types.
- Both cold and warm high: per-value cost, payload, custom handlers, or I/O may be the bottleneck.
- Time drops but allocation rises: check GC and concurrent load.
- Afterburner/Blackbird improves little: accessor reflection is not the bulk of total cost.
- New mapper per request clearly slow: reusing the mapper may be the highest-impact change.
- Good warm throughput yet high production p99: look for contention, I/O, GC, outlier payloads, or queueing outside Jackson.

There is no fixed speedup percentage applicable to every model. Results depend on JDK, Jackson version, DTO structure, modules, and data size.

## 18. Is Startup Warm-Up Worth Doing?

Warm-up is useful when:

- Several root types are guaranteed to be used right after readiness.
- First-request latency is an important requirement.
- Handler construction for those types has a measurable cost.
- Startup has sufficient CPU and time budget for warm-up.
- Warm-up payloads trigger no business side effects.

Warm-up is less useful when:

- The application has thousands of rarely used types.
- Handlers are created quickly and first-use latency is negligible.
- Startup time matters more than the first request.
- Warm-up would build huge graphs or call external services.
- The system autoscales aggressively and warm-up substantially increases startup CPU.

### 18.1. Warm-Up Is Not a Benchmark

Application warm-up shifts part of first-use cost prior to readiness. JMH warmup brings the JVM to a steady state before measurement. These two goals are distinct and do not substitute for one another.

### 18.2. Warm-Up Must Be Safe and Deterministic

Use small internal fixtures, make no database calls, emit no events, and execute no side effects. You can use configured `ObjectReader`/`ObjectWriter` instances to trigger handler creation for critical root types.

There is no need to keep warm-up JSON results in business caches. Simply trigger handler creation and discard the output.

## 19. When Should the Streaming API Be Used?

If the application must process a vast number of simple records and does not need a full object graph, the Jackson Streaming API can reduce databinding and allocation overhead.

Databinding:

~~~java
Order order = mapper.readValue(json, Order.class);
~~~

Streaming:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    while (parser.nextToken() != null) {
        // Process tokens manually according to known schema.
    }
}
~~~

Streaming eliminates some POJO creation and property-binding overhead, but makes code more complex as the application must manage token state, validation, and error paths itself. Do not rewrite an entire application to streaming just because a microbenchmark looks faster.

For YAML/CSV, dataformat modules have their own parsers/generators; benchmark the exact format and workload. `CsvMapper` also carries schema and row-mapping costs, and YAML has parser-backend and scalar handling costs. JSON benchmark results do not automatically represent YAML or CSV.

## 20. Impact of Annotations, Polymorphism, and Custom Handlers

Certain configurations make handlers more complex:

- `@JsonTypeInfo` and subtype resolution.
- `@JsonIdentityInfo` and object ID handling.
- `@JsonFormat` for dates/numbers.
- `@JsonView` and property filters.
- `@JsonInclude` and null suppression.
- Custom serializers/deserializers.
- Contextual serializers/deserializers.
- Mix-ins and `BeanSerializerModifier`/`BeanDeserializerModifier`.

These features can add metadata or processing branches during handler construction and per-value processing. Do not strip them out merely for speed if they are part of the contract.

Benchmark realistic models carrying the annotations/modules actually in use. A trivial POJO benchmark does not represent a payload with polymorphic graphs or custom conversions.

## 21. Configuration and Reuse for YAML/CSV Formats

`YAMLMapper`, `CsvMapper`, and `XmlMapper` are all built on Jackson Databind yet have dedicated factories/parsers/generators. Create each mapper per format, configure modules and schemas once, and reuse them.

Example:

~~~java
public final class DataMappers {
    public static final YAMLMapper YAML = createYamlMapper();
    public static final CsvMapper CSV = createCsvMapper();

    private DataMappers() {
    }

    private static YAMLMapper createYamlMapper() {
        YAMLMapper mapper = new YAMLMapper();
        mapper.registerModule(new JavaTimeModule());
        return mapper;
    }

    private static CsvMapper createCsvMapper() {
        CsvMapper mapper = new CsvMapper();
        mapper.registerModule(new JavaTimeModule());
        return mapper;
    }
}
~~~

For CSV, retain `CsvSchema`/`CsvSchema.Builder` per file contract and reuse the built schema where appropriate. Do not build new schemas and mappers for every row.

For YAML, use a configured mapper and avoid creating a new `YAMLFactory`/mapper on every file read. If boundaries require different policies, maintain a fixed set of policy-specific mappers instead of creating mappers per request.

## 22. Monitoring Performance in Production

Microbenchmarks measure a code snippet under controlled conditions. Production telemetry shows the impact on real requests.

You can monitor:

- Serialization/deserialization duration by root type or endpoint.
- Payload size.
- Number of records in batches.
- Service allocation/GC.
- First request after deployment or scale-up.
- Mapping and custom-handler error rates.
- CPU time by endpoint if profiling allows.

Do not log raw JSON or sensitive values just to measure performance. Tag metrics by a bounded set of types/routes, avoiding dynamic class names or user-supplied data as metric labels that cause high cardinality.

If first-use measurement is needed, record when a mapper/type is first used or run startup warm-up with its own metric. Do not add synchronous logging on every property, as logging itself will skew measurements.

## 23. Common Optimization Mistakes

**Creating a new `ObjectMapper` per request.** Serializer/deserializer caches are never reused. Configure the mapper once and share it.

**Assuming the serializer cache stores JSON output.** The cache holds handlers; each object is still read and written afresh.

**Measuring cold and warm together in one benchmark.** Subsequent iterations hit the cache so results no longer reflect first-use.

**Timing `new ObjectMapper()` and calling it first-serialization cost.** Serializers are often created lazily; include the first write/read.

**Assuming reflection re-runs completely on every call.** Introspection/handler construction is normally cached; per-value accessors and binding still run.

**Enabling Afterburner/Blackbird without benchmarking.** Effectiveness depends on JDK, model, and workload; modules can face class-access restrictions.

**Changing visibility for speed and dropping properties.** `MapperFeature` is part of the mapping contract; test schemas before changing it.

**Creating too many mappers per service/request.** Caches fragment, raising memory and startup costs.

**Warming up every type on the classpath.** Startup slows and memory rises without helping rarely used types.

**Writing your own serializer cache.** Risks bypassing contextualization, generic type handling, and thread safety already managed by Jackson.

**Optimizing reflection when I/O or payload size is the bottleneck.** Profile the whole pipeline before choosing a solution.

**Looking only at average latency.** Tail latency, allocation, and GC may still be poor.

## 24. Process for Evaluating Costs and Selecting Optimizations

When Jackson is suspected of being slow:

1. Identify the exact operation: serialize or deserialize, which format, which root type.
2. Reuse a configured mapper and compare against the current setup.
3. Measure mapper construction separately.
4. Measure first-use serializer/deserializer with a fresh mapper.
5. Measure steady state with a warmed mapper.
6. Use realistic payloads including nested objects, collections, strings, and scalars.
7. Measure allocation/GC alongside duration.
8. Check whether mappers are being recreated or copied too often.
9. If accessors remain the bottleneck, benchmark Afterburner/Blackbird appropriate for your JDK.
10. Consider streaming only when measured gains outweigh added complexity.
11. Warm up critical root types if first-request latency must be lowered.
12. Run integration/performance tests on the production JDK, Jackson version, and format provider.
13. Preserve mapping contracts and check for regressions after every optimization.

## 25. Conclusion

Jackson's reflection/introspection cost is heavily concentrated in building the serializer/deserializer the first time a `JavaType` is used. The serializer cache and deserializer/root cache allow the mapper to reuse handlers, so subsequent calls generally avoid most metadata-construction cost. Nevertheless, every object still must be traversed, properties read or assigned, tokens parsed/formatted, and output written. The cache does not store JSON results or deserialized objects.

The most fundamental optimization is to fully configure `ObjectMapper` once and reuse it, while keeping `ObjectReader`/`ObjectWriter` instances for frequently used root types. Warm up critical types only when first-request latency is genuinely significant. If accessor reflection still accounts for a large share after profiling, benchmark Afterburner or Blackbird on the exact JDK/model; if costs sit in object graphs, allocation, or I/O, address that bottleneck directly.

Separate cold-start benchmarks from steady-state benchmarks using JMH, measure both time and allocation/GC, and use payloads representative of the application. Microbenchmarks do not replace production telemetry, yet combining both enables the team to decide whether accessor optimization, warm-up, streaming, or simply proper mapper reuse is needed.

## References

- [Jackson Databind — ObjectMapper API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html)
- [Jackson Databind — SerializerCache API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ser/SerializerCache.html)
- [Jackson Databind — DeserializerCache API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/deser/DeserializerCache.html)
- [Jackson Databind — ObjectReader API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectReader.html)
- [Jackson Databind — ObjectWriter API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectWriter.html)
- [Jackson Afterburner module](https://github.com/FasterXML/jackson-modules-base/tree/2.x/afterburner)
- [Jackson Blackbird module](https://github.com/FasterXML/jackson-modules-base/tree/2.x/blackbird)
- [OpenJDK JMH](https://github.com/openjdk/jmh)
