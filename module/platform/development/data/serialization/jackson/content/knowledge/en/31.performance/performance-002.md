# Reusing Stably Configured Mappers, Readers, and Writers

Jackson is designed to process JSON efficiently when configuration components are reused. In a Java application, `ObjectMapper` manages configuration, modules, serializers/deserializers, and the metadata caches required to convert between JSON and objects. If you create a new mapper for every request or invocation, the application repeats significant initialization work and loses the benefit of these caches.

An effective way to organize this is to **create and configure `ObjectMapper` once at startup, then reuse it; pre-create `ObjectReader` and `ObjectWriter` instances for frequently used types and policies**. Readers and writers are immutable, lightweight configuration objects that are safe to share across multiple threads. When a small variation is needed for an operation, you can derive a new reader/writer using `with(...)` methods without mutating the shared mapper.

Performance does not come solely from holding a static `ObjectMapper` variable. You must complete configuration before the mapper is used, avoid changing global configuration per request, distinguish shareable readers/writers from a reader holding a mutable object to update, and measure with realistic workloads before optimizing further.

## 1. Components in the JSON Processing Lifecycle

Jackson provides multiple classes at different levels of responsibility:

| Component | Responsibility | Typical Usage |
|---|---|---|
| `JsonFactory` | Creates parsers and generators for a JSON format | Reused along with the configured mapper/factory |
| `ObjectMapper` | Configures databinding, modules, serializers/deserializers, and reads/writes objects | Created once per stable configuration set |
| `ObjectReader` | Read configuration for a target type and deserialization options | Reused for a type of request/message |
| `ObjectWriter` | Write configuration for a source type and serialization options | Reused for a type of response/event |
| `JsonParser` | Reads tokens from a specific input | Created per document/stream, closed after use |
| `JsonGenerator` | Writes tokens to a specific output | Created per document/stream, closed after use |

A typical processing flow looks like:

~~~text
Application startup
      |
      v
Create JsonFactory / ObjectMapper
      |
      +-- register modules
      +-- configure features
      +-- configure naming, mix-ins, subtypes...
      |
      v
Create commonly used ObjectReader / ObjectWriter
      |
      v
Many requests or messages
      |
      +-- reader.readValue(input)
      +-- writer.writeValue(output)
      |
      v
Close input/output according to resource ownership
~~~

`ObjectMapper` holds shared configuration and caches resolved serializers/deserializers. Readers and writers hold configuration for a specific read/write operation. Parsers and generators are working objects bound to the data of a single read/write; do not keep an open parser and share it across multiple requests.

## 2. Why Not Create an ObjectMapper for Every Operation?

Code that looks convenient but is unsuitable for hot processing paths:

~~~java
public OrderResponse handle(String json) throws IOException {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.readValue(json, OrderResponse.class);
}
~~~

Each time the method is called, the application creates a new mapper. The mapper has to set up its factory, configuration, and internal structures. The new instance's serializer/deserializer caches cannot benefit from previous calls. If the mapper also registers modules, mix-ins, or custom serializers, that setup work is repeated too.

This may be acceptable in a small script or an isolated test, but should not be used in controllers, consumers, batch processors, or frequently invoked services.

Instead, create the mapper at application scope:

~~~java
public final class JsonSupport {
    private JsonSupport() {
    }

    public static final ObjectMapper MAPPER = new ObjectMapper();
}
~~~

Then reuse it:

~~~java
public OrderResponse handle(String json) throws IOException {
    return JsonSupport.MAPPER.readValue(json, OrderResponse.class);
}
~~~

This example illustrates lifecycle, though in real applications you should use a centralized configuration point without necessarily exposing a global mutable mapper publicly. Dependency injection or a mapper-configuring factory is usually easier to govern.

## 3. ObjectMapper Is Thread-Safe Once Configuration Is Complete

`ObjectMapper` is designed to be used concurrently from multiple threads, provided **all configuration is performed before read/write operations begin**.

Configuration operations typically include:

- Registering modules.
- Registering mix-ins and subtypes.
- Enabling/disabling `SerializationFeature` or `DeserializationFeature`.
- Configuring naming strategies.
- Configuring visibility, coercion, and inclusion.
- Configuring custom serializers/deserializers.
- Configuring type resolvers and related policies.

A typical startup configuration:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JsonConfiguration {
    private JsonConfiguration() {
    }

    public static ObjectMapper createMapper() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .build();
    }
}
~~~

Once `createMapper()` returns the finished mapper, the application can share that instance. Do not change features or register modules while requests are running.

### 3.1. Do Not Mutate Mapper Configuration Per Request

An anti-pattern is toggling features on a singleton mapper per request:

~~~java
// Do not do this on a mapper shared across multiple requests.
mapper.enable(SerializationFeature.INDENT_OUTPUT);
String json = mapper.writeValueAsString(response);
mapper.disable(SerializationFeature.INDENT_OUTPUT);
~~~

If two threads run concurrently, one request may observe configuration just changed by another request. Output becomes timing-dependent and hard to reproduce.

Use `ObjectWriter` as a local variant:

~~~java
ObjectWriter compactWriter = mapper.writer();
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();

String compact = compactWriter.writeValueAsString(response);
String pretty = prettyWriter.writeValueAsString(response);
~~~

Similarly, use `ObjectReader` for different read policies instead of mutating features on a shared mapper.

### 3.2. Custom Serializers/Deserializers Must Also Be Concurrency-Safe

A thread-safe mapper does not automatically make every custom component thread-safe. Serializers/deserializers can be cached and invoked concurrently. Therefore:

- Prefer stateless implementations.
- Do not store current-request data in mutable fields.
- Do not share `SimpleDateFormat` or unsafe mutable objects across calls.
- If an internal cache is needed, use concurrent data structures with an appropriate size bound.
- Do not modify serializer configuration after registration.

Local variables inside `serialize()` or `deserialize()` are usually the right choice. If a custom component holds configuration state, make that instance immutable when configuring the mapper.

## 4. ObjectReader and ObjectWriter Are Immutable Configurations

`ObjectReader` and `ObjectWriter` are designed for reuse. They hold read/write settings such as root type, features, format, injectable values, or other options. Methods like `with(...)` and `without(...)` return a new reader/writer with the variant configuration; the original instance is unchanged.

Example:

~~~java
ObjectReader strictOrderReader = mapper.readerFor(OrderRequest.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter orderWriter = mapper.writerFor(OrderResponse.class)
        .without(SerializationFeature.INDENT_OUTPUT);
~~~

Both instances can be used from multiple threads when their configuration is stable and the underlying serializers/deserializers are also concurrency-safe.

### 4.1. Creating a Reader by Target Type

~~~java
ObjectReader orderReader = mapper.readerFor(OrderRequest.class);
ObjectReader eventReader = mapper.readerFor(DomainEvent.class);
~~~

Then read multiple inputs:

~~~java
OrderRequest first = orderReader.readValue(firstJson);
OrderRequest second = orderReader.readValue(secondJson);
~~~

The reader already knows the target type and required settings. This makes the code clearly express each read path's contract and avoids repeating type selection in multiple places.

For generic types:

~~~java
ObjectReader pageReader = mapper.readerFor(
        new TypeReference<ApiEnvelope<List<OrderResponse>>>() {}
);
~~~

Or construct a `JavaType` once:

~~~java
JavaType pageType = mapper.getTypeFactory()
        .constructParametricType(
                ApiEnvelope.class,
                mapper.getTypeFactory().constructCollectionType(
                        List.class,
                        OrderResponse.class
                )
        );

ObjectReader pageReader = mapper.readerFor(pageType);
~~~

Using a reader bound to the generic type avoids repeating type-construction logic and clarifies the expected data type. If the generic type is used frequently on hot paths, keep the corresponding reader as a shared field.

### 4.2. Creating a Writer by Root Type

~~~java
ObjectWriter responseWriter = mapper.writerFor(OrderResponse.class);
ObjectWriter eventWriter = mapper.writerFor(DomainEvent.class);
~~~

Write output:

~~~java
String responseJson = responseWriter.writeValueAsString(response);
String eventJson = eventWriter.writeValueAsString(event);
~~~

`writerFor()` declares the root type for serialization. This is especially useful when serialization must conform to a contract type, such as a polymorphic interface. Choose the exact root type the contract requires.

### 4.3. Readers/Writers for Multiple Output Formats

You can create separate writers for compact and pretty output:

~~~java
ObjectWriter compact = mapper.writerFor(OrderResponse.class);
ObjectWriter pretty = mapper.writerFor(OrderResponse.class)
        .withDefaultPrettyPrinter();
~~~

Compact output suits inter-service communication or constrained storage; pretty output suits development logs, configuration files, or documentation. Do not enable pretty printing for all production payloads unnecessarily, because it increases output size and write cost.

## 5. Stable Application-Level Configuration Pattern

A straightforward way to organize this is to group the mapper and commonly used readers/writers into a single component:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JsonCodec {
    private final ObjectMapper mapper;
    private final ObjectReader orderRequestReader;
    private final ObjectReader eventReader;
    private final ObjectWriter orderResponseWriter;
    private final ObjectWriter eventWriter;

    public JsonCodec() {
        this.mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .build();

        this.orderRequestReader = mapper.readerFor(OrderRequest.class);
        this.eventReader = mapper.readerFor(DomainEvent.class);
        this.orderResponseWriter = mapper.writerFor(OrderResponse.class);
        this.eventWriter = mapper.writerFor(DomainEvent.class);
    }

    public OrderRequest readOrderRequest(String json) throws IOException {
        return orderRequestReader.readValue(json);
    }

    public DomainEvent readEvent(String json) throws IOException {
        return eventReader.readValue(json);
    }

    public String writeOrderResponse(OrderResponse response) throws IOException {
        return orderResponseWriter.writeValueAsString(response);
    }

    public String writeEvent(DomainEvent event) throws IOException {
        return eventWriter.writeValueAsString(event);
    }
}
~~~

`JsonCodec` can be instantiated once and injected into services. The mapper and readers/writers are `final` fields that do not change during request processing. The methods only use the pre-configured readers/writers.

In a Spring application, this component can be a singleton bean. If the project already uses an `ObjectMapper` configured by Spring Boot, reuse the framework-managed mapper or inject that `ObjectMapper` into the codec. Avoid creating a separate manual mapper inside each service because it may omit modules, customizers, naming strategies, and framework settings.

## 6. Configuring via Dependency Injection

In framework-based applications, the proper place to configure the mapper is the composition root or bean configuration.

Spring example:

~~~java
@Configuration
public class JacksonConfiguration {
    @Bean
    public ObjectMapper applicationObjectMapper() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .build();
    }

    @Bean
    public ObjectReader orderRequestReader(ObjectMapper mapper) {
        return mapper.readerFor(OrderRequest.class);
    }

    @Bean
    public ObjectWriter orderResponseWriter(ObjectMapper mapper) {
        return mapper.writerFor(OrderResponse.class);
    }
}
~~~

If Spring Boot already provides an auto-configured mapper, check the existing configuration mechanism before declaring a new `ObjectMapper` bean. Declaring your own bean may alter or replace auto-configuration depending on version and conditions. In many projects, using `Jackson2ObjectMapperBuilderCustomizer`, `Module` beans, or framework-supported customization mechanisms keeps configuration more consistent.

Do not create a mapper in the constructor of a request-scoped controller or inside a service method. The mapper should have application lifetime; frequently used readers/writers can be singleton beans or `final` fields on a codec.

## 7. Creating Reader Variants Without Modifying the Mapper

`ObjectReader` has methods to create variants for features, schemas, injectable values, and other options. Because readers are immutable, you can create variants wherever needed:

~~~java
ObjectReader baseReader = mapper.readerFor(ImportRecord.class);

ObjectReader tolerantReader = baseReader
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectReader strictReader = baseReader
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

This example keeps the same mapper and target type, while the two readers enforce different unknown-property policies. Use two policies like this only when there are genuinely two distinct input contracts—for instance, a legacy integration allowing extension fields while internal requests require a strict schema.

Do not create thousands of variants driven by user-supplied data. Readers/writers are lightweight, yet an unbounded cache keyed by client-controlled values can still retain memory unnecessarily. Cache a finite, explicitly named set of configurations; less common variants can be created on the fly.

## 8. Creating Writer Variants Without Modifying the Mapper

Similarly, `ObjectWriter` can create variants by feature:

~~~java
ObjectWriter baseWriter = mapper.writerFor(AuditEvent.class);

ObjectWriter compactWriter = baseWriter
        .without(SerializationFeature.INDENT_OUTPUT);

ObjectWriter prettyWriter = baseWriter
        .with(SerializationFeature.INDENT_OUTPUT);
~~~

Or:

~~~java
ObjectWriter prettyWriter = mapper.writerFor(AuditEvent.class)
        .withDefaultPrettyPrinter();
~~~

Each variant has its own configuration without mutating the base writer or the shared mapper. This is the right way to choose output formats by purpose without introducing race conditions.

Do not toggle `SerializationFeature` on a singleton mapper inside a method. Mutating global configuration while other threads are serializing can lead to inconsistent output.

## 9. `readerForUpdating()` Requires Caution

A normal `ObjectReader` can be shared because it holds immutable configuration. However, a reader created via:

~~~java
ObjectReader updateReader = mapper.readerForUpdating(existingObject);
~~~

retains a reference to the target object to be updated. If `existingObject` is mutable and accessed by multiple threads, that reader is no longer purely request-independent configuration. Sharing it can cause multiple operations to write into the same object.

Do not keep a reader bound to a mutable entity/user object as a singleton. Create the update reader at the point where the specific object is processed:

~~~java
public void applyPatch(UserProfile profile, String patchJson)
        throws IOException {
    mapper.readerForUpdating(profile).readValue(patchJson);
}
~~~

Or keep a base reader for the type and use the per-target update API where appropriate. The key is never to share a mutable target beyond its synchronization scope and business lifecycle.

An `ObjectReader` being configuration-immutable does not mean the target object it references is immutable or concurrency-safe.

## 10. `ObjectMapper.copy()` Is Not a Cheap Per-Request Variant Mechanism

You can copy a mapper:

~~~java
ObjectMapper copy = mapper.copy();
~~~

This creates a new mapper with copied configuration, but it should not be used on hot paths just to toggle a feature. Copying a mapper is expensive and roughly comparable in relative cost to initializing a new mapper; it is not a lightweight reader/writer.

If you only need to change read/write features, use:

~~~java
ObjectReader reader = mapper.readerFor(Request.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter writer = mapper.writerFor(Response.class)
        .withDefaultPrettyPrinter();
~~~

If the application genuinely needs two independent configuration sets—for example, a public JSON API mapper and an internal snapshot reader mapper—create two separate mappers once at startup. Do not copy a mapper per message.

## 11. Reusing JsonFactory and Avoiding Unnecessary Parser/Generator Creation

`ObjectMapper` normally manages its own `JsonFactory`. The factory creates `JsonParser` instances to read input and `JsonGenerator` instances to write output. Reusing the mapper also reuses the factory and its internal buffering mechanisms.

There is no need to create a new factory for each serialization:

~~~java
// No need to create a new factory on every call.
JsonFactory factory = new JsonFactory();
ObjectMapper mapper = new ObjectMapper(factory);
~~~

Instead, create the mapper once:

~~~java
JsonFactory factory = new JsonFactory();
ObjectMapper mapper = new ObjectMapper(factory);
~~~

Then call `readValue()` or `writeValue()` for each input/output. The mapper creates the necessary parser/generator for the operation and manages its lifecycle according to the API called.

If the application manually creates parsers/generators for streaming, create one instance per stream and close it properly. Do not share the same parser/generator across concurrent requests. Factory settings (such as stream constraints and parser/generator features) must be finalized before use.

## 12. Register Modules and Custom Configuration Only Once

Module registration normally takes place at startup:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .addModule(new Jdk8Module())
        .build();
~~~

Do not call `registerModule()` per request. Doing so both repeats setup work and mutates a mapper already in use. If different modules are needed for a different trust boundary, create a separate mapper with a defined module set.

`findAndRegisterModules()` can discover modules automatically via Java `ServiceLoader`:

~~~java
ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
~~~

Use this when you want auto-discovery at startup. For systems requiring easily auditable configuration, explicit registration is usually clearer because it directly shows which modules are allowed to participate. Whichever approach you choose, do it only once before the mapper is used.

## 13. Serializer/Deserializer Caches Are Not JSON Result Caches

`ObjectMapper` maintains internal caches for built/resolved serializers and deserializers. These caches store metadata and conversion logic per Java type, allowing subsequent operations to avoid repeating introspection and setup work.

This does not mean Jackson caches the JSON output of an object. If you serialize a continuously changing object, the mapper still reads the object's state and writes fresh output. If the application wants to cache serialized payloads, that is a separate caching layer requiring its own keys, invalidation, and consistency policy.

You should also avoid building your own separate serializer/deserializer cache without a specific reason. Leverage the mapper's built-in cache first, and only optimize after profiling demonstrates that this specific cost is significant.

## 14. Typed Readers/Writers Make Code Clearer and Reduce Repetitive Work

Example without pre-creating a reader:

~~~java
OrderRequest request = mapper.readValue(json, OrderRequest.class);
~~~

Example using a typed reader:

~~~java
private final ObjectReader orderReader =
        mapper.readerFor(OrderRequest.class);

OrderRequest request = orderReader.readValue(json);
~~~

Both use the mapper's caching mechanism. A typed reader primarily provides reusable read configuration and makes the contract explicit; it does not guarantee every call is significantly faster across all workloads. Actual gains depend on call count, data types, modules, and payload processing cost.

Similarly for writers:

~~~java
private final ObjectWriter responseWriter =
        mapper.writerFor(OrderResponse.class);

String json = responseWriter.writeValueAsString(response);
~~~

Do not treat readers/writers as an automatic optimization that replaces profiling. They are valuable because configuration is stable, shareable, and reduces boilerplate; concrete performance gains should be measured.

## 15. Use the Right API for Large Data

Reusing a mapper does not eliminate the cost of constructing the entire object graph. If the payload is very large, reading the entire document into a `List` or `JsonNode` can consume substantial memory. In such cases, streaming or reading record by record may be more suitable.

Example reading a stream of multiple JSON values compatible with the sequence API:

~~~java
try (MappingIterator<OrderLine> rows = mapper
        .readerFor(OrderLine.class)
        .readValues(inputStream)) {
    while (rows.hasNextValue()) {
        OrderLine row = rows.nextValue();
        process(row);
    }
}
~~~

`MappingIterator` allows processing values one by one without holding the entire list in memory. Be clear about input framing: a single JSON array, multiple root JSON values, and NDJSON are different formats. Choose the API/parser matching the actual format.

Streaming also requires managing resources and mid-stream errors. When processing millions of records, consider batch size, transactions, backpressure, and how to resume if a record fails.

## 16. Avoid Intermediate Strings When Streams/Bytes Can Be Used

A processing path may create multiple copies of the data:

~~~java
String json = mapper.writeValueAsString(event);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
outputStream.write(bytes);
~~~

This path creates a `String` and then encodes the `String` into a byte array. If the final consumer accepts a stream or byte array, you can write directly:

~~~java
mapper.writeValue(outputStream, event);
~~~

Or:

~~~java
byte[] bytes = mapper.writeValueAsBytes(event);
~~~

Choose the API based on the destination. If you need to log/debug or manipulate text, `writeValueAsString()` fits. If you need to send an HTTP body via an `OutputStream`, writing directly can avoid an intermediate step. Measure in practice because HTTP frameworks may have their own buffering mechanisms.

On the read side, if data is already an `InputStream`, use stream overloads instead of reading the whole stream into a `String` before parsing, unless the application genuinely needs to retain the text content.

## 17. Avoid Round-Tripping Through JSON Unnecessarily

Another anti-pattern is serializing an object to a JSON string and parsing it back just to change types:

~~~java
String json = mapper.writeValueAsString(source);
Target target = mapper.readValue(json, Target.class);
~~~

If you only need to convert a Java object to another type according to Jackson rules, you can use:

~~~java
Target target = mapper.convertValue(source, Target.class);
~~~

`convertValue()` uses the internal databinding mechanism and avoids having the application create and parse an intermediate JSON string. Still, this remains a conversion with its own cost; do not treat it as a free object-copy mechanism. For critical business mappings, an explicit DTO mapper can be easier to control.

If source and target have different semantics, validate and map explicitly rather than relying on implicit coercion.

## 18. Do Not Create Unbounded Reader/Writer Caches

Readers and writers are lightweight, yet caching them for every arbitrary combination can lead to a large number of instances:

~~~java
// Do not create an unbounded cache keyed by client-controlled data.
Map<String, ObjectReader> readersByClientOption;
~~~

If clients can send arbitrary types, features, or format names that create new cache entries, the cache will grow indefinitely. Only cache variants belonging to a finite set defined by application code.

A reasonable cache set might include:

- Readers for common request DTOs.
- Readers for a published set of schemas/versions.
- Writers for response/event root types.
- Compact and pretty writers if both are actually used.

There is no need to pre-cache every possible variant upfront. `ObjectReader.with(...)` and `ObjectWriter.with(...)` are designed to construct new configurations lightly when needed.

## 19. Configure by Trust Boundary and Format

Do not use a single overly permissive mapper just to reuse it across every source. An application may need:

- A mapper for public JSON APIs.
- A mapper for internal messages.
- A mapper for YAML configuration.
- A mapper for import files with a different schema.

Each mapper can be configured once and reused. For instance, JSON and YAML use two different factories:

~~~java
ObjectMapper jsonMapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();

ObjectMapper yamlMapper = new ObjectMapper(new YAMLFactory())
        .registerModule(new JavaTimeModule());
~~~

Both mappers can share DTOs while having different parsers and scalar semantics. Do not swap a mapper's factory or format after it has been put into use; create a dedicated instance per format at startup.

If public and internal mappers have different subtype allowlists, coercion rules, or unknown-property policies, configure them separately. Reuse means reusing an instance within its proper policy boundary, not forcing all data sources onto a single configuration.

## 20. Configuring Readers/Writers for Contract Versions

If a service supports multiple request versions, you can create separate readers for each DTO/version:

~~~java
private final ObjectReader v1Reader =
        mapper.readerFor(CreateOrderV1.class);

private final ObjectReader v2Reader =
        mapper.readerFor(CreateOrderV2.class);
~~~

Similarly for writers:

~~~java
private final ObjectWriter v1Writer =
        mapper.writerFor(OrderResponseV1.class);

private final ObjectWriter v2Writer =
        mapper.writerFor(OrderResponseV2.class);
~~~

Separating readers/writers clarifies contracts and avoids changing naming strategies or global features between requests. If only a few features differ, you can create reader/writer variants with `with(...)`; if schemas differ significantly, separate DTOs are usually easier to manage.

Do not infer a version from an arbitrary field and then toggle global mapper configuration. Select the reader/DTO by route, media type, or an authenticated protocol version.

## 21. Measuring Performance Properly

Do not conclude how many times faster a shared mapper is from a single `System.nanoTime()` call. Results are easily skewed by JIT warmup, class loading, GC, payload size, and cache state.

When benchmarking:

1. Use workloads representative of production payloads.
2. Compare a new mapper per call against a reused mapper.
3. Separate mapper initialization time from read/write time.
4. Use warmup and multiple forks when using JMH.
5. Measure throughput, latency, and allocation/GC.
6. Include real modules, custom serializers/deserializers, and actual configuration.
7. Consume the output/resulting object so the benchmark is not optimized away.
8. Measure small and large payloads separately.

For example, benchmarks should use JMH rather than a manual timing loop:

~~~java
@State(Scope.Benchmark)
public class JacksonBenchmark {
    private ObjectMapper sharedMapper;
    private ObjectReader reader;
    private String input;

    @Setup(Level.Trial)
    public void setup() {
        sharedMapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .build();

        reader = sharedMapper.readerFor(OrderRequest.class);
        input = loadRepresentativeJson();
    }

    @Benchmark
    public OrderRequest reuseMapperAndReader() throws IOException {
        return reader.readValue(input);
    }

    @Benchmark
    public OrderRequest createMapperPerCall() throws IOException {
        ObjectMapper mapper = new ObjectMapper();
        return mapper.readValue(input, OrderRequest.class);
    }
}
~~~

This benchmark only illustrates comparison layout; in a real project, add the JMH dependency, prepare appropriate inputs, and verify equivalent module configuration across both branches. Do not treat numbers from a sample benchmark as applicable to every application.

## 22. Monitor Allocation and Payloads, Not Just CPU Time

A change can reduce CPU while increasing memory, or raise throughput while worsening tail latency. With Jackson, metrics worth observing include:

- Number of mappers created over a period.
- Number of parsers/generators and buffer memory allocated.
- Input/output byte sizes.
- Number of objects created during binding.
- Proportion of payloads read into `JsonNode` or full `String`s.
- Invocation counts of custom serializers/deserializers.
- GC pauses and allocation rate.
- Endpoint or consumer p50, p95, and p99 latency.

Mapper reuse avoids repeated mapper initialization, but does not eliminate allocations for DTOs, collections, strings, and parsers on each operation. If allocation remains high, inspect payload structure, Tree Model usage, collection copying, or conversions across multiple representations.

## 23. Common Mistakes

### 23.1. Creating ObjectMapper in Controller/Service Methods

Every request creates a new mapper, missing caches and repeating configuration. Create the mapper at startup and inject/reuse it.

### 23.2. Registering Modules After Reads/Writes Have Started

Mutating mapper configuration while threads are using it can lead to unpredictable behavior. Finish configuration before publishing the mapper to the application.

### 23.3. Toggling Features on a Singleton Mapper

This mutates global state. Use immutable reader/writer variants instead.

### 23.4. Sharing `readerForUpdating()` Bound to a Mutable Object

The reader retains the update target. Create the update reader per object or synchronize the target according to its lifecycle.

### 23.5. Calling `ObjectMapper.copy()` Per Operation

Copying a mapper is not as lightweight as creating a reader/writer variant. Create separate mappers once only when truly independent configurations are required.

### 23.6. Creating Parsers/Generators Without Closing Them

Parsers/generators interact with streams and resources. Use try-with-resources when creating them manually; never retain an instance across requests.

### 23.7. Using One Mapper Across All Trust Boundaries

An internal mapper may require different settings than a public mapper. Create separate mappers per policy and reuse each instance within its proper scope.

### 23.8. Caching Every Reader/Writer Unboundedly

Cache finite, application-controlled configurations. Avoid cache keys derived from arbitrary input.

### 23.9. Assuming Readers/Writers Eliminate All Conversion Costs

Readers/writers reuse configuration and root types; payloads still must be parsed, objects allocated, and serialized. Measure real performance before claiming improvement levels.

### 23.10. Benchmarking Without Warmup

A single measurement typically reflects class loading/JIT rather than steady-state performance. Use JMH or an appropriate benchmark harness.

## 24. Concise Application Implementation Pattern

The following example demonstrates the key principles in a codec:

~~~java
public final class ApplicationJsonCodec {
    private final ObjectMapper mapper;
    private final ObjectReader createOrderReader;
    private final ObjectWriter orderResponseWriter;
    private final ObjectWriter prettyOrderResponseWriter;

    public ApplicationJsonCodec() {
        mapper = JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .build();

        createOrderReader = mapper.readerFor(CreateOrderRequest.class);

        ObjectWriter baseWriter = mapper.writerFor(OrderResponse.class);
        orderResponseWriter = baseWriter;
        prettyOrderResponseWriter = baseWriter.withDefaultPrettyPrinter();
    }

    public CreateOrderRequest readCreateOrder(String json) throws IOException {
        return createOrderReader.readValue(json);
    }

    public String writeOrderResponse(OrderResponse response) throws IOException {
        return orderResponseWriter.writeValueAsString(response);
    }

    public String writePrettyOrderResponse(OrderResponse response) throws IOException {
        return prettyOrderResponseWriter.writeValueAsString(response);
    }
}
~~~

Create `ApplicationJsonCodec` once at startup and share it via dependency injection. The mapper/reader/writer fields do not change after the constructor. If you need a reader/writer with different settings, derive a variant from the base reader/writer without mutating the shared mapper.

## 25. Decision Checklist

Before introducing Jackson into a frequent processing path, verify:

- Where is the mapper created and is it reused?
- Are modules, mix-ins, features, and naming strategies configured before the first read/write?
- Does any method toggle features on a singleton mapper?
- Are readers/writers pre-created for common DTOs or events?
- Does any update reader hold a reference to a shared mutable object?
- Are manually created parsers/generators closed properly?
- Are intermediate JSON `String`s being created when writing directly to a stream/bytes is possible?
- Are large payloads read into full `List`/`JsonNode` structures when streaming is more suitable?
- Are mappers for JSON/YAML or different trust boundaries clearly separated?
- Do benchmarks reflect production payloads and configuration?

## 26. Conclusion

Effective Jackson reuse begins with a stable configuration lifecycle. Create `ObjectMapper` once per policy set at startup, register modules and configure features before use, and then share the mapper across threads. For common data types and contracts, pre-create `ObjectReader` and `ObjectWriter` instances; they are immutable, lightweight, and reusable configurations. When small variations are needed for an operation, derive variants using `with(...)` or `without(...)` instead of mutating the singleton mapper.

Keep clear boundaries: regular readers/writers can be shared, whereas a reader from `readerForUpdating()` can retain a specific mutable object; a fully configured mapper can be used concurrently, yet custom serializers/deserializers must still be thread-safe; mapper reuse cuts initialization overhead but does not replace streaming, allocation reduction, or benchmarking. Centralized configuration, typed readers/writers, proper resource management, and measurement with realistic workloads will give your system stable performance, consistent output, and maintainable code.
