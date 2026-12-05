# Representation Generation Flow

## Objectives

The representation generation flow in Spring HATEOAS starts from an HTTP request, passes through Spring MVC and the application service, converts the domain object into a resource model via an assembler, adds links or affordances, and then serializes the model according to the negotiated hypermedia media type.

After this lesson, you will be able to explain the responsibilities of the controller, service, `RepresentationModel`, `RepresentationModelAssembler`, and message converter; describe how to create a representation for a single resource or collection; and identify the tests needed to protect the HTTP contract.

## 1. What is a Representation?

A representation is how the server presents a resource to the client in an HTTP response. It typically combines data properties with hypermedia controls such as links and affordances.

Example of a HAL order representation:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "total": 125000.00,
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "collection": {
      "href": "/orders"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

The `id`, `status`, and `total` fields describe the order state. The relations in `_links` tell the client which resources it can read or which actions it can discover.

A representation does not necessarily mirror a database entity. Entities serve persistence and business logic; representations serve the HTTP contract. Separating the two models helps the API control exposed fields and evolve persistence without forcing clients to change.

In Spring HATEOAS, `RepresentationModel` is the foundation for attaching links. `EntityModel<T>` represents a single resource, `CollectionModel<T>` represents a collection, and `PagedModel<T>` represents a paginated collection.

## 2. Overall Flow from Request to Response

```mermaid
sequenceDiagram
    participant Client
    participant MVC as Spring MVC
    participant Service as Application Service
    participant Repo as Repository
    participant Assembler
    participant Converter as Hypermedia Converter

    Client->>MVC: HTTP request + Accept
    MVC->>MVC: Match handler and negotiate media type
    MVC->>Service: Invoke use case
    Service->>Repo: Load or update domain data
    Repo-->>Service: Domain object
    Service-->>MVC: Result
    MVC->>Assembler: Convert domain object
    Assembler->>Assembler: Map data and add links
    Assembler-->>MVC: Representation model
    MVC->>Converter: Serialize representation
    Converter-->>Client: Status + headers + HAL body
```

Main steps:

1. The client sends a request and declares which response media types it can handle via `Accept`.
2. Spring MVC selects the handler, binds path/query parameters, and performs content negotiation.
3. The controller invokes the application service.
4. The service executes business logic and accesses the repository.
5. The assembler converts the domain object into a representation model.
6. The assembler builds links and can attach affordances.
7. The controller returns the model to Spring MVC.
8. The hypermedia converter serializes the model into HAL or the configured format.
9. The server returns the status, headers, and body to the client.

This is an architectural responsibility model. Specific configurations may vary across Spring Boot applications, but the final HTTP response remains the contract to be tested.

## 3. Requests and Content Negotiation

The `Accept` header tells the server which representation the client wants to receive:

```http
GET /orders/order-42 HTTP/1.1
Accept: application/hal+json
```

A controller can advertise its media type using `produces`:

```java
@GetMapping(
        value = "/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
)
public OrderModel getOrder(@PathVariable UUID id) {
    // Fetch order and return representation.
}
```

If an endpoint only supports HAL JSON while the client only accepts XML, Spring MVC typically returns `406 Not Acceptable`. Declaring `produces` does not automatically create a converter; the application still needs the corresponding hypermedia support.

For request bodies, `Content-Type` describes the format the client sends. For example, a client sends JSON to create an order and wants to receive HAL:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": "customer-7"
}
```

`consumes` can restrict incoming media types. Do not confuse `Accept` with `Content-Type`: one header negotiates the response, while the other describes the body being sent.

## 4. Controller Coordinates, Service Handles Business Logic

The controller is the bridge between HTTP and the application layer. It binds request parameters, calls the service, and returns the appropriate response type. Controllers should not contain all querying, state-transition, and link-building logic.

Abbreviated controller example:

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
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public OrderModel getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @PostMapping("/{id}/cancel")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

`OrderService` and `Order` represent the application's business layer and domain model. `getRequired` retrieves the order or throws a not-found error; `cancel` enforces cancellation rules.

The controller focuses on coordination. Whether an order can be cancelled belongs to the domain/service. The assembler uses the determined state to decide whether to advertise the cancel link in the representation.

## 5. Domain Objects and Representation Models

Domain objects hold business data and behavior, such as checking state or enforcing invariants. Representation models describe the data exposed over HTTP along with hypermedia relationships that clients can discover.

Example model:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;

public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal total;

    public OrderModel(UUID id, String status, BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

Extending `RepresentationModel<OrderModel>` enables the model to carry links. Data properties are chosen intentionally; the API does not need to expose every field of the entity.

Returning JPA entities directly can leak internal fields, lazy relationships, or database structure. Dedicated representations help control exposed data and evolve contracts more independently.
## 6. Assemblers Convert Domain Objects to Representations

`RepresentationModelAssembler` centralizes the logic for mapping a domain object to a representation. This is the right place to construct models and add resource-specific links.

For custom business relationships, define a stable relation:

```java
import org.springframework.hateoas.LinkRelation;

public final class OrderRelations {

    private OrderRelations() {
    }

    public static final LinkRelation CANCEL =
            LinkRelation.of(
                    "https://api.example.com/rels/cancel"
            );
}
```

The assembler uses that relation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus(),
                order.getTotal()
        );

        model.add(linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId()))
                    .withRel(OrderRelations.CANCEL));
        }

        return model;
    }
}
```

The example assumes the domain object has `canBeCancelled()`. `linkTo(methodOn(...))` constructs links based on controller mappings and actual arguments. `withSelfRel()` attaches the `self` relation; the extension relation `CANCEL` identifies the cancellation capability in the API's vocabulary.

The assembler does not perform the cancellation. It only advertises the capability if the current state allows it. The cancel endpoint must still verify state and authorization when the actual request arrives.

Do not create dynamic relations containing IDs such as `cancel-order-42`. Relations describe the type of relationship; resource identifiers belong in `href`.

## 7. Link, Relation, and Href Have Distinct Responsibilities

A link typically has three parts:

| Component | Role |
|---|---|
| Relation | Indicates the relationship or capability |
| `href` | Target URI provided by the server |
| `title` | Human-friendly label if present |

Clients should look up a known relation and follow its `href`. Clients should not hard-code IDs into URLs or infer actions from path names.

Example:

```json
{
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/order-actions/action-91",
      "title": "Cancel order"
    }
  }
}
```

The server can change the cancel URI from `/orders/{id}/cancel` to `/order-actions/{actionId}` while clients still look up the cancel relation. The requirement is that relation semantics stay unchanged and the new URI is advertised in the response.

Prefer IANA relations when semantics match. For custom business relationships, use stable URI relations and document their semantics. `title` does not replace relation because titles can be localized.

## 8. Affordances Describe How to Execute Actions

Basic HAL links provide a relation and `href`, but do not always describe enough about how to send a write request. For actions such as cancel, approve, or refund, the client may need to know:

- HTTP method.
- Request media type.
- Input properties.
- Required fields and validation.
- Expected response or error types.

Spring HATEOAS supports affordances to add action metadata. When serialized into an affordance-capable format, such as HAL-FORMS, this information can be represented as templates for clients to discover.

Illustrative HAL-FORMS example:

```json
{
  "_links": {
    "self": {
      "href": "/orders/order-42"
    }
  },
  "_templates": {
    "cancel": {
      "title": "Request order cancellation",
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "prompt": "Cancellation reason",
          "required": true
        }
      ]
    }
  }
}
```

This is an illustrative contract example. Template names, input fields, and affordance configuration in code must match the actual API. Do not assume a plain HAL link automatically includes the HTTP method or request schema.

Affordances describe actions advertised by the server at representation creation time. The server must still validate permissions, state, and input data at the target endpoint because conditions may have changed after the client read the response.

## 9. How Collections and Pagination Build Representations

When a response contains multiple resources, Spring HATEOAS provides suitable models:

| Model type | When to use |
|---|---|
| `EntityModel<T>` | Single resource with links |
| `CollectionModel<T>` | Collection of resource models |
| `PagedModel<T>` | Collection with page metadata and navigation links |

For a simple collection, each entity can be converted via the assembler and wrapped:

```java
List<OrderModel> items = orderResults.stream()
        .map(assembler::toModel)
        .toList();

CollectionModel<OrderModel> collection =
        CollectionModel.of(items);
```

For a Spring Data `Page<Order>`, `PagedResourcesAssembler<Order>` converts the page into a `PagedModel<OrderModel>`:

```java
Page<Order> page = orderService.findOrders(pageable);

PagedModel<OrderModel> representation =
        pagedAssembler.toModel(page, assembler);
```

The assembler is invoked for each item to produce its own resource model. The paged assembler adds page metadata and navigation links such as `first`, `prev`, `self`, `next`, and `last` when applicable.

Clients must check whether a link exists before following it. The first page has no `prev`; the last page has no `next`. Do not manually build URLs by incrementing page numbers when the server already provides links.

## 10. RepresentationModelProcessor Adds Shared Rules

In some applications, multiple representations need the same kind of link or metadata added. `RepresentationModelProcessor` can be used to apply shared logic to matching models.

For example, a processor can add a link to a documentation page or API root for a group of resources. This avoids repeating the same logic across multiple assemblers.

However, do not move all link-creation logic into processors. Assemblers remain the natural place for links tied directly to a domain object and its state. Processors fit cross-cutting rules with clear scope that do not depend heavily on specific business types.

When using a processor, clearly determine:

- Which `RepresentationModel` type the processor handles.
- Under what conditions the processor applies.
- Whether links might collide with links already created by assemblers.
- Whether the processor depends on request context, principal, or locale.
- Which tests verify that added links do not appear on the wrong resources.

A processor is an extension point in the pipeline, not a mandatory requirement for every API.
## 11. Serializing Models into HAL Responses

After the controller returns a `RepresentationModel` or collection model, Spring MVC selects a message converter matching the response media type. Spring HATEOAS provides integration to serialize models into the configured hypermedia format.

Example HAL response:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "order-42",
  "status": "PENDING",
  "total": 125000.00,
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

Java models do not automatically become HAL JSON just because they extend `RepresentationModel`. The application must have hypermedia support and the appropriate converter enabled, and the request must negotiate the right media type.

In HAL JSON, links are serialized under `_links`; collections may include `_embedded`; paged models also include `page` metadata. In HAL-FORMS, affordances can be serialized into `_templates` depending on configuration and models.

Do not label plain JSON without HAL structure as `application/hal+json`. Conversely, if an endpoint commits to HAL, verify that the actual body contains the relations advertised by the contract.

## 12. Error Handling in the Representation Flow

Not every request succeeds in producing a resource model. A resource might not exist, input data might be invalid, or the principal might lack permissions.

Errors should be represented using HTTP status codes and an error representation with a clear contract. Problem Details example:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order does not exist."
}
```

`application/problem+json` is a separate media type. Problem Details is not automatically HAL and does not automatically contain `_links`. If the API needs a link to error documentation, an HTTP `Link` header with the `describedby` relation or a documented extension can be used.

Errors thrown inside controllers can be handled with `@RestControllerAdvice`. Authentication and authorization errors raised in the Spring Security filter chain may require `AuthenticationEntryPoint` and `AccessDeniedHandler` to preserve the same error contract.

## 13. Controlling Links by State and Permissions

An assembler can conditionally advertise a link only when the corresponding capability is available. For example, if an order is in the `PENDING` state and the principal has cancellation permission, the representation can include the cancel relation.

This improves client experience: the client knows which actions the server is advertising. However, hiding links is not a security mechanism. Clients can save URIs from earlier responses or send requests directly to endpoints. Therefore:

- The assembler only advertises links when state and permissions match.
- The service/domain re-checks business invariants when executing the action.
- The security layer authenticates the principal and checks authorities at the endpoint.
- The server returns an appropriate error if state or permissions have changed.

If a representation is cached while links depend on the principal, evaluate the caching policy. Responses may need `Cache-Control: private` or `no-store` depending on the data and requirements. Never let a cache serve a privileged user's representation to an unauthorized user.

## 14. Testing Each Stage and End-to-End Contracts

Each layer can be tested individually, along with integration tests covering the full flow.

| Layer | Test coverage |
|---|---|
| Service | Returns the right domain object, handles not-found cases and business rules |
| Assembler | Maps data properties accurately and produces the right relations/hrefs |
| Controller | Binds parameters, calls the right service, returns the expected model and status |
| Hypermedia converter | Serializes the right media type and HAL/HAL-FORMS structure |
| HTTP contract | Status, headers, body, links, and conditions under which links appear |

Example assembler test:

```java
@Test
void addsSelfAndCancelLinksForCancellableOrder() {
    Order order = anOrderThatCanBeCancelled();

    OrderModel model = assembler.toModel(order);

    assertThat(model.getRequiredLink(IanaLinkRelations.SELF))
            .isNotNull();
    assertThat(model.getLink(OrderRelations.CANCEL))
            .isPresent();
}
```

Example MockMvc test for a HAL response:

```java
@Test
void returnsHalOrderRepresentation() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(orderId.toString()))
            .andExpect(jsonPath("$._links.self.href").exists());
}
```

For optional links, test both presence and absence cases:

- Cancellable order and authorized principal: the cancel relation appears.
- Completed order or unauthorized principal: the cancel relation does not appear.
- Calling the cancel endpoint directly without sufficient permissions is still rejected.
- Unsupported `Accept` header results in 406 according to mappings.
- Request body with unsupported `Content-Type` results in 415 if the endpoint restricts `consumes`.

Do not only check that JSON parses. Tests must verify the response `Content-Type`, relation keys, `href`, status code, and link semantics.

## 15. Common Pitfalls in the Pipeline

**Returning entities directly from controllers.** Persistence models get exposed and links are hard to control. Use representation models and assemblers.

**Putting business logic into assemblers.** State rules become detached from the domain/service. Assemblers should read state already determined by the domain and represent capabilities accordingly.

**Hard-coding URIs in clients.** Clients become coupled to internal routes. The server advertises `href`; clients follow known relations.

**Creating links without clear relations.** Clients have to guess intent. Use IANA relations or semantic extension URIs.

**Advertising write links without describing the request.** Clients know an action exists but not the method/body. Use affordances or HAL-FORMS when operations need description.

**Treating hidden links as authorization.** Old requests can still be sent. Endpoints must verify permissions and state.

**Setting the wrong `Content-Type`.** Clients cannot trust the representation. Use `produces`, proper converters, and contract tests.

**Neglecting error representations.** Clients receive HTML or inconsistent schemas on failure. Standardize on Problem Details and test security errors as well.

**Using processors instead of every assembler.** Domain logic becomes hard to trace. Use processors for cross-cutting rules and assemblers for resource mapping.

**Not checking base URIs behind proxies.** Links may contain internal hosts or schemes. Configure forwarded headers and test generated URLs in deployed environments.

## 16. Checklist for Reading a Representation

When receiving a Spring HATEOAS response, read it in order:

1. Check the HTTP status and `Content-Type`.
2. Identify the media type: HAL, HAL-FORMS, or Problem Details.
3. Read data properties to understand resource state.
4. Locate the `self` relation to identify the current resource.
5. Read other relations to discover collections, related resources, or actions.
6. If embedded resources exist, read the relation of each embedded collection.
7. If page metadata exists, check page number, size, and total.
8. If affordances/templates exist, inspect method, content type, and input properties.
9. Safely ignore unknown relations; do not infer semantics from URLs.
10. Follow `href` provided by the server and handle subsequent response statuses.

This checklist is also useful when reviewing responses in logs, Postman, MockMvc output, or contract tests.

## Conclusion

The representation generation flow in Spring HATEOAS starts with the HTTP request and content negotiation, passes through the controller and service, and converts domain objects into resource models via assemblers. Assemblers produce data properties, links, and appropriate affordances; collections or pagination are wrapped in corresponding models; finally, the hypermedia converter serializes the representation according to the selected media type. Clients read relations and follow server-provided `href` values to continue navigating. When each layer maintains its proper responsibility and the HTTP contract is tested at the output boundary, the API can change routes or internal structures while clients continue interacting using stable semantics.

## References

- [Spring HATEOAS Reference – Fundamentals](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals)
- [Spring HATEOAS Reference – Links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links)
- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [Spring HATEOAS Reference – Paging](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paging)
- [Spring Framework Reference – Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
