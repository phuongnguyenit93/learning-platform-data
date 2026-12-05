# Benefits of HATEOAS

HATEOAS (Hypermedia as the Engine of Application State) enables a REST API to guide clients on how to continue interacting through links and action metadata embedded directly within resource representations. Instead of knowing every URL upfront and inferring business state rules on their own, clients read the current resource, look up links with the appropriate relations, and follow them.

With Spring HATEOAS, the server can construct representations such as `EntityModel`, `CollectionModel`, and `PagedModel`, and attach `Link` instances generated from controller mappings. This approach delivers the clearest benefits when an API has many interrelated resources, multi-state workflows, or paths that may evolve over time.

## How does HATEOAS change the way clients use an API?

A data-only API typically requires clients to know the URL structure in advance:

```http
GET /api/orders/ORD-2048
```

The client receives the order ID and status, then constructs URLs itself to cancel the order, view the list, or track delivery. When paths change, URL-building logic across individual clients may have to be updated.

With HATEOAS, the order representation carries links describing meaningful navigation paths:

```json
{
  "id": "ORD-2048",
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/api/orders/ORD-2048"
    },
    "orders": {
      "href": "/api/orders"
    },
    "cancel": {
      "href": "/api/orders/ORD-2048/cancel"
    }
  }
}
```

This is a HAL representation. `_links` holds the links; each link has a relation (`rel`) and a target (`href`). `self` points to the current resource, `orders` leads to the order collection, and `cancel` indicates an available cancellation interaction. Clients can look up links by `rel` instead of building paths from `id`.

The example above illustrates a link to an action. In plain HAL, `href` and `rel` do not fully describe the HTTP method or payload structure. If clients need to know how to execute an operation such as `POST`, what input data to send, and what content type to use, the API must also publish affordances through an appropriate hypermedia format, such as HAL-FORMS, or via an agreed-upon API contract.

## Key benefits

### 1. Discovering the API from the resources themselves

Clients can start from a known root URL and then follow links to find subsequent resources. Each representation provides navigation context at the moment it is returned.

This is helpful because clients do not need to be preconfigured with every path. For example, from a customer resource, a client can find the `orders` link to view that customer's orders; from an order, the client can find `payment`, `cancel`, or `tracking` if those interaction paths are provided.

Domain-meaningful link relations make representations easier to understand. Clients care about relations like `orders` or `tracking`, rather than guessing whether a concrete URL contains `/customers/{id}/orders` or `/shipments/{id}`.

### 2. Reducing dependence on URL structure

When clients construct URLs themselves, the path layout becomes an implicit part of the contract. Moving `/api/orders/{id}` to `/api/v2/orders/{id}` can break clients that hardcode paths.

With HATEOAS, clients obtain URLs from links inside representations. The server can reorganize routes or place the API behind a gateway while preserving navigation, as long as the link relations and their semantics continue to be supported. This reduces coupling to URLs rather than eliminating all dependencies: clients still need to understand the media type, the link relations they consume, and operation rules.

### 3. Reflecting business state and available actions

A resource can offer different links depending on its current state. A `PENDING` order may allow payment or cancellation; a `SHIPPED` order may provide a tracking link; a `DELIVERED` order may provide a review link.

The server can decide which links appear based on state and user permissions. Clients read advertised capabilities rather than duplicating all state transition rules themselves. This reduces the risk of a UI showing a button for an action that is no longer valid.

```text
PENDING
  ├── payment  → PAID
  └── cancel   → CANCELLED

PAID
  └── shipment → SHIPPED

SHIPPED
  └── tracking → DELIVERED
```

The diagram merely illustrates a workflow. In a real API, returned links must reflect the current state and access permissions; the server must still check business conditions when the client calls the endpoint. The fact that a link previously appeared does not guarantee the operation will always succeed, because state can change between reading the resource and sending the request.

### 4. Supporting API evolution over time

When an API introduces a new navigation path, the server can add a link relation to the representation. Older clients can ignore relations they do not recognize, while newer clients can use that link when needed.

For example, an API version might add `invoice` to paid orders. Clients that only read `self`, `orders`, and `cancel` can continue processing the familiar relations. Newer clients can detect `invoice` and open the invoice.

This evolvability works well when link relations are named stably, have clear semantics, and are documented. Changing the meaning of a `rel`, altering a data format clients depend on, or removing a relation still in use can still cause breaking changes.

### 5. Convenient collection and pagination navigation

For large lists, clients often need to find the next page, previous page, or first page. Links such as `next`, `prev`, `first`, and `last` allow the server to provide navigation targets matching the current query.

Clients simply follow the returned link rather than calculating `page`, `size`, or reconstructing filter and sort parameters themselves. The server can change pagination strategies or parameter representations without forcing every client to build new URLs manually.

Spring HATEOAS supports `PagedModel` to represent paginated data alongside metadata and navigation links. These links are especially useful when datasets change continuously or when pagination behavior is managed centrally on the server.

### 6. Creating clearer interaction contracts

Links with named relations express related resources and next steps. Affordances can supplement them with descriptions of supported operations, such as HTTP method, content type, and input fields. As a result, some clients can dynamically render UIs or forms based on capabilities published by the server.

Spring HATEOAS allows attaching affordances to links. When you need to communicate operation descriptions to clients, choose a media type capable of representing affordances, such as HAL-FORMS, and verify the exact response structure supported by your clients. Simply adding a `Link` in HAL does not automatically turn that link into a form or a complete request specification.

## Spring HATEOAS helps realize these benefits

Spring HATEOAS provides model classes and link-building APIs so applications can construct hypermedia representations consistently.

| Component | Role | Benefit when used |
|---|---|---|
| `RepresentationModel<T>` | Base class for representations with links | Enables custom response models to carry links |
| `EntityModel<T>` | Wraps a content object along with links | Creates representations for a single resource |
| `CollectionModel<T>` | Wraps a collection of resources along with links | Describes a collection and collection-level navigation paths |
| `PagedModel<T>` | Represents a paginated collection | Supplies page metadata and navigation links |
| `WebMvcLinkBuilder` | Builds links based on Spring MVC mappings | Avoids hardcoding paths in link-building code |
| `RepresentationModelAssembler` | Converts domain objects into representation models | Centralizes link and representation construction for a resource type |

The following example creates a representation for an order. The `cancel` link is added only when the order is still in the pending state:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        UUID id = order.getId();

        EntityModel<Order> model = EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );

        if (order.getStatus() == OrderStatus.PENDING) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel")
                    .andAffordance(afford(methodOn(OrderController.class).cancel(id))));
        }

        return model;
    }
}
```

`methodOn(...)` creates a reference to the controller method so Spring HATEOAS can derive the path from the mapping. `withSelfRel()` attaches the standard `self` relation; `withRel("orders")` and `withRel("cancel")` attach API-defined relations. Centralizing this logic in an assembler keeps controllers focused on request handling while reusing order representations and navigation rules across multiple places.

The controller can delegate conversion to the assembler:

```java
import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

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
    public EntityModel<Order> one(@PathVariable UUID id) {
        Order order = service.findRequired(id);
        return assembler.toModel(order);
    }

    @GetMapping
    public CollectionModel<EntityModel<Order>> all() {
        List<EntityModel<Order>> orders = service.findAll().stream()
                .map(assembler::toModel)
                .collect(Collectors.toList());

        return CollectionModel.of(
                orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }

    @PostMapping("/{id}/cancel")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }

}
```

This is a condensed example; the application must declare the corresponding domain types and service. `andAffordance(afford(...))` attaches the cancel operation description to the link. For clients to receive this description, the application must negotiate and return an affordance-capable media type such as `application/prs.hal-forms+json`. The cancel endpoint must still verify permissions and check state in the service. Having the assembler add the link only when the order is `PENDING` informs clients of current capabilities, but does not replace server-side checks.

## Example of impact on the client

Suppose the client receives a HAL representation and needs to display the cancel action. The client looks up the `cancel` relation:

```javascript
const cancelUrl = order._links?.cancel?.href;

if (cancelUrl) {
  showCancelButton();
} else {
  hideCancelButton();
}
```

When the user chooses to cancel, the client sends a request according to the API contract to the URL in the link. With the endpoint example above, the operation uses `POST`. If the client needs to determine the method and input payload automatically, the server must provide affordances in a media type the client understands.

The important point is that the client does not derive the URL by concatenating `order.id` onto `"/api/orders/"`, nor does it assume on its own that every order can be canceled. The client relies on link relations published by the server, while the server enforces the final business rules.

## When do the benefits of HATEOAS stand out?

HATEOAS fits well when one or more of the following conditions apply:

- The workflow has multiple states, and each state permits different operations.
- Clients need to navigate across multiple interrelated resource types.
- The API has pagination, filtering, or server-driven continuation links.
- The server needs to change URL structures while preserving navigation through stable relations.
- Multiple types of clients need to discover API-advertised capabilities under the same hypermedia contract.

HATEOAS also introduces overhead: responses contain more metadata, clients must understand media types and link relations, and the development team must maintain and test those links. For a very small internal API that rarely changes and has a single tightly controlled client, the benefits may not outweigh the implementation cost.

## Things to keep in mind to realize practical benefits

1. **Choose link relations with stable semantics.** Use `self`, `next`, and `prev` when standard meanings fit; for API-specific relations, choose clear names and document them.
2. **Let the server determine current capabilities.** Include or omit links based on business state and caller permissions. Still re-check all conditions when receiving an execution request.
3. **Have clients follow `rel`, not parse `href`.** Clients should treat URLs as opaque targets provided by the server without depending on URL string structure.
4. **Agree on media types.** HAL represents links via `_links`; if you need to describe forms or detailed operations, choose a format supporting affordances and ensure clients understand that format.
5. **Test the hypermedia contract.** Verify `self`, related links, pagination links, and the conditional presence or absence of action links by state.

A test example with MockMvc can verify that the `cancel` link appears for a pending order:

```java
mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For a delivered order, a corresponding test should verify that the `cancel` link does not appear and that `tracking` or state-appropriate relations are provided. These tests protect the navigation behavior clients actually rely on, while helping the team catch unintended changes to the API contract early.

## Conclusion

HATEOAS makes REST APIs discoverable and capable of self-describing interaction paths via hypermedia links. When applied properly, it reduces client coupling to fixed URLs, reflects actions based on business state, supports pagination, and enables controlled API evolution. Spring HATEOAS provides the models and link-building utilities to bring those benefits into the controllers and representation layer of Spring applications.
