# Managing Jackson Modules, Annotations, and Configuration in Applications

In a Spring application, Jackson is often used in multiple places: REST requests/responses, JSON configuration, message brokers, caches, and file import/export. If each service creates its own `ObjectMapper`, different parts of the application can process the same data under conflicting rules: one place treats timestamps as strings while another writes epoch numbers; one registers `JavaTimeModule` while another does not; one ignores unknown fields while another rejects them.

Spring Boot provides a centrally configured mapper along with extension points for registering modules, customizers, serializers/deserializers, and mix-ins. For stable configuration, you need to know the scope of each mechanism and ensure the HTTP converter actually uses the configured mapper.

This lesson focuses on Spring applications using Jackson 2.x, commonly found in Spring Boot 2.x/3.x. Some API and package names in the examples belong to Jackson 2 / Spring Boot 3; when a project migrates to the Spring Boot / Jackson 3 release line, use the corresponding dependencies and integration APIs for that version rather than mixing two generations.

## 1. How Does Jackson Participate in Spring Requests/Responses?

In Spring MVC, request and response bodies normally pass through an `HttpMessageConverter`. Jackson is used by the JSON converter to translate between HTTP bodies and Java objects.

~~~text
HTTP request body (JSON)
          |
          v
MappingJackson2HttpMessageConverter
          |
          v
     ObjectMapper
          |
          v
      Java DTO
          |
       Controller
          |
          v
      Java DTO
          |
          v
     ObjectMapper
          |
          v
MappingJackson2HttpMessageConverter
          |
          v
HTTP response body (JSON)
~~~

Therefore, configuring an `ObjectMapper` correctly in tests while letting MVC use a different mapper creates inconsistent behavior.

Spring Boot auto-configures Jackson components when Jackson is on the classpath. In a Spring Boot application using Jackson 2, you can typically inject the `ObjectMapper` managed by the Spring context:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final ObjectMapper mapper;

    public OrderController(ObjectMapper mapper) {
        this.mapper = mapper;
    }
}
~~~

In an actual controller, you do not need to serialize responses manually with the mapper when Spring MVC already returns DTOs via the message converter. Injecting the mapper is useful for other JSON tasks such as reading files or building internal payloads.

## 2. Dependencies and Version Alignment

With Spring Boot, prefer the dependency management provided by Spring Boot. Do not pin an individual Jackson version without a specific compatibility reason.

Gradle example:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
~~~

In many Spring Boot setups, the web starter already pulls in Jackson Databind and core components. The Java Time module may be auto-detected on the classpath or registered by auto-configuration depending on the release line and application configuration.

Maven example:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
~~~

If a project does not use the web starter but needs Jackson, declare the corresponding module:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
~~~

Common modules:

| Artifact | Purpose |
|---|---|
| `jackson-datatype-jsr310` | Java Time: `Instant`, `LocalDate`, `OffsetDateTime` |
| `jackson-datatype-jdk8` | `Optional` and certain JDK 8 types |
| `jackson-module-parameter-names` | Read constructor parameter names from metadata |
| `jackson-module-kotlin` | Support Kotlin data classes and nullability |
| `jackson-dataformat-yaml` | Read/write YAML |
| `jackson-dataformat-cbor` | Read/write CBOR |
| `jackson-dataformat-smile` | Read/write Smile |

Keep Jackson modules on the same release line. If Spring Boot manages dependencies via a BOM, let the BOM select compatible versions. Check the dependency tree if a module gets pulled to a different version.

## 3. The Spring Boot-Managed ObjectMapper

In a Boot application, the auto-configured mapper is built from the Jackson builder and configurations in the `ApplicationContext`.

Benefits:

- Controllers and message converters can share JSON rules.
- Jackson `Module` beans can be registered centrally.
- `spring.jackson.*` properties are applied at startup.
- Customizers can adjust the builder per application configuration.
- Tests can inject the same mapper the application uses.

Do not instantiate a new mapper in every service:

~~~java
// Avoid creating a new mapper inside every method.
ObjectMapper mapper = new ObjectMapper();
~~~

Such a mapper may miss `JavaTimeModule`, Kotlin module, naming strategies, or custom serializers configured by Spring Boot.

Instead, inject the mapper—or inject the builder if you genuinely need to build a dedicated mapper for a specific purpose:

~~~java
@Service
public class JsonFileService {
    private final ObjectMapper mapper;

    public JsonFileService(ObjectMapper mapper) {
        this.mapper = mapper;
    }
}
~~~

If an application has multiple distinct contracts, you can create separate mappers per format/contract, with clear bean names and usage scopes. Never use a secondary mapper accidentally for the HTTP API.

## 4. Basic Configuration via application.yml

Spring Boot supports the `spring.jackson.*` property group. These properties offer a concise way to configure the auto-configured mapper.

Example:

~~~yaml
spring:
  jackson:
    default-property-inclusion: non_null
    time-zone: UTC
    serialization:
      indent-output: false
      write-dates-as-timestamps: false
    deserialization:
      fail-on-unknown-properties: true
    mapper:
      accept-case-insensitive-enums: true
~~~

Meaning:

- `default-property-inclusion: non_null`: omit properties with null values during serialization.
- `time-zone: UTC`: configure the timezone for types/formatters that use one.
- `write-dates-as-timestamps: false`: prefer date/time strings over numeric timestamps for types governed by this feature.
- `fail-on-unknown-properties: true`: reject JSON containing properties unrecognized by the DTO.
- `accept-case-insensitive-enums: true`: allow case-insensitive enum input per the corresponding mapper feature.

This is application-level configuration. Before enabling `FAIL_ON_UNKNOWN_PROPERTIES`, check whether the API intentionally accepts newer fields from older/newer clients. Conversely, if a payload is a command/config requiring a strict schema, rejecting unknown fields helps catch typos.

Property names and supported feature groups may change across Spring Boot / Jackson release lines. Check the configuration metadata for your exact project version rather than assuming every property in this example exists in every version.

## 5. Jackson2ObjectMapperBuilderCustomizer

When configuration requires Java code, Spring Boot provides `Jackson2ObjectMapperBuilderCustomizer` to modify the builder before `ObjectMapper` is constructed.

~~~java
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import com.fasterxml.jackson.databind.SerializationFeature;

@Configuration
public class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
            );
        };
    }
}
~~~

Customizers are appropriate when you need to:

- Enable or disable a feature.
- Configure a naming strategy.
- Register mix-ins.
- Adjust visibility.
- Configure shared serializers/deserializers or handlers.
- Apply consistent rules to mappers built from that builder.

A customizer only affects the builder used by Spring Boot. A `new ObjectMapper()` created manually elsewhere does not automatically receive these changes.

If multiple customizers exist, execution order can affect the outcome. Use `@Order`/`Ordered` when an explicit order is needed, and keep the number of customizers small to avoid hard-to-trace overrides.

## 6. Registering Jackson Modules as Spring Beans

An important extension mechanism is declaring a bean of type `com.fasterxml.jackson.databind.Module`. Spring Boot feeds module beans into the auto-configured builder.

Example registering `JavaTimeModule`:

~~~java
import com.fasterxml.jackson.databind.Module;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JacksonModuleConfiguration {

    @Bean
    Module javaTimeModule() {
        return new JavaTimeModule();
    }
}
~~~

If the application has custom serializers, you can create a `SimpleModule`:

~~~java
import com.fasterxml.jackson.databind.Module;
import com.fasterxml.jackson.databind.module.SimpleModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MoneyModuleConfiguration {

    @Bean
    Module moneyModule() {
        SimpleModule module = new SimpleModule("money-module");
        module.addSerializer(Money.class, new MoneySerializer());
        module.addDeserializer(Money.class, new MoneyDeserializer());
        return module;
    }
}
~~~

Boot can register any bean of type Jackson `Module` with the auto-configured builder. That module will then be used by the mapper produced by the builder. A manually constructed `new ObjectMapper()` does not automatically pick up this bean.

Do not register the same serializer/deserializer via multiple paths unnecessarily. If the same type is configured by annotations, modules, and mix-ins, understand precedence and test the actual mapper.

## 7. Creating Custom Serializers and Deserializers

Suppose a `Money` type needs a custom contract representation:

~~~java
public record Money(BigDecimal amount, String currency) {}
~~~

JSON contract:

~~~json
{
  "amount": "1250.50",
  "currency": "VND"
}
~~~

Serializer:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;

public class MoneySerializer extends JsonSerializer<Money> {

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider serializers) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("amount", value.amount().toPlainString());
        generator.writeStringField("currency", value.currency());
        generator.writeEndObject();
    }
}
~~~

Deserializer:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonNode;

import java.io.IOException;
import java.math.BigDecimal;

public class MoneyDeserializer extends JsonDeserializer<Money> {

    @Override
    public Money deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        JsonNode node = parser.getCodec().readTree(parser);

        String amountText = node.path("amount").asText(null);
        String currency = node.path("currency").asText(null);

        if (amountText == null || currency == null) {
            throw JsonMappingException.from(
                parser,
                "Money requires amount and currency"
            );
        }

        return new Money(new BigDecimal(amountText), currency);
    }
}
~~~

A production deserializer should validate currency, scale, negative amounts, and invalid fields per business rules. Do not use `asText()` to silently coerce every JSON token type to a string if the contract requires the field to be a JSON string.

Once the `MoneyModule` bean is registered, Spring Boot's mapper can use this serializer/deserializer when processing `Money`.

## 8. @JsonComponent for Spring Boot-Style Serializers/Deserializers

Spring Boot provides `@JsonComponent` to discover serializers/deserializers via component scanning and register them with Jackson.

Example:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;
import org.springframework.boot.jackson.JsonComponent;

import java.io.IOException;

@JsonComponent
public class MoneyJsonComponent {

    public static class Serializer extends JsonSerializer<Money> {
        @Override
        public void serialize(
                Money value,
                JsonGenerator generator,
                SerializerProvider serializers) throws IOException {

            generator.writeStartObject();
            generator.writeStringField("amount", value.amount().toPlainString());
            generator.writeStringField("currency", value.currency());
            generator.writeEndObject();
        }
    }
}
~~~

`@JsonComponent` is convenient when the serializer/deserializer belongs to a Spring Boot application and should be component-scanned. If you want a module reusable outside Spring, `SimpleModule` or a standalone Jackson module is usually more appropriate.

Do not confuse `@JsonComponent` with `@JsonSerialize` or `@JsonDeserialize`:

- `@JsonComponent` is Spring Boot's component-discovery mechanism.
- `@JsonSerialize` and `@JsonDeserialize` are Jackson annotations placed on types/properties to specify serializers/deserializers.

## 9. Jackson Annotations Controlling Model-Level Contracts

Annotations are suitable when rules belong to a specific model or property.

| Annotation | Purpose |
|---|---|
| `@JsonProperty` | Set JSON name or access direction |
| `@JsonIgnore` | Ignore a property |
| `@JsonInclude` | Specify when a property is included |
| `@JsonFormat` | Format dates/times or supported types |
| `@JsonCreator` | Select constructor/factory to instantiate an object |
| `@JsonAlias` | Accept alternative property names when reading |
| `@JsonTypeInfo` | Include discriminator/type metadata in JSON |
| `@JsonView` | Select property groups for a view |
| `@JsonIgnoreProperties` | Ignore or handle groups of properties per config |

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record UserResponse(
    @JsonProperty("user_name") String username,
    String displayName,
    String internalNote
) {}
~~~

Do not use annotations to replace authorization. For example, `@JsonView` does not verify whether a caller has permission to view data; the server must choose the view based on verified permissions.

Placing annotations on entities shared across multiple endpoints can create hard-to-control contracts. Separate DTOs are usually better when public responses and internal models serve different purposes.

## 10. Using Mix-Ins for Third-Party Classes

You cannot always edit the source class. Mix-ins let Jackson apply annotations from another class onto a target type.

Suppose a library provides:

~~~java
public class ExternalUser {
    public String getName() { /* ... */ }
    public String getSecret() { /* ... */ }
}
~~~

Mixin:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnore;

public abstract class ExternalUserMixin {
    @JsonIgnore
    abstract String getSecret();
}
~~~

Register via builder customizer:

~~~java
@Bean
Jackson2ObjectMapperBuilderCustomizer externalUserMixin() {
    return builder -> builder.mixIn(
        ExternalUser.class,
        ExternalUserMixin.class
    );
}
~~~

Mix-ins are useful when:

- The class comes from an external dependency.
- You do not want or cannot modify the original model.
- You need to alter annotation behavior for a specific mapper.
- You want to keep Jackson-specific metadata out of domain models.

Mix-ins are still mapper configuration. If another mapper does not register the mix-in, it will not apply that rule.

## 11. Property Names and Naming Strategies

If the API uses snake_case while Java uses camelCase, you can configure a naming strategy:

~~~java
@Bean
Jackson2ObjectMapperBuilderCustomizer namingCustomizer() {
    return builder -> builder.propertyNamingStrategy(
        PropertyNamingStrategies.SNAKE_CASE
    );
}
~~~

Java:

~~~java
public record UserProfile(String firstName, String lastName) {}
~~~

JSON:

~~~json
{
  "first_name": "An",
  "last_name": "Nguyen"
}
~~~

A naming strategy is a mapper-wide rule. If only one property has a special wire name, use `@JsonProperty` explicitly instead of renaming every property.

When migrating an old API, you can use `@JsonAlias` to accept old names during deserialization throughout the migration window:

~~~java
public class UserRequest {
    @JsonAlias("firstName")
    private String first_name;
}
~~~

Distinguish the canonical name used when serializing from aliases used only when reading input. Do not retain aliases indefinitely once old consumers are gone.

## 12. Date/Time Modules and Time Configuration

For Java Time, add the corresponding module and configure the format explicitly:

~~~java
@Bean
Module javaTimeModule() {
    return new JavaTimeModule();
}

@Bean
Jackson2ObjectMapperBuilderCustomizer timeCustomizer() {
    return builder -> builder.featuresToDisable(
        SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
    );
}
~~~

With this configuration, Java Time types supported by the module are typically serialized as their corresponding ISO strings rather than numeric timestamps.

Example DTO:

~~~java
public record EventResponse(
    String name,
    Instant occurredAt
) {}
~~~

JSON:

~~~json
{
  "name": "created",
  "occurredAt": "2026-11-12T10:30:00Z"
}
~~~

Do not rely solely on `spring.jackson.time-zone` to turn `LocalDateTime` into an instant. `LocalDateTime` contains neither a timezone nor an offset. Pick the right Java Time type for the data's meaning and document the format in the API schema.

## 13. Unknown Properties and Forward Compatibility

`FAIL_ON_UNKNOWN_PROPERTIES` controls how Databind reacts when JSON contains fields unrecognized by the DTO.

Strict mode:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

Or via customizer:

~~~java
builder.featuresToEnable(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
);
~~~

Unknown fields can be ignored on a specific DTO:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public class PartnerPayload {
    private String id;
}
~~~

The choice depends on the contract:

- Strict mode fits commands/configs that need to catch misspelled field names.
- Ignoring unknown fields can be useful when receiving payloads from providers that frequently add fields.
- Internal DTOs should have clear policies; do not enable global ignoring just to silence an error in one integration.

If a client misspells an important field name and the server silently ignores it, the request may succeed without updating the intended data. Test both typos and valid new fields.

## 14. Multiple ObjectMappers in One Application

An application may need different mappers for:

- Public HTTP API.
- Partner payloads.
- YAML config.
- Event messages.
- Cache snapshots.
- Canonical JSON or digital signature formats.

Never mutate a shared mapper per request. Configure mappers before use and create separate beans when contracts genuinely differ.

Example separate bean:

~~~java
@Configuration
public class PartnerJsonConfiguration {

    @Bean("partnerObjectMapper")
    ObjectMapper partnerObjectMapper(
            Jackson2ObjectMapperBuilder builder) {

        return builder
            .featuresToEnable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
            )
            .build();
    }
}
~~~

Inject with qualifier:

~~~java
@Service
public class PartnerClient {
    private final ObjectMapper partnerMapper;

    public PartnerClient(
            @Qualifier("partnerObjectMapper") ObjectMapper partnerMapper) {
        this.partnerMapper = partnerMapper;
    }
}
~~~

Use the Spring-configured builder to retain necessary modules and defaults. However, this separate bean may still need integration-specific customizers or features. Do not assume all customizers will re-apply when calling `builder.build()` from an injected builder; the builder is configured at startup and module beans may already be attached.

If a completely separate mapper is needed, explicitly declare its dependencies, modules, and features instead of scattering `new ObjectMapper()` calls.

`ObjectMapper` can be shared across threads once configuration is complete. Never modify features, modules, or mix-ins on a mapper serving concurrent requests. Use `ObjectReader`/`ObjectWriter` for per-read/write operation variations:

~~~java
ObjectReader strictReader = mapper
    .readerFor(PartnerPayload.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter prettyWriter = mapper
    .writer()
    .with(SerializationFeature.INDENT_OUTPUT);
~~~

Readers and writers are a good choice for per-operation configuration without mutating the underlying mapper.

## 15. MVC Message Converters Must Use the Right Mapper

Spring MVC uses `HttpMessageConverter` to read and write bodies. Replacing converters manually can accidentally drop default converters or create a converter holding a different mapper.

When you only need to customize existing converters, you can extend the list with `extendMessageConverters`:

~~~java
@Configuration
public class WebJsonConfiguration implements WebMvcConfigurer {

    private final ObjectMapper mapper;

    public WebJsonConfiguration(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public void extendMessageConverters(
            List<HttpMessageConverter<?>> converters) {

        converters.stream()
            .filter(MappingJackson2HttpMessageConverter.class::isInstance)
            .map(MappingJackson2HttpMessageConverter.class::cast)
            .forEach(converter -> converter.setObjectMapper(mapper));
    }
}
~~~

This snippet illustrates attaching the mapper to existing Jackson converters. In a Boot application that already auto-configures the right mapper, repeating this step is usually unnecessary.

Be careful with `configureMessageConverters`: depending on implementation, adding converters there can replace or affect the default list. Only override it when you fully understand ordering and content negotiation.

Test with `MockMvc` or HTTP integration tests to prove requests/responses actually use the expected naming strategy, modules, and annotations.

## 16. Spring WebFlux and Codecs

Spring WebFlux does not use MVC `HttpMessageConverter`s in the same way; it uses codecs for reading and writing bodies. Jackson is integrated via the corresponding Jackson JSON encoder/decoder.

If a WebFlux application needs custom codec configuration, use `CodecConfigurer`/`ServerCodecConfigurer` or customizers provided by Spring Boot in your project's release line. Ensure both encoder and decoder receive the properly configured mapper.

Do not take MVC converter configuration and apply it verbatim to WebFlux. The two stacks have different extension points. Test with `WebTestClient` to verify actual wire JSON.

## 17. Configuring Serializers/Deserializers with Annotations or Modules?

| Requirement | Appropriate Mechanism |
|---|---|
| One property with a custom format | `@JsonFormat`, `@JsonSerialize`, `@JsonDeserialize` |
| Rules belonging to a model | Jackson annotations |
| Third-party class needing annotations | Mix-in |
| Business type shared across many DTOs | Jackson `Module` |
| Serializer belonging to Spring Boot app | `@JsonComponent` |
| Application-wide defaults | `spring.jackson.*` |
| Java configuration on the builder | `Jackson2ObjectMapperBuilderCustomizer` |
| Custom configuration for a single read/write | `ObjectReader` / `ObjectWriter` |
| Different HTTP contracts | Separate mapper/codec/converter with qualifier |

Choose the extension point by scope. If a `Money` type must always have a single representation everywhere, a shared module fits. If only one legacy API uses a different format, use separate DTOs/annotations/mappers so other APIs are unaffected.

## 18. Testing Jackson Configuration in Spring

Do not test only `new ObjectMapper()` in unit tests. Test the Spring-created mapper and, when needed, the HTTP layer as well.

### 18.1. @JsonTest for serialization slices

Spring Boot provides `@JsonTest` to configure a test slice for JSON serialization:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.json.JsonTest;

@JsonTest
class UserJsonTest {

    @Autowired
    ObjectMapper mapper;

    @Test
    void usesConfiguredNamingStrategy() throws Exception {
        UserProfile user = new UserProfile("An", "Nguyen");

        String json = mapper.writeValueAsString(user);

        assertThat(json).contains("\"first_name\":\"An\"");
        assertThat(json).contains("\"last_name\":\"Nguyen\"");
    }
}
~~~

`@JsonTest` is useful for testing modules, annotations, and serialization behavior in a slice. If application customizers/beans are not loaded in the test slice due to packaging/imports, import the required configuration into the test or use a full context test.

### 18.2. @SpringBootTest to verify the full context

Use `@SpringBootTest` when you need to confirm:

- Customizers are registered.
- `Module` beans are present.
- The mapper is auto-configured properly.
- Qualifiers select the right mapper.
- Profile/property settings are applied.

~~~java
@SpringBootTest
class JacksonContextTest {

    @Autowired
    ObjectMapper mapper;

    @Test
    void mapperCanSerializeJavaTime() throws Exception {
        String json = mapper.writeValueAsString(
            Instant.parse("2026-11-12T10:30:00Z")
        );

        assertThat(json).contains("2026-11-12T10:30:00Z");
    }
}
~~~

### 18.3. MockMvc to verify the HTTP contract

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class UserApiJsonTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void responseUsesConfiguredJsonContract() throws Exception {
        mockMvc.perform(get("/users/1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.first_name").value("An"));
    }
}
~~~

This test verifies the HTTP path, including the converter and mapper actually used by MVC. It is useful when JSON configuration looks right in unit tests yet the API response differs.

For WebFlux, use `WebTestClient` and verify response bodies similarly.

## 19. Profile Configuration and Multiple Environments

Spring Boot can apply Jackson properties per profile:

~~~yaml
spring:
  jackson:
    serialization:
      indent-output: false
---
spring:
  config:
    activate:
      on-profile: local
  jackson:
    serialization:
      indent-output: true
~~~

You can enable pretty printing locally for debugging and disable it in production to reduce response size. However, do not let profiles alter contract semantics such as timezone, null inclusion, or naming strategy if clients expect the same schema across environments.

If profiles alter behavior, test each profile or verify effective startup configuration. Do not let test configuration diverge from production so far that tests no longer reflect the actual wire format.

## 20. Configuration Order and Avoiding Confusing Overrides

A mapper can receive configuration from many sources:

1. Jackson defaults.
2. Spring Boot `spring.jackson.*`.
3. `Module` beans.
4. `Jackson2ObjectMapperBuilderCustomizer`.
5. Annotations on models.
6. Mix-ins.
7. `ObjectReader`/`ObjectWriter` settings.
8. Specific converters/codecs.

These layers have different scopes and precedences. Do not assume they always merge in a simple order.

For instance, a global naming strategy can be overridden by `@JsonProperty` on a property. A custom serializer can change the representation for an entire type, while a serializer attached directly to a property affects only that location. A separate mapper might not receive modules attached to the default mapper.

To keep configuration traceable:

- Maintain one central place for application-wide defaults.
- Register modules by business type.
- Use annotations for model-specific exceptions.
- Use separate mappers only when wire contracts genuinely differ.
- Never mutate a mapper after it has been used.
- Test output through the actual production mapper/converter.

## 21. Common Mistakes

**Creating `new ObjectMapper()` in a service.** The mapper may lack modules and defaults configured by Spring Boot.

**Declaring a `Module` bean while a manual mapper ignores it.** `Module` beans are integrated into the Spring-managed builder; self-created mappers must register modules themselves.

**Creating a customizer and expecting it to affect every mapper.** Customizers only configure the builder in the corresponding Spring integration.

**Registering the same module in multiple places.** Serializers/deserializers may be registered repeatedly or yield unpredictable precedence; choose one clear registration path.

**Replacing a converter and dropping Boot's configuration.** The HTTP layer may end up using a different mapper than the one injected into services.

**Using `@JsonView` as authorization.** Views only select properties; the server must still verify caller permissions.

**Enabling ignore-unknown-properties globally without checking the contract.** Typos in commands/configs can be ignored silently and cause incorrect behavior.

**Mutating `ObjectMapper` after requests are running.** The mapper is shared; changing configuration at runtime can cause races and inconsistent behavior.

**Testing only a mapper instantiated inside the test.** Test the actual context bean or HTTP converter when Spring configuration is the target.

**Mixing Jackson 2 and Jackson 3 APIs.** Keep dependencies and integration packages aligned with the Spring Boot release line in use.

## 22. Key Takeaways

- Spring MVC uses Jackson via `MappingJackson2HttpMessageConverter`; WebFlux uses its corresponding codecs.
- Prefer Spring Boot's auto-configured `ObjectMapper` and inject it via constructor.
- Use `spring.jackson.*` for simple defaults and `Jackson2ObjectMapperBuilderCustomizer` for Java-based configuration.
- Register `com.fasterxml.jackson.databind.Module` beans to extend the mapper created by Spring's builder.
- `@JsonComponent` is Spring Boot's mechanism for discovering serializers/deserializers; `@JsonSerialize` and `@JsonDeserialize` are Jackson annotations.
- Use annotations for your own models, mix-ins for third-party classes, and `SimpleModule` for shared business types.
- Keep Jackson modules on the same release line and let Spring Boot dependency management control versions whenever possible.
- Never scatter new mapper instantiations or mutate a mapper after serving requests begins.
- Use `ObjectReader`/`ObjectWriter` for per-operation variations; use separate qualified mappers when contracts genuinely differ.
- Test with `@JsonTest`, `@SpringBootTest`, and `MockMvc`/`WebTestClient` matching the layer of behavior being verified.
- Annotations, views, and converters do not replace application-level validation or authorization.
- For Spring Boot / Jackson 3, verify that release line's integration APIs; do not mix Jackson 2 examples into a Jackson 3 runtime.
