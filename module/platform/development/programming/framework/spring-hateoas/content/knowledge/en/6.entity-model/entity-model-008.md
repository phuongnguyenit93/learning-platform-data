# Serializing EntityModel

`EntityModel<T>` is a Spring HATEOAS representation type used to wrap a resource's content along with its hypermedia links. When a controller returns `EntityModel` via Spring MVC, Spring HATEOAS works with Jackson and HTTP message converters to serialize the content and links into an HTTP response. With HAL JSON, the object's data is represented at the resource level and the links are placed under `_links`.

This process enables an API to return a resource that clients can read and navigate. Clients receive business data, look up relations such as `self`, `orders`, or `cancel`, and follow the corresponding `href`. For the response to work properly, the application must have appropriate hypermedia configuration and the client must negotiate a media type supported by the server.

## What does EntityModel contain?

`EntityModel<T>` inherits its linking mechanism from `RepresentationModel`. It contains:

- **Content:** the data object of type `T`, usually an API DTO.
- **Links:** a collection of `Link` instances, each having a relation (`rel`) and a target (`href`).

Example of creating an order model:

```java
OrderResponse response = new OrderResponse(
        order.getId(),
        order.getStatus().name(),
        order.getTotal()
);

EntityModel<OrderResponse> model = EntityModel.of(
        response,
        linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel(),
        linkTo(methodOn(OrderController.class).all()).withRel("orders")
);
```

`EntityModel.of(content, links...)` creates a model with content and initial links. You can also create the model first and call `model.add(...)` to add links afterward. `EntityModel` holds data and links inside the same representation object; serialization occurs when Spring writes the response.

## Serialization flow in Spring MVC

When a controller returns `EntityModel`, the high-level processing flow is as follows:

```mermaid
flowchart TD
    A[Controller returns EntityModel] --> B[Spring MVC selects HttpMessageConverter]
    B --> C[Spring HATEOAS provides Jackson hypermedia support]
    C --> D[Serializes content and links]
    D --> E[HAL JSON: content fields and _links]
    E --> F[HTTP response]
    F --> G[Client reads data and follows rel/href]
```

Spring MVC chooses a converter based on the response type, application configuration, and negotiated media type. When the HAL converter is selected, Spring HATEOAS's Jackson hypermedia support turns links into the HAL structure. Therefore, the controller simply returns the model; normally you do not need to call `ObjectMapper.writeValueAsString(...)` manually to produce JSON.

## Configuring HAL support

### With Spring Boot

In a Spring Boot application, the `spring-boot-starter-hateoas` dependency provides Spring HATEOAS along with the required integrations. Spring Boot auto-configuration sets up hypermedia support for the application.

Example dependency in Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
}
```

When using Spring Boot, let auto-configuration manage the converters and Jackson modules. If you replace `ObjectMapper` or `HttpMessageConverters` manually, make sure Spring HATEOAS's hypermedia configuration is preserved.

### With manual Spring MVC configuration

If the application does not use Spring Boot auto-configuration, you can enable HAL support with `@EnableHypermediaSupport`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
public class HypermediaConfiguration {
}
```

This annotation enables hypermedia support for the HAL type. In heavily customized MVC configurations, check the converters and Jackson modules registered in `RequestMappingHandlerAdapter` to ensure `EntityModel` is processed properly.

## Serializing EntityModel to HAL JSON

Suppose the DTO has the following structure:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderResponse(
        UUID id,
        String status,
        BigDecimal total
) {}
```

The assembler creates `EntityModel` and attaches links:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        var id = order.getId();
        OrderResponse content = new OrderResponse(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        EntityModel<OrderResponse> model = EntityModel.of(
                content,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

The controller returns `EntityModel<OrderResponse>`:

```java
import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = "application/hal+json")
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        Order order = service.findRequired(id);
        return assembler.toModel(order);
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderResponse>> all() {
        List<EntityModel<OrderResponse>> orders = service.findAll().stream()
                .map(assembler::toModel)
                .collect(Collectors.toList());

        return CollectionModel.of(orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancel")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

`Order`, `OrderService`, and some controller details are abbreviated to focus on the return types. In a real application, ensure the collection has a `self` link if clients need to navigate back to the list itself. The `cancel` link is added by the assembler only when the order status permits; the endpoint must still check permissions and status upon receiving a request.

When a client sends a request with `Accept: application/hal+json`, the HAL response looks like this illustrative example:

```http
GET /api/orders/8a31 HTTP/1.1
Accept: application/hal+json
```

```json
{
  "id": "8a31",
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders/8a31"
    },
    "orders": {
      "href": "http://localhost:8080/api/orders"
    },
    "cancel": {
      "href": "http://localhost:8080/api/orders/8a31/cancel"
    }
  }
}
```

The fields `id`, `status`, and `total` come from the content of `EntityModel`. Relations appear under `_links`; each relation points to an `href`. Content is not nested under a property named `content` in standard HAL serialization. Clients read resource fields at the top level and discover links by `rel`.

## Content negotiation: client requests HAL

The `Accept` header specifies the media type the client wants to receive. For HAL JSON, the client sends:

```http
Accept: application/hal+json
```

Spring MVC selects a converter capable of producing the matching media type. You can restrict an endpoint to produce only HAL using the `produces` attribute:

```java
@GetMapping(value = "/{id}", produces = "application/hal+json")
public EntityModel<OrderResponse> one(@PathVariable UUID id) {
    return assembler.toModel(service.findRequired(id));
}
```

If a client requests a media type not supported by the endpoint, Spring MVC can return `406 Not Acceptable`. If the application serves multiple representations, you can declare multiple media types and configure corresponding converters. Agree on response formats with clients rather than assuming every client understands HAL.

The response `Content-Type` indicates the actual format the server returned. In tests, verify that `Content-Type` is compatible with `application/hal+json`, especially when the application has multiple converters or custom MVC configuration.

## Jackson and content fields

Jackson serializes the content object according to standard DTO rules while Spring HATEOAS handles the links. Jackson annotations on the DTO such as `@JsonProperty`, `@JsonIgnore`, or property naming policies still affect the content section.

Example:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.UUID;

public record CustomerResponse(
        UUID id,
        @JsonProperty("display_name") String displayName
) {}
```

When wrapped in `EntityModel<CustomerResponse>`, the `displayName` field is serialized as `display_name`; links are still represented inside `_links`. Use DTOs to clearly define the API's public data, avoiding passing persistence entities directly into the response if the entity has internal fields, lazy associations, or circular references.

Do not instantiate a separate `new ObjectMapper()` to manually serialize `EntityModel` in a controller. A standalone `ObjectMapper` may lack the hypermedia modules and configuration registered by Spring. Return the representation object from the controller so Spring MVC uses its configured converters. If the application genuinely needs to serialize outside the MVC pipeline, configure the corresponding Jackson modules and hypermedia support for the Spring HATEOAS version in use.

## EntityModel and plain JSON

`EntityModel` is a representation model, so the serialization outcome depends on the negotiated media type and chosen converter. When using HAL, the `_links` structure follows HAL. If a client requests plain `application/json`, do not assume by default that it receives the same HAL contract; explicitly define supported media types and verify content negotiation behavior.

In a hypermedia API, publish clear media types so clients know how to interpret links. If HAL is needed, use `application/hal+json` and ensure the server has the HAL converter configured. If another hypermedia format is needed, configure the corresponding hypermedia type and test the response structure for that format.

## Testing EntityModel serialization

Integration tests with MockMvc can verify content data, link structure, and media type:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(pendingOrderId.toString()))
    .andExpect(jsonPath("$.status").value("PENDING"))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For a completed order, you can verify that the `cancel` link does not appear:

```java
mockMvc.perform(get("/api/orders/{id}", deliveredOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

Separately test the case where a client requests an unsupported media type:

```java
mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept("application/xml"))
    .andExpect(status().isNotAcceptable());
```

Testing for `406` is only appropriate when the endpoint actually restricts `produces` and no other converter handles `application/xml`. If the application has an XML converter, pick a media type definitely unsupported in the test configuration.

## Common mistakes when serializing EntityModel

| Mistake | Consequence | How to handle |
|---|---|---|
| Returning a DTO or entity without wrapping in a model | Response lacks hypermedia links | Return `EntityModel<T>` when a single linked representation is needed |
| Using a manually instantiated `ObjectMapper` | Missing hypermedia config or incorrect link serialization | Use the Spring MVC configured converters |
| Not configuring HAL support | Cannot produce expected HAL responses | Use the Spring Boot starter or `@EnableHypermediaSupport` |
| Client does not send an appropriate `Accept` header | Converter may choose another representation or reject the request | Agree on and send `application/hal+json` |
| Attaching links with wrong relations | Clients cannot find expected capabilities | Use stable `rel` values and test `_links` |
| Putting persistence entities directly into content | May expose internal fields or hit circular references | Use DTOs for public data |
| Treating action links as an authorization mechanism | Direct requests can bypass the client UI | Check permissions and state on the server |

## Checklist before publishing a response

1. Define a DTO as the content of `EntityModel`.
2. Create links with relations that have stable semantics.
3. Return `EntityModel<T>` from the controller.
4. Ensure Spring HATEOAS and the HAL converter are configured.
5. Align on the media type with clients, typically `application/hal+json`.
6. Verify the actual response: content fields, `_links`, and `Content-Type`.
7. Test links against business state and access permissions.

## Conclusion

Serializing `EntityModel` turns resource content and links into a hypermedia response. In Spring MVC, the controller returns the model and HTTP message converters cooperate with Jackson hypermedia support to generate HAL JSON when the media type is negotiated appropriately. Proper configuration, using DTOs as content, creating links with clear relations, and testing both `_links` and `Content-Type` help the API deliver consistent responses for clients to read and navigate.
