# Collection Self Links

An order management API has an `/api/orders` endpoint that returns a list of orders. Each order in the list can have a `self` link to open its details, yet the list itself is also a resource that can be referenced. Therefore, the collection response needs a top-level `self` link pointing to the exact collection the client just requested.

In Spring HATEOAS, `CollectionModel<T>` lets you attach links at the collection level. When you add the `self` relation, clients can identify the URI representing the current collection, return to the exact same result set, or store a reference to that representation. A collection's `self` link serves a different role from the `self` link of each element inside the collection.

## What is a collection self link?

A self link is a link with the `self` relation pointing to the resource described by the current representation. For a collection response, the self link must point to that collection; for an item response, the self link must point to the corresponding item.

Example request:

```http
GET /api/orders?status=PENDING&sort=createdAt,desc
Accept: application/hal+json
```

The response can include a collection-level self link:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders?status=PENDING&sort=createdAt,desc"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ord-1042",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/ord-1042"
          }
        }
      }
    ]
  }
}
```

Here there are two levels of self links:

- `$._links.self` at the root level represents the filtered and sorted collection.
- `$._embedded.orders[0]._links.self` represents order `ord-1042`.

Never use an individual item's detail URI as the collection's self link. Conversely, never use the collection URI as each item's self link.

## Why does a collection need a self link?

A self link tells the client the canonical URI of the current collection representation. This is useful when:

- The client needs to save or share the address of the result set being viewed.
- The client needs to reload the collection with the same current filter, sort, or page.
- An intermediary or API tool needs to identify the URI of the resource being described.
- The server changes internal path structures while still providing the right navigation target via hypermedia.
- The client needs to distinguish the current collection from related collections such as a customer's orders or pending orders.

A self link is not a UI "back" link. It identifies the current resource. Clients can use it to reload the representation, whereas navigating back to a previous screen belongs to client-side navigation logic.

## Creating a self link with CollectionModel

Spring HATEOAS provides `CollectionModel.of(content, links...)` to wrap a collection of elements and attach collection-level links. You can use `withSelfRel()` to create the `self` relation.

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

`linkTo(methodOn(...))` generates the URI from the controller mapping. `methodOn(...)` uses a proxy to reference the target method; it does not invoke the real controller method to run business logic. `withSelfRel()` attaches the standard `self` relation to the link.

This example fits a collection without query parameters. If the endpoint has filtering, sorting, or pagination, the self link needs to preserve the context of the current request.

## Preserving filter and sort in the self link

Suppose the endpoint supports filtering by status and sorting by creation time:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping
CollectionModel<OrderView> all(
        @RequestParam(required = false) String status,
        @RequestParam(defaultValue = "createdAt,desc") String sort) {

    List<OrderView> content = orders.findAll(status, sort);

    Link self = linkTo(methodOn(OrderController.class).all(status, sort))
        .withSelfRel();

    return CollectionModel.of(content, self);
}
```

When the request is `/api/orders?status=PENDING&sort=createdAt,desc`, the self link is generated with the same filter and sort values. If the self link pointed only to `/api/orders`, a client following it would receive the default collection rather than the result set currently described.

When the controller normalizes default parameters, the self link may include those default values in the URI. That is a valid choice if the contract treats the normalized URI as the collection identifier. What matters is that clients following the self link receive the same collection semantics.

With multiple query parameters, ensure every parameter affecting the result set is reflected in the self link: filter, sort, page, size, cursor, or locale if locale changes the representation. Never put authentication tokens or sensitive secrets in the query string.

## Creating a self link from the current request

In some cases, you want to preserve the exact URI of the request being processed, including the query parameters that were sent. Spring Web provides `ServletUriComponentsBuilder.fromCurrentRequest()` to obtain the URI from the current request:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

CollectionModel<OrderView> model = CollectionModel.of(
    orders.findAll(status, sort),
    Link.of(ServletUriComponentsBuilder.fromCurrentRequest()
        .build()
        .toUriString())
        .withSelfRel());
```

This preserves the current query string without re-declaring every parameter in `methodOn(...)`. It depends on the Servlet request context and forwarded-header configuration if the application runs behind a reverse proxy. If you need to generate links outside an HTTP request context, such as in a batch job or message consumer, use a URI built from a configured base URL or appropriate mapping instead of calling `fromCurrentRequest()`.

When running behind a proxy, configure Spring Boot to process `Forwarded` or `X-Forwarded-*` headers according to your infrastructure. Otherwise, the self link may contain an internal scheme, host, or port. Only trust forwarded headers from trusted proxies; the edge proxy should strip or overwrite client-supplied headers.

## Self links when items have their own models

A collection often contains items that have their own links. You can convert each DTO into an `EntityModel`, then wrap those models in a `CollectionModel`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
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

        Link collectionSelf = linkTo(methodOn(OrderController.class).all())
            .withSelfRel();

        return CollectionModel.of(content, collectionSelf);
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return toModel(orders.get(id));
    }

    private EntityModel<OrderView> toModel(OrderView order) {
        Link itemSelf = linkTo(methodOn(OrderController.class).one(order.id()))
            .withSelfRel();

        return EntityModel.of(order, itemSelf);
    }
}
```

In this example, `collectionSelf` is attached to `CollectionModel`, while `itemSelf` is attached to each `EntityModel`. Both links use the `self` relation, but they belong to different representations and point to different URIs.

If individual items do not need their own links, you can use `CollectionModel<OrderView>` to avoid extra wrappers. Choosing the element type does not change the requirement that the collection needs its own self link when the hypermedia contract calls for it.

## Self links when using RepresentationModelAssembler

`RepresentationModelAssembler` typically creates links for each item via `toModel(...)`. The default `toCollectionModel(...)` method converts source elements into a collection model; the controller can then append the collection's self link.

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    CollectionModel<EntityModel<OrderView>> collection =
        orderAssembler.toCollectionModel(orders.findRecent());

    collection.add(
        linkTo(methodOn(OrderController.class).all()).withSelfRel());

    return collection;
}
```

The assembler centralizes item-level links, while the controller knows the current collection request and can build a self link matching the filter or sort. If multiple endpoints share the same collection link rules, you can extract a helper method or dedicated component for building collection representations to avoid duplication.

Do not assume `toCollectionModel(...)` automatically adds a self link for the current request. Verify the links produced by the assembler or add the link explicitly in the controller.

## Self links and pagination

For large collections, APIs usually return a page instead of the entire dataset. In this case, `PagedModel` represents the current page and can include `self`, `first`, `prev`, `next`, and `last` links.

The page's self link must reflect the current page, size, sort, and filters. The `next` link points to the following page, and `prev` points to the previous page. Clients should follow these links instead of computing URLs manually.

Spring Data HATEOAS provides `PagedResourcesAssembler` to convert a `Page<T>` into a `PagedModel`. Example:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(Pageable pageable) {
    Page<OrderView> page = orders.findAll(pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

In this example, `pagedAssembler` is a `PagedResourcesAssembler<OrderView>` injected into the controller and `orderAssembler` is a `RepresentationModelAssembler<OrderView, EntityModel<OrderView>>`. The pagination assembler generates metadata and navigation links based on the current request and page. Test the actual links produced under your Spring Data configuration and application's public URI.

With cursor pagination, the self link should preserve the current cursor if the cursor identifies the specific slice being viewed. The `next` link carries the next cursor issued by the server. Clients should not construct cursors from IDs or timestamps when the contract specifies opaque cursors.

## Self links for empty collections

An empty collection is still a valid collection resource if the collection URI exists. For example, a user may have no orders yet, but `/api/orders` remains the entry point to their order list.

```java
CollectionModel<OrderView> empty = CollectionModel.of(
    List.of(),
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

The response may omit `_embedded` or include an empty embedded structure depending on how the serializer renders it. However, the collection-level `self` link should still be present if required by the contract. Do not return `404` merely because a collection has zero elements; `404` is for cases where the requested resource does not exist or is not exposed.

## Verifying self links in HAL

In HAL, the collection-level self link resides at `._links.self.href`. When each item also has a self link, it appears inside the corresponding element under `_embedded`.

Example of testing the collection-level self link with MockMvc:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

If the collection supports filtering and sorting, verify that the self link preserves the query parameters:

```java
mockMvc.perform(get("/api/orders?status=PENDING&sort=createdAt,desc")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.containsString("status=PENDING")))
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.containsString("sort=createdAt,desc")));
```

For a collection containing `EntityModel`, you can also verify item links if the contract requires them:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

`orders` is an illustrative embedded relation name; configure the relation via `@Relation` or a relation provider if you want a stable name, and assert the JSON path matching your application's contract.

Scenarios to test:

- Both non-empty and empty collections contain a self link.
- The collection-level self link points to the collection endpoint, not to the first item.
- The self link preserves the current filter, sort, page, size, or cursor.
- The self link uses the public scheme, host, port, and path prefix when running behind a proxy.
- Each item's self link points to the right resource when items have their own representations.
- `Accept: application/hal+json` returns the expected media type and `_links` structure per contract.

## Common mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Using an item's self link as the collection's self link | Clients follow the self link to a single order instead of the list. | Build the self link from the collection mapping or current request. |
| Omitting the collection-level self link | Clients have no canonical URI to reference or reload the result set. | Add a `self` link to `CollectionModel`. |
| Dropping filter/sort from the self link | Clients following the link get a different collection than the current response. | Preserve every parameter affecting the result set in the link. |
| Assuming `toCollectionModel()` adds a self link automatically | The collection model may lack the `self` relation. | Inspect the assembler output and add the link in the controller when needed. |
| Using `fromCurrentRequest()` outside a request context | No current request exists to build the URI, or wrong links are produced. | Use controller mappings or a configured base URI for background tasks. |
| Ignoring forwarded headers behind a proxy | The self link may point to an internal hostname or scheme. | Configure the proxy and forwarded headers properly; verify in staging. |
| Assuming an empty collection needs no link | Clients struggle to identify the URI of an empty collection. | Keep the self link even when there are no elements. |

## Key takeaways

- A collection's self link points to the current collection; an item's self link points to that individual item.
- Use `CollectionModel.of(content, selfLink)` or add a `self` link to the created model.
- `linkTo(methodOn(...))` constructs URIs from controller mappings; `ServletUriComponentsBuilder.fromCurrentRequest()` preserves the current request URI within a Servlet context.
- The self link should preserve filters, sorting, and pagination/cursor parameters defining the result set.
- `RepresentationModelAssembler.toCollectionModel(...)` maps items; the controller can attach the collection-level self link.
- Empty collections can still be valid resources and should retain their self link.
- Test self links at the collection level, item level, query parameters, and public URLs behind proxies.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – CollectionModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS API – RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring Framework – ServletUriComponentsBuilder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/support/ServletUriComponentsBuilder.html)
