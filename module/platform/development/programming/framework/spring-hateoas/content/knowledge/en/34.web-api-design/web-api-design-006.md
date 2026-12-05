# Actions via Links

In a hypermedia-driven REST API, clients should discover which actions can be performed from the representations returned by the server. An order awaiting payment might provide links to pay or cancel; once paid, the payment link disappears and a link to create a shipment may appear. Clients rely on those links and accompanying metadata to know the next step, instead of inferring it from raw status values or building URLs from internal conventions.

Spring HATEOAS supports this design using `Link`, link relations, and `Affordance`. A link specifies the navigation target and relationship meaning; an affordance describes the operation available on that target, such as HTTP method, input payload type, and output type. When serialized using an appropriate media type such as HAL-FORMS, the API can advertise those operations to clients.

## 1. What Is a Hypermedia Control?

A hypermedia control is information within a representation that lets a client discover and execute a next step. It typically includes:

- A target URI (`href`) for the client to navigate or send a request to.
- A relation (`rel`) describing what the link means relative to the current resource.
- An affordance describing the supported operation, such as `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`.
- Input/output metadata when the operation requires a payload or returns a specific representation.

For example, a pending order might advertise:

```json
{
  "id": "ORD-1042",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-1042"
    },
    "cancel": {
      "href": "https://api.example.test/orders/ORD-1042/cancellations"
    },
    "payment": {
      "href": "https://api.example.test/orders/ORD-1042/payments"
    }
  }
}
```

These links indicate that the client can view the order, initiate a cancellation, or submit a payment. However, `href` and `rel` alone are not enough to describe a `POST` request with a body. If clients need to know the HTTP method and input schema, the server must advertise affordances via a media type that supports that metadata.

## 2. Distinguishing Link Relations from Affordances

These two concepts complement each other:

| Component | Question answered | Example |
| --- | --- | --- |
| `href` | Where to send the request or navigate? | `/orders/ORD-1042/cancellations` |
| `rel` | What does this link mean in the current context? | `cancel` |
| Affordance | Which operation can be performed on this link? | `POST` |
| Input metadata | What data must be sent? | `CancelOrderRequest` |
| Output metadata | What shape is the result? | `OrderRepresentation` |

A relation is not an HTTP method. The `cancel` relation does not by itself imply `POST`, `DELETE`, or `PATCH`. Likewise, a `self` link does not mean a resource is read-only; the same URI can support multiple HTTP methods. Affordances describe the operations advertised on a link.

If the client only needs to navigate to a page or readable resource, a plain link may be enough. If the client needs to perform a state-changing operation, describe the method and input data using an affordance.

## 3. Designing Endpoints for Business Actions

Suppose an order management system supports the following operations:

| Action | Example condition | HTTP method | Example endpoint |
| --- | --- | --- | --- |
| View order | Order exists and caller has read permission | GET | `/orders/{id}` |
| Cancel order | Order is still in PENDING status | POST | `/orders/{id}/cancellations` |
| Pay | Order has not been paid | POST | `/orders/{id}/payments` |
| Confirm shipment | Order is paid and not yet shipped | POST | `/orders/{id}/shipments` |

Action endpoints can be modeled as child resources representing a business process or outcome. For instance, `POST /orders/{id}/cancellations` asks the server to initiate an order cancellation workflow. Exact URI structure depends on the domain; what matters is that the method and semantics are clear and consistent.

Do not turn every action into an RPC-style endpoint such as `/doCancelOrder` or `/executePayment` when a resource/action URI carries clearer HTTP semantics. Route names do not substitute for HTTP method semantics and the hypermedia contract.

## 4. Declaring Requests and Controllers

A cancellation request might include a reason:

```java
import java.util.UUID;

public record CancelOrderRequest(String reason) {
}

enum OrderStatus {
    PENDING, PAID, SHIPPED, CANCELLED
}

record Order(UUID id, OrderStatus status, UUID customerId) {
}

record OrderRepresentation(UUID id, String status, UUID customerId) {

    static OrderRepresentation from(Order order) {
        return new OrderRepresentation(
                order.id(), order.status().name(), order.customerId());
    }
}

interface OrderService {
    Order getRequired(UUID id);
    Order cancel(UUID id, CancelOrderRequest request);
}
```

The types above are simplified domain types and DTOs for illustration. In a real application, use your existing domain models and request validation.

A controller exposes the cancellation endpoint via `POST`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderCommandController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    OrderCommandController(
            OrderService orderService,
            OrderModelAssembler orderAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @PostMapping(value = "/{id}/cancellations",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = {"application/hal+json", "application/prs.hal-forms+json"})
    EntityModel<OrderRepresentation> cancel(
            @PathVariable("id") UUID id,
            @RequestBody CancelOrderRequest request) {

        Order cancelled = orderService.cancel(id, request);
        return orderAssembler.toModel(cancelled);
    }
}
```

`OrderService` is responsible for checking state and enforcing business rules. The controller simply delegates the request to the service and builds the resulting representation. Advertising the cancel link in a response does not replace precondition checks in the service.

## 5. Creating Action Links with WebMvcLinkBuilder

Spring HATEOAS can derive URIs from controller mappings using `linkTo(...)` and `methodOn(...)`. When a link points to a handler whose method is not GET, attach an affordance to describe that operation:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link cancelLink(UUID orderId) {
    return linkTo(methodOn(OrderCommandController.class)
            .cancel(orderId, null))
            .withRel("cancel")
            .andAffordance(afford(methodOn(OrderCommandController.class)
                    .cancel(orderId, null)));
}
```

`methodOn(...)` references the exact handler so Spring HATEOAS can derive the URI from its mapping. `withRel("cancel")` attaches the domain relation; `afford(...)` describes the operation mapped by `cancel(...)`. The `null` body argument is only a placeholder so the link builder can inspect the handler signature; clients send an actual request body when executing the affordance.

In a large API, centralize relation names into a documented vocabulary. If `cancel` is a public custom relation, keep its semantics stable and consider using a CURIE namespace in HAL to avoid collisions.

In this example, `cancel` is a short relation name for readability. For public extension relations, prefer identifying them with a stable URI per Web Linking conventions and using CURIEs for compact representation in HAL when needed.

## 6. Advertising Only Valid Actions Based on State

A key strength of hypermedia is that a representation can vary its available actions based on domain state. The assembler can include or omit links conditionally:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    EntityModel<OrderRepresentation> toModel(Order order) {
        EntityModel<OrderRepresentation> model = EntityModel.of(
                OrderRepresentation.from(order),
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel());

        if (order.status() == OrderStatus.PENDING) {
            model.add(linkTo(methodOn(OrderCommandController.class)
                    .cancel(order.id(), null))
                    .withRel("cancel")
                    .andAffordance(afford(methodOn(OrderCommandController.class)
                            .cancel(order.id(), null))));
        }

        if (order.status() == OrderStatus.PENDING) {
            model.add(linkTo(methodOn(PaymentController.class)
                    .pay(order.id(), null))
                    .withRel("payment")
                    .andAffordance(afford(methodOn(PaymentController.class)
                            .pay(order.id(), null))));
        }

        if (order.status() == OrderStatus.PAID) {
            model.add(linkTo(methodOn(ShipmentController.class)
                    .create(order.id(), null))
                    .withRel("create-shipment")
                    .andAffordance(afford(methodOn(ShipmentController.class)
                            .create(order.id(), null))));
        }

        return model;
    }
}
```

This example illustrates three states and their corresponding command controllers. `OrderController.one(UUID)`, `OrderCommandController`, `PaymentController.pay(...)`, and `ShipmentController.create(...)` are placeholder handlers; `Order`, `OrderStatus`, and `OrderRepresentation.from(...)` are the simplified domain/DTO types declared earlier. In a real project, replace them with actual enums, DTOs, and handlers.

A client receiving a `PENDING` order representation sees the `cancel` and `payment` links. Once the order transitions to `PAID`, the new response omits those two links and advertises `create-shipment`. The client does not need to hardcode the entire state machine in its own code to know which operations the server allows.

Hiding links is not an authorization mechanism. The server must still authenticate the caller, check permissions, and verify state on every request, because clients could keep an old URL or send direct requests.

## 7. Advertising Methods and Inputs with Affordances

Affordances can be derived directly from controller methods as shown above. This lets Spring HATEOAS read metadata from mappings and handler signatures, including HTTP method, request body, and response type.

When you need to build an affordance manually, start from a link and describe the method, input, and output:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;

Link cancelLinkWithAffordance(Link cancelLink) {
    return Affordances.of(cancelLink)
            .afford(HttpMethod.POST)
            .withInput(CancelOrderRequest.class)
            .withOutput(OrderRepresentation.class)
            .withName("cancel")
            .toLink();
}
```

How affordances are named and serialized depends on the media type. Prefer deriving affordances from controller methods whenever possible so metadata stays aligned with actual mappings; the manual approach is useful when endpoints or contracts are defined behind another abstraction.

## 8. HAL and HAL-FORMS When Describing Actions

Basic HAL represents links with `href` and `rel`. It does not provide full metadata to describe a `POST` operation requiring a body, so clients cannot infer the HTTP method and input schema from a plain HAL link alone.

HAL-FORMS adds `_templates` to advertise operations, methods, content types, and input properties. A representation can carry navigation links alongside templates for actions:

```json
{
  "id": "ORD-1042",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-1042"
    },
    "cancel": {
      "href": "https://api.example.test/orders/ORD-1042/cancellations"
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

This is an illustrative representation showing template structure; actual properties are generated from affordances and application configuration. Clients that understand HAL-FORMS can use this metadata to render forms or construct matching requests. Clients that only understand basic HAL can still follow navigation links, but should not guess methods/bodies for state-changing actions.

In Spring HATEOAS, request the appropriate media type when testing or serving clients that need affordances:

```java
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

// Method fragment in OrderController.
@GetMapping(value = "/{id}", produces = {
        MediaTypes.HAL_JSON_VALUE,
        MediaTypes.HAL_FORMS_JSON_VALUE
})
EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
    return orderAssembler.toModel(orderService.getRequired(id));
}
```

Clients send `Accept: application/prs.hal-forms+json` to receive a representation containing affordance templates. If they only send `Accept: application/hal+json`, the server returns standard HAL according to content negotiation.

## 9. Choosing Semantically Correct HTTP Methods

Action links do not alter HTTP rules. Choose the HTTP method based on the nature of the operation:

| Method | Use when | Key property |
| --- | --- | --- |
| GET | Reading state or fetching data | Safe; does not request server state changes |
| POST | Creating a child resource or starting a non-idempotent command | Retries can produce duplicate effects without protection |
| PUT | Replacing the state of a resource at a target URI | Idempotent per HTTP semantics |
| PATCH | Applying a partial modification | Semantics depend on patch format and contract |
| DELETE | Deleting a resource | Idempotent per HTTP semantics, though responses may differ |

Never use `GET` to cancel an order, process a payment, or perform actions with side effects. Crawlers, prefetchers, or caches may invoke `GET` unexpectedly; `GET` must preserve safe read semantics.

For retryable `POST` operations such as payments or creating shipments, consider an idempotency key or an identified command resource to prevent duplicate execution. For updates sensitive to resource version, use `ETag` and `If-Match` to detect stale writes.

## 10. How Clients Execute Actions via Hypermedia

A hypermedia client should follow this sequence:

1. Call the API root or resource collection.
2. Read the link leading to the resource to act upon.
3. Read relations and affordances to see which operations are available.
4. Extract method, input metadata, and content type from the affordance.
5. Gather the required data and send the request to `href`.
6. Read the new representation to discover subsequent actions.

For example, the client sees the `cancel` link and a template requiring `reason`. It collects the reason and sends a `POST` request with a JSON body to the link's URI. After receiving the response, the client reads the updated order status and new links.

Clients should not construct `/orders/{id}/cancellations` from a hardcoded URL pattern. They must use the `href` provided by the server. That way, the server can change routes, move actions to another service, or adjust URI structure while clients continue honoring the hypermedia contract.

## 11. Permission-Dependent Actions

The set of affordances can depend on both domain state and caller permissions. For example, support staff may be allowed to cancel orders while customers can only view their own orders. The server can advertise the `cancel` link to authorized callers and omit it from representations returned to unauthorized callers.

However, hiding links must not be treated as a security control. Permissions may change after a representation was loaded, or a URL may be shared or called directly. Every command endpoint must verify:

- Caller identity and permissions on the specific resource.
- Whether the current state still permits the action.
- Whether input data is valid and within the caller's allowed scope.
- Concurrency preconditions such as resource version or `ETag`.

When a request is unauthorized, the server returns an appropriate status code—typically `403 Forbidden`, or `404 Not Found` under policies that avoid disclosing resource existence. When state has changed and the action is no longer valid, return a clear domain error such as `409 Conflict`.

## 12. Testing Action Links with MockMvc

Tests should confirm that links appear when business conditions hold and disappear when actions are no longer valid. Example with a `PENDING` order:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderActionLinkTest {

    private static final UUID ORDER_ID =
            UUID.fromString("a6a1f2b4-1f0d-4a7c-8e12-123456789abc");

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    @Test
    void publishesCancelLinkForPendingOrder() throws Exception {
        given(orderService.getRequired(ORDER_ID))
                .willReturn(OrderFixtures.pending(ORDER_ID));

        mockMvc.perform(get("/orders/{id}", ORDER_ID)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.cancel.href").exists());
    }

    @Test
    void omitsCancelLinkForCancelledOrder() throws Exception {
        given(orderService.getRequired(ORDER_ID))
                .willReturn(OrderFixtures.cancelled(ORDER_ID));

        mockMvc.perform(get("/orders/{id}", ORDER_ID)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.cancel").doesNotExist());
    }
}
```

`OrderFixtures` is an assumed test fixture. Both tests hit the same endpoint with different domain states to verify the assembler's decision. If a link uses a custom relation serialized via CURIE, adjust the JSONPath to match the published relation name.

This example uses `@MockitoBean` from Spring Framework 6.2 and later. On older versions, replace it with `@MockBean` matching your Spring Boot version.

## 13. Verifying Affordances with HAL-FORMS

When an endpoint advertises affordances, request HAL-FORMS and verify that templates appear:

```java
import org.springframework.hateoas.MediaTypes;

import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

// Method fragment in OrderActionLinkTest; mockMvc and ORDER_ID are already declared.
mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaTypes.HAL_FORMS_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
        .andExpect(jsonPath("$._links.cancel.href").exists())
        .andExpect(jsonPath("$._templates").exists());
```

If the application names the template `cancel`, you can specifically assert `$._templates.cancel.method` equals `POST` and check the `reason` property. Template names depend on affordance configuration; verify the actual name in your application's contract before pinning assertions.

Plain HAL tests can verify `href` and relations, but should not expect method and input body metadata for a POST operation. To verify affordances, use a media type that supports them.

## 14. Testing Action Execution and Business Errors

Beyond verifying links, test that command endpoints execute the action properly:

```java
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(post("/orders/{id}/cancellations", ORDER_ID)
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {"reason":"Customer requested cancellation"}
                """))
        .andExpect(status().isOk());
```

Also test these cases:

- Shipped orders cannot be cancelled and return an appropriate business error.
- Unauthorized callers receive `403` or the response mandated by security policy.
- Requests missing `reason` fail validation when that field is required.
- Repeated requests do not cause unintended side effects according to semantics/idempotency policy.
- After successful cancellation, the updated representation no longer includes the `cancel` affordance.

These tests validate both action advertisement and the server's enforcement of domain rules.

## 15. Common Mistakes

**Returning only a URL without describing the operation:** clients do not know which method or body to send. Add affordances and use a supporting media type when detailed metadata is needed.

**Confusing relations with HTTP methods:** `cancel` describes link meaning, while an affordance describes the method. Never infer POST from a relation name alone.

**Using GET to mutate state:** prefetchers or crawlers can trigger side effects. Use POST, PUT, PATCH, or DELETE per semantics.

**Always advertising every action:** clients see operations invalid for the current state. Generate links conditionally from domain state and caller permissions.

**Believing hidden links are enough security:** callers can hit old URLs directly. Always authenticate and check permissions/state inside command handlers.

**Not accounting for POST retries:** retried requests can create duplicate payments or shipments. Design idempotency when business rules require it.

**Using plain HAL while expecting form metadata:** HAL links do not fully describe methods and request bodies. Use HAL-FORMS or an appropriate media type.

**Not updating the representation after an action:** clients continue showing stale links. Return the fresh representation so clients can re-discover affordances.

## 16. Checklist for Designing Actions via Links

- Every link has an `href` and a clearly meaningful relation.
- Relations are documented and never used as HTTP method names.
- Affordances describe the required method, input, and output.
- Action endpoints use semantically appropriate HTTP methods.
- Links appear only when actions are valid for the domain state.
- Access permissions are re-checked inside handlers/services.
- Use HAL-FORMS or an affordance-capable media type when clients need form metadata.
- Define an idempotency policy for retryable commands.
- Handle version or state conflicts with ETag/If-Match when appropriate.
- Test link presence/absence across states and permissions.
- Test both affordances and command execution.
- After an action, return an updated representation so clients discover next steps.

Actions via links turn domain state into hypermedia capabilities clients can discover. When Spring HATEOAS pairs link relations with affordances and representations accurately reflect current state, clients can navigate business workflows without hardcoding the entire state machine or server URL structure.

## References

- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [Spring HATEOAS Reference – Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
