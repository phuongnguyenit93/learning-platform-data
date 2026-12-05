# When to use support

Spring HATEOAS has two common ways to build an assembler: implementing `RepresentationModelAssembler<T, D>` directly or extending `RepresentationModelAssemblerSupport<T, D>`. The `RepresentationModelAssemblerSupport` class is useful when a resource has a self URI following a simple convention based on the controller and the entity's ID. It provides built-in resource model instantiation and self-link generation, allowing the assembler to focus on response data and business links.

Not every assembler needs the support class. If the URI has a special structure, depends on multiple path variables, or needs full control over how the self link is built, implementing `RepresentationModelAssembler` directly is often clearer. The choice depends on the API's URI conventions and whether the automation actually reduces code.

## What does `RepresentationModelAssemblerSupport` solve?

An assembler typically performs three tasks:

1. Creating a representation from a domain object.
2. Adding a self link pointing to the represented resource.
3. Adding relation or action links appropriate for the current state.

With `RepresentationModelAssembler<T, D>`, the application defines all three steps inside `toModel(T entity)`. `RepresentationModelAssemblerSupport<T, D>` is a base class supporting the common case: the self link is built from the controller class and the entity ID.

The support class accepts the controller class and resource model class in its constructor. It provides `createModelWithId(id, entity)` to instantiate the model via `instantiateModel(entity)` and add the self link following the controller/resource ID convention. The assembler overrides `instantiateModel` to instantiate the right resource type; `toModel` can then append domain-specific links.

This model fits when the controller has predictable collection and item mappings, such as:

```text
GET /api/orders
GET /api/orders/{id}
```

The domain object's ID is used as the identifier in the item's self URI. The support class helps avoid repeating `linkTo(methodOn(...).one(id)).withSelfRel()` across every assembler sharing that convention.

## Resource model example

Suppose an API exposes orders with an ID, status, and total amount. The resource model extends `RepresentationModel` to carry links:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;

public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal totalAmount;

    public OrderModel(UUID id, String status, BigDecimal totalAmount) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

`OrderModel` is an API representation, not a JPA entity. It exposes only the fields clients need and inherits link management from `RepresentationModel`.

## Extending RepresentationModelAssemblerSupport

The assembler declares the controller and resource type in its constructor:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    public OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.getId(), order);

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        model.add(linkTo(methodOn(OrderController.class)
                .all()).withRel("orders"));

        return model;
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return new OrderModel(
                order.getId(),
                order.getStatus().name(),
                order.getTotalAmount());
    }
}
```

Key points:

- `super(OrderController.class, OrderModel.class)` supplies the controller used to build links and the resource type to instantiate.
- `instantiateModel(Order order)` is responsible for creating the resource model content.
- `createModelWithId(order.getId(), order)` creates the model and self link according to the controller-and-ID convention.
- `toModel` appends business links such as `cancel` and `orders`.

In the example, `Order`, `OrderStatus`, and `canBeCancelled()` are domain types or rules defined by the application. The support class has no built-in knowledge of order cancellation; the assembler simply advertises links based on data already present on the entity.

## Controller following the URI convention

The support class works effectively when controller mappings match the self URI convention the assembler needs to generate:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    OrderModel one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<OrderModel> all() {
        return assembler.toCollectionModel(service.findAll())
                .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    void cancel(@PathVariable UUID id) {
        service.cancel(id);
    }
}
```

The controller coordinates HTTP handling and delegates to the service and assembler. `toCollectionModel` maps each entity in the collection via `toModel`; the collection's self link is added separately because a collection is a resource at a different level from individual items. The `cancel` link is added by the assembler based on domain conditions.

In a real application, the cancel endpoint typically returns `ResponseEntity<Void>` or a representation matching the API contract. The `void` signature here merely clarifies the mapping referenced by the link builder. `methodOn` describes the controller method for URI construction; it does not invoke the endpoint or perform the cancellation.

## When should you use the support class?

Consider `RepresentationModelAssemblerSupport` when the following conditions hold:

- The resource model is a concrete type extending `RepresentationModel`.
- Each item has a stable ID used in the URI.
- The self URI follows a controller-and-ID convention, such as `/api/orders/{id}`.
- Multiple assemblers share the same self-link creation rule and you want to reuse that mechanism.
- Customization primarily lies in creating the resource model and adding extra links.

Typical examples are APIs managing `Order`, `Customer`, or `Product`, where each type has an ID-based detail endpoint and a corresponding resource model. The support class reduces boilerplate for the self link while keeping domain-to-resource conversion in the assembler.

## When should you not use it?

Do not choose the support class just because it has `Support` in its name. If a resource's self URI does not follow the controller + ID convention, the automation can obscure required logic or produce semantically wrong links.

| Scenario | Better choice | Reason |
| --- | --- | --- |
| Nested URIs such as `/orders/{orderId}/items/{itemId}` | Support with URI variables overload if mapping fits; otherwise direct assembler | Self link requires both parent ID and child ID. |
| Resource has a canonical URI different from controller mapping | Direct assembler or custom link abstraction | Identifying URI cannot be derived simply from controller + ID. |
| One DTO represented at multiple endpoints with different self links | Separate assemblers per representation | Same data, but different link contexts. |
| URI needs query, tenant, or user context | Direct assembler and explicit link builder | Links depend on multiple parameters beyond ID. |
| Only wrapping a DTO with `EntityModel<DTO>` and wanting explicit control over every link | Direct `RepresentationModelAssembler` | A straightforward implementation is often easier to read. |

For nested resources, `RepresentationModelAssemblerSupport` has the `createModelWithId(id, entity, parameters...)` overload to pass additional URI variables for the controller mapping. If the route fits this convention, the support class can still be used. If the self URI needs custom logic, multiple parameter sources, or a canonical URI different from the mapping, a direct assembler with `linkTo(methodOn(...))` is easier to control.

For example, if the controller has a class-level mapping `/api/orders/{orderId}/items` and items use `/{itemId}`, the parent ID can be passed to the overload:

```java
OrderItemModel model = createModelWithId(item.getId(), item, orderId);
```

This call creates the model and self link based on the controller mapping plus the additional URI variable. Test the resulting href to confirm the order and number of variables match the mapping.

## Comparing the two implementation approaches

| Criterion | `RepresentationModelAssembler` | `RepresentationModelAssemblerSupport` |
| --- | --- | --- |
| Implementation style | Implement interface | Extend abstract support class |
| Resource creation | Create manually in `toModel` | Override `instantiateModel` |
| Self link | Add manually with link builder | Can use `createModelWithId` by controller and ID |
| URI flexibility | High, controls every parameter | Best suited for controller/resource ID convention |
| Boilerplate level | Higher if repeating self links | Lower for resources with standard URIs |
| Best suited for | Custom URIs, multiple contexts | CRUD resources with consistent IDs and mappings |

The support class is a convenience built on top of the assembler contract, not a mandatory architecture. Both approaches can produce resource models, collections, and links. Choose the approach that makes URI semantics clearest to readers of the code.

## Using a plain assembler when URI control is needed

For example, an order line item has the self URI `/api/orders/{orderId}/items/{itemId}`. Because the URI requires both IDs, the assembler can build the links explicitly:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderItemAssembler
        implements RepresentationModelAssembler<OrderItem, EntityModel<OrderItemDto>> {

    @Override
    public EntityModel<OrderItemDto> toModel(OrderItem item) {
        OrderItemDto dto = new OrderItemDto(
                item.getId(), item.getProductCode(), item.getQuantity());

        return EntityModel.of(dto,
                linkTo(methodOn(OrderItemController.class)
                        .one(item.getOrder().getId(), item.getId())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .one(item.getOrder().getId())).withRel("order"));
    }
}
```

`OrderItemDto` can be defined separately as follows:

```java
import java.util.UUID;

public record OrderItemDto(UUID id, String productCode, int quantity) {
}
```

A plain assembler makes it explicit that both `orderId` and `itemId` participate in the URI. This is the right choice when the mapping cannot be expressed cleanly via the support class's overload or when the self URI must follow custom rules. In practice, if you want to prevent the assembler from touching lazy JPA relationships, pass the parent ID in a projection or input model prepared by the service. The endpoint must also verify that the item actually belongs to the parent before returning the representation.

## Testing self links and action links

HTTP tests verify that the self link generated by `createModelWithId` matches the URI exposed by the API. Example with MockMvc:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAssemblerSupportTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void supportAssemblerCreatesSelfLinkFromControllerAndId() throws Exception {
        String id = "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042";

        mockMvc.perform(get("/api/orders/{id}", id)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href")
                        .value(endsWith("/api/orders/" + id)));
    }
}
```

The fixture must include an order with the specified ID. Add tests for both cancellable and non-cancellable orders to confirm the `cancel` relation appears conditionally. If the application runs behind a reverse proxy or has a context path, test URIs generated under realistic forwarded headers configuration; do not lock tests to a local hostname if the hostname varies across environments.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `createModelWithId(id, entity)` for nested URIs needing a parent variable | Self link lacks parent context or resolves to the wrong route. | Pass URI variables via `createModelWithId(id, entity, parameters...)` or build links explicitly. |
| Forgetting to override `instantiateModel` | Cannot instantiate the resource model with the desired type/constructor. | Implement the model instantiation method. |
| Controller mapping does not follow the ID convention | Automatic self link does not match the actual endpoint. | Check mappings or build the link explicitly. |
| Assuming support adds all business links automatically | Response only has a self link and lacks needed relations. | Add `cancel`, `items`, `customer`, or other appropriate links in `toModel`. |
| Using support for every assembler | Code is forced into an unsuitable URI convention. | Choose the plain interface when URI or context control is needed. |
| Confusing `methodOn` with invoking the controller | Misunderstands lifecycle or creates bean dependencies. | Treat `methodOn` as a mapping descriptor for URI construction. |

## Selection guidelines

- Use `RepresentationModelAssemblerSupport` when the self URI can be consistently derived from the controller and ID.
- Override `instantiateModel` to construct the right resource representation.
- Use `createModelWithId` for conventional self links; add business links separately inside `toModel`.
- Use the `createModelWithId(id, entity, parameters...)` overload for nested URIs when the controller mapping and URI variables fit; switch to a direct assembler when custom link logic is required.
- Do not let assemblers query the database or execute domain rules.
- Test actual hrefs, conditional relations, and the HAL media type.

`RepresentationModelAssemblerSupport` fits when it eliminates boilerplate without obscuring URI rules. For resources with a standard controller-and-ID self path, the support class makes assemblers cleaner; some nested routes can also use the overload passing URI variables. When URIs have custom logic or do not match the support class's conventions, a direct assembler keeps link construction transparent and easy to control.
