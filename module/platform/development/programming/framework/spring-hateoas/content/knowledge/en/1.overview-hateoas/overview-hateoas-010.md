# Core Terminology

Spring HATEOAS helps a REST API return resources alongside hypermedia links so clients can discover related resources and the next steps offered by the API. To design and interpret this style of API, it is essential to clearly distinguish resources, representations, links, link relations, affordances, and the model classes provided by Spring HATEOAS.

## HATEOAS and hypermedia

**HATEOAS** stands for *Hypermedia As The Engine Of Application State*. It is a REST constraint in which clients navigate an application using hypermedia controls embedded in representations returned by the server. Rather than constructing every URL from path conventions, clients read links in the response and pick the link matching their state and goal.

**Hypermedia** is content that combines data with navigable references, such as links to other resources or descriptions of an action. A simple response containing only `id`, `status`, and `total` can tell the client information about an order. When the response also includes `self`, `customer`, `payment`, or `cancel` links, it provides additional paths the client can discover.

HATEOAS does not mean the client needs to know nothing about the API. The client still needs to understand the meaning of the data and the link relations published by the API. The difference is that the client relies on meaningful relations and links supplied by the server, instead of hardcoding dependence on internal URL structures.

## Resources, entities, and representations

**Resource** is a concept exposed by the API, such as an order, a customer, or a list of orders. Resources are identified via URIs and can be retrieved or modified through appropriate HTTP methods.

**Entity/domain object** is an object in the application's business model. For instance, `Order` may hold an order code, status, total amount, and business rules. This object does not necessarily have to be returned verbatim to clients.

**Representation** is the concrete data format sent or received by the server when exchanging information about a resource. A single resource can have multiple representations depending on media type and client needs. With Spring HATEOAS, a representation typically combines business data with hypermedia metadata such as links.

Distinguishing these three concepts avoids conflating the entity layer with the HTTP contract. An application can keep its business model intact while changing how it is represented, adding links, or serving a different media type without forcing clients to know the internal structure of entities.

## Links and link relations

**Link** is a hypermedia reference placed within a representation. A link typically has the following components:

- `href`: the target URI to which the client can navigate. The URI may be absolute or relative according to the media type's rules.
- `rel` (*relation*): the relation name describing the link's meaning—that is, what kind of resource or next step the link leads to.
- Optional attributes such as `title`, `type`, or `templated`: provide extra information about the link. Specific meanings and serialization depend on the hypermedia format.

For example, `self` usually points to the current resource itself; `next` and `prev` are commonly used for page navigation; `orders` can indicate a link to the order collection. `self` is a widely used standardized relation. Domain relations such as `cancel` or `payment` can be defined by the API; when interoperability across multiple systems is needed, publish stable relation definitions, such as via a documentation URI.

`href` specifies the destination, whereas `rel` specifies the meaning of the path. Clients should rely on `rel` to locate the needed link rather than parsing URL strings to guess semantics. Relation names are part of the API contract: renaming a relation or changing its meaning can break clients even if the path remains reachable.

## Affordances: describing available actions

**Affordance** describes an interaction supported by a resource, such as canceling an order, updating a shipping address, or submitting a payment. A regular link indicates where one can navigate. An affordance adds information about how to interact, such as the HTTP method and input payload required by the action, depending on the hypermedia format used.

This is especially useful when actions depend on state. A pending order may offer the `cancel` action; a shipped order may no longer offer that action. Clients observe currently available controls to decide the next step rather than duplicating all state transition rules themselves.

In Spring HATEOAS, affordances can be attached to a `Link`. The example below illustrates linking to an order while also describing the controller method used to cancel the order:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link cancelLink = linkTo(methodOn(OrderController.class).one(orderId))
    .withSelfRel()
    .andAffordance(afford(methodOn(OrderController.class).cancel(orderId)));
```

The example assumes `OrderController` has `one` and `cancel` methods mapped with Spring MVC. The response format must support the affordance representation chosen by the application. Simply adding a link with `rel="cancel"` does not automatically describe the HTTP method or request body structure.

Affordances also do not replace authentication or authorization. The server must still check the caller, operation permissions, and business state at the moment a request arrives; the appearance of an action in a response is not a security mechanism.

## Model classes in Spring HATEOAS

Spring HATEOAS provides classes to build link-enabled representations without constructing hypermedia JSON structures by hand.

| Type | Role |
| --- | --- |
| `RepresentationModel<T>` | Base class for a representation that can attach `Link` instances. |
| `EntityModel<T>` | Wraps a content object, typically an entity or DTO, along with its links. |
| `CollectionModel<T>` | Represents a collection of models and can attach collection-level links. |
| `PagedModel<T>` | Represents a collection with pagination metadata and page navigation. |
| `RepresentationModelAssembler<T, D>` | Converts a source object into a target representation, centralizing data mapping and link building. |
| `Link` | Object modeling a hypermedia link. |

For instance, `EntityModel<Order>` can hold data for a single order along with `self` and `orders` links. `CollectionModel<EntityModel<Order>>` can hold multiple order models and a link to the collection itself. When using `PagedModel`, clients can additionally receive pagination metadata and page navigation links.

These classes are server-side Java models. When returned via Spring MVC, message converters and hypermedia configuration serialize them into the target media type. Therefore, do not assume every JSON structure looks identical regardless of media type.

## Creating links from controllers

`WebMvcLinkBuilder` provides functions to build URIs from controller mappings. `linkTo(...)` identifies the target controller or method; `methodOn(...)` creates a simulated invocation so Spring HATEOAS can inspect the mapping and path parameters. This simulated call does not execute the controller method's business logic.

The condensed example below illustrates a detail endpoint and a collection endpoint:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository repository;

    OrderController(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable Long id) {
        Order order = repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }

    @GetMapping
    CollectionModel<EntityModel<Order>> all() {
        List<EntityModel<Order>> orders = repository.findAll().stream()
            .map(order -> EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(order.getId()))
                    .withSelfRel()))
            .collect(Collectors.toList());

        return CollectionModel.of(orders,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

`Order`, `OrderRepository`, and `OrderNotFoundException` are illustrative application types that must be defined in an actual project. The detail endpoint returns `EntityModel<Order>` with two relations; the collection endpoint returns `CollectionModel` containing order models. Building links from mappings avoids manual URI string concatenation and keeps links synchronized when controller mappings change.

In larger applications, model-building logic can be moved into an assembler:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());
    }
}
```

Controllers can call `assembler.toModel(order)` for a single object and `assembler.toCollectionModel(orders)` for a collection. This organization lets endpoints share representation rules instead of having each controller build links in a different style.

## HAL and response structure

**HAL** (*Hypertext Application Language*) is a popular hypermedia representation format. In HAL JSON, links reside under `_links`; embedded child resources can reside under `_embedded`. Illustrative example:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

In this example, `id`, `status`, and `total` are the order's data; `_links` is the navigation section. The names `self` and `orders` are the link relations. Clients can read the `orders` link without having to construct the collection URI themselves.

With Spring Boot, the `spring-boot-starter-hateoas` dependency provides integration between Spring HATEOAS and Spring MVC along with hypermedia serialization configuration. HAL JSON is typically exchanged using the `application/hal+json` media type. Client and server must agree on the media type via content negotiation; HAL structure should not be confused with arbitrary JSON that merely has a `_links` field.

HAL focuses on representing links and embedded resources. When forms or input payloads for operations need to be described, consider an affordance-supporting format such as HAL-FORMS. Choosing a media type affects how clients parse metadata and is therefore part of the API contract.

## Related terminology in API design

- **Self link**: the `self` link pointing to the current resource or representation. It helps clients re-fetch the resource using the URI published by the server.
- **Collection resource**: a collection resource, such as `/orders`, that can provide links to individual items or to pages.
- **Embedded resource**: a resource embedded inside another representation, commonly used to reduce round trips when related data must be read together.
- **Templated link**: a link containing a URI template with variables to substitute, such as a parameterized search path. Clients must understand the media type's template rules before expanding it.
- **Media type**: an identifier for the format and semantics of a representation, such as `application/hal+json`. The media type tells clients how to interpret data and hypermedia.
- **Assembler**: a component that maps a domain object or DTO into an HTTP model, including exposed data and required links.

These terms complement one another: a resource is the concept exposed by the API; a representation is how the resource is exchanged; models and assemblers help construct representations in the application; links and relations support navigation; affordances describe interactions; and media types govern how clients interpret all of that content.

## Why does this terminology matter for API evolution?

Suppose an API initially hosts orders at `/orders/{id}`. Later, the server changes its internal layout or moves to a different path. If clients always look up the `self` relation to obtain the detail URI, the server can update `href` without forcing clients to rebuild URLs. Similarly, clients look up the `next` relation to advance to the next page rather than computing pagination paths themselves.

Evolvability is achieved only when the contract is maintained with discipline. The server must keep relation semantics stable, roll out compatible changes, and remove links only when clients have a strategy to handle it. Clients must handle cases where a relation is absent, since an action may be unavailable in the current state or under current permissions. Changes to relation names, data structures, media types, or affordance semantics can all affect compatibility.

When reading or designing a Spring HATEOAS response, verify: which resource this payload represents; where the `self` link is; what each `rel` means; how collections and pagination are navigated; which actions are described via affordances; and which media type governs the response structure. Answering those questions lays the groundwork for building REST APIs with stronger discoverability and evolvability.
