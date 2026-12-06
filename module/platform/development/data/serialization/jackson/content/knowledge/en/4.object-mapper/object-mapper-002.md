# Configuring Once Before Sharing Across the Application

`ObjectMapper` is the primary entry point of Jackson Databind. Applications use it to convert Java objects into JSON and read JSON into Java types. In a Spring Boot application or a multi-threaded Java application handling concurrent requests, the same mapper is typically used by many components. Therefore, how `ObjectMapper` is created and configured directly affects consistency, performance, and concurrency safety.

The key principle is to **finish configuring `ObjectMapper` before performing the first read or write, then share the configured mapper**. `ObjectMapper` is designed for concurrent use once its configuration is no longer modified. If a rule variation is needed for a specific operation, use `ObjectReader` or `ObjectWriter` instead of modifying the shared mapper.

## 1. Why Configure Once?

An `ObjectMapper` is more than a JSON conversion function. It holds configuration and mapping-support components such as:

- Rules for recognizing Java properties, JSON field names, and field/getter/setter access.
- Features governing how values are written or read.
- Extension modules for data types like Java dates and times.
- Custom serializers and deserializers.
- Buffers and caches used to look up, construct, and reuse serializers/deserializers.

When the mapper is used for the first time, Jackson may construct and cache mapping components based on the current configuration. If the application continues modifying configuration while other threads are using the mapper, operations may observe inconsistent policies or produce unpredictable behavior.

Example of the recommended lifecycle:

```mermaid
flowchart TD
    A[Create ObjectMapper] --> B[Register modules]
    B --> C[Configure features and property rules]
    C --> D[Finalize configuration]
    D --> E[Expose mapper to application]
    E --> F[Multiple threads read and write concurrently]
```

`ObjectMapper` is thread-safe if all configuration is completed before read/write operations begin. After that point, treat the mapper as an immutable configuration component for the remainder of the application's lifecycle.

## 2. Configuring `ObjectMapper` in Plain Java Applications

With Jackson 2, you can create the mapper, register modules, and configure features before returning the mapper to the rest of the application.

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JacksonConfiguration {
    private JacksonConfiguration() {
    }

    public static ObjectMapper createMapper() {
        ObjectMapper mapper = new ObjectMapper();

        // Register modules before the mapper is used.
        mapper.registerModule(new JavaTimeModule());

        // Naming and property inclusion rules.
        mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
        mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);

        // JSON read/write rules.
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        return mapper;
    }
}
```

The example above requires the `jackson-datatype-jsr310` dependency matching the Jackson version in use to provide `JavaTimeModule`. Jackson dependencies should be managed at the same version, typically via the Jackson BOM or Spring Boot's dependency management.

The configurations in the example have the following effects:

| Configuration | Effect |
|---|---|
| `registerModule(new JavaTimeModule())` | Adds support for Java Time API date/time types such as `LocalDate`, `LocalDateTime`, and `Instant`. |
| `SNAKE_CASE` | Maps Java property names like `createdAt` to JSON names like `created_at`. |
| `NON_NULL` | Excludes properties with `null` values during normal serialization. |
| Disable `WRITE_DATES_AS_TIMESTAMPS` | Writes date/time as strings according to the module's serializer instead of numeric timestamps/arrays. |
| Disable `FAIL_ON_UNKNOWN_PROPERTIES` | Ignores JSON properties that have no matching property in the target type, rather than throwing an error. |

This is an illustrative policy, not a mandatory configuration set for every application. For example, an API with a strict contract might keep `FAIL_ON_UNKNOWN_PROPERTIES` enabled to detect mismatched payload versions early. A system that needs to distinguish `null` from omitted properties must also choose an appropriate inclusion rule.

### 2.1. Using the Configured Mapper

Once created, the mapper can be stored in a configuration object or shared component:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public final class UserJsonService {
    private final ObjectMapper objectMapper;

    public UserJsonService(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public String toJson(User user) throws Exception {
        return objectMapper.writeValueAsString(user);
    }

    public User fromJson(String json) throws Exception {
        return objectMapper.readValue(json, User.class);
    }
}
```

`UserJsonService` does not create a mapper inside each method. It receives an externally configured mapper, ensuring the entire application uses the same mapping policy.

## 3. Sharing `ObjectMapper` Across Multiple Threads

In a server, many requests may be processed concurrently. If each request creates a new `ObjectMapper`, the application repeatedly rebuilds configuration and mapping components. This consumes extra memory and initialization time, while making JSON rules prone to scattering across the codebase.

Typically, a fully configured mapper can be shared as a singleton:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public final class ApplicationJson {
    private static final ObjectMapper MAPPER =
            JacksonConfiguration.createMapper();

    private ApplicationJson() {
    }

    public static ObjectMapper mapper() {
        return MAPPER;
    }
}
```

Threads can concurrently call `writeValueAsString()` or `readValue()` on the same mapper, provided no thread continues modifying the mapper configuration after it has been put into service.

### 3.1. Distinguishing Thread-Safe from Immutable

These two concepts are related but not identical:

- **Thread-safe:** multiple threads can invoke supported operations concurrently without corrupting internal state.
- **Immutable:** state cannot be changed after creation.

`ObjectMapper` exposes mutable configuration APIs, so it is not strictly an immutable object. Jackson guarantees safe concurrent sharing when configuration is completed prior to the first read/write. Thus, the proper usage pattern is to configure the mapper during initialization and never mutate it during request processing.

Another point to note is that custom serializers/deserializers are typically cached and reused by Jackson. If they hold mutable per-request state, multiple threads can overwrite each other's data. Design them without per-request state; operation-dependent data should be passed through appropriate parameters or context.

## 4. Using `ObjectReader` and `ObjectWriter` for Per-Operation Configuration

Sometimes an application needs a read/write variation without altering the global policy. For example:

- An endpoint needs human-readable JSON formatting for downloads.
- A data import pipeline needs to ignore unknown fields, while the main API still rejects unknown fields.
- An operation needs to fix a specific target or output type.

Jackson provides `ObjectReader` and `ObjectWriter` for these cases. They are immutable configuration objects; `with()` or `without()` returns a new reader/writer with the corresponding configuration. They can be safely reused and shared.

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.SerializationFeature;

public final class UserJsonService {
    private final ObjectMapper mapper;
    private final ObjectReader strictUserReader;
    private final ObjectReader tolerantUserReader;
    private final ObjectWriter compactUserWriter;
    private final ObjectWriter prettyUserWriter;

    public UserJsonService(ObjectMapper mapper) {
        this.mapper = mapper;

        this.strictUserReader = mapper.readerFor(User.class);
        this.tolerantUserReader = mapper.readerFor(User.class)
                .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        this.compactUserWriter = mapper.writerFor(User.class)
                .without(SerializationFeature.INDENT_OUTPUT);
        this.prettyUserWriter = mapper.writerFor(User.class)
                .withDefaultPrettyPrinter();
    }

    public User readStrict(String json) throws Exception {
        return strictUserReader.readValue(json);
    }

    public User readTolerant(String json) throws Exception {
        return tolerantUserReader.readValue(json);
    }

    public String writeCompact(User user) throws Exception {
        return compactUserWriter.writeValueAsString(user);
    }

    public String writePretty(User user) throws Exception {
        return prettyUserWriter.writeValueAsString(user);
    }
}
```

In the example, `mapper` retains the global configuration. `strictUserReader` and `tolerantUserReader` represent two distinct reading policies, while the two writers produce compact or pretty JSON. None of the operations mutate the mapper's global configuration.

For generic types, you can create a reader using `TypeReference`:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectReader;
import java.util.List;

ObjectReader usersReader = mapper.readerFor(
        new TypeReference<List<User>>() {}
);

List<User> users = usersReader.readValue(json);
```

`ObjectReader` and `ObjectWriter` are well-suited for predetermined variations. If each request requires different data, do not store request-specific data in fields of shared readers/writers or serializers.

## 5. Configuring the Mapper in Spring Boot

Spring Boot typically auto-configures Jackson when appropriate dependencies are present. Applications should leverage the Spring Boot-managed `ObjectMapper` so HTTP message converters and injected components share the same policy.

### 5.1. Configuring via `application.yml`

For common options, you can declare them in application configuration:

```yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: NON_NULL
    deserialization:
      fail-on-unknown-properties: false
    serialization:
      write-dates-as-timestamps: false
```

Spring Boot applies these properties when automatically creating the mapper. Jackson modules on the classpath, such as the Java Time support module, are also handled by Boot's builder according to its auto-configuration mechanism.

### 5.2. Customizing via `Jackson2ObjectMapperBuilderCustomizer`

When Java configuration is needed, you can add a customizer for the builder used by Spring Boot:

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.SerializationFeature;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JacksonConfig {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> builder
                .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
                .serializationInclusion(JsonInclude.Include.NON_NULL)
                .featuresToDisable(
                        SerializationFeature.WRITE_DATES_AS_TIMESTAMPS,
                        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
                );
    }
}
```

The customizer is applied during mapper creation. When using the mapper in a service, inject the `ObjectMapper` bean:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Service;

@Service
public class ExportService {
    private final ObjectMapper objectMapper;

    public ExportService(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public String export(User user) throws Exception {
        return objectMapper.writeValueAsString(user);
    }
}
```

There is no need to instantiate `new ObjectMapper()` in each service. If you declare a new `ObjectMapper` bean yourself, make sure you understand whether it replaces or alters the mapper provided by Spring Boot auto-configuration. Create a separate mapper only when an independent data contract genuinely requires a different policy.

## 6. Configurations to Decide Before Sharing

No single set of features fits every system. Before putting a mapper into service, define the application's JSON contract.

### 6.1. Property Naming

`PropertyNamingStrategies` determines how Java property names map to JSON names and vice versa.

```java
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
```

For example, `createdAt` maps to `created_at`. Choose a strategy matching the API or storage system the application communicates with. If only one property has a special name, `@JsonProperty` is usually clearer than changing the strategy for the entire mapper.

### 6.2. Null Property Policy

```java
mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
```

`NON_NULL` omits properties with null values when writing JSON. Other options like `NON_EMPTY` can also omit empty strings, collections, or maps depending on Jackson's rules. Consider the API contract: some clients explicitly distinguish between a missing field and a field with a `null` value.

### 6.3. Unknown Fields on Read

```java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Disabling this feature makes Jackson ignore fields absent from the target Java type. That can help older clients accept extended JSON, but it can also mask typos in field names or contract version mismatches. If unexpected data must be caught, keep strict mode enabled and handle exceptions at the API boundary.

### 6.4. Date/Time and Timezone

For the Java Time API, register `JavaTimeModule` and standardize date/time representation:

```java
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

For example, `LocalDate` can be written as a string like `2026-11-12`; `Instant` represents a point in time in UTC. Distinguish `LocalDateTime`, which carries no timezone/offset, from `OffsetDateTime` or `Instant`. Do not artificially attach a timezone to a value lacking that information unless specified by the data contract.

### 6.5. Pretty Printing

`SerializationFeature.INDENT_OUTPUT` produces indented JSON that is easy to read when writing files or debugging. For typical API responses, compact JSON saves bandwidth. You can keep the default mapper compact and use `ObjectWriter.withDefaultPrettyPrinter()` only for file export operations.

## 7. Why Avoid Changing Configuration After the Mapper Is in Use?

Suppose one service serializes with a shared mapper, and another service calls `setPropertyNamingStrategy()` to switch to `SNAKE_CASE` during request handling. Other concurrent operations might already be using serializers cached by Jackson under the previous configuration. As a result, the application's mapping policy becomes inconsistent across requests.

Some `ObjectMapper` configuration methods can still be called after creation, but that does not mean mutating configuration during shared use is safe. Jackson documentation recommends completing mapper configuration before the first read/write operation.

If a policy change is needed:

1. Determine whether it is a per-operation rule or an independent JSON contract.
2. If only read/write behavior differs for one operation, create an `ObjectReader` or `ObjectWriter` from the current mapper.
3. If a completely independent configuration set is required, create a separate mapper and finish configuring it before use.
4. Do not mutate a singleton mapper being used by other threads.

`ObjectMapper.copy()` can create a new mapper based on the current configuration. However, copying a mapper costs nearly as much as creating a new one; do not call `copy()` per request. Create the copy during initialization if an independent policy is genuinely needed.

## 8. Common Design Mistakes

### 8.1. Creating a Mapper on Every Call

```java
public String toJson(User user) throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.writeValueAsString(user);
}
```

This repeats initialization and bypasses the application's unified modules/configuration. Inject the shared mapper or accept it via constructor.

### 8.2. Registering Modules After Processing Data

Registering modules or custom serializers/deserializers after the mapper has already been put into use makes the configuration lifecycle hard to control. Complete all registrations during initialization.

### 8.3. Using One Mapper for Two Incompatible JSON Contracts

A system might exchange data with an external partner while also storing internal snapshots. The two contracts can differ in field names, inclusion rules, date/time formats, or unknown field policies. In such cases, use two separately configured mappers with clear names and scopes. Each mapper still must finish configuration before being shared.

### 8.4. Custom Serializers Holding Per-Request State

Serializers/deserializers can be cached and reused by Jackson across many operations. Do not store temporary data like the current user, request ID, or active value in mutable fields of a shared serializer/deserializer. If rules depend on properties, consider contextual serializers/deserializers; if they depend on the operation, pass data through appropriate context or read/write APIs.

### 8.5. Enabling Default Typing Unsafely

Do not broadly enable default typing for JSON from untrusted sources. This mechanism can embed type metadata in JSON and affect which types get instantiated during deserialization. If polymorphism is needed, declare subtypes and type information policies with clear limits, and verify security configuration for your Jackson version.

## 9. Choosing How to Organize Configuration

| Scenario | Suitable Organization |
|---|---|
| Plain Java application, single JSON policy | One factory/configuration class creating the mapper once; inject or share the mapper after configuration |
| Spring Boot using JSON for REST APIs | Customize the auto-configured mapper via `spring.jackson.*` or `Jackson2ObjectMapperBuilderCustomizer` |
| One operation needs different formatting or features | Use `ObjectReader` / `ObjectWriter` |
| Two integrations with different JSON contracts | Two separate mappers, each configured before use |
| Need custom serializer/deserializer | Register module or annotations during initialization |
| Multiple threads reading/writing concurrently | Use a fully configured mapper; do not mutate configuration during processing |

Configuring `ObjectMapper` once establishes a stable conversion policy across the application. A shared mapper reuses caches and avoids repeated initialization; `ObjectReader` and `ObjectWriter` provide immutable per-operation variants; and Spring Boot can manage mapper lifecycles centrally via auto-configuration. When multiple data contracts are needed, separate mappers upfront and define clear usage boundaries for each.
