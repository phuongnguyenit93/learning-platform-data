# Model assembler

In Spring HATEOAS, a **model assembler** is a component that converts a domain object or DTO into a hypermedia representation for a REST API. The assembler builds the response model, places the exposed data into it, and attaches links such as `self`, `customer`, `items`, or `cancel`. As a result, controllers can focus on accepting requests and orchestrating business operations, while representation-building rules are organized in one reusable place.

Spring HATEOAS defines the `RepresentationModelAssembler<T, D>` interface for this purpose. `T` is the input type, usually an entity or DTO; `D` is the output representation type and must extend `RepresentationModel`. The core `toModel(T)` method converts one input object into one representation. The interface also provides a method to build a collection model from multiple objects.

## 1. Why is a model assembler needed?

Suppose you have an order management API. A controller needs to return an order along with `self`, `customer`, and `items` links. If each handler constructs `EntityModel`, transforms data, and builds links on its own, this logic gets duplicated across detail, search, and list endpoints. When a relation or response structure changes, the team has to update multiple places and risks producing inconsistent representations.

An assembler centralizes those conversion rules:

```mermaid
flowchart LR
    A[Domain object / DTO] --> B[RepresentationModelAssembler]
    B --> C[Representation data]
    B --> D[Hypermedia links]
    C --> E[EntityModel / Custom model]
    D --> E
    E --> F[Controller response]
```

An assembler is typically responsible for:

- Selecting data from an entity or DTO to include in the response.
- Creating the appropriate representation type, such as `EntityModel<OrderModel>`.
- Adding the `self` link and links to related resources.
- Adding action links when resource state permits.
- Building collection representations using the same rule for each element.

Centralizing this logic ensures endpoints represent the same resource type under a consistent contract. When renaming a relation or adding a field to the representation, the change can be made in one place.

## 2. The RepresentationModelAssembler interface

The interface lives in the `org.springframework.hateoas.server` package:

```java
public interface RepresentationModelAssembler<T, D extends RepresentationModel<?>> {

    D toModel(T entity);

    // The interface also provides a default method to build a collection model.
}
```

The two generic parameters define the conversion boundary:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `T` | Input object type | `Order`, `OrderView` |
| `D` | Output hypermedia representation type | `EntityModel<OrderRepresentation>`, `OrderModel` |

If using `EntityModel<T>`, the assembler wraps data in a model that can hold links. If a custom response structure is needed, you can create a class extending `RepresentationModel` and use that class as type `D`.

The `toModel` method should produce a deterministic result from the input object and the context needed to build the representation. Do not turn an assembler into a place that manages transactions, updates entities, or decides core business rules. An assembler can read already-computed state from the domain object or DTO to decide which links to advertise.

## 3. Creating a representation and links for a single resource

Suppose the application has a domain object `Order` with `getId()`, `getStatus()`, `canBeCancelled()`, and `getCustomerId()` methods. The DTO exposed by the API is defined separately:

```java
import java.util.UUID;

public record OrderRepresentation(
        UUID id,
        String status,
        boolean cancellable) {

    static OrderRepresentation from(Order order) {
        return new OrderRepresentation(
                order.getId(),
                order.getStatus().name(),
                order.canBeCancelled());
    }
}
```

The assembler converts `Order` into `EntityModel<OrderRepresentation>` and creates links with `WebMvcLinkBuilder`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        EntityModel<OrderRepresentation> model = EntityModel.of(
                OrderRepresentation.from(order),
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.getCustomerId())).withRel("customer"),
                linkTo(methodOn(OrderItemController.class)
                        .allForOrder(order.getId())).withRel("items"));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        return model;
    }
}
```

In the example:

- `@Component` registers the assembler so Spring can inject it into controllers.
- `OrderRepresentation.from(order)` selects public data from the domain object.
- `EntityModel.of(...)` creates the representation and accepts the initial links.
- `linkTo(methodOn(...))` builds URIs from controller mappings and handler methods.
- `withSelfRel()` creates the `self` relation; `withRel("customer")` and `withRel("items")` create business relations.
- `cancel` is added only when the order can currently be cancelled.

The `Order`, `OrderController`, `CustomerController`, and `OrderItemController` classes along with the referenced handlers belong to a hypothetical application. When applying this pattern, handler parameter types and return types must match the calls in `methodOn(...)`.

`methodOn(...)` creates a proxy to describe the handler invocation for link building; it does not execute the controller's business logic. `linkTo(...)` uses Spring MVC mappings to generate URIs. This avoids manual path-string concatenation across multiple places.

## 4. Using an assembler in a controller

Once the assembler exists, the controller can inject it via constructor and call `toModel`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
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

    @PostMapping("/{id}/cancellation")
    ResponseEntity<EntityModel<OrderRepresentation>> cancel(@PathVariable UUID id) {
        Order updated = orderService.cancel(id);
        return ResponseEntity.ok(assembler.toModel(updated));
    }
}
```

The controller still performs the steps required for the request: reading path variables, calling the service, and choosing the HTTP response. Building the representation and links is delegated to the assembler. After the cancellation operation, the controller passes the updated state returned from the service to the assembler so the response accurately reflects currently available actions.

The assembler does not replace the service. `orderService.cancel(id)` must still check permissions, current state, and business rules before updating the order. Omitting the `cancel` link from the response only informs the client that the action is not currently advertised; it is not a security mechanism.

## 5. Building collection representations

A list endpoint typically needs to apply the same rules to every item. `RepresentationModelAssembler` provides the default `toCollectionModel(...)` method, which takes an `Iterable` and converts each element via `toModel(...)`.

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

@GetMapping
CollectionModel<EntityModel<OrderRepresentation>> all() {
    CollectionModel<EntityModel<OrderRepresentation>> model =
            assembler.toCollectionModel(orderService.findAll());

    model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    return model;
}
```

Here, each order is converted into `EntityModel<OrderRepresentation>` via `toModel`. Then the controller adds the `self` link at the collection level. Links like `next`, `prev`, `first`, or `last` can be added if the API supports pagination. Those links should preserve search, filter, and sort parameters so the client continues the same query.

For large collections, use the application's pagination mechanism instead of loading all data into memory just to call `toCollectionModel`. You can fetch one page from the service, build representations for items in that page, and add navigation links based on current page metadata.

## 6. Assemblers with a custom RepresentationModel

Using `EntityModel` is not mandatory. When a response type with a custom structure is needed, you can extend `RepresentationModel`:

```java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;

class OrderModel extends RepresentationModel<OrderModel> {

    private UUID id;
    private String status;

    OrderModel(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

The assembler can return `OrderModel` directly:

```java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class CustomOrderAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(), order.getStatus().name());

        model.add(linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());

        return model;
    }
}
```

A custom type is suitable when the response has many fields or a dedicated structure and the application wants explicit control over serialized data. `EntityModel` fits when you only need to wrap an existing DTO with links. Choose the simplest type that meets the response contract, avoiding creating extra classes solely to wrap data without clear benefit.

## 7. Responsibility boundaries of an assembler

An assembler is a transformation and hypermedia representation-building layer. To stay maintainable, keep clear boundaries between the assembler, controller, and service:

| Component | Primary responsibility |
| --- | --- |
| Controller | Receive HTTP requests, call services, and return HTTP responses |
| Service/domain | Execute business rules, validate conditions, and transition state |
| Assembler | Convert domain objects/DTOs into representations and build links |
| Representation/DTO | Define public data sent to the client |

An assembler can rely on information already computed in the domain object or DTO to decide which links appear. For example, `canBeCancelled()` can reflect a domain rule. If making that decision requires querying data, checking permissions, or executing complex transactions, handle it in the service or an appropriate business component before passing data to the assembler.

An assembler should not:

- Update entities or write data to the database.
- Execute business transactions such as cancelling orders, processing payments, or approving requests.
- Enforce access control solely by adding or omitting links.
- Call services repeatedly per field to fetch scattered data, causing N+1 queries.
- Construct URIs by concatenating strings when controller mappings can be referenced.

If related data is needed to build links, prepare that data via a service or an appropriate DTO. This keeps the assembler easy to test and avoids unexpected query load.

## 8. Testing a model assembler

An assembler can be unit-tested by creating a sample domain object, calling `toModel(...)`, and verifying the data and relation list. Tests should verify both business states, such as a cancellable order and a non-cancellable order.

Unit test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.hateoas.EntityModel;
import org.junit.jupiter.api.Test;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler = new OrderModelAssembler();

    @Test
    void addsCancelLinkWhenOrderCanBeCancelled() {
        Order order = OrderFixture.pendingOrder();

        EntityModel<OrderRepresentation> model = assembler.toModel(order);

        assertThat(model.getContent()).isNotNull();
        assertThat(model.getLink("self")).isPresent();
        assertThat(model.getLink("customer")).isPresent();
        assertThat(model.getLink("items")).isPresent();
        assertThat(model.getLink("cancel")).isPresent();
    }
}
```

`OrderFixture.pendingOrder()` is an illustrative fixture that must be provided in real tests. There should also be a test case for a non-cancellable order confirming that the `cancel` relation does not appear. If you want to verify full URIs, configure an appropriate Spring MVC environment and assert `href` against expected mappings.

Integration testing with `MockMvc` verifies that the assembler is invoked in the controller flow and the result is serialized in the expected media type, such as HAL:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._links.items.href").exists());
```

Verify specific URIs and relations, not merely that a link exists. For action links, test that the response changes with resource state and that the endpoint still rejects invalid requests if the client calls that URI directly.

## 9. Common mistakes and how to avoid them

**Putting all logic in the controller:** the controller converts DTOs, builds links, and checks conditions, causing duplicated logic. Move shared representation-building logic into an assembler.

**Confusing an assembler with a plain mapper:** a mapper only converts data; `RepresentationModelAssembler` also constructs hypermedia representations and links. You can use a mapper to create DTOs inside an assembler if the application wants to separate the two steps.

**Returning entities directly:** entities often contain persistence details and internal relationships. Use DTOs or dedicated representations to control exposed data and prevent unintended serialization.

**Inconsistent relations:** using `customer` in one place and `client` in another for the same meaning. Standardize relations as part of the API contract.

**Skipping business checks because a link is hidden:** clients can cache old links or call URIs directly. Services must still validate permissions and state when requests arrive.

**Assembler querying too much data:** fetching individual relations while building each model can cause N+1 queries. Prepare projections or required data before calling the assembler.

## 10. Implementation checklist

- Choose explicit input type `T` and representation type `D` for the assembler.
- Place the assembler in its own component and inject it into controllers via constructor.
- Convert domain objects or DTOs into representations with appropriate public data.
- Build `self` and related links using controller mappings.
- Advertise action links only when appropriate for the resource's current state.
- Use `toCollectionModel(...)` for collections when suitable and add collection-level links.
- Keep business logic and authorization in services/domain, not delegated to links or assemblers.
- Test data, relations, URIs, and different state cases.
- Confirm responses are serialized in the media type advertised by the API, such as `application/hal+json`.

When used properly, `RepresentationModelAssembler` establishes a clear boundary between business data and hypermedia representation. Controllers can return consistent models across endpoints, clients discover relations and actions from links, and services remain responsible for enforcing business rules on every request.
