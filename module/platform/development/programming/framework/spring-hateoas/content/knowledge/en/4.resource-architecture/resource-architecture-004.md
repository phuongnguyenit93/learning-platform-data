# Resource State

Resource state is the current business state of a resource managed by the server and exposed through representations. In an order management API, the resource `/orders/42` may be in state `DRAFT`, `SUBMITTED`, `CONFIRMED`, `SHIPPED`, or `CANCELLED`. This state determines the data the server returns and the actions the client can take next.

Spring HATEOAS helps embed resource state into a representation with links. The server can advertise `confirm`, `cancel`, or `ship` depending on the current state and user permissions. Clients discover the next steps from the received links, while the server remains responsible for validating and enforcing business rules when a request arrives.

## Objectives

After this lesson, you will be able to:

- Distinguish between resource state, representation state, and client application state.
- Model a resource lifecycle with valid states and state transitions.
- Use `RepresentationModel`, `EntityModel`, and `RepresentationModelAssembler` to expose resources.
- Generate action links conditionally based on state and access permissions.
- Handle stale links, concurrent requests, and test state transitions.

## What Is Resource State?

A resource is a concept identified by the API via a URI. Resource state is the current data and business state of that concept. For example, order 42 might have:

```text
URI:       /orders/42
ID:        42
Status:    SUBMITTED
Version:   3
Items:     2 items
Total:     1,250,000 VND
```

The server persists this business state in its system. When a client sends `GET /orders/42`, the server builds a representation reflecting the state at the time the request is processed. The representation can include fields such as `id`, `status`, `total`, `version`, along with hypermedia links.

Do not conflate resource state with client session state. An order exists and has its own state regardless of which client is accessing it. A client might be on the order detail screen, viewing a list, or waiting for an operation result; that is client-side application state.

### Distinguishing the Three Types of State

| Concept | Where it is managed | Example |
|---|---|---|
| Resource state | Server, tied to the business resource | Order 42 is `SUBMITTED` |
| Representation state | Content sent by the server in a response | JSON with `status`, `version`, and `_links` |
| Client application state | Client, describing the current location and interaction step | User is viewing order 42 and can choose `confirm` |

REST has a stateless constraint: the server processes each request based on information in the request and the necessary resource state, without relying on an implicit client conversation session kept across requests. Stateless does not mean the server stores no data. The server still stores resource state such as orders, customers, or payments; what must not be relied upon is hidden client session state to interpret subsequent requests.

## Resource State and Business Lifecycle

State typically represents stages in a resource's lifecycle. An order may pass through these states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> CONFIRMED: confirm
    SUBMITTED --> CANCELLED: cancel
    CONFIRMED --> SHIPPED: ship
    SHIPPED --> [*]
    CANCELLED --> [*]
```

This is an illustrative workflow. Actual rules depend on the business domain. For example, a paid order might require a refund workflow instead of allowing direct cancellation.

Each state transition should specify:

- The source state from which the operation is allowed to start.
- The requested business action.
- Additional preconditions such as user permissions, inventory, or payment.
- The target state and accompanying data changes.
- The outcome when the resource is no longer in an eligible state.

| Current state | Action | Next state | Relations that can be advertised |
|---|---|---|---|
| `DRAFT` | Submit order | `SUBMITTED` | `submit`, `cancel` |
| `SUBMITTED` | Confirm | `CONFIRMED` | `confirm`, `cancel` |
| `CONFIRMED` | Ship | `SHIPPED` | `ship` |
| `SHIPPED` | Terminal state | `SHIPPED` | Read-only links as appropriate |
| `CANCELLED` | Terminal state | `CANCELLED` | Read-only links as appropriate |

An action can be constrained by both state and permissions. For instance, an order in `SUBMITTED` can be confirmed, but only staff with confirmation permission are allowed to perform it. Therefore, advertising links must evaluate both business preconditions and the current user's permissions.

## Representing State with Spring HATEOAS

Spring HATEOAS provides model classes to combine data and links:

- `RepresentationModel<T>` is the base class for representations with links.
- `EntityModel<T>` wraps a data object alongside links.
- `CollectionModel<T>` represents a collection of models and collection-level links.
- `RepresentationModelAssembler<T, D>` converts a domain object into a representation model.

Separating domain objects from representations lets the API control exposed data and generated links. For example, the `Order` object can hold business logic and internal data; `OrderView` contains only the fields clients need to read.

```java
public enum OrderStatus {
    DRAFT,
    SUBMITTED,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}

public record Order(
    long id,
    OrderStatus status,
    long version,
    long totalInVnd
) {
    public boolean canSubmit() {
        return status == OrderStatus.DRAFT;
    }

    public boolean canConfirm() {
        return status == OrderStatus.SUBMITTED;
    }

    public boolean canShip() {
        return status == OrderStatus.CONFIRMED;
    }

    public boolean canCancel() {
        return status == OrderStatus.DRAFT
            || status == OrderStatus.SUBMITTED;
    }
}

public record OrderView(
    long id,
    String status,
    long version,
    long totalInVnd
) {
    static OrderView from(Order order) {
        return new OrderView(
            order.id(),
            order.status().name(),
            order.version(),
            order.totalInVnd()
        );
    }
}
```

The `canSubmit`, `canConfirm`, `canShip`, and `canCancel` methods express the state transition conditions in this example. In a real application, rules may live in the aggregate or domain service; avoid duplicating complex rules in the controller.

The dependencies used in the following examples can be declared via interfaces as follows:

```java
interface OrderService {
    Order findById(long id);
    Order submit(long id);
    Order confirm(long id);
    Order ship(long id);
    Order cancel(long id);
}

interface OrderAccessPolicy {
    boolean canSubmitCurrentUser(Order order);
    boolean canConfirmCurrentUser(Order order);
    boolean canShipCurrentUser(Order order);
    boolean canCancelCurrentUser(Order order);
}
```

### Creating Representation Models and State-Based Links

The assembler takes an `Order`, constructs an `OrderView`, adds the `self` link, and then adds the corresponding action links. The example uses `OrderAccessPolicy` to check the current user's permissions.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    private final OrderAccessPolicy accessPolicy;

    OrderModelAssembler(OrderAccessPolicy accessPolicy) {
        this.accessPolicy = accessPolicy;
    }

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        var model = EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()
        );

        if (order.canSubmit() && accessPolicy.canSubmitCurrentUser(order)) {
            model.add(linkTo(methodOn(OrderController.class)
                .submit(order.id())).withRel("submit"));
        }

        if (order.canConfirm() && accessPolicy.canConfirmCurrentUser(order)) {
            model.add(linkTo(methodOn(OrderController.class)
                .confirm(order.id())).withRel("confirm"));
        }

        if (order.canShip() && accessPolicy.canShipCurrentUser(order)) {
            model.add(linkTo(methodOn(OrderController.class)
                .ship(order.id())).withRel("ship"));
        }

        if (order.canCancel() && accessPolicy.canCancelCurrentUser(order)) {
            model.add(linkTo(methodOn(OrderController.class)
                .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
```

`linkTo` and `methodOn` generate URIs from controller mappings. The assembler does not concatenate path strings manually. When the order state changes, the assembler rebuilds the representation and advertises only the links valid in the new state.

`OrderAccessPolicy` is an application component with methods such as `canSubmitCurrentUser`, `canConfirmCurrentUser`, `canShipCurrentUser`, and `canCancelCurrentUser`. The policy must check the permissions of the current principal. If the API does not differentiate permissions at the representation level, you can omit the policy and rely solely on state conditions.

### Controller Performing State Transitions

The controller exposes an endpoint for each operation. Each method calls the business service, receives the resource after the state transition succeeds, and returns the updated representation.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orders, OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        return assembler.toModel(orders.findById(id));
    }

    @PostMapping("/{id}/submission")
    EntityModel<OrderView> submit(@PathVariable long id) {
        return assembler.toModel(orders.submit(id));
    }

    @PostMapping("/{id}/confirmation")
    EntityModel<OrderView> confirm(@PathVariable long id) {
        return assembler.toModel(orders.confirm(id));
    }

    @PostMapping("/{id}/shipment")
    EntityModel<OrderView> ship(@PathVariable long id) {
        return assembler.toModel(orders.ship(id));
    }

    @PostMapping("/{id}/cancellation")
    EntityModel<OrderView> cancel(@PathVariable long id) {
        return assembler.toModel(orders.cancel(id));
    }
}
```

`OrderService` represents the business layer, with methods `findById`, `submit`, `confirm`, `ship`, and `cancel`. The service must verify the current state and permission to execute the operation before persisting changes. The controller only coordinates the request and converts the result into a representation.

## Client Action Discovery from Resource State

Suppose a client reads order 42 while it is in the `SUBMITTED` state. The server might return HAL like this:

```json
{
  "id": 42,
  "status": "SUBMITTED",
  "version": 3,
  "totalInVnd": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "confirm": {
      "href": "https://api.example.test/orders/42/confirmation"
    },
    "cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

After the client sends a `POST` to the `confirm` link, the server transitions the state to `CONFIRMED` and returns the new representation. The new representation can include `ship`, no longer include `confirm`, and continue to include `cancel` if business rules allow it.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring HATEOAS API
    participant D as Domain service
    C->>A: GET /orders/42
    A->>D: Read order 42
    D-->>A: Order in SUBMITTED state
    A-->>C: Representation with confirm and cancel
    C->>A: POST href of confirm
    A->>D: Validate and confirm order
    D-->>A: Order in CONFIRMED state
    A-->>C: New representation with ship
```

The client does not need to build the URI for `confirm` or derive every path from the ID. The client reads the relation advertised by the server and follows the `href`. The meaning of relations such as `confirm`, `cancel`, and `ship` should be documented stably in the API contract or profile so clients know how to use them. Short names in the example aid readability; public APIs should identify custom relations with URIs or CURIEs according to the chosen hypermedia convention.

## Action Links Describe Current Capabilities

An action link informs the client which transitions the server is advertising from the current representation. It helps the client UI decide which buttons or operations to display. However, a link is not a permanent execution permit and does not replace business validation.

This scenario can occur:

1. A client reads an order in the `SUBMITTED` state and receives the `confirm` link.
2. Another staff member confirms the order first.
3. The first client sends a request using the `confirm` link it previously read.
4. The server sees that the order is already `CONFIRMED` and rejects the duplicate transition.

The server should return an appropriate status code, typically `409 Conflict` for a business state conflict. If the resource does not exist, it can return `404 Not Found`; if the user lacks permission, it returns `403 Forbidden` or applies the appropriate security policy.

Therefore, validate transition conditions in the business layer at the time the command is processed. Do not rely solely on the fact that the client saw the link in a previous response.

## Resource State, Permissions, and Caching

Representations can vary according to resource state and user permissions. Two users reading the same `/orders/42` may receive different links: a sales representative may see `cancel`, whereas a read-only user may see only `self`.

This affects caching. If a response contains links that depend on the user or access permissions, a shared cache must not serve one user's representation to another. Configure an appropriate cache policy, such as `Cache-Control: private` or `no-store` when responses should not be cached publicly. If a cache may store a representation briefly, configure proper validators and revalidation so clients do not act on stale links.

For frequently changing resources, ETags help clients detect when a representation has changed. Clients can send `If-None-Match` when re-reading a representation to validate caches. For update operations, `If-Match` can require the server to execute only if the resource version still matches, helping detect concurrent updates. ETags and conditional requests must be implemented consistently on the server; simply adding a `version` field to JSON does not automatically enable HTTP conditional requests.

## Testing Resource State and Links

Tests should verify both state data and advertised relations. Example using MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @MockBean
    OrderAccessPolicy accessPolicy;

    @BeforeEach
    void setUp() {
        given(orders.findById(42L)).willReturn(
            new Order(42L, OrderStatus.SUBMITTED, 3L, 1_250_000L)
        );
        given(accessPolicy.canConfirmCurrentUser(any(Order.class))).willReturn(true);
        given(accessPolicy.canCancelCurrentUser(any(Order.class))).willReturn(true);
    }

    @Test
    void submittedOrderPublishesConfirmAndCancel() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("SUBMITTED"))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.confirm.href").exists())
            .andExpect(jsonPath("$._links.cancel.href").exists())
            .andExpect(jsonPath("$._links.ship").doesNotExist());
    }
}
```

The test slice imports the assembler and mocks `OrderService` and `OrderAccessPolicy`; the stubbed data places the order in the `SUBMITTED` state. Additional cases to cover:

- A `DRAFT` order has `submit` and `cancel`, and does not have `ship`.
- A `CONFIRMED` order has `ship`, and does not have `confirm`.
- A `CANCELLED` order does not advertise transition actions that are no longer valid.
- Users lacking permission do not receive restricted action links.
- Requests following a stale link are rejected once the state has changed.
- After a successful state transition, the response contains the representation and links for the new state.

A good integration test extracts the URI from `href` in the response and invokes that URI. This verifies the hypermedia flow from discovery to state transition, rather than checking hardcoded paths in the test.

## Common Mistakes

| Practice | Consequence | Solution |
|---|---|---|
| Confusing statelessness with the server storing no resource state | Misunderstands the REST constraint | Store resource state on the server; keep requests independent of implicit client sessions |
| Returning all actions regardless of state | Clients see invalid operations | Generate links based on state transition preconditions |
| Only hiding buttons in the client UI | Other clients can still invoke invalid endpoints | Server always validates state and permissions in the business layer |
| Assuming stale links remain valid | Requests may arrive after the resource has changed | Handle conflicts, check versions, or use conditional requests |
| Returning persistence entities directly in responses | Easy to leak internal fields and couple API to storage | Create separate DTOs and assemblers for representations |
| Caching permission-dependent representations without distinguishing users | May serve one user's links to someone else | Configure appropriate cache policies and validators |

## Key Takeaways

Resource state is the business state that the server manages for a resource. A representation reflects that state at response time and can include links describing currently available actions. Spring HATEOAS helps build representations with `RepresentationModel`, `EntityModel`, and assemblers, then advertise relations based on state and user permissions. Clients follow the provided links to continue interacting. The server must still revalidate every state transition, handle stale or concurrent requests, and protect representations with appropriate cache policies.
