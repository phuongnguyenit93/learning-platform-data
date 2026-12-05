# Action Links

## Objectives

After this lesson, you will be able to add links leading to an action in `EntityModel`, create links based on controller mappings, advertise actions only when resource state allows, distinguish standard action links from affordances that describe HTTP methods and input data, and test those links in hypermedia responses.

## 1. Why does a resource need action links?

Suppose a client reads an order. The response contains the order ID and status `PENDING`. A user can cancel the order while it is still pending. If the client constructs `/orders/42/cancel` itself, it must know the endpoint structure and business rules beforehand.

With Spring HATEOAS, the server can advertise a link with the `cancel` relation inside the order representation. The client reads that link to discover the action's target. Once the order is delivered or cancelled, the server can omit this link from the response.

Example HAL response:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "cancel": {
      "href": "/orders/42/cancellations"
    }
  }
}
```

The `self` link points to the order resource. The `cancel` link indicates the target associated with the cancel action. Exposing links according to state lets clients navigate based on what the server currently supports.

## 2. Action links in EntityModel

`EntityModel<T>` wraps a content object and links. We can create a model and add links using `add(...)`, or pass links directly when calling `EntityModel.of(...)`.

Simple example:

```java
EntityModel<Order> model = EntityModel.of(
        order,
        linkTo(methodOn(OrderController.class)
                .getOrder(order.getId())).withSelfRel(),
        linkTo(methodOn(OrderController.class)
                .cancelOrder(order.getId(), null)).withRel("cancel")
);
```

In this example:

- `EntityModel.of(order, ...)` holds the order data in the representation.
- `withSelfRel()` marks the link to the resource itself.
- `withRel("cancel")` sets the domain relation for the link to the cancel endpoint.
- `methodOn(...)` tells Spring HATEOAS which controller method to reference in order to derive the URL from its mapping.

`null` in the `cancelOrder` call acts as a placeholder value when the method has a request body parameter. `methodOn` uses the method signature to build the link; this call does not send a request or execute cancellation logic.

You can write this step by step when you want to add links conditionally:

```java
EntityModel<Order> model = EntityModel.of(order);

model.add(linkTo(methodOn(OrderController.class)
        .getOrder(order.getId())).withSelfRel());

if (order.canBeCancelled()) {
    model.add(linkTo(methodOn(OrderController.class)
            .cancelOrder(order.getId(), null)).withRel("cancel"));
}

return model;
```

The second approach is useful when the link set depends on resource state, permissions, or data.

## 3. Declaring an action endpoint in a controller

A state-changing action is typically represented by an HTTP endpoint using the appropriate method. For example, cancelling an order can use `POST` to a sub-resource representing a cancellation request:

```java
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
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @PostMapping("/{id}/cancellations")
    public EntityModel<Order> cancelOrder(
            @PathVariable UUID id,
            @RequestBody CancellationRequest request) {
        Order cancelled = orderService.cancel(id, request.reason());
        return assembler.toModel(cancelled);
    }
}
```

The input DTO can be declared separately:

```java
public record CancellationRequest(String reason) {
}
```

The example assumes the service fully validates state and cancellation rules. The controller simply receives the request, invokes the service, and returns the updated representation.

The `cancel` relation name should describe the business meaning, while the HTTP method and URL are determined by the controller mapping. Relation names do not need to match Java method names; what matters is that relations remain stable and meaningful to clients.

## 4. Building action links in an assembler

Centralize representation-building rules in an assembler when multiple endpoints need to return the same resource type. The assembler can add action links based on order status:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel();

        EntityModel<Order> model = EntityModel.of(order, self);

        if (order.canBeCancelled()) {
            Link cancel = linkTo(methodOn(OrderController.class)
                    .cancelOrder(order.getId(), null))
                    .withRel("cancel");

            model.add(cancel);
        }

        return model;
    }
}
```

Relevant Spring HATEOAS imports in the assembler:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

Processing flow:

1. Create the `self` link from the order-reading method.
2. Create an `EntityModel` containing the order and the `self` link.
3. Check the business condition `canBeCancelled()`.
4. If cancellable, create a link to the `cancelOrder` method and attach the `cancel` relation.
5. Return the model to the controller so the framework serializes it into a response.

If the order cannot be cancelled, the response still contains the data and the `self` link, without the `cancel` link. Clients can rely on the presence of the relation to decide whether to show the cancel option.

Do not rely solely on entity state if user permissions also govern the action. In that case, the assembler should receive permission check results from a service or an appropriate authorization component. The server must still re-verify permissions and state in the cancel endpoint because clients may send requests directly or act on stale responses.

## 5. Navigation links vs. affordances describing actions

A regular HAL link contains an `href` and a relation. It tells the client where the target is and what the link means. However, a plain HAL link itself does not fully describe the HTTP method, content type, or input payload structure.

Example:

```json
{
  "_links": {
    "cancel": {
      "href": "/orders/42/cancellations"
    }
  }
}
```

The client knows the target of the `cancel` relation, but without conventions or extra metadata it cannot reliably deduce whether the request requires `POST`, `DELETE`, or what payload to send.

Spring HATEOAS provides affordances to describe interactions attached to links. With HAL-FORMS, this metadata can be represented as templates so clients know the method and input fields.

Example of building a cancel affordance on the `self` link:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(order.getId()))
        .withSelfRel();

Link orderWithCancelAffordance = Affordances.of(self)
        .afford(methodOn(OrderController.class)
                .cancelOrder(order.getId(), null))
        .withName("cancel")
        .withInput(CancellationRequest.class)
        .toLink();

return EntityModel.of(order, orderWithCancelAffordance);
```

Key parts:

- `Affordances.of(self)` starts from the current resource's link.
- `afford(methodOn(...))` references the controller method describing the action.
- `withName("cancel")` names the action template.
- `withInput(CancellationRequest.class)` supplies the input data type.
- `toLink()` produces a link carrying the affordance to include in the representation.

In this example, the affordance is attached to the resource's `self` link. When serialized with HAL-FORMS, the name `cancel` identifies the action template. This describes interaction richer than a plain HAL link alone.

## 6. HAL and HAL-FORMS in responses

With HAL, action links typically appear in `_links`:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "cancel": {
      "href": "/orders/42/cancellations"
    }
  }
}
```

With HAL-FORMS, affordances can be serialized into templates under `_templates`. Illustrative example:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "cancel": {
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "required": true
        }
      ]
    }
  }
}
```

This is an illustrative structure; actual properties depend on the DTO, metadata, and serialization configuration. Clients can request HAL-FORMS via the header:

```http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json
```

The controller can declare the corresponding media type:

```java
@GetMapping(
    value = "/{id}",
    produces = MediaTypes.HAL_FORMS_JSON_VALUE
)
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

If the API supports both HAL and HAL-FORMS, configure and test content negotiation for the corresponding media types. Do not assume a client requesting HAL will receive full HAL-FORMS templates.

## 7. Exposing links based on resource state

An action link is part of the representation at the time the response is built. It should reflect the business state and the user's permissions at that moment.

Example with orders:

| Status | Links that may be exposed |
|---|---|
| `PENDING` | `self`, `cancel`, `payment` |
| `PAID` | `self`, `shipment` |
| `SHIPPED` | `self`, `tracking` |
| `CANCELLED` | `self` |

The table above only illustrates an order workflow. Actual statuses and actions must follow the application's business rules.

Some principles:

- Advertise only actions that can be performed in the current context.
- Keep relations stable so clients can rely on them across API updates.
- Do not expose a link merely because the endpoint exists; consider resource state and access permissions.
- Always authenticate, authorize, and validate business conditions at the target endpoint.

Omitting the `cancel` link from the response tells clients the action is unavailable in the current representation. This is navigation guidance, not a security mechanism. The server must reject cancel requests if the state has changed or the caller lacks permission.

## 8. Testing action links

MockMvc tests should confirm that action links appear when business conditions hold:

```java
mockMvc.perform(get("/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For an order that cannot be cancelled, the `cancel` link must not appear:

```java
mockMvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

Also test the action-executing endpoint itself. For example, a cancel request with valid input must update the state according to business rules; a request from an unauthorized user or on an already delivered order must be rejected per application policy.

If using HAL-FORMS, test templates and metadata:

```java
mockMvc.perform(get("/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._templates.cancel.method").value("POST"));
```

These tests catch cases where an assembler forgets to expose a link, exposes one in the wrong state, or alters a relation unexpectedly. They also verify that clients receive the hypermedia format promised by the API.

## 9. Common design mistakes

**Manually concatenating URLs in an assembler.** Strings like `"/orders/" + id + "/cancellations"` easily drift out of sync when endpoints change. Reference controller methods with `linkTo(methodOn(...))`.

**Confusing a link with an execution command.** Creating a link does not make the action happen. The client must send an HTTP request to the target; only then does the server execute and validate business logic.

**Assuming a relation self-describes the HTTP method.** The name `cancel` conveys business meaning, but a basic HAL link does not fully describe the method and payload on its own. Use affordances and a format like HAL-FORMS when clients need interaction metadata.

**Advertising all actions for every state.** Clients will render operations that are no longer valid. Build links based on state and permissions at representation-construction time.

**Hiding links alone to protect endpoints.** Clients can send requests directly. Security and business-rule checks must still happen on the server.

## Conclusion

`EntityModel<T>` lets you attach action links to a resource representation. Use `linkTo(methodOn(...))` to build targets from controller mappings and `withRel("cancel")` to assign meaningful domain relations. When clients need to know the HTTP method or input payload, describe affordances and serve a suitable media type such as HAL-FORMS. Expose links according to state and access permissions, and test both the hypermedia response and the action-executing endpoint.
