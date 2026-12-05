# To-One Association

An order usually belongs to a customer. When an API returns an order representation, clients may need to navigate to that customer. This is a *to-one* relationship: from one order, there is at most one related customer. In Spring HATEOAS, this relationship is typically exposed with a link having a relation such as `customer`, pointing to the customer's item resource.

The key point is that domain model relationships and hypermedia relationships solve two different problems. The domain model describes cardinality and business rules; hypermedia links describe how clients discover related resources. Spring HATEOAS does not automatically infer every JPA relationship to include in a response. The application must decide which relationships are exposed, which relation names are used, and whether the caller has permission to access the target.

## What Is a To-One Association?

A to-one association is a relationship in which one object references at most one other object. In a data model, common forms are:

- **Many-to-one:** many orders can reference the same customer; each order has at most one customer.
- **One-to-one:** one user has at most one personal profile, and one profile belongs to at most one user.

Order–customer relationship example:

```text
Order A ───────> Customer 10
Order B ───────> Customer 10
Order C ───────> Customer 24
```

From the perspective of `Order`, `customer` is to-one. From the perspective of `Customer`, `orders` can be to-many. Cardinality depends on the direction being examined and business rules.

In JPA, relationships can be described with `@ManyToOne` or `@OneToOne`. These annotations control persistence mapping, foreign keys, cascading, and fetch strategies. They do not automatically define hypermedia relations or public URIs. Spring HATEOAS handles the representation and link layer in the API.

## How Does a Domain Association Differ from a Hypermedia Link?

Suppose `Order` has a `customer` property referencing a `Customer` object. In the database, the relationship may be stored via `customer_id`. An API client does not necessarily need to receive a `customerId` field to construct URLs itself.

| Domain/persistence | Representation/hypermedia |
| --- | --- |
| `order.getCustomer()` returns the related object. | Link relation `customer` indicates there is a related customer resource. |
| `customer_id` is a storage detail or reference key. | `href` is the public URI for clients to access the resource. |
| `@ManyToOne` or `@OneToOne` describes ORM cardinality. | Relation `customer` describes link semantics in the API contract. |
| Fetch strategy determines how the ORM loads data. | The API decides between link-only or embedding a projection. |

Clients should follow the `href` provided by the server instead of concatenating `/api/customers/` with an ID. This allows the API to change URI structures while clients continue navigating through published relations.

Not every domain association has to appear in the API. Some relationships are strictly internal, contain sensitive data, or have no meaning to clients. Only expose relationships needed for use cases and permitted by access control.

## Representing a To-One Association with EntityModel

Suppose the API has a DTO for an order:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderView(
    UUID id,
    String status,
    BigDecimal total
) {
}
```

The assembler can build the order representation and add a link to the customer:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
            order.getId(),
            order.getStatus().name(),
            order.getTotal());

        EntityModel<OrderView> model = EntityModel.of(view,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());

        Customer customer = order.getCustomer();
        if (customer != null) {
            model.add(linkTo(methodOn(CustomerController.class)
                .one(customer.getId()))
                .withRel("customer"));
        }

        return model;
    }
}
```

The assembler converts the domain object to a DTO and exposes two kinds of links: `self` for the order and `customer` for the to-one association when a customer exists. `methodOn(...)` references the controller mapping to build the URI; it does not invoke the controller method to execute business logic.

The example assumes `Order` has `getCustomer()`, `Customer` has `getId()`, and `CustomerController.one(UUID)` is the endpoint for reading a customer. In a real application, use your project's actual ID types and mappings.

## How Does HAL Represent an Association?

When the response uses HAL (`application/hal+json`), the `customer` link appears inside `_links` of the order representation:

```json
{
  "id": "ord-1042",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/cus-73"
    }
  }
}
```

The `customer` relation carries the semantics of the association; `href` is the address of the target resource. Clients do not need to know foreign keys or internal URL construction rules.

Relation names should be stable, understandable, and consistent. If an API is public across multiple organizations, consider documented URI relations to avoid naming collisions. Do not use titles or Java field names as the relationship identification mechanism instead of `rel`.

## Optional and Required Associations

A to-one association may be required or optional. For example, a draft order might not yet have a customer assigned, or a profile might not yet be linked to a payment account.

If an association is optional and currently has no related object, do not create a link with an empty or `null` `href`. You can omit the `customer` relation from `_links`:

```java
Customer customer = order.getCustomer();

if (customer != null) {
    model.add(linkTo(methodOn(CustomerController.class)
        .one(customer.getId())).withRel("customer"));
}
```

However, a missing link does not necessarily prove the association does not exist. A link might also be hidden due to access policy or because the API does not expose that relationship. If clients need to distinguish clearly between "no customer assigned yet" and "not permitted to view customer", express the appropriate business state in the DTO or provide another affordance/relation according to the contract. Do not leak the existence of sensitive resources just to explain why a link is missing.

If the association is required by business rules, enforce that invariant in the service/database. Omitting a link in a response does not replace domain validation.

## To-One Associations and Embedding

A to-one association can be represented as link-only or by embedding a small projection of the related resource.

| Representation style | Response | When appropriate |
| --- | --- | --- |
| Link-only | `_links.customer.href` points to the customer | The customer has an independent lifecycle, access control, or cache; clients may not need customer data immediately. |
| Embedded projection | Order representation contains a customer summary under a published relation | Clients commonly need a few customer fields at the same time and the data is viewable in the same request. |
| Combined embed and link | Provides a summary alongside a link to the canonical customer resource | Clients need quick display while still being able to navigate to the full resource. |

Do not embed entire domain entities or the entire association graph. Include only the fields clients need, avoiding `Order -> Customer -> Orders` cycles, oversized payloads, and unauthorized data exposure.

A nested JSON object inside a DTO is not automatically a HAL embedded resource. If you want to expose a hypermedia relationship, define the relation and representation structure according to the HAL conventions supported by your application; test the serialized response rather than only inspecting Java objects.

## Representing the Inverse Relationship

If a customer has many orders, the customer representation can provide an `orders` link to that customer's order collection:

```java
Link orders = linkTo(methodOn(OrderController.class)
    .byCustomer(customer.getId()))
    .withRel("orders");
```

The controller can map the collection by customer:

```java
@GetMapping("/by-customer/{customerId}")
CollectionModel<EntityModel<OrderView>> byCustomer(
        @PathVariable UUID customerId) {
    return orderAssembler.toCollectionModel(
        orderService.findByCustomer(customerId));
}
```

This example shows bidirectional navigation: from an order to a customer via `customer`, and from a customer to its set of orders via `orders`. The relation in the inverse direction typically points to a collection, not a single item.

You do not always have to expose both directions. Only add the inverse link if clients need to discover it and the caller has permission to access the target collection.

## Modifying a To-One Association

Reading an association and modifying an association are two different capabilities. The `customer` link in an order representation usually only identifies the related customer. If the API allows assigning or changing the customer, expose that operation separately with an appropriate endpoint and affordance.

Example endpoint for changing an order's customer:

```java
import java.util.UUID;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

public record AssignCustomerRequest(@NotNull UUID customerId) {
}
```

Endpoint:

```java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PutMapping("/{orderId}/customer")
EntityModel<OrderView> assignCustomer(
        @PathVariable UUID orderId,
        @Valid @RequestBody AssignCustomerRequest request) {

    Order updated = orderService.assignCustomer(
        orderId, request.customerId());

    return orderAssembler.toModel(updated);
}
```

`PUT /api/orders/{orderId}/customer` replaces the customer relationship at this relationship resource according to the API contract. If the endpoint only updates partially or requires different semantics, you can choose PATCH. The service must verify that the customer exists, the caller is authorized to assign that customer, and business rules permit the change.

You can describe the assignment operation with an affordance:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;

Link self = linkTo(methodOn(OrderController.class).one(order.getId()))
    .withSelfRel();

if (order.canChangeCustomer()) {
    self = self.andAffordance(afford(
        methodOn(OrderController.class)
            .assignCustomer(order.getId(), null)));
}
```

`assignCustomer(...)` inside `methodOn` is only referenced to capture mapping and metadata. The `null` placeholder does not send a request or change the association. Hiding an affordance is not a security mechanism; the endpoint must still check permissions and invariants when receiving an actual request.

The example uses `order.canChangeCustomer()` as an illustrative domain method for the condition under which the association can change; the application should implement this condition according to real state and business policies.

## Security When Exposing To-One Links

A link to a related resource can reveal information about the existence of a resource or the relationship between two objects. Before adding a link, consider:

- Whether the caller is permitted to read the target resource.
- Whether they are allowed to know this association exists.
- Whether the ID or URI leaks sensitive information.
- Whether an embedded projection contains fields the caller is not allowed to see.
- Whether the target endpoint enforces authorization independently rather than relying on link publication.

Do not treat a link as access permission. Clients can construct or call URIs manually or reuse stale responses. The target resource's controller/service must authenticate and authorize every request.

If responses are cached, links that depend on user/tenant/role need an appropriate cache policy. Avoid sharing representations containing personalized links or role-scoped embedded data across multiple users.

## Performance and Association Loading

An assembler calling `order.getCustomer()` for each order can trigger lazy-loading queries. When building a large collection, this can cause N+1 queries: one query to fetch the list of orders plus one query per customer.

Common solutions:

- Use fetch joins, entity graphs, or batch fetching when the use case truly needs association data.
- Use projections/query DTOs to pre-fetch required IDs or fields for the representation.
- Build links solely from already-available IDs if loading the full related entity is unnecessary.
- Bound collections and paginate to avoid generating too many links in a single response.
- Do not call separate services or repositories per item from a processor/assembler when data can be prepared in batches.

Do not switch every association to eager fetch just to build hypermedia links. Links need a URI and identifier, not necessarily the entire target resource loaded.

## Testing To-One Associations

Tests should verify that the relation is correct, the URI points to the right item, and optional associations are represented consistently.

### Testing links in HAL

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href")
        .value(org.hamcrest.Matchers.endsWith(
            "/api/customers/" + customerId)));
```

This test confirms the order has a self link and a `customer` relation pointing to the right customer. If the host varies by environment, check the path or configure a fixed base URI in tests.

### Testing optional associations

```java
mockMvc.perform(get("/api/orders/{id}", draftOrderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer").doesNotExist());
```

This test assumes a draft order has no customer assigned yet and the contract specifies omitting the `customer` relation when the association is null. If the API represents unassigned state with a separate field, assert that field alongside the link.

### Testing target endpoints and permissions

In addition to asserting generated links, call the customer endpoint with authorized and unauthorized users. Verify the server returns appropriate status codes and does not leak data through embedded representations or links. If the association is modified via PUT/PATCH, test valid customers, nonexistent customers, insufficient permissions, and invariant violations.

## Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Returning `customerId` and requiring clients to assemble URLs | Clients depend on internal URI structures. | Expose the `customer` relation with an `href` generated from mappings. |
| Confusing `@ManyToOne` with a hypermedia relation | Persistence mapping is treated as the API contract. | Explicitly build links in an assembler or model builder. |
| Creating a link when the association is null | Response has an empty `href` or invalid link. | Only add the relation when there is a valid target. |
| Assuming a missing link means no association exists | Clients can misinterpret when links are hidden by permissions. | Represent business state explicitly when disambiguation is needed. |
| Embedding entire related entities | Large payloads, cycles, and data-leak risks. | Use small projections or link-only resources. |
| Exposing links without checking permissions on target endpoints | Clients can access URIs directly. | Enforce authorization independently on every endpoint. |
| Lazy-loading associations per item | Triggers N+1 queries when returning collections. | Use projections, batch fetching, or appropriate queries. |
| Reusing the same relation for different meanings | Clients cannot tell which relationship the target resource represents. | Choose stable relations with clear semantics. |

## Key Takeaways

- A to-one association is a relationship from one resource to at most one other resource; for example, an order has one customer.
- `@ManyToOne` and `@OneToOne` describe persistence relationships; they do not automatically generate hypermedia links.
- Use `EntityModel` and a relation such as `customer` to expose a link to the related item resource.
- Clients follow `href` instead of constructing URLs from foreign keys or IDs.
- For optional associations, only create links when there is a valid target; a missing link does not necessarily prove an association does not exist.
- Choose link-only, embedded projection, or a combination based on client needs, payload size, caching, and access permissions.
- Use dedicated affordances if the API allows changing the association; endpoints must still verify permissions and invariants.
- Watch out for lazy loading/N+1 when generating links for collections, and test existing relations, null cases, permissions, and target URIs.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – EntityModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [Spring HATEOAS API – WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
