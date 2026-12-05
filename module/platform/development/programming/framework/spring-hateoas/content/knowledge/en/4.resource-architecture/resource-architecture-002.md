# Resource Representation

In REST, a **resource** is a concept exposed by the server and accessed by a client via a URI. A **representation** is the concrete form of data exchanged when a client reads or sends information about that resource. A resource can have multiple representations depending on its current state, access permissions, client needs, and the negotiated media type.

Spring HATEOAS helps build representations containing both data and hypermedia. Instead of returning a raw business object or manually assembling JSON with a `_links` field, an application can use `RepresentationModel`, `EntityModel`, `CollectionModel`, and assemblers to define a clear response contract. This organization separates the storage model from the data exposed through the API while helping clients discover related resources via links.

## How Are Resource and Representation Different?

A resource is an abstract API concept. For example, `/orders/42` identifies an order. At a given moment, that resource has state such as the order ID, processing status, total amount, and associated customer. The client does not necessarily get to see all of this internal state.

A representation is how the server selects and presents information about the resource in a single exchange. The same order `/orders/42` can be represented in several ways:

- A summary representation containing only the order ID and status for display in a list.
- A detailed representation including the total amount, shipping address, and line items.
- A representation for operations staff including internal processing details if the user has permission.
- A HAL representation containing the order data alongside links to the order itself, the customer, and available actions.

Therefore, the URI identifies the resource; the representation is the content the server chooses to exchange about the resource at the time of the request. Changing a representation does not necessarily mean changing the resource or the server-side business model.

## Distinguishing Domain Entity, DTO, and Representation Model

These layers play distinct roles in an application:

| Concept | Role | Example |
| --- | --- | --- |
| Domain entity | Business model and state managed by the application; may be tied to persistence. | `Order` containing order status, customer, and business rules. |
| DTO (Data Transfer Object) | Data structure designed to cross application boundaries. | `OrderSummary` with only `id`, `status`, and `total`. |
| Representation | Concrete content and metadata exchanged for a resource over HTTP. | JSON of the order, optionally accompanied by hypermedia links. |
| Spring HATEOAS model | Java type used to build representations with links. | `EntityModel<OrderSummary>`. |

You should not return a JPA entity directly as a response by default. An entity may contain internal fields, lazy relationships, circular references, or structures that change with how persistence is organized. Serializing an entity directly can cause changes in the database model to inadvertently become API contract changes. DTOs let you pick the exact exposed fields and stabilize the response structure according to client needs.

Spring HATEOAS representation models can wrap DTOs. As a result, the application maintains clear boundaries: the domain model executes business logic, the DTO describes the exchanged data, and the HATEOAS model attaches hypermedia controls.

## Components of a Representation

A representation can be understood through three related parts:

1. **Resource data:** the attributes the client needs to understand the state or content, such as `id`, `status`, `total`.
2. **Representation metadata:** information that helps interpret the data, typically determined by the media type and related HTTP metadata. For example, `application/hal+json` indicates the HAL JSON hypermedia structure.
3. **Hypermedia controls:** links and interaction metadata that enable clients to discover related resources or next actions.

Not every representation needs all business attributes. Include only the data needed for the corresponding use case and access permissions. Links also carry contract semantics: `self` points to the current resource, `customer` can point to the customer resource, and `orders` can point to the collection. Clients rely on the relation (`rel`) to understand a link rather than inferring it from the URL string.

## Modeling Representations with Spring HATEOAS

Spring HATEOAS provides several core types:

| Type | Purpose |
| --- | --- |
| `RepresentationModel<T>` | Base class for representations that can attach one or more `Link` instances. |
| `EntityModel<T>` | Wraps a content object along with that representation's links. |
| `CollectionModel<T>` | Represents a collection of models and can attach collection-wide links. |
| `PagedModel<T>` | Represents a collection with pagination metadata. |
| `RepresentationModelAssembler<T, D>` | Converts a source object into a target model, centralizing data and link creation logic. |

For example, define a DTO for a detailed response:

```java
import java.math.BigDecimal;

public record OrderRepresentation(
    Long id,
    String status,
    BigDecimal total
) {}
```

The assembler converts the domain entity into a DTO and wraps it in an `EntityModel`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation body = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        return EntityModel.of(body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel(),
            linkTo(methodOn(OrderController.class).all())
                .withRel("orders"),
            linkTo(methodOn(CustomerController.class).one(order.getCustomerId()))
                .withRel("customer"));
    }
}
```

`Order`, `OrderController`, `CustomerController`, and the getters in the example are application-defined components. `methodOn(...)` lets Spring HATEOAS derive the URI from the controller mapping; the proxy invocation does not run the endpoint's business logic. The assembler exposes only the selected fields in `OrderRepresentation` and attaches the three relations `self`, `orders`, and `customer`.

The controller can use the assembler for both single resources and collections:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository repository;
    private final OrderModelAssembler assembler;

    OrderController(OrderRepository repository, OrderModelAssembler assembler) {
        this.repository = repository;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable Long id) {
        Order order = repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
        return assembler.toModel(order);
    }

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(repository.findAll());
    }
}
```

Types like `OrderRepository` and `OrderNotFoundException` are simplified to keep the focus on representations. For a collection, each element can have its own `self` link, while the collection can have its own links to itself, filters, or the next page. When pagination is present, use the appropriate pagination model and provide navigation links so clients do not have to compute page URIs manually.

## Representations in HAL JSON

HAL (*Hypertext Application Language*) is a widely used hypermedia format. In HAL JSON, resource data typically sits in standard properties; links are grouped under `_links`; and embedded related resources can sit under `_embedded`.

Example representation of an order:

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
    "customer": {
      "href": "https://api.example.com/customers/7"
    }
  }
}
```

In this example, the first three fields are DTO data, while `_links` provides navigation paths. The client can look up the `customer` relation to retrieve customer information without building a URI from `customerId`.

When a response involves multiple related resources, the server can choose to return only links or embed child representations under `_embedded`. Both approaches serve different goals:

- **Link:** the client can fetch the related resource when needed; the data is retrieved via a separate request.
- **Embedded representation:** the server includes related data in the current response, reducing request count at the cost of larger responses and potential point-in-time data duplication.

Choosing between links and embedding depends on usage patterns, payload size, change frequency, and consistency requirements. Avoid embedding an entire relationship tree simply because it is possible; overly deep and large responses force clients to download unnecessary data and make the contract harder to evolve.

## Media Types and Content Negotiation

A representation must be interpreted according to a format agreed upon by client and server. HTTP uses media types to describe content formats. Some examples:

- `application/json`: plain JSON, defining no specific hypermedia structure.
- `application/hal+json`: JSON conforming to the HAL structure.
- `application/problem+json`: JSON describing errors according to Problem Details.

Clients can send `Accept: application/hal+json` to indicate they want HAL JSON. The server responds with the matching `Content-Type` when it supports that format. This is content negotiation. The `Accept` header describes the format the client wants to receive; `Content-Type` describes the format of the response or request body.

With Spring Boot, the `spring-boot-starter-hateoas` dependency provides Spring HATEOAS integration and configures hypermedia support for Spring MVC. When a controller returns HATEOAS model types, the appropriate message converter serializes them into a representation matching the selected media type. Application configuration and the client's request determine the actual format; do not assume every client automatically receives HAL without media type agreement.

## Choosing the Right Representation

An API can provide different representations for different use cases while still referencing the same resource. When designing representations, consider:

- **Intended use:** lists need summary fields; detail pages may need richer content.
- **Access permissions:** include only data the caller is allowed to see. Hiding a field in a representation does not replace server-side authorization checks.
- **Contract stability:** avoid letting table or entity changes automatically alter the public JSON.
- **Size and latency:** embed only genuinely necessary data; use pagination for large collections.
- **Navigability:** provide stable relations so clients can discover related resources and available operations.
- **Media type:** choose a format clients can parse and document it clearly in the API contract.

If you need both a summary representation and a detail representation, you can create two corresponding DTOs or two assemblers. Avoid creating one giant DTO with many nullable fields just to serve every screen, because clients will struggle to know which fields are guaranteed and the server will struggle to maintain the contract.

## Representation Evolvability

A representation is part of the API contract. Adding an optional field is usually more compatible than renaming or changing the type of an existing field, though the impact also depends on how clients deserialize data. Changing relations, switching media types, or replacing links with embedded data can also affect client behavior.

To evolve the API in a controlled way:

1. Keep the meaning of published URIs and relations stable.
2. Expose only necessary data fields and clearly specify which fields are required versus optional.
3. Use DTOs to decouple the HTTP contract from persistence structures.
4. Verify actual representations with integration tests, covering data, media types, and key links.
5. For breaking changes, plan versioning or a transition period so clients have time to adapt.

In Spring HATEOAS, the assembler is the right place to centralize mapping domain objects to representations and attaching links. When internal structures change, you can adjust the assembler or DTO while keeping the external contract stable. When client needs change, you can introduce a new representation or relation without exposing internal storage details.

## Summary of Mindset

When designing an endpoint, first identify the resource that the URI represents. Next, select which data belongs in the representation for that use case, map data from domain objects to DTOs, and then use Spring HATEOAS models and assemblers to add links. Finally, determine the media type, how collections or embedded resources are represented, and test the response as an HTTP contract.

A well-designed representation helps the client understand the current resource, find related resources, and discover interactions advertised by the server. At the same time, it protects the application from letting internal domain or database structures dictate the API contract directly.
