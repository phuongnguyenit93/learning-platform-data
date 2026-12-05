# Pagination Models

An order management API may contain millions of records. If every request returned the entire list, the response would be huge, consume excessive memory, increase transfer time, and put heavy pressure on the database. Pagination splits results into smaller chunks so clients can read them incrementally while providing information to help clients continue from the right position.

In Spring, pagination typically spans multiple layers: the controller receives a `Pageable`, the service passes the query request down to the repository, the repository returns a `Page`, `Slice`, or a window of results, and the web layer transforms the data into a representation. With Spring HATEOAS, `PagedModel` combines page content, metadata, and navigation links so clients can discover the next page without manually assembling URLs.

## What Problem Does Pagination Solve?

Pagination limits the amount of data returned in a single response. Instead of fetching all 50,000 orders, an API can return 20 orders at a time. The client views the current page and then follows the `next` link to retrieve the next portion.

A pagination model needs to define:

- **Result set:** which filter conditions determine the records belonging to the collection.
- **Ordering:** by what criteria records are sorted.
- **Chunk size:** the maximum number of elements each response returns.
- **Continuation position:** which page the client is on or which cursor it holds.
- **Metadata:** whether the total number of elements, total pages, or only whether more data exists is needed.
- **Navigation:** where the client continues, goes back, or starts from.

Pagination is not merely slicing an in-memory list. Query execution, sort order, stability across requests, and the hypermedia contract all affect the correctness of the results.

## Common Pagination Models

Three common groups are offset/page-based, cursor/keyset, and scrolling/window. They address different needs:

| Model | Position Sent | Advantages | Key Limitations |
| --- | --- | --- | --- |
| Offset/page-based | Page number and size, or offset and limit | Easy to understand, easy to jump to a specific page, can provide total pages. | Deep pages can be costly; changing data can cause items to shift between pages. |
| Cursor/keyset | Cursor or key values of the last position | Suitable for traversing large datasets, avoids skipping many rows at deep offsets. | Difficult to jump to arbitrary pages; requires stable ordering and properly managed cursors. |
| Window/scroll | Scroll position and element limit | Supports sequential reading by window, can use offset or keyset. | Depends on the scrolling capabilities of the Spring Data store/repository. |

No single model fits every endpoint. An admin list that needs to jump to page 12 may suit page-based pagination; large event streams or chronological history traversal typically suit cursor/keyset.

## Offset Pagination

Offset pagination selects a slice of results using a starting position and an element count. In SQL, the implementation is typically equivalent to `LIMIT` and `OFFSET`:

```sql
SELECT id, status, created_at
FROM orders
WHERE status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
```

The query above skips the first 40 records and returns at most the next 20 records. If the page index starts at `0`, page `2` with size `20` has offset `40`.

For a page-based API, the basic formula is:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

For example:

| `page` | `size` | `offset` | 1-based position range |
| ---: | ---: | ---: | --- |
| 0 | 20 | 0 | 1–20 |
| 1 | 20 | 20 | 21–40 |
| 2 | 20 | 40 | 41–60 |
| 3 | 20 | 60 | 61–80 |

Spring Data typically uses a `0`-based page index. Some APIs can be configured to accept a `1`-based page index; in that case, consistency must be maintained across requests, metadata, and generated links.

### Advantages and Limitations of Offset

Offset is easy to use because clients can request a specific page. It is also convenient when the UI displays page numbers and total page counts.

However, large offsets can force the database to read or materialize many rows before returning the needed slice. When data is inserted or deleted between two requests, record positions can shift. Clients may see duplicate or missing items if paging with an unstable sort order.

Therefore, offset pagination is suitable for moderate-sized collections, page-jumping requirements, and queries with appropriate indexes. You should cap `pageSize` to prevent requests from returning overly large payloads.

## Sort Order Must Be Stable

Pagination is only meaningful when record ordering is deterministic. If you only sort by `createdAt` and multiple orders share the same timestamp, the database may return them in different orders across queries.

Add a unique discriminating key as a tie-breaker:

```java
PageRequest request = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
```

The ordering `createdAt DESC, id DESC` produces a more deterministic order when multiple records share the same creation time. With cursor/keyset, sort fields also serve as the basis for the server to determine the continuation position.

Only allow sorting by properties exposed by the API. Never pass arbitrary column names verbatim from the client down to SQL. Whitelist allowed sort properties and validate sort directions.

## Spring Data: Pageable, Page, and PageRequest

Spring Data provides abstractions for passing pagination requests from the web layer to the repository.

| Type | Role |
| --- | --- |
| `Pageable` | Describes page index, page size, and sort order. |
| `PageRequest` | Common implementation for creating a `Pageable` programmatically. |
| `Page<T>` | Page content along with metadata about total elements and total pages. |
| `Pageable` argument resolver | Converts HTTP request query parameters into a `Pageable`. |

Creating a `PageRequest` in a service or test:

```java
Pageable pageable = PageRequest.of(
    1,
    20,
    Sort.by(Sort.Direction.DESC, "createdAt")
        .and(Sort.by(Sort.Direction.DESC, "id"))
);

Page<Order> page = orderRepository.findAll(pageable);
```

`PageRequest.of(1, 20, ...)` requests the second page when indexing starts at `0`. `Page<T>` provides `getContent()`, `getNumber()`, `getSize()`, `getTotalElements()`, and `getTotalPages()` along with navigation helpers like `hasNext()` or `hasPrevious()`.

### Receiving Pageable from an HTTP Request

Spring Data Web can convert query parameters into a `Pageable` for a controller:

```http
GET /api/orders?page=1&size=20&sort=createdAt,desc&sort=id,desc
```

Controller example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.domain.Sort;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/api/orders")
    Page<Order> all(
            @PageableDefault(size = 20, sort = {"createdAt", "id"},
                direction = Sort.Direction.DESC) Pageable pageable) {
        return orders.findAll(pageable);
    }
}
```

`@PageableDefault` sets the default size and sort when the client omits the corresponding values. In real-world applications, controllers typically return representation DTOs/HATEOAS models rather than domain entities as in this minimal example.

The default parameter names are usually `page`, `size`, and `sort`. The resolver can be configured to change parameter names, page indexing, or size limits. When configuration changes, pagination links must use the same resolver so clients following links still form valid requests.

## How Do Page and Slice Differ?

`Page<T>` contains information about the total number of elements and total pages. To compute `totalElements`, the repository typically requires an additional count query alongside the query fetching the page content.

`Slice<T>` only needs to know the current page and whether more elements exist. It does not require the total element count or total page count. As a result, `Slice` can reduce cost when the client only needs a "Load more" or "Next" button.

| Criterion | `Page<T>` | `Slice<T>` |
| --- | --- | --- |
| Current content | Yes | Yes |
| `hasNext()` / `hasPrevious()` | Yes | Yes |
| Total elements | Yes | Not required |
| Total pages | Yes | Not required |
| Count query | Typically needed to compute totals | Typically does not need a full count |
| Best suited for | UIs needing total counts and page jumping | Sequential "next" traversal without totals |

Choose `Page` when the product genuinely needs to display total result counts or page numbers. Choose `Slice` when you only need to know if there is a next portion to avoid unnecessary count query overhead.

## Scrolling and Window in Spring Data

For large result sets, Spring Data offers a scrolling model to read data window by window. A scroll query combines three components:

1. A stable sort order.
2. A scroll position type: offset-based or keyset-based.
3. A limit on the number of elements per window.

The result is a `Window<T>`. From the current window, the application obtains a `ScrollPosition` to request the next window. This approach suits sequential processing, exports, or cursor APIs when the repository/store supports it.

Illustrative example of a repository method using a keyset position:

```java
import org.springframework.data.domain.KeysetScrollPosition;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

interface OrderRepository extends Repository<Order, UUID> {

    Window<Order> findFirst50ByStatusOrderByCreatedAtDescIdDesc(
        OrderStatus status,
        KeysetScrollPosition position
    );
}
```

Calling the query from the beginning:

```java
Window<Order> window = orderRepository
    .findFirst50ByStatusOrderByCreatedAtDescIdDesc(
        OrderStatus.PENDING,
        ScrollPosition.keyset()
    );
```

This example depends on the scrolling capabilities of the Spring Data module/store and version in use. For subsequent reads, the application retrieves the position from the last element of the window and passes it to the next query. The API can encode that position as an opaque cursor for the client.

### Offset Scrolling and Keyset Scrolling

Offset scrolling tracks position using the number of skipped elements. It is simple but retains the drawbacks of deep offsets.

Keyset scrolling stores the sort key values of the last element. The next query uses these values to locate elements that follow according to the defined order. The database can leverage an appropriate index to avoid skipping a large number of rows.

Keyset requires a stable sort. Properties used as keyset keys generally need to be non-null, must be included in the returned projection, and should have a suitable index. This mechanism has limitations when jumping to an arbitrary page because a cursor represents a continuation position rather than an absolute page number.

## Cursor Pagination at the API Layer

Cursor pagination exposes the continuation position as an opaque token. Clients do not need to know which ID, timestamp, or sort keys the token contains.

Conceptual request/response example:

```http
GET /api/orders?limit=50&after=eyJjcmVhdGVkQXQiOiIyMDI2LTExLTI2In0
```

```json
{
  "items": [
    { "id": "ord-1042", "status": "PENDING" },
    { "id": "ord-1043", "status": "PENDING" }
  ],
  "nextCursor": "eyJjcmVhdGVkQXQiOiIyMDI2LTExLTI3In0"
}
```

In a hypermedia API, instead of requiring the client to read `nextCursor` and build the URL itself, the server can expose a `next` link containing the cursor:

```json
{
  "_links": {
    "self": { "href": "/api/orders?limit=50&after=current-token" },
    "next": { "href": "/api/orders?limit=50&after=next-token" }
  }
}
```

Cursors should be encoded or signed so clients cannot arbitrarily tamper with the position, filters, or tenant context. The server must validate whether the cursor is valid, unexpired, and matches the current query. A cursor is not an authorization mechanism; every subsequent request must still authenticate and enforce authorization.

## Which Model Should You Choose for an Endpoint?

| Requirement | Recommendation |
| --- | --- |
| Admin table with page numbers and total results | `Page<T>` + `PagedModel` |
| List needing only a "Load more" button | `Slice<T>` or cursor |
| Very large dataset, sequential traversal by time/ID | Keyset scrolling or cursor pagination |
| Client needs to jump to an arbitrary page | Offset/page-based |
| Database/store supports scroll queries and app processes in batches | `Window<T>` |
| API needs hypermedia navigation | Wrap results in `PagedModel`/`SlicedModel` or a custom model with corresponding links |

Do not choose cursors just because they seem newer. If clients need to jump to page 40 or display total page counts, cursors can complicate the experience. Conversely, do not use deep offsets for large data streams just because `Pageable` is easy to integrate.

## Pagination Models in Spring HATEOAS

Spring HATEOAS provides `PagedModel<T>` to represent a page along with metadata and links. Spring Data provides `PagedResourcesAssembler<T>` to convert a `Page<T>` into a `PagedModel`.

Note that there are two classes named `PagedModel` in the Spring ecosystem: `org.springframework.hateoas.PagedModel` is a representation model that can carry hypermedia links; `org.springframework.data.web.PagedModel` is a simple wrapper for page metadata and does not provide the same navigation link model. When building hypermedia REST APIs, make sure to choose the Spring HATEOAS type.

A paged hypermedia response typically includes:

- Items already converted into representation models.
- Page metadata such as `size`, `totalElements`, `totalPages`, and `number`.
- Navigation links such as `self`, `first`, `prev`, `next`, and `last` depending on page state and configuration.

A controller can accept `PagedResourcesAssembler` and pass an item assembler:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderResourceController {

    private final OrderService orders;
    private final OrderModelAssembler assembler;

    OrderResourceController(OrderService orders, OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping("/api/orders")
    PagedModel<EntityModel<OrderView>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orders.findAll(pageable);
        return pagedAssembler.toModel(page, assembler);
    }
}
```

`OrderModelAssembler` needs to implement `RepresentationModelAssembler<Order, EntityModel<OrderView>>`. `PagedResourcesAssembler.toModel(page, assembler)` converts each item through the assembler and generates page metadata along with navigation links. Links are built according to the pageable resolver configuration and the current request.

If pagination links need to be built from a custom URI, `PagedResourcesAssembler` has an overload accepting a self link. Use this overload when the endpoint needs a different base URI than the default mapping, while keeping filters and query parameters accurate for the returned results.

### PagedModel and SlicedModel

`PagedModel<T>` pairs with `Page<T>` when total count metadata is available. For `Slice<T>`, Spring HATEOAS/Spring Data provides `SlicedModel<T>` and `SlicedResourcesAssembler` in supported versions. The slice model focuses on whether there is a next page without exposing total elements and total pages like `PagedModel`.

Exact API names and support depend on the Spring Data/Spring HATEOAS version. Check your actual dependencies before using `SlicedResourcesAssembler`; if unavailable, you can build a custom `CollectionModel` and add a `next` link based on `Slice.hasNext()`.

## Pagination and Filters

A page is a slice of a result set defined by filters and sorting. For example:

```http
GET /api/orders?status=PENDING&customerId=cus-73&page=1&size=20&sort=createdAt,desc
```

When the client follows the `next` link, the server must preserve `status`, `customerId`, and `sort`. If a filter is dropped, the next page will belong to a different result set.

`PagedResourcesAssembler` uses the request and pageable resolver to generate page links matching the configuration. Always test that additional filters are preserved. With custom query parameters, aliases, or controller methods having multiple parameters, ensure the base link and resolver capture the full context accurately.

Filters and cursors must be bound together. If a cursor was created for `status=PENDING`, the client should not be allowed to reuse that cursor with `status=SHIPPED` if the two result sets differ. You can embed a fingerprint of the query/filters into a signed cursor.

## Empty Collections and Out-of-Range Pages

A query can return an empty collection. With `Page<T>`, metadata can still describe size, `0` total elements, and `0` total pages. The representation should still retain the `self` link so the client knows the resource/query was executed.

If a client requests an out-of-range page index, the API must define consistent behavior: either return an empty page with metadata or return an error per contract. Do not let behavior vary across repositories or controllers.

When serializing an empty collection, the framework may not be able to infer the element type from the content. For HAL embedded collections or processors that depend on generic types, provide a fallback type using the appropriate Spring HATEOAS API.

## Performance and Resource Limits

Pagination reduces response size, but it does not automatically make queries fast. Consider:

- **Indexes:** indexes should support common filter and sort conditions.
- **Page size:** set a default and a maximum; never let clients request an unbounded size.
- **Count query:** `Page` can trigger a count query; use `Slice` if totals are not needed.
- **Stable sort:** add a unique tie-breaker to reduce item shifting.
- **Projection:** fetch only the fields needed for the response, avoiding loading large entity graphs.
- **N+1:** the assembler should not access lazy associations that trigger one query per item.
- **Authorization:** apply access controls directly within the query/result set; do not paginate first and filter out unauthorized items afterward.
- **Timeouts and rate limits:** cap the cost of expensive queries or deep pages.

In particular, never load the entire list into memory and call `subList()` to paginate. The repository must perform pagination at the data layer.

## Pagination and Data Changing Between Requests

Offset pagination does not create a consistent snapshot across multiple HTTP requests. For example, a client fetches page 0, and then a new record is inserted at the top of the list before the client fetches page 1. Some items may shift across page boundaries.

Ways to mitigate the impact:

- Use a stable sort with a unique discriminating key.
- For large data streams, use cursor/keyset based on sort keys.
- If the business domain requires a consistent snapshot, define a snapshot/version or a query time window.
- Avoid assuming `totalElements` remains unchanged throughout a collection traversal session.

Cursor/keyset does not automatically guarantee a snapshot either if sort keys are mutable. Choose continuation keys that rarely change, such as creation timestamp and an immutable ID.

## Testing Pagination Models

You should test from the request through the repository/result model to the hypermedia response.

### Checking Pageable and Page

```java
mockMvc.perform(get("/api/orders?page=1&size=20")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$.page.totalElements").exists())
    .andExpect(jsonPath("$._links.self.href").exists());
```

This example assumes the response uses HAL and is serialized from `PagedModel`. The exact JSON structure depends on the media type and configuration; what matters is verifying the contract clients rely on.

### Checking Page Size Limits

```java
mockMvc.perform(get("/api/orders?page=0&size=100000"))
    .andExpect(status().isOk());
```

The test above only illustrates a large-size request; an actual test should verify that the resolver clamped the size to the configured maximum or returned an error according to API policy. Never leave large requests unrestricted by default.

### Checking Filters and Sorting

```java
mockMvc.perform(get(
        "/api/orders?status=PENDING&page=0&size=20&sort=createdAt,desc")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString("status=PENDING")))
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString("sort=createdAt")));
```

In addition, write tests for the first page, middle pages, last page, empty collections, out-of-range pages, invalid sort parameters, access permissions, and expired/invalid-signature cursors if the API supports cursors.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Missing sort or unstable sort | Items may repeat or be skipped between pages. | Use deterministic sorting and add a unique tie-breaker. |
| Allowing arbitrary page sizes | Large responses and resource-intensive queries. | Set default and maximum page sizes. |
| Using `Page` when totals are unnecessary | Count query adds unnecessary overhead. | Consider `Slice` or cursor pagination. |
| Using offset for very deep pages | Database must skip a large number of rows. | Consider keyset/scrolling. |
| Paginating in memory | Loads all data before slicing the list. | Push pagination down to the repository/database. |
| Losing filters when generating the next link | Next page no longer belongs to the initial result set. | Preserve query context in page links. |
| Using cursors unbound to the query | Cursors can be reused with the wrong filter or tenant. | Sign cursors and bind them to the filter/sort context. |
| Paginating before applying authorization | May leak counts or produce underfilled pages after filtering. | Apply authorization in the query/result set before pagination. |
| Using `CollectionModel` for results needing page metadata | Clients cannot tell totals or page state. | Use `PagedModel` or the corresponding slice model. |

## Key Takeaways

- Pagination breaks collections into smaller chunks and requires defining the result set, sort order, page size, continuation position, and metadata.
- Offset/page-based pagination makes jumping to pages easy, but deep pages and changing data can cause performance costs or item shifting.
- Sorting must be stable; add a unique tie-breaker such as an ID.
- `Page<T>` includes total elements/pages; `Slice<T>` only needs to know whether a next portion exists.
- `Window<T>` and `ScrollPosition` support offset/keyset scrolling when supported by the corresponding Spring Data store.
- Cursor/keyset works well for traversing large datasets but is inconvenient for jumping to arbitrary pages.
- Spring HATEOAS uses `PagedModel`; `PagedResourcesAssembler` converts a `Page<T>` and item assembler into a paged representation.
- Preserve filters/sorting in links; cap page sizes, optimize indexes, and avoid count queries when unneeded.
- Test first/middle/last pages, empty collections, query context, resource limits, and access permissions.

## References

- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html)
- [Spring Data Commons – Scrolling](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html)
- [Spring Data API – Pageable](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html)
- [Spring Data API – Page](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html)
- [Spring Data API – PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring HATEOAS API – PagedModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
