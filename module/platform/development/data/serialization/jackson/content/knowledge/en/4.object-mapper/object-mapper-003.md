# Managing Mapper Lifecycle and Concurrency Safety

In Jackson, **ObjectMapper** is the central component used to convert between JSON and Java objects. The mapper holds configuration for reading, writing, and type mapping, while maintaining serializer and deserializer caches to improve performance. Therefore, how the mapper is created, configured, shared, and reused directly impacts both application performance and correctness when multiple requests run concurrently.

The most important principle is: **create the mapper, complete all configuration, and only then share and use the mapper**. A fully configured ObjectMapper can be used concurrently from multiple threads. Do not modify the configuration of a shared mapper while threads are reading or writing data.

## 1. Typical Lifecycle of ObjectMapper

A mapper typically has a lifecycle tied to the application or a major functional area, rather than to individual requests:

~~~text
Application startup
       │
       ▼
Create ObjectMapper / JsonMapper
       │
       ▼
Register modules, naming strategy,
annotation policies, and features
       │
       ▼
Finalize configuration
       │
       ▼
Publish configured mapper
       │
       ├──────── Request A ──► read / write JSON
       ├──────── Request B ──► read / write JSON
       └──────── Request C ──► read / write JSON
       │
       ▼
Application shutdown
~~~

This lifecycle can be broken down into stages:

| Stage | Activity | Notes |
|---|---|---|
| Creation | Create ObjectMapper or JsonMapper | Choose configuration appropriate for the data domain or integration. |
| Configuration | Register modules, naming strategy, mix-ins, serializers/deserializers, and features | Complete before the mapper is used. |
| Publication | Place the mapper in a singleton, dependency injection container, or shared manager | Only publish after configuration is complete. |
| Usage | Multiple requests may invoke read/write concurrently | Each operation creates its own parser/generator when streaming data. |
| Shutdown | Close I/O resources owned by the application | Typically there is no need to close ObjectMapper after each request. |

Reusing the mapper allows Jackson to retain caches and avoid repeating initialization, property discovery, and serializer/deserializer construction costs.

## 2. Creating and Configuring a Mapper Once

In modern Jackson Databind 2.x, you can use the JsonMapper builder to declare configuration when creating the instance:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JacksonConfig {

    private JacksonConfig() {
    }

    public static JsonMapper createMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .enable(SerializationFeature.INDENT_OUTPUT)
            .build();
    }
}
~~~

The builder lets you declare rules before the mapper is fully constructed. Afterward, the application can hold a shared instance:

~~~java
public final class JsonSupport {

    private static final ObjectMapper MAPPER =
        JacksonConfig.createMapper();

    private JsonSupport() {
    }

    public static ObjectMapper mapper() {
        return MAPPER;
    }
}
~~~

In practice, the factory method can return either ObjectMapper or JsonMapper depending on the type the application wishes to expose. The key point is that the instance is put into use only after modules and features have been set.

If you do not use a builder, sequential configuration is still valid:

~~~java
ObjectMapper mapper = new ObjectMapper();

mapper.registerModule(new JavaTimeModule());
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(SerializationFeature.INDENT_OUTPUT);

// Only share the mapper after the configuration steps above.
~~~

Both approaches are valid. The builder makes initial configuration explicit and helps prevent an incomplete mapper from being used prematurely.

## 3. Why Reuse ObjectMapper?

ObjectMapper is not merely a utility wrapper around JSON parsing. It also manages configuration and internal caches:

- **Serializer cache:** stores serializers already resolved and built for Java types to reuse when writing.
- **Deserializer cache:** stores deserializers already resolved and built for Java types to reuse when reading.
- **Type and property metadata:** Jackson discovers getters, setters, fields, constructors, annotations, and naming rules to determine how conversion works.
- **JsonFactory:** supplies parsers and generators for reading or writing JSON.
- **Modules and extensions:** add handling for data types, serializers, deserializers, and mapping rules.

If a new mapper is created for every request, the application repeats much of this setup work and loses benefits from caches accumulated in the previous mapper. The following example is generally unsuitable for a frequently called endpoint:

~~~java
public User readUser(String json) throws JsonProcessingException {
    ObjectMapper mapper = new ObjectMapper();
    mapper.registerModule(new JavaTimeModule());
    return mapper.readValue(json, User.class);
}
~~~

Keep the configured mapper in a shared component:

~~~java
public User readUser(String json) throws JsonProcessingException {
    return JsonSupport.mapper().readValue(json, User.class);
}
~~~

Reusing the mapper typically reduces object allocation overhead and lets Jackson leverage its caches. The application also gains a single centralized configuration point, making consistent JSON rules easier to maintain.

## 4. Under What Conditions Is ObjectMapper Thread-Safe?

According to Jackson's usage contract, ObjectMapper is safe for concurrent access by multiple threads **if all configuration is finalized before the mapper performs its first read or write**. After that point, threads can invoke operations like readValue, writeValueAsString, or create ObjectReader/ObjectWriter instances from the shared mapper.

For example, multiple requests can share one mapper:

~~~java
private static final ObjectMapper MAPPER = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

public User parse(String json) throws JsonProcessingException {
    return MAPPER.readValue(json, User.class);
}

public String render(User user) throws JsonProcessingException {
    return MAPPER.writeValueAsString(user);
}
~~~

Requests calling parse and render can run concurrently. Jackson manages the internal structures needed for reading and writing; the application does not need to wrap normal mapper calls in synchronized blocks.

This safety relies on configuration stability. ObjectMapper still exposes configuration-mutating methods such as enable, disable, registerModule, setDateFormat, setPropertyNamingStrategy, or addMixIn. Calling configuration-mutating methods after the mapper is in use can cause inconsistent behavior, especially when multiple threads are active and serializer/deserializer caches have already been populated.

Therefore, do not interpret thread-safe as meaning you can freely read/write and reconfigure the same instance concurrently. Treat a shared mapper as an object whose configuration is finalized.

## 5. Usage Patterns That Cause Concurrency Bugs

### Changing Features per Request

The following code risks creating a race condition:

~~~java
public String toJson(Object value, boolean pretty)
        throws JsonProcessingException {
    if (pretty) {
        mapper.enable(SerializationFeature.INDENT_OUTPUT);
    } else {
        mapper.disable(SerializationFeature.INDENT_OUTPUT);
    }

    return mapper.writeValueAsString(value);
}
~~~

Suppose request A wants indented JSON and request B wants compact JSON. Two requests can interleave between toggling the feature and writing. One request's output can be affected by the configuration the other request just changed.

The proper solution is to create separate ObjectWriter instances for each policy:

~~~java
private final ObjectWriter prettyWriter =
    mapper.writer().with(SerializationFeature.INDENT_OUTPUT);

private final ObjectWriter compactWriter =
    mapper.writer().without(SerializationFeature.INDENT_OUTPUT);

public String toJson(Object value, boolean pretty)
        throws JsonProcessingException {
    ObjectWriter writer = pretty ? prettyWriter : compactWriter;
    return writer.writeValueAsString(value);
}
~~~

Each request selects the writer matching its needs. Selecting a writer does not alter the configuration of the mapper or the writer used by other requests.

### Registering Modules During Request Handling

Do not register modules per request on a shared mapper:

~~~java
public String serialize(Object value) throws JsonProcessingException {
    mapper.registerModule(new JavaTimeModule());
    return mapper.writeValueAsString(value);
}
~~~

Modules should be registered during initialization. Modifying the module list after the mapper is already in use can cause configuration and caches to become inconsistent. If two functional groups genuinely need different sets of modules, create two independent mappers and finish configuring each before sharing.

### Sharing Stream-Processing Objects

The mapper can be shared, but an active JsonParser or JsonGenerator should not be shared across multiple requests. Parsers and generators represent the state of a specific data stream; each operation needs its own resource corresponding to its input or output.

For example, the same mapper can read two different strings:

~~~java
User first = mapper.readValue(firstJson, User.class);
User second = mapper.readValue(secondJson, User.class);
~~~

Each read uses parser state appropriate for that call's data. Do not create a single parser and share it across multiple threads consuming tokens concurrently.

## 6. Using ObjectReader and ObjectWriter for Per-Operation Policies

ObjectReader and ObjectWriter are designed to provide specific read or write configurations derived from a mapper. They are immutable: methods such as with and without return a new reader or writer with the corresponding configuration rather than modifying the existing instance.

| Component | Responsibility | Characteristics |
|---|---|---|
| ObjectMapper | Manages global configuration, modules, and mapping mechanisms | Has configuration-mutating methods; should be finalized before use |
| ObjectReader | Performs reads with a specific target type and read policy | Immutable, safe to reuse across multiple threads |
| ObjectWriter | Performs writes with a specific type and output policy | Immutable, safe to reuse across multiple threads |

For example, the same mapper can produce a strict reader and a reader tolerant of unknown fields:

~~~java
ObjectReader strictUserReader = mapper.readerFor(User.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectReader tolerantUserReader = mapper.readerFor(User.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Similarly, you can have a writer for readable JSON and a writer for compact JSON:

~~~java
ObjectWriter prettyUserWriter = mapper.writerFor(User.class)
    .with(SerializationFeature.INDENT_OUTPUT);

ObjectWriter compactUserWriter = mapper.writerFor(User.class)
    .without(SerializationFeature.INDENT_OUTPUT);
~~~

Readers and writers can be created at initialization and stored as shared fields. If an operation only needs default policies, calling the mapper directly or using a default reader/writer works as well.

Beyond features, readers and writers also support per-operation settings such as target type, views, filters, root types, or contextual attributes. This is the right place to express differences between APIs without modifying the shared mapper.

## 7. When Are Multiple ObjectMappers Needed?

An application does not necessarily have to use only a single mapper. Use one shared mapper when data flows share the same foundational mapping policy. Independent mappers may be needed when two integration domains have fundamentally different rules, such as:

- One API uses snake_case while another uses default Java property names.
- One data source requires dedicated modules or custom serializers/deserializers.
- Two JSON formats have different subtype, visibility, or annotation policies.
- A system requires distinct parser/generator configuration at the JsonFactory layer.

Each independent mapper must be completely configured before use. Do not create a new mapper just to change one minor feature for a single call; ObjectReader or ObjectWriter is typically a lighter and clearer-responsibility choice.

### Copying a Mapper with copy()

ObjectMapper provides the copy() method to create a new mapper based on the current configuration:

~~~java
ObjectMapper baseMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();

ObjectMapper partnerMapper = baseMapper.copy();
partnerMapper.setPropertyNamingStrategy(
    PropertyNamingStrategies.SNAKE_CASE
);
~~~

The copied mapper can be configured independently after creation. However, copy() is not a cheap operation to call per request; its cost is comparable to creating a new mapper. Use it when you genuinely need an independent, stable mapper configuration for a distinct data domain or integration.

If only read or write features differ, prefer creating an ObjectReader or ObjectWriter from the base mapper.

## 8. Custom Serializers and Deserializers Must Also Be Safe to Share

ObjectMapper thread-safety does not automatically make every object registered by the application thread-safe. Jackson can cache and reuse serializers and deserializers, so custom serializers/deserializers should generally be designed without mutable per-request state.

For example, a serializer should not store data from a previous invocation in a field and reuse it on the next invocation:

~~~java
public class UserSerializer extends JsonSerializer<User> {

    // Avoid storing request-specific data in mutable fields.

    @Override
    public void serialize(
            User value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {
        generator.writeStartObject();
        generator.writeStringField("name", value.getName());
        generator.writeEndObject();
    }
}
~~~

Local variables inside serialize or deserialize are appropriate for holding temporary state for a single conversion. If contextual data is needed, use Jackson's context mechanisms or pass data via per-request objects; do not turn a shared serializer into storage for mutable business state.

Similarly, modules, naming strategies, subtype resolvers, injectable values, and application-authored extensions must be evaluated for shareability. If a component holds a reference to a mutable collection or configuration, the application must not mutate that collection after attaching the component to a mapper in use.

## 9. Managing Resources During Reads and Writes

ObjectMapper is long-lived and reused, whereas streams, parsers, and generators belong to individual I/O operations. Distinguish the mapper lifecycle from data resource lifecycles:

- With JSON strings, the mapper accepts the string and converts it without requiring the application to manage an external stream.
- With an InputStream or Reader opened by the application, the application must clearly define ownership and close the resource according to the API's contract.
- With an OutputStream or Writer, the application must ensure the resource is flushed/closed properly and not reused after closing.
- Do not close a shared resource when one request finishes if other requests still need to use it.

Example managing a stream owned by the method:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    User user = mapper.readValue(input, User.class);
}
~~~

In this example, the stream is closed upon exiting the try-with-resources block. The mapper can still be reused for subsequent reads. When working with stream read/write APIs, check parser/generator auto-close source/target options and your application's resource ownership rules to avoid prematurely closing a stream the caller still needs.

Normally there is no need to create and close an ObjectMapper after each read or write. The mapper is a configuration and cache component that can live for the application's lifetime; streams and parsers/generators are the resources tied to each processing operation.

## 10. Integration in Spring Applications

In Spring or Spring Boot applications, the framework typically manages the ObjectMapper used by HTTP message converters. If REST API JSON should follow global configuration, customize the framework-managed mapper via the Jackson configuration mechanisms provided by your Spring Boot version, such as registering Module beans or a Jackson2ObjectMapperBuilderCustomizer in the corresponding versions.

Example of a module that Spring Boot can auto-detect:

~~~java
@Configuration
public class JacksonConfiguration {

    @Bean
    public JavaTimeModule javaTimeModule() {
        return new JavaTimeModule();
    }
}
~~~

At startup, Spring builds the mapper and converters based on configuration. Controllers and services should inject the mapper via dependency injection when direct manipulation is truly needed, or let converters handle request/response conversion.

Avoid creating a new ObjectMapper inside each controller if the goal is to customize JSON across the entire application. A manually instantiated mapper may lack modules, customizers, or rules configured by the framework. If an external integration needs a separate policy, declare a dedicated mapper as a bean with a clear name and scope, finalized before use.

Jackson customization API names in Spring depend on the Spring Boot and Jackson versions. Use the mechanism appropriate for your project's versions rather than mixing configurations from different framework generations.

## 11. Design Principles to Apply

When designing a JSON support layer, rely on the following principles:

1. Create mappers during application or integration component initialization.
2. Register all modules, mix-ins, naming strategies, serializers/deserializers, and features before the first read/write.
3. Only expose the mapper after configuration completes; treat its configuration as fixed afterward.
4. Reuse the mapper across requests instead of creating a new mapper per conversion.
5. Use immutable ObjectReader and ObjectWriter instances for per-operation or per-API policies.
6. Use a separate mapper when a distinct and stable set of foundational mapping rules is required.
7. Never share active parsers or generators across threads.
8. Design custom serializers, deserializers, and modules to be safe under concurrent invocation.
9. Manage streams according to application ownership; do not confuse stream lifecycles with mapper lifecycles.

With this structure, ObjectMapper acts as shared JSON configuration and retains caches across the appropriate application lifecycle. ObjectReader and ObjectWriter express per-operation policies. Requests can execute concurrently without contending over toggling settings on a mutable mapper.
