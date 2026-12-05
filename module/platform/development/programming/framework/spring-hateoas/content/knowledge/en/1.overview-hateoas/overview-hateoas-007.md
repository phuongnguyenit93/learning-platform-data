# Affordance Concepts

## Objectives

After this lesson, you can explain affordances in REST and Spring HATEOAS, distinguish an affordance from a regular link, describe an action with appropriate metadata, and test actions advertised by an API according to resource state.

## 1. Why does an API need affordances?

Suppose a client calls an API to read order `42`. The response might contain the order data and a link to the resource itself:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "/orders/42" }
  }
}
```

The `self` link helps the client locate the order again. However, looking at this response alone, the client does not know whether the order can be updated, canceled, or paid. If the client constructs URLs like `/orders/42/cancel` on its own, it has to know the server's endpoint structure and business rules in advance.

Hypermedia solves the discovery problem by having the server publish links leading to related resources or next steps. An **affordance** adds a description of how the client can interact through a link: action name, HTTP method, input data type, and, when applicable, output data type.

For instance, the response for a pending order can indicate that the `update` action uses `PUT` and accepts an update payload. Once the order has been shipped, the server can omit this affordance. The client reads available capabilities from the response instead of guessing all state transition rules itself.

## 2. Distinguishing links and affordances

| Component | Question answered | Example |
|---|---|---|
| Link | Where is the resource or related target located? | `self → /orders/42` |
| Link relation | What does the link mean in context? | `self`, `next`, `payment` |
| Affordance | What interaction can be performed via that target and what data must be sent? | `update`, `PUT`, input `OrderUpdate` |
| Endpoint | Where does the server execute the request and under what rules? | Controller handling `PUT /orders/42` |

Links and affordances are closely related but not synonymous. A regular link may only contain an `href` and a relation. An affordance attaches an interaction description so the client knows how to use that target. An affordance is also not a function call executable directly in the client; the client still sends an HTTP request according to the published metadata.

Affordance names usually describe actions such as `update`, `cancel`, or `pay`. Relations describe the meaning of a link in the resource graph. Do not use these two concepts interchangeably: `self` is typically the relation of the current resource, whereas `update` can be the name of a form or action described on that link.

## 3. Modeling affordances with Spring HATEOAS

Spring HATEOAS provides the `Affordances` API to enrich a `Link` with interaction metadata. Combined with `methodOn`, the framework can infer path and method details from the referenced controller method. `withInput` specifies the data type the client needs to send.

The example below describes an order update action. Suppose the application already has the `Order` class, the `OrderUpdate` DTO, and a service for reading and updating orders.

The controller declares the actual HTTP operations:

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

    @PutMapping("/{id}")
    public EntityModel<Order> updateOrder(
            @PathVariable UUID id,
            @RequestBody OrderUpdate request) {
        Order updated = orderService.update(id, request);
        return assembler.toModel(updated);
    }
}
```

The assembler builds the representation and advertises the update affordance when the order state permits it:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel();

        if (!order.canBeUpdated()) {
            return EntityModel.of(order, self);
        }

        Link update = Affordances.of(self)
                .afford(methodOn(OrderController.class)
                        .updateOrder(order.getId(), null))
                .withName("update")
                .withInput(OrderUpdate.class)
                .toLink();

        return EntityModel.of(order, update);
    }
}
```

Key parts:

- `linkTo(methodOn(...).getOrder(...)).withSelfRel()` creates a link to the order resource using controller mapping metadata.
- `Affordances.of(self)` starts describing interactions on an existing link.
- `afford(methodOn(...).updateOrder(...))` references the update operation. The `null` value is merely a placeholder argument so Spring HATEOAS can inspect the method signature; no actual request is sent.
- `withName("update")` names the affordance.
- `withInput(OrderUpdate.class)` declares the input data type the client needs to supply.
- `toLink()` produces the affordance-bearing link to include in the representation.

The example focuses on a single action to clarify the declaration syntax. When a resource supports multiple actions, add the corresponding affordances using the API of your Spring HATEOAS version and keep action names stable. You can organize model-building logic inside `RepresentationModelAssembler` so controllers do not have to assemble metadata manually for every response.

## 4. Representing affordances with HAL-FORMS

HAL represents links inside `_links`. To convey form descriptions and HTTP operation metadata as well, Spring HATEOAS supports HAL-FORMS with the `application/prs.hal-forms+json` media type. Spring HATEOAS uses affordance metadata to generate templates in `_templates`.

A condensed example of an updatable order:

```json
{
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
    }
  }
}
```

This is a structural illustration, not fixed JSON for every DTO. Actual properties depend on the input type, field metadata, and serialization settings. In a Spring application, you can declare the target media type on the mapping:

```java
@GetMapping(
    value = "/{id}",
    produces = MediaTypes.HAL_FORMS_JSON_VALUE
)
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

The client requests HAL-FORMS with the `Accept: application/prs.hal-forms+json` header, reads the `update` template, builds a payload according to the described properties, and sends the request using the matching method and content type. If the client only requests HAL, the response focuses on links and does not provide full HAL-FORMS form descriptions. Therefore, server and client must agree on the media types supported by the API contract.

## 5. Advertising affordances by state and access permissions

Affordances are useful when they accurately reflect the actions currently available at the time the response is produced. For example:

- An order in the `PENDING` state may allow updating or canceling.
- An order in the `SHIPPED` state may no longer include an affordance to update the shipping address.
- A completed order may only retain links for reading or viewing the invoice.

The decision to advertise an action should be based on business state and the current user's permissions. If updatability depends on the user, the assembler should receive the authorization check result from an appropriate layer rather than relying solely on entity state.

There are three principles to maintain:

1. **Describe the contract accurately.** The HTTP method, input type, and action name must match the actual endpoint. Input DTOs should contain only fields the client is allowed to modify rather than accepting internal entities directly.
2. **Advertise contextually.** Only add an affordance when the action is meaningful for the current resource and user. This helps clients drive their UI in line with server state.
3. **Still enforce checks on the server.** Omitting an affordance does not protect an endpoint. A client can send a request manually or replay a stale response. Controllers, services, and the security layer must still authenticate, authorize, check state, and validate input data on every request.

Affordances help clients reduce coupling to URL structures and hardcoded state-transition rules. When the server changes paths while preserving appropriate relations and interaction metadata, hypermedia clients can continue discovering actions through responses. This evolvability works effectively only when relations, affordance names, and input schemas are governed as part of the API contract.

## 6. Testing affordances in responses

Tests should verify both navigation links and action descriptions under the proper media type. Example with MockMvc:

```java
mockMvc.perform(get("/orders/{id}", id)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.update.method").value("PUT"));
```

You should also test cases where updating is disallowed. For an order no longer in an eligible state, the response should not advertise the `update` template:

```java
mockMvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.update").doesNotExist());
```

Finally, test the update endpoint directly with unauthorized users or invalid payloads. A response without an affordance is a guiding signal for the client; the server-side security check on the request is what provides actual protection.

## 7. Client usage workflow

A hypermedia client can operate in the following sequence:

1. Send a GET request to the entry point or a known link while requesting a media type the client supports.
2. Read `_links` to find related resources and read `_templates` to discover available operations.
3. Pick a template by name and construct the payload according to the described properties, method, and content type.
4. Send the request to the target provided by the response.
5. Read the new response to learn the updated resource state and subsequent affordances.

The client still needs to understand the business meaning of the actions it supports, but it does not need to build every URL itself or assume an action is always available. The server remains responsible for publishing state and valid transitions via representations.

## Conclusion

Affordances extend the meaning of links by describing how clients interact with resources. In Spring HATEOAS, `Affordances` combined with `methodOn`, `withName`, and `withInput` declares actions based on controller mappings and input types. When rendered as HAL-FORMS, this metadata becomes templates that clients can discover and use. Good design advertises actions based on state and access permissions while always enforcing business and security checks on the server.
