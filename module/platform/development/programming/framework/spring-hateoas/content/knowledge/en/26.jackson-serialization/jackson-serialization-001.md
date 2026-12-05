# Serializing resource models

In Spring HATEOAS, `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel` are Java objects used to build representations with hypermedia. When a controller returns a model, Spring does not simply convert every Java property into JSON in a default shape. The serialization result also depends on the media type requested by the client and the corresponding Jackson module registered in the application.

With HAL JSON, Links are represented in the `_links` property, collection contents can appear under `_embedded`, and pagination metadata is converted into the corresponding HAL structure. Spring HATEOAS provides serializers, deserializers, and built-in configuration to perform this conversion. As a result, controllers can return representation models without manually building JSON or writing custom serializers for `Link`.

This lesson explains the resource model serialization flow, the role of the Jackson module and HTTP message converter, how to configure HAL, how Jackson handles model data fields, how to test responses, and how to handle cases requiring a custom `ObjectMapper` or a custom media type.

## 1. Resource models are Java objects, representations are data sent to clients

A resource model is a Java structure containing data and hypermedia links. For example:

~~~java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;

public class EmployeeModel extends RepresentationModel<EmployeeModel> {

    private UUID id;
    private String name;
    private String department;

    public EmployeeModel(UUID id, String name, String department) {
        this.id = id;
        this.name = name;
        this.department = department;
    }

    public UUID getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getDepartment() {
        return department;
    }
}
~~~

A model has two groups of information:

- Business data that the client needs to read, such as id, name, and department.
- Links managed by Spring HATEOAS via `RepresentationModel`, such as self, manager, or projects.

When the application uses HAL JSON, the client may receive the response:

~~~json
{
  "id": "EMP-42",
  "name": "An Nguyen",
  "department": "Engineering",
  "_links": {
    "self": {
      "href": "/employees/EMP-42"
    },
    "projects": {
      "href": "/employees/EMP-42/projects"
    }
  }
}
~~~

This is the HAL representation of the Java model. Data field names still follow the Jackson configuration, while links are transformed into the HAL structure handled by the hypermedia module.

A resource model should not be confused with a database entity. The model is the representation contract published by the API. It can contain DTOs, aggregated data, and links, whereas a persistence entity has its own structure and relationships.

## 2. Serialization flow in Spring MVC

When a controller returns a representation model, Spring MVC selects an `HttpMessageConverter` matching the data type and response media type. The converter uses Jackson to serialize the object into JSON bytes. With Spring WebFlux, the corresponding role belongs to the encoder and `HttpMessageWriter` in the reactive codec system.

General processing flow:

~~~text
Controller
    |
    v
RepresentationModel / EntityModel / CollectionModel
    |
    v
Spring MVC return-value handling
    |
    v
Matching HttpMessageConverter
    |
    v
Jackson mapper + hypermedia module
    |
    v
HAL JSON or selected media type
    |
    v
HTTP response
~~~

There are three key factors:

1. **Model type:** Spring HATEOAS recognizes `RepresentationModel` and its subtypes such as `EntityModel`, `CollectionModel`, and `PagedModel`.
2. **Media type:** the client's `Accept` header and the endpoint's `produces` configuration participate in determining the response format.
3. **Jackson configuration:** the hypermedia module provides serializers and mixins to convert models and `Link` into the media type's structure.

If a client sends `Accept: application/hal+json`, an application with appropriate HAL configuration can return `Content-Type: application/hal+json`. If a client requests standard `application/json`, the response may use default JSON serialization depending on configuration and registered converters.

## 3. Spring HATEOAS Jackson module

A Jackson module is where serializers, deserializers, mixins, and conversion rules for specific data types are registered. Spring HATEOAS provides modules dedicated to hypermedia media types.

For HAL, the module handles responsibilities such as:

- Serializing `Link` into an object with `href` and related metadata.
- Converting `RepresentationModel` links into the `_links` property.
- Serializing `EntityModel` content along with its links.
- Converting `CollectionModel` content into a collection representation and appropriate relation under `_embedded`.
- Handling cases with multiple links sharing a relation, URI templates, and CURIEs.
- Supporting deserialization of hypermedia representations when a client reads a response.

In the current Spring HATEOAS API, the HAL module class is `HalJacksonModule` in package `org.springframework.hateoas.mediatype.hal`. Older versions may use the name `Jackson2HalModule`. Jackson packages also changed across Jackson generations: the Jackson 2 line uses `com.fasterxml.jackson`, while the Jackson 3 line uses `tools.jackson`. Check the project's Spring HATEOAS and Jackson versions before copying imports or registering modules manually.

In a typical application, there is no need to instantiate the HAL module manually. Spring HATEOAS hypermedia configuration registers the required components for the enabled media type.

## 4. Enabling hypermedia support to serialize models

HAL can be enabled using `EnableHypermediaSupport`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;

@Configuration
@EnableHypermediaSupport(
    type = EnableHypermediaSupport.HypermediaType.HAL
)
public class HypermediaConfiguration {
}
~~~

This configuration instructs Spring HATEOAS to activate the infrastructure for HAL, including the Jackson modules needed to serialize `EntityModel` and `CollectionModel` according to the hypermedia structure.

When using Spring Boot and the Spring HATEOAS starter, auto-configuration may already set up hypermedia support. Check the application's actual configuration before adding `EnableHypermediaSupport` manually. Avoid registering duplicate converters or modules, as this can make content negotiation and serializer behavior unpredictable.

The web stack can be scoped if the application combines multiple stacks but only wants to activate hypermedia for a specific one. For example, an MVC application may use `WebClient` for outbound requests without wanting to apply hypermedia configuration to all client components.

## 5. Content negotiation determines how models are serialized

The same Java type can be represented in multiple media types. The client indicates its desired format via `Accept`.

Example HAL request:

~~~http
GET /employees/EMP-42 HTTP/1.1
Accept: application/hal+json
~~~

The controller can explicitly declare the media type:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

public record EmployeeRepresentation(
    UUID id,
    String name,
    String department
) {}

@GetMapping(
    value = "/employees/{id}",
    produces = MediaTypes.HAL_JSON_VALUE
)
public EntityModel<EmployeeRepresentation> one(@PathVariable UUID id) {
    Employee employee = service.findById(id);

    return EntityModel.of(
        new EmployeeRepresentation(
            employee.getId(), employee.getName(), employee.getDepartment()
        ),
        linkTo(methodOn(EmployeeController.class).one(id))
            .withSelfRel()
    );
}
~~~

If the controller returns `EntityModel` and the HAL converter is configured, Spring can serialize the response as HAL. The corresponding response header:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

If the client does not send an appropriate `Accept` header or the endpoint does not advertise that media type, Spring may choose another converter or return a content negotiation error. Therefore, tests need to verify both the body and `Content-Type`, not just status 200.

## 6. How is EntityModel serialized?

`EntityModel<T>` wraps content and a set of links. For example:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Employee employee = service.findById(id);

EmployeeRepresentation body = new EmployeeRepresentation(
    employee.getId(),
    employee.getName(),
    employee.getDepartment()
);

EntityModel<EmployeeRepresentation> model = EntityModel.of(
    body,
    linkTo(methodOn(EmployeeController.class).one(id)).withSelfRel(),
    linkTo(methodOn(EmployeeProjectController.class).all(id))
        .withRel("projects")
);
~~~

With HAL JSON, the content is represented as resource properties and links are placed in `_links`:

~~~json
{
  "id": "EMP-42",
  "name": "An Nguyen",
  "department": "Engineering",
  "_links": {
    "self": {
      "href": "/employees/EMP-42"
    },
    "projects": {
      "href": "/employees/EMP-42/projects"
    }
  }
}
~~~

`EntityModel` does not create a JSON field named `content` wrapping the entire DTO in HAL. The HAL serializer renders the content as a resource and places links inside `_links` according to the media type convention.

If you serialize only the `EmployeeRepresentation` DTO without wrapping it in `EntityModel` or a model extending `RepresentationModel`, the response will not automatically have hypermedia links. Creating links and choosing the model are the application's responsibility.

## 7. CollectionModel and _embedded

`CollectionModel<T>` represents a collection of resources. With HAL, items are typically placed under `_embedded` according to the collection relation.

Java example:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

List<EntityModel<EmployeeListItem>> employees =
    service.findAll().stream()
        .map(assembler::toModel)
        .toList();

CollectionModel<EntityModel<EmployeeListItem>> model =
    CollectionModel.of(
        employees,
        linkTo(methodOn(EmployeeController.class).all())
            .withSelfRel()
    );
~~~

Illustrative HAL response:

~~~json
{
  "_links": {
    "self": {
      "href": "/employees"
    }
  },
  "_embedded": {
    "employees": [
      {
        "id": "EMP-42",
        "name": "An Nguyen",
        "_links": {
          "self": {
            "href": "/employees/EMP-42"
          }
        }
      },
      {
        "id": "EMP-43",
        "name": "Binh Tran",
        "_links": {
          "self": {
            "href": "/employees/EMP-43"
          }
        }
      }
    ]
  }
}
~~~

The collection relation name can be determined via `LinkRelationProvider` or the `Relation` annotation:

~~~java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(
    itemRelation = "employee",
    collectionRelation = "employees"
)
public record EmployeeListItem(
    UUID id,
    String name,
    String department
) {}
~~~

If no relation is explicitly declared, the default provider may derive the name from the representation type. When Java class names change but public relations must remain stable, declare the relation explicitly and test the serialized JSON.

## 8. Serializing PagedModel and pagination metadata

`PagedModel<T>` represents a collection with pagination metadata. When serialized as HAL, the response can contain `_embedded`, `_links`, and page metadata.

Example response:

~~~json
{
  "_embedded": {
    "employees": [
      {
        "id": "EMP-42",
        "name": "An Nguyen",
        "_links": {
          "self": {
            "href": "/employees/EMP-42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/employees?page=0&size=20"
    },
    "next": {
      "href": "/employees?page=1&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 51,
    "totalPages": 3,
    "number": 0
  }
}
~~~

The exact shape depends on the media type configuration and relation provider. The key point is that `PagedModel` holds both the collection content and navigation metadata. Do not manually create a page JSON object inside a DTO if Spring HATEOAS already provides `PagedModel` matching the contract.

When a collection is empty, preserve element type information using a fallback type if the infrastructure needs to recognize the generic payload. This is especially important for `RepresentationModelProcessor` implementations targeting collections.

## 9. Jackson annotations applied to model data

Regular data fields of a representation model still follow the Jackson property model. Annotations can be used to control field names, read/write access, and ignoring properties.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonProperty;

public class EmployeeModel extends RepresentationModel<EmployeeModel> {

    private UUID id;

    @JsonProperty("displayName")
    private String name;

    private String department;

    @JsonIgnore
    private String internalNote;

    // constructors, getters and setters
}
~~~

The result can expose `displayName` instead of `name` and omit `internalNote` from JSON. Hypermedia links are still handled by the HAL serializer under the `_links` structure.

Useful annotations:

| Annotation | Common effect |
|---|---|
| JsonProperty | Sets property name or adjusts access permissions |
| JsonIgnore | Excludes property from serialization/deserialization |
| JsonInclude | Controls conditions for including property in JSON, e.g., omitting nulls |
| JsonPropertyOrder | Controls order of data properties in JSON |
| JsonFormat | Formats dates/times or supported data types |
| JsonAlias | Declares alternative names during deserialization |

The annotations above belong to the `com.fasterxml.jackson.annotation` package and remain unchanged when moving from Jackson 2 to Jackson 3. The databind part of Jackson 3 moves to the `tools.jackson` package; therefore, distinguish the annotation package from the mapper, serializer, and deserializer packages.

Apply annotations to representation data owned by the application. Avoid placing annotations arbitrarily on the internal structure of `Link` or `RepresentationModel` to try to alter the hypermedia shape; that responsibility belongs to the serializer and media type module.

## 10. Controlling nulls and fields that should not be exposed

A model may have null properties. Jackson can serialize nulls or omit them depending on configuration and annotations.

Example:

~~~java
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record EmployeeSummary(
    UUID id,
    String name,
    String middleName
) {}
~~~

If `middleName` is null, that property may not appear in JSON. This is a decision at the representation data layer; it does not mean corresponding relations in `_links` are automatically omitted as well.

For optional links, decide whether or not to add the link when building the model:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link selfLink = linkTo(
    methodOn(EmployeeController.class).one(employee.getId())
).withSelfRel();

EntityModel<EmployeeRepresentation> model =
    EntityModel.of(body, selfLink);

if (employee.hasManager()) {
    model.add(
        linkTo(methodOn(EmployeeController.class).manager(employee.getId()))
            .withRel("manager")
    );
}
~~~

Do not use `null` to represent an unavailable link. An unpublished relation should be omitted from the link collection, helping clients clearly distinguish between present links and absent links in the response.

## 11. Do not serialize JPA entities directly instead of representation models

JPA entities may contain lazy associations, bidirectional relationships, persistence proxies, and internal fields. Serializing an entity directly can cause:

- Circular references between bidirectional relationships.
- Lazy loading and N+1 queries during serialization.
- Exposure of internal fields not belonging to the API contract.
- Responses coupled to the persistence structure.
- Errors when the session or persistence context is closed.

Map entities to DTOs or representation models before serializing:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

public record EmployeeDetail(
    UUID id,
    String name,
    String department
) {}

public EntityModel<EmployeeDetail> toModel(Employee employee) {
    EmployeeDetail body = new EmployeeDetail(
        employee.getId(),
        employee.getName(),
        employee.getDepartment().getName()
    );

    Link self = linkTo(
        methodOn(EmployeeController.class).one(employee.getId())
    ).withSelfRel();
    return EntityModel.of(body, self);
}
~~~

The example assumes `department` is already loaded or the query already selected the department name. DTOs help control data fields, while fetch strategies still need to be designed in the service/repository layer.

## 12. Custom Jackson mappers and the risk of losing hypermedia modules

In a Spring application, the mapper is managed by the Jackson configuration and message converters. With Jackson 2, the commonly used mapper type is `ObjectMapper`; with Jackson 3, `JsonMapper` is the JSON-specific mapper and extends `ObjectMapper` in the `tools.jackson` namespace. If you create a mapper manually using a default constructor or builder and then call `writeValueAsString(model)`, that mapper may lack the necessary hypermedia modules.

The result can be:

- `Link` gets serialized like an ordinary Java object.
- `RepresentationModel` appears in a non-HAL shape.
- `_links` or `_embedded` are not generated properly.
- Deserialization of `EntityModel` or `CollectionModel` does not work.

Example of an error-prone approach:

~~~java
// Jackson 2
com.fasterxml.jackson.databind.ObjectMapper mapper2 =
    new com.fasterxml.jackson.databind.ObjectMapper();

// Jackson 3
tools.jackson.databind.json.JsonMapper mapper3 =
    tools.jackson.databind.json.JsonMapper.builder().build();
~~~

These two snippets create standalone mappers that do not inherit configuration from the Spring `ApplicationContext`. Do not use them to test or produce HAL responses in an application without registering the proper modules and hypermedia configuration.

In controllers, let Spring MVC/WebFlux use the configured converter or codec. If manual serialization is needed, use a mapper fully configured for the corresponding media type or register the appropriate hypermedia Jackson module for the Spring HATEOAS version in use.

## 13. Customizing JsonMapper or ObjectMapper in Spring Boot

If Jackson needs to be customized for specific data fields, prefer adding configuration to the mapper managed by Spring Boot rather than replacing the mapper with a new instance.

With Spring Boot 4 and Jackson 3, `JsonMapperBuilderCustomizer` can be used to add configuration to the builder managed by Boot:

~~~java
import org.springframework.boot.jackson.autoconfigure.JsonMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import tools.jackson.databind.SerializationFeature;

@Configuration
public class JacksonConfiguration {

    @Bean
    JsonMapperBuilderCustomizer employeeJacksonCustomizer() {
        return builder -> builder.enable(
            SerializationFeature.INDENT_OUTPUT
        );
    }
}
~~~

If you only need to enable pretty printing, you can configure it via a property instead of writing a customizer:

~~~properties
spring.jackson.serialization.indent-output=true
~~~

With Spring Boot 3 and Jackson 2, the corresponding API is `Jackson2ObjectMapperBuilderCustomizer` alongside `ObjectMapper` from the `com.fasterxml.jackson` package. Keep configuration examples aligned with the generation in use; do not mix Jackson 2 builders with Jackson 3's `JsonMapper`.

Do not re-register the HAL module just to change a date format or a property name. Spring HATEOAS hypermedia configuration and general Jackson configuration need to work together; replacing the entire mapper can drop modules already registered by auto-configuration.

## 14. When is a custom serializer needed?

A custom serializer is appropriate when a business data type needs a special JSON representation that standard annotations or configuration cannot adequately express.

For example, a `Money` type might need to be represented as an object with `amount` and `currency`:

~~~java
import java.math.BigDecimal;

public record Money(
    BigDecimal amount,
    String currency
) {}
~~~

A custom serializer can convert `Money` into:

~~~json
{
  "amount": 125000,
  "currency": "VND"
}
~~~

Register the serializer for the `Money` type rather than writing a serializer that replaces the entire `RepresentationModel`. That way, the hypermedia serializer still handles `Link` and the model structure; the custom serializer only handles the business property.

If a custom serializer replaces the serializer for `RepresentationModel`, `EntityModel`, or `CollectionModel`, the application becomes responsible for reproducing the exact media type structure. That is a much larger scope and is usually only necessary when developing a custom media type.

## 15. Integrating a custom media type via HypermediaMappingInformation

Spring HATEOAS provides the `HypermediaMappingInformation` SPI to register a custom hypermedia media type. A custom configuration typically provides:

- The list of supported media types.
- A Jackson module for serializers/deserializers of representation models.
- A `LinkDiscoverer` for clients to find links by relation.
- Advanced `JsonMapper` configuration if a handler instantiator or other component is needed.

Skeleton example:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.config.HypermediaMappingInformation;
import org.springframework.http.MediaType;
import tools.jackson.databind.JacksonModule;

@Configuration
public class VendorMediaTypeConfiguration
        implements HypermediaMappingInformation {

    @Override
    public List<MediaType> getMediaTypes() {
        return List.of(
            MediaType.parseMediaType("application/vnd.acme.resource+json")
        );
    }

    @Override
    public JacksonModule getJacksonModule() {
        return new AcmeHypermediaModule();
    }

    @Bean
    LinkDiscoverer acmeLinkDiscoverer() {
        return new AcmeLinkDiscoverer();
    }
}
~~~

The specific `JacksonModule` name and package must match the Jackson generation used by Spring HATEOAS. In the current Spring HATEOAS 3.x API, Jackson 3 uses the `tools.jackson` package; older versions use Jackson 2 with `com.fasterxml.jackson`.

A custom module typically needs to handle `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel`. Serializers convert Java models to the media type's specific format; deserializers perform the reverse if clients need to read that representation.

Spring HATEOAS scans the `ApplicationContext` for beans implementing `HypermediaMappingInformation`. There is no need to register the legacy SPI via `spring.factories` if the current version uses this bean mechanism.

## 16. Distinguishing media type serializers from domain serializers

There are two different customization scopes:

| Serializer type | Target handled | Goal |
|---|---|---|
| Domain serializer | Business types such as Money, Address, Identifier | Defines how a single property is serialized |
| Hypermedia serializer | RepresentationModel, EntityModel, CollectionModel, PagedModel, Link | Produces the structure of the media type |
| Domain deserializer | Business types received from JSON | Converts JSON into Java types |
| Hypermedia deserializer | Resource models and links | Reads hypermedia representations into Java models |

If you only need to change the format of dates, monetary amounts, or identifiers, use a domain serializer. If you need to change the structure of `_links`, `_embedded`, or media type metadata, that is the responsibility of a hypermedia serializer.

Mixing these two scopes can cause a small change in a business field to break the entire hypermedia response.

## 17. Deserializing resource models on the client side

The Jackson module is not only for serializing responses on the server side. When a client wants to read HAL into `EntityModel` or `CollectionModel`, it also needs the appropriate hypermedia decoder configuration.

With `WebTestClient`, `HypermediaWebTestClientConfigurer` can be applied. When using `WebClient`, there is `HypermediaWebClientConfigurer` to register encoders and decoders for hypermedia media types. With `RestTemplate`, there is `HypermediaRestTemplateConfigurer` to register the corresponding message converters.

Example decoding a response into `EntityModel`:

~~~java
client.get()
    .uri("/employees/{id}", employeeId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody(
        new TypeReferences.EntityModelType<EmployeeRepresentation>() {}
    )
    .consumeWith(result -> {
        EntityModel<EmployeeRepresentation> model =
            result.getResponseBody();

        assertThat(model).isNotNull();
        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
    });
~~~

`TypeReferences` preserves generic type information so the decoder knows the content type. If a mapper without the hypermedia module is used or no decoder is registered for the media type, deserialization may fail or lose link information.

## 18. Testing serialization with MockMvc

HTTP testing is a reliable way to verify that the controller, message converter, Jackson module, and content negotiation work together properly.

~~~java
mockMvc.perform(get("/employees/{id}", employeeId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(employeeId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.projects.href").exists());
~~~

For collections:

~~~java
mockMvc.perform(get("/employees")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.employees").isArray());
~~~

Verify both data fields and hypermedia. A response might serialize the DTO correctly while missing `_links` if the mapper or converter lacks hypermedia configuration.

## 19. Testing the serializer when using a mapper directly

If the application has a reason to serialize manually, obtain the mapper configured by Spring and inspect the actual output. Do not instantiate a new mapper in a test and conclude that the Spring HATEOAS module is broken.

An integration test can be written to retrieve the mapper bean:

~~~java
import java.util.UUID;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class HypermediaSerializationTest {

    @Autowired
    JsonMapper jsonMapper;

    private final UUID employeeId = UUID.randomUUID();

    @Test
    void serializesRepresentationModelWithLinks() throws Exception {
        EmployeeRepresentation body =
            new EmployeeRepresentation(
                employeeId, "An Nguyen", "Engineering"
            );

        EntityModel<EmployeeRepresentation> model =
            EntityModel.of(
                body,
                Link.of("/employees/" + employeeId, IanaLinkRelations.SELF)
            );

        String json = jsonMapper.writeValueAsString(model);

        JsonNode root = jsonMapper.readTree(json);

        assertThat(root.path("_links").path("self").path("href").asText())
            .isEqualTo("/employees/" + employeeId);
    }
}
~~~

The example above assumes `JsonMapper` is configured by Spring HATEOAS for HAL in a Spring Boot 4/Jackson 3 application. With Spring Boot 3/Jackson 2, inject `ObjectMapper` from `com.fasterxml.jackson.databind`. If the application enables multiple media types or uses a shared mapper for default JSON, the outcome depends on the mapper and registered modules. When you need to verify the exact HAL media type, a MockMvc test with HAL JSON `Accept` remains the more important test because it goes through the actual converter.

## 20. Common mistakes when serializing resource models

| Mistake | Consequence | Resolution |
|---|---|---|
| Using a new ObjectMapper without hypermedia modules | Links get serialized like ordinary Java objects | Use the configured mapper/converter or register the appropriate module |
| Returning a plain DTO instead of RepresentationModel | Response has no _links | Wrap in EntityModel or extend RepresentationModel |
| Client sends wrong Accept media type | A different converter is chosen or content negotiation fails | Check Accept and produces |
| Replacing Boot's entire ObjectMapper | Loses already-configured modules and customizers | Add configuration to the Spring-managed mapper |
| Writing an incomplete RepresentationModel serializer | Loses _links, _embedded, or metadata | Use the hypermedia module or implement the SPI properly |
| Serializing a JPA entity directly | Circular references, lazy loading, or leaking internal fields | Map to a DTO/representation model |
| Not declaring a stable collection relation | _embedded name changes when the Java type changes | Use @Relation and test the response |
| Not testing Content-Type | Response might be plain JSON instead of HAL | Assert contentTypeCompatibleWith |
| Only testing a standalone ObjectMapper | Fails to catch wrong converter or content negotiation | Add MockMvc/WebTestClient integration tests |
| Copying Jackson imports from another version | Compilation errors or module conflicts | Check the project's Jackson and Spring HATEOAS generations |

## 21. Resource model serialization workflow

When implementing an endpoint that returns a representation model, follow this sequence:

1. Choose `RepresentationModel`, `EntityModel`, `CollectionModel`, or `PagedModel` based on the resource type.
2. Map the entity to a DTO/model to control exposed data fields.
3. Add `Link` instances using the Spring HATEOAS API and select stable relations.
4. Enable appropriate hypermedia support, such as HAL.
5. Let Spring MVC or WebFlux use the configured message converter/writer.
6. Specify the media type advertised by the endpoint and verify content negotiation.
7. Only customize `ObjectMapper` when genuinely needed, keeping the hypermedia module intact.
8. Use custom serializers for domain-specific types; use a custom hypermedia module when developing a custom media type.
9. Test data, `_links`, `_embedded`, `Content-Type`, and empty collection cases.
10. If clients need deserialization, configure hypermedia decoders and preserve generic types with `TypeReferences`.

Serializing a resource model is the step that converts a Java representation into a format clients understand. Spring HATEOAS combines Jackson modules and HTTP message converters to transform `Link` and resource models into hypermedia structures according to the media type. When properly configured, the application can focus on data, relations, and affordances; the serializer takes care of how those elements appear in the response. Keeping `ObjectMapper` consistent, separating DTOs from entities, and testing over HTTP keeps the hypermedia contract stable as the application evolves.

## References

- [Spring HATEOAS Reference Documentation – Representation Models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RepresentationModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [HalJacksonModule API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalJacksonModule.html)
- [HypermediaMappingInformation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/HypermediaMappingInformation.html)
- [EnableHypermediaSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/EnableHypermediaSupport.html)
- [Spring Boot JSON support and Jackson 3](https://docs.spring.io/spring-boot/reference/features/json.html)
- [Customizing the Spring Boot JsonMapper](https://docs.spring.io/spring-boot/how-to/spring-mvc.html)
- [Spring Framework HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html)
