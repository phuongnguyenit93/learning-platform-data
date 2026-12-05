# Embedded Resources and Top-Level Links

An `/api/orders` endpoint may return a list of orders. Clients typically need two kinds of information: the data of each order to render the list, and links to continue navigating. In HAL, Spring HATEOAS represents these two kinds of information in two different places: embedded resources reside in `_embedded`, while the current resource's navigation links reside in `_links` at the top level.

These two levels serve distinct roles. The top-level `self` link points to the collection being described; top-level `search` or `next` links help clients discover other capabilities or pages. Each embedded resource can have its own `_links`, such as a `self` link pointing to a specific order or a `customer` link leading to the related customer.

## What Are Embedded Resources and Top-Level Links?

In HAL, a representation can contain:

- **`_links`:** links describing relationships between the current resource and other resources. At the root level, these are the links of the current collection or resource.
- **`_embedded`:** representations of other resources included directly in the response under a relation. Each embedded resource can contain its own data and links.

Example response for an order collection:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders"
    },
    "search": {
      "href": "https://api.example.com/api/orders/search"
    }
  },
  "_embedded": {
    "orders": [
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
    ]
  }
}
```

In this response:

- `._links.self` is the top-level self link of the `/api/orders` collection.
- `._links.search` is the top-level link to the search capability.
- `._embedded.orders` contains the embedded order representations.
- `._embedded.orders[0]._links.self` points to the item resource `ord-1042`.
- `._embedded.orders[0]._links.customer` points to the related customer resource.

An embedded resource is not just an arbitrary nested JSON object. It represents a related resource and can carry its own data and hypermedia. If you only need a descriptive property such as `status` or `total`, keep it as a field on the order representation—there is no need to create a new `_embedded` relation.

## Distinguishing the Two Link Levels

Top-level links describe the current collection or navigation relationships from the collection. Links inside an embedded item describe that item and its related resources.

| Location | Example Relation | Common Target | Meaning |
| --- | --- | --- | --- |
| Top-level `_links` | `self` | `/api/orders` | The collection currently being returned. |
| Top-level `_links` | `search` | `/api/orders/search` | Order search endpoint. |
| Top-level `_links` | `next` | `/api/orders?page=1` | The next page of the collection. |
| Embedded item `_links` | `self` | `/api/orders/ord-1042` | The embedded order itself. |
| Embedded item `_links` | `customer` | `/api/customers/cus-73` | The customer related to the order. |
| Embedded item `_links` | `cancel` | `/api/orders/ord-1042/cancellation` | An action that can be performed on the order if conditions allow. |

Do not place each order's `self` link in the top-level collection. Putting all item links at the root level makes it hard for clients to tell which link belongs to which item. Conversely, do not place the collection's `next` link inside an item because pagination is a property of the collection.

## Building Embedded Resources with CollectionModel and EntityModel

Spring HATEOAS provides `CollectionModel<T>` to represent a collection and `EntityModel<T>` to wrap an item with its own links. When a collection contains `EntityModel` instances, each element is serialized as an embedded resource that can carry its own `_links`.

Suppose we have an order DTO:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(
    UUID id,
    String status,
    BigDecimal total
) {
}
```

`@Relation` defines the relation names used when embedding an item and a collection. `collectionRelation = "orders"` places the collection under `_embedded.orders`. Relations should remain stable because clients may rely on them to locate embedded resources.

The assembler builds the representation for each item:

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

        return EntityModel.of(view,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel(),
            linkTo(methodOn(CustomerController.class).one(order.getCustomerId()))
                .withRel("customer"));
    }
}
```

The assembler converts the domain object into a DTO and adds item-level links. The example assumes `Order` has corresponding getters, `OrderController.one(UUID)` returns order details, and `CustomerController.one(UUID)` returns the customer. If the customer does not exist or may not be disclosed, handle that condition before adding the link.

The controller builds the collection and adds top-level links:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orders, OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        CollectionModel<EntityModel<OrderView>> collection =
            assembler.toCollectionModel(orders.findAll());

        collection.add(
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
        collection.add(
            linkTo(methodOn(OrderController.class).search(null))
                .withRel("search"));

        return collection;
    }
}
```

The example assumes the controller has a `search(String status)` method mapped to the search endpoint and `OrderService.findAll()` returns `Iterable<Order>`. `toCollectionModel(...)` uses the assembler to build links for each item. The two `collection.add(...)` calls add collection-level links.

When serialized as HAL, the result has a structure similar to the opening example: `_embedded.orders` holds the items, and root `_links` holds `self` and `search`. Each item has its own `_links.self` and `_links.customer`.

## Using CollectionModel with DTOs Without Item Links

Not every collection needs links for each item. If clients only need to read a small list of data and do not need to open each resource via hypermedia, you can return `CollectionModel<OrderView>`:

```java
CollectionModel<OrderView> collection = CollectionModel.of(
    orderService.findRecentViews(),
    linkTo(methodOn(OrderController.class).recent()).withSelfRel());
```

In this case, the collection still has a top-level `_links.self`, while the embedded elements are plain DTO data. There is no `_links` inside each item because the element type is not `EntityModel` or a custom `RepresentationModel`.

If clients need to navigate to individual orders, use `CollectionModel<EntityModel<OrderView>>` or a custom item model type. This decision should come from the actions clients need to perform, not just from wanting more links in the response.

## What Can Top-Level Links Describe?

Top-level links typically help clients discover or navigate the collection:

- `self`: URI of the current collection, preserving active filters, sorting, or paging.
- `search`: endpoint for searching or filtering the collection.
- `next`, `prev`, `first`, `last`: navigation between pages when the API is paginated.
- `profile`: documentation describing the structure or semantics of the representation.
- `create`: an API-defined extension relation if the collection allows creating items.

Add a link only when the target action or resource actually exists and the caller is allowed to use it. If the collection depends on user state, permissions, or filters, the links must accurately reflect the request context.

Example of a filtered collection:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all(
        @RequestParam(required = false) String status) {

    var result = orders.findAll(status);
    var collection = assembler.toCollectionModel(result);

    collection.add(linkTo(methodOn(OrderController.class).all(status))
        .withSelfRel());

    return collection;
}
```

The self link must preserve the current `status` value. Dropping query parameters would cause a client following the self link to receive a different collection from the representation it just received.

## Embedded Resources vs. Link-Only Resources

HAL lets the server choose between embedding representations or providing only links to related resources. The two approaches have different trade-offs:

| Criterion | Embedded resource | Link-only resource |
| --- | --- | --- |
| Data in response | Related resource data is present directly in `_embedded`. | Only a link in `_links`; client must follow the link to fetch the representation. |
| Request count | Can reduce follow-up requests. | May require extra requests. |
| Payload size | Larger when embedding many items or large data. | Smaller. |
| Freshness | Data is a snapshot at the time the response was created. | Client fetches the latest representation when following the link. |
| Caching | Collection cache may hold copies of related data. | Related resources can be cached independently. |
| Authorization | Server must ensure embedded data is permitted in the current request. | Permissions are checked when the client accesses the target resource. |

Embed small data that clients frequently need alongside the parent resource, such as a few customer summary fields in an order list. Provide links only when the related resource is large, rarely used, changes independently, needs separate caching, or has a different access policy.

Do not embed the entire domain object graph. Embedding needs clear boundaries to avoid oversized payloads, relationship cycles, unnecessary data exposure, and freshness issues.

## Can You Both Embed and Provide Links?

Yes. An embedded resource can include a `self` link so clients can open the standalone representation later. For example, an order list embeds a few fields for each order while each item has a `self` link to the full resource. Clients can use the embedded data for quick rendering and follow the link if they need to load the latest details.

Similarly, a parent resource can embed a related representation under `_embedded.customer` while also providing `_links.customer` pointing to the customer's canonical URI. This is useful when clients frequently need a customer summary immediately but still need to navigate to the full resource.

When providing both, clearly define what snapshot or projection the embedded representation represents and which canonical resource the link points to. Avoid leaving clients unsure which data is the source of truth when the two representations differ in timestamp.

## Relation Names in _embedded

Relation names in `_embedded` are part of the HAL contract. Spring HATEOAS can infer names from the representation type or use `@Relation` to configure item and collection names:

```java
@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(UUID id, String status) {
}
```

With this configuration, the collection relation is `orders`. The item relation is `order` and can be used by HAL mechanisms that need to represent a single item under the corresponding relation. Inspect the actual serialized JSON because relation names depend on the model type and relation provider configuration.

Do not let clients depend on Java class-derived names like `orderViewList` if those are only framework-inferred defaults. Renaming an internal class should not accidentally change the `_embedded` key clients rely on.

## Embedded Resources and Top-Level Links in Pagination

When a collection is paginated, top-level links typically include `self`, `first`, `prev`, `next`, and `last`. `_embedded` contains the items on the current page. Page navigation links belong to the collection, not to individual items.

Spring Data HATEOAS can convert a `Page<T>` into a `PagedModel` using `PagedResourcesAssembler`:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(Pageable pageable) {
    Page<Order> page = orders.findAll(pageable);
    return pagedResourcesAssembler.toModel(page, assembler);
}
```

The example assumes `PagedResourcesAssembler<Order>` is injected into the controller and `assembler` has type `RepresentationModelAssembler<Order, EntityModel<OrderView>>`. The paged assembler generates page metadata and top-level navigation links; the item assembler creates the representation and individual links for each order.

Do not place the `next` link inside each embedded item. That link represents the next page of the collection. Clients should follow `next.href` instead of manually incrementing a `page` parameter or assembling URLs themselves.

## Testing Embedded Resources and Top-Level Links

Tests should verify the HAL response structure at both levels. With MockMvc:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.parseMediaType("application/hal+json")))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.search.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.customer.href").exists());
```

This test verifies that top-level links and item links are in their proper places. `orders` is the embedded relation name configured with `@Relation` in the example.

For empty collections, HAL may omit `_embedded` because there are no elements. Therefore, check top-level links independently:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

Cases that should have dedicated tests:

- A collection with multiple items where each item has the correct `self` link.
- Top-level `self` pointing to the collection, not the first item.
- Current filter/sort/page preserved in the top-level self link.
- Embedded relation keeping its published name.
- Link to related resources appearing when the relationship is accessible.
- Embedded data containing no sensitive fields or fields outside the projection.
- Empty collections still returning collection-level links per contract.
- Pagination links residing in top-level `_links`, not inside items.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing top-level `_links` with links inside embedded items | Clients look for links at the wrong level and fail to navigate. | Identify which resource each link describes and place it at the right level. |
| Returning `CollectionModel<DTO>` and expecting items to have `_links` | Embedded items contain data only, with no item links. | Use `CollectionModel<EntityModel<DTO>>` or a custom model if item links are needed. |
| Placing per-item links at the top level | Impossible to tell which link belongs to which order. | Place item links inside each item's representation. |
| Embedding too much data | Large, slow payloads that are hard to cache. | Embed only a small projection clients frequently need; provide links for the rest. |
| Failing to keep `_embedded` relations stable | Class renames can prevent clients from finding the collection. | Configure `@Relation` and test HAL JSON output. |
| Dropping filters from the top-level self link | Clients following the link receive a different collection. | Preserve query parameters that affect the result. |
| Assuming embedded data is always fresh | Clients may use stale snapshots. | Clearly document snapshots and provide a self link to the canonical resource when needed. |
| Embedding data beyond user permissions | Response leaks information from related resources. | Enforce authorization and projections on the server before embedding. |
| Placing pagination links inside items | Clients misinterpret navigation scope. | Place `next`, `prev`, `first`, and `last` in top-level collection links. |

## Key Takeaways

- HAL uses `_embedded` to hold representations of related resources and `_links` to expose navigation relationships.
- Top-level `_links` describes the current collection; `_links` inside an embedded item describes that item.
- Use `CollectionModel<EntityModel<T>>` when a collection needs per-item links; use `CollectionModel<T>` when only item data is needed.
- `@Relation(itemRelation, collectionRelation)` helps stabilize relation names when embedding.
- Embedded resources reduce follow-up requests at the cost of larger payloads and snapshot semantics; link-only resources allow clients to load representations independently.
- You can both embed and link to the canonical resource if the contract clearly defines the semantics of both representations.
- Pagination links such as `next` and `prev` belong to the top-level collection.
- Test HAL JSON at both collection and item levels, including empty collections, relation names, query context, and access permissions.

## References

- [Spring HATEOAS Reference Documentation – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS API – CollectionModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring HATEOAS API – EntityModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [Spring HATEOAS API – Relation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [HAL – Hypertext Application Language](https://stateless.group/hal_specification.html)
