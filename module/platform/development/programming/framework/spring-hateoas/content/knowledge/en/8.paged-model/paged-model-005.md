# prev and next Links in Spring HATEOAS

When an API returns a large list, the data is usually split across multiple pages. Clients need to know the current page, whether they can go back to the previous page or forward to the next page, and which URI to use for each step. Spring HATEOAS represents these steps with hypermedia links, most commonly the `prev` and `next` relations.

For Spring Data-based paginated APIs, `PagedModel` combines page metadata with navigation links. `PagedResourcesAssembler` can build the representation and pagination links from a `Page<T>`, helping the server avoid assembling URIs manually in every controller. This lesson explains the semantics of these two relations, how Spring generates links, how to customize them when needed, and how to test first-page, middle-page, and last-page cases.

## 1. Meaning of prev and next

`prev` is the link to the page immediately before the current page; `next` is the link to the page immediately after the current page. These are standard hypermedia relations, so clients can look them up by relation name instead of guessing the URL structure.

For example, an order management API has 53 orders, displaying 20 orders per page. If a client is reading the second page in human-friendly counting, the server can return the following links:

```json
{
  "_links": {
    "self": {
      "href": "/orders?page=1&size=20"
    },
    "prev": {
      "href": "/orders?page=0&size=20"
    },
    "next": {
      "href": "/orders?page=2&size=20"
    }
  }
}
```

Spring Data numbers pages starting from `0` by default. Thus `page=1` is the second page in ordinary counting. The `prev` link takes the client back to `page=0`, and `next` takes the client to `page=2`.

These two relations follow clear visibility rules:

- The first page has no previous page, so there is no need to advertise `prev`.
- The last page has no next page, so there is no need to advertise `next`.
- Pages in the middle of the result set have both `prev` and `next`.
- When there is only one page, usually only `self` and other collection-level relations are present; there is neither `prev` nor `next`.

Clients should check whether a relation exists before rendering navigation buttons. This keeps the UI aligned with the transitions advertised by the server.

## 2. PagedModel stores page metadata and links

`PagedModel<T>` is Spring HATEOAS's representation type for a paginated collection. Alongside item content and hypermedia links, the model holds metadata describing the page.

`PagedModel` metadata contains the main values:

| Property | Meaning |
| --- | --- |
| `size` | Requested or applied page size. |
| `number` | Current page index, starting from `0` by default. |
| `totalElements` | Total number of elements in the result set. |
| `totalPages` | Total number of pages based on page size and total elements. |

Example of creating a model manually:

```java
PagedModel<OrderModel> model = PagedModel.of(
        orderModels,
        new PagedModel.PageMetadata(
                20,  // size
                1,   // number: second page
                53,  // totalElements
                3    // totalPages
        )
);
```

In this example, the current page is `1`, page size is `20`, and there are `53` elements in total. Hence the total number of pages is `3`, indexed `0`, `1`, `2`. `PagedModel` holds metadata and content; the `prev` and `next` links must be added to the model or generated automatically via an assembler.

## 3. Automatically generating prev and next with PagedResourcesAssembler

In Spring MVC applications integrated with Spring Data, the standard approach is to use `PagedResourcesAssembler`. This component takes a `Page<T>` and converts it into a `PagedModel`, while generating navigation links based on the current pagination request.

Suppose we have an assembler converting `Order` into `EntityModel<OrderView>`:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel()
        );
    }
}
```

The controller accepts `Pageable`, fetches a `Page<Order>` from the service, and converts it using `PagedResourcesAssembler`:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler orderAssembler;

    OrderController(OrderService service, OrderModelAssembler orderAssembler) {
        this.service = service;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderView>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = service.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return orderAssembler.toModel(service.getRequired(id));
    }
}
```

`PagedResourcesAssembler` creates a `PagedModel` with page metadata and appropriate navigation links, typically including `first`, `prev`, `self`, `next`, and `last` when the corresponding pages exist. The client simply reads the `prev` or `next` relation from the response to move forward or back.

In the example, `service.findAll(pageable)` returns `Page<Order>`. `orderAssembler` builds the representation for each order. The `Order`, `OrderView`, `OrderService`, and mapping types belong to the illustrative application. The project needs Spring Data Web integration so Spring MVC can resolve `Pageable` and provide the appropriate `PagedResourcesAssembler`.

## 4. Example request and response

A client can request a page using query parameters:

```http
GET /orders?page=1&size=20 HTTP/1.1
Accept: application/hal+json
```

With a dataset of 53 orders, the response might contain metadata and links like this:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "21",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "/orders/21"
          }
        }
      }
    ]
  },
  "_links": {
    "first": {
      "href": "/orders?page=0&size=20"
    },
    "prev": {
      "href": "/orders?page=0&size=20"
    },
    "self": {
      "href": "/orders?page=1&size=20"
    },
    "next": {
      "href": "/orders?page=2&size=20"
    },
    "last": {
      "href": "/orders?page=2&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 53,
    "totalPages": 3,
    "number": 1
  }
}
```

This response is an abbreviated example; the actual number of items in `_embedded.orders` depends on the page data. Notice that navigation links live at the collection level, while each order's `self` link lives inside the item. The `page.number` metadata still uses zero-based indexing.

## 5. Rules for determining when prev and next exist

If building links manually, the conditions should rely on `Page<T>` metadata:

- `page.hasPrevious()` indicates whether a previous page exists.
- `page.hasNext()` indicates whether a next page exists.
- `page.getNumber()` returns the current page index.
- `page.getSize()` returns the maximum number of elements per page.

Example navigation logic:

```java
if (page.hasPrevious()) {
    // Create prev link to page.getNumber() - 1.
}

if (page.hasNext()) {
    // Create next link to page.getNumber() + 1.
}
```

Do not infer the existence of a previous or next page merely by checking the number of elements on the current page. A page can contain fewer elements than the maximum size and still have a next page, or be the final page with a partial element count. `Page<T>` metadata already provides accurate checks based on the query result.

With `PagedResourcesAssembler`, this logic is handled during model creation. When using the manual approach, use `hasPrevious()` and `hasNext()` to avoid creating out-of-range links.

## 6. Building prev and next manually when customization is needed

In some applications, default link generation may not fit specific URL structures or custom query parameter rules. In such cases, you can create `PagedModel` manually and attach links using `Link`.

The example below uses `ServletUriComponentsBuilder` to obtain the current request URI and then updates the `page` value. This approach preserves other query parameters such as `size`, `sort`, `status`, or `customerId` if present in the request:

```java
Page<Order> page = service.findAll(pageable);

PagedModel<EntityModel<OrderView>> model = PagedModel.of(
        page.map(orderAssembler::toModel).getContent(),
        new PagedModel.PageMetadata(
                page.getSize(),
                page.getNumber(),
                page.getTotalElements(),
                page.getTotalPages()
        )
);

UriComponentsBuilder current = ServletUriComponentsBuilder.fromCurrentRequest();
model.add(Link.of(current.cloneBuilder().build().encode().toUriString(), "self"));

if (page.hasPrevious()) {
    String previousUri = current.cloneBuilder()
            .replaceQueryParam("page", page.getNumber() - 1)
            .replaceQueryParam("size", page.getSize())
            .build()
            .encode()
            .toUriString();
    model.add(Link.of(previousUri, "prev"));
}

if (page.hasNext()) {
    String nextUri = current.cloneBuilder()
            .replaceQueryParam("page", page.getNumber() + 1)
            .replaceQueryParam("size", page.getSize())
            .build()
            .encode()
            .toUriString();
    model.add(Link.of(nextUri, "next"));
}
```

This is an example for Spring MVC running on the Servlet API. `cloneBuilder()` ensures each URI is created from the same base request without mutating the builder used for other links. `replaceQueryParam` updates page and size while preserving other filter/sort parameters.

When applying this, note:

- Query parameter names `page` and `size` are Spring Data Web's common defaults. If the application configures `PageableHandlerMethodArgumentResolver` with different names, links must use the configured names.
- If the API uses dedicated parameters for tenant, status, or filters, preserve them in navigation links so clients do not lose query context.
- If the request has multiple `sort` values, do not remove them when updating `page`.
- With WebFlux, obtaining the request URI differs from Servlet MVC; use the appropriate request API instead of `ServletUriComponentsBuilder`.
- If a reverse proxy or context path is involved, verify that generated URIs are reachable by clients.

When `PagedResourcesAssembler` and default configuration satisfy the contract, prefer the assembler to reduce custom code. Only build links manually when you need specific control over URIs, parameters, or navigation structure.

## 7. Preserving filters and sorting when switching pages

A common bug is a `next` link containing only `page` and `size`, dropping the filter or sort criteria the user selected.

Example initial request:

```http
GET /orders?page=1&size=20&status=PENDING&sort=createdAt,desc
```

A proper `next` link must retain `status=PENDING` and `sort=createdAt,desc`, while changing `page` to `2`. If filters are lost, the client may receive a different dataset when turning pages; if sorting is lost, item order may shift between requests.

When using `PagedResourcesAssembler`, verify generated links in the context of real requests and pageable resolver configuration. When building links manually, use a builder based on the current request and replace only the pagination parameters as shown above. Do not build URIs from a fresh base string if doing so drops query parameters.

If the API allows multiple filter types, treat every query parameter affecting results as part of the pagination context. Tests should confirm these parameters exist in both `prev` and `next` links.

## 8. Pagination requires a stable sort order

`prev` and `next` links are only meaningful if pages are defined consistently. If an API uses offset pagination while sorting on a non-unique field, multiple records may share the same sort value. As a result, ordering across requests can shift and an item may appear twice or be skipped across pages.

Specify a deterministic sort order, usually by adding a unique field as a secondary criterion. For instance, sort by `createdAt` descending and `id` ascending to distinguish records created at the same timestamp.

Furthermore, data may be inserted or deleted while a client traverses multiple pages. With offset pagination, those changes can shift record positions. `prev` and `next` still take the client to a page according to the new query, but do not guarantee an immutable data snapshot. For continuously changing data streams or very large collections, evaluate cursor/keyset pagination and an appropriate navigation model.

## 9. Testing prev and next

Tests should cover at least three scenarios: first page, middle page, and last page. Suppose each page has 20 elements and there are 53 elements in total:

| Current page (0-based) | Page in ordinary counting | prev | next |
| --- | --- | --- | --- |
| `0` | Page 1 | No | Yes, to `1` |
| `1` | Page 2 | Yes, to `0` | Yes, to `2` |
| `2` | Page 3 | Yes, to `1` | No |

With MockMvc, you can verify relations and URIs from the HAL response:

```java
mockMvc.perform(get("/orders")
        .param("page", "1")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.prev.href", containsString("page=0")))
    .andExpect(jsonPath("$._links.next.href", containsString("page=2")));
```

The first page must not have `prev`:

```java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.prev").doesNotExist())
    .andExpect(jsonPath("$._links.next.href").exists());
```

The last page must not have `next`:

```java
mockMvc.perform(get("/orders")
        .param("page", "2")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.prev.href").exists())
    .andExpect(jsonPath("$._links.next").doesNotExist());
```

The `containsString` matchers here illustrate checking the page index inside `href`. In a real test suite, parse the URI and assert each query parameter to avoid depending on parameter order or encoding specifics.

## 10. Edge cases to test

Beyond the three basic page positions, test the following cases:

- **Single page only:** neither `prev` nor `next` is present.
- **Empty collection:** response still follows contract; do not generate a `next` link to a non-existent page.
- **Partial last page:** still no `next`, even though the item count is less than `size`.
- **Non-default `size` parameter:** navigation links preserve the current page size or follow API policy.
- **With filters and sorting:** links preserve query context.
- **Requested page exceeds total pages:** define whether the API returns an empty page, an error, or clamps the page; links must reflect that policy.
- **Invalid or negative `page` parameter:** determine how the resolver handles it and test the outcome.
- **Data changes between two requests:** define how the API responds when total page count shifts while the client is navigating.

Do not infer a `next` link merely because the current page has `size` items. `Page.hasNext()` relies on query metadata and is the right signal when using Spring Data `Page`.

## 11. How clients use prev and next

Clients do not need to increment or decrement page numbers to construct URIs. They read relations from the response:

1. Find the `self` link to identify the current page.
2. If `prev` is present, use its `href` to go back.
3. If `next` is present, use its `href` to move forward.
4. If the corresponding relation is absent, hide or disable the navigation control.

Clients do not need to assume the endpoint uses query parameters named `page`, `size`, or any specific URL structure. The server can change routing as long as the relations and representation contract stay stable.

For generic clients, use a hypermedia-reading library or a media-type-aware parser rather than depending directly on hardcoded JSON paths. This helps clients find the `next` relation in HAL responses according to convention.

## 12. Hands-on exercise and completion criteria

Complete a paginated order list endpoint:

1. Accept `Pageable` from the request and call the service to obtain `Page<Order>`.
2. Use `PagedResourcesAssembler` to convert the page into `PagedModel`.
3. Verify the middle page response has both `prev` and `next`.
4. Verify the first page has no `prev` and the last page has no `next`.
5. Send requests with filters and sorting, then verify those parameters are preserved in navigation links.
6. Test an empty collection, a single-page result, and an out-of-range page request.
7. Build a sample client that reads `href` from the `next` relation and invokes that URI.
8. Change the mapping or query parameter structure in a test environment and confirm the client still navigates when relations remain stable.

You have mastered `prev` and `next` when you can explain their visibility rules, understand how `PagedResourcesAssembler` builds links from `Page<T>`, customize URIs when needed, preserve filters/sorting across pages, and properly test first-page/last-page boundaries. These principles allow clients to traverse collections via hypermedia without depending on how the server numbers pages or builds internal URLs.
