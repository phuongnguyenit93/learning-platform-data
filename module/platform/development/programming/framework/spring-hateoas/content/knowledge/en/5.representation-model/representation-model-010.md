# Choosing a model type

When building an API with Spring HATEOAS, the same kind of data can be returned in multiple ways. An endpoint reading a single order needs to represent a single resource; a list endpoint needs to represent a collection; a paginated search endpoint needs page metadata; and a representation with a custom structure may need an application-defined model class. Choosing the right model type keeps the response structure clear and places hypermedia links at the proper level.

Spring HATEOAS provides four common types: `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel`. They serve different purposes. `RepresentationModel` is the foundation for creating custom representations; `EntityModel` wraps a single object; `CollectionModel` wraps a collection; `PagedModel` extends the collection representation with pagination metadata.

## Starting from the response shape

Before picking a class, determine whether the client needs to receive one object, multiple objects, or a page of data. Also determine whether the representation needs custom fields, element-level links, or collection-level links.

| API need | Typically appropriate model type | Example |
| --- | --- | --- |
| A single DTO or object with links | `EntityModel<T>` | Details of one order |
| A representation with custom fields and links | Subclass of `RepresentationModel<T>` | Order model with `statusLabel`, `canCancel`, or computed presentation data |
| A collection of items without pagination metadata | `CollectionModel<T>` | Small list of results or list of statuses |
| A collection with current page, size, and total items | `PagedModel<T>` | Paginated list of orders |

These types are not four mutually exclusive alternatives for every case. `EntityModel` and custom models suit a single resource; `CollectionModel` and `PagedModel` suit collections. A collection can also hold `EntityModel` instances or custom models so that each element has its own links.

## `EntityModel<T>`: wrapping an existing object

Choose `EntityModel<T>` when the application already has a suitable DTO or projection and only needs to add hypermedia. This type avoids creating a new Java class for every simple response.

Suppose the API has a DTO:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderView(
    UUID id,
    String status,
    BigDecimal total
) {
}
```

A controller can return `EntityModel<OrderView>`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<OrderView> all() {
        return CollectionModel.of(orders.findAll(),
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        OrderView order = orders.get(id);

        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }
}
```

`EntityModel.of(content, links...)` keeps the DTO as the data portion and attaches links to the model. With HAL, data typically appears as regular JSON properties while links live inside `_links`.

Choose `EntityModel` when:

- The DTO already expresses all the fields the client needs.
- The difference in the response is mainly the hypermedia links.
- No separate representation type with additional behavior or presentation fields is needed.
- You want to reuse the DTO across multiple endpoints without coupling link logic into the DTO.

Do not wrap a model that is already a `RepresentationModel` inside `EntityModel` again. For instance, `EntityModel<OrderModel>` is usually a redundant wrapper if `OrderModel` already extends `RepresentationModel` and carries links itself. Choose one class to represent the resource to avoid confusing nested structures.

## `RepresentationModel<T>`: creating custom representations

Choose a subclass extending `RepresentationModel` when the response needs a custom structure beyond wrapping a DTO. For example, the API wants to expose `statusLabel`, line-item count, or a presentation value computed from business data.

`RepresentationModel` uses a self-referential generic, commonly called a *self type*. The generic parameter represents the model class itself so methods like `add(Link...)` can return the concrete type. It is not the wrapped payload type like the generic parameter of `EntityModel<T>`.

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;

public class OrderModel extends RepresentationModel<OrderModel> {

    private UUID id;
    private String status;
    private String statusLabel;
    private BigDecimal total;

    protected OrderModel() {
        // A no-arg constructor can be useful for certain serializer configurations.
    }

    public OrderModel(UUID id, String status, String statusLabel,
                      BigDecimal total) {
        this.id = id;
        this.status = status;
        this.statusLabel = statusLabel;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public String getStatusLabel() {
        return statusLabel;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

The controller constructs the custom model and adds links:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

OrderModel model = new OrderModel(
    order.id(),
    order.status().name(),
    statusLabel(order.status()),
    order.total());

model.add(linkTo(methodOn(OrderController.class).one(order.id()))
    .withSelfRel());

return model;
```

Here `OrderModel` owns the representation fields and the links. Clients receive a structure designed for the API without needing to know how the domain entity is organized.

Choose a custom model when:

- The representation has computed or presentation fields that do not belong on the existing DTO.
- Multiple endpoints need to share a stable response shape.
- You want explicit control over which fields are exposed and how they are named.
- There is a need to define a meaningful model type in the API contract.

Do not create a dedicated class solely to rename an internal variable or add a single link. Those cases can usually use a DTO combined with `EntityModel`.

## `CollectionModel<T>`: representing collections

Choose `CollectionModel<T>` when a response contains multiple items and needs to be able to add collection-level links. A collection can be empty while still carrying links such as `self`, `create`, or `search`.

For example, a list of orders can contain `EntityModel<OrderView>` so that each element has its own links:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    List<EntityModel<OrderView>> items = orders.findAll().stream()
        .map(this::toModel)
        .toList();

    return CollectionModel.of(items,
        linkTo(methodOn(OrderController.class).all()).withSelfRel());
}
```

`toModel` here is a method converting one `OrderView` into `EntityModel<OrderView>`. The generic structure `CollectionModel<EntityModel<OrderView>>` explicitly states that the collection contains elements with their own models, while the collection itself also has its own links.

You can use `CollectionModel<OrderView>` if individual elements do not need their own links:

```java
CollectionModel<OrderView> model = CollectionModel.of(
    orders.findAll(),
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

Choosing between the two forms depends on the contract to expose. If clients need to navigate from each order to its details or corresponding actions, wrap each element in `EntityModel` or a custom model. If the collection is only a simple list of reference data, a per-element model may not be necessary.

## `PagedModel<T>`: representing paginated collections

Choose `PagedModel<T>` when the API returns one page of a larger collection. In addition to elements, the response needs to expose metadata such as page size, current page number, total elements, and total pages. Navigation links help clients change pages without constructing URLs manually.

`PagedModel<T>` is a form of collection model with added page metadata. The generic `T` indicates the element type in the page; for example, `PagedModel<EntityModel<OrderView>>` is a page where each order has its own representation and links.

You can construct `PagedModel` directly from elements and `PageMetadata`:

```java
import java.util.List;

import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.EntityModel;

List<EntityModel<OrderView>> content = page.getContent().stream()
    .map(this::toModel)
    .toList();

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
    page.getSize(),
    page.getNumber(),
    page.getTotalElements(),
    page.getTotalPages());

return PagedModel.of(content, metadata,
    linkTo(methodOn(OrderController.class).all(pageable)).withSelfRel());
```

The example assumes `page` is a Spring Data `Page<Order>` or `Page<OrderView>`, `pageable` is the pagination parameter, and `toModel` creates `EntityModel<OrderView>`. In Spring Data applications, `PagedResourcesAssembler` (the API name still used in Spring Data) can convert a `Page` into a `PagedModel` and use a `RepresentationModelAssembler` to map elements. That reduces boilerplate for creating metadata and pagination links.

When designing paginated responses, agree on whether `page` starts at 0 or 1, maximum `size`, sort order, and the meaning of `totalElements`. Clients should follow the `next` or `prev` links provided by the server instead of guessing URL structures.

## Choosing the right generic for each model

Generic types in Spring HATEOAS have distinct meanings. This is a common source of confusion when starting out with the library:

| Declaration | What the generic represents | How to read it |
| --- | --- | --- |
| `RepresentationModel<OrderModel>` | Self type of the model class | `OrderModel` is a custom representation with links. |
| `EntityModel<OrderView>` | Wrapped data type | One `OrderView` wrapped together with links. |
| `CollectionModel<EntityModel<OrderView>>` | Type of each element in the collection | A collection of multiple orders, each with its own model. |
| `PagedModel<EntityModel<OrderView>>` | Element type in the page | A page of orders, each item with its own links. |
| `RepresentationModelAssembler<Order, EntityModel<OrderView>>` | Source type and target model type | Converts an `Order` object into `EntityModel<OrderView>`. |

For example, the generic in `RepresentationModel<OrderModel>` does not hold `OrderView`. If you want to hold `OrderView` data without creating a new model class, use `EntityModel<OrderView>`. If you need custom fields, create `OrderModel extends RepresentationModel<OrderModel>` and declare those fields directly.

## Using assemblers when consistent model selection is needed

When multiple endpoints return the same resource type, `RepresentationModelAssembler` helps centralize mapping logic. The source type `S` is usually a domain object or DTO; the target type `D` is a type extending `RepresentationModel`.

Example of an assembler wrapping a DTO with `EntityModel`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }
}
```

Controllers can inject the assembler via constructor and use `toModel(...)` for a single element. For collections, use `toCollectionModel(...)` or construct `CollectionModel` manually if custom collection-level links are needed. For paginated data, combine the assembler with `PagedResourcesAssembler` to keep item representations consistent.

An assembler can also return a custom model:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;

class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
            order.getId(),
            order.getStatus().name(),
            statusLabel(order.getStatus()),
            order.getTotal());

        model.add(linkTo(methodOn(OrderController.class)
            .one(order.getId())).withSelfRel());

        return model;
    }
}
```

The second example assumes the `Order` domain object has the corresponding getters and `OrderModel` was defined in the previous section. When using a custom model, the assembler returns `OrderModel` directly; do not wrap it in `EntityModel<OrderModel>`.

## HAL structure by model type

Different model types produce different response shapes. With HAL, links are placed in `_links`; collections typically use `_embedded` to hold embedded elements.

`EntityModel<OrderView>` has a simple shape:

```json
{
  "id": "ord-1042",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": { "href": "/api/orders/ord-1042" },
    "orders": { "href": "/api/orders" }
  }
}
```

`CollectionModel<EntityModel<OrderView>>` can be represented as follows:

```json
{
  "_embedded": {
    "orderViewList": [
      {
        "id": "ord-1042",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": { "href": "/api/orders/ord-1042" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders" }
  }
}
```

Relation names in `_embedded` can be configured via `@Relation` or a relation provider mechanism. Do not let clients depend on default names derived from Java classes if those names are not part of an agreed contract. Publish and test embedded relations.

`PagedModel` adds page metadata and navigation links. The exact JSON shape depends on serializer configuration and the active media type. Clients should rely on the metadata fields and relations published by the API rather than depending on how internal libraries serialize classes.

## Decision workflow

When designing a new endpoint, you can choose the model in this order:

1. **Does the endpoint return a single resource?** If a suitable DTO exists and you only need to add links, choose `EntityModel<DTO>`.
2. **Does the representation have custom fields?** If so, create a class extending `RepresentationModel<YourModel>`.
3. **Does the endpoint return multiple items?** Choose `CollectionModel<T>` and decide whether each element needs its own links.
4. **Is the collection paginated?** Choose `PagedModel<T>` or use `PagedResourcesAssembler` with a Spring Data `Page`.
5. **Is the mapping logic used in multiple places?** Extract it into a `RepresentationModelAssembler<S, D>`.
6. **Are there state-dependent actions?** Add conditional links or affordances in the assembler/model builder; still validate conditions at the endpoint.

Decisions should be driven by the contract clients need to consume, not by how many classes you want to create in code. Simple models make the API easy to read; custom models should appear only when they solve a specific presentation need.

## Testing model selection and response contracts

Tests should verify the response structure consumed by clients, including data, relations, and pagination metadata. For example, with `MockMvc`, verify that the order endpoint returns HAL containing `self` and `orders`:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists());
```

For collections, verify collection-level links and embedded elements:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orderViewList").isArray());
```

For paginated data, verify metadata and navigation links according to the published structure, for example:

```java
mockMvc.perform(get("/api/orders?page=0&size=10")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(10))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$._links.self.href").exists());
```

Embedded relation names and metadata paths in the examples must match the application's actual configuration. Inspect the serialized response and lock down the expected contract in tests; do not copy example JSON paths if your project's serializer outputs a different structure.

Beyond structure, test empty collections, first/last pages, missing resources, and actions unavailable due to state. When using an assembler, separately test mapping domain objects to models to catch broken links or leaked data fields.

## Common mistakes when choosing a model

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using `EntityModel` for a collection | Misuses a single-item wrapper, making collection-level links awkward to express. | Use `CollectionModel` or `PagedModel`. |
| Using `CollectionModel` for large paginated datasets | Clients lack page metadata and standard navigation links. | Use `PagedModel` or `PagedResourcesAssembler`. |
| Interpreting `RepresentationModel<T>`'s generic as the payload | Declares the wrong self type or tries to wrap data unnecessarily. | Use the model class as the self-referential generic; use `EntityModel<T>` for generic payloads. |
| Wrapping a custom model in `EntityModel` again | Creates nested representations and confusing JSON. | Return the `RepresentationModel` subclass directly. |
| Returning `List<DTO>` when collection-level hypermedia is needed | Leaves no clear place for `self`, `next`, or collection-level action links. | Return `CollectionModel` or `PagedModel`. |
| Placing link-building logic in multiple controllers | Relations and URLs easily diverge across endpoints. | Use `RepresentationModelAssembler` or a shared model builder. |
| Testing Java classes instead of actual responses | Misses serializer, embedded relation, or media type bugs. | Use MockMvc/WebTestClient to verify serialized HAL responses. |

## Key takeaways

- `EntityModel<T>` wraps an existing object with links; generic `T` is the payload type.
- `RepresentationModel<T>` is the foundation for custom models; generic `T` is the model's self type.
- `CollectionModel<T>` represents a collection and collection-level links; each element can be a DTO, `EntityModel`, or custom model.
- `PagedModel<T>` represents a collection with pagination metadata and navigation links.
- `RepresentationModelAssembler<S, D>` maps a source type to a target representation type consistently.
- Choose models based on response shape and the contract clients need; avoid redundant nesting or unnecessary custom classes.
- Test serialized HAL JSON, relations, links, embedded data, and page metadata to protect the API contract.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – RepresentationModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [Spring HATEOAS API – EntityModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [Spring HATEOAS API – CollectionModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring HATEOAS API – PagedModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
- [Spring Data – PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
