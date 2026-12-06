# Initializing a Mapper and Choosing Configuration Based on Version

In Jackson, `ObjectMapper` is the familiar entry point of the data binding layer: it converts Java objects into data and reads data to recreate objects. However, how a mapper is initialized and configured depends significantly on the major version being used. Jackson 2.x allows configuring directly on the mapper; Jackson 3.x switches to a builder model and immutable mappers.


When building an application, you need to determine simultaneously the Jackson version, Java version, data format, modules to register, and when configuration is finalized. Initialization code that is valid in Jackson 2 may fail to compile or behave differently when migrating to Jackson 3.

## 1. What is ObjectMapper initialized for?

`ObjectMapper` coordinates multiple components to perform serialization and deserialization:

- **Factory** creates parsers to read data and generators to write data. For JSON, this component is typically `JsonFactory`.
- **Configuration** determines how Jackson discovers properties, handles missing/null values, formats dates and times, enums, unknown properties, and many other rules.
- **Modules** add serializers, deserializers, annotation introspectors, or binding rules for specific Java types and libraries.
- **Cache** stores created serializer/deserializer metadata for reuse in subsequent read/write operations.

Common usage flow:

```text
Initialize factory (if streaming configuration is needed)
             |
             v
Initialize mapper / builder
             |
             +---- configure features
             |
             +---- register modules
             |
             +---- configure visibility, naming, date/time...
             |
             v
           build()
             |
             v
Mapper ready to read and write data
             |
       +-----+-----+
       |           |
       v           v
  ObjectReader  ObjectWriter
  (read)        (write)
```

For simple JSON, the default mapper is usually sufficient to get started. When an application has special data types, custom API contracts, or specific formatting requirements, additional configuration is needed before putting the mapper into use.

## 2. Initializing and Configuring in Jackson 2.x

Jackson 2.x remains the widely used branch in many existing systems. Java packages typically start with `com.fasterxml.jackson`, for example `com.fasterxml.jackson.databind.ObjectMapper`.

### 2.1. Initializing the Default Mapper

The shortest way is calling the no-argument constructor:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
```

This mapper uses default configuration and the default JSON factory. It can be used immediately to read/write Java types supported out of the box by Jackson:

```java
String json = mapper.writeValueAsString(order);
Order restored = mapper.readValue(json, Order.class);
```

This is a suitable choice for small examples or when the data contract needs no customization. In real applications, a mapper is typically created once, fully configured, and then reused via dependency injection or a shared component.

### 2.2. Configuring Directly on ObjectMapper

In Jackson 2.x, the mapper has methods such as `enable()`, `disable()`, `configure()`, `registerModule()`, `setDateFormat()`, and `setSerializationInclusion()`.

```java
ObjectMapper mapper = new ObjectMapper();

mapper.enable(SerializationFeature.INDENT_OUTPUT);
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.registerModule(new JavaTimeModule());
```

This approach is readable and remains supported in the 2.x line. It is especially common in legacy code or when working with versions prior to 2.10.

The essential rule to follow is to **complete all configuration before the first read or write**. Jackson 2.x's `ObjectMapper` is thread-safe once configured, but mutating configuration after the mapper starts operating is unsafe. Different threads may observe different configurations or encounter errors due to caches built under old configuration.

Do not let an arbitrary request call `mapper.enable(...)` or `mapper.registerModule(...)` on a shared singleton mapper. If each operation needs a different policy, look at `ObjectReader` and `ObjectWriter` covered later.

### 2.3. Using the Builder from Jackson 2.10 Onward

Starting from Jackson 2.10, you can configure a mapper using the Builder API. For JSON, the specialized builder is `JsonMapper.builder()`:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

JsonMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(SerializationFeature.INDENT_OUTPUT)
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();
```

Configuration steps are grouped before the `build()` call. This makes it easy for readers to see which policies the mapper was created with and prevents the mapper from being used before configuration is complete.

The Builder API is also a convenient choice when a project plans to upgrade to Jackson 3. The initialization syntax and many builder configuration calls resemble 3.x, although mappers created by Jackson 2.x retain direct configuration capabilities for backward compatibility.

**Note:** The builder in Jackson 2.x does not make `ObjectMapper` completely immutable. After `build()`, direct configuration methods on the mapper still exist. Therefore, the rule of configuring before use must still be followed.

### 2.4. Explicit Module Registration vs. Auto-Discovery

If an application needs Java Time support, you can register `JavaTimeModule`:

```java
JsonMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
```

If there are multiple supporting modules on the classpath and you want Jackson to automatically discover modules that have service provider metadata, Jackson 2.x provides:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.findAndRegisterModules();
```

These two approaches serve different purposes:

- Explicit registration makes it clear which modules the mapper uses, is easy to control, and is suitable when deterministic configuration is desired.
- Auto-discovery is convenient when an application has various modules depending on the classpath. The result depends on the actual artifacts present and their metadata.

Do not assume that simply adding a dependency means every manually created mapper has automatically registered the module. You must verify the mapper used in the actual processing flow.

### 2.5. Creating a Mapper with a Configured Factory

Sometimes an application needs to adjust behavior at the streaming layer, such as allowing extended JSON syntax or enabling duplicate key checks. You can build a `JsonFactory` via a builder and pass it to the mapper:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
        .build();

JsonMapper mapper = JsonMapper.builder(factory)
        .enable(SerializationFeature.INDENT_OUTPUT)
        .build();
```

The builder for `JsonFactory` has been available since Jackson 2.10. Configuring the factory and configuring the mapper address two different layers:

- The factory controls how the parser/generator reads and writes tokens.
- The mapper controls how tokens are mapped to Java objects.

Only configure the factory when the application genuinely needs to change streaming behavior. If the requirement is merely formatting output, handling unknown properties, or registering modules, configuring the mapper is sufficient.

## 3. Initializing and Configuring in Jackson 3.x

Jackson 3 is a new major version with changes to packages, dependencies, APIs, and default values. 3.x components require Java 17 or higher. Therefore, upgrading versions is not merely changing a version number in Gradle or Maven.

### 3.1. Builder Is the Primary Configuration Method

Jackson 3 still allows creating a default mapper with the no-argument constructor:

```java
ObjectMapper mapper = new ObjectMapper();
```

However, when customization is needed, use the builder:

```java
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.SerializationFeature;
import tools.jackson.databind.json.JsonMapper;

JsonMapper mapper = JsonMapper.builder()
        .enable(SerializationFeature.INDENT_OUTPUT)
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();
```

In Jackson 3, `ObjectMapper`, `JsonMapper`, and their corresponding factories are immutable objects. Do not configure them by calling setters or `enable()/disable()` directly on the mapper after creation. Instead, configure on the builder and call `build()`.

This organization produces a mapper with fixed configuration. The mapper can be shared across multiple threads without worrying about one thread accidentally altering the policy for other threads.

### 3.2. Creating Format-Specific Mappers

Jackson 3 recommends using format-bound mappers. For JSON, use `JsonMapper`:

```java
JsonMapper jsonMapper = JsonMapper.builder()
        .enable(SerializationFeature.INDENT_OUTPUT)
        .build();
```

For XML, use `XmlMapper`:

```java
XmlMapper xmlMapper = XmlMapper.builder()
        .build();
```

For YAML, use `YAMLMapper`:

```java
YAMLMapper yamlMapper = YAMLMapper.builder()
        .build();
```

Starting from Jackson 3, do not create a generic `ObjectMapper` and pass another format's factory to it as commonly seen in 2.x code:

```java
// Old pattern in Jackson 2.x:
ObjectMapper mapper = new ObjectMapper(new YAMLFactory());
```

Switch to the corresponding specialized mapper. This clarifies the format the mapper is responsible for and keeps the binding API aligned with its streaming backend.

### 3.3. Configuring Java Time in Jackson 3

In Jackson 2.x, applications typically add `jackson-datatype-jsr310` and register `JavaTimeModule` to support `java.time`. Jackson 3 integrates Java Time support directly into `jackson-databind`, so no separate dependency or module registration is required for this basic capability.

Date and time configuration in Jackson 3 uses `DateTimeFeature`:

```java
import tools.jackson.databind.cfg.DateTimeFeature;
import tools.jackson.databind.json.JsonMapper;

JsonMapper mapper = JsonMapper.builder()
        .disable(DateTimeFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();
```

In Jackson 3, `WRITE_DATES_AS_TIMESTAMPS` moved from `SerializationFeature` to `DateTimeFeature` and defaults to `false`, meaning dates and times are generally written as strings. The snippet above expresses an explicit policy; if accepting Jackson 3's default, calling `disable()` is unnecessary.

Similarly, `Optional` support and constructor parameter name auto-detection are built into `databind` in Jackson 3. When upgrading, review and remove old Java 8 module dependencies/registrations if they are no longer provided for the new major version.

### 3.4. Configuring a Factory Using Builder

Factories in Jackson 3 are also immutable. If you need to adjust how the parser/generator behaves, configure the factory first and pass the built factory to the mapper:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
        .build();

JsonMapper mapper = JsonMapper.builder(factory)
        .enable(SerializationFeature.INDENT_OUTPUT)
        .build();
```

Do not obtain a factory from a running mapper and mutate its configuration to affect subsequent operations. When a different streaming policy is needed, create a new factory with a builder and create a new mapper from that factory.

### 3.5. Deriving a New Configuration from an Existing Mapper

Because Jackson 3 mappers are immutable, you cannot mutate an existing mapper's configuration. You can use `rebuild()` to obtain a builder initialized from the current configuration:

```java
JsonMapper compactMapper = JsonMapper.builder()
        .disable(SerializationFeature.INDENT_OUTPUT)
        .build();

JsonMapper prettyMapper = compactMapper.rebuild()
        .enable(SerializationFeature.INDENT_OUTPUT)
        .build();
```

`rebuild()` creates a new builder. When `build()` is called, Jackson creates another mapper; `compactMapper` retains its original configuration.

In Jackson 2.x, `ObjectMapper.copy()` was the common way to create a copy with separate configuration. This method was removed in Jackson 3; use a builder or `rebuild()` to create a mapper with a different policy.

## 4. Notable Configuration Differences Between 2.x and 3.x

When switching major versions, code may still compile after changing packages, yet the JSON output changes because default configurations have changed. Some easily observable differences:

| Behavior | Jackson 2.x | Jackson 3.x |
|---|---|---|
| Mapper configuration | Directly mutable; Builder API available since 2.10 | Configured via builder; immutable mapper |
| Java requirement | 2.x line baseline is Java 8 | Java 17 or higher |
| Main package | `com.fasterxml.jackson.*` | `tools.jackson.*`, except the annotation package reused from 2.x |
| `FAIL_ON_UNKNOWN_PROPERTIES` | Enabled by default | Disabled by default |
| `FAIL_ON_TRAILING_TOKENS` | Disabled by default | Enabled by default |
| Writing date/time as timestamp | `WRITE_DATES_AS_TIMESTAMPS` enabled by default | `DateTimeFeature.WRITE_DATES_AS_TIMESTAMPS` disabled by default |
| Java 8 types integration | Typically register separate JDK 8/JSR-310 modules | These supports are built into `databind` |
| Format mapper | Can pass format factory to `ObjectMapper`; specialized mappers also available | Must use specialized mappers like `JsonMapper`, `XmlMapper`, `YAMLMapper` |
| Creating a variant configuration | Can use `copy()` or create another mapper | Use builder or `rebuild()`; `copy()` was removed |

Default changes can directly affect API contracts:

- If Jackson 2 rejected an unknown property while Jackson 3 ignores it, the cause may be `FAIL_ON_UNKNOWN_PROPERTIES`.
- If Jackson 2 successfully read a JSON object and ignored trailing tokens at the end of input, Jackson 3 may reject that input because `FAIL_ON_TRAILING_TOKENS` is enabled by default.
- If Jackson 2 wrote date/time as numbers while Jackson 3 writes ISO-8601 strings, the cause may be the default change and configuration relocation of `WRITE_DATES_AS_TIMESTAMPS`.
- If JSON property ordering changes, check `MapperFeature.SORT_PROPERTIES_ALPHABETICALLY` and `@JsonPropertyOrder`.

Do not rely on defaults to define critical data contracts. For date/time fields, enums, unknown properties, or property ordering, configure them explicitly when integrating systems require a stable representation.

### 4.1. Using Jackson 2 Defaults to Ease Migration

Jackson 3 provides a builder supporting part of Jackson 2's default configuration:

```java
JsonMapper mapper = JsonMapper.builderWithJackson2Defaults()
        .enable(SerializationFeature.INDENT_OUTPUT)
        .build();
```

This is useful when upgrading a large system and wanting to reduce the number of default differences to handle at once. However, it is not a full compatibility mode: it does not restore removed APIs, old packages, renamed classes, or changes not covered by this builder.

After enabling compatibility defaults, you must still run tests on real data and explicitly configure critical application behaviors.

## 5. Choosing Configuration Scope Based on Usage Needs

Not every configuration difference requires creating a new mapper. Jackson provides different configuration levels to target the exact scope of impact.

### 5.1. Global Configuration on the Mapper

Use mapper-level configuration for stable policies across a processing group, such as:

- Shared serializer/deserializer modules.
- Property naming and discovery rules.
- Unknown property handling policy.
- Date/time, timezone, and enum rules.
- Mix-ins or annotation introspectors.
- Streaming-layer factory and features.

In Jackson 2.x, create the mapper and finish configuring it before the first read/write. In Jackson 3.x, configure everything on the builder and share the mapper only after `build()` completes.

If two API groups have distinctly different data contracts—for example, one API needs strict validation while another must remain compatible with legacy payloads—create two separately configured mappers. This prevents one group's policy from accidentally affecting the other.

### 5.2. Using ObjectReader and ObjectWriter per Operation

`ObjectReader` and `ObjectWriter` are lightweight, immutable configuration objects that can be created from a mapper to apply per-operation policies.

Example creating a pretty-printing writer and a reader for a specific type:

```java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();

ObjectReader orderReader = mapper.readerFor(Order.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

String json = prettyWriter.writeValueAsString(order);
Order restored = orderReader.readValue(json);
```

This approach works well when you need to alter certain features for a read/write operation without changing the shared mapper. Readers/writers can be created per request or per use case without reinitializing the entire mapper.

However, readers/writers do not replace a dedicated mapper when deep binding structures such as the set of serializers/deserializers, mix-ins, or modules need to change. Those cases should use a separately configured mapper.

### 5.3. When Are Multiple Mappers Needed?

You can separate mappers along data contract boundaries:

| Need | Suitable Organization |
|---|---|
| Same JSON contract across the entire application | One shared mapper, fully configured upfront |
| Only pretty print or a single read feature differs | Use `ObjectReader` / `ObjectWriter` |
| Two APIs have different unknown property rules | Separate reader if only read features differ; separate mapper if deeper differences exist |
| A group of types needs custom serializers/deserializers | Mapper with dedicated module |
| Same objects need both JSON and XML | Separate `JsonMapper` and `XmlMapper` |
| Same format but two incompatible contracts | Two separate mappers with clearly named configurations |

Do not create a new mapper per service call or per HTTP request if the configuration is identical. Frequent mapper creation forfeits cache benefits and increases initialization overhead.

## 6. Managing Dependencies and Versions

Mapper configuration only works properly when Jackson artifacts on the classpath are compatible. Do not independently pick versions for `jackson-core`, `jackson-databind`, datatype modules, and dataformat modules.

### 6.1. Jackson 2.x

Jackson 2.x artifacts typically use groupIds starting with `com.fasterxml.jackson`. Example with Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:<jackson-2-version>"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-xml")
}
```

The BOM ensures artifacts within the same ecosystem use a compatible set of versions. When a project already uses Spring Boot or a BOM managing Jackson, prefer the version selected by the platform's dependency management unless there is a clear technical reason to override it.

### 6.2. Jackson 3.x

Core Jackson 3.x artifacts move to the `tools.jackson` groupId; for example:

```kotlin
dependencies {
    implementation(platform("tools.jackson:jackson-bom:<jackson-3-version>"))

    implementation("tools.jackson.core:jackson-databind")
    implementation("tools.jackson.dataformat:jackson-dataformat-xml")
}
```

Jackson 3 reuses the 2.x annotation artifact/package. If declared explicitly, `jackson-annotations` still belongs to the `com.fasterxml.jackson.core` groupId; typically this dependency is pulled in transitively by required artifacts and managed by the BOM.

Do not randomly mix Jackson 2 and 3 artifacts in the same binding path. Because packages and APIs differ, classes in `com.fasterxml.jackson.databind` cannot be used in place of classes in `tools.jackson.databind`. During an upgrade, inspect the dependency tree to detect 2.x versions pulled in transitively.

### 6.3. Choosing a Major Version for a Project

Consider the following criteria:

| Situation | Selection Guidance |
|---|---|
| Application must run on Java 8 or platforms not yet meeting Java 17 | Continue using a platform-compatible Jackson 2.x |
| Existing application is framework-managed with Jackson 2.x | Keep the framework-supported version; plan migration separately |
| New project running Java 17+ and integrating libraries support Jackson 3 | Prioritize evaluating Jackson 3.x |
| Need a branch with long-term support | Choose an LTS branch currently supported by the Jackson project; verify status on the Releases page |
| Need the latest version or new features | Can pick a newer stable branch, while accepting its support cycle and corresponding upgrade testing |

According to Jackson's published release policy, LTS branches in the 3.x and 2.x periods are specified on the release/versioning page; do not assume every latest minor release is LTS. Check branch status before locking versions in a project.

If the application uses Spring Boot or a similar framework, a Jackson version compatible with the framework is a mandatory criterion. Let the framework manage the default mapper if it provides auto-configuration. Customize via the builder/customizer mechanism supported by the framework version; avoid creating standalone `new ObjectMapper()` instances scattered across controllers and services, as those mappers may miss modules or policies configured by the framework.

## 7. Notes When Migrating from Jackson 2.x to 3.x

Migration requires reviewing dependencies, imports, configuration, and output data.

1. **Raise the Java baseline to 17.** Jackson 3.x requires JDK 17.
2. **Update groupIds and packages.** Most of `com.fasterxml.jackson.*` moves to `tools.jackson.*`. The important exception is `com.fasterxml.jackson.annotation`, which Jackson 3 still uses.
3. **Check databind annotations.** For instance, `@JsonSerialize`, `@JsonDeserialize`, `@JsonNaming` move to `tools.jackson.databind.annotation`; keeping old imports may cause Jackson 3 to ignore them.
4. **Move configuration to builders.** Replace direct configuration calls on mappers/factories with `JsonMapper.builder()`, `XmlMapper.builder()`, `JsonFactory.builder()`, and `build()`.
5. **Select format-specific mappers.** Change `new ObjectMapper(new YAMLFactory())` to `YAMLMapper`, and similarly for XML and other formats.
6. **Remove registrations of built-in Java 8 modules.** Review `jackson-datatype-jdk8`, `jackson-datatype-jsr310`, and `jackson-module-parameter-names`.
7. **Review renamed or removed APIs.** For example, `ObjectMapper.copy()` is gone; `JsonProcessingException` is replaced by `JacksonException`; many features and types have been renamed or moved across packages.
8. **Compare default behaviors.** Check unknown properties, trailing tokens, date/time, enums, property ordering, and critical data types.
9. **Test with representative payloads.** Verify both serialization and deserialization, including legacy payloads, nulls, missing fields, extra fields, unrecognized enums, timezones, and nested data.

You can upgrade incrementally: first adopt the Builder API and make configuration explicit in Jackson 2.x, then verify dependency/framework support for Jackson 3, and finally change packages and address API/default differences. This helps narrow down root causes if output data changes.

## 8. Common Configuration Mistakes

**Configuring the mapper after it has been used.** In Jackson 2.x, this breaks thread-safety assumptions and can leave caches out of sync with the intended configuration. In Jackson 3.x, direct configuration APIs have been removed. Finish configuration in the builder or create a new mapper.

**Creating standalone mappers in multiple places.** These mappers may not share the same modules, timezones, or data-handling policies. Centralize mapper creation in a configuration class or use the framework's mapper bean.

**Assuming Jackson 2's Builder makes the mapper immutable.** The Builder API since 2.10 provides structured initialization, but 2.x mappers still allow direct mutation. Only Jackson 3 enforces immutability for mappers and factories.

**Changing dependencies while keeping old imports.** Jackson 3 moves primary packages to `tools.jackson`. Some annotations remain under `com.fasterxml.jackson.annotation`, while annotations from databind have new packages. Unselective bulk replacement can break imports.

**Checking compilation without checking JSON output.** Default changes might not cause compile errors yet produce different payloads. Serialization/deserialization contract tests are essential, especially when JSON serves as an interface between services.

**Overriding individual artifacts separately.** Jackson modules must be mutually compatible. Use the BOM or framework dependency management instead of pinning unsynchronized versions.

## 9. Process for Selecting and Initializing a Mapper

When starting to configure a new mapper, follow this sequence:

1. **Identify the environment:** Java version, Jackson major version, framework, and dependency management in use.
2. **Choose the format:** use `JsonMapper` for JSON, `XmlMapper` for XML, `YAMLMapper` for YAML, and corresponding specialized mappers/factories for other formats.
3. **Choose the initialization style:** Jackson 2.10+ should prefer the Builder API; Jackson 3.x uses the Builder for all custom configurations.
4. **Register required modules:** add only modules required by the current major version; check whether modules are already auto-registered by the framework.
5. **Declare key policies:** unknown fields, trailing tokens, date/time, timezone, enums, nulls, and naming.
6. **Build once and reuse:** share the mapper once configuration completes; use reader/writer for per-operation variations.
7. **Test with real data:** verify output JSON/XML/YAML and deserialization accuracy against the contract.

For example, a Java 17 service using Jackson 3 to exchange JSON can initialize its mapper as follows:

```java
JsonMapper mapper = JsonMapper.builder()
        .enable(SerializationFeature.INDENT_OUTPUT)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .build();
```

If the same service also outputs XML, create a separate `XmlMapper` using the XML builder. If one endpoint needs to ignore unknown properties in a specific operation, create a dedicated `ObjectReader` instead of mutating the shared mapper.

## 10. Conclusion

How a mapper is initialized reflects how Jackson manages configuration and object lifecycles. In Jackson 2.x, `new ObjectMapper()` alongside direct configuration remains common, while the Builder API since 2.10 structures configuration and prepares for migration. In Jackson 3.x, mappers and factories are immutable, so all custom configuration must go through builders; format-specific mappers must also be chosen explicitly.

Base your configuration approach on the major version, Java version, framework, and data contract. Place stable settings at the mapper level, per-operation settings on `ObjectReader`/`ObjectWriter`, and separate mappers when contracts genuinely differ. Most importantly, test serialization/deserialization results rather than assuming two major versions share the same defaults.

## References

- [Jackson Project — versions, releases, and BOM](https://github.com/FasterXML/jackson)
- [Jackson 3 Migration Guide](https://github.com/FasterXML/jackson/blob/main/jackson3/MIGRATING_TO_JACKSON_3.md)
- [Jackson 2.10 ObjectMapper API](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-databind/2.10.0/com/fasterxml/jackson/databind/ObjectMapper.html)
- [Jackson 2.10 JsonMapper.Builder API](https://www.javadoc.io/static/com.fasterxml.jackson.core/jackson-databind/2.10.0/com/fasterxml/jackson/databind/json/JsonMapper.Builder.html)
- [Jackson 3 DateTimeFeature API](https://javadoc.io/doc/tools.jackson.core/jackson-databind/latest/tools/jackson/databind/cfg/DateTimeFeature.html)
