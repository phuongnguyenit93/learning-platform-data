# Describing Available Actions

## Objectives

After this lesson, you will be able to explain affordances in REST hypermedia, distinguish an affordance from a regular link, describe an action's HTTP method and input data using Spring HATEOAS, advertise templates via HAL-FORMS, and test the actions provided by an API according to resource state.

## 1. Affordances Help Clients Understand How to Interact

A REST response can return order data along with links:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    }
  }
}
```

Links tell the client where the current resource is and what related resources exist. However, this response does not yet fully describe how to perform an update or cancel action on the order. A client cannot look at `href` alone to know for certain which HTTP method to use, what payload to send, or what fields the input data contains.

An **affordance** is a description of an available interaction attached to a link. Depending on the hypermedia format, this description can provide:

- Action or template name.
- HTTP method such as `PUT`, `POST`, or `DELETE`.
- Request content type, for example `application/json`.
- Input fields, data types, and whether they are required if applicable.
- Output representation type or result information, when it needs to be explicitly declared.

Clients can read this metadata to build forms, choose the request method, and construct an appropriate payload. The server advertises actions that are meaningful in the resource's current state.

## 2. Distinguishing Link, Relation, and Affordance

These three concepts are related but answer different questions:

| Component | Question | Example |
|---|---|---|
| Link | Where is the link target? | `href: /orders/42` |
| Relation | What is the meaning of the link? | `self`, `customer`, `payment` |
| Affordance | How can the target be interacted with? | Action `update`, method `PUT`, input `OrderUpdate` |

A regular HAL link has a relation and an href. An affordance adds interaction metadata to the link. The `self` relation indicates the link points to the resource itself; the affordance name `update` can describe an operation template on that resource.

An affordance is neither a function call nor does it execute an action. It is metadata for the client to understand how to send an HTTP request. The server must still authenticate, authorize, check business state, and validate the payload when the actual request arrives.

## 3. Affordances in Spring HATEOAS

Spring HATEOAS provides the `Affordances` API to attach action descriptions to a `Link`. Affordance information can be inferred from a controller mapping referenced via `methodOn(...)`, and then enriched with input or output types.

Commonly used components:

| API | Role |
|---|---|
| `Affordances.of(link)` | Start building affordances on an existing link |
| `afford(methodOn(...))` | Reference the controller method representing the action |
| `withInput(Type.class)` | Declare the request data type |
| `withOutput(Type.class)` | Declare the response data type when it needs to be specified explicitly |
| `withName("...")` | Set the affordance/template name |
| `toLink()` | Create a link carrying the affordance metadata |

Short example:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(orderId))
        .withSelfRel();

Link update = Affordances.of(self)
        .afford(methodOn(OrderController.class)
                .updateOrder(orderId, null))
        .withInput(OrderUpdate.class)
        .withName("update")
        .toLink();
```

`methodOn(...)` helps Spring HATEOAS identify the mapping and method signature. The `null` argument is a placeholder for the request body when creating the reference; it does not send a request or execute the update method. `withInput(OrderUpdate.class)` provides the input data type the client needs to send.

## 4. Declaring Controllers and DTOs for Actions

Suppose an order API supports reading, updating, and canceling. Each operation has an explicit HTTP mapping:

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

    @GetMapping(
        value = "/{id}",
        produces = MediaTypes.HAL_FORMS_JSON_VALUE
    )
    public EntityModel<OrderView> getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @PutMapping("/{id}")
    public EntityModel<OrderView> updateOrder(
            @PathVariable UUID id,
            @RequestBody OrderUpdate request) {
        return assembler.toModel(orderService.update(id, request));
    }

    @PostMapping("/{id}/cancellations")
    public EntityModel<OrderView> cancelOrder(
            @PathVariable UUID id,
            @RequestBody CancellationRequest request) {
        return assembler.toModel(orderService.cancel(id, request));
    }
}
```

The DTOs clearly express the data that the client is allowed to send:

```java
public record OrderUpdate(
        String shippingAddress,
        String note
) {
}

public record CancellationRequest(
        String reason
) {
}

public record OrderView(
        UUID id,
        String status,
        BigDecimal total
) {
}
```

Input DTOs should only contain fields that the client is permitted to change. Avoid accepting a persistence entity directly, because an entity may contain internal fields or state that the client must not write to.

In a real application, add validation such as `@NotBlank`, `@Size`, or appropriate constraints on DTOs. Template metadata can reflect some of the property information and constraints recognized by the framework, but server-side validation remains the final authority.

## 5. Attaching Multiple Affordances to a Resource Link

The assembler builds the order representation and the `self` link. On that link, we describe the update and cancel actions:

```java
@Component
public class OrderModelAssembler {

    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        Link self = linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel();

        Link withActions = Affordances.of(self)
                .afford(methodOn(OrderController.class)
                        .updateOrder(order.getId(), null))
                .withInput(OrderUpdate.class)
                .withName("update")
                .andAfford(methodOn(OrderController.class)
                        .cancelOrder(order.getId(), null))
                .withInput(CancellationRequest.class)
                .withName("cancel")
                .toLink();

        return EntityModel.of(view, withActions);
    }
}
```

Key imports:

```java
import org.springframework.hateoas.Affordances;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

In this example:

1. `self` identifies the URI of the current order.
2. `afford(...updateOrder...)` describes the update operation.
3. `withInput(OrderUpdate.class)` declares the request DTO for the update operation.
4. `withName("update")` names the template `update`.
5. `andAfford(...cancelOrder...)` adds another operation on the same link.
6. `withInput(CancellationRequest.class)` declares the payload for the cancel action.
7. `withName("cancel")` sets the cancel template name.
8. `toLink()` builds the link containing the declared affordances.

This approach helps clients discover actions attached to a resource without having to memorize every endpoint and payload structure. If an operation has no body, there is no need to declare an input DTO for that operation. When the response type cannot be clearly inferred from the controller signature, `withOutput(...)` can be used to provide an explicit output type.

## 6. How Does HAL-FORMS Represent Affordances?

HAL represents links in `_links`. To describe operation templates along with methods and input fields, Spring HATEOAS supports HAL-FORMS with the media type:

```text
application/prs.hal-forms+json
```

When a client requests HAL-FORMS, affordance metadata can be serialized in the `_templates` section. Illustrative example:

```json
{
  "id": "42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "update": {
      "method": "PUT",
      "contentType": "application/json",
      "properties": [
        {
          "name": "shippingAddress",
          "required": true
        },
        {
          "name": "note",
          "required": false
        }
      ]
    },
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

This is an illustrative shape to explain the meaning. The actual JSON depends on controller signatures, DTOs, validation metadata, and serialization configuration. Template names are taken from `withName(...)`; methods are inferred from the referenced HTTP mappings.

The client requests HAL-FORMS using the header:

```http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json
```

The controller can declare the media type in `produces` as in the earlier example. The application also needs the corresponding Spring HATEOAS dependency and message converter. If the client only requests HAL (`application/hal+json`), a regular HAL response does not provide the full interactive templates of HAL-FORMS.

## 7. When Should Affordances Be Advertised?

Affordances should reflect actions that can be performed in the current context. For example, with an order:

| State | Affordances That Can Be Advertised |
|---|---|
| `PENDING` | `update`, `cancel`, possibly `pay` |
| `PAID` | Possibly `shipment`, no longer `cancel` if business rules disallow it |
| `SHIPPED` | `tracking`, possibly `return` |
| `CANCELLED` | Only read or history-viewing operations |

The table is illustrative only; actual rules depend on the domain. An assembler can build affordances conditionally:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(order.getId()))
        .withSelfRel();

if (order.canBeUpdated() && order.canBeCancelled()) {
    Link actions = Affordances.of(self)
            .afford(methodOn(OrderController.class)
                    .updateOrder(order.getId(), null))
            .withInput(OrderUpdate.class)
            .withName("update")
            .andAfford(methodOn(OrderController.class)
                    .cancelOrder(order.getId(), null))
            .withInput(CancellationRequest.class)
            .withName("cancel")
            .toLink();

    return EntityModel.of(view, actions);
}

if (order.canBeUpdated()) {
    Link update = Affordances.of(self)
            .afford(methodOn(OrderController.class)
                    .updateOrder(order.getId(), null))
            .withInput(OrderUpdate.class)
            .withName("update")
            .toLink();
    return EntityModel.of(view, update);
}

if (order.canBeCancelled()) {
    Link cancel = Affordances.of(self)
            .afford(methodOn(OrderController.class)
                    .cancelOrder(order.getId(), null))
            .withInput(CancellationRequest.class)
            .withName("cancel")
            .toLink();
    return EntityModel.of(view, cancel);
}

return EntityModel.of(view, self);
```

This snippet handles four cases: both actions available, update only, cancel only, or no actions. When both are available, `andAfford(...)` adds the second affordance to the same link. When only one action is available, the builder creates only the corresponding affordance; when no action is available, the representation keeps the `self` link.

If an action depends on access permissions, use a policy or authorization service to determine current capability. Do not rely solely on entity state. When a user does not have permission to cancel, the response can omit the `cancel` affordance.

Hiding an affordance is not a security mechanism. A client can send a request manually or use a template saved from an older response. The endpoint must re-check permissions, state, and input data every time a request is received.

## 8. Affordances and API Contract Evolution

Affordances reduce coupling to hardcoded endpoint details in clients. Clients can read links, relations, and templates to know how to continue interacting. The server can change internal paths or structures while preserving discoverability as long as the hypermedia contract is maintained.

Even so, affordances remain part of the public contract. Elements that need to be managed stably include:

- Link relations and template names.
- Advertised HTTP methods.
- Names, types, and semantics of input fields.
- Request content type.
- Meaning of the action in each state.
- Output type or semantics of the response after the operation.

Renaming the `update` template to `modify` can prevent clients from finding the action. Renaming the `shippingAddress` field or changing its meaning can also break client-generated payloads. Treat these changes as API contract changes, with versioning or compatibility strategies when needed.

Do not advertise templates for endpoints that do not yet exist or do not support the corresponding method. Affordances must be created from real mappings and tested to prevent metadata from drifting out of sync with endpoints.

## 9. Testing Affordances with MockMvc

Tests should verify both the HAL-FORMS media type and the advertised template metadata. For example:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.update.method").value("PUT"))
    .andExpect(jsonPath("$._templates.cancel.method").value("POST"))
    .andExpect(jsonPath("$._templates.update.properties[0].name")
            .value("shippingAddress"));
```

If the order has already been shipped and cannot be canceled, the `cancel` template should not appear:

```java
mockMvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates.cancel").doesNotExist());
```

The test above focuses on verifying that the `cancel` template is absent when the order is shipped. If policy also prohibits updates in this state, you can add an assertion for the `update` template; adjust according to real business rules.

Beyond the response, test actual endpoint execution:

- Send a `PUT` request following the update template with a valid payload and verify the resource is updated.
- Send a `POST` request following the cancel template and verify the state changes.
- Send a missing or malformed payload and verify validation works.
- Send a request by an unauthorized user or in an invalid state and verify the server rejects it.

Testing templates only verifies that the server advertises the right description; testing endpoints verifies that the server executes the action properly.

## 10. Common Mistakes

**Confusing affordances with regular links.** A link only provides the target and relation. If the client needs the method and payload, describe an affordance and use a media type that supports interaction metadata.

**Naming a template without declaring its input.** Clients may know the action's name but not what data to send. Use `withInput(...)` when the endpoint accepts a request body.

**Input DTOs containing too many fields.** Include only fields the client is allowed to modify in the DTO. Do not use a persistence entity as a general update payload.

**Mismatched mappings and affordances.** The endpoint method or signature changes while the template is still created from another mapping. Use `methodOn(...)` pointing to the real method and test the serialized method.

**Advertising actions based on state while ignoring permissions.** Consider both state and current permissions when building templates.

**Believing hiding an affordance protects the endpoint.** The server must still enforce authorization and business checks on actual requests.

**Requesting HAL while asserting HAL-FORMS templates.** Choose the right media type in the `Accept` header and write matching assertions.

**Not checking for contract changes.** Template names, input fields, and methods are details clients may depend on. Manage them as part of the API contract.

## 11. Design Principles

- Attach affordances to the link of the resource that the action operates on.
- Use `methodOn(...)` to reference actual controller mappings.
- Declare `withInput(...)` for request bodies and `withOutput(...)` when an explicit output type is needed.
- Choose short, stable, and business-meaningful template names.
- Advertise affordances according to current state and access permissions.
- Use HAL-FORMS when clients need templates with methods and input fields.
- Keep request DTOs small, clear, and validated.
- Test both template metadata and actual endpoint execution.
- Treat template names, relations, methods, and input schemas as part of the API contract.

## Conclusion

Affordances extend hypermedia links by describing how clients can interact with a resource. Spring HATEOAS uses `Affordances.of(link)`, `afford(methodOn(...))`, `withInput(...)`, and template names to describe actions from controller mappings. When serialized into HAL-FORMS, metadata becomes templates that clients can discover and use. Advertise actions based on state and permissions, keep schemas stable, and test both templates and endpoints to protect the API contract.
