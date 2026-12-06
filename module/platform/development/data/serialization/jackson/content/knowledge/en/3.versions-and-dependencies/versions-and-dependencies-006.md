# Distinguishing Library APIs from Framework-Applied Default Configuration

When using Jackson in a Java application, JSON conversion results are influenced by multiple layers: Jackson's own library APIs, configurations the application sets on those APIs, and integration configurations automatically applied by a framework such as Spring Boot. Without distinguishing these layers, it is easy to mistakenly conclude that a behavior is Jackson's default in every environment, when in reality it only appears because the application is running under Spring Boot or because a separate configuration was loaded.

The key point to remember is that **the API describes the operations and capabilities the library provides; default configuration determines how those capabilities behave when the application has not overridden them; the framework may create and configure library objects before the application uses them**. The exact same `ObjectMapper.readValue(...)` call can yield different results if two `ObjectMapper` instances were created from different configuration sources.

## 1. Three layers to distinguish

In an application using Jackson, you can view it in three layers:

```mermaid
flowchart TB
    A[Java application] --> B[Framework integration]
    B --> C[Jackson API]
    C --> D[Jackson Core / Databind / Modules]
    B --> E[Application configuration]
    E --> B
```

### 1.1. Library API

An API (Application Programming Interface) is the set of classes, interfaces, methods, annotations, and conventions a library exposes for programs to use. For Jackson, familiar APIs include:

- `ObjectMapper`: converts between JSON and Java objects, the tree model, or other data types.
- `ObjectReader` and `ObjectWriter`: perform read/write operations with pre-configured types and options.
- `JsonParser` and `JsonGenerator`: read/write JSON at the token level.
- `JsonNode`, `ObjectNode`, and `ArrayNode`: work with the JSON tree.
- `JsonProperty`, `JsonIgnore`, `JsonCreator`, `JsonFormat`: annotations describing mapping rules.
- `Module`, `SimpleModule`: extend support for data types, serializers, and deserializers.

The API answers the question: **what can the program call and how can it call it?** An API is not synonymous with a specific configuration set. For example, `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` is a configuration option available in the Jackson API; enabling or disabling it is a decision about the mapper's behavior.

### 1.2. Library default configuration

Default configuration is the initial configuration state when a component is created and used without applying additional configuration. Defaults may include:

- Which features are enabled or disabled.
- How Java properties are discovered.
- Rules for handling date/time types, enums, numbers, and null.
- Which modules are registered.
- How JSON properties absent from the target class are handled.
- How syntax errors or mapping errors are handled.

Defaults are part of a specific library's or integration suite's behavior, not always an immutable guarantee across versions. When upgrading Jackson or a framework, some defaults may change. Therefore, read documentation for the exact running version if that behavior affects data contracts.

### 1.3. Framework-applied configuration

Frameworks often provide an integration layer to reduce repetitive configuration. With Spring Boot, auto-configuration can:

- Create a shared `ObjectMapper` if the application has not declared its own mapper.
- Build the mapper via `Jackson2ObjectMapperBuilder`.
- Apply `spring.jackson.*` properties from application configuration.
- Register Jackson modules present on the classpath or declared as beans per supported mechanisms.
- Connect the mapper to web components such as HTTP message converters.
- Allow the application to add customizations via builder customizers or module beans.

This is behavior of Spring's integration layer, not all of it is the behavior of a plain `new ObjectMapper()`. The framework may pick certain default values tailored to how it builds applications.

## 2. Jackson API is not Spring Boot configuration

The following example uses Jackson directly in Java:

```java
ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(customer);
Customer restored = mapper.readValue(json, Customer.class);
```

`ObjectMapper`, `writeValueAsString(...)`, and `readValue(...)` are Jackson APIs. The application creates the mapper itself using its constructor. This mapper receives Jackson's initial configuration plus any modules/features the application explicitly registers.

In Spring Boot, applications usually receive the mapper via dependency injection:

```java
@Service
public class CustomerJsonService {

    private final ObjectMapper mapper;

    public CustomerJsonService(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String toJson(Customer customer) throws JsonProcessingException {
        return mapper.writeValueAsString(customer);
    }

    public Customer fromJson(String json) throws JsonProcessingException {
        return mapper.readValue(json, Customer.class);
    }
}
```

The methods called are still Jackson APIs. The difference lies in how the mapper is created: Spring manages the bean and may have applied framework configuration before injecting it into the service.

If the same application both injects Spring's mapper and manually calls `new ObjectMapper()`, it is using two objects that can carry different configurations:

```java
@Service
public class MixedMapperService {

    private final ObjectMapper springMapper;
    private final ObjectMapper plainMapper = new ObjectMapper();

    public MixedMapperService(ObjectMapper springMapper) {
        this.springMapper = springMapper;
    }
}
```

`springMapper` receives the configuration of the Spring-managed bean. `plainMapper` is instantiated directly in the class and therefore does not automatically receive `spring.jackson.*` properties, builder customizers, or module beans that Spring applies to the managed mapper. This is a common reason why an HTTP endpoint and a manual serialization snippet inside a service produce different JSON.

## 3. Common Jackson API groups

### 3.1. ObjectMapper and data-binding operations

`ObjectMapper` is the central API when using Jackson Databind. Some common methods:

| Method | Purpose |
|---|---|
| `writeValueAsString(value)` | Writes an object as a JSON string |
| `writeValue(output, value)` | Writes JSON to a file or output stream |
| `readValue(json, Type.class)` | Reads JSON into a specific Java type |
| `readValue(json, TypeReference<T>)` | Reads JSON when generic type information must be preserved |
| `readTree(json)` | Reads JSON into a `JsonNode` tree |
| `convertValue(source, Target.class)` | Converts between types using the databinding mechanism |
| `registerModule(module)` | Registers an extension module |
| `configure(feature, state)` | Changes a feature's state |

Example of configuring a plain Jackson 2.x mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(SerializationFeature.INDENT_OUTPUT);
```

Both `disable(...)` and `enable(...)` are API methods. They modify the configuration of the specific mapper instance being called. They do not alter global configuration across all mappers in the JVM.

In Jackson 2.x versions supporting `JsonMapper.builder()`, you can construct the mapper using the builder style:

```java
ObjectMapper mapper = JsonMapper.builder()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .enable(SerializationFeature.INDENT_OUTPUT)
        .build();
```

In older versions or when compatibility with other APIs is needed, you can instantiate `ObjectMapper` and configure it before sharing. Consult documentation for the exact dependency version in the project.

### 3.2. ObjectReader and ObjectWriter

`ObjectReader` and `ObjectWriter` are specialized objects for read and write operations. They allow preparing a target type or dedicated options without continuously mutating the mapper's shared configuration.

```java
ObjectReader customerReader = mapper.readerFor(Customer.class);
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();

Customer customer = customerReader.readValue(json);
String formatted = prettyWriter.writeValueAsString(customer);
```

Readers/writers can be created for a specific type or formatting style and reused. This is useful when a single mapper serves multiple different data contracts.

### 3.3. Annotations as mapping metadata

Jackson annotations are placed on classes or properties to describe data rules:

```java
public class Customer {

    @JsonProperty("full_name")
    private String name;

    @JsonIgnore
    private String internalNote;

    // Constructor, getters, and setters.
}
```

`@JsonProperty` and `@JsonIgnore` belong to Jackson's API/metadata. They are not Spring Boot default configuration. A non-Spring Java application can still use these annotations provided the appropriate Jackson dependency is present.

Annotations are usually suitable when a rule belongs specifically to one model. If you want to change a global policy across the entire application, mapper or framework configuration may be more appropriate. Avoid letting annotations and global configuration conflict in ways that make the final rule hard for readers to determine.

### 3.4. Extension modules

Jackson organizes processing capabilities into modules. For example, `jackson-datatype-jsr310` supports Java Time types such as `LocalDate`, `LocalDateTime`, and `Instant`.

In a standalone Java application, modules can be registered directly:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
```

Or using Jackson's builder:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
```

The module must be present on the classpath. Writing `registerModule(...)` in source code cannot substitute for a missing dependency. In Spring Boot, compatible modules can be auto-registered by the framework's auto-configuration; therefore, the same `LocalDate` type may work with an injected Boot mapper yet fail with a manually constructed mapper if that mapper did not register the module.

## 4. Defaults of plain Jackson vs. Spring Boot

Do not memorize a list of defaults and apply it to every project. First determine where the mapper is created, which Jackson version is running, and whether a framework participates in configuration.

### 4.1. Mapper created directly via constructor

With:

```java
ObjectMapper mapper = new ObjectMapper();
```

the application uses Jackson Databind's initial configuration. Default features can affect results, such as handling JSON properties absent from the target Java type, pretty-printing JSON, or handling dates/times when the corresponding module is registered.

A common example used to observe differences is `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. In typical Jackson Databind configuration, this feature is enabled by default: if JSON contains a property unrecognized by the target class, reading can fail. The application can explicitly disable the feature using Jackson's API.

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

This example shows that the API provides the ability to change behavior. The states before and after calling `disable(...)` are configurations of the mapper, not two different APIs.

### 4.2. Mapper auto-configured by Spring Boot

When Jackson is on the classpath and the application uses Spring Boot, auto-configuration can create an `ObjectMapper` bean via `Jackson2ObjectMapperBuilder`. Spring Framework's builder applies certain default choices suited to Spring integration. In the Jackson 2 integration line commonly seen in Spring Boot 3, choices such as disabling `MapperFeature.DEFAULT_VIEW_INCLUSION` and disabling `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` are notable differences from a directly constructed plain mapper.

These are defaults of Spring's builder/integration layer in the corresponding release line. Do not generalize them as rules for all Spring versions, all Jackson versions, or other frameworks. `spring.jackson.*` properties, customizers, and application-declared beans can further alter the final outcome.

### 4.3. Comparison by mapper creation source

| Aspect | `new ObjectMapper()` | Spring Boot-managed mapper |
|---|---|---|
| Creation source | Application code calls constructor | Spring auto-configuration and builder |
| Jackson API | Used directly | Still uses the same Jackson API |
| Initial configuration | Per Jackson Databind defaults and registered modules | May include Spring builder and Boot defaults |
| `spring.jackson.*` | Not automatically read | Used by Boot to configure the auto-configured mapper |
| Module beans in Spring | Not automatically picked up | Can be integrated via Boot's mechanism |
| Dependency injection | Not automatically available | Can inject the bean into services/controllers |
| HTTP message converter | Not automatically wired | Spring MVC can use the context-configured mapper |

Importantly, the right-hand column is not a separate API set. It still calls `ObjectMapper`, `ObjectReader`, `ObjectWriter`, and Jackson APIs. The difference lies in how the object is created, configured, and shared.

## 5. Dependencies determine which APIs exist and which version runs

### 5.1. Core Jackson artifacts

In the Jackson 2.x ecosystem, common foundational artifacts are:

| Artifact | Primary responsibility |
|---|---|
| `jackson-core` | Streaming API, parser, and generator |
| `jackson-annotations` | Annotation metadata such as `@JsonProperty` |
| `jackson-databind` | Data binding, `ObjectMapper`, tree model |
| `jackson-datatype-jsr310` | Java Time API support |
| `jackson-datatype-jdk8` | Support for certain Java 8 types such as `Optional` |
| `jackson-module-parameter-names` | Support for inferring constructor parameter names in appropriate cases |

`jackson-databind` typically pulls in `jackson-core` and `jackson-annotations` as transitive dependencies. Datatype/additional modules may need separate declarations unless a starter or other dependency already brings them in.

### 5.2. Dependencies in a standalone Java application

If an application does not use Spring Boot, `jackson-databind` can be declared directly in Maven:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>${jackson.version}</version>
</dependency>
```

If Java Time is needed, add the corresponding module from the same version line:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
    <version>${jackson.version}</version>
</dependency>
```

In Gradle, the declaration is similar:

```groovy
dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:$jacksonVersion")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310:$jacksonVersion")
}
```

The examples use version variables to emphasize that the project must choose a specific version and keep artifacts/modules compatible. Do not copy an arbitrary version number from an old article without inspecting the current dependency graph.

### 5.3. Dependencies when using Spring Boot

Spring Boot applications typically pull in Jackson through the appropriate starter. For example, a web MVC application can declare:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

The starter pulls in dependencies needed for the web stack, including JSON/Jackson support per the dependency configuration of the Spring Boot version in use. Spring Boot dependency management governs compatible library versions within its dependency set.

When already using Spring Boot dependency management, there is usually no need to attach an explicit version to each Jackson artifact. Upgrading `jackson-databind` manually while keeping `jackson-core`, `jackson-annotations`, or modules at incompatible versions can cause linkage errors, missing method errors, or unpredictable behavior.

If there is a reason to override the Jackson version, follow the dependency management/BOM mechanism the project uses and inspect the entire related artifact group. Do not modify a single dependency in isolation upon seeing a vulnerability or new API while ignoring group-wide compatibility.

### 5.4. BOMs and synchronized version management

A BOM (Bill of Materials) is dependency management metadata for managing a group of library versions. Jackson has its own BOM to align artifacts in the same line. Spring Boot also provides dependency management for libraries it integrates.

When using Spring Boot, prefer the version set managed by Spring Boot unless the project has made an explicit upgrade decision. In standalone Java, you can import the Jackson BOM so Jackson artifacts share aligned versions.

The goal is to avoid a state like:

```text
jackson-databind       version A
jackson-core           version B
jackson-annotations    version C
jackson-datatype-jsr310 version D
```

Modules within the same ecosystem are typically released to work together as a single version line. Keeping them synchronized reduces the risk of runtime compatibility errors.

## 6. How Spring Boot applies Jackson configuration

### 6.1. Auto-configuration creates the mapper

Spring Boot can create an `ObjectMapper` bean when Jackson is present and no suitable application-provided bean exists. The mapper is typically built via `Jackson2ObjectMapperBuilder`, allowing Spring configuration properties and customizations to be applied centrally.

In a service or controller, inject the mapper:

```java
@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final ObjectMapper mapper;

    public CustomerController(ObjectMapper mapper) {
        this.mapper = mapper;
    }
}
```

For HTTP handling, Spring MVC also has `HttpMessageConverter`s to convert request/response bodies. The Jackson converter uses the mapper configured for the web application context. Thus, JSON accepted/returned by endpoints can reflect the Spring-managed mapper and converter.

### 6.2. Configuration via application.yml

Spring Boot provides the `spring.jackson.*` property group. For example:

```yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: false
    serialization:
      write-dates-as-timestamps: false
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: non_null
```

This example instructs the Boot-configured mapper to:

- Ignore JSON properties not declared in the target type during deserialization.
- Write dates and times in text form rather than numeric timestamps where the corresponding type/module supports that rule.
- Use `snake_case` property names.
- Omit null properties during serialization per the selected inclusion policy.

This is explicit application configuration. When a value appears in `application.yml`, do not call it a Jackson default or a Spring Boot default. It is a choice set by the project.

Supported property names and how they map to features can vary across Spring Boot lines. Cross-check configuration metadata for the exact version your project runs when a key is unrecognized.

### 6.3. Customizing the builder in code

When Java configuration is needed instead of YAML, a Spring Boot 3 application using Jackson 2 integration can declare a `Jackson2ObjectMapperBuilderCustomizer`:

```java
@Configuration
public class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> builder
                .featuresToDisable(
                        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
                )
                .featuresToEnable(
                        SerializationFeature.INDENT_OUTPUT
                );
    }
}
```

The customizer operates on the builder Spring uses to construct the mapper. This is a Spring Boot/Spring Framework integration API, not a method on `ObjectMapper`. It is an appropriate way to keep auto-configuration intact while adding application policies.

The class name `Jackson2ObjectMapperBuilderCustomizer` reflects Jackson 2 integration. If a project upgrades to a different major version or changes its Spring baseline, use the integration API matching that version rather than keeping the example mechanically.

### 6.4. Registering modules as beans

Spring applications can expose Jackson modules as beans so the framework includes them during mapper configuration:

```java
@Configuration
public class JacksonModuleConfiguration {

    @Bean
    Module customerModule() {
        SimpleModule module = new SimpleModule("customer-module");
        // Register custom serializers/deserializers if needed.
        return module;
    }
}
```

This is a skeleton example: the module can register custom serializers, custom deserializers, key serializers, or key deserializers. Avoid creating multiple modules with overlapping functionality or registering the same serializer in conflicting ways.

In standalone Java, beans do not exist, so modules must be registered directly with the mapper/builder. The same Jackson module can be reused in both environments; the mechanism for wiring the module into the mapper is what differs.

### 6.5. Declaring an ObjectMapper bean directly

An application can declare an `ObjectMapper` bean itself:

```java
@Configuration
public class CustomMapperConfiguration {

    @Bean
    ObjectMapper objectMapper() {
        return JsonMapper.builder()
                .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .build();
    }
}
```

When this bean satisfies the condition checked by auto-configuration, Spring Boot stops creating the corresponding default mapper. The application becomes responsible for ensuring the custom mapper has all required modules, naming strategies, date/time formats, and policies.

This option offers high control but also makes it easy to accidentally omit Boot's configuration. If you only want to change one feature, a customizer or `spring.jackson.*` usually preserves baseline configuration better than replacing the entire mapper bean.

## 7. Choosing the right configuration point

Not every requirement should be solved by creating a new mapper. Determine the scope of the rule you want to change.

| Need | Typically suitable approach | Scope of impact |
|---|---|---|
| Rename a specific property | `@JsonProperty` | Specific property/model |
| Exclude a sensitive field | `@JsonIgnore` or a separate DTO | Specific property/model |
| Change application-wide date/time rules in a Boot app | `spring.jackson.*` or builder customizer | Mapper configured by Boot |
| Register a shared data type | Jackson `Module`; in Boot can be provided as a bean | Mapper receiving that module |
| Read a specific generic type | `TypeReference` or `JavaType` | A single read operation |
| Pretty-print JSON for one call | `ObjectWriter` | A single write operation / created reader-writer |
| Apply distinct rules for one integration flow | Dedicated `ObjectReader`/`ObjectWriter` or intentional separate mapper | That integration flow |
| Replace the application's entire JSON policy | Define a custom mapper bean | Application-managed mapper; must check framework integration |

A useful principle: place rules at the narrowest scope that still satisfies the data contract. Rules belonging to a single property belong near that property; rules applying across the application belong in mapper configuration; rules serving a single partner or distinct format can use a dedicated reader/writer or separate mapper.

## 8. Differences that commonly cause bugs when running in a framework

### 8.1. Creating a new mapper inside a service

A service calling `new ObjectMapper()` will not receive `spring.jackson.*` properties applied to Spring's mapper. If the service uses this mapper to write JSON while controllers use Spring's managed mapper, outputs can differ.

Inject the mapper if the goal is to share the application's JSON policy. Create a separate mapper only for a clear reason, such as reading a partner format with independent rules.

### 8.2. Defining a custom bean causes auto-configuration to back off

When an application declares an `ObjectMapper` bean, auto-configuration's `@ConditionalOnMissingBean` condition may prevent the default bean from being created. If the custom bean lacks the Java Time module or naming strategy, endpoints may stop handling data as before.

When replacing the mapper bean, check everything Boot previously configured: modules, features, formats, inclusion rules, customizers, and related converters. An application starting cleanly does not prove the mapper behaves identically to the previous setup.

### 8.3. Overriding only one Jackson artifact

If `jackson-databind` differs in version from `jackson-core` or datatype modules, runtime may hit linkage or method errors. A directly declared dependency can also beat a BOM-managed version depending on the build tool's resolution rules.

Inspect dependency insight/dependency tree to see the final resolved versions. With Gradle, use `dependencyInsight`; with Maven, use `dependency:tree`. Inspect the entire Jackson group, not just the directly declared artifact.

### 8.4. Confusing HTTP configuration with service mapper configuration

A Spring MVC endpoint converts request bodies using an HTTP message converter. A service calling `mapper.readValue(...)` uses its injected mapper. If the application has multiple mappers or customized converters, the two paths can behave differently.

When investigating, trace the exact data path: whether the request body is read by a converter or manually from a stream; whether the response is written by a converter or serialized to a string by a service; and which bean is injected in each place.

### 8.5. Confusing annotations with global defaults

`@JsonInclude(Include.NON_NULL)` placed on a class/property has local scope. `spring.jackson.default-property-inclusion` sets a global policy for the Boot-managed mapper. If both are present, check Jackson's precedence rules and annotation placement to understand the actual outcome.

Do not delete annotations or change global config based solely on a single JSON output. Identify which metadata the property uses and which mapper performs serialization.

### 8.6. Upgrading framework versions while keeping old assumptions

Spring Boot manages a set of dependency versions. When upgrading Spring Boot, the Jackson version may change via dependency management. Integration APIs, supported properties, and builder defaults should also be re-verified.

When upgrading Jackson's major version, changes can be broader than a version number bump: packages, artifacts, APIs, or compatibility requirements may differ. Examples in this article use Jackson 2.x package names `com.fasterxml.jackson...`; switch to documentation for the right major version if the project has upgraded.

## 9. How to identify the actual mapper and configuration in an application

When seeing unexpected JSON, do not start by randomly flipping a feature. Identify the exact object performing the conversion.

### 9.1. Identify resolved dependencies

Check build files and the dependency graph:

```bash
# Gradle: view resolved Jackson dependencies
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath

# Maven: view dependency tree
mvn dependency:tree -Dincludes=com.fasterxml.jackson
```

The commands above illustrate how to look them up. Configuration names and filters may need adjustment for your project. The goal is to know the runtime version, not just the version written on a single build file line.

### 9.2. Identify where ObjectMapper is created

Search for the following in code:

- `new ObjectMapper()` or `JsonMapper.builder()`.
- `@Bean` methods returning `ObjectMapper`.
- Constructors receiving `ObjectMapper` via dependency injection.
- `Jackson2ObjectMapperBuilder` or customizers.
- Module beans and `spring.jackson.*` configuration.
- HTTP message converter customization if the web app customized converters.

Then trace the mapper used at the exact location where the issue occurs. Finding a mapper bean in the project does not prove every piece of code is using that bean.

### 9.3. Inspect features on the mapper

You can inspect the state of specific features on the mapper in use:

```java
boolean failOnUnknown = mapper.isEnabled(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
);

boolean writeDatesAsTimestamps = mapper.isEnabled(
        SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
);
```

Inspect the exact instance causing the behavior being explained. Printing the state of a different mapper provides no evidence about the mapper running inside a converter or service.

### 9.4. Write tests around JSON contracts

Tests should describe the outcomes the application needs to keep stable, for example:

```java
@Test
void readsUnknownPropertyAccordingToApplicationPolicy() throws Exception {
    String json = """
            {
              "name": "An",
              "age": 25,
              "extra": "value"
            }
            """;

    Customer customer = mapper.readValue(json, Customer.class);

    assertEquals("An", customer.getName());
    assertEquals(25, customer.getAge());
}
```

This example is valid only if the application's contract allows ignoring unknown properties and the actual mapper is configured that way. If the contract requires rejecting unknown properties, the test must expect an exception. What matters is that the test uses the mapper/path matching production, rather than constructing a separate mapper and drawing conclusions about Spring's configuration.

For HTTP endpoints, include web slice or integration tests sending real requests to verify that the message converter applies the right JSON policy.

## 10. A complete comparison example

Suppose the target class is as follows:

```java
public class Product {
    private String name;
    private int quantity;

    public Product() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

The input JSON includes an extra property:

```json
{
  "name": "Keyboard",
  "quantity": 2,
  "warehouseCode": "HCM-01"
}
```

With a plain Jackson mapper using typical Databind configuration, `FAIL_ON_UNKNOWN_PROPERTIES` being enabled can cause `readValue(...)` to throw an error because `warehouseCode` is unrecognized. If the feature is explicitly disabled, the mapper can ignore that property:

```java
ObjectMapper plainMapper = new ObjectMapper();
plainMapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

Product product = plainMapper.readValue(json, Product.class);
```

In a Spring Boot application using a mapper auto-configured via the Jackson 2 builder, this feature is typically already disabled by Spring's default choice. In that case, a controller can accept the JSON above without reconfiguring the feature. However, if a service instantiates `new ObjectMapper()`, the service can revert to Jackson Databind's default behavior and throw an error.

Three outcomes can be visualized:

| Path | Relevant configuration | Expected outcome |
|---|---|---|
| Standalone Java, `new ObjectMapper()` | Jackson Databind default | May reject unknown `warehouseCode` |
| Standalone Java, mapper with feature disabled | Application-set configuration | Ignores `warehouseCode` |
| Spring Boot, mapper auto-configured via Jackson 2 builder | Spring integration default, unless overridden | Typically ignores `warehouseCode` |

This example does not imply every application should ignore unknown properties. For some API contracts, rejecting unsupported fields helps catch clients sending malformed data. For APIs needing forward compatibility, ignoring unknown fields may be preferable. The decision belongs to the data contract and application policy; the framework merely provides ways to configure it.

## 11. Working principles when upgrading or changing configuration

When changing Jackson dependencies or configuration, clarify the following:

1. **Identify the major/minor versions** of Jackson and Spring Boot resolved at runtime.
2. **Identify the mapper creation source**: constructor in code, Jackson builder, or framework auto-configuration.
3. **Identify the active configuration**: library defaults, `spring.jackson.*`, annotations, customizers, modules, or reader/writer-specific settings.
4. **Keep dependencies synchronized** using a BOM or appropriate dependency management; do not upgrade a single artifact without checking related modules.
5. **Test JSON contracts** for both serialization and deserialization, especially null, unknown properties, dates/times, enums, decimals, and generic collections.
6. **Test the actual production path**: injected mapper, HTTP message converter, or dedicated integration flow.
7. **Document intentional configuration** if the application relies on a default prone to changing across versions.

When analyzing a Jackson behavior, split the question into three parts: which API is being called, what configuration the mapper instance holds, and who created/configured that instance. This breakdown helps locate the true cause instead of mistaking a Spring Boot-specific choice for a universal Jackson rule or vice versa.
