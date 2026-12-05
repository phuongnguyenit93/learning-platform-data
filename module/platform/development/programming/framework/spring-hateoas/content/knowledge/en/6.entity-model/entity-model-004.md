# EntityModel with DTOs in Spring HATEOAS

`EntityModel<T>` is a representation type used to wrap a content object together with hypermedia links. When combined with a DTO, it enables the API to return curated data to the client and attach navigation links without turning the DTO into a class that directly depends on Spring HATEOAS.

This is a clean structure when the DTO already describes a resource's public data well, while the controller or assembler takes responsibility for attaching `self`, collection links, and available actions.

## 1. What is EntityModel?

In Spring HATEOAS, `EntityModel<T>` represents a single resource. It holds a content object of type `T` and a set of `Link` instances describing how that resource can be discovered or interacted with.

For example, an order DTO might contain an ID, status, and total amount:

```java
import java.math.BigDecimal;

public record OrderDto(
    Long id,
    String status,
    BigDecimal total
) {}
```

The example uses a Java record, available since Java 16. For older Java versions, a DTO can be defined as an immutable class with a constructor and getters.

When wrapping this DTO with `EntityModel`, the API can provide additional links:

```java
EntityModel<OrderDto> model = EntityModel.of(orderDto);
```

The generic type `T` indicates the content that `EntityModel` wraps. In the example, `T` is `OrderDto`, so the return type is `EntityModel<OrderDto>`.

Two concepts must be distinguished:

- **Domain or persistence entity:** a business object or JPA entity, which may hold internal state and details.
- **EntityModel in Spring HATEOAS:** a web-layer representation wrapper containing published content and hypermedia links.

The name `EntityModel` does not mean you must wrap a JPA entity. In production APIs, prefer wrapping a DTO designed for the public contract.

## 2. Why combine EntityModel with DTOs?

A DTO (Data Transfer Object) defines the data exchanged over the API. DTOs help control which fields are returned, their data types, and the structure clients rely on.

If a DTO itself extends `RepresentationModel`, the data class becomes coupled to Spring HATEOAS. That approach can make sense when the DTO itself is a dedicated representation model, but it is unnecessary in many cases.

When using `EntityModel<DTO>`, two responsibilities are cleanly separated:

| Component | Responsibility |
|---|---|
| DTO | Describes the public data of the resource |
| EntityModel | Wraps the DTO and holds hypermedia links |
| Mapper | Converts domain objects into DTOs |
| Assembler | Wraps DTOs with EntityModel and adds links |
| Controller | Receives requests, invokes business logic, and returns representations |

This combination brings several benefits:

- DTOs can be used in places where Spring HATEOAS is not needed.
- Links are added at the representation layer rather than mixed into business data.
- The API avoids exposing JPA entities and internal fields directly.
- The same DTO can be wrapped with different links depending on endpoint context.
- Mapping and link-creation logic can be reused inside an assembler.

## 3. Creating EntityModel from a DTO

The simplest approach is using the `EntityModel.of(...)` factory method.

### Wrapping content without links yet

```java
OrderDto dto = new OrderDto(
    order.getId(),
    order.getStatus().name(),
    order.getTotal()
);

EntityModel<OrderDto> model = EntityModel.of(dto);
```

At this stage, the model has content but does not advertise any links yet. Links can be added once the context and API mappings are determined.

### Creating content along with links

The factory method also accepts links:

```java
EntityModel<OrderDto> model = EntityModel.of(
    dto,
    linkTo(methodOn(OrderController.class).one(order.getId()))
        .withSelfRel()
);
```

The example creates a `self` link pointing to the endpoint that reads the order itself. This is concise when the model only needs a few links and all of them are ready at creation time.

### Adding links after creation

When links depend on business state, you can create the model first and add links one by one:

```java
EntityModel<OrderDto> model = EntityModel.of(dto);

model.add(
    linkTo(methodOn(OrderController.class).one(order.getId()))
        .withSelfRel()
);

if (order.canBeCancelled()) {
    model.add(
        linkTo(methodOn(OrderController.class).cancel(order.getId()))
            .withRel("https://api.example.com/rels/cancel")
    );
}
```

`add(Link)` adds a link to the model. Checking `canBeCancelled()` decides whether the API advertises a navigation link to the cancel operation. The cancel endpoint must still check state, permissions, and business rules when the request arrives.

## 4. Building links with WebMvcLinkBuilder

Avoid constructing URLs by string concatenation like `"/orders/" + id` across multiple places in the application. If mappings change, hardcoded URL strings can drift out of sync with the controller.

Spring HATEOAS provides `WebMvcLinkBuilder` to build links from Spring MVC mappings:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
```

- `methodOn(...)` references the controller method and the arguments needed for the mapping.
- `linkTo(...)` creates a link builder from that mapping.
- `withSelfRel()` attaches the standard `self` relation.

For links to collections, you can use standard relations:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link collection = linkTo(
    methodOn(OrderController.class).all()
).withRel(IanaLinkRelations.COLLECTION);
```

Standard relations are provided by Spring HATEOAS via `IanaLinkRelations`, such as `SELF`, `COLLECTION`, `NEXT`, `PREV`, `FIRST`, and `LAST`.

For domain-specific business relations such as cancelling an order, paying, or tracking shipment, the API should define and document stable relation URIs. For example, `https://api.example.com/rels/cancel` can describe the link to the cancel operation. Clients need to learn the meaning of relations from the API contract documentation; arbitrary relation names do not carry universal meaning on their own.

## 5. Mapping domain objects to DTOs before wrapping

A common mistake is passing a JPA entity straight into `EntityModel`:

```java
// Should not be used as the default for public APIs.
return EntityModel.of(orderEntity);
```

Doing so can expose internal fields, pull in unnecessary ORM associations, cause serialization loops, or unintentionally turn the persistence structure into the API contract.

Instead, convert the domain object to a DTO:

```java
import org.springframework.stereotype.Component;

@Component
public class OrderDtoMapper {

    public OrderDto toDto(Order order) {
        return new OrderDto(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );
    }
}
```

The mapper selects only the fields permitted for publication. If the API has multiple representation shapes, you can define separate DTOs for lists, details, or summary views. Choosing a DTO should follow the contract and use case, not mirror every property of the entity.

## 6. Organizing EntityModel creation with an assembler

When multiple endpoints need to produce the same resource type, group the mapping and link-building logic into an assembler. Spring HATEOAS defines `RepresentationModelAssembler<T, D>`; the representation type `D` can be `EntityModel<OrderDto>`.

Example:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderDtoAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    private static final String CANCEL_REL =
        "https://api.example.com/rels/cancel";

    private final OrderDtoMapper mapper;

    public OrderDtoAssembler(OrderDtoMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = mapper.toDto(order);
        EntityModel<OrderDto> model = EntityModel.of(dto);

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

The assembler performs three tasks directly tied to the representation:

1. Calls the mapper to create a DTO from the domain object.
2. Wraps the DTO with `EntityModel.of(dto)`.
3. Adds links according to the resource's identity, relationships, and state.

The assembler should not replace business services or the security layer. Adding or hiding links only controls which navigation options are advertised in the response. Target endpoints must still perform authorization and business-rule checks.

## 7. Returning EntityModel from a controller

Once an assembler is in place, the controller can return `EntityModel<OrderDto>`:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.*;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderDtoAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderDtoAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderDto> one(@PathVariable Long id) {
        Order order = orderService.findById(id);
        return assembler.toModel(order);
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderDto>> all() {
        List<EntityModel<OrderDto>> models = orderService.findAll()
            .stream()
            .map(assembler::toModel)
            .toList();

        return CollectionModel.of(
            models,
            linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }

    @PostMapping("/{id}/cancel")
    public EntityModel<OrderDto> cancel(@PathVariable Long id) {
        Order updated = orderService.cancel(id);
        return assembler.toModel(updated);
    }
}
```

Here:

- The `GET /orders/{id}` endpoint returns an `EntityModel<OrderDto>`.
- The `GET /orders` endpoint returns a `CollectionModel<EntityModel<OrderDto>>`, i.e., a collection of individual models along with collection-level links.
- The cancel endpoint calls the service to execute the business operation and then returns a representation of the new state.

The `Order` and `OrderService` classes represent the application's domain model and business layer. They should be implemented according to your actual model. The example uses `Stream.toList()`, available in Java 16 and later; in older Java versions, use `collect(Collectors.toList())`.

## 8. How is EntityModel serialized to HAL?

When an application returns `EntityModel<OrderDto>` and uses HAL JSON, the DTO fields appear directly in the representation alongside the `_links` property. The DTO content is not wrapped inside an extra `content` field.

Example response:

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

This structure allows clients to read order data and links from the same representation. The `self` link points to the current resource; `collection` takes the client back to the collection; the extension relation `cancel` advertises navigation to the cancel operation.

To receive HAL, a client can send the header:

```http
Accept: application/hal+json
```

In a Spring Boot application, `spring-boot-starter-hateoas` provides the necessary integration for hypermedia types and Jackson. The API contract should specify the media types an endpoint produces as well as the media types it accepts.

## 9. EntityModel in collections and embedded relations

`EntityModel` is meant for single resources. When returning multiple resources, combine it with `CollectionModel`:

```java
List<EntityModel<OrderDto>> orders = orderService.findAll()
    .stream()
    .map(assembler::toModel)
    .toList();

CollectionModel<EntityModel<OrderDto>> collection =
    CollectionModel.of(orders);
```

Each element can carry its own `self` link; the collection can have `self`, `next`, `prev`, or search links depending on the API.

When serialized to HAL, a collection typically has an `_embedded` structure containing the list of elements and `_links` containing collection-level links. The relation used to name embedded elements should be stably defined in the contract. You can declare relation metadata on the content type or configure an appropriate relation/fallback type for your application model.

Do not use `EntityModel` to wrap an entire list as if the list were a single resource. Use `CollectionModel` for collections and `PagedModel` when pagination metadata is needed.

## 10. Testing EntityModel with DTOs

Controller tests should verify the DTO content and the hypermedia links that clients actually receive. Example with MockMvc:

```java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(42))
    .andExpect(jsonPath("$.status").value("PENDING"))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/cancel'].href"
    ).exists());
```

For an order that cannot be cancelled, use a separate test case to confirm the cancel relation does not appear:

```java
mockMvc.perform(
        get("/orders/43").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/cancel']"
    ).doesNotExist());
```

Also test the non-cancellable order case to ensure the action link is not advertised when the state disallows it. At the same time, verify that the cancel endpoint rejects unauthorized or invalid requests.

Key points to verify in tests:

- The DTO contains only fields allowed for publication.
- The `self` link points to the resource being read.
- The `collection` link or related relations have the correct URIs.
- Action links appear according to the appropriate state and context.
- The response uses the expected media type.
- Collections include the embedded relations and collection-level links defined by the contract.

## 11. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Wrapping JPA entities directly | Exposes internal fields, ORM relationships, or causes serialization errors | Map to a DTO first |
| Concatenating URL strings manually | Links easily drift out of sync with controller mappings | Use `WebMvcLinkBuilder` |
| Using undocumented arbitrary relations | Clients do not know how to interpret the link | Use standard relations or documented relation URIs |
| Adding links without checking context | Clients see unavailable operations | Create links based on determined state and permissions |
| Treating hidden links as security | Endpoints can still be called directly | Validate permissions in the endpoint/service |
| Using EntityModel for a collection | The representation model does not match the shape of the data | Use `CollectionModel` or `PagedModel` |
| Placing links inside DTO properties | The DTO becomes coupled to hypermedia and harder to reuse | Let EntityModel hold the links |

## 12. When to use EntityModel with DTOs?

`EntityModel<DTO>` is suitable when an API returns a single resource, the DTO already defines the public content clearly, and links need to be attached without making the DTO depend on Spring HATEOAS.

If you need a representation model with custom behavior, fields, or specialized hypermedia logic, you can create a dedicated class extending `RepresentationModel`. If returning multiple elements, use `CollectionModel`; if pagination is needed, use `PagedModel`.

In most Spring MVC APIs, a maintainable organization is having the domain/service manage business logic, a mapper convert domain objects into DTOs, an assembler wrap DTOs in `EntityModel` and build links, and the controller return the corresponding representation. As a result, public data and navigability are clearly exposed while DTOs remain independently usable in other parts of the application.
