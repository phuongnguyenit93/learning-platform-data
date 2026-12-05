# What is HATEOAS

Imagine an order management API. A newly created order can be confirmed or canceled; a shipped order can only be viewed or used to create a return request. If the client application constructs URLs like `/orders/{id}/cancel`, `/orders/{id}/ship` by itself and hardcodes all state rules, every time the server changes a path or business workflow, multiple clients must be updated accordingly.

HATEOAS partially solves that coupling by embedding navigation links into the resource representation. When a client reads an order, the API returns the order data along with the links and actions that can be performed at that moment. The client starts from a known entry URL and then follows the links provided by the server.

Spring HATEOAS is a library in the Spring ecosystem that helps build hypermedia-driven REST representations. The library provides representation models, link types, tools for creating URLs from controllers, assemblers, and support for formats such as HAL and HAL-FORMS.

## HATEOAS in REST

HATEOAS stands for *Hypermedia As The Engine Of Application State*. It is a REST architectural constraint: the client navigates through application states using hypermedia controls embedded in resource representations.

A resource representation typically has two parts:

- **Data:** properties describing the resource, such as order ID, status, and total amount.
- **Hypermedia:** links to related resources and information about the actions the client can perform.

For example, an order response might contain `self` to view the order itself, `orders` to return to the list, and `cancel` when the order is still pending. When the order transitions to the shipped state, the server can omit the `cancel` link and provide a `returns` link.

Two concepts need to be distinguished:

1. **Link** indicates the target destination and its relationship to the current resource. A link typically has an `href` and a `rel`. For example, `rel="orders"` states that the link leads to the related collection of orders.
2. **Affordance** describes how the client can interact with the resource, such as which HTTP `POST` method to use, what media type to send, and which input fields are accepted. Affordances add operational semantics to a link.

A plain link does not fully self-describe the HTTP method or request body structure. If the client needs to know how to submit an action, the API can represent affordances using a media type that supports operational metadata, such as HAL-FORMS.

### What problems does HATEOAS solve?

- **Reduces dependence on URL structure:** the client follows links returned by the server instead of constructing paths for every business step.
- **Reflects resource state:** the server only provides actions appropriate for the current state and access policy.
- **Supports API discoverability:** from a single entry point, the client can follow relations such as `self`, `next`, `prev`, `orders`, or custom domain relations.
- **Enables controlled API evolution:** the server can change link targets while clients continue working if they understand the corresponding link relations and media type.

HATEOAS does not make the client automatically understand all business logic. The client still needs to know the meaning of the relations it uses, understand the media type, and process data according to the contract. Adding hypermedia also does not replace API documentation, authentication, authorization, or server-side input validation.

## Representation models in Spring HATEOAS

Spring HATEOAS separates the REST representation from business objects. A domain object or DTO can be wrapped in a representation model and enriched with links. As a result, controllers do not need to manually build JSON via string concatenation or embed URLs inside business DTOs.

Key commonly used types:

| Type | Purpose |
| --- | --- |
| `RepresentationModel<T>` | Base class for custom representations containing hypermedia links. The self-referential generic parameter ensures operations like `add()` return the exact model type. |
| `EntityModel<T>` | Wraps a single domain object or DTO along with its links. |
| `CollectionModel<T>` | Wraps a collection of elements and collection-level links, even when the collection is empty. |
| `PagedModel<T>` | Represents a paginated collection along with pagination navigation links. |
| `Link` | Immutable value object describing a link, typically consisting of a target URI and a `rel` relation. |
| `RepresentationModelAssembler<S, D>` | Converts a source object into a representation model, helping extract mapping and link-building logic out of controllers. |

When you need a representation type with custom fields, you can extend `RepresentationModel`:

```java
public class CustomerModel extends RepresentationModel<CustomerModel> {
    private String name;
    private String email;

    // Constructors, getters, and setters
}
```

If you only need to wrap an existing DTO, `EntityModel.of(dto, links...)` is usually more concise. For lists, `CollectionModel.of(items, links...)` helps represent both per-item links and collection-level navigation links.

## Setup and choosing a hypermedia format

For a Spring Boot application, add the following starter and let Spring Boot dependency management select the version compatible with your Boot version:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
```

Two common formats:

| Media type | Characteristics |
| --- | --- |
| `application/hal+json` | HAL represents JSON data along with `_links` and optionally `_embedded`. Suitable for describing resources and link-based navigation. |
| `application/prs.hal-forms+json` | HAL-FORMS extends the HAL representation with `_templates`, which can describe the HTTP method, submission target, and input properties of an operation. |

HAL and HAL-FORMS are two distinct media types and should not be treated as arbitrarily interchangeable formats. The client chooses the desired format using the `Accept` header; the server must have the corresponding converter and configuration to return that format.

In a Spring Boot application, the HATEOAS starter typically includes automatic hypermedia configuration. For a manually configured Spring MVC application or when you want to enable a specific hypermedia type, you can declare:

```java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
```

Change `HAL_FORMS` to `HAL` if the application only needs HAL. Before enabling explicit configuration in Spring Boot, check the existing auto-configuration to avoid registering duplicate hypermedia support components.

## Creating links from controllers

You should not write URLs using string concatenation like `"/api/orders/" + id`. That duplicates mappings across multiple places and breaks easily when a controller changes its path. Spring HATEOAS provides `WebMvcLinkBuilder` to build links based on controller mappings.

Two commonly used methods are:

- `linkTo(...)` identifies the target controller or method.
- `methodOn(...)` creates a proxy invocation to indicate the method to link to. Spring inspects the mapping and `@PathVariable` parameters to construct the URI.

Example:

```java
Link self = linkTo(methodOn(OrderController.class).one(orderId))
    .withSelfRel();

Link orders = linkTo(methodOn(OrderController.class).all())
    .withRel("orders");
```

`self` is a standard relation commonly used to refer to the current resource. `orders` is an application-defined extension relation. For common IANA-standardized relations, prefer constants in `IanaLinkRelations` when appropriate. For custom business relations, choose stable names and document their semantics in the API contract; large systems may use relation URIs or CURIEs to avoid naming collisions.

`methodOn(...)` does not invoke the real controller method to execute business logic. It records the call on a proxy to look up the mapping. Parameter values are only used to construct the URI when they correspond to path components such as `@PathVariable`; do not expect every parameter to become a query parameter of the link.

## Example: Order API with links and affordances

Suppose an order management service has three operations: retrieving a single order, listing orders, and canceling a pending order. The DTO used for the API response:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderView(UUID id, String status, BigDecimal total) {
}
```

The service that provides data and executes business logic:

```java
import java.util.List;
import java.util.UUID;

public interface OrderService {
    OrderView get(UUID id);
    List<OrderView> findAll();
    OrderView cancel(UUID id);
}
```

The controller creates the representation model as follows. The Spring MVC and Spring HATEOAS imports are placed with the controller class; `OrderView` and `OrderService` are the DTO and service declared above:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderView>> all() {
        List<EntityModel<OrderView>> items = orders.findAll().stream()
            .map(this::toModel)
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    public EntityModel<OrderView> one(@PathVariable UUID id) {
        return toModel(orders.get(id));
    }

    @PostMapping("/{id}/cancellation")
    public EntityModel<OrderView> cancel(@PathVariable UUID id) {
        return toModel(orders.cancel(id));
    }

    private EntityModel<OrderView> toModel(OrderView order) {
        UUID id = order.id();
        Link self = linkTo(methodOn(OrderController.class).one(id))
            .withSelfRel();

        if ("PENDING".equals(order.status())) {
            self = self.andAffordance(
                afford(methodOn(OrderController.class).cancel(id)));

            return EntityModel.of(order,
                self,
                linkTo(methodOn(OrderController.class).all()).withRel("orders"),
                linkTo(methodOn(OrderController.class).cancel(id)).withRel("cancel"));
        }

        return EntityModel.of(order,
            self,
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }
}
```

Here, `afford(methodOn(...))` analyzes the controller method mapping to extract operation metadata. When the client requests HAL-FORMS, the affordance metadata can be rendered as templates inside `_templates`, including the HTTP method and submission target. When the client only requests HAL, it still receives the links in `_links`; plain HAL does not fully represent form affordance metadata.

### Reading a HAL response

A simplified HAL response for a pending order looks like this:

```json
{
  "id": "2b2e4d1a-1a8d-4c0d-9c62-5e4b6e4c1001",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/2b2e4d1a-1a8d-4c0d-9c62-5e4b6e4c1001"
    },
    "orders": {
      "href": "https://api.example.com/api/orders"
    },
    "cancel": {
      "href": "https://api.example.com/api/orders/2b2e4d1a-1a8d-4c0d-9c62-5e4b6e4c1001/cancellation"
    }
  }
}
```

The client reads the `cancel` relation to know that the cancel operation is currently available and follows `href` to find the target. If it needs to know exactly how to send the request, the client requests HAL-FORMS. A HAL-FORMS response might additionally include `_templates` similar to:

```json
{
  "_templates": {
    "cancel": {
      "method": "post",
      "target": "https://api.example.com/api/orders/2b2e4d1a-1a8d-4c0d-9c62-5e4b6e4c1001/cancellation"
    }
  }
}
```

The template name is typically inferred from the controller method name used to build the affordance. The actual response also depends on the media type, configuration, and input/output metadata of the method.

## Organizing mapping with assemblers

The controller example above includes a `toModel` method for readability. When an application has multiple controllers or multiple representation types, you should extract the conversion logic into a `RepresentationModelAssembler`. This keeps controllers focused on request orchestration and service delegation, while the assembler is responsible for converting domain objects into hypermedia representations.

An assembler typically implements `toModel(source)` to build a representation for a single item and can customize `toCollectionModel(...)` for collections. You can reuse `linkTo(methodOn(...))` inside the assembler, provided the links accurately reflect the mappings and business state.

Use API-specific DTOs or representation models rather than returning JPA entities directly. Entities can contain bidirectional relationships, internal data, or fields that should not be exposed publicly. Separating the representation layer helps control the data, format, and API contract independently of the persistence structure.

## Testing links and contract evolution

HATEOAS testing needs to verify both data and navigation. Checking only HTTP status codes or JSON fields is not enough to catch a missing link, a wrong relation, or an action link appearing when it is no longer valid.

With `MockMvc`, you can verify the link relations in a HAL response:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For an order that is no longer in the `PENDING` state, verify that the cancel link does not appear:

```java
mockMvc.perform(get("/api/orders/{id}", shippedOrderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

If the API exposes HAL-FORMS, verify the corresponding template and method:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/prs.hal-forms+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates.cancel.method").value("post"));
```

These tests should be complemented with service-level business tests: unauthorized users or orders that have already changed state must still be rejected when calling the cancel endpoint directly. Omitting a link only informs the client that the action is currently unavailable; it is not a security mechanism. The server must always enforce permissions and state checks when handling a request.

To keep the API contract evolvable, follow a few principles:

1. **Provide a clear entry point:** the client only needs to know the agreed-upon starting URI and then follow link relations to reach subsequent resources.
2. **Keep `rel` semantics stable:** if the `orders` relation means the list of orders, do not silently change it to point to a resource with a different meaning. For custom relations, publish documentation so clients can implement them properly.
3. **Do not force clients to construct URLs:** clients should read `href` from the response. If internal paths change while relations and semantics stay the same, clients can continue functioning.
4. **Treat link presence as a navigation signal:** clients need to handle cases where a relation is absent, since an action may be unavailable under the current state or permissions.
5. **Agree explicitly on media types:** client and server must agree on HAL or HAL-FORMS. Changing the media type can alter how clients read metadata.
6. **Test behavior rather than hardcoding URLs:** verify link relations, link traversal, and action availability conditions. Only assert exact `href` strings when the host or URL structure itself is part of the contract being protected.

HATEOAS helps reduce tight coupling between clients and the server's navigation structure, but it does not guarantee that every API change is backward-compatible. Changes to field names, relation semantics, business rules, or payload structure can still require client updates. Therefore, treat hypermedia as part of the API contract and test it like the rest of the API.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding only a `self` link and considering the API fully HATEOAS-enabled | Clients still have to know every next step themselves. | Add useful relations reflecting business workflows and resource states. |
| Concatenating URL strings in controllers or clients | Mappings are duplicated and easily drift when endpoints change. | Use `WebMvcLinkBuilder` on the server and follow `href` on the client. |
| Assuming `rel="cancel"` self-describes the HTTP method and request body | Clients may not know how to submit the operation. | Use affordances and a media type capable of expressing metadata such as HAL-FORMS when needed. |
| Always emitting every action link | Clients see actions incompatible with current state or permissions. | Generate links according to business state; still enforce authentication and authorization on endpoints. |
| Returning persistence entities directly | Internal data or unintended relationships may be exposed. | Use API-specific DTOs or representation models. |
| Testing only status codes | Incorrect or missing links may go undetected. | Verify `rel`, affordances, media types, and cases where actions are unavailable. |

## Key takeaways

- HATEOAS is how clients navigate application state via hypermedia embedded in resource representations.
- Spring HATEOAS provides `RepresentationModel`, `EntityModel`, `CollectionModel`, `PagedModel`, `Link`, and assemblers to build those representations.
- `linkTo(methodOn(...))` builds URLs from controller mappings; `rel` describes the relationship between the current resource and the link target.
- Affordances describe how to operate on a resource. HAL represents links; HAL-FORMS can additionally represent templates and request details.
- Links reflect available actions, while the server must still enforce permissions and business rules upon receiving a request.
- Test data, links, affordances, and navigation to protect the API contract as the system evolves.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API: WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [HAL – Hypertext Application Language](https://stateless.group/hal_specification.html)
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/)
