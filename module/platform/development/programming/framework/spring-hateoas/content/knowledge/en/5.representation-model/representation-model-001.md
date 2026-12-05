# Role of RepresentationModel

In a hypermedia-enabled REST API, a response needs to represent both resource data and the links that allow the client to continue navigating. Spring HATEOAS provides `RepresentationModel` as the base class for such representation models. This class manages the collection of links and provides an API to add, query, or remove links; the subclass decides which business data appears in the response body.

`RepresentationModel` belongs to the `org.springframework.hateoas` package. It is not a JPA entity, repository, or controller. Its role lies at the HTTP boundary: transforming application data into a representation that can carry hypermedia links. As a result, the domain model can stay focused on business logic, while the representation model is responsible for the structure the client sees.

After this lesson, you will be able to:

- Explain the responsibility of `RepresentationModel` in the Spring HATEOAS architecture.
- Understand the self-referential generic parameter and the benefits of a fluent API.
- Create a custom representation model by extending `RepresentationModel`.
- Add, inspect, and remove links by relation.
- Choose between `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel`.
- Return the model from a controller and understand how it is serialized into HAL.

## 1. Where does RepresentationModel sit in the architecture?

An endpoint typically retrieves data from a service or repository, then constructs an HTTP response. In standard REST, a controller might return an entity or DTO. When hypermedia is needed, the application creates a representation model with links before returning the result:

```mermaid
flowchart LR
    A[Repository / Service] --> B[Domain object]
    B --> C[Representation mapping]
    C --> D[RepresentationModel]
    D --> E[Links: self, orders, cancel]
    D --> F[HTTP message converter]
    E --> F
    F --> G[HAL JSON response]
```

Each part has a distinct responsibility:

| Component | Responsibility |
|---|---|
| Entity or domain object | Holds the application's data and business rules. |
| DTO or representation class | Selects the data exposed in the API and how fields are named. |
| `RepresentationModel` | Provides the ability to attach hypermedia links to the representation. |
| `Link` | Describes a relation and target URI, along with related metadata if any. |
| Controller | Coordinates requests and returns the representation model over HTTP. |
| HAL or other hypermedia format | Defines how the model and links are serialized on the wire. |

The key point is that `RepresentationModel` manages links, while the specific data is provided by a subclass or wrapper type. The base class itself does not know which resource is being represented and does not automatically discover endpoints to build URLs. The application must construct the appropriate `Link` instances and attach them to the model.

## 2. Structure and self-referential generic

The general declaration of the class has the form:

```java
public abstract class RepresentationModel<T extends RepresentationModel<T>> {
    // Manages Links attached to the representation
}
```

The parameter `T` is bounded to a type extending `RepresentationModel<T>`. This is the *self-referential generic* pattern. When creating a custom class, you pass that class itself as the type argument:

```java
public class OrderRepresentation
        extends RepresentationModel<OrderRepresentation> {
    // Data fields of the order representation
}
```

Thanks to the self-referential type, methods that add or remove links can return the concrete model type. For example, when `add(...)` is called on `OrderRepresentation`, the return type remains `OrderRepresentation`; calling code can continue using the subclass API without casting from `RepresentationModel<?>`.

This design supports a fluent API. It allows model classes to chain operations:

```java
import java.math.BigDecimal;
import org.springframework.hateoas.Link;

Link selfLink = Link.of("https://api.example.com/orders/42").withSelfRel();
Link ordersLink = Link.of("https://api.example.com/orders").withRel("orders");

OrderRepresentation representation = new OrderRepresentation(
        42L, "PENDING", new BigDecimal("125000"));

representation
        .add(selfLink)
        .add(ordersLink);
```

`RepresentationModel` is an abstract class. Typically you use one of two approaches: create a subclass to control the representation data, or use built-in classes like `EntityModel<T>` to wrap an existing object.

## 3. Creating a custom representation class

Suppose an order management system has `Order` data with an id, status, and total amount. You can create a representation class extending `RepresentationModel`:

```java
import java.math.BigDecimal;

import org.springframework.hateoas.RepresentationModel;

public class OrderRepresentation
        extends RepresentationModel<OrderRepresentation> {

    private final Long id;
    private final String status;
    private final BigDecimal total;

    public OrderRepresentation(Long id, String status, BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public Long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

This class has two groups of content:

- The `id`, `status`, and `total` fields describe the exposed order data.
- The links inherited from `RepresentationModel` describe where the client can navigate or what action to take next.

There is no need to declare a `List<Link>` field yourself or write getters/setters to manage links. The base class already provides this mechanism. When an appropriate hypermedia serializer is configured, the links are placed into the link structure of the chosen format.

A representation class can also contain computed data or data aggregated from multiple sources. For example, `displayStatus` can be a user-friendly label, while `total` comes from a service calculation. By separating the representation class, the API does not have to expose every attribute of the entity as-is.

## 4. Adding links to the model

`RepresentationModel` provides the `add(...)` method to attach one or more `Link` instances. Applications commonly build links with `WebMvcLinkBuilder` so that links stay aligned with controller mappings.

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.math.BigDecimal;

Long orderId = 42L;
BigDecimal total = new BigDecimal("125000");

Link selfLink = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();

Link ordersLink = linkTo(methodOn(OrderController.class).all())
        .withRel("orders");

OrderRepresentation model = new OrderRepresentation(orderId, "PENDING", total);
model.add(selfLink, ordersLink);
```

`withSelfRel()` creates a `self` relation, which is the link to the resource currently being represented. `withRel("orders")` creates a relation named `orders`, typically used to navigate to the collection of orders. Relation strings must carry stable meaning within the API contract.

A controller can build the model and return it directly:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import java.util.List;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public OrderRepresentation one(@PathVariable Long id) {
        Order order = orderService.findById(id);
        OrderRepresentation model = new OrderRepresentation(
                order.getId(), order.getStatus(), order.getTotal());

        model.add(linkTo(methodOn(OrderController.class).one(id)).withSelfRel());
        model.add(linkTo(methodOn(OrderController.class).all()).withRel("orders"));

        if ("PENDING".equals(order.getStatus())) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }

    @GetMapping
    public CollectionModel<EntityModel<Order>> all() {
        List<EntityModel<Order>> items = orderService.findAll().stream()
                .map(order -> EntityModel.of(order,
                        linkTo(methodOn(OrderController.class).one(order.getId()))
                                .withSelfRel()))
                .toList();

        return CollectionModel.of(items,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable Long id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

This example illustrates the boundary between the controller and the representation; `OrderService` is an application component providing the corresponding `findById`, `findAll`, and `cancel` methods.

The `cancel` link is added only when the order status is `PENDING`. The client can inspect this relation to decide whether to display the cancel action. The server must still validate state and access permissions when receiving a request, because the presence of a link is not a security mechanism.

## 5. Reading and modifying the link collection

Beyond `add`, `RepresentationModel` provides operations to query or modify links. Some commonly used methods:

| Method | Meaning |
|---|---|
| `add(Link...)` | Adds one or more links to the model. |
| `add(Iterable<Link>)` | Adds links from an iterable collection. |
| `getLinks()` | Retrieves the current collection of links as `Links`. |
| `getLink(String rel)` | Looks up a link by relation; returns `Optional<Link>`. |
| `hasLink(String rel)` | Checks whether the model has a link with the given relation. |
| `hasLinks()` | Checks whether the model has at least one link. |
| `removeLinks(String rel)` | Removes links matching the relation. |
| `removeLinks()` | Removes all links from the model. |

Example of checking capability and handling links:

```java
if (model.hasLink("cancel")) {
    model.getLink("cancel").ifPresent(link -> {
        // Can log or process the cancellation operation URI.
        System.out.println(link.getHref());
    });
}

// When rebuilding relations according to the new state:
model.removeLinks("cancel");
```

`getLinks()` is useful when you need to iterate over or transform the entire collection. For business logic, prefer checking by relation rather than relying on the position of a link in the list. Link order is not a client navigation contract; the relation name is the semantic key.

When links need to be added conditionally, you can check the condition before calling `add`, as in the `cancel` example above. This keeps the representation aligned with the current business state and avoids advertising actions that the application does not support at the time the response is created.

## 6. RepresentationModel and built-in model classes

Spring HATEOAS builds several common model types on top of `RepresentationModel`:

```mermaid
classDiagram
    class RepresentationModel~T~ {
      +add(Link...)
      +getLinks()
      +getLink(rel)
      +hasLink(rel)
      +removeLinks(rel)
    }
    class EntityModel~T~ {
      +getContent()
    }
    class CollectionModel~T~ {
      +getContent()
    }
    class PagedModel~T~ {
      +getMetadata()
    }
    RepresentationModel <|-- EntityModel
    RepresentationModel <|-- CollectionModel
    CollectionModel <|-- PagedModel
```

| Type | When to use? | Relationship to `RepresentationModel` |
|---|---|---|
| `RepresentationModel<T>` | Need a custom representation class with application-defined data and links. | Abstract base class. |
| `EntityModel<T>` | Want to wrap an existing object and attach links without creating a subclass. | Single-resource model. |
| `CollectionModel<T>` | Want to represent a collection of element models and collection-level links. | Collection model. |
| `PagedModel<T>` | Want to represent a collection with page metadata and pagination links. | Extends collection model. |

`EntityModel` example:

```java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<Order> model = EntityModel.of(
        order,
        linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel(),
        linkTo(methodOn(OrderController.class).all()).withRel("orders")
);
```

`CollectionModel` example:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

CollectionModel<EntityModel<Order>> collection = CollectionModel.of(
        orderModels,
        linkTo(methodOn(OrderController.class).all()).withSelfRel()
);
```

Choose the simplest type that satisfies the API structure. If you only need to wrap an entity and add links, `EntityModel` is usually concise. If you need curated API fields, field names different from the domain, or custom presentation logic, extending `RepresentationModel` establishes a clear boundary. For collections and pages, use the corresponding types to keep metadata and links at the right level.

## 7. Link relations and HAL representation

`RepresentationModel` stores `Link` objects, where each link describes a relation (`rel`) and target URI (`href`). For example:

```java
Link self = Link.of("https://api.example.com/orders/42").withSelfRel();
Link orders = Link.of("https://api.example.com/orders").withRel("orders");
model.add(self, orders);
```

For Spring MVC endpoints, `linkTo(methodOn(...))` is generally preferable to hardcoding URIs because it derives links from mappings. `Link.of(...)` remains useful when the target is a URI outside the application or obtained from another source.

When the application negotiates HAL JSON, an `OrderRepresentation` may be serialized as:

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
    },
    "cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    }
  }
}
```

In HAL, `_links` is the container for links. The client looks up `cancel` by relation instead of constructing the `/orders/{id}/cancellation` URI itself. If the state changes and the server omits the `cancel` link, the client understands that the operation is currently unavailable. When representing a link to another resource, name the relation with semantics that clients can understand and keep stable.

A relation can appear multiple times if the representation has multiple links with the same relation. HAL can serialize this case as an array of links. Therefore, clients should handle relations according to the media type rules and not assume every relation always has only a single URI.

`RepresentationModel` does not force the application to use HAL. The final format depends on the configured converters and media types. HAL is typically selected via `Accept: application/hal+json`; if the API supports another hypermedia format, the corresponding serializer determines how links are represented.

## 8. Link metadata and affordances

A basic link contains a relation and a URI. Spring HATEOAS also supports metadata describing the link, such as title, media type, language, or profile. This metadata can help clients understand the purpose and how to handle the target.

```java
Link help = Link.of("https://api.example.com/docs/orders")
        .withRel("help")
        .withTitle("Order guide")
        .withType("text/html");

model.add(help);
```

In addition to link metadata, Spring HATEOAS supports affordances to describe actions associated with a resource, such as the HTTP method or input payload for the operation. `RepresentationModel` holds the links to which affordances can be attached; affordance creation is based on controller mappings and rendered according to a hypermedia format that supports them.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class).cancel(orderId)));

model.add(self);
```

The snippet illustrates how to attach an action description to the `self` link. In a real application, only add an affordance when the operation is available and configure a media type that supports serializing affordances. Plain HAL JSON mainly represents `_links`; if clients need action forms, consider HAL-FORMS and test form metadata against the contract.

Affordances do not invoke endpoints and do not replace security checks. The server must still authenticate users, check authorization, validate state, and validate input when the actual request arrives.

## 9. Organizing model creation with assemblers and processors

When multiple endpoints need to represent the same type of resource, avoid duplicating field mapping and link creation across every controller. `RepresentationModelAssembler<T, D>` converts a domain object `T` into a representation model `D`. An assembler is usually the right place to build a custom `RepresentationModel` or an `EntityModel`.

```java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderAssembler
        implements RepresentationModelAssembler<Order, OrderRepresentation> {

    @Override
    public OrderRepresentation toModel(Order order) {
        OrderRepresentation model = new OrderRepresentation(
                order.getId(), order.getStatus(), order.getTotal());

        model.add(linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());

        if ("PENDING".equals(order.getStatus())) {
            model.add(linkTo(methodOn(OrderController.class).cancel(order.getId()))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

If you need to add shared links after the model has been constructed, `RepresentationModelProcessor<T>` can process models of type `T` before they are returned. For example, a processor can add a common help link to every `OrderRepresentation`. Use processors for cross-cutting rules; keep state-dependent links for individual entities inside the assembler or model builder to avoid scattering business logic.

## 10. What RepresentationModel does not handle

`RepresentationModel` solves attaching links to a representation. It does not replace other application responsibilities:

- **Does not query data:** repositories or services still fetch entities and perform business calculations.
- **Does not auto-generate links from field names:** the application or assembler must define relations and URIs.
- **Does not enforce access permissions:** hiding a link does not prevent a client from calling a known URI.
- **Does not define the entire HTTP contract:** controllers still determine status codes, headers, request mappings, and error handling.
- **Does not choose every format automatically:** converters, hypermedia configuration, and content negotiation decide how serialization works.
- **Does not replace DTOs/domain models:** it adds hypermedia capability to the representation layer, and is not the place for core business rules.

Maintaining this boundary keeps the codebase manageable. Domain objects can be used in services and persistence; representation classes can evolve with API needs without forcing database schema changes.

## 11. Common mistakes and how to handle them

| Mistake | Consequence | How to handle |
|---|---|---|
| Making a JPA entity extend `RepresentationModel` | The domain layer depends directly on web and hypermedia libraries. | Create a separate representation class or wrap with `EntityModel`. |
| Forgetting the self-referential generic parameter | Fluent API calls may return the parent type or fail generic bounds. | Use `extends RepresentationModel<ConcreteRepresentation>`. |
| Assuming extending the base class auto-generates links | Responses contain data but are missing `_links`. | Explicitly add `Link` instances via an assembler or controller. |
| Using hardcoded URLs across all models | Mapping changes can make links stale. | Use `linkTo(methodOn(...))` for internal endpoints. |
| Clients relying on link ordering | Behavior can break when links are added or reordered. | Look up links by relation. |
| Using links as an authorization mechanism | Direct requests can still reach the endpoint. | Validate permissions and state on the server. |
| Using the base class for collections or pages | Loses element structure or dedicated page metadata. | Choose `CollectionModel` or `PagedModel`. |

## 12. Workflow for building a RepresentationModel

When designing a new hypermedia representation, you can follow this sequence:

1. Identify which business data is exposed in the response.
2. Choose `EntityModel` if you only need to wrap an object; create a `RepresentationModel` subclass if you need a dedicated DTO and custom structure.
3. Declare the self-referential generic using the concrete representation type itself.
4. Identify the required relations such as `self`, `orders`, `cancel` and the meaning of each relation.
5. Build links from controller mappings using `linkTo(methodOn(...))`, or use an external URI when there is an appropriate reason.
6. Add links based on state and business capabilities; use an assembler to reuse model-building rules.
7. Return the model from the controller and test the data, relations, media type, and states with/without links.

`RepresentationModel` is the common foundation for Spring HATEOAS to attach hypermedia to API data. When used in its proper role, an application can design representations independently of entities, define links by business meaning, and let clients discover resources through relations rather than depending on hardcoded URL structures.

## References

- [Spring HATEOAS – Representation Models](https://docs.spring.io/spring-hateoas/reference/server/representation-models.html)
- [Spring HATEOAS – Building links](https://docs.spring.io/spring-hateoas/reference/server/links.html)
- [Spring HATEOAS – Hypermedia representations and HAL](https://docs.spring.io/spring-hateoas/reference/mediatypes.html)
