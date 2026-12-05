# Spring HATEOAS Programming Model

Spring HATEOAS structures hypermedia-enabled REST API development around one core idea: a controller returns a **representation model** that carries both the published data and links describing how to discover related resources and next operations. The library provides model types, link objects, tools to generate URLs from Spring MVC mappings, and a mechanism to convert domain objects into API representations.

When implementing this, you should separate three responsibilities: domain objects describe business logic; representation models describe the public API data; and assemblers convert domain objects into representation models and attach appropriate links. This organization keeps controllers concise and keeps link-creation rules consistent across endpoints.

## 1. Setup and Foundational Classes

For a Spring Boot MVC application, the commonly used dependency is:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

The starter integrates Spring HATEOAS with the Spring Boot ecosystem and Jackson to serialize hypermedia models. If not using Spring Boot, an application can declare the `org.springframework.hateoas:spring-hateoas` dependency directly and configure hypermedia support according to its setup.

The main types of the programming model include:

| Type | Role |
|---|---|
| `RepresentationModel<T>` | Base class for representation models that can hold links |
| `EntityModel<T>` | Wraps a data object together with links |
| `CollectionModel<T>` | Represents a collection of elements and collection-level links |
| `PagedModel<T>` | Represents a collection with pagination metadata |
| `Link` | Represents a hypermedia link |
| `LinkRelation` | Identifies the meaning of a link, commonly referred to as a relation or `rel` |
| `RepresentationModelAssembler` | Converts a domain object into a representation model |

These classes belong to the HTTP representation layer. They do not replace the application's entities, aggregates, or repositories. A domain object can hold internal rules and state; a representation model should expose only the fields permitted by the API contract for clients to see.

## 2. Choosing the Right Representation Model Type

### RepresentationModel

When you want to create a dedicated representation type with data fields and links, extend `RepresentationModel`:

```java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

import java.math.BigDecimal;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final Long id;
    private final String status;
    private final BigDecimal total;

    public OrderModel(Long id, String status, BigDecimal total) {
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

The generic parameter `OrderModel` represents the model's own type, allowing base-class methods to return the concrete type when adding or modifying links. Getters allow Jackson to serialize the model's public properties.

The `@Relation` annotation defines the relation names used when representing items in a hypermedia collection. In the example, each item has the relation `order`, and the embedded collection has the relation `orders`. Explicit relation naming helps clients interpret items inside `_embedded`.

### EntityModel

If the data already has a suitable DTO and you do not need to create a subclass of `RepresentationModel`, you can wrap the DTO with `EntityModel`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;

OrderSummary summary = new OrderSummary(order.getId(), order.getStatus());

EntityModel<OrderSummary> model = EntityModel.of(
    summary,
    linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel()
);
```

`EntityModel<T>` is a representation model containing a single content object and a set of links. It is a concise option for simple resources. When an API needs more presentation rules, fields, or custom link logic, a subclass of `RepresentationModel` is often easier to organize.

### CollectionModel and PagedModel

`CollectionModel<T>` is used for a collection of resources. It can contain representation models along with collection-level links, such as a `self` link or a navigation link to a related resource.

`PagedModel<T>` extends this concept with pagination metadata such as page size, current page number, total elements, and total pages. When using Spring Data, `PagedResourcesAssembler` can convert a `Page<T>` into a `PagedModel<D>` via a resource assembler. This enables `first`, `prev`, `self`, `next`, and `last` links to be generated according to the pagination state.

Choose the type based on the shape of the returned data: `EntityModel` for a single content item, `CollectionModel` for a collection, `PagedModel` for a paginated collection, or a `RepresentationModel` subclass when a dedicated representation model needs to be defined.

## 3. Links and Link Relations

A `Link` consists of a target URI and a relation describing the link's meaning. The URI answers the question "where to go"; the relation answers the question "what does this link represent".

Spring HATEOAS provides standard relations through `IanaLinkRelations`, such as:

- `SELF`: link to the resource itself.
- `COLLECTION`: link to the collection containing the resource.
- `NEXT`, `PREV`, `FIRST`, `LAST`: pagination navigation.
- `RELATED`: link to a related resource.

Example creating a link:

```java
Link self = Link.of("/orders/42", IanaLinkRelations.SELF);
```

For custom business relations, the API must define stable semantics and document them so clients can process them. With HAL, extension relations are commonly represented using relation URIs or CURIEs. For example:

```java
private static final String CANCEL_REL =
    "https://api.example.com/rels/cancel";

model.add(
    linkTo(methodOn(OrderController.class).cancel(order.getId()))
        .withRel(CANCEL_REL)
);
```

Clients understand the `cancel` relation based on the API documentation and the returned URI. Arbitrary relation names should not be treated as keywords with universal meaning for every client.

A link can carry additional metadata such as title, media type, language, or name. Spring HATEOAS provides methods like `withTitle`, `withType`, `withHreflang`, and `withName` to attach appropriate metadata. Only add metadata when clients need it and the API contract defines its meaning.

## 4. Creating Links from Controller Mappings

Links can be instantiated directly from a URI, but concatenating path strings manually easily causes link-building code to drift from actual mappings. With Spring MVC, `WebMvcLinkBuilder` creates links from controllers and handler methods:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
```

- `linkTo(...)` creates a link builder from mapping metadata.
- `methodOn(...)` creates a reference to the controller method so Spring HATEOAS can read the mapping and path parameters.
- `withSelfRel()` attaches the standard `self` relation.

This style keeps URL generation close to endpoint declarations. When mappings change, links built from controller methods follow the new mapping after the application is recompiled and restarted.

Required parameters for the mapping, such as path IDs, must be passed into the `methodOn` call. For endpoints with query parameters, ensure the values and link-building rules accurately reflect the search or filter contract published by the controller.

## 5. Separating Representation Creation Logic with RepresentationModelAssembler

If every controller builds DTOs and attaches links on its own, that logic is easily duplicated. `RepresentationModelAssembler` standardizes the conversion step from domain object to representation model. The example below uses the `OrderModel` defined above.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    private static final String CANCEL_REL =
        "https://api.example.com/rels/cancel";

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        model.add(
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );

        model.add(
            linkTo(methodOn(OrderController.class).all())
                .withRel(IanaLinkRelations.COLLECTION)
        );

        if (order.canBeCancelled()) {
            model.add(
                linkTo(methodOn(OrderController.class).cancel(order.getId()))
                    .withRel(CANCEL_REL)
            );
        }

        return model;
    }
}
```

The `toModel` method can perform the following tasks:

1. Select the business data allowed to be exposed.
2. Convert domain data into the API representation type.
3. Build the `self` link and general navigation links.
4. Add action links based on business state or established context.

An assembler does not replace access control checks in the service or security layer. Deciding whether a link appears in a representation only describes the capability advertised by the API to the client. The endpoint executing the action must still verify permissions, current state, and business conditions when receiving a request.

## 6. Combining the Assembler with the Controller

Once an assembler exists, the controller focuses on receiving requests, calling services, and returning representation models:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.*;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.stream.Collectors;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public OrderModel one(@PathVariable Long id) {
        return assembler.toModel(orderService.findById(id));
    }

    @GetMapping
    public CollectionModel<OrderModel> all() {
        var orders = orderService.findAll()
            .stream()
            .map(assembler::toModel)
            .collect(Collectors.toList());

        return CollectionModel.of(
            orders,
            linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }

    @PostMapping("/{id}/cancel")
    public OrderModel cancel(@PathVariable Long id) {
        Order updated = orderService.cancel(id);
        return assembler.toModel(updated);
    }
}
```

In this example, the single-order endpoint returns `OrderModel`; the list endpoint returns `CollectionModel<OrderModel>`; the cancel endpoint returns the updated representation after the service performs the business operation. Using the same assembler ensures all order representations share the same field and link rules.

The `Order` and `OrderService` types represent the application's domain model and business layer. They must be implemented according to the actual domain. The example focuses on the boundary between controller, service, assembler, and hypermedia model.

## 7. Representing Operations with Affordances

A regular `Link` tells the client the target URI and relation. It does not by itself fully describe all operation details such as the HTTP method, input data type, or form to submit. When an API wants to advertise more information about actions, Spring HATEOAS provides the *affordance* mechanism.

For example, a self-referencing link can be extended to describe an update operation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Affordances;
import org.springframework.hateoas.Link;
import org.springframework.http.HttpMethod;

Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();

Link update = Affordances.of(self)
    .afford(HttpMethod.PUT)
    .withInput(OrderUpdateInput.class)
    .withName("update")
    .toLink();

model.add(update);
```

`OrderUpdateInput` is a data type describing the input fields of the update operation. An affordance attaches action metadata to a link, enabling an affordance-capable hypermedia format to expose additional details to the client.

Basic HAL focuses on resource structure and links. When you need to represent forms or input specifications, you can use an affordance-supporting format such as HAL-FORMS and ensure clients understand that media type. This mechanism enables richer operation discovery, though the server must still validate data and check permissions when the operation is actually submitted.

## 8. Serializing Models to HAL

Spring HATEOAS can serialize representation models into hypermedia formats. In HAL JSON, links are placed under `_links` and embedded elements under `_embedded`.

Example of a single resource:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/orders"
    },
    "https://api.example.com/rels/cancel": {
      "href": "https://api.example.com/orders/42/cancel"
    }
  }
}
```

Example of a collection represented as follows:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "total": 1250000,
        "_links": {
          "self": {
            "href": "https://api.example.com/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

The `orders` relation inside `_embedded` comes from the model type's relation metadata, such as `@Relation(collectionRelation = "orders")`. That is why you should explicitly name relations rather than relying on class names or default conventions.

Clients need to request the appropriate media type, typically `application/hal+json`. In Spring Boot, the HATEOAS starter configures hypermedia and Jackson support. If an application uses custom Spring Framework configuration, support for the corresponding hypermedia format must be enabled. The API contract should clearly publish the media types that endpoints return and accept.

## 9. Pagination and Collection Navigation

For large lists, returning all elements in a single `CollectionModel` may be unsuitable. `PagedModel` adds page metadata and navigation links so clients can discover the previous or next page.

If the service returns a `Page<Order>` from Spring Data, you can use `PagedResourcesAssembler<Order>` to build a `PagedModel<OrderModel>` using `OrderModelAssembler`. The paged assembler can generate links matching the page number, page size, and total elements. Consequently, the client follows the provided links instead of calculating the next page URL itself.

When constructing `PagedModel` manually, metadata typically includes:

- `size`: maximum number of elements per page.
- `number`: current page index.
- `totalElements`: total number of elements in the result set.
- `totalPages`: total number of pages.

Pagination links must accurately reflect current filters, sort order, and page size. If only the page number changes while search query parameters are dropped, the client receives navigation links that no longer match the same context.

## 10. Testing Representation Models and the Hypermedia Contract

Controller tests should verify both the data and the links published by the API. A simple MockMvc test can verify the HAL media type and the presence of the `self` link:

```java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(42))
    .andExpect(jsonPath("$._links.self.href").exists());
```

Beyond checking link paths, you should test business scenarios that alter the set of links:

- When an order can be cancelled, the representation includes the cancel relation.
- When an order cannot be cancelled, the cancel relation does not appear.
- A single resource always has a `self` link.
- Collections have the embedded relation specified in the contract, such as `orders`.
- Pagination provides navigation links appropriate for the current page.

When testing extension relations, verify the exact relation URI agreed upon in the contract. When testing affordances, verify the media type and operation description actually consumed by clients. Tests should focus on observable HTTP response behavior rather than only checking an internal assembler method.

## 11. Guidelines for Organizing the Programming Model

A maintainable structure typically assigns the following responsibilities:

| Component | Responsibility |
|---|---|
| Domain model and service | Business rules, states, and permissions to perform operations |
| DTO or representation model | Public data fields in the API contract |
| Assembler | Converts domain models into representation models and builds links |
| Controller | Receives requests, invokes services, and returns representation models |
| Hypermedia configuration | Format and media type used to serialize models |
| Controller/API tests | Verifies published data, relations, URIs, and affordances |

Several principles should be maintained consistently:

- Do not expose internal entities over HTTP just to save a DTO layer; representation models should reflect the public contract.
- Build URLs from controller mappings using `WebMvcLinkBuilder` whenever possible.
- Use standard relations for registered relations; document relation URIs for extension relations.
- Centralize mapping and link-building logic in an assembler when multiple endpoints represent the same resource type.
- Only advertise actions appropriate for the current state and context.
- Always enforce permissions and business conditions at the endpoint executing the operation.
- Test hypermedia responses as part of the API contract.

The Spring HATEOAS programming model combines representation models, links, and assemblers to turn domain data into navigable REST representations. Controllers coordinate requests, assemblers create representations and links, and the hypermedia serialization mechanism converts those models into HAL or the chosen format. When these layers of responsibility are clearly organized, APIs are easier to extend with new relations, evolve URLs, and maintain navigation contracts for clients.
