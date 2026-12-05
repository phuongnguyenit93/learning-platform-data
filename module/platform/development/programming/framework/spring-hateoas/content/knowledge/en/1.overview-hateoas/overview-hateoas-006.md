# Link-Based Navigation

In REST, a resource is not just data returned from the server. A response can also tell the client which related resources are reachable and which actions are currently available. This design approach is called **HATEOAS** (*Hypermedia as the Engine of Application State*): clients discover next steps by reading links and hypermedia metadata in responses.

Spring HATEOAS provides the model types and link-building utilities to construct this kind of navigation in Spring applications. This lesson belongs to the **Overview of HATEOAS** chapter, focusing on using `RepresentationModel`, building controller-driven links, expressing available actions, producing HAL payloads, and testing hypermedia contracts.

After this lesson, you will be able to:

- Distinguish a resource URI from a *link relation*.
- Choose `RepresentationModel`, `EntityModel`, `CollectionModel`, or `PagedModel` to fit a response.
- Build links using `linkTo` and `methodOn` instead of manual URL string concatenation.
- Add conditional links and describe operations using affordances.
- Read HAL structures and test links by their relations.
- Design clients that adapt when paths or resource states change.

## 1. HATEOAS turns responses into navigation entry points

Suppose a client calls `GET /orders/42` to read an order. A data-only API might return:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000
}
```

A client wanting to view the list or cancel the order must know the corresponding paths in advance, such as `/orders` and `/orders/42/cancellation`. When paths change, the client may have to be updated accordingly.

With HATEOAS, the server attaches links describing the resource's relationships:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": { "href": "https://api.example.com/orders/42" },
    "orders": { "href": "https://api.example.com/orders" },
    "cancel": { "href": "https://api.example.com/orders/42/cancellation" }
  }
}
```

The client reads the `orders` relation to locate the list and the `cancel` relation to see that the cancellation operation is offered. The client does not need to construct URIs from IDs or depend on the server's internal path structure.

A link typically has two key components:

| Component | Meaning |
|---|---|
| `rel` | The relation or meaning of the link, e.g., `self`, `next`, `orders`, `cancel`. |
| `href` | The URI the client can access to follow that relation. |

Some formats also support attributes such as `title`, `type`, `hreflang`, or `deprecation` to supply extra context. `href` specifies the destination; `rel` tells the client how to interpret the link. Therefore, relation names should be stable and have clear meanings.

`self`, `next`, and `prev` are common standardized relations. Business relations like `cancel`, `approve`, or `payment` are usually API-specific; document their meaning in the API contract so clients can use them consistently.

## 2. Model types in Spring HATEOAS

Spring HATEOAS provides model classes to pair links with returned data. These classes live in the `org.springframework.hateoas` package.

| Type | When to use | Role |
|---|---|---|
| `RepresentationModel<T>` | Building a custom representation type | Base class capable of holding links. |
| `EntityModel<T>` | Returning a single object | Wraps a domain object along with its links. |
| `CollectionModel<T>` | Returning a collection | Wraps multiple element models and can add collection-level links. |
| `PagedModel<T>` | Returning paginated data | Represents a collection with page metadata and pagination navigation links. |

For example, `EntityModel<Order>` represents a single order; `CollectionModel<EntityModel<Order>>` represents a list of orders where each element can carry its own links.

If you need a specialized representation type, you can extend `RepresentationModel`:

```java
public class OrderRepresentation extends RepresentationModel<OrderRepresentation> {

    private final Long id;
    private final String status;

    public OrderRepresentation(Long id, String status) {
        this.id = id;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

For typical cases, `EntityModel` is usually sufficient and avoids creating extra classes solely to wrap data. Only create a dedicated subclass when the API representation requires custom structure or behavior.

## 3. Building links from controller methods

Spring HATEOAS provides `WebMvcLinkBuilder` to create links from Spring MVC mappings. Two commonly used functions are:

- `linkTo(...)`: specifies the controller or method to use as the link target.
- `methodOn(...)`: creates a proxy invocation on the controller method so Spring HATEOAS can inspect the mapping and path parameters.

The example below assumes the application already has an `OrderService` for querying and updating orders:

```java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

record Order(Long id, String status, BigDecimal total) {}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable Long id) {
        Order order = orderService.findById(id);

        Link self = linkTo(methodOn(OrderController.class).one(id))
                .withSelfRel();

        EntityModel<Order> model = EntityModel.of(
                order,
                self,
                linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );

        if ("PENDING".equals(order.status())) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }

    @GetMapping
    CollectionModel<EntityModel<Order>> all() {
        List<EntityModel<Order>> items = orderService.findAll().stream()
                .map(order -> EntityModel.of(
                        order,
                        linkTo(methodOn(OrderController.class).one(order.id()))
                                .withSelfRel()
                ))
                .toList();

        return CollectionModel.of(
                items,
                linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(@PathVariable Long id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

In this example:

1. `self` points to the current order being represented.
2. `orders` allows the client to navigate back to the order collection.
3. `cancel` only appears when the status is `PENDING`, meaning the operation is available according to business rules.
4. `all` attaches `self` to each individual order as well as to the collection itself.

The call inside `methodOn` is only used by Spring HATEOAS to determine the mapping; it does not execute the controller method's business logic like a normal direct call. Arguments are used to build the URI, especially `@PathVariable` values. When a mapping changes, method-based link generation eliminates having to update URL strings scattered across the codebase.

You can also create static links with `Link.of(uri).withRel("...")`, but for Spring MVC application endpoints, prefer `linkTo(methodOn(...))` so links stay aligned with declared mappings.

## 4. Separating representation logic with assemblers

When multiple endpoints need to create representations for the same resource type, placing all link-building logic inside controllers easily leads to code duplication. `RepresentationModelAssembler` lets you centralize how domain objects are converted into hypermedia models.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
                linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );
    }
}
```

Controllers can call `assembler.toModel(order)` for each element. This keeps the link structure consistent across responses for the same resource type. For lists, results from the assembler are wrapped into `CollectionModel`; for paged results, you can use `PagedModel` and provide `first`, `prev`, `self`, `next`, and `last` links when applicable.

If you need to control the relation name of embedded items in HAL, you can annotate the representation class with `@Relation`, specifying `itemRelation` and `collectionRelation`. Explicit relation naming is helpful when Java class names may change while the API contract must remain stable.

## 5. Representing available actions with affordances

A link tells you where you can navigate. However, `href` alone often does not fully describe how to execute an operation: the client may need to know the HTTP method, content type, or input fields. Spring HATEOAS supports **affordances** to attach operation descriptions to a link.

For example, the order's `self` link can carry an affordance for the cancel operation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();

if ("PENDING".equals(order.status())) {
    self = self.andAffordance(
            afford(methodOn(OrderController.class).cancel(id))
    );
}
```

`afford(...)` inspects mapping metadata from the controller method. Spring HATEOAS can use that metadata to describe the HTTP method and input fields the operation requires. Affordances are often attached to a link representing the resource, such as `self`, to describe actions that can be performed on that resource.

Affordances are metadata that help clients understand how to interact; they do not execute operations themselves, do not replace authorization checks, and do not guarantee an operation will succeed. The server must still authenticate, authorize, check the current state, and validate input data upon receiving a request.

The response format determines how this metadata is rendered. Standard HAL JSON focuses on `_links` and `_embedded`; to represent operation templates like forms, you can negotiate content with HAL-FORMS (`application/prs.hal-forms+json`). Clients can only consume affordance metadata when both the selected format and the client support it. Therefore, choose a media type appropriate for your clients' capabilities.

## 6. HAL and JSON structure

HAL (*Hypertext Application Language*) is a widely used hypermedia representation format. In Spring Boot, the `spring-boot-starter-hateoas` dependency provides Spring HATEOAS integration and appropriate converter configuration so models like `EntityModel` serialize to HAL.

A HAL resource typically contains:

- Data properties of the resource.
- `_links`: links grouped by relation.
- `_embedded`: other embedded resources, commonly seen in collection representations.

Example response for an order:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    },
    "cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    }
  }
}
```

Clients should look up `_links.cancel` by relation rather than assuming the URL always ends with `/cancellation`. When an order has already been shipped, the server can omit the `cancel` relation; its absence signals to the client that cancellation is not offered in the current state. Clients must still handle the case where a link disappears between rendering the UI and sending the request, as state can change concurrently.

To request HAL JSON, a client can send the header:

```http
Accept: application/hal+json
```

If an endpoint only provides one format, you can declare `produces = MediaTypes.HAL_JSON_VALUE` on the mapping. If the API supports multiple formats, let content negotiation select the appropriate representation and assert `Accept`/`Content-Type` properly in tests.

## 7. Designing navigation so the API contract can evolve

Hypermedia reduces client coupling to concrete URI structures, but it does not automatically make every API change compatible. For the contract to evolve, keep relation semantics and how clients interpret them stable.

**Keep relations stable, allow URIs to change.** If the order detail path changes from `/orders/42` to another structure, clients can still follow the `self` link provided by the server. Avoid requiring clients to construct URLs from IDs or concatenate path strings.

**Use link presence to advertise capabilities.** A pending order can have `cancel`; a delivered order might not. Clients check for the link before presenting the action. Avoid emitting a link to an operation guaranteed to be rejected by the current business state.

**Define custom relations clearly.** `cancel` must have consistent semantics: what the target resource is, what operation is expected, and under what conditions the operation is available. Never reuse the same relation name for two different meanings.

**Do not treat links as a security mechanism.** Hiding a link only describes currently available capabilities to the client. The server still needs authentication and authorization on the endpoint, because a client might cache an old URI or send requests directly.

**Make representation changes intentionally.** You can add new relations unknown to older clients, and clients can ignore relations they do not use. For changes that incompatibly alter relation semantics or payload structure, consider introducing a new relation, a versioned media type, or an appropriate versioning strategy.

**Keep domain semantics separate from Java method names.** Controller method names can be refactored. Relations like `orders` or `cancel` are part of the contract clients rely on, so treat them as public API.

## 8. Testing links and navigation behavior

HATEOAS tests need to verify that responses provide the right relations in the right states, rather than only asserting that JSON contains data. With Spring MVC, you can use `MockMvc` and JSONPath to inspect HAL responses.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void pendingOrderExposesCancelLink() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.orders.href").exists())
                .andExpect(jsonPath("$._links.cancel.href").exists());
    }

    @Test
    void deliveredOrderDoesNotExposeCancelLink() throws Exception {
        mockMvc.perform(get("/orders/43").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.cancel").doesNotExist());
    }
}
```

The example assumes test data is prepared so order `42` is in the `PENDING` state and order `43` is in a delivered state. In real projects, use fixtures or mock services to establish state explicitly and avoid depending on environment data.

Points to check:

- The response uses the media type requested by the client.
- The resource includes the `self` relation and required navigation relations.
- Action links only appear when business conditions allow.
- Links for each element in a collection point to the right resource.
- If affordances are exposed via HAL-FORMS, verify templates, HTTP methods, and input metadata against the published contract.
- Clients and tests do not depend on hardcoded hosts, ports, or full URIs if those values can vary across environments.

## 9. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating URL strings across multiple controllers | Mappings change while stale links persist | Use `linkTo(methodOn(...))`. |
| Returning only data without links | Clients must know paths and business flows upfront | Add appropriate hypermedia models. |
| Using the URI as the operation's meaning | Clients become coupled to path structure | Use meaningful relations such as `cancel`, `orders`. |
| Always returning the cancel link even for delivered orders | Clients see actions that are no longer valid | Add links conditionally based on state and permissions. |
| Assuming link presence implies authorization | Direct requests can bypass the client UI | Enforce permissions and state checks on the server. |
| Changing the meaning of a published relation | Older clients misinterpret the action | Keep semantics stable or introduce a new relation. |
| Duplicating link-building logic in multiple places | Responses for the same resource type become inconsistent | Use `RepresentationModelAssembler`. |

## 10. Implementation workflow

When adding hypermedia navigation to a resource, you can follow this sequence:

1. Identify the resource and the business states the API needs to represent.
2. Name link relations according to the semantics clients need to understand, e.g., `self`, `orders`, `cancel`.
3. Choose the model type: `EntityModel` for a single object, `CollectionModel` for a collection, `PagedModel` for paged results, or `RepresentationModel` for a custom representation type.
4. Use `linkTo(methodOn(...))` to generate URIs from controller mappings.
5. Add action links only when the operation is available; use affordances when clients need metadata on how to execute them.
6. Choose HAL or HAL-FORMS based on representation requirements and client capabilities.
7. Test relations, media types, and link presence conditions across different states.

Link-based navigation is part of the REST contract. When relations are named clearly, generated consistently, and tested for behavior, clients can discover resources and actions through server responses, while the application gains room to reorganize URIs without forcing every client to know every path ahead of time.
