# Wrapping a Resource

`EntityModel<T>` in Spring HATEOAS is used to wrap an object representing a resource along with its hypermedia links. Instead of returning a standalone DTO, a controller can return `EntityModel<OrderView>` with a `self` link, a link back to the collection, and links for currently available actions.

`EntityModel` is appropriate when a response represents a single specific resource. It helps separate the data a client reads from how the client navigates to the next resource or action. This is a core component when building hypermedia-enabled REST APIs with Spring HATEOAS.

## Objectives

After this lesson, you will be able to:

- Explain the role of `EntityModel<T>` in a hypermedia representation.
- Create an `EntityModel` from a DTO and attach one or more links.
- Generate URIs from controller mappings using `linkTo` and `methodOn`.
- Return `EntityModel` from a controller and produce a HAL representation.
- Use an assembler to separate resource conversion logic from the controller.
- Test the content and links of a single resource.

## Why wrap a resource?

Suppose an API returns order information in a traditional way:

```java
public record OrderView(long id, String status, long total) {
}

@GetMapping("/orders/{id}")
OrderView one(@PathVariable long id) {
    return orders.findById(id);
}
```

The client receives the order data, yet the response does not provide URIs to fetch the resource itself, return to the list, or perform the next action. The client may have to know in advance that the detail path is `/orders/{id}` and the cancellation path is `/orders/{id}/cancellation`.

With hypermedia, the server can return the data alongside links:

```json
{
  "id": 42,
  "status": "NEW",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "orders": {
      "href": "https://api.example.test/orders"
    },
    "cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

This is a HAL representation. The fields describing the order sit in the content section, while `_links` holds the navigation relations. The client reads the URI in `href` for the needed relation instead of constructing URIs from an ID and path conventions.

## What is `EntityModel<T>`?

`EntityModel<T>` is a Spring HATEOAS model type that extends `RepresentationModel` and holds a content object of type `T`. Here, the parameter `T` is the content type. In `RepresentationModel<T>`, the generic parameter is the model's self type to support fluent linking APIs with the proper return type; it is not the wrapped content type. You can think of `EntityModel` as consisting of two parts:

- **Content:** the resource data, typically a DTO or projection intended for the API.
- **Links:** a collection of links describing the resource and related navigation targets.

Minimal example:

```java
import org.springframework.hateoas.EntityModel;

OrderView order = new OrderView(42L, "NEW", 1_250_000L);

EntityModel<OrderView> model = EntityModel.of(order);
```

`EntityModel.of(content)` creates a model with the given content. Links can be passed when creating the model:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

EntityModel<OrderView> model = EntityModel.of(
    order,
    Link.of("https://api.example.test/orders/42", "self")
);
```

In a Spring MVC application, links should be created from controller mappings to avoid repeating URIs as raw strings. The `linkTo` and `methodOn` builders handle this.

## Creating links for `EntityModel`

Suppose you have a controller managing orders:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderLinkController {

    private final OrderService orders;

    OrderLinkController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        OrderView order = orders.findById(id);

        Link self = linkTo(methodOn(OrderLinkController.class).one(id))
            .withSelfRel();

        Link collection = linkTo(methodOn(OrderLinkController.class).all())
            .withRel("orders");

        return EntityModel.of(order, self, collection);
    }

    @GetMapping
    String all() {
        return "Order list";
    }
}
```

In this example, `methodOn(OrderLinkController.class).one(id)` describes the controller method to reference. `linkTo(...)` inspects the corresponding mapping metadata and builds the URI. `withSelfRel()` sets the standard `self` relation; `withRel("orders")` creates a custom `orders` relation.

`EntityModel.of(order, self, collection)` wraps the DTO along with the two links. If the mapping changes from `/orders/{id}` to another path, the URI is generated from the new mapping at runtime. Clients can still follow `self` and `orders` as long as the relation semantics remain stable.

### Common ways to create and add links

| API | Purpose |
|---|---|
| `EntityModel.of(content)` | Creates a model with content only |
| `EntityModel.of(content, links...)` | Creates a model with content and initial links |
| `model.add(link)` | Adds a link after the model is created |
| `linkTo(methodOn(...))` | Creates a builder from a controller method mapping |
| `withSelfRel()` | Attaches the standard `self` relation |
| `withRel("name")` | Attaches a relation with the specified name |

Example of adding links conditionally based on business rules:

```java
EntityModel<OrderView> model = EntityModel.of(order,
    linkTo(methodOn(OrderEntityController.class).one(order.id())).withSelfRel());

if (order.status().equals("NEW")) {
    model.add(linkTo(methodOn(OrderEntityController.class)
        .cancel(order.id())).withRel("cancel"));
}
```

The `cancel` link is advertised only when the order is in a cancellable state. Conditions must reflect business rules and access permissions. Receiving a link on the client does not replace server-side state and permission checks when the actual request is submitted.

## Returning `EntityModel` from a controller

A more complete example using a dedicated DTO and service:

```java
interface OrderService {
    OrderView findById(long id);
    void cancel(long id);
    boolean canCancel(long id);
}
```

The controller returns a model for an order and advertises the cancellation link if the operation is still available:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderEntityController {

    private final OrderService orders;

    OrderEntityController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        OrderView order = orders.findById(id);

        EntityModel<OrderView> model = EntityModel.of(
            order,
            linkTo(methodOn(OrderEntityController.class).one(id)).withSelfRel()
        );

        if (orders.canCancel(id)) {
            model.add(linkTo(methodOn(OrderEntityController.class).cancel(id))
                .withRel("cancel"));
        }

        return model;
    }

    @PostMapping("/{id}/cancellation")
    void cancel(@PathVariable long id) {
        orders.cancel(id);
    }
}
```

The service is responsible for deciding whether an order can be cancelled and re-validating that condition when handling `cancel`. In applications with authorization, the condition for advertising links must also account for the current user. You can return a response containing the updated representation after the operation instead of `void`, depending on the API contract.

### Describing additional operations with affordances

A standard `Link` provides a URI and a relation. When clients also need to know the HTTP method or input payload for an action, you can attach an affordance to a link. For example, the `self` link can advertise an affordance for the cancel operation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

Link self = linkTo(methodOn(OrderEntityController.class).one(id))
    .withSelfRel()
    .andAffordance(afford(methodOn(OrderEntityController.class).cancel(id)));

return EntityModel.of(order, self);
```

Affordances are inferred from controller mappings. For clients to receive detailed action descriptions, the application needs to serialize using a media type that supports affordances, such as HAL-FORMS. Standard HAL JSON only includes `_links` and `href`; the mere presence of a link does not describe the full request body schema.

## Extracting model creation with an assembler

When a controller has multiple endpoints returning the same resource type, duplicating DTO mapping and link construction makes code harder to maintain. Spring HATEOAS provides `RepresentationModelAssembler` to encapsulate the logic for converting a domain object into a model.

```java
import java.util.List;

record OrderAggregate(long id, String status, long total) {
    boolean canCancel() {
        return status.equals("NEW") || status.equals("PROCESSING");
    }
}

record OrderRepresentation(long id, String status, long total) {
    static OrderRepresentation from(OrderAggregate order) {
        return new OrderRepresentation(order.id(), order.status(), order.total());
    }
}

interface OrderQueryService {
    OrderAggregate getOrder(long id);
    List<OrderAggregate> findAll();
    OrderAggregate cancel(long id);
}
```

The assembler variant below uses `OrderAggregate` and `OrderRepresentation` to clearly represent the domain object and DTO specific to this example.

```java
import java.util.List;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderAggregate, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(OrderAggregate order) {
        EntityModel<OrderRepresentation> model = EntityModel.of(
            OrderRepresentation.from(order),
            linkTo(methodOn(AssembledOrderController.class).one(order.id())).withSelfRel()
        );

        model.add(linkTo(methodOn(AssembledOrderController.class).all())
            .withRel("orders"));

        if (order.canCancel()) {
            model.add(linkTo(methodOn(AssembledOrderController.class).cancel(order.id()))
                .withRel("cancel"));
        }

        return model;
    }
}
```

In this example, `OrderAggregate` is the domain object type and `OrderRepresentation` is the published DTO. The `OrderRepresentation.from(order)` method converts the domain object to the DTO. The assembler is responsible for adding `self`, `orders`, and `cancel` according to resource state.

The controller can use the assembler as follows:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class AssembledOrderController {

    private final OrderQueryService orders;
    private final OrderModelAssembler assembler;

    AssembledOrderController(OrderQueryService orders, OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable long id) {
        return assembler.toModel(orders.getOrder(id));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(orders.findAll());
    }

    @PostMapping("/{id}/cancellation")
    EntityModel<OrderRepresentation> cancel(@PathVariable long id) {
        return assembler.toModel(orders.cancel(id));
    }
}
```

This illustrates how to use an assembler; `OrderQueryService` provides `getOrder`, `findAll`, and `cancel`. `toCollectionModel` is a convenience method provided by `RepresentationModelAssembler` to convert a collection of domain objects into a collection model.

## `EntityModel` and other model types

Spring HATEOAS provides multiple model types because a response can represent a single resource, a collection, or a customized representation.

| Model type | When to use | Example |
|---|---|---|
| `EntityModel<T>` | A single resource with links | Details of order 42 |
| `CollectionModel<T>` | A collection of models or resources | List of orders |
| `RepresentationModel<T>` | Base class for defining a custom representation with links; `T` is the self type | A view aggregating multiple data sections |
| `PagedModel<T>` | A collection with pagination metadata | Page 2 of the order list |

Do not wrap a list inside an `EntityModel` merely because you want to add links. For collections, use `CollectionModel` or the corresponding paged type so the response structure reflects the intended semantics. If you need custom aggregated fields outside a single content object, you can create a class extending `RepresentationModel`.

## HAL representation

When an application uses Spring Boot and `spring-boot-starter-hateoas`, Spring HATEOAS integrates with message converters to serialize models according to hypermedia media types. A client can request HAL using a header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

Sample response:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
```

```json
{
  "id": 42,
  "status": "NEW",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "orders": {
      "href": "https://api.example.test/orders"
    },
    "cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

The links are serialized into `_links`. `self` identifies the current representation, `orders` navigates back to the collection, and `cancel` describes an available action. Custom relations such as `orders` and `cancel` should be documented or identified by URI relations so clients understand their stable semantics.

`EntityModel` only provides the wrapper structure for content and links. It does not decide business rules, grant permissions, or guarantee that all links are valid on its own. The controller or assembler must add the appropriate links based on application data and policy.

## Testing `EntityModel` with MockMvc

Endpoint tests should verify the media type, content, and important relations:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderEntityController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void returnsOrderAsHalEntityModel() throws Exception {
        given(orders.findById(42L))
            .willReturn(new OrderView(42L, "NEW", 1_250_000L));
        given(orders.canCancel(42L)).willReturn(true);

        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$.status").value("NEW"))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.orders.href").exists())
            .andExpect(jsonPath("$._links.cancel.href").exists());
    }
}
```

This test example uses the controller version that creates `EntityModel` directly and a service with `findById` and `canCancel` methods. If the controller uses an assembler, the test slice must import the assembler and mock the dependencies that the assembler uses. You can add a test for the non-cancellable case to verify that `_links.cancel` does not appear.

An integration client test should read `href` from `_links.self` or `_links.cancel` in the response and then call that URI. Such tests verify that the client can navigate according to the hypermedia contract rather than merely verifying a hardcoded path.

## Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Returning a plain DTO when clients need navigation | Clients must know follow-up URIs upfront | Return `EntityModel<T>` with appropriate relations |
| Putting an entire persistence entity into content | Risk of exposing internal fields and coupling to storage layout | Convert to a DTO or projection |
| Concatenating URI strings manually | Mapping changes can break links | Use `linkTo` and `methodOn` |
| Wrapping a list in `EntityModel` | The response type does not express collection semantics properly | Use `CollectionModel` or `PagedModel` |
| Advertising action links unconditionally | Clients see operations invalid for current state or permissions | Check business rules and policies before adding links |
| Assuming having a link guarantees request success | State or permissions may change before the request arrives | Re-validate on the server in the business layer |
| Renaming relations arbitrarily | Clients fail to find the relations they depend on | Keep relations stable and manage contract changes |

## Key takeaways

`EntityModel<T>` wraps a content object alongside hypermedia links to represent a single resource. Use `EntityModel.of(...)` to create a model, `add(...)` to add links, and `linkTo(methodOn(...))` to generate URIs from controller mappings. In applications with multiple endpoints, `RepresentationModelAssembler` helps centralize the logic for converting domain objects into representations. When serialized to HAL, content sits in the JSON body and relations are placed under `_links`, enabling clients to discover related resources and next actions per the API contract.
