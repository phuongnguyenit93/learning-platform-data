# Jackson modules

A Jackson module is an extension package for `ObjectMapper` or `JsonMapper`. A module can register serializers, deserializers, key serializers, mix-ins, subtypes, and other customization components so Jackson converts Java objects into JSON and back according to the application's rules.

Spring HATEOAS uses Jackson modules to turn representation models into hypermedia formats. For example, an `EntityModel<OrderDto>` should not be serialized as a plain Java object with `content` and `links` fields when the client requests HAL. The HAL module instructs Jackson to generate `_links`, `_embedded`, relations, and metadata matching the HAL structure.

## Where does the Jackson module fit in the serialization process?

When a controller returns a representation model, Spring MVC selects a message converter matching the response media type. The converter uses the configured mapper to serialize the object. The Jackson module provides conversion rules for the Java types the module manages.

```mermaid
flowchart TD
    A[Controller returns EntityModel or CollectionModel] --> B[HTTP message converter]
    B --> C[Jackson ObjectMapper]
    C --> D[Jackson modules]
    D --> E[Serializers and mix-ins for Link, RepresentationModel]
    E --> F[JSON in selected media type]
    F --> G[HTTP response]
```

A module is not a message converter and does not choose the HTTP media type itself. It adds rules to the mapper. The message converter/codec combines the mapper with the media type to read or write the body.

## What is a Jackson module?

In Jackson 2, `com.fasterxml.jackson.databind.Module` is the abstraction for registering rules on `ObjectMapper`; `SimpleModule` is a convenient class commonly used when adding serializers or deserializers. For example, a module can specify that the `OrderStatus` enum is emitted as a short API code instead of the internal enum name.

```java
import java.io.IOException;

import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.module.SimpleModule;

public class OrderJacksonModule extends SimpleModule {

    public OrderJacksonModule() {
        super("order-api-module");

        addSerializer(OrderStatus.class, new JsonSerializer<OrderStatus>() {
            @Override
            public void serialize(
                    OrderStatus value,
                    JsonGenerator generator,
                    SerializerProvider serializers) throws IOException {
                generator.writeString(value.getApiCode());
            }
        });
    }
}
```

`OrderStatus` and `getApiCode()` are domain types defined by the application. The module above only controls how the enum is serialized. It does not need to know which controller returns the enum and does not alter Spring HATEOAS hypermedia rules.

Commonly used capabilities in a module:

- Serializers convert a Java type into a custom JSON structure.
- Deserializers read JSON and construct the corresponding Java type.
- Key serializers/deserializers handle `Map` keys.
- Mix-ins add Jackson annotations to types that cannot be modified directly.
- Modifiers or subtype registrations adjust type processing.

Do not write a custom serializer if Jackson's default rules already satisfy the contract. Custom serializers increase maintenance burden and require testing on the read side as well if the API also accepts that data type.

## Why does Spring HATEOAS need dedicated modules?

Types like `Link`, `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel` carry hypermedia structure. How they are serialized depends on the media type being used.

With HAL, clients expect links inside `_links`, embedded resources inside `_embedded`, and relation names following HAL conventions. An ordinary JSON serializer cannot infer those rules from Java field names alone.

Spring HATEOAS provides Jackson modules for the supported hypermedia formats. In the Spring HATEOAS 2.x line using Jackson 2, common modules include:

| Module | Role |
| --- | --- |
| `Jackson2HalModule` | Serializes and deserializes `Link` and representation models as HAL. |
| `Jackson2HalFormsModule` | Handles elements of HAL-FORMS documents, including templates and property metadata. |
| `Jackson2CollectionJsonModule` | Supports Collection+JSON representations. |
| `Jackson2UberModule` | Supports the UBER format. |

For HAL, the module registers the necessary serializers/deserializers and mix-ins so representation models are converted into hypermedia JSON. The HAL module also has `HalHandlerInstantiator` to create specialized handlers such as serializers and deserializers that depend on relation providers, CURIE providers, message resolvers, and HAL configuration.

## Distinguishing the HAL module from application modules

An application can use both Spring HATEOAS modules and application-authored modules at the same time:

| Module | Scope | Example |
| --- | --- | --- |
| Spring HATEOAS hypermedia module | Link structure, embedded resources, and representation models per media type. | `Jackson2HalModule` |
| Application module | Serialization of custom domain types or DTOs. | `OrderJacksonModule` |

Application modules should focus on data types owned by the application. Avoid registering new serializers for `Link`, `EntityModel`, or `RepresentationModel` if the goal is only to change how a DTO field is displayed. Overriding hypermedia serializers can lose `_links`, `_embedded`, CURIEs, or rules provided by Spring HATEOAS.

## Configuring Spring HATEOAS in a Spring Boot application

For a Spring Boot MVC application, the HATEOAS starter is usually the simplest way to get appropriate hypermedia configuration and mapper setup:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

Spring Boot auto-configures Spring HATEOAS components and the mapper to serialize responses in hypermedia format. When using auto-configuration, you usually do not need to create a new `ObjectMapper` just to register the HAL module.

In an application where hypermedia configuration needs to be enabled explicitly, `@EnableHypermediaSupport` can be used:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

This annotation registers the Jackson modules needed to render `EntityModel` and `CollectionModel` in the chosen hypermedia format, and can also register client-side support components such as `LinkDiscoverer` if the corresponding dependencies are present.

Spring Boot already provides auto-configuration for most applications; only enable `@EnableHypermediaSupport` when explicit control over hypermedia configuration is needed. Avoid creating two independent configuration sets where it becomes unclear which mapper the converter is using. In newer Spring Boot versions, enabling the annotation manually can also change how Boot applies mapper customizations, so consult the documentation for the specific version in use.

With WebFlux, do not combine `spring-boot-starter-hateoas` intended for MVC with WebFlux. Use the `spring-hateoas` dependency directly with `spring-boot-starter-webflux`, then verify that the reactive stack's hypermedia codec is configured.

## Registering custom modules via Spring Boot

In Spring Boot 3.x using Jackson 2, beans of type `com.fasterxml.jackson.databind.Module` are registered with the auto-configured mapper. An application module can be declared as a bean:

```java
import com.fasterxml.jackson.databind.Module;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JacksonConfiguration {

    @Bean
    Module orderJacksonModule() {
        return new OrderJacksonModule();
    }
}
```

Spring Boot applies module beans to the mapper built from auto-configuration. Therefore, `OrderJacksonModule` can customize `OrderStatus` while Spring HATEOAS continues using the HAL module to serialize links and representation models.

If not using Spring Boot, register the module on the exact `ObjectMapper` used by the message converter:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new OrderJacksonModule());
```

This snippet only illustrates how to register a regular Jackson module. For a standalone mapper used to serialize HAL, you need to configure all HAL components required by the Spring HATEOAS version, including the appropriate module and handler instantiator. Calling `registerModule(new OrderJacksonModule())` alone does not turn a mapper into a HAL mapper.

## Do not replace the default mapper arbitrarily

Creating `new ObjectMapper()` in a bean and using that mapper to serialize responses can bypass modules, naming strategies, date/time support, mix-ins, and customizations registered by Spring Boot or Spring HATEOAS.

If a separate mapper is needed for an isolated task, limit its scope of use. If you want to replace the default HTTP mapper, you must configure all required modules and related converters/codecs, then test the response over HTTP. Do not only test a secondary mapper in a unit test while the actual application uses a different mapper.

## Customizing media types with HypermediaMappingInformation

If the application needs to create a custom hypermedia media type, Spring HATEOAS provides the `HypermediaMappingInformation` SPI. A configuration implementing this interface advertises supported media types and provides a Jackson module to convert representation models into the corresponding structure.

Skeleton configuration example in Spring HATEOAS 2.x with Jackson 2:

```java
import java.util.List;

import com.fasterxml.jackson.databind.Module;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.config.HypermediaMappingInformation;
import org.springframework.http.MediaType;

@Configuration
class AcmeMediaTypeConfiguration implements HypermediaMappingInformation {

    @Override
    public List<MediaType> getMediaTypes() {
        return List.of(MediaType.parseMediaType("application/vnd.acme+json"));
    }

    @Override
    public Module getJacksonModule() {
        return new AcmeJacksonModule();
    }

    @Bean
    LinkDiscoverer acmeLinkDiscoverer() {
        return new AcmeLinkDiscoverer();
    }
}
```

`AcmeJacksonModule` and `AcmeLinkDiscoverer` are components implemented by the application or media type library. The module usually needs serializers/deserializers for representation model types such as `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel`. `LinkDiscoverer` allows clients to locate links by relation in the new media type's representation.

If you only need to return HAL, there is no need to write this SPI; use the built-in HAL module. The SPI is appropriate when truly defining a different media type with its own serialization rules, link structure, and client link discovery mechanism.

`getJacksonModule()` is a concise choice when only module registration is needed. If deeper configuration on the mapper is required, such as installing a `HandlerInstantiator`, `configureObjectMapper(...)` can be overridden. Only use the advanced approach when the module truly needs those components.

## Controlling module order and conflicts

A mapper can receive multiple modules. When multiple modules register serializers, deserializers, or mix-ins for the same type, the outcome can depend on registration order and how Jackson applies configurations.

Some guidelines:

- Give modules meaningful names to make logging and debugging easier.
- Do not register the same module repeatedly in multiple places unless intentional.
- Do not let application modules override serializers of hypermedia types.
- Check ordering when multiple modules process the same type.
- After changing modules, test both the actual mapper and the HTTP response.

Jackson may skip some duplicate registrations based on registration ID, but you should not rely on that behavior to resolve overlapping module configurations. Determine clearly which module is responsible for each data type.

## Testing serialization directly

A unit test can use the Spring-configured mapper to verify that `EntityModel` becomes HAL JSON. Example in a Spring Boot 3.x and Spring HATEOAS 2.x application:

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

@SpringBootTest
class HalJacksonModuleTest {

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void serializesEntityModelAsHal() throws Exception {
        EntityModel<OrderDto> model = EntityModel.of(
                new OrderDto("o-42", "PAID"),
                Link.of("/api/orders/o-42", "self"));

        String json = objectMapper.writeValueAsString(model);
        JsonNode document = objectMapper.readTree(json);

        assertThat(document.path("_links").path("self")
                .path("href").asText())
                .isEqualTo("/api/orders/o-42");
        assertThat(document.path("status").asText()).isEqualTo("PAID");
    }
}
```

`OrderDto` is an application DTO. This test confirms that the mapper injected from the Spring context can serialize the model as HAL. If a test uses a manually created mapper via `new ObjectMapper()`, it may not reflect the mapper configuration used by the HTTP converter.

## Testing via HTTP converter

Mapper unit tests help isolate serializer errors. However, an integration test via MockMvc also verifies controller mapping, content negotiation, and the message converter:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHalResponseTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void endpointUsesConfiguredHalSerialization() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

The fixture needs order `o-42`. If the mapper serializes correctly in a unit test but the HTTP response lacks `_links`, check the selected converter, `produces`, `Accept`, and the actual mapper used by the converter.

## Jackson 2 and Jackson 3: checking module names by version

Class and package names changed when the ecosystem moved from Jackson 2 to Jackson 3. Do not copy imports from documentation of another major version without checking the project's dependencies.

| Ecosystem | HAL Module | HAL-FORMS Module | Jackson Package |
| --- | --- | --- | --- |
| Spring HATEOAS 2.x with Jackson 2 | `Jackson2HalModule` | `Jackson2HalFormsModule` | `com.fasterxml.jackson.databind` |
| Spring HATEOAS 3.x with Jackson 3 | `HalJacksonModule` | `HalFormsJacksonModule` | `tools.jackson.databind` |

Spring Boot 3.x primarily uses Jackson 2 and `ObjectMapper`; Spring Boot 4.x favors Jackson 3 and `JsonMapper`. When upgrading, inspect Spring Boot, Spring HATEOAS, Jackson, and custom modules together. A module compiled against Jackson 2 cannot be registered directly on a Jackson 3 mapper because they are two different APIs/packages.

Spring Boot 4.x provides `JsonMapperBuilderCustomizer` and `JacksonModule` for Jackson 3; serializer components can be registered with `@JacksonComponent`. Do not mix `com.fasterxml.jackson.*` with `tools.jackson.*` in the same module just to make code compatible across multiple versions.

## Common mistakes

| Issue | Consequence | Resolution |
| --- | --- | --- |
| Creating `ObjectMapper` manually without the HAL module | `EntityModel` is not serialized in HAL structure. | Use the Spring-configured mapper or register the full hypermedia configuration. |
| Assuming the Jackson module selects the HTTP media type | Body and `Content-Type` may mismatch. | Configure converters and `produces` specifically for the media type. |
| Registering an application serializer for `EntityModel` | May lose `_links` or `_embedded`. | Only customize domain/DTO types owned by the application. |
| Overriding the default mapper while forgetting other modules | Loses date/time support, HAL, or general configuration. | Customize the existing mapper or register builder customizers/module beans. |
| Registering the same module in multiple places | Configuration is hard to track and may conflict. | Choose one place to manage the module and test the final mapper. |
| Using Jackson 2 imports in a Jackson 3 project | Does not compile or modules are incompatible. | Check the major version and use version-appropriate class/package names. |
| Only testing a secondary mapper | Tests pass while HTTP responses are wrong. | Add MockMvc/WebTestClient tests with the actual converter. |

## Design principles

- Treat a Jackson module as a mapper extension mechanism, not a message converter or media type.
- Use built-in HAL/HAL-FORMS modules to serialize representation models into their respective formats.
- Let Spring Boot or `@EnableHypermediaSupport` manage hypermedia modules whenever possible.
- Register custom modules for application data types; avoid overriding hypermedia serializers.
- Use `HypermediaMappingInformation` when implementing a new hypermedia media type.
- Do not replace the default mapper unless all necessary modules and configurations are reproduced.
- Distinguish Jackson 2 and Jackson 3 APIs when choosing imports and module names.
- Test both direct JSON serialization and responses through the HTTP converter.

A Jackson module is an extension layer that helps Jackson understand how to convert specialized data types. In Spring HATEOAS, hypermedia modules transform representation models into HAL or HAL-FORMS structures that clients can navigate. When modules are properly registered on the mapper the application actually uses, data, links, and media types are serialized consistently with the API contract.

## References

- [Spring HATEOAS Reference — Registering a custom media type](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.custom)
- [Spring HATEOAS 2.5 API — Jackson2HalModule](https://docs.spring.io/spring-hateoas/docs/2.5.x/api/org/springframework/hateoas/mediatype/hal/Jackson2HalModule.html)
- [Spring HATEOAS 2.5 API — HypermediaMappingInformation](https://docs.spring.io/spring-hateoas/docs/2.5.x/api/org/springframework/hateoas/config/HypermediaMappingInformation.html)
- [Spring Boot — Spring HATEOAS auto-configuration](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
- [Spring Boot — JSON and Jackson modules](https://docs.spring.io/spring-boot/reference/features/json.html)
