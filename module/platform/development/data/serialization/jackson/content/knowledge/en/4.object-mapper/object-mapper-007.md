# Reusing Readers and Writers for Stable Use Cases

`ObjectMapper` is the core component of Jackson databind, yet in real-world applications, not every JSON read and write point has identical requirements. One endpoint may need to read DTOs in strict mode; a report export flow needs human-readable JSON; an internal message needs fixed date/time or property naming rules. If every call site invokes `ObjectMapper` and repeats configuration, conversion logic becomes scattered and hard to maintain.

Jackson provides **`ObjectReader`** and **`ObjectWriter`** to encapsulate a data type together with read or write configuration for a specific use case. Both objects are immutable once created, reusable, and thread-safe when shared concurrently. They are well-suited for building stable converters such as a reader for a request type, a writer for a response type, or variants dedicated to logging, exports, and external system integrations.

## 1. Why Are Dedicated Readers and Writers Needed?

An `ObjectMapper` is usually configured at the application level. It holds shared rules such as date/time modules, naming strategies, annotation introspectors, serializers/deserializers, and default features. However, individual read/write points may need different options.

For example:

- An API receiving `CreateOrderRequest` needs to reject unknown fields to catch clients sending misspelled property names.
- A legacy consumer needs to accept certain data variations for backward compatibility.
- A public response exposes only a subset of properties via a serialization view.
- Configuration files must be written with indentation for human readability.
- Messages sent to a partner require a specific root name or formatting rule.
- A stream reading multiple records needs a fixed element type.

If every call site uses the mapper and re-specifies options, these rules easily get duplicated. `ObjectReader` and `ObjectWriter` let you predefine each usage pattern, name it clearly, and reuse it across invocations.

```text
                  Configured ObjectMapper
                           |
             +-------------+-------------+
             |                           |
             v                           v
      readerFor(Request)           writerFor(Response)
             |                           |
       +-----+-----+               +-----+------+
       |           |               |            |
       v           v               v            v
   Request API  Import job     HTTP response  JSON export
```

The reader is responsible for **how JSON is read and converted into Java values**. The writer is responsible for **how Java values are converted into JSON**. They do not replace `ObjectMapper`; they are specialized configurations built from the mapper.

## 2. Where Readers and Writers Sit in ObjectMapper

In Jackson databind, readers and writers can be created directly from `ObjectMapper`:

```java
ObjectMapper mapper = new ObjectMapper();

ObjectReader userReader = mapper.readerFor(User.class);
ObjectWriter userWriter = mapper.writerFor(User.class);
```

Key methods:

| API | Purpose |
|---|---|
| `readerFor(Class<T>)` | Creates a reader for a concrete Java type. |
| `readerFor(TypeReference<T>)` | Creates a reader for a generic type preserved via `TypeReference`. |
| `readerFor(JavaType)` | Creates a reader when the target type is represented as a `JavaType`. |
| `writerFor(Class<?>)` | Creates a writer for a concrete Java type. |
| `writerFor(TypeReference<?>)` | Creates a writer for a generic type. |
| `writerFor(JavaType)` | Creates a writer for a type built via `TypeFactory`. |
| `reader()` / `writer()` | Creates a reader or writer without fixing a data type upfront. |

A reader created with `readerFor(User.class)` knows the target result type is `User`. A writer created with `writerFor(User.class)` knows the declared type to serialize. Specifying the type explicitly is especially valuable when working with generics, polymorphic types, or when runtime types alone cannot express the intended JSON contract.

### 2.1. ObjectReader Performs Read Operations

`ObjectReader` provides `readValue` methods for many types of data sources:

```java
User fromString = userReader.readValue(jsonString);
User fromBytes = userReader.readValue(jsonBytes);
User fromStream = userReader.readValue(inputStream);
User fromFile = userReader.readValue(jsonFile);
```

Exact overloads depend on the source type and Jackson version. When the source is a stream opened by the application, the application must manage the stream lifecycle at the owning layer.

### 2.2. ObjectWriter Performs Write Operations

`ObjectWriter` provides methods to write objects:

```java
String json = userWriter.writeValueAsString(user);
byte[] bytes = userWriter.writeValueAsBytes(user);

userWriter.writeValue(outputStream, user);
userWriter.writeValue(outputFile, user);
```

The writer preserves the selected serialization rules. The same writer can serialize many objects across different invocations, as long as each call passes data compatible with the writer's type and configuration.

## 3. Creating the Mapper Once, Creating Readers/Writers per Use Case

A common pattern is configuring `ObjectMapper` at application startup, then creating readers/writers with clear purposes.

```java
public final class JacksonConfiguration {
    private JacksonConfiguration() {
    }

    public static ObjectMapper createMapper() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        return mapper;
    }
}
```

From the finalized mapper, create specialized objects:

```java
ObjectMapper mapper = JacksonConfiguration.createMapper();

ObjectReader createOrderReader = mapper
    .readerFor(CreateOrderRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter orderResponseWriter = mapper
    .writerFor(OrderResponse.class)
    .without(SerializationFeature.INDENT_OUTPUT);

ObjectWriter orderExportWriter = mapper
    .writerFor(OrderResponse.class)
    .with(SerializationFeature.INDENT_OUTPUT);
```

Here, the reader uses a concrete request type and an unknown-field policy. The two writers both serialize `OrderResponse`, but one serves compact responses while the other serves indented export files.

In a server application, the mapper and these readers/writers can live in a configuration bean or a shared codec service. There is no need to create a new `ObjectMapper` for each request just to change a minor feature.

## 4. ObjectReader Is an Immutable Read Configuration

`ObjectReader` is immutable. Configuration methods such as `with(...)`, `without(...)`, `withView(...)`, or `withAttribute(...)` return a new reader carrying the corresponding configuration. They do not mutate the original reader.

```java
ObjectReader baseReader = mapper.readerFor(User.class);

ObjectReader strictReader = baseReader.with(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
);

ObjectReader tolerantReader = baseReader.without(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
);
```

`baseReader`, `strictReader`, and `tolerantReader` are three independent configurations. You can use the base reader for default cases, the strict reader for requests with tight contracts, and the tolerant reader for data sources needing compatibility with extended fields.

A common mistake is calling a configuration method while discarding its return value:

```java
ObjectReader reader = mapper.readerFor(User.class);

// Does NOT modify the current reader:
reader.with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Must capture the returned new reader:
reader = reader.with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Because the API is immutable, a clearer approach is declaring a new variable whose name reflects its intent:

```java
ObjectReader strictUserReader = mapper
    .readerFor(User.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

### 4.1. Fixing the Target Type

A specialized reader avoids re-passing the type on every read:

```java
private final ObjectReader orderReader =
    mapper.readerFor(OrderRequest.class);

OrderRequest readOrder(String json) throws IOException {
    return orderReader.readValue(json);
}
```

For generic types, use `TypeReference`:

```java
ObjectReader usersReader = mapper.readerFor(
    new TypeReference<List<User>>() {}
);

List<User> users = usersReader.readValue(jsonArray);
```

Or build a `JavaType` when the type structure is only known at runtime:

```java
JavaType listOfUsers = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

ObjectReader usersReader = mapper.readerFor(listOfUsers);
```

### 4.2. Fixing the Deserialization Policy

You can create different readers according to data policies:

```java
ObjectReader strictRequestReader = mapper
    .readerFor(CreateUserRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectReader legacyImportReader = mapper
    .readerFor(LegacyUserRecord.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Do not use a lenient reader for all data sources simply to avoid errors. A strict reader catches clients sending wrong field names; a tolerant reader may be necessary when importing data from legacy systems that routinely add properties. The policy must reflect the input source's contract.

### 4.3. Using Views and Attributes When Needed

A reader can be configured with an appropriate serialization view in read scenarios using `@JsonView`, and can carry attributes for serializers/deserializers to access via context during mapping.

```java
ObjectReader publicUserReader = mapper
    .readerFor(User.class)
    .withView(Views.Public.class);
```

Attributes fit metadata that remains stable within a processing run, such as an import source code or conversion mode. Do not stuff per-request changing data into a singleton reader and mutate shared state. If attributes vary by task, create a new reader variant from the base reader:

```java
ObjectReader importReader = mapper
    .readerFor(ImportRecord.class);

ObjectReader partnerAReader = importReader
    .withAttribute("source", "partner-a");

ObjectReader partnerBReader = importReader
    .withAttribute("source", "partner-b");
```

These view/attribute examples take effect only when the model or custom deserializer actually reads that metadata.

## 5. ObjectWriter Is an Immutable Write Configuration

`ObjectWriter` is also immutable. Every call to `with(...)`, `without(...)`, `withView(...)`, `withRootName(...)`, or similar configuration returns a new writer.

```java
ObjectWriter baseWriter = mapper.writerFor(User.class);

ObjectWriter compactWriter = baseWriter.without(
    SerializationFeature.INDENT_OUTPUT
);

ObjectWriter prettyWriter = baseWriter.with(
    SerializationFeature.INDENT_OUTPUT
);
```

The two writers can be used independently without affecting each other. This is a clean way to define stable formatting for each output destination.

### 5.1. Fixing the Serialized Type

```java
ObjectWriter responseWriter = mapper.writerFor(ApiResponse.class);

String json = responseWriter.writeValueAsString(response);
```

When writing a specific declared type, `writerFor` clarifies the serialization contract. This can matter when the runtime object is a subclass yet the API wants to emit only base-type properties, or when polymorphic type settings affect output.

### 5.2. Readable Format vs. Wire Format

A JSON file for operators to read may need indentation; HTTP responses typically prefer compact format:

```java
ObjectWriter httpWriter = mapper
    .writerFor(OrderResponse.class)
    .without(SerializationFeature.INDENT_OUTPUT);

ObjectWriter fileWriter = mapper
    .writerFor(OrderResponse.class)
    .with(SerializationFeature.INDENT_OUTPUT);
```

You can use `writerWithDefaultPrettyPrinter()` when you want a writer with the default pretty printer. Either way, keep dedicated writers for stable output targets instead of mutating the shared mapper before each write.

### 5.3. Serialization Views

If a model uses `@JsonView`, you can create view-specific writers to restrict the set of emitted properties:

```java
ObjectWriter publicWriter = mapper
    .writerFor(UserResponse.class)
    .withView(Views.Public.class);

ObjectWriter adminWriter = mapper
    .writerFor(UserResponse.class)
    .withView(Views.Admin.class);
```

Views must be declared on the properties to be controlled. Understand `MapperFeature.DEFAULT_VIEW_INCLUSION`, as it determines how properties without a view annotation are handled. Serialization views are output formatting rules, not a replacement for access control and security checks in the business layer.

### 5.4. Root Name and Filters

In a JSON contract requiring the object to be wrapped under a root key, you can create a writer with a root name:

```java
ObjectWriter orderRootWriter = mapper
    .writerFor(OrderResponse.class)
    .withRootName("order")
    .with(SerializationFeature.WRAP_ROOT_VALUE);
```

Output format:

```json
{
  "order": {
    "id": 1001,
    "status": "PAID"
  }
}
```

Root wrapping must be enabled via the corresponding feature; merely setting a root name does not automatically wrap objects across all configurations. If the application uses `@JsonFilter`, a writer can also carry an appropriate `FilterProvider` for each output target. Filters and views should be tested as part of the JSON contract.

## 6. Reuse Patterns in Applications

### 6.1. Codec for a DTO or Message Type

A codec can bundle a reader and writer into a unit with clear responsibility:

```java
public final class OrderJsonCodec {
    private final ObjectReader reader;
    private final ObjectWriter writer;

    public OrderJsonCodec(ObjectMapper mapper) {
        this.reader = mapper.readerFor(OrderMessage.class);
        this.writer = mapper.writerFor(OrderMessage.class);
    }

    public OrderMessage decode(String json) throws IOException {
        return reader.readValue(json);
    }

    public String encode(OrderMessage message)
            throws JsonProcessingException {
        return writer.writeValueAsString(message);
    }
}
```

The codec class keeps `OrderMessage`'s read/write contract in one place. Services calling the codec do not have to repeat the Java type and Jackson settings. If the message later gains special date/time or field-naming rules, you can configure the mapper before building the codec or create specialized reader/writer instances in the constructor.

### 6.2. Multiple Readers for Different Input Sources

A system may receive the same data type from multiple sources under different policies:

```java
public final class UserImportReaders {
    private final ObjectReader internalReader;
    private final ObjectReader partnerReader;

    public UserImportReaders(ObjectMapper mapper) {
        this.internalReader = mapper
            .readerFor(UserImport.class)
            .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        this.partnerReader = mapper
            .readerFor(UserImport.class)
            .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    }

    public UserImport readInternal(String json) throws IOException {
        return internalReader.readValue(json);
    }

    public UserImport readPartner(String json) throws IOException {
        return partnerReader.readValue(json);
    }
}
```

Readers are named after their source and policy, helping code readers understand why the same `UserImport` type has two unknown-field handling strategies. When a policy needs updating, only the reader creation site changes.

### 6.3. Multiple Writers for Different Output Destinations

One model may be emitted both as an HTTP response and as an archive file:

```java
public final class ReportWriters {
    private final ObjectWriter apiWriter;
    private final ObjectWriter archiveWriter;

    public ReportWriters(ObjectMapper mapper) {
        this.apiWriter = mapper
            .writerFor(ReportResponse.class)
            .without(SerializationFeature.INDENT_OUTPUT);

        this.archiveWriter = mapper
            .writerFor(ReportResponse.class)
            .with(SerializationFeature.INDENT_OUTPUT);
    }

    public String toApiJson(ReportResponse report)
            throws JsonProcessingException {
        return apiWriter.writeValueAsString(report);
    }

    public void writeArchive(OutputStream output, ReportResponse report)
            throws IOException {
        archiveWriter.writeValue(output, report);
    }
}
```

The two writers represent two output targets. If the archive file has special root name, filter, or schema version requirements, those options also belong in the archive writer rather than modifying global configuration.

## 7. Reusing Readers/Writers for Generic Types

Collections with generic types frequently appear in APIs and messages. Due to type erasure, you cannot rely on `List.class` to preserve element type information.

```java
ObjectReader productListReader = mapper.readerFor(
    new TypeReference<List<ProductDto>>() {}
);

ObjectWriter productListWriter = mapper.writerFor(
    new TypeReference<List<ProductDto>>() {}
);

List<ProductDto> products = productListReader.readValue(json);
String output = productListWriter.writeValueAsString(products);
```

When complex types are built dynamically, the same `JavaType` can build both reader and writer:

```java
JavaType mapType = mapper.getTypeFactory().constructMapType(
    Map.class,
    String.class,
    ProductDto.class
);

ObjectReader mapReader = mapper.readerFor(mapType);
ObjectWriter mapWriter = mapper.writerFor(mapType);
```

For stable generic structures, constructing `JavaType` and reader/writer once makes expected data types explicit at the JSON boundary. Avoid using raw types and casting results across call sites, since type errors surface later and are harder to trace.

## 8. Reading and Writing Streams of Multiple Values

Readers/writers do not serve only a single JSON document. They can work alongside Jackson's streaming APIs when a source or destination contains multiple records.

### 8.1. Reading Multiple Values with MappingIterator

`ObjectReader.readValues(...)` can create a `MappingIterator<T>` to sequentially read values of the same type from a parser:

```java
ObjectReader eventReader = mapper.readerFor(Event.class);

try (JsonParser parser = jsonFactory.createParser(inputStream);
     MappingIterator<Event> events = eventReader.readValues(parser)) {

    while (events.hasNextValue()) {
        Event event = events.nextValue();
        handle(event);
    }
}
```

This pattern fits when the input format and how the parser positions on elements are well-defined. With a JSON array, ensure the reader/iterator starts at the appropriate token and test the input structure. Using an iterator avoids deserializing the entire list into a large collection before processing.

### 8.2. Writing Multiple Values with SequenceWriter

`ObjectWriter.writeValues(...)` creates a `SequenceWriter` to write multiple objects using the same configuration:

```java
ObjectWriter eventWriter = mapper.writerFor(Event.class);

try (SequenceWriter sequence = eventWriter.writeValues(outputStream)) {
    for (Event event : events) {
        sequence.write(event);
    }
}
```

`SequenceWriter` suits batch exports or record streams. Explicitly select the target format expected by the consumer: a sequence of root JSON values, a JSON array, or a custom record protocol. If the contract requires an array, use the corresponding array-writing API/configuration rather than assuming every sequence automatically wraps with array brackets.

Readers/writers can be reused; parsers, generators, iterators, and streams for each run must still follow their own resource lifecycles. Never share an active parser or generator across concurrent requests.

## 9. Thread Safety and Configuration Lifecycle

### 9.1. Why Can Readers and Writers Be Shared?

`ObjectReader` and `ObjectWriter` are designed to be immutable and thread-safe. After creation, their configuration is not mutated by `with` or `without` calls; those calls produce new objects. Thus, readers/writers can be stored in `static final` fields or a singleton service for concurrent use across threads.

Example:

```java
public final class JsonCodecs {
    private static final ObjectMapper MAPPER = createMapper();

    public static final ObjectReader USER_READER =
        MAPPER.readerFor(User.class);

    public static final ObjectWriter USER_WRITER =
        MAPPER.writerFor(User.class);

    private JsonCodecs() {
    }

    private static ObjectMapper createMapper() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        return mapper;
    }
}
```

The vital prerequisite is that the mapper must be fully configured before readers/writers are created and before concurrent usage begins. `ObjectMapper` can be shared after configuration completes, but do not alter mapper configuration while threads are reading/writing.

### 9.2. Do Not Reuse Open I/O Resources

Thread safety of readers/writers does not mean streams or parsers used in each invocation are shared. Each request should have its own I/O source and destination:

```java
try (InputStream input = Files.newInputStream(path)) {
    User user = JsonCodecs.USER_READER.readValue(input);
    process(user);
}
```

Do not store an active `InputStream`, `OutputStream`, `JsonParser`, `JsonGenerator`, or `MappingIterator` inside a shared reader/writer. Those objects carry progress state and independent lifecycles.

### 9.3. Custom Serializers/Deserializers Must Also Be Safe to Share

Readers/writers can be invoked concurrently, so custom serializers/deserializers and the dependencies they reference must also support concurrent use. Avoid storing mutable per-request state in fields of singleton serializers. If per-invocation data is required, pass it through context/attributes or immutable structures.

### 9.4. Avoid Modifying the Mapper After Creating Readers/Writers

Configure the mapper during bootstrap:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

ObjectReader reader = mapper.readerFor(User.class);
ObjectWriter writer = mapper.writerFor(User.class);
```

After this phase, keep the mapper stable. If a task needs a distinct configuration, create a reader/writer variant. Do not call `mapper.enable(...)` or `mapper.disable(...)` around individual requests, as concurrent requests could observe unintended configuration.

## 10. Readers/Writers and ObjectMapper: Choosing the Right Tool

| Need | What to Use |
|---|---|
| Configuring modules, naming strategies, mix-ins, and app-wide rules | `ObjectMapper` during initialization |
| Repeatedly reading a DTO type under the same policy | A shared `ObjectReader` |
| Repeatedly writing a DTO type with the same formatting | A shared `ObjectWriter` |
| Creating a read/write variant with one differing feature | `reader.with(...)` or `writer.with(...)`, keeping the new result |
| One-off read/write without a fixed type | `ObjectMapper` or an untyped reader/writer |
| Updating an existing object in place | Reader created via `readerForUpdating`, managing the target object per operation |
| Direct parser/generator and token-level control | `JsonFactory`, `JsonParser`, `JsonGenerator` |

`ObjectMapper` remains the entry point for initialization and coordination. Readers/writers are specialized configurations for repeated operations. If an operation happens only once with no special settings, calling the mapper directly is completely reasonable; do not add abstractions just for single-use calls.

## 11. Points to Watch When Using Readers and Writers

### Always Capture the Return Value of Configuration Methods

`with` and `without` return new objects. Ignoring the return value means the new configuration is not applied.

### Do Not Put Per-Request Mutable Data into Singletons

Shared readers/writers should keep stable configuration. Per-request metadata must be passed per call or via a dedicated immutable variant for that request. Do not use a shared mutable map to hold request state.

### Do Not Use Updating Readers on Shared Objects

`readerForUpdating(existingObject)` creates a reader targeting the given object for mutation. If `existingObject` is shared across requests, race conditions and state leaks can occur. Create an updating reader only for an object scoped to the single operation, or use standard mapping that returns a new object.

### Writer Settings Can Alter Output Contracts

Indentation usually changes only whitespace, whereas root wrapping, views, filters, inclusion rules, and custom serializers can change the structure or set of emitted fields. Separate writers by output target and test the generated JSON.

### Do Not Confuse Immutability with All Dependencies Being Immutable

Readers/writers prevent modifying their internal configuration through standard APIs, yet custom components, attribute values, or referenced application objects might still be mutable. Only share configurations and components that are safe under concurrency.

### Mind the Jackson Version

Examples importing `com.fasterxml.jackson.*` illustrate Jackson 2.x APIs. When using another major line, verify packages, method signatures, and version-specific documentation. Do not copy imports blindly or assume every overload exists identically across major lines.

## 12. Complete Example: Service Using Stable Readers and Writers

The following example creates a codec for requests and responses. The mapper is configured upfront; the reader and writers are created once in the constructor and reused across calls.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.SerializationFeature;

import java.io.IOException;

public final class UserJsonCodec {
    private final ObjectReader requestReader;
    private final ObjectWriter responseWriter;
    private final ObjectWriter auditWriter;

    public UserJsonCodec(ObjectMapper configuredMapper) {
        this.requestReader = configuredMapper
            .readerFor(UserRequest.class)
            .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        this.responseWriter = configuredMapper
            .writerFor(UserResponse.class)
            .without(SerializationFeature.INDENT_OUTPUT);

        this.auditWriter = configuredMapper
            .writerFor(UserResponse.class)
            .with(SerializationFeature.INDENT_OUTPUT);
    }

    public UserRequest readRequest(String json) throws IOException {
        return requestReader.readValue(json);
    }

    public String writeResponse(UserResponse response)
            throws JsonProcessingException {
        return responseWriter.writeValueAsString(response);
    }

    public String writeAuditRecord(UserResponse response)
            throws JsonProcessingException {
        return auditWriter.writeValueAsString(response);
    }
}
```

The codec class does not create a new mapper. It accepts an application-configured mapper, then builds three stable configurations. The reader validates request data; the response writer emits compact JSON; the audit writer emits indented JSON for readability when inspecting logs or archive files.

Initialization example:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

UserJsonCodec codec = new UserJsonCodec(mapper);
```

In an application using dependency injection, the mapper should be provided by central configuration or the framework. Do not instantiate separate mappers inside each controller/service if the application already has a shared mapper with consistent modules and rules.

## 13. Contract Testing Readers and Writers

Because readers/writers are reusable configurations, test the behavior of each configuration independently. Tests should focus on the payloads the application commits to accepting and producing.

Example testing a strict reader:

```java
ObjectReader strictReader = mapper
    .readerFor(UserRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

UserRequest request = strictReader.readValue("""
    { "id": 7, "name": "Mai" }
    """);

assertEquals(7L, request.getId());
assertEquals("Mai", request.getName());
```

You can verify that unknown fields are rejected:

```java
assertThrows(JsonProcessingException.class, () ->
    strictReader.readValue("""
        { "id": 7, "name": "Mai", "unexpected": true }
        """)
);
```

Example testing a writer:

```java
ObjectWriter writer = mapper
    .writerFor(UserResponse.class)
    .with(SerializationFeature.INDENT_OUTPUT);

String json = writer.writeValueAsString(response);
JsonNode tree = mapper.readTree(json);

assertEquals(response.getId(), tree.path("id").asLong());
assertEquals(response.getName(), tree.path("name").asText());
assertTrue(json.contains("\n"));
```

Verifying structure via `JsonNode` avoids unnecessary coupling to field order. If formatting or root wrapping is part of the contract, add explicit assertions for those characteristics.

## 14. When Should a New Reader/Writer Be Created?

Readers/writers are lighter than creating a new mapper, yet they should still be created intentionally. Create and retain a shared configuration when the data type and policy are stable, such as a reader for `OrderRequest` or a writer for `AuditEvent`.

Create a new variant when there is a real configuration difference, such as strict/tolerant, public/admin view, or compact/pretty. There is no need to declare a static field for every imaginable combination; only create variants that are named, actively used, and tied to a clear contract.

If the difference is merely the per-call payload data, pass the data to `readValue`/`writeValue` or use an appropriate context. Do not create a new reader/writer solely to store a request-varying business object when existing APIs already accept that object as an argument.

## 15. Adoption Workflow in a Project

When standardizing Jackson usage across an application, follow this sequence:

1. Identify the central mapper and configure modules, naming strategies, date/time rules, and shared features at startup.
2. List read/write points with stable contracts: request DTOs, message types, import/export files, and responses.
3. For each type, create an `ObjectReader` or `ObjectWriter` with an explicit target type.
4. Name readers/writers after their purpose or data source to convey the mapping policy.
5. Create immutable variants for strict/tolerant modes, views, filters, or differing formats.
6. Place readers/writers in services/codecs with appropriate lifecycles and reuse them across calls.
7. Ensure the mapper and custom components finish configuration before concurrent use.
8. Never share parsers, generators, streams, or mutable target objects across independent operations.
9. Test input payloads, output payloads, and configuration differences significant to the contract.

## 16. Key Takeaways

- `ObjectReader` encapsulates target type and deserialization rules; `ObjectWriter` encapsulates type and serialization rules.
- Both are created from `ObjectMapper`, preserving one shared base configuration while separating policies per use case.
- Readers/writers are immutable and thread-safe; `with`/`without` methods return new instances.
- Capture the return value of configuration methods. Calling `reader.with(...)` and discarding the result leaves the old reader unchanged.
- Reuse readers/writers for stable DTOs, messages, and formats; do not create a new mapper per request just to change one feature.
- Configure the mapper before concurrent usage; never mutate a shared mapper during request processing.
- Thread safety of readers/writers does not automatically make streams, parsers, generators, or mutable custom components safe to share.
- Use `TypeReference` or `JavaType` to preserve generic types.
- Test read/write policies that can alter the JSON contract, such as unknown fields, views, root names, filters, and formatting.
