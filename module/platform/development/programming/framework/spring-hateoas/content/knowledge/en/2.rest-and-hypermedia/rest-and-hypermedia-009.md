# REST and RPC

REST and RPC are two ways of organizing contracts between components in a distributed system. REST models the business domain as identifiable resources and representations exchanged over a uniform interface. RPC models remote invocations like calling an operation or function on a service. Both can transmit data over a network and both can use HTTP; the difference lies in contract design, interaction semantics, and how clients discover server capabilities.

In Spring HATEOAS, REST is the focus because hypermedia adds links and actions to resource representations. Understanding RPC helps recognize when an API is exposing resources, when it is exposing commands, and how to choose the right model for each need.

## Objectives

After this lesson, you will be able to:

- Distinguish REST's resource-oriented mindset from RPC's operation-oriented mindset.
- Identify REST and RPC by URIs, HTTP methods, payloads, and API contracts.
- Design the same business flow under both models in Spring MVC.
- Explain how Spring HATEOAS supports resource and action discovery in REST.
- Choose the appropriate model based on caching, retries, discoverability, and integration requirements.

## What do REST and RPC model?

### REST: exchanging representations of resources

REST (Representational State Transfer) is an architectural style for distributed systems. The resource is the central concept. Each resource can be identified by a URI; client and server exchange representations of the resource through a uniform interface.

For example, in a sales system:

- `/orders` identifies the collection of orders.
- `/orders/42` identifies the order with ID 42.
- `GET /orders/42` retrieves the representation of the order.
- `PATCH /orders/42` partially updates the resource state if the contract allows it.

Clients work with resources and shared HTTP semantics. The server can change its storage or internal structure without having clients call internal functions directly.

REST is typically described by its architectural constraints: client-server, stateless, cacheable, uniform interface, layered system, and optional code-on-demand. Hypermedia as the Engine of Application State (HATEOAS) is part of the uniform interface constraint. In practice, many APIs called REST only use resource URIs and HTTP methods without fully implementing hypermedia.

### RPC: asking a service to execute an operation

RPC (Remote Procedure Call) models interaction as invoking a procedure or method on a remote process. The client knows the operation name and parameter structure; the server executes the operation and returns the result.

For example, an RPC-oriented API might expose:

```http
POST /getOrder
Content-Type: application/json

{"orderId": 42}
```

Or:

```http
POST /cancelOrder
Content-Type: application/json

{"orderId": 42, "reason": "Customer request"}
```

The operation names `getOrder` and `cancelOrder` sit at the center of the contract. The payload carries arguments for the operation. The server executes the call and returns a result, such as an order object or cancellation outcome.

RPC does not require HTTP. Some systems use binary protocols or specialized transports. gRPC is a popular RPC framework, typically using Protocol Buffers to define services and messages, supporting unary calls and various streaming modes. JSON-RPC is also an RPC protocol that can run over multiple transports.

## Comparing the two models

| Aspect | REST | RPC |
|---|---|---|
| Unit of thought | Resources and representations | Operations or function calls |
| Identification | URIs identify resources | Service and operation names typically identify actions |
| Interaction | Uniform interface, typically using HTTP semantics | Call an operation with arguments and receive a result |
| Payload | Representation of resource state or related data | Input arguments and operation output |
| Discovery | Discoverable via hypermedia links | Typically relies on schemas, IDLs, or service docs |
| Caching | Leverages HTTP caching semantics, especially with GET | Depends on the operation and custom caching mechanisms |
| Retries | Can rely on HTTP safe/idempotent semantics | Must explicitly specify whether an operation is safe to retry |
| Contract | Resource models, media types, relations, and HTTP semantics | Services, methods, request/response types, and error codes |
| Best fit | Resource APIs, broad integrations, web access | Business commands, service-to-service calls with strict schemas |

Do not classify an API solely by whether requests use `GET` or `POST`, or whether payloads are JSON. An RPC endpoint can run over HTTP POST with JSON; a REST API can also use POST to create resources or perform an appropriately modeled state transition. Examine the entire contract and how clients interact with it.

## Modeling the same business flow in REST and RPC

Suppose an order management application has two needs: reading order details and requesting order cancellation.

### REST design

```http
GET /orders/42
Accept: application/hal+json
```

The server returns the order representation along with links:

```json
{
  "id": 42,
  "status": "NEW",
  "_links": {
    "self": { "href": "/orders/42" },
    "orders": { "href": "/orders" },
    "cancel": { "href": "/orders/42/cancellation" }
  }
}
```

The client reads the `cancel` link and sends a request to the URI in `href`. If canceling an order is modeled as creating a cancellation resource, the request might be:

```http
POST /orders/42/cancellation
Content-Type: application/json

{"reason": "Customer request"}
```

Here, the client works with the order and cancellation resources. The `cancel` relation indicates the currently available transition. When the order can no longer be canceled, the server can omit this link.

Another REST design might represent canceling an order as updating the order's status via `PATCH /orders/42`. The choice depends on the domain: if cancellation creates an entity with its own lifecycle, history, or fields, a cancellation resource usually expresses it more clearly. If it only updates a status field, PATCH may be appropriate.

### RPC design

```http
POST /getOrder
Content-Type: application/json

{"orderId": 42}
```

```http
POST /cancelOrder
Content-Type: application/json

{"orderId": 42, "reason": "Customer request"}
```

The client invokes a known operation directly. The contract must document the operation name, request/response structure, possible errors, and invocation preconditions. The server might return an `OrderDto` on read or an operation result after cancellation.

Both designs can serve the same business requirement, but clients depend on different things. REST clients depend on resource models, relations, and HTTP semantics. RPC clients depend on operation names and request/response schemas.

## Implementing both styles with Spring MVC

### Resource-oriented controller

With Spring HATEOAS, a controller can return resource models and links generated from mappings:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderResourceController {

    private final OrderService orders;

    OrderResourceController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        OrderView order = orders.findById(id);
        var model = EntityModel.of(
            order,
            linkTo(methodOn(OrderResourceController.class).one(id)).withSelfRel()
        );

        if (order.cancellable()) {
            model.add(linkTo(methodOn(OrderResourceController.class)
                .cancel(id, new CancelOrderRequest("")))
                .withRel("cancel"));
        }

        return model;
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(
            @PathVariable long id,
            @RequestBody CancelOrderRequest request) {
        orders.cancel(id, request.reason());
        return ResponseEntity.noContent().build();
    }
}

record OrderView(long id, String status, boolean cancellable) {}
record CancelOrderRequest(String reason) {}
```

The example focuses on how the contract is structured; `OrderService` is the business layer provided by the application. `linkTo` and `methodOn` generate URIs from controller mappings. Clients can read the `self` and `cancel` links rather than knowing paths ahead of time. In a real system, ensure the way input descriptions are attached to links aligns with the hypermedia media type used by clients; a plain HAL link only provides the link target and does not fully describe the request body schema.

### Operation-oriented controller

An RPC-oriented controller can name endpoints after operations:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderCommandController {

    private final OrderService orders;

    OrderCommandController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/getOrder")
    OrderView getOrder(@RequestBody GetOrderRequest request) {
        return orders.findById(request.orderId());
    }

    @PostMapping("/cancelOrder")
    CancelOrderResult cancelOrder(@RequestBody CancelOrderRequest request) {
        orders.cancel(request.orderId(), request.reason());
        return new CancelOrderResult(request.orderId(), "CANCELLED");
    }
}

record GetOrderRequest(long orderId) {}
record CancelOrderRequest(long orderId, String reason) {}
record CancelOrderResult(long orderId, String status) {}
```

In the RPC example, endpoint names and DTO types form the primary contract. Using `POST` for both reads and writes does not automatically make an API REST or RPC; operation naming and request/response modeling express the RPC style. If implementing RPC over HTTP, carefully consider caching, status codes, timeouts, retries, and idempotency for each operation.

The two controllers above illustrate two design styles. Do not place both sets of duplicate endpoints into a single API just to expose more paths. Choose the contract that target clients can use clearly, and organize a shared business layer behind it if needed.

## Role of hypermedia in REST

Hypermedia helps clients discover the next steps from the current representation. Spring HATEOAS provides `RepresentationModel`, `EntityModel`, `CollectionModel`, `Link`, `Affordance`, and link builders to construct that contract.

For example, an order in `NEW` status can contain a `cancel` link. After the order is shipped, the new representation can drop this link. The client does not have to write `if (status == NEW)` conditions tied to internal server details; the client can inspect the actions advertised by the server.

To describe actions in greater detail, Spring HATEOAS supports affordances. Affordances can provide information about the HTTP method and action inputs when serialized with a supporting media type, such as HAL-FORMS. Plain HAL JSON represents links under `_links`; having an `href` alone does not mean the client knows the structure of the request body to send.

RPC typically publishes its list of operations in a schema or IDL, such as gRPC `.proto` files. Clients generate code or use an SDK based on that schema. This is also a form of contract discovery, but it occurs at the service and operation level rather than through links sent inside individual resource representations.

## HTTP semantics, caching, and retries

REST leverages standard HTTP semantics. Important properties include:

- `GET` is safe: the client is not requesting a business state change when calling it.
- `PUT` and `DELETE` carry HTTP idempotent semantics: repeating the same request has the same intended effect on target state.
- `POST` is generally not idempotent by default; creating a resource or executing a command can produce repeated effects if the client retries.
- `PATCH` is not inherently idempotent; it depends on the patch definition and how the server processes it.
- HTTP caching relies on methods, headers, and cache directives; GET can be cached when responses permit it.

RPC does not automatically inherit these semantics merely because HTTP is the transport. For example, `POST /chargeAccount` might deduct funds on every call. If the client times out and retries, the server could execute the transaction twice. You must design idempotency keys, transaction IDs, timeouts, and retry policies appropriately. In gRPC, retry policies must also consider RPC type, error status, and whether the server may already have executed the operation.

Even REST APIs must handle retries carefully for POST or operations with side effects. Using the right HTTP method helps clients and intermediaries understand the contract better, but it does not replace server-side transaction protection logic.

## Contract evolvability

In REST with hypermedia, clients depend on the entry point URI, media types, relation semantics, and operation rules. If the server changes mappings from `/orders/42` to `/sales/orders/42`, links built with `linkTo(methodOn(...))` can reflect the new mapping. Clients following `href` will not need to reassemble URIs themselves. Even so, the meaning of relations such as `self`, `orders`, or `cancel` must remain stable and documented for clients.

In RPC, clients typically depend on operation names, request/response types, and schemas. Renaming `cancelOrder`, removing a required field, or changing a data type can break clients generated from older schemas. RPC systems require schema compatibility rules, versioning strategies, and consumer/provider testing.

| Change | REST with hypermedia | RPC |
|---|---|---|
| Changing internal paths | Clients following `href` can continue working if entry point and relations remain stable | Clients may be affected if endpoints are part of stubs or configuration |
| Renaming a relation | Can break clients looking for the old relation | Not directly applicable; analogous to renaming an operation |
| Adding an optional response field | Typically compatible if clients ignore unknown fields | Typically compatible if schema and encoding rules allow it |
| Removing or changing a field's type | Can break clients reading that field | Can break clients generated from old schemas |
| Adding an action | Can advertise a new link or affordance | Typically requires adding an operation to the service contract |

Neither model guarantees compatibility automatically. Keep semantics stable, manage schemas, document changes, and test against representative clients.

## When to choose REST or RPC?

REST is usually a good fit when:

- Business data maps naturally to resources and relationships.
- Diverse clients need access over HTTP, browsers, or standard tooling.
- You want to leverage HTTP caching, status codes, content negotiation, and HTTP semantics.
- Clients need to discover resources or actions from hypermedia.

RPC is usually a good fit when:

- The domain expresses itself naturally as commands or operations with clear inputs and outputs.
- Internal communication requires strict schemas, code generation, or streaming.
- Client and server evolve together under a versioned service contract.
- A complex business operation does not map cleanly to manipulating a single resource.

These are selection guidelines, not absolute rules. A system can use REST for public APIs and RPC for internal service-to-service communication. A business command can also be modeled as a resource in REST—for instance creating a `payment`, `shipment`, or `cancellation` and tracking that resource's lifecycle.

## Common design mistakes

| Mistake | Why it causes trouble | How to improve |
|---|---|---|
| Calling every API over HTTP "REST" | Transport does not determine architectural style | Evaluate the resource model, uniform interface, and actual contract |
| Creating REST endpoints by verbs like `/getOrder`, `/deleteOrder` | Contract leans operation-centric and wastes HTTP semantics | Model resources and use appropriate HTTP methods, or explicitly treat it as RPC |
| Using `POST` for every operation without documenting retries | Clients struggle to infer safe/idempotent semantics | Pick appropriate methods and design idempotency for side-effecting commands |
| Assuming an `href` link tells clients everything needed to call it | Basic HAL links do not fully describe body payloads or schemas | Use affordances and suitable media types when clients need action descriptions |
| Assuming REST needs no schema or documentation | Relations, representations, and business rules are still contracts | Document media types, relations, fields, and errors |
| Changing operations or relations without checking clients | Older clients may fail to understand the new contract | Run compatibility tests and manage versioning |

## Key takeaways

REST organizes interactions around resources, representations, and a uniform interface. RPC organizes interactions around calling operations with arguments and results. Both can use HTTP and JSON, so examine how the contract is designed rather than looking only at the transport. Spring HATEOAS helps REST APIs advertise links and affordances so clients discover actions from resource state. RPC excels when service contracts, operations, and schemas sit at the center. Choose the model based on your business domain, clients, required semantics, and how the system will evolve.
