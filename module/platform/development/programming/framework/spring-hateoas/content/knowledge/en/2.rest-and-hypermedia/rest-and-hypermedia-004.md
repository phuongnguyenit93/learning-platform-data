# Stateless Interaction

In REST, **stateless interaction** is the constraint requiring each request from the client to carry enough information for the server to understand and process that request. The server does not rely on a conversational session stored from a previous request by the same client to interpret the current request.

This constraint directly shapes API design. The client sends authentication credentials, parameters, and required data in every request. The server processes the request based on that information together with the resource state managed by the server. When returning a representation, the server can provide hypermedia links so the client discovers the next steps. The client follows these links in subsequent independent requests.

## 1. Understanding statelessness accurately

Stateless does not mean the server stores no data. An order management API still must persist orders, payment statuses, transaction history, and other business data. Those data are **resource state**, belonging to the business domain and persisted long-term or for as long as needed.

What REST restricts is **client session state**: temporary information about the conversation between client and server that the server has to keep in order to understand the next request. For example, if the server remembers that a client is on step three of an order-creation flow and processes the next request using information from the session rather than the request payload, that interaction depends on server-side session state.

Two categories of state can be distinguished as follows:

| Type of state | Where it is typically managed | Example |
| --- | --- | --- |
| Resource state | Server | Order `42` is in `PENDING` status; an account has a current balance |
| Client application state (*application state*) | Client | The client is viewing order `42`, has just followed the `cancel` link, or is displaying a confirmation step |
| Conversational session state | Not stored on the server as required context for the next request | The server remembers the client chose a shipping address in a previous request even though the current request does not resend that information |

The client can hold navigation state or UI data on its side. The server still stores and updates business resources. Therefore, a REST application can manage very complex data while still adhering to the stateless constraint.

## 2. Each request must supply the necessary context

Suppose the client wants to read order `42`. A request can contain the resource identifier, authentication credentials, and the representation type the client accepts:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/hal+json
```

The server authenticates the request, reads the order state from the data store, and returns a representation. If the client proceeds to cancel the order, the cancellation request must also carry authentication credentials and all required input data on its own:

```http
POST /orders/42/cancellation HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/hal+json
```

The second request is not interpreted as "cancel the order I selected in the previous session." It explicitly identifies the target resource via the URI and carries the information needed for the server to authenticate, check business conditions, and perform the action.

For a real-world request, the required context may include:

- The HTTP method and URI identifying the operation and target resource.
- Authentication credentials or identity information needed for access control.
- Headers such as `Accept`, `Content-Type`, correlation IDs, or preconditions like `If-Match` when used by the API.
- Query parameters, path variables, and request body required for the operation.

Not every request needs all of these elements. The principle is that the server does not need to look up a conversational session to supply missing required data for the request.

## 3. Combining statelessness with hypermedia

Statelessness and hypermedia solve two related but distinct problems:

- Statelessness specifies that the server processes each request independently, based on context present in the request and resource state.
- Hypermedia enables clients to discover available resources and actions through links sent in representations.

For example, the server returns a pending order with `self` and `cancel` links:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

The client reads the `cancel` relation to know that the current representation provides a path for the cancel action. The client sends a request to that URI and supplies authentication credentials itself. The server must still verify the caller's permissions, the latest state of the order, and business rules before accepting the operation.

After canceling successfully, the server can return a new representation with `status` set to `CANCELLED` and without the `cancel` link. The set of links changes according to resource state. The client can rely on the new representation to know the next steps without requiring the server to remember which screens the client has visited.

A hypermedia link is not a session token. It helps the client navigate to a resource or action; the link itself does not replace authentication credentials, does not grant authorization, and does not guarantee the action will succeed when the client sends the request. Resource state may have changed between the time the server emitted the link and when the client uses it.

Additionally, a basic HAL link mainly provides a URI and a link relation. It does not necessarily describe the full HTTP method or input payload structure. If the client needs to discover operation details as well, you can use Spring HATEOAS affordances and a representation format that supports that metadata, or provide the corresponding API contract. Do not assume every HAL link is self-descriptive enough to fully define a form or request body.

## 4. Representing stateless resources with Spring HATEOAS

Spring HATEOAS provides model types for attaching links to representations. `RepresentationModel` is the base class for custom representation models; `EntityModel<T>` wraps a single object; `CollectionModel<T>` represents a collection. These types allow controllers to return data along with links in a consistent structure.

The following example represents an order. Assume the application already defines `Order`, `OrderView`, `OrderService`, and corresponding business rules:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> get(@PathVariable UUID id) {
        return toModel(orderService.getRequired(id));
    }

    @PostMapping("/{id}/cancellation")
    EntityModel<OrderView> cancel(@PathVariable UUID id) {
        return toModel(orderService.cancel(id));
    }

    private EntityModel<OrderView> toModel(Order order) {
        EntityModel<OrderView> model = EntityModel.of(OrderView.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .get(order.getId())).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        return model;
    }
}
```

The `toModel` method builds the representation from the current order state. `linkTo(methodOn(...))` generates URIs based on controller mappings, so path structure changes can be reflected via mappings instead of manually concatenating URI strings. `withSelfRel()` attaches the `self` relation; `withRel("cancel")` attaches the business relation for the cancel action.

The `cancel` link is only added when business rules allow cancellation at the time the representation is created. When the cancellation request arrives at the server, `OrderService.cancel` must still re-validate the conditions. Hiding a link helps clients understand which actions are available, while server-side permission and validity checks remain the real layer of protection.

When the application configures Spring HATEOAS to output HAL, the representation can be serialized into JSON containing the resource fields and a `_links` section, as in the earlier example. Clients can request HAL content via `Accept: application/hal+json`. Exact configuration depends on how the application integrates Spring HATEOAS and content negotiation.

This example does not use `HttpSession` to store the currently selected order or the client's current step. Every time `get` or `cancel` is invoked, the controller retrieves the resource by the identifier in the request. Links are generated from the freshly read order state.

## 5. Common misconceptions

**"Stateless means the server stores no data."** Incorrect. The server still persists resource state and business data. What should be avoided is depending on client conversational session state to process subsequent requests.

**"Using cookies or JWT means the API is definitely stateless."** You cannot conclude this solely from the token type. A cookie holding a session ID pointing to server-side session data still creates session coupling. A JWT can support sessionless authentication if the server verifies the token itself, though the system may still query revocation state, permissions, or other data on the server. Check whether each request carries sufficient context itself and whether the server relies on a session.

**"If the client received a link, it has permission to perform the action."** Incorrect. A link indicates an action advertised by the current representation. The server must authenticate the caller, enforce authorization, and re-check business conditions for every request.

**"Stateless means idempotent."** These are two distinct concepts. Stateless describes where interaction context is kept; idempotent describes the outcome of executing the same request multiple times. For example, `PUT` is typically designed to be idempotent, whereas `POST` creating a transaction may create duplicate outcomes if the client resends the request. For operations that must guard against duplicate processing, the API can use an idempotency key or request ID and record processing state in business data.

**"The server can assume state has not changed after sending a link."** Incorrect. A `cancel` link might be emitted while the order is still `PENDING`, yet the order could already be paid or shipped before the client invokes the link. The server needs to re-check the latest state and return an appropriate error if the state transition is no longer valid.

## 6. Benefits and design trade-offs

Statelessness allows each request to be routed to any suitable instance in a server cluster without recovering conversational session state from a specific instance. This supports horizontal scaling, load balancing, error recovery, and independent request observability. Caching is also easier to apply to appropriate responses because the server does not have to combine results with hidden client session state.

In return, requests may have to resend authentication credentials and necessary context on every call. The server must design clear authentication, authorization, token management, and state transition handling. The client must also maintain its own navigation state and work with newly received representations. Statelessness does not automatically make an API faster or guarantee that every operation can be retried safely; those properties must be designed explicitly.

## 7. Checklist when designing Spring HATEOAS APIs

- Every endpoint receives sufficient identifiers, input payloads, and authentication credentials through the request.
- Controllers retrieve resources using request identifiers rather than relying on a "current resource" stored in a session.
- The server stores business state as resources and validates state transition conditions on every operation.
- Representations use `EntityModel`, `CollectionModel`, or an appropriate subclass of `RepresentationModel`, providing `self` and meaningful links.
- Action links reflect resource state at the time the response is built; endpoints still check permissions and conditions when called.
- Clients follow received links to navigate and resend authentication credentials in subsequent requests.
- Operations that may be retried are designed with appropriate HTTP semantics; transaction-creating operations include deduplication mechanisms if required by business rules.

When testing, call an endpoint with an independent request containing all required information, then invoke a link from the response using a new request. Try executing the second request over a different connection or against a different server instance if the environment permits. A correct result does not depend on the first request having created a conversational session on the server; it depends on the current request, caller permissions, and actual resource state.
