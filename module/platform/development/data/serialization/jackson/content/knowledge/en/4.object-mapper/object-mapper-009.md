# Copying Configuration and Avoiding Unintended Mutation of Shared Mappers

In Java applications using Jackson, `ObjectMapper` is typically created once and reused across multiple services or requests. This organization enables reusing modules, annotations, naming strategies, and shared settings. However, `ObjectMapper` exposes mutable configuration APIs. If one component alters the configuration of a shared mapper after the application has begun serializing or deserializing, other components may observe unexpected behavior.

Jackson provides three primary approaches for differing configuration needs:

- Configure `ObjectMapper` once before sharing.
- Create `ObjectReader` or `ObjectWriter` for a read/write type or an operation requiring dedicated options.
- Use `ObjectMapper.copy()` when an independent mapper starting from a base configuration is genuinely needed.

Choosing the right approach keeps shared configuration stable, prevents cross-request interference, and still accommodates custom JSON formatting requirements.

## 1. Why Avoid Mutating a Shared ObjectMapper?

`ObjectMapper` is the primary entry point of Jackson Databind. It holds serialization and deserialization settings, registered modules, mix-ins, naming strategies, subtype resolvers, factories, and many mapping components.

In applications using dependency injection, the mapper is usually created as a singleton bean and shared across components. For instance, in Spring Boot, applications commonly receive the framework-configured mapper via constructor injection:

```java
@Service
public class UserJsonService {
    private final ObjectMapper mapper;

    public UserJsonService(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String toJson(User user) throws JsonProcessingException {
        return mapper.writeValueAsString(user);
    }
}
```

This is appropriate when the service simply serializes under the shared configuration. Risk arises when a request mutates the mapper prior to use:

```java
// Avoid doing this on a mapper shared across multiple requests.
mapper.enable(SerializationFeature.INDENT_OUTPUT);
String json = mapper.writeValueAsString(value);
```

Calling `enable()` mutates the configuration of the mapper itself. If the mapper is shared, other requests may receive differently formatted JSON after the mutation. In multi-threaded environments, mutating configuration concurrently with read/write operations can also produce unpredictable behavior.

### 1.1. Thread-Safe Does Not Mean Safe to Reconfigure Anytime

Jackson permits reusing `ObjectMapper` concurrently from multiple threads **when all mapper configuration completes before the first read or write**. The timing condition is crucial.

Configuring a mapper during initialization and then using it concurrently for reads/writes is the standard model. However, calling configuration-mutating methods such as `enable()`, `disable()`, `configure()`, `registerModule()`, `setDateFormat()`, or `addMixIn()` while the mapper is in use is not the way to apply per-operation options.

Furthermore, configuration changes made after the mapper has already processed data may not take effect as expected because Jackson caches serializers and deserializers. Do not rely on toggling settings between calls to create per-request behavior.

## 2. Distinguishing Base Configuration from Per-Read/Write Options

Before choosing an API, determine the scope where the configuration should apply:

| Scope | Example | Suitable Approach |
|---|---|---|
| Application-wide | Registering Java Time module, global naming strategy | Configure the mapper at startup, before use |
| A read type | Ignoring unknown JSON fields when reading `User` | Create an `ObjectReader` from the mapper |
| A write type | Pretty printing JSON for reports | Create an `ObjectWriter` from the mapper |
| A processing group with dedicated settings | Serialization rule set for another integration | Create and reuse a mapper via `copy()` |
| A highly specific operation | Writing with a specific view or root name | Create a specialized writer for the operation |

Do not alter base configuration merely to satisfy a single read or write. `ObjectReader` and `ObjectWriter` are designed to derive immutable variants from the mapper, whereas `copy()` is for when another mapper starting with a similar configuration is needed.

## 3. Using ObjectReader for Dedicated Deserialization Configuration

`ObjectReader` is an immutable reader object. Reader configuration methods return a new reader; they do not modify the base mapper. Thus, you can build a reader with dedicated rules and reuse it.

### 3.1. Choosing Target Type and Dedicated Features

For example, an API receives payloads that may add new fields over time. Only this data ingestion pipeline should ignore unknown properties:

```java
ObjectReader tolerantUserReader = mapper
    .readerFor(User.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

User user = tolerantUserReader.readValue(json);
```

`without()` produces a new reader with the feature disabled for that reader. The `ObjectMapper`'s default configuration remains untouched. Another component can still use a reader or mapper with a stricter policy.

Conversely, to enable a feature solely for one read flow:

```java
ObjectReader strictReader = mapper
    .readerFor(User.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

A reader can be kept in a `final` field of a service when the target type and read policy are stable:

```java
@Service
public class UserImportService {
    private final ObjectReader userReader;

    public UserImportService(ObjectMapper mapper) {
        this.userReader = mapper
            .readerFor(User.class)
            .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    }

    public User read(String json) throws JsonProcessingException {
        return userReader.readValue(json);
    }
}
```

### 3.2. Creating Readers by Data Type

`readerFor()` establishes the target type upfront:

```java
ObjectReader userReader = mapper.readerFor(User.class);
ObjectReader userListReader = mapper.readerFor(
    new TypeReference<List<User>>() {}
);

User user = userReader.readValue(userJson);
List<User> users = userListReader.readValue(usersJson);
```

You can also create a reader from a `JavaType` if the generic type is constructed at runtime:

```java
JavaType listType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

ObjectReader reader = mapper.readerFor(listType);
List<User> users = reader.readValue(json);
```

The reader holds the target type and chosen read configuration, keeping subsequent calls concise and avoiding reconfiguration of the shared mapper.

### 3.3. Attaching Attributes for a Single Read

Readers support attributes to pass contextual data to serializers or deserializers using appropriate injectable/attribute mechanisms:

```java
ObjectReader reader = mapper
    .readerFor(User.class)
    .withAttribute("source", "partner-api");

User user = reader.readValue(json);
```

Attributes do not automatically become DTO fields. A custom deserializer or corresponding deserialization component must explicitly read that attribute. This serves as operational context, not a way to inject JSON properties into an object.

## 4. Using ObjectWriter for Dedicated Serialization Configuration

`ObjectWriter` is also an immutable object. You can create a writer for a data type, a serialization feature, or a formatting rule without modifying `ObjectMapper`.

### 4.1. Pretty Printing JSON for One Operation

Suppose most APIs return compact JSON, while report export needs readable JSON:

```java
ObjectWriter prettyWriter = mapper
    .writer()
    .with(SerializationFeature.INDENT_OUTPUT);

String reportJson = prettyWriter.writeValueAsString(report);
```

Other calls via `mapper.writeValueAsString()` continue using the mapper's base configuration. There is no need to enable `INDENT_OUTPUT` on the shared mapper.

If a fixed root type is needed, use `writerFor()`:

```java
ObjectWriter userWriter = mapper.writerFor(User.class);
String json = userWriter.writeValueAsString(user);
```

### 4.2. Using a Dedicated Pretty Printer

You can request the writer to use the default pretty printer:

```java
ObjectWriter prettyWriter = mapper.writer()
    .withDefaultPrettyPrinter();
```

Or provide a specific `PrettyPrinter` if the application has a custom export format:

```java
ObjectWriter writer = mapper.writer(customPrettyPrinter);
String json = writer.writeValueAsString(value);
```

Watch the statefulness of custom objects. Immutable readers/writers do not make a `PrettyPrinter` with mutable state thread-safe. If the writer is shared across threads, the passed object must also be concurrency-safe or instantiated per use as appropriate.

### 4.3. Using a JSON View for One Output

If a DTO class uses `@JsonView`, you can create a writer for a specific view:

```java
public class Views {
    public static class Public {}
    public static class Internal extends Public {}
}

public class User {
    @JsonView(Views.Public.class)
    public String name;

    @JsonView(Views.Internal.class)
    public String email;
}
```

Create a writer for the public view:

```java
ObjectWriter publicWriter = mapper.writerWithView(Views.Public.class);
String publicJson = publicWriter.writeValueAsString(user);
```

A dedicated writer keeps one endpoint's visibility policy from altering global serialization settings. When using views, understand `DEFAULT_VIEW_INCLUSION` and how annotations are applied across the application's model.

### 4.4. Root Name and Attributes

A writer can also apply a root name or attributes for a serialization call:

```java
ObjectWriter writer = mapper
    .writer()
    .withRootName("user")
    .withAttribute("source", "admin-export");

String json = writer.writeValueAsString(user);
```

Root wrapping still depends on `SerializationFeature.WRAP_ROOT_VALUE` and root-naming rules. Attributes are only useful when a serializer or extension reads them; they do not automatically add fields to JSON.

## 5. When Should ObjectMapper.copy() Be Used?

`ObjectMapper.copy()` creates a new mapper with a base configuration matching the source mapper. The new mapper can be configured independently for a separate group of tasks.

For instance, an application uses a shared mapper for APIs but needs a dedicated mapper for an internal data export format:

```java
ObjectMapper exportMapper = applicationMapper.copy();
exportMapper.enable(SerializationFeature.INDENT_OUTPUT);
exportMapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);

String exportJson = exportMapper.writeValueAsString(exportData);
```

Calling `enable()` and `setPropertyNamingStrategy()` affects `exportMapper`. The configuration of `applicationMapper` is unaffected by changes to the new mapper.

### 5.1. How copy() Differs from new ObjectMapper()

The two ways of creating a mapper mean different things:

```java
ObjectMapper independentDefaults = new ObjectMapper();
ObjectMapper basedOnApplication = applicationMapper.copy();
```

`new ObjectMapper()` creates a mapper with Jackson's out-of-the-box defaults plus whatever modules/configuration the application registers afterward. It does not automatically inherit framework configuration from an injected mapper.

`applicationMapper.copy()` creates a mapper initialized from the source mapper's current configuration. This is usually the right choice when you want to keep registered modules, naming strategies, mix-ins, and shared rules while adjusting specific settings for a separate purpose.

### 5.2. copy() Is Not Free

Copying a mapper carries significant overhead, comparable to creating and configuring a new mapper. Do not call `copy()` per request or per object just to toggle a serialization feature.

If an independent mapper is needed for a stable workflow, create the copy once during service initialization and reuse it:

```java
@Service
public class ExportService {
    private final ObjectMapper exportMapper;

    public ExportService(ObjectMapper applicationMapper) {
        this.exportMapper = applicationMapper.copy();
        this.exportMapper.enable(SerializationFeature.INDENT_OUTPUT);
    }

    public String export(Object value) throws JsonProcessingException {
        return exportMapper.writeValueAsString(value);
    }
}
```

The singleton service creates the copy once in its constructor. The specialized mapper is configured before `export()` uses it.

If only formatting for a single write needs to change, `ObjectWriter` remains the lighter option.

### 5.3. Understanding the Limits of a Copy

`copy()` creates an independent mapper configuration via Jackson's mechanisms, yet that does not mean every application-registered object is deep-copied. Application-provided extensions may hold state or references to external services—such as custom serializers, custom deserializers, injectable values, handlers, or other collaborators.

If those components hold mutable state, you must ensure their sharing and thread safety yourself. Copying a mapper does not make an unsafe custom serializer thread-safe, nor does it deep-clone every object referenced by a serializer.

## 6. Configuring Shared Mappers at the Right Time

A shared mapper should be configured centrally during application initialization. Global settings such as module registration, mix-ins, naming strategies, or feature policies must be applied before the mapper starts reading/writing.

Example creating and configuring a standalone mapper in a Java application without a DI container:

```java
public final class JsonMappers {
    private static final ObjectMapper SHARED = createMapper();

    private JsonMappers() {
    }

    private static ObjectMapper createMapper() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        return mapper;
    }

    public static ObjectMapper shared() {
        return SHARED;
    }
}
```

Once `SHARED` has been created and configured, components only use it to read/write. Do not add modules or toggle features inside request-handling methods.

In frameworks with dependency injection, prefer using the framework-configured mapper rather than creating a fresh default mapper inside individual services. This preserves modules and rules established by the framework.

### 6.1. Avoiding Per-Request Configuration on a Singleton

A common anti-pattern is mutating the mapper before serializing:

```java
public String export(Object value, boolean pretty) throws JsonProcessingException {
    mapper.configure(SerializationFeature.INDENT_OUTPUT, pretty);
    return mapper.writeValueAsString(value);
}
```

Two requests with different `pretty` values can run concurrently. One request enables the feature while the other disables it on the same mapper. Output is no longer deterministically tied to each request's parameter.

Replace with a dedicated writer:

```java
public String export(Object value, boolean pretty) throws JsonProcessingException {
    ObjectWriter writer = mapper.writer();
    if (pretty) {
        writer = writer.with(SerializationFeature.INDENT_OUTPUT);
    }
    return writer.writeValueAsString(value);
}
```

Each call creates an immutable writer configuration from the base mapper. Requests do not need to mutate shared configuration state.

### 6.2. Avoiding Creating New Mappers Everywhere

Another anti-pattern is:

```java
public String toJson(User user) throws JsonProcessingException {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.writeValueAsString(user);
}
```

This code allocates a new mapper on every invocation. It incurs initialization overhead, loses framework-registered settings, and can produce inconsistent behavior across application components.

Inject the configured shared mapper or keep a specialized mapper created once. When changes apply only to a single read/write, create an `ObjectReader` or `ObjectWriter` from the base mapper.

## 7. Practical Scenarios and API Selection

### Scenario A: API Returns Compact JSON, Export Needs Readable JSON

Do not enable `INDENT_OUTPUT` on the singleton mapper. Create an `ObjectWriter` with this feature and reuse it for exports:

```java
private final ObjectWriter exportWriter;

public ExportService(ObjectMapper mapper) {
    this.exportWriter = mapper.writer()
        .with(SerializationFeature.INDENT_OUTPUT);
}
```

### Scenario B: One Endpoint Needs to Ignore New Fields from a Partner

Keep the mapper's default policy for other endpoints. Create a specialized reader:

```java
private final ObjectReader partnerReader;

public PartnerImportService(ObjectMapper mapper) {
    this.partnerReader = mapper.readerFor(PartnerPayload.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
}
```

### Scenario C: An Integration System Uses a Different Naming Strategy

If only field names change for an integration group's output, you can use a copied mapper created once:

```java
ObjectMapper partnerMapper = applicationMapper.copy();
partnerMapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
```

If the difference lies solely in serialization and can be expressed with annotations/views or an appropriate writer, consider `ObjectWriter` instead of creating a separate mapper.

### Scenario D: A Data Type Needs a Special Module Across the Whole Application

If all components need `LocalDate` support, the Java Time module is base configuration. Register the module before the mapper is used, via central configuration or framework integration. Do not re-register the module every time a service needs to serialize dates.

## 8. Decision Table

| Need | Recommended Tool | Reason |
|---|---|---|
| Setting up modules and global rules | Configure `ObjectMapper` at startup | Applies uniformly before sharing the mapper |
| Reading a DTO with dedicated features | `ObjectReader` | Immutable read configuration without modifying base mapper |
| Writing JSON with pretty printing | `ObjectWriter` | Option belongs strictly to the write operation |
| Writing with a JSON View or root name | `ObjectWriter` | Creates a specialized output policy |
| Need an independent, long-lived mapper rule set | `ObjectMapper.copy()` once | Keeps base settings and customizes the copy |
| Creating a new mapper per request | Avoid this | High cost and easily loses framework configuration |
| Mutating a singleton mapper per request | Avoid this | Can affect other requests and cause race conditions |

## 9. Notes on Thread Safety and Extension Components

### Immutable ObjectReader and ObjectWriter

`ObjectReader` and `ObjectWriter` are immutable configuration objects designed for safe reuse across threads. Methods like `with()` or `without()` return a new variant. They can be created during service initialization and stored in `final` fields.

However, reader/writer thread safety does not automatically guarantee that every custom serializer, deserializer, pretty printer, or collaborator you supply is safe. Mutable state inside extensions still requires proper management.

### DateFormat and Custom Formatters

Formatters can hold mutable state. Avoid sharing a non-thread-safe formatter across operations without understanding how Jackson uses or clones it. When a format is needed only for a write operation, prefer configuring it on the writer:

```java
ObjectWriter writer = mapper.writer()
    .with(new SimpleDateFormat("yyyy-MM-dd"));
```

If a formatter is reused, examine its thread safety and lifecycle. With Java Time, formatters in `java.time.format` are generally immutable and safe for concurrent use.

### Modules and Custom Serializers

Register modules before the mapper is used. A module may provide custom serializers/deserializers; if those instances hold state, design them to be safe for reuse or scope them appropriately. Do not repeatedly register modules to alter behavior for a single request.

### Multiple Mappers in Dependency Injection

If an application needs multiple purpose-specific mappers, name beans or use qualifiers to prevent injecting the wrong one:

```java
@Service
public class ExportService {
    private final ObjectMapper exportMapper;

    public ExportService(@Qualifier("exportObjectMapper") ObjectMapper exportMapper) {
        this.exportMapper = exportMapper;
    }
}
```

Having multiple mappers is not an issue when each mapper has a clear responsibility, is configured before use, and is reused. Problems arise when configuration ownership is unclear or when mappers have differing policies without clear names and injection points.

## Conclusion

Treat a shared `ObjectMapper` as base configuration finalized before the application begins processing data. Use `ObjectReader` for deserialization options, `ObjectWriter` for serialization options, and `ObjectMapper.copy()` only when an independent mapper created once and reused is needed. This organization keeps shared configuration stable, prevents one request from accidentally altering another request's behavior, and still lets each workflow maintain its own JSON policy.
