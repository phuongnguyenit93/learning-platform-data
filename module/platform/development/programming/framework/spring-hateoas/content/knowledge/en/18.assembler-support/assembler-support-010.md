# When to write a custom assembler

In Spring HATEOAS, an assembler converts a business object into a representation that a REST API exposes to clients. Not every endpoint needs a dedicated assembler class. When a response is just a simple DTO with no links, the controller can return the DTO directly. When a response only needs a few simple links in one place, you can create an `EntityModel` right inside the controller. Write a custom assembler when data conversion and link creation become reusable representation rules, involve business conditions, or need independent testing.

`RepresentationModelAssembler<T, D>` provides the common contract for this: `T` is the source object type, and `D` is the target representation type. The `toModel(T)` method converts a single item; the default `toCollectionModel(...)` method applies the same rule to a collection. Writing an assembler creates a clear boundary between business data and the API's hypermedia contract.

## Three options when building responses

Before creating an assembler, determine the complexity and reusability of the response.

| Approach | When it fits | Example |
|---|---|---|
| Return a DTO directly | Response contains only data, no hypermedia links needed | Internal endpoint returning simple processing status |
| Create `EntityModel` in the controller | A single endpoint with a few static links, short non-repeated representation logic | Small endpoint returning one resource with `self` |
| Write a custom assembler | Multiple links, DTO mapping, state-based conditions, or the same representation used across endpoints | Multiple endpoints returning an order with `self`, `customer`, `cancel` |

Example of a DTO that needs no hypermedia:

```java
import org.springframework.web.bind.annotation.GetMapping;

public record HealthResponse(String status, String version) {}

@GetMapping("/health")
public HealthResponse health() {
    return new HealthResponse("UP", "1.0");
}
```

There is no need to create an assembler just to wrap a DTO without links. If the API needs navigation capabilities, you can use `EntityModel` directly when link-building logic is genuinely minimal:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@GetMapping("/{id}")
public EntityModel<CustomerResponse> one(@PathVariable UUID id) {
    Customer customer = service.findRequired(id);
    CustomerResponse content = mapper.toResponse(customer);

    return EntityModel.of(
            content,
            linkTo(methodOn(CustomerController.class).one(id)).withSelfRel()
    );
}
```

If only one endpoint uses this representation and there are no complex rules, adding an extra assembler class may not bring significant benefit. Once the same logic appears in multiple places or begins accumulating conditions, extract it.

## Signs you should write a custom assembler

### 1. Multiple endpoints need the same representation

A resource can be returned from a detail endpoint, search results, a featured list, or another workflow. If endpoints need the same data fields and the same links, an assembler lets them share a single rule.

For example, every order response needs:

- Exposed fields such as ID, status, and total amount.
- A `self` link to the order detail endpoint.
- A `customer` link to the associated customer.
- A `cancel` link when the order can still be cancelled.

If every controller builds fields and links manually, one endpoint might forget `customer`, while another might still expose `cancel` after the order has been delivered. An assembler centralizes representation logic to prevent unintended discrepancies.

### 2. Domain object to DTO mapping has multiple rules

Domain objects often contain data for internal processing, whereas the API should expose only a subset. When conversion involves calculations, normalization, or contract-based field selection, an assembler is a suitable place to perform representation mapping.

For example, `Order` may hold payment details, shipping data, and internal notes. `OrderResponse` exposes only ID, status, total, and creation date. The assembler converts the domain object to this DTO before attaching links.

If DTO mapping becomes too complex, extract the data transformation to a dedicated mapper and let the assembler focus on building representations and links. An assembler does not need to own every conversion rule across the entire domain.

### 3. Links depend on current state or capabilities

Certain action links are only valid in specific states. For example, a `PENDING` order may have `cancel`; a `SHIPPED` order may have `tracking`; a `DELIVERED` order may have `review`.

The assembler can add links based on state:

```java
if (order.canBeCancelled()) {
    model.add(linkTo(methodOn(OrderController.class).cancel(id))
            .withRel("cancel"));
}
```

When a client sees the `cancel` relation, it knows the server is advertising that interaction for the current order. When the link is absent, the client can hide the corresponding action. The endpoint must still authenticate permissions and verify state when receiving a request; the link only describes capabilities advertised at the time the response was created.

If capabilities depend on user permissions, do not let the assembler guess permissions by duplicating security rules. Supply precomputed capability flags from a service or authorization layer, or use a dedicated collaborator if the architecture calls for it. Enforcement still belongs on the server at the endpoint.

### 4. Representation rules need independent testing

When an assembler decides which fields appear, which relations are added, or when an action link is hidden, those rules should have dedicated unit tests. A well-structured assembler makes it straightforward to test cases such as:

- A pending order includes the `cancel` link.
- A delivered order omits the `cancel` link.
- A resource with a related customer includes the `customer` link.
- The representation does not expose internal domain object fields.

If link-building logic is a single line with no reuse, testing directly at the controller may suffice. A dedicated assembler is worthwhile when it creates an independently testable and maintainable unit of behavior.

## Example: an assembler for orders

Suppose the API exposes a DTO:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderResponse(
        UUID id,
        String status,
        BigDecimal total,
        Instant createdAt
) {}
```

The assembler converts `Order` into `EntityModel<OrderResponse>` and adds the required links:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        UUID id = order.getId();

        OrderResponse content = new OrderResponse(
                id,
                order.getStatus().name(),
                order.getTotal(),
                order.getCreatedAt()
        );

        EntityModel<OrderResponse> model = EntityModel.of(
                content,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );

        if (order.getCustomerId() != null) {
            model.add(linkTo(methodOn(CustomerController.class)
                    .one(order.getCustomerId())).withRel("customer"));
        }

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

This assembler has clear reasons to exist: content mapping, multiple links, and conditional logic for `customer` and `cancel` links. Endpoints returning orders can share `toModel(...)`.

The controller keeps responsibility for request coordination:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        return assembler.toModel(service.findRequired(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderResponse>> all() {
        return assembler.toCollectionModel(service.findAll())
                .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancel")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

The detail endpoint uses `toModel(...)`. The collection endpoint uses `toCollectionModel(...)`, so each item is still converted under the same rule. The `self` link added afterward is the collection's link pointing to the list of orders.

## When should you not write a custom assembler?

An assembler is a useful abstraction, not a mandatory rule for every response. A dedicated assembler may not be necessary in the following cases:

- The response is simply a plain DTO with no hypermedia links.
- A single endpoint creates an `EntityModel` with one or two simple links.
- Mapping only copies a few fields with no reusable logic or representation conditions.
- Creating an assembler splits a small class into multiple abstractions without improving reuse or testability.

In those situations, using a DTO or building `EntityModel` directly makes the control flow easier to read. You can extract an assembler later when representation rules grow or are reused across multiple places.

## Avoiding turning the assembler into a business service

The assembler is responsible for representation, not orchestrating entire business workflows. Avoid letting the assembler:

- Query multiple repositories itself to look up related data.
- Perform state updates or invoke write operations.
- Enforce authorization itself instead of the security/service layer.
- Contain long business workflows or decisions unrelated to representation.

If extra data is needed to build links, the service can return a projection or an object holding the required data and capabilities. The assembler receives ready-to-use data and converts it into a representation. This avoids N+1 queries when building collections and keeps the assembler predictable and easy to test.

For example, instead of the assembler calling `customerRepository.findById(...)` for each order, the service can batch-fetch related data and provide `customerId` on the input object. The assembler simply uses that ID to build the `customer` link.

## One assembler or multiple assemblers?

Each domain type does not have to have only one assembler. A single domain object can be represented from multiple perspectives:

| Representation | Content | Typical links |
|---|---|---|
| `OrderDetailModel` | Order details | `self`, `customer`, `items`, action links |
| `OrderSummaryModel` | Summary fields for listings | `self`, `details` |
| `OrderAdminModel` | Data for administrative views | Admin links based on permissions and state |

If representations differ in data fields or link semantics, create separate assemblers such as `OrderDetailAssembler` and `OrderSummaryAssembler`. Avoid a single assembler with multiple boolean flags like `includeAdminFields`, `summaryOnly`, or `includeActions`, because callers struggle to know which response contract will be produced.

If two assemblers differ by only a few links for the same representation, extract a small helper or collaborator. Keep the structure simple and let the assembler's name clearly express the kind of representation it produces.

## Testing assemblers

Unit tests can verify content and relations without running the entire application. For example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler = new OrderModelAssembler();

    @Test
    void addsCancelLinkWhenOrderIsPending() {
        Order order = OrderFixtures.pendingOrder();

        EntityModel<OrderResponse> model = assembler.toModel(order);

        assertEquals(order.getId(), model.getContent().id());
        assertTrue(model.hasLink(IanaLinkRelations.SELF));
        assertTrue(model.hasLink("cancel"));
    }

    @Test
    void omitsCancelLinkWhenOrderIsShipped() {
        Order order = OrderFixtures.shippedOrder();

        EntityModel<OrderResponse> model = assembler.toModel(order);

        assertFalse(model.hasLink("cancel"));
    }
}
```

`OrderFixtures` represents the application's test data factory. Because the assembler uses `WebMvcLinkBuilder`, unit tests calling `toModel(...)` directly need an appropriate request context. You can configure a request context in the test or use MockMvc to verify the final URIs generated from controller mappings.

HTTP tests should verify the actual HAL response:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists());
```

Unit tests protect conversion rules and link conditions; integration tests protect mappings, serialization, and the HTTP contract received by clients.

## Quick decision table

| Question | If the answer is "Yes" | Recommended action |
|---|---|---|
| Does the response need hypermedia links? | Yes | Use `EntityModel` or a representation extending `RepresentationModel` |
| Does only one endpoint have a few simple links? | Yes | You can build the model directly in the controller |
| Do multiple endpoints share the same representation rules? | Yes | Write a custom assembler |
| Do links depend on state or capabilities? | Yes | Place link exposure logic in the assembler, obtaining capabilities from the appropriate business layer |
| Does the same domain object have multiple response contracts? | Yes | Create a separate assembler for each representation |
| Does the assembler need to query data or execute business logic? | Yes | Move that work to the service/use case before calling the assembler |

## Decision and implementation workflow

1. Determine whether the response needs hypermedia or only a DTO.
2. If links are needed, evaluate whether the logic is small enough to stay directly in the controller.
3. If mapping, links, or representation conditions are reused, create a dedicated assembler.
4. Choose a DTO or representation model aligned with the client contract.
5. Implement `RepresentationModelAssembler<T, D>` and centralize logic in `toModel(...)`.
6. Use `toCollectionModel(...)` to reuse item rules when building collections.
7. Keep data queries, permissions, and business rules in services or dedicated layers.
8. Test content, relations, URIs, and cases where links appear or disappear.

## Conclusion

Write a custom assembler when a resource type has representation rules that are complex enough, reused, or need independent testing. `RepresentationModelAssembler<T, D>` centralizes mapping from domain objects to representations and creating item links; `toCollectionModel(...)` extends the same rule to collections. For small and simple responses, a DTO or an inline `EntityModel` remains appropriate. Keeping assemblers focused on representation while letting services handle queries, permissions, and business logic makes Spring HATEOAS APIs easier to read and evolve.
