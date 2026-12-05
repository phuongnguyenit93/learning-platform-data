# Combining with EntityModel

In Spring HATEOAS, `EntityModel<T>` is a wrapper used to represent a single resource along with its hypermedia links. `T` is the representation content, typically a DTO or view model that the API exposes. `EntityModel` lets you keep both data and links in the same response object, enabling clients to read resource information and discover related paths at the same time.

When building an assembler, applications typically convert a domain object into a DTO first, then wrap the DTO with `EntityModel` and attach links such as `self`, `customer`, `items`, or `cancel`. This organization separates exposed data from persistence details while centralizing hypermedia construction rules in a reusable place.

## 1. What is EntityModel?

`EntityModel<T>` belongs to the `org.springframework.hateoas` package. It is a subtype of `RepresentationModel`, designed to hold the content of a resource and its accompanying links.

A simple representation might contain order data:

```json
{
  "id": "ORD-2048",
  "status": "PROCESSING",
  "total": 890000
}
```

When wrapping that content in `EntityModel` and adding links, the HAL response can look like:

```json
{
  "id": "ORD-2048",
  "status": "PROCESSING",
  "total": 890000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-2048"
    },
    "customer": {
      "href": "https://api.example.test/customers/C-105"
    },
    "items": {
      "href": "https://api.example.test/orders/ORD-2048/items"
    }
  }
}
```

In HAL, the entity's content is serialized at the resource level alongside `_links`. `EntityModel` does not wrap the DTO inside a property named `content`; it provides a representation that carries both content and links.

## 2. Distinguishing EntityModel from DTOs and domain objects

These three object types have different responsibilities:

| Type | Role | Example |
| --- | --- | --- |
| Domain object | Business model and domain rules | `Order` with status, total, and `canBeCancelled()` |
| DTO / representation | Data selected to be exposed via the API | `OrderRepresentation` with `id`, `status`, `total` |
| `EntityModel<T>` | Wraps a representation together with hypermedia links | `EntityModel<OrderRepresentation>` with `self`, `customer`, `items` |

`T` does not have to be a JPA entity. In real APIs, consider using a DTO or view model to control which fields are exposed. Returning a persistence entity directly can expose internal fields, trigger unintended serialization of relationships, or couple the API contract to the database schema.

DTO example:

```java
import java.util.UUID;

public record OrderRepresentation(
        UUID id,
        String status,
        long total) {

    static OrderRepresentation from(Order order) {
        return new OrderRepresentation(
                order.getId(),
                order.getStatus().name(),
                order.getTotal());
    }
}
```

`OrderRepresentation.from(...)` extracts the exposed data from the domain object. The assembler can then wrap this DTO in `EntityModel` without introducing HTTP logic into the domain model.

## 3. Creating EntityModel with factory methods

Spring HATEOAS provides factory methods to create `EntityModel`:

```java
import org.springframework.hateoas.EntityModel;

OrderRepresentation representation = OrderRepresentation.from(order);

EntityModel<OrderRepresentation> model = EntityModel.of(representation);
```

This snippet creates a model containing content without links yet. Links can be added after instantiation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

model.add(linkTo(methodOn(OrderController.class)
        .one(order.getId())).withSelfRel());
```

Or pass the links directly when calling `EntityModel.of(...)`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> model = EntityModel.of(
        representation,
        linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel(),
        linkTo(methodOn(CustomerController.class)
                .one(order.getCustomerId())).withRel("customer"));
```

These approaches produce the same kind of result: an `EntityModel` with content and links. Using factory methods makes the created model type clear in code and avoids managing link structures inside the DTO.

## 4. Attaching the self link and links to related resources

A resource typically has a `self` link pointing to itself and relations pointing to related resources. For example, an order can link to the customer and its line items:

```java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    return EntityModel.of(
            OrderRepresentation.from(order),
            linkTo(methodOn(OrderController.class)
                    .one(order.getId())).withSelfRel(),
            linkTo(methodOn(CustomerController.class)
                    .one(order.getCustomerId())).withRel("customer"),
            linkTo(methodOn(OrderItemController.class)
                    .allForOrder(order.getId())).withRel("items"));
}
```

`withSelfRel()` attaches the standard `self` relation. `withRel("customer")` and `withRel("items")` attach business relations. Clients can rely on relation names to understand link semantics without assembling URIs from IDs.

The controllers and handlers referenced in the example are components of a hypothetical application. `methodOn(...)` creates a proxy describing a handler call to build the URI; it does not execute queries or business logic in the controller.

Relations should have stable names used consistently across the entire API. For standard relations with an appropriate meaning, use constants from `IanaLinkRelations`, such as `IanaLinkRelations.SELF` or `IanaLinkRelations.NEXT`.

## 5. Adding links based on resource state

Available actions often depend on business state. For example, an order in `DRAFT` status can be cancelled or deleted, whereas a delivered order no longer has that capability. `EntityModel` allows conditional link addition:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> model = EntityModel.of(
        OrderRepresentation.from(order),
        linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());

if (order.canBeCancelled()) {
    model.add(linkTo(methodOn(OrderController.class)
            .cancel(order.getId())).withRel("cancel"));
}
```

The current representation only advertises the `cancel` link when business rules allow it. Clients can use the link's presence to decide whether to display a cancel action.

Hiding a link is not an authorization mechanism. A client may cache a link from an earlier response or send a request directly to a known URI. The endpoint must still authenticate the caller, check permissions, and verify resource state when handling the request.

## 6. Combining EntityModel with RepresentationModelAssembler

When multiple endpoints need to represent the same resource type, consolidate the `EntityModel` creation logic into a `RepresentationModelAssembler`. This interface converts an input object into a representation extending `RepresentationModel`, making `EntityModel<T>` an ideal return type.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        EntityModel<OrderRepresentation> model = EntityModel.of(
                OrderRepresentation.from(order),
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.getCustomerId())).withRel("customer"));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        return model;
    }
}
```

The assembler takes care of:

- Converting `Order` into `OrderRepresentation`.
- Wrapping the DTO in `EntityModel`.
- Adding `self` and the link to the customer.
- Adding `cancel` when the order state allows it.

The controller does not need to know how each link is constructed:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

The controller fetches the domain object from the service and passes it to the assembler. The assembler returns `EntityModel<OrderRepresentation>` for Spring MVC to serialize according to the configured media type.

## 7. EntityModel inside collections

`EntityModel` represents a single resource. When returning multiple resources, wrap each element in `EntityModel` and place them inside a `CollectionModel`:

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

List<EntityModel<OrderRepresentation>> orders = orderService.findAll().stream()
        .map(orderAssembler::toModel)
        .collect(Collectors.toList());

CollectionModel<EntityModel<OrderRepresentation>> collection =
        CollectionModel.of(orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

The example assumes `OrderController` has an `all()` handler mapped to the `/orders` collection endpoint. If the project uses pagination, create a `PagedModel` and page links from the paginated result instead of collecting the entire list as in this simple example.

Each element has its own links created by the assembler; `CollectionModel` can have `self`, `next`, or `prev` links at the collection level. Do not use a single `EntityModel` to represent an entire list of multiple resources. Choose the wrapper type matching the representation level:

| Type | Used for |
| --- | --- |
| `EntityModel<T>` | A single resource with content and links |
| `CollectionModel<T>` | A collection of representations that can have collection-level links |
| `PagedModel<T>` | A collection with pagination metadata and navigation links |

## 8. HAL structure when serializing EntityModel

When an application outputs HAL, the content of `EntityModel` is serialized alongside `_links`. For example:

```json
{
  "id": "ORD-2048",
  "status": "PROCESSING",
  "total": 890000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-2048"
    },
    "customer": {
      "href": "https://api.example.test/customers/C-105"
    },
    "cancel": {
      "href": "https://api.example.test/orders/ORD-2048/cancellation"
    }
  }
}
```

This is a single-resource representation, so the content sits at the root object. `_embedded` is typically used when HAL represents embedded related resources or collection elements. Do not confuse the HAL structure of `EntityModel` with that of `CollectionModel`.

Clients can request HAL using a header:

```http
GET /orders/ORD-2048 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

Spring Boot with the HATEOAS starter typically auto-configures HAL support. In plain Spring configurations, the application must enable hypermedia support and configure appropriate converters. Content negotiation determines which media type is used to serialize the representation.

## 9. EntityModel does not replace Link or RepresentationModel

Types in Spring HATEOAS have distinct inheritance relationships and roles:

- `Link` describes a single link, consisting of a target URI, relation, and related metadata.
- `RepresentationModel<T>` is the base class for representations that can contain links.
- `EntityModel<T>` wraps a content object together with links.
- `CollectionModel<T>` wraps a collection of representations together with collection-level links.

If a response needs a custom data class with links, you can extend `RepresentationModel` directly. If you only need to wrap an existing DTO with links, `EntityModel` is usually more concise.

Do not add `selfUrl` or `customerUrl` fields directly into a DTO just to describe links. That mixes business data with HTTP navigation mechanics and couples clients to the DTO structure. Using `EntityModel` lets links be expressed in the hypermedia format supported by the media type.

## 10. Testing EntityModel

You can unit test an assembler by calling `toModel(...)` and asserting on both content and relations:

```java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

import static org.assertj.core.api.Assertions.assertThat;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler = new OrderModelAssembler();

    @Test
    void createsRepresentationWithSelfAndCustomerLinks() {
        Order order = OrderFixture.pendingOrder();

        EntityModel<OrderRepresentation> model = assembler.toModel(order);

        assertThat(model.getContent().id()).isEqualTo(order.getId());
        assertThat(model.getLink(IanaLinkRelations.SELF)).isPresent();
        assertThat(model.getLink("customer")).isPresent();
        assertThat(model.getLink("cancel")).isPresent();
    }
}
```

`OrderFixture.pendingOrder()` is an illustrative fixture that should create an order in a cancellable state. If the assembler depends on `EntityLinks` or another service, inject appropriate mocks instead of instantiating the assembler with a no-arg constructor. Tests should also cover a non-cancellable order and verify that the `cancel` link is absent.

Integration testing with `MockMvc` verifies that the model serializes to HAL with the right structure:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
```

Real tests should set up data or mock services and HAL configuration. Verify `href` values, relations, and key content fields rather than only checking that links exist.

## 11. Common mistakes

**Returning a DTO directly when hypermedia is needed:** plain DTOs lack the Spring HATEOAS API for attaching links. Wrap the DTO with `EntityModel` if the response needs links.

**Using a domain entity as content without control:** this can leak persistence fields or internal relationships. Convert to an appropriate DTO/representation before wrapping.

**Confusing EntityModel with CollectionModel:** `EntityModel` is for a single resource; collections of multiple resources should use `CollectionModel` or `PagedModel`.

**Putting URLs into the DTO:** this mixes data with navigation and creates an unnecessary custom contract. Use link relations in `EntityModel`.

**Adding links without checking state:** action links should reflect capabilities at the time the response is generated. The endpoint must still re-validate when handling requests.

**Duplicating link creation logic across controllers:** an assembler centralizes conversion and link attachment for the same resource type.

**Testing only content while ignoring links:** a HATEOAS representation includes both data and navigation capabilities. Tests should verify both.

## 12. Implementation checklist

- Choose a DTO or representation as the content type `T` of `EntityModel<T>`.
- Convert the domain object to exposed data before wrapping.
- Use `EntityModel.of(content)` or `EntityModel.of(content, links...)` to construct the model.
- Add the `self` link and meaningful relations via `add(...)` or factory methods.
- Use `RepresentationModelAssembler` when model construction logic is reused.
- Advertise action links only when current state and permissions allow them.
- Use `CollectionModel` or `PagedModel` for collections instead of `EntityModel`.
- Verify that HAL serializes content at the root along with `_links`.
- Test content, relations, `href` values, and available/unavailable action cases.
- Keep authorization and business rule enforcement inside endpoints/services.

`EntityModel` is a direct way to combine a data representation with hypermedia links in Spring HATEOAS. When content is explicitly chosen, relations have stable meanings, and an assembler handles building the model, controllers can return richly navigable resources while keeping a clear boundary between business data and the HTTP contract.
