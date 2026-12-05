# Jackson Integration

Spring HATEOAS uses Jackson to convert representations into JSON. When a response includes hypermedia, serialization must also preserve the structure of the chosen format: HAL places links under `_links`, embedded resources under `_embedded`, and renders each link by its relation. Therefore, integrating Jackson in a HATEOAS application is not just converting a DTO into JSON; the application needs the corresponding hypermedia configuration and message converters so clients receive representations matching the contract.

Within Spring HATEOAS, Jackson handles two related yet distinct concerns:

- Serializing business data such as order IDs, statuses, amounts, and timestamps.
- Serializing hypermedia structures such as `Link`, relations, URI templates, and embedded resources.

Jackson annotations control the data portion of a representation. Spring HATEOAS adds modules and conversion mechanisms to handle the hypermedia portion. Keeping these two responsibilities distinct helps avoid manually crafting link JSON or accidentally losing metadata when customizing `ObjectMapper`.

## Jackson and HAL Structure

A HAL representation typically has resource data at the top level, links under `_links`, and related resources embedded under `_embedded`:

```json
{
  "id": "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042",
  "status": "PENDING",
  "total_amount": 125000,
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042"
    },
    "orders": {
      "href": "https://shop.example/api/orders"
    }
  }
}
```

Standard Jackson knows how to serialize properties such as `id`, `status`, and `total_amount`. Spring HATEOAS provides Jackson support for hypermedia to render `Link` instances as HAL structures, place relations under `_links`, and handle `_embedded`. A relation is a key name inside `_links`; it is not an arbitrary DTO property.

For HAL, Spring HATEOAS provides `Jackson2HalModule`; for HAL-FORMS, the library provides the corresponding Jackson module `Jackson2HalFormsModule`. These modules add hypermedia-structure handling to Jackson. Spring's hypermedia configuration wires the modules into the corresponding message converters and media types so controllers do not have to invoke serializers manually for each link.

For example, the `self` relation can point to the resource itself, `orders` to the order collection, and `customer` to the related customer resource. When multiple links share the same relation, the HAL serializer renders them according to HAL rules. Clients should look up links by relation and read `href` without depending on JSON property ordering.

## Configuring Hypermedia Support

In a Spring Boot application, add the HATEOAS starter to receive the required integrations:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

The starter brings Spring HATEOAS and hypermedia integration into the Boot application. Boot's auto-configuration coordinates Jackson with the appropriate message converters to return HATEOAS representations. In a typical application, the controller simply returns `RepresentationModel`, `EntityModel`, or `CollectionModel`; there is no need to instantiate a new `ObjectMapper` and serialize links manually.

If an application uses Spring Framework without relying on Boot's auto-configuration, HAL support can be enabled in the MVC configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

`@EnableHypermediaSupport` registers the infrastructure required for the selected hypermedia format, including integration with HTTP message conversion. Choose the configuration approach suited to the application type. In a Boot application already using the HATEOAS starter, no duplicate manual configuration is needed just to enable HAL.

Clients can request HAL using a header:

```http
GET /api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042 HTTP/1.1
Accept: application/hal+json
```

The server returns the representation with the `application/hal+json` media type. If an endpoint advertises multiple formats, Spring MVC and its message converters use content negotiation to select the format matching the `Accept` header. If an endpoint supports only HAL, you can declare `produces = MediaTypes.HAL_JSON_VALUE` on the mapping so the media type contract is explicit.

## Using HATEOAS Models in Controllers

Spring HATEOAS provides model types to attach links to content before Jackson serializes it:

| Type | Usage |
| --- | --- |
| `RepresentationModel<T>` | Base class for custom models that can contain links. |
| `EntityModel<T>` | Wraps a DTO or content object together with links. |
| `CollectionModel<T>` | Wraps a collection of models and collection-level links. |
| `PagedModel<T>` | Represents a collection with pagination metadata. |

The following example uses a dedicated model for an order. `@Relation` defines the relation names when the model is embedded in a collection; links are added using the Spring HATEOAS API.

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderRepresentation extends RepresentationModel<OrderRepresentation> {

    private final UUID id;
    private final String status;
    private final BigDecimal totalAmount;

    public OrderRepresentation(UUID id, String status, BigDecimal totalAmount) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

The assembler converts the business object into a model containing data and links:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderRepresentation> {

    @Override
    public OrderRepresentation toModel(Order order) {
        OrderRepresentation model = new OrderRepresentation(
                order.getId(), order.getStatus().name(), order.getTotalAmount());

        model.add(linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());
        model.add(linkTo(methodOn(OrderController.class)
                .all()).withRel("orders"));

        return model;
    }
}
```

The controller returns the model rather than assembling JSON manually:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    OrderRepresentation one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<OrderRepresentation> all() {
        List<OrderRepresentation> orders = service.findAll().stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

The `Order`, `OrderService`, and persistence classes are business components of the application. When the controller returns `OrderRepresentation` or `CollectionModel<OrderRepresentation>`, the configured HAL message converter uses Jackson with the integrated modules to produce hypermedia JSON. The collection's `orders` relation comes from `@Relation`; each element's `self` relation is created in the assembler.

## Customizing Property Names with Jackson

Jackson annotations still apply to the data portion of the model. For example, an API can use the field name `total_amount` in JSON even when Java uses `totalAmount`:

```java
import java.math.BigDecimal;
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record OrderPayload(
        UUID id,
        String status,
        @JsonProperty("total_amount") BigDecimal totalAmount,
        String note
) {
}
```

`@JsonProperty` defines the JSON property name; `@JsonInclude` controls whether null values are included in JSON. You can also use `@JsonIgnore` to exclude an internal property from the representation, or `@JsonFormat` to specify date-time formatting when required by the contract. These annotations govern resource data and do not alter link relations.

For embedded resource relations, use `@Relation` on the model type. For example, `itemRelation = "order"` and `collectionRelation = "orders"` give HAL clear relation names for individual items and collections. This ensures JSON field names and hypermedia relation names are configured at their proper responsibility layers.

A collection response may have an overall structure like the following:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042",
        "status": "PENDING",
        "total_amount": 125000,
        "_links": {
          "self": {
            "href": "https://shop.example/api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders"
    }
  }
}
```

The `orders` name under `_embedded` comes from the collection relation. If this relation is changed, clients looking up `_embedded.orders` can break; therefore, treat relation names as part of the contract and test them just like other links.

## Customizing ObjectMapper Without Breaking HAL

`ObjectMapper` manages how Jackson reads and writes JSON. Applications often need to customize how dates, numbers, enums, or business types are serialized. However, a mapper created manually with `new ObjectMapper()` does not automatically contain all the modules and settings registered by Spring Boot or Spring HATEOAS. Replacing the message converter's mapper with a fresh instance can break HAL serialization of `Link`, `_links`, or `_embedded`.

In a Boot application, prefer customizing the builder or registering a Jackson `Module` via Boot's configuration mechanism. For example, a `Jackson2ObjectMapperBuilderCustomizer` can adjust date serialization while preserving the modules automatically registered by the application:

```java
import com.fasterxml.jackson.databind.SerializationFeature;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jsonCustomizer() {
        return builder -> builder.featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    }
}
```

If custom serializers are needed, package them in a Jackson `Module` and register the module through the framework's configuration mechanism. Ensure the mapper used by the hypermedia message converter also receives that configuration. Avoid manually serializing `Link` objects as strings or building `_links` properties directly inside DTOs: doing so bypasses the relations, metadata, and formatting rules provided by Spring HATEOAS.

In a Spring MVC application not using Boot, keep the Jackson configuration and HAL message converters set up by `@EnableHypermediaSupport`. Only replace converters or mappers when there is a specific requirement and all hypermedia modules matching your Spring HATEOAS version are configured. Manual integration depends on library versions; do not copy an `ObjectMapper` configuration from another example without verifying the required modules and handlers.

## Testing Serialization Results

Testing over HTTP verifies Jackson, message converters, content negotiation, and HAL structure together. With MockMvc, you can verify media types, resource data, and relations:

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
class OrderSerializationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderIsSerializedAsHal() throws Exception {
        mockMvc.perform(get("/api/orders/{id}",
                        "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").exists())
                .andExpect(jsonPath("$.total_amount").exists())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.orders.href").exists());
    }

    @Test
    void collectionUsesConfiguredEmbeddedRelation() throws Exception {
        mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._embedded.orders").isArray());
    }
}
```

The example assumes test data contains an order with the given UUID and the collection is accessible. If the application has multiple response types, add tests for every important relation, renamed JSON field, null field, and advertised media type. When using custom serializers, verify that data is transformed properly while `_links` and `_embedded` retain their structure.

Common issues when integrating Jackson with Spring HATEOAS:

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Response has data but no `_links` | Controller returns a plain DTO or message converter is not configured for hypermedia. | Return a HATEOAS model and check the starter or `@EnableHypermediaSupport`. |
| `Link` is not serialized as HAL | The mapper/converter in use is missing hypermedia module configuration. | Use the mapper and converter set up by Spring HATEOAS integration; review custom mapper configuration. |
| Name inside `_embedded` is unexpected | Model relation is undefined or default naming differs from expectations. | Declare `@Relation` and inspect the actual JSON. |
| Data fields are renamed or missing | Jackson annotations, visibility, or custom serializers alter the schema. | Inspect the DTO and serializer; add JSONPath assertions for contracted fields. |
| Client receives the wrong format | `Accept` header, `produces`, or message converters do not match. | Check content negotiation and response `Content-Type`. |

## Keeping JSON and Hypermedia Contracts Stable

When changing Jackson configuration, evaluate its impact on both data and hypermedia. Changing `totalAmount` to `total_amount` is a JSON property-name change. Changing the `orders` relation to `purchases` is a hypermedia contract change. Changing `application/hal+json` to another media type changes how clients interpret the entire representation. These three kinds of changes have different blast radii and should be tested separately.

Practical guidelines:

- Use HATEOAS models and hypermedia message converters so Spring HATEOAS manages link structure.
- Use Jackson annotations for data properties, and `@Relation` for embedded resource relation names.
- Create links with the Spring HATEOAS API; do not concatenate URLs or build `_links` manually in DTOs.
- Customize mappers through Spring Boot or Spring MVC configuration mechanisms so hypermedia modules are preserved.
- Test responses over HTTP with the proper `Accept` header, `Content-Type`, data fields, `_links`, and `_embedded`.

When Jackson and Spring HATEOAS are properly integrated, the application still leverages Jackson's data-serialization capabilities while publishing links and embedded resources in a hypermedia format. Clients receive a consistent representation both to read data and to discover the relations provided by the server.
