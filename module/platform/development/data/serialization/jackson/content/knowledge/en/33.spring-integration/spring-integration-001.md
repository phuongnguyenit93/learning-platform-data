# Distinguishing Self-Created Mappers from Spring-Managed Mappers

In a Spring application, Jackson is often used in many places: controllers reading JSON requests, converters writing responses, services reading messages, jobs loading configuration files, and business code converting objects. Therefore, the choice of `ObjectMapper` does not affect only a single `readValue()` or `writeValueAsString()` call; it also determines whether components across the application share the same understanding of a JSON contract.

A mapper created with `new ObjectMapper()` has Jackson's default configuration plus whatever the code directly registers on that instance. A mapper configured by Spring Boot is typically created from Spring's auto-configuration and builder, and can receive properties, `Module` beans, customizers, and settings declared by the application. If you create a mapper manually inside a service or controller, your code may inadvertently bypass settings that are being applied at the HTTP layer.

**The practical principle is to reuse the mapper provided by the Spring application for flows that require the same serialization policy; customize that mapper at Spring's configuration point.** Only create a separate mapper when there is a real data boundary that requires a different policy—such as YAML instead of JSON, a legacy format, or a data source with its own trust boundary. In that case, give the bean a clear name, configure it completely, and inject it using a qualifier.

This lesson uses Spring Boot 3 with Jackson 2 in its examples to illustrate familiar APIs such as `ObjectMapper`, `Jackson2ObjectMapperBuilderCustomizer`, and `MappingJackson2HttpMessageConverter`. Class names and integration mechanisms may change in newer major versions, especially when a project migrates to Jackson 3; always verify against your project's actual dependencies and framework version.

## 1. What Is ObjectMapper in a Spring Application?

`ObjectMapper` is the center of Jackson databinding. It coordinates the components that read JSON into Java objects and write Java objects to JSON. A mapper's configuration can include:

- Modules for additional data types such as `java.time`, `Optional`, or types from other libraries.
- `SerializationFeature` and `DeserializationFeature`.
- Naming strategy, visibility, and inclusion policy.
- Mix-in annotations and subtype registry.
- Custom serializers, deserializers, key serializers, and key deserializers.
- Coercion rules, null handling, and parser/generator configuration.
- Serializer/deserializer caches and resolved metadata.

A Spring application usually has one or more mappers with well-defined policies. Spring manages the bean lifecycle; Jackson provides reading/writing behavior and mapper thread-safety rules. These two responsibilities should be kept distinct: Spring creates and injects the instance; Jackson decides how the instance processes data.

Example of a service receiving a mapper via constructor injection:

~~~java
@Service
public class OrderJsonService {
    private final ObjectMapper objectMapper;

    public OrderJsonService(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public OrderRequest parse(String json) throws JsonProcessingException {
        return objectMapper.readValue(json, OrderRequest.class);
    }
}
~~~

The service does not need to decide modules, naming strategies, or features itself. It uses the policy provided by the application's composition root.

## 2. Self-Created Mapper with new ObjectMapper()

Here is one way to create an independent mapper:

~~~java
ObjectMapper mapper = new ObjectMapper();
~~~

This instance is created directly from Jackson. It does not automatically become a bean in the Spring `ApplicationContext` and does not automatically receive all configurations that Spring Boot applies to the application's mapper.

If the code needs `java.time` support, you can register the module:

~~~java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());
~~~

If naming strategies, inclusion policies, or custom serializers are needed, the code must also configure them on this instance manually. When the application adds a module or changes a policy in Spring configuration, a manually created mapper inside a service does not update automatically.

A self-created mapper is not always wrong. It is appropriate when you need a standalone codec, a small tool not running inside Spring, a specialized mapper for a different format, or an intentionally isolated serialization policy. Problems arise when a separate mapper is created accidentally in a flow that is supposed to follow the application's shared configuration.

### 2.1. Anti-pattern: creating a mapper in every method

~~~java
@Service
public class OrderJsonService {
    public OrderRequest parse(String json) throws JsonProcessingException {
        ObjectMapper mapper = new ObjectMapper();
        return mapper.readValue(json, OrderRequest.class);
    }
}
~~~

On every call, the method creates a new mapper. This repeats initialization cost, fails to leverage the caches of a shared instance, and makes configuration hard to keep consistent. If another endpoint uses the Spring-managed mapper, the two processing paths can produce different results for the same JSON.

### 2.2. A self-created static mapper can also cause configuration drift

~~~java
public final class JsonUtils {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private JsonUtils() {
    }

    public static String toJson(Object value) throws JsonProcessingException {
        return MAPPER.writeValueAsString(value);
    }
}
~~~

This avoids creating a mapper on every call, yet still creates a mapper outside Spring. It can miss customizers, module beans, and properties configured by the application. A static mapper is also hard to replace in tests and makes it difficult to separate policies across trust boundaries.

If a helper needs to use the application configuration, turn it into a component that receives `ObjectMapper` via constructor or receives a configured `ObjectWriter`. Do not use a default static mapper merely for call-site convenience.

## 3. How Is a Spring Boot-Managed Mapper Formed?

When the appropriate Jackson dependencies are on the classpath, Spring Boot can auto-configure Jackson integration. In typical Spring Boot 3 / Jackson 2 applications, this mechanism usually builds an `ObjectMapper` from `Jackson2ObjectMapperBuilder` and exposes it as a bean in the `ApplicationContext`.

The configuration process can combine:

- Properties under `spring.jackson.*`.
- `Module` beans in the `ApplicationContext`.
- `Jackson2ObjectMapperBuilderCustomizer`.
- Framework-provided configurations and auto-configuration.
- Auto-configuration conditions, such as whether the application has already declared a corresponding bean.

As a result, a mapper injected into a service can use the same modules and policies established for the application. In Spring Boot, the default bean usually has singleton scope, meaning consumers receive the same instance unless the application defines additional mappers or qualifiers.

Do not assume every Spring version creates the mapper with the exact same internal details. Check the auto-configuration of your project's exact version if you need to know precisely which beans are created and which instance each converter uses.

## 4. Injecting the Spring-Managed Mapper

The standard approach is constructor injection:

~~~java
@Service
public class CustomerJsonService {
    private final ObjectMapper mapper;

    public CustomerJsonService(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public CustomerRequest read(String json) throws JsonProcessingException {
        return mapper.readValue(json, CustomerRequest.class);
    }

    public String write(CustomerResponse response) throws JsonProcessingException {
        return mapper.writeValueAsString(response);
    }
}
~~~

Benefits:

1. The service uses a mapper configured in a single centralized place.
2. The dependency is explicit in the constructor, making it easy to test and substitute.
3. No repeated module registration across individual classes.
4. The mapper can be controlled via Spring profiles or application configuration.
5. The same policy can be reused across multiple services.

If only one primary mapper is needed, injection by type is usually sufficient. If there are multiple `ObjectMapper` beans, use `@Qualifier` so Spring knows unambiguously which instance to inject.

## 5. A Spring-Managed Mapper Does Not Mean Mutable Forever

Jackson's `ObjectMapper` is designed for concurrent use across multiple threads once configuration is complete before reading or writing begins. A Spring singleton bean shares the instance, but it does not automatically make post-startup configuration changes safe.

Do not do this:

~~~java
@Service
public class ExportService {
    private final ObjectMapper mapper;

    public ExportService(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String exportPretty(Object value) throws JsonProcessingException {
        mapper.enable(SerializationFeature.INDENT_OUTPUT);
        String json = mapper.writeValueAsString(value);
        mapper.disable(SerializationFeature.INDENT_OUTPUT);
        return json;
    }
}
~~~

If two requests run concurrently, one request can observe the feature that the other request just enabled or disabled. The output will depend on execution timing.

Configure the mapper during startup. For a per-operation variation, use `ObjectWriter` or `ObjectReader`:

~~~java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
ObjectWriter compactWriter = mapper.writer();

String pretty = prettyWriter.writeValueAsString(value);
String compact = compactWriter.writeValueAsString(value);
~~~

Readers and writers hold their own configuration without mutating the singleton mapper. Custom serializers and deserializers must also be concurrency-safe; a thread-safe mapper does not automatically make a custom component with mutable state thread-safe.

## 6. Customizing the Spring Boot Mapper with Properties

For common settings, prefer Spring Boot configuration properties instead of creating a new mapper.

Example `application.yml`:

~~~yaml
spring:
  jackson:
    serialization:
      indent-output: false
      write-dates-as-timestamps: false
    deserialization:
      fail-on-unknown-properties: true
    default-property-inclusion: non_null
~~~

Exact property names and supported features depend on the Spring Boot version. Check the configuration metadata/reference for your project's version before using a specific key.

Properties are well-suited for simple, declarative configuration that is easy to vary by profile:

~~~yaml
# application-dev.yml
spring:
  jackson:
    serialization:
      indent-output: true
~~~

~~~yaml
# application-prod.yml
spring:
  jackson:
    serialization:
      indent-output: false
~~~

Profile-based configuration distinguishes environments without requiring services to toggle features on a shared mapper. Never feed values sent directly by a request into global configuration properties.

## 7. Customizing with Jackson2ObjectMapperBuilderCustomizer

When properties are not expressive enough or advanced configuration is needed, Spring Boot 3 / Jackson 2 supports customizers for `Jackson2ObjectMapperBuilder`.

~~~java
@Configuration
public class JacksonConfiguration {

    @Bean
    public Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.featuresToDisable(
                    SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
            );

            builder.featuresToEnable(
                    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
            );
        };
    }
}
~~~

A customizer adds configuration to the builder managed by Spring Boot. This is usually preferable to declaring a completely new `ObjectMapper` just to change one feature, because the application still follows the framework's standard configuration mechanism.

Multiple customizers can be registered, but keep them clearly scoped and avoid overlapping configurations. If two customizers enable and disable the same feature, the result may depend on application order. Centralize related policies in one place or specify an explicit order when genuinely needed.

The customizer API in this example belongs to the Jackson 2 ecosystem. When a project moves to another Spring Boot/Jackson major version, class names and integration mechanisms may change; do not copy imports from an older project without checking current dependencies.

## 8. Registering Module Beans Instead of Registering Repeatedly per Service

A Jackson module extends serialization/deserialization capabilities for data types. With Spring Boot, you can declare a module as a bean so the framework integrates it into the mapper configuration process according to the supported version.

Example of a `SimpleModule` containing a custom serializer:

~~~java
@Configuration
public class CustomJacksonModuleConfiguration {

    @Bean
    public Module domainModule() {
        SimpleModule module = new SimpleModule("domain-module");
        module.addSerializer(
                Money.class,
                new MoneySerializer()
        );
        module.addDeserializer(
                Money.class,
                new MoneyDeserializer()
        );
        return module;
    }
}
~~~

The `MoneySerializer` and `MoneyDeserializer` classes are application implementations. The `Module` bean is managed by Spring and can be integrated into the mapper by the builder/auto-configuration according to the Spring Boot version in use.

Do not call `registerModule()` on a mapper per request. Do not register the same module in multiple places unless you understand the ordering and duplicate registration behavior. Establish a single owner for the module and test the mapper after the `ApplicationContext` initializes.

### 8.1. A Module bean can affect multiple mappers

In some Spring Boot configurations, `Module` beans are applied to mappers built from the shared builder. If the application has multiple mappers with different policies, inspect which mappers receive which modules. A custom module meant for a public API might not be suitable for a legacy import mapper or YAML mapper.

When you need to restrict scope, create a dedicated mapper and register the module explicitly on that mapper. Use qualifiers so consumers do not accidentally receive the wrong mapper.

## 9. Distinguishing the ObjectMapper Bean from the Jackson Message Converter

In Spring MVC, JSON HTTP requests/responses usually pass through an `HttpMessageConverter`. With Jackson 2, the common converter is `MappingJackson2HttpMessageConverter`. The converter uses an `ObjectMapper` to read the request body into a DTO and write a DTO into the response body.

Simple flow:

~~~text
HTTP request JSON
       |
       v
DispatcherServlet / Spring MVC
       |
       v
MappingJackson2HttpMessageConverter
       |
       v
Converter's ObjectMapper
       |
       v
Request DTO
       |
       v
Controller / Service
~~~

On the response path, the flow reverses through the converter to serialize the object to JSON.

Important point: the mapper injected into a service and the mapper used by the HTTP converter are not automatically the same instance in every custom configuration. Spring Boot usually configures these components via builder/auto-configuration, but if the application declares custom converters or mapper beans, verify which instance the converter actually uses.

Do not test only the service with an injected mapper and conclude that the HTTP endpoint has the same JSON behavior. If the contract is served via MVC, test through `MockMvc` or an integration test to verify the actual message converter.

## 10. Avoiding Unnecessary Custom Converters

If the application already uses Spring Boot auto-configuration, do not create a custom converter just to re-register the default mapper without understanding the current setup. Declaring a new converter can alter the converter list, precedence order, or supported media types.

When a dedicated Jackson 2 converter is genuinely needed, pass an explicitly configured mapper:

~~~java
@Bean
public MappingJackson2HttpMessageConverter customJsonConverter(
        @Qualifier("publicApiMapper") ObjectMapper mapper) {
    return new MappingJackson2HttpMessageConverter(mapper);
}
~~~

This is an example for a specialized converter. Adding it to the MVC converter list must follow the appropriate configuration mechanism for your project's Spring Boot/Spring MVC version. Before doing so, check which default converters already exist and whether you need to replace one or simply customize the builder.

If you only need to change a serialization feature, module, or shared naming policy, a customizer or property usually has fewer side effects than replacing the entire converter.

## 11. When Should You Create a Separate Mapper?

A separate mapper is justified when data policies genuinely differ and need isolation. Examples include:

- Reading YAML with `YAMLFactory` instead of the JSON factory.
- Reading legacy files with distinct coercion or naming policies.
- A partner with an older contract that differs from the public API.
- Published internal data with specific subtype/type metadata requiring a restricted allowlist.
- An import/export job needing its own format or null policy.
- Needing different parser constraints or duplicate-key policies for a specific boundary.

Example of a separate JSON mapper for a legacy format:

~~~java
@Bean("legacyMapper")
public ObjectMapper legacyMapper() {
    return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .build();
}
~~~

This mapper is created once when Spring initializes the context, not every time a file is read. Separate configurations should have a clear rationale and be documented in bean names, consuming classes, and tests.

Do not create a separate mapper just to switch one writer to pretty printing; use `ObjectWriter`. Do not create a separate mapper just to ignore one field in a single read; use a reader variant or an appropriate DTO.

## 12. Injecting Multiple Mappers with @Qualifier

When there are multiple mappers, injection by type alone becomes ambiguous. Name the beans and use `@Qualifier`.

~~~java
@Configuration
public class MultiMapperConfiguration {

    @Bean("publicApiMapper")
    public ObjectMapper publicApiMapper() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .build();
    }

    @Bean("legacyMapper")
    public ObjectMapper legacyMapper() {
        return JsonMapper.builder()
                .addModule(new JavaTimeModule())
                .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .build();
    }
}
~~~

The consumer specifies which mapper it needs:

~~~java
@Service
public class PartnerImportService {
    private final ObjectMapper legacyMapper;

    public PartnerImportService(
            @Qualifier("legacyMapper") ObjectMapper legacyMapper) {
        this.legacyMapper = legacyMapper;
    }

    public PartnerRecord read(String json) throws JsonProcessingException {
        return legacyMapper.readValue(json, PartnerRecord.class);
    }
}
~~~

Another mapper can be injected into the public API service. Do not rely on default bean names or declaration order to select an instance. `@Primary` can designate a default bean for type-based injection, but `@Qualifier` usually expresses intent more clearly where multiple policies coexist.

### 12.1. Using @Primary intentionally

~~~java
@Bean
@Primary
public ObjectMapper applicationMapper() {
    return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();
}
~~~

`@Primary` helps Spring select this mapper for unqualified type injection. However, it does not automatically guarantee that every converter, client, or codec uses that mapper. Check the configuration of each integration point.

## 13. JSON and YAML Mappers Are Different Format Configurations

If an application reads both JSON and YAML, separate corresponding factories are typically required:

~~~java
@Bean("jsonMapper")
public ObjectMapper jsonMapper() {
    return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();
}

@Bean("yamlMapper")
public ObjectMapper yamlMapper() {
    return new ObjectMapper(new YAMLFactory())
            .registerModule(new JavaTimeModule());
}
~~~

The consumer selects the mapper by format:

~~~java
@Service
public class ConfigurationImportService {
    private final ObjectMapper yamlMapper;

    public ConfigurationImportService(
            @Qualifier("yamlMapper") ObjectMapper yamlMapper) {
        this.yamlMapper = yamlMapper;
    }

    public AppConfig readYaml(String yaml) throws JsonProcessingException {
        return yamlMapper.readValue(yaml, AppConfig.class);
    }
}
~~~

Both mappers can share DTOs and modules, but the YAML parser has its own scalar resolution, tag, and alias semantics. Never swap the factory of a mapper in use; create a dedicated mapper once per format.

If the YAML mapper needs to share custom serializers/deserializers with the JSON mapper, register the corresponding module on both from a centrally managed configuration. Do not assume a module attached to one mapper automatically appears on every manually created mapper.

## 14. Do Not Let a Separate Mapper Diverge on Date/Time Behavior

A common mistake is having the Spring mapper configured with `JavaTimeModule` and ISO-8601, while a self-created mapper lacks that module.

Example service using the Spring mapper:

~~~java
@Service
public class EventService {
    private final ObjectMapper mapper;

    public EventService(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public Event read(String json) throws JsonProcessingException {
        return mapper.readValue(json, Event.class);
    }
}
~~~

Another utility creates its own mapper:

~~~java
public final class EventJsonUtil {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static String write(Event event) throws JsonProcessingException {
        return MAPPER.writeValueAsString(event);
    }
}
~~~

If `Event` contains `Instant`, `LocalDate`, or `OffsetDateTime`, the two mappers can behave differently due to modules and features. One writes a numeric timestamp while the other expects an ISO string; or the mapper missing the module cannot read Java Time types at all.

The solution is to use the same Spring mapper when sharing the contract, or configure the specialized mapper with equivalent modules/features when there is a valid reason to separate them. Tests should verify both directions and the expected format.

## 15. Naming Strategies and Annotations Can Also Be Missed

The application might configure snake_case:

~~~java
builder.propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
~~~

Then the Java property `customerId` can be read/written under the JSON name `customer_id` depending on configuration and annotations.

A default self-created mapper will likely still use camelCase. Thus, the same DTO could be written as:

~~~json
{"customer_id":"cus-7"}
~~~

by the Spring mapper, and:

~~~json
{"customerId":"cus-7"}
~~~

by the manual mapper.

Similarly, mix-ins, visibility, inclusion, and custom annotation introspectors may exist only on the configured mapper. Do not assume annotations on a class are the sole determinant of output; mapper configuration participates as well.

## 16. Custom Serializers/Deserializers: Configure on the Right Mapper

If the application has a custom serializer for `Money`:

~~~java
public final class MoneySerializer extends JsonSerializer<Money> {
    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider serializers
    ) throws IOException {
        generator.writeNumber(value.amount().toPlainString());
    }
}
~~~

This serializer only takes effect on a mapper that has registered the module containing it. A mapper newly created with `new ObjectMapper()` does not automatically know about that serializer.

Register the module via Spring configuration if it is a shared policy. If only one integration needs a different representation, register it on a dedicated mapper and name it clearly. Never register a serializer by mutating a mapper after the application has started handling requests.

Custom serializers/deserializers are cached and can be used concurrently; avoid storing per-request state in instance fields.

## 17. Impact on RestTemplate, WebClient, and Other Integrations

An `ObjectMapper` injected into a service does not necessarily control every HTTP client in the application automatically.

- `RestTemplate` uses its own list of `HttpMessageConverter`s. Its Jackson converter may hold a separate mapper.
- `WebClient` uses codec configuration. Jackson encoders/decoders may be configured via `ExchangeStrategies` or the framework's codec mechanism.
- Kafka/message listeners may use their own `JsonDeserializer` or converter.
- Batch/file imports may use a mapper created directly in a job reader/writer.

If an integration needs the same JSON contract, configure that integration's converter/codec with the corresponding mapper or shared builder. Do not assume having an `ObjectMapper` bean means all third-party libraries automatically find and use it.

When upgrading Spring Boot or frameworks, check actual integration points because converter/codec auto-configuration can change across versions.

## 18. Verifying What Mapper the ApplicationContext Actually Provides

You can write tests to verify that the bean exists and has the expected policies:

~~~java
@SpringBootTest
class JacksonConfigurationTest {

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void applicationMapperIsAvailable() {
        assertNotNull(objectMapper);
    }

    @Test
    void writesDatesAsStrings() throws Exception {
        String json = objectMapper.writeValueAsString(
                new Event(Instant.parse("2026-11-12T10:30:00Z"))
        );

        JsonNode tree = objectMapper.readTree(json);
        assertTrue(tree.path("occurredAt").isTextual());
    }
}
~~~

This test needs an `Event` DTO matching the project and `JavaTimeModule` configuration. The goal is to test the mapper injected by Spring, not a new mapper created inside the test.

If the application has multiple mappers, test beans by qualifier:

~~~java
@Autowired
@Qualifier("legacyMapper")
ObjectMapper legacyMapper;
~~~

You can verify that each mapper has the right modules, naming strategy, and features for its corresponding contract.

## 19. Testing the HTTP Converter with MockMvc

Service tests do not verify which mapper the HTTP converter uses. With Spring MVC, use `MockMvc` to go through the actual HTTP processing path:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerJsonTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsExpectedJsonContract() throws Exception {
        mockMvc.perform(get("/api/orders/ORD-42"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON
                ))
                .andExpect(jsonPath("$.orderId").value("ORD-42"))
                .andExpect(jsonPath("$.status").value("PAID"));
    }
}
~~~

You can use `jsonPath` for targeted field assertions. If you need to verify the full payload, extract the response content, parse it into a `JsonNode`, and compare it against an expected tree. This ignores whitespace and object property order while still detecting missing or extra fields by equality.

If the converter was replaced or added by the application, MVC tests will help detect discrepancies between the mapper in services and the mapper at the HTTP boundary.

## 20. When Should You Provide a Converter with the Same Mapper Bean?

If the application intentionally creates a Jackson 2 converter, you can pass the mapper bean into its constructor:

~~~java
@Bean
public MappingJackson2HttpMessageConverter apiJsonConverter(
        @Qualifier("publicApiMapper") ObjectMapper mapper) {
    return new MappingJackson2HttpMessageConverter(mapper);
}
~~~

This makes the relationship between the converter and mapper explicit. However, registering the converter into the MVC list must use the proper extension point for your Spring version; do not simply declare a bean and assume it always replaces the default converter.

Before replacing a converter, check:

- Is the default converter already working?
- Do you need to support an extra media type or replace the entire JSON converter?
- Does converter ordering affect requests/responses?
- Does the mapper have the right modules, naming policy, and subtype registry?
- Do existing endpoints change behavior unexpectedly?

If you only need to customize the shared mapper, a customizer or `Module` bean is usually a less invasive option.

## 21. Avoid Replacing the Default ObjectMapper Bean Just to Change One Feature

A configuration like the following gives the application an `ObjectMapper` bean it owns completely:

~~~java
@Bean
public ObjectMapper objectMapper() {
    return new ObjectMapper();
}
~~~

Depending on auto-configuration conditions and the Spring Boot version, this bean may cause default auto-configuration to back off or alter how builders/converters are configured. If the new mapper does not re-register the necessary modules and features, the application may lose behavior previously provided by the framework.

If the goal is just to disable date/time timestamps or change inclusion, use properties or a customizer. If the goal is custom serializers, consider a `Module` bean. Only define a complete `ObjectMapper` bean when you truly want to own the entire configuration and understand the impact on MVC, clients, and other integrations.

## 22. Tests Should Not Create a Different Mapper from Production

A test like the following may test the wrong configuration:

~~~java
@Test
void writesEvent() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    String json = mapper.writeValueAsString(new Event(...));
    // Assertions...
}
~~~

If production uses a Spring-managed mapper with `JavaTimeModule`, a custom naming strategy, or mix-ins, this test does not represent runtime behavior.

For Spring integration tests, inject the mapper from the context. For plain unit tests without starting Spring, create the mapper via the same factory/configuration method used by the application, or use a shared test fixture with equivalent configuration. Avoid copying partial configuration into individual tests, as copies can drift over time.

## 23. Configuring Mappers by Trust Boundary

Not every JSON source should share the same policy. A public API, an internal message, and a user-uploaded import file may have different requirements regarding subtypes, unknown properties, coercion, duplicate keys, and parser limits.

A design might look like:

~~~text
Public HTTP API
    -> publicApiMapper
    -> strict DTO contract

Legacy partner import
    -> legacyMapper
    -> bounded compatibility policy

YAML configuration
    -> yamlMapper
    -> YAMLFactory and appropriate schema

Internal event stream
    -> eventMapper
    -> dedicated subtype allowlist
~~~

Each mapper is created once and injected explicitly. Never reuse a permissive mapper for public input just because it is convenient for internal data. Nor should you accidentally use a different mapper for the same contract.

If mappers need shared modules, extract module configuration into a shared bean or factory; then each mapper applies only its allowed set of modules.

## 24. Lifecycle and Performance Management

Default Spring beans usually have singleton scope. A fully configured `ObjectMapper` can be used concurrently by multiple threads. Reusing it leverages serializer/deserializer caches and avoids repeated initialization overhead.

Principles:

- Create mappers at startup, not inside request methods.
- Finish configuration before the first read/write.
- Never toggle features on a singleton mapper per request.
- Create `ObjectReader`/`ObjectWriter` for commonly used types and policies.
- Never share a `readerForUpdating()` holding a specific mutable object across requests.
- Custom serializers/deserializers must be concurrency-safe.
- Manually created parsers/generators must be closed properly.
- Only create a separate mapper when there is a real policy/format difference.

Mapper reuse does not mean every operation is free. Parsing still allocates DTOs, collections, and strings; serialization still traverses object graphs. For large payloads, consider streaming. For performance tuning, measure with realistic workloads rather than reasoning solely from mapper instantiation counts.

## 25. Decision Process: Spring Mapper or Separate Mapper?

When adding Jackson code to a Spring application, you can follow this sequence:

1. **Identify where data flows:** MVC controller, `RestTemplate`, `WebClient`, message broker, batch, or file import?
2. **Inspect existing mappers:** inject `ObjectMapper` and check the project's auto-configuration.
3. **Determine required policies:** modules, date/time, naming, nulls, unknown properties, subtypes, and parser constraints.
4. **Prefer Spring configuration:** properties, `Module` beans, or customizers for shared policies.
5. **Create a separate mapper if needed:** only when there is a clear format or trust boundary difference.
6. **Name the beans:** use `@Qualifier` for each specialized mapper.
7. **Wire converters/codecs:** verify HTTP clients/servers or message integrations use the right mapper.
8. **Finalize configuration before startup:** do not mutate a mapper after it has been published.
9. **Test the context:** verify actual beans, modules, and features.
10. **Test boundaries:** use `MockMvc` or integration tests for converters/codecs.
11. **Check versions:** cross-check Spring Boot and Jackson APIs for the exact major version.
12. **Measure performance when needed:** avoid repeated mapper creation and optimize only after profiling.

## 26. Comparing the Two Approaches

| Criterion | Self-Created Mapper | Spring-Managed Mapper |
|---|---|---|
| Lifecycle | Decided directly by code | Managed by `ApplicationContext` |
| Configuration | Must be registered manually | Can receive properties, customizers, and `Module` beans |
| Reuse | Depends on how the instance is held | Usually provided as a singleton bean |
| MVC Integration | Not automatically the converter's mapper | Can be integrated via auto-configuration/builder |
| Testing | Easy to instantiate but risks differing from production | Can be tested with exact configuration in context |
| Multiple Policies | Create multiple instances in code | Use multiple named beans and qualifiers |
| Suitable Use Cases | Standalone tools, specialized formats or policies | Shared application-wide serialization policy |
| Common Risks | Missing Spring modules/features, contract drift | Mutating singleton or unintentionally overriding auto-config |

## 27. Common Mistakes

### 27.1. Creating new ObjectMapper() in a service

A separate mapper misses shared configuration and repeats initialization. Inject the mapper provided by Spring.

### 27.2. Assuming every ObjectMapper in the application is the same instance

A bean, a static mapper, and a mapper inside a converter can be different instances. Identify beans and integration points explicitly.

### 27.3. Defining a new ObjectMapper bean to change a single feature

This can cause auto-configuration to back off or create configuration drift. Prefer properties, customizers, or `Module` beans.

### 27.4. Toggling features on a singleton mapper

This introduces shared mutable state visible to other threads. Use `ObjectWriter`/`ObjectReader` variants.

### 27.5. Testing only services without testing the HTTP converter

A service may use the right mapper while the converter uses a different configuration. Use `MockMvc`/integration tests for HTTP contracts.

### 27.6. Assuming the mapper bean automatically controls WebClient or Kafka

Each integration may have its own codec/converter. Configure the mapper at the proper integration point.

### 27.7. Registering modules repeatedly in multiple places

It becomes hard to tell which modules are applied and in what order. Choose one owner for the module and test the resulting mapper.

### 27.8. Using one permissive mapper for every source

Policies meant for internal data may be inappropriate for public input. Separate mappers by trust boundary.

### 27.9. Using qualifiers inconsistently

When multiple mappers exist, type injection can be ambiguous or pick the wrong bean. Name beans and use qualifiers at consumers.

### 27.10. Copying mapper configuration into tests

Tests can diverge from production over time. Inject the mapper from the Spring context or share a configuration factory.

## 28. Conclusion

A mapper created manually with `new ObjectMapper()` is an independent Jackson instance; it only has the modules, features, and policies that code registers on it directly. A mapper managed by Spring Boot is typically built from the builder and auto-configuration, combining `spring.jackson.*` properties, `Module` beans, and customizers, and is then injected into application components. Therefore, for a shared JSON contract, prefer using the Spring-provided mapper and customizing it at a central configuration point instead of instantiating new mappers in individual services.

A Spring-managed mapper still needs to be fully configured before use and must not be mutated per request. HTTP message converters, `RestTemplate`, `WebClient`, and message integrations may hold separate mappers/codecs; verify the exact integration point handling your data. When a different format or trust boundary is needed, create a separate mapper once, give it a clear bean name, and inject it with `@Qualifier`. Test both the mapper in the `ApplicationContext` and the actual HTTP path to ensure every component adheres to the expected contract.
