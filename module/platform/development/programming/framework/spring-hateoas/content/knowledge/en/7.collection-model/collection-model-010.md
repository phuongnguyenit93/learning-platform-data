# When to Use CollectionModel

An order management API typically has an endpoint that returns a single order and an endpoint that returns a list of orders. For the detail endpoint, `EntityModel<OrderView>` can wrap a single order's data along with links such as `self` and `orders`. For the list endpoint, clients also need to know where the collection itself is located, where they can navigate next, and what links each element has. This is where `CollectionModel` comes in.

`CollectionModel<T>` is Spring HATEOAS's representation type for a collection of elements. It allows attaching collection-level links while holding elements that may have their own links. Use it when the response genuinely represents a collection resource and needs collection-level hypermedia. If the result set is large and requires pagination metadata, choose `PagedModel` or an appropriate pagination mechanism.

## What Is a Collection Resource?

In REST, a collection is a resource with its own URI, typically representing a group of resources of the same type or a set defined by query criteria. Examples:

| URI | Meaning |
| --- | --- |
| `/api/orders` | Collection of orders the caller is permitted to view |
| `/api/orders?status=PENDING` | Collection of pending orders |
| `/api/customers/cus-73/orders` | Collection of orders scoped to a single customer |
| `/api/orders/ord-1042` | A specific order resource |

A collection can be filtered, sorted, or restricted by access permissions. Therefore, it has its own identity and navigation context, unlike a plain array of data. When a client accesses `/api/orders?status=PENDING`, the response should include a `self` link reflecting that filtered collection so the client can return to those exact results.

A collection resource does not have to correspond directly to a database table. It can be an aggregated result from multiple sources or a virtual set defined by user context, filters, and access policies.

## What Does CollectionModel Provide?

`CollectionModel<T>` wraps a set of elements and collection-level links. It does not decide how to query data, paginate, or check permissions; those responsibilities belong to controllers, services, and the domain layer.

A collection response typically needs two groups of hypermedia:

- **Collection-level links:** `self`, `create`, `search`, `profile`, or other navigation relations. These links describe the collection or actions that apply to the collection.
- **Element-level links:** `self`, `customer`, `cancel`, or per-item relations. These links only appear if the element type has its own hypermedia model, such as `EntityModel<T>` or a class extending `RepresentationModel`.

Therefore, the following two declarations have different meanings:

```java
CollectionModel<OrderView>
CollectionModel<EntityModel<OrderView>>
```

`CollectionModel<OrderView>` provides collection-level links; each `OrderView` is just data. `CollectionModel<EntityModel<OrderView>>` provides collection-level links, and each order can also have its own links.

## When Should You Use CollectionModel?

Choose `CollectionModel` when the following conditions apply:

1. The endpoint returns a set treated as a resource, such as a list of orders, categories, or search results.
2. Clients need collection-level links to return, discover capabilities, or perform operations on the collection.
3. The collection has a finite or reasonably bounded size and does not require dedicated pagination metadata.
4. The application wants to explicitly represent an empty collection while still preserving navigation links.

For example, a list of order statuses with a few elements and a `self` link is a good candidate for `CollectionModel`. A list of millions of orders requires pagination; do not load everything just to put it into a `CollectionModel`.

### Distinguishing List, EntityModel, and PagedModel

| Return Type | When Appropriate | Links and Metadata |
| --- | --- | --- |
| `List<T>` | Internal endpoints or simple array responses that do not need collection-level hypermedia | No dedicated model for placing collection-level links; elements depend on type `T`. |
| `EntityModel<T>` | A single resource | Can hold links for that individual resource. |
| `CollectionModel<T>` | A collection that does not need page metadata | Has collection-level links; each element has links if `T` is a representation model. |
| `PagedModel<T>` | One page of a large collection | Has page metadata and navigation links between pages. |

Not every endpoint returning `List` must be converted to `CollectionModel`. If an API does not use hypermedia and the contract specifies a plain JSON array, `List` may be the right choice. Conversely, if the API exposes collection resources in HAL and clients need navigation, `CollectionModel` provides a clear place to attach links.

`CollectionModel` does not automatically paginate. It also has no metadata such as page number, total elements, or page size. When clients need that information, use `PagedModel` or a clearly designed pagination/cursor mechanism.

## Creating CollectionModel in Spring HATEOAS

You can create the model using `CollectionModel.of(content, links...)`. Simple example with DTOs:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<OrderView> all() {
        List<OrderView> content = orders.findRecent();

        return CollectionModel.of(content,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

This example assumes `OrderService.findRecent()` returns a bounded set and `OrderView` is the API DTO. `linkTo(methodOn(...))` generates URIs from controller mappings; `withSelfRel()` attaches the `self` relation for the collection itself. If the endpoint has filters or sorting, include those parameters in the referenced controller method so the `self` link preserves the query context.

### Adding Collection-Level Links

Besides `self`, a collection can provide links to features applicable to the collection:

```java
CollectionModel<OrderView> model = CollectionModel.of(
    orders.findRecent(),
    linkTo(methodOn(OrderController.class).all()).withSelfRel(),
    linkTo(methodOn(OrderController.class).search(null)).withRel("search"));
```

This example assumes the controller has a `search(String query)` method mapped to the search endpoint. The `search` relation is API-defined; its semantics and usage should be documented in the contract. If an operation has a request body or uses an HTTP method other than GET, you can attach an affordance and select a media type capable of describing operations, such as HAL-FORMS.

Do not add links merely to make the response look rich. Every relation must carry practical meaning for clients and lead to an accessible endpoint.

## CollectionModel Containing Elements with Their Own Links

If clients need to navigate from individual orders to their details, customers, or available actions, wrap each DTO in `EntityModel` before building the collection.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        List<EntityModel<OrderView>> content = orders.findRecent().stream()
            .map(this::toModel)
            .toList();

        return CollectionModel.of(content,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        OrderView order = orders.get(id);
        return toModel(order);
    }

    private EntityModel<OrderView> toModel(OrderView order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }
}
```

In this example, the collection has a `self` link; each element has `self` and `orders`. This organization is useful when clients need to open an order from the list without constructing URIs from IDs themselves.

If per-element links are not needed, using `CollectionModel<OrderView>` is simpler and avoids unnecessary wrappers. Choosing the element type is a separate decision from choosing the collection model.

## Separating Element Mapping with RepresentationModelAssembler

When multiple endpoints need to represent the same item type, use `RepresentationModelAssembler` to centralize the logic for converting DTOs/domain objects into `EntityModel` or custom models.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }
}
```

The controller can call `assembler.toCollectionModel(...)` to convert the entire source collection into `CollectionModel<EntityModel<OrderView>>`, and then add collection-level links:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    CollectionModel<EntityModel<OrderView>> model =
        assembler.toCollectionModel(orders.findRecent());

    model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    return model;
}
```

`toCollectionModel(...)` applies `toModel(...)` to each element. The assembler keeps item links consistent; the controller can still add collection-specific links such as `self`, `search`, or another navigation relation.

If you need to customize how the entire collection is mapped, you can override `toCollectionModel(...)` in the assembler. Only do so when there is a shared representation rule for the collection; query parameters, links for the current request, or navigation policies usually fit better in the controller or a dedicated collection-model component.

## An Empty Collection Is Still a Resource

A collection with no elements can still be accessed and carry meaning. For example, a user has not created any orders yet, yet the `/api/orders` endpoint still exists. The response should keep the `self` link and meaningful relations, such as `search` or `create` if the user has permission to create orders.

```java
CollectionModel<OrderView> empty = CollectionModel.of(
    List.of(),
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

Do not return `404 Not Found` solely because a collection is empty. `404` is appropriate when the requested resource itself does not exist or is not published. An existing collection with no items generally returns `200 OK` with an empty representation. Specific rules must still remain consistent with the API contract.

## CollectionModel and HAL

When the application uses HAL (`application/hal+json`), the collection model is typically serialized with `_embedded` containing the elements and `_links` containing collection-level links.

Illustrative example:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ord-1042",
        "status": "PENDING",
        "_links": {
          "self": { "href": "/api/orders/ord-1042" }
        }
      },
      {
        "id": "ord-1043",
        "status": "SHIPPED",
        "_links": {
          "self": { "href": "/api/orders/ord-1043" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders" },
    "search": { "href": "/api/orders/search" }
  }
}
```

The relation name `orders` in `_embedded` is illustrative. Spring HATEOAS can infer the relation from the element type or configure it via `@Relation` and relation providers. For public APIs, set an explicit collection relation name and test it rather than letting clients depend on default names derived from Java class names.

If using `CollectionModel<OrderView>`, items inside `_embedded` contain only DTO data; if using `CollectionModel<EntityModel<OrderView>>`, each item also has its own `_links`. The two structures serve different navigation needs.

## Filters and the self Link

When a collection is built from query parameters, the `self` link should preserve the parameters that identify that collection. For example, given the request:

```http
GET /api/orders?status=PENDING&sort=createdAt,desc
Accept: application/hal+json
```

then `self.href` should point to the `PENDING` collection with the requested sort order. If the `self` link drops filters or sorting, clients following the link could receive a different result set.

For large collections, filters should be standardized and bounded. Do not put sensitive data or authentication credentials into URIs. Parameters must be validated and subject to the same authorization policies as the original request.

## When to Switch to PagedModel?

`CollectionModel` has no pagination metadata. If a list can grow large, limit the number of elements or switch to `PagedModel<T>`. `PagedModel` adds metadata such as `size`, `number`, `totalElements`, and `totalPages`, and typically includes `first`, `prev`, `self`, `next`, and `last` links.

In Spring Data, `Page<T>` can be converted into `PagedModel` using `PagedResourcesAssembler`. Abbreviated example:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(Pageable pageable) {
    Page<OrderView> page = orders.findAll(pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

This snippet assumes the controller has `PagedResourcesAssembler<OrderView>` and `RepresentationModelAssembler<OrderView, EntityModel<OrderView>>` injected. Spring Data HATEOAS configuration and media types determine the exact response structure.

Use `CollectionModel` for collections of manageable size that do not need page metadata. Use `PagedModel` when clients need to know the current page's position and navigate across multiple pages. For extremely large or continuously changing datasets, cursor pagination may fit better than offset pagination; in that case, the `next` link should carry a server-issued cursor.

## Testing CollectionModel

Tests should verify the status code, media type, collection-level links, and embedded element structure. With MockMvc, you can verify basic HAL properties:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.parseMediaType("application/hal+json")))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded").exists());
```

For an empty collection, verify that collection-level links are still present and the response does not turn into an error simply because there are no elements:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

If the contract specifies the embedded relation name `orders`, you can specifically assert `jsonPath("$._embedded.orders").isArray()`. For a collection with per-item links, verify that an element has `self` and the required relations. JSON paths in tests must match the actual configured relation.

In addition, verify that:

- Filters and sorting are preserved in the `self` link.
- Collection-level links do not appear if the caller lacks permission to perform the corresponding action.
- Each element's `self` link points to the correct resource.
- Overly large collections are bounded or returned as paginated results.
- Clients can follow the provided links without assembling URIs themselves.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `List<T>` when clients need collection-level links | The response has no clear place to attach `self`, `search`, or `create`. | Return `CollectionModel<T>`. |
| Using `CollectionModel` for an unbounded list | Heavy payloads, high memory usage, and slow response times. | Limit results or use `PagedModel`. |
| Assuming `CollectionModel<T>` automatically generates links for each element | Clients lack item links to open details. | Use `CollectionModel<EntityModel<T>>` or a custom model when item links are needed. |
| Adding links only for items and forgetting collection links | Clients struggle to return to the collection or discover collection-level operations. | Add `self` and required collection-level relations. |
| Returning `404` for an empty collection | Clients mistakenly think the collection resource does not exist. | Return an empty collection representation if the collection still exists. |
| Dropping filters/sorting from the self link | Following the self link produces a different result set. | Build links from mappings containing all current query parameters. |
| Letting clients rely on default `_embedded` names | Renaming a Java class can accidentally break the contract. | Configure relations with `@Relation` or a relation provider and write tests. |

## Key Takeaways

- `CollectionModel<T>` represents a collection resource and allows attaching collection-level links.
- Use `CollectionModel<T>` when the collection is of manageable size and does not require pagination metadata.
- Use `CollectionModel<EntityModel<T>>` when each element also needs its own links.
- An empty collection can still be a valid resource and should keep its `self` link.
- With HAL, collections are usually represented via `_embedded` and collection-level links reside in `_links`.
- Preserve filters and sorting in the `self` link; configure stable embedded relation names for public APIs.
- Choose `PagedModel` or cursor pagination when the dataset is large and clients need to navigate across multiple slices of data.
- Test serialized HAL responses for both populated collections and empty collections.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – CollectionModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring HATEOAS API – RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring HATEOAS – HAL Support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring Data – PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
