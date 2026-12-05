# Resource Action

## Objectives

In a hypermedia-enabled REST API, a resource not only provides current data but can also indicate which actions a client is allowed to discover next. A pending order may allow cancellation; a delivered order may allow confirming delivery or requesting a return. Spring HATEOAS helps express these actions via link relations and affordances attached to representations.

After this lesson, you will be able to:

- Distinguish between resources, resource state, actions, and action-describing links.
- Choose how to model actions using state-transition endpoints or sub-resources.
- Use link relations and affordances in Spring HATEOAS to advertise available actions.
- Design actions according to HTTP semantics and business state.
- Test link presence, affordance metadata, and server rejection of invalid actions.

## Actions in Resource Architecture

A REST resource is an object that a client can reference via a URI. A representation describes part of the resource's state at the time the request is answered. An action is an operation that can change state or create a related resource. Hypermedia allows the server to advertise paths to next steps suitable for the current state.

For example, an order can move through these states:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: confirm
    PENDING --> CANCELLED: cancel
    CONFIRMED --> SHIPPED: ship
    SHIPPED --> DELIVERED: deliver
    DELIVERED --> [*]
    CANCELLED --> [*]
```

When an order is `PENDING`, the representation can advertise `confirm` and `cancel` links. Once the order is `SHIPPED`, those two actions are no longer appropriate; instead, the API can advertise `track` or `confirm-delivery`. Clients rely on link relations to discover current capabilities rather than inferring them from state or assembling URLs manually.

This does not mean a link is execution permission. A link merely describes a capability the server is advertising. When the actual request arrives, the server must still authenticate the caller, check permissions, inspect the latest state, and apply business rules. State can change after the representation is fetched, so the endpoint must handle cases where the action is no longer valid, typically through a domain error mapped to `409 Conflict` or an appropriate status.

## Link Relations Describing Actions

A link consists of a target URI and a relation (`rel`) indicating what the link means for the current resource. Standard relations like `self`, `next`, and `prev` carry well-known meanings; domain actions like `cancel`, `approve`, and `ship` are typically custom relations defined by the API.

Example HAL representation:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/api/orders/order-42" },
    "confirm": { "href": "/api/orders/order-42/confirmation" },
    "cancel": { "href": "/api/orders/order-42/cancellation" }
  }
}
```

The client looks up the `cancel` relation to obtain the URI for the cancel action. If the path changes, the client can still find the link by relation. So custom relations can be understood consistently across clients, name them clearly, document their semantics, and keep those meanings consistent across API versions. In ecosystems requiring namespaces or richer relation descriptions, you can use CURIEs or URI relations per API policy.

A plain HAL link primarily conveys a URI and a relation. It does not fully describe the HTTP method, request content type, or fields the client must send. If clients need that information to perform the action without relying on external documentation, expose affordances using an affordance-capable hypermedia format such as HAL-FORMS.

## Choosing How to Model Actions

Not every action needs to become an independent resource. Consider domain semantics and the lifecycle of the action's outcome.

| Modeling approach | Example URI | When it fits |
|---|---|---|
| State-transition action on a resource | `POST /orders/{id}/cancellation` | Canceling an order is a business operation attached to the order; the primary outcome is the new order state. |
| Creating a sub-resource representing the outcome | `POST /orders/{id}/cancellations` | The cancellation request or record has its own lifecycle, needing a URI, status, timestamp, and independent access. |
| Updating the resource representation | `PATCH /orders/{id}` | The client partially updates allowed resource attributes under a clear PATCH contract. |
| Replacing a representation at a known URI | `PUT /orders/{id}/delivery-address` | The client sets the state of a sub-resource at a defined URI; the operation is idempotent per PUT semantics. |
| Deleting a resource | `DELETE /orders/{id}` | The business action truly deletes the resource and the API permits clients to do so. |

For business operations such as approving, canceling, or publishing, an endpoint with explicit semantics is often easier to govern than letting clients update an arbitrary status field directly. For example, `POST /orders/42/cancellation` expresses the intent to cancel and lets the server check cancellation preconditions, record a reason, emit events, and update state in a single use case.

If an action creates an artifact with its own identity and lifecycle, consider modeling that artifact as a resource. For example, `POST /orders/42/cancellations` can create a cancellation request and return `201 Created` with `Location` pointing to the request resource. The client can then track the request's status via its URI.

Choose the HTTP method according to HTTP semantics:

- `GET` is for reading and must be safe; never use GET to execute state-changing operations.
- `POST` is commonly used to submit commands or create resources when the server determines the outcome or URI.
- `PUT` replaces state at a known URI and is idempotent.
- `PATCH` applies partial modifications according to the PATCH format and rules published by the API.
- `DELETE` requests resource deletion; repeating the request should not produce new side effects beyond deletion.

POST is not guaranteed to be idempotent. For actions that may be retried due to timeouts or retries, consider idempotency keys, unique request IDs, or appropriate URI and semantic design to prevent duplicate processing. Whichever method you choose, the API must return a clear enough status and representation for the client to understand the outcome.

## Building Action Links with Spring HATEOAS

Spring HATEOAS lets an assembler attach links to controller methods using `linkTo` and `methodOn`. The assembler should advertise only actions valid for the resource's state. The example below assumes `Order` has `canBeCancelled()` and `OrderResponse.from(order)` maps domain data into a DTO.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        EntityModel<OrderResponse> model = EntityModel.of(OrderResponse.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        if (order.canBeCancelled()) {
            Link cancelLink = linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null))
                    .withRel("cancel");
            model.add(cancelLink);
        }

        return model;
    }
}
```

`methodOn` creates a proxy invocation so Spring HATEOAS can inspect the controller's mapping; it does not execute the use case. The `cancel` link is added only when the current state permits cancellation. When the order cannot be canceled, the representation still includes `self` but does not advertise the `cancel` relation.

The controller defines the corresponding endpoints:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> findById(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<EntityModel<OrderResponse>> cancel(
            @PathVariable UUID id,
            @RequestBody CancelOrderRequest request) {

        Order updatedOrder = orderService.cancel(id, request.reason());
        return ResponseEntity.ok(assembler.toModel(updatedOrder));
    }
}

record CancelOrderRequest(String reason) {
}
```

The service is responsible for validating state and business permissions before executing the cancellation. If the order is already shipped or canceled, the service rejects the action per domain rules; the controller or exception handler maps that error to the appropriate HTTP response. Never rely on whether the `cancel` link appeared in a previous response to skip these checks.

## Describing Operations with Affordances

Affordances add information about how to perform an action, such as the HTTP method and input data expected by the endpoint. Spring HATEOAS can attach an affordance to a link using `andAffordance(afford(...))`. For example, the assembler can describe the order cancellation link along with the POST endpoint accepting `CancelOrderRequest`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        EntityModel<OrderResponse> model = EntityModel.of(OrderResponse.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        if (order.canBeCancelled()) {
            Link cancel = linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null))
                    .withRel("cancel")
                    .andAffordance(afford(methodOn(OrderController.class)
                            .cancel(order.getId(), null)));
            model.add(cancel);
        }

        return model;
    }
}
```

The affordance is derived from the handler method's mapping and signature. `@PostMapping` specifies the HTTP method, while `@RequestBody CancelOrderRequest` specifies the input type. When serialized using an affordance-capable format like HAL-FORMS, the response can expose form metadata and input properties so clients can construct valid requests.

In a Spring Boot application using the HATEOAS starter, configure or negotiate the hypermedia media type supported by clients. With manual Spring HATEOAS configuration, you can enable the corresponding hypermedia type, such as `HypermediaType.HAL_FORMS`. Plain HAL JSON links can still express URIs and relations, but you should not expect them to carry full affordance descriptions automatically. Test the exact media type and affordance structure that clients will receive.

## Testing Available and Rejected Actions

Representation tests should verify that actions appear accurately based on resource state. Example using MockMvc and HAL JSON:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.cancel.href").exists());

mockMvc.perform(get("/api/orders/{id}", shippedOrderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

In addition to testing links, test the endpoints directly: send a POST to cancel a pending order to confirm the state updates; send a POST to cancel a shipped order to confirm the server returns an appropriate error; send a request from an unauthorized user to confirm authorization is still enforced. For HAL-FORMS, add assertions for the media type and form metadata such as method, target, and input properties per the client contract.

An important scenario is state changing between the moment the client reads a representation and when it executes the action. For example, a client sees the `cancel` link, while another process transitions the order to `SHIPPED`. The cancel request must be rejected based on the latest state. That is why checks inside the service/domain layer are mandatory even though the assembler already filtered the links.

## Common Mistakes

- **Using GET to execute actions:** GET must be safe; use POST or an appropriate method for state transitions.
- **Treating links as access permissions:** links help discover actions, while the server must still authenticate and authorize at the endpoint.
- **Advertising every action in every state:** clients will receive options that cannot be executed. Build links based on current state and context.
- **Checking state only in the assembler:** representations can become stale immediately after creation. The service/domain layer must re-verify on execution.
- **Using undocumented custom relations:** clients cannot understand names like `do-it` or `action1`. Use stable, meaningful names and document the contract clearly.
- **Confusing HAL links with affordances:** plain links do not fully describe methods and inputs. Use affordances with an affordance-capable format if clients need that metadata.
- **Creating sub-resources for every operation:** create an independent resource only when the action outcome has an identity or lifecycle that needs separate management.
- **Ignoring retries and duplicate requests:** for POST requests with side effects, consider idempotency keys or duplicate-prevention mechanisms.

## Process for Designing a Resource Action

1. Identify the resource and valid states in its business lifecycle.
2. List the actions available in each state and their corresponding permission conditions.
3. Choose the endpoint model based on semantics: state transition, sub-resource creation, update, or deletion.
4. Pick the semantically right HTTP method and define request/response bodies, status codes, errors, and retry policies.
5. Define stable link relations; add conditional links in the assembler and affordances if clients need interaction metadata.
6. Test representations across states, test endpoints across permissions, and test cases where state changes before the action executes.

Resource actions let an API clearly express the next steps permitted by the server at the moment a representation is built. By combining link relations, affordances, and server-side business validation, Spring HATEOAS enables clients to navigate according to a resource's actual capabilities without hardcoding the entire state machine and endpoint paths.
