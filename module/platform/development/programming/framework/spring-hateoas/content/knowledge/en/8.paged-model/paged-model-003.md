# Pagination Metadata with PagedModel in Spring HATEOAS

When an API returns a large collection, clients need to know which page they are viewing, how many elements are on each page, how many elements exist in total, and how many pages remain. Spring HATEOAS represents that information using `PagedModel` and the `PagedModel.PageMetadata` object.

Metadata describes the position and size of the current page. Hypermedia links such as `first`, `prev`, `self`, `next`, and `last` allow the client to move between pages. These two parts complement each other: metadata reports the pagination state, while links provide the path to proceed.

## 1. PagedModel and PageMetadata

`PagedModel<T>` is a representation model for a paginated collection. It extends the capabilities of a collection model by adding page metadata.

Metadata is represented by the nested class `PagedModel.PageMetadata`, comprising four values:

| Property | Meaning | Example |
|---|---|---:|
| `size` | Maximum number of elements requested in a page | 20 |
| `number` | Current page index, starting from 0 | 0 |
| `totalElements` | Total number of elements matching the query | 47 |
| `totalPages` | Total number of pages for the page size | 3 |

Suppose a query has 47 orders and a page size of 20:

- Page 0 contains up to the first 20 orders.
- Page 1 contains up to the next 20 orders.
- Page 2 contains the remaining 7 orders.
- Total pages is 3.

The general formula when page size is greater than 0:

```
totalPages = ceil(totalElements / size)
```

`number` is zero-based following Spring Data conventions. Thus, the first page has `number = 0`, and the second page has `number = 1`. A user interface may display page numbers starting from 1, but that display number must not be confused with the API value.

## 2. How does metadata differ from navigation links?

Metadata and links have distinct roles.

| Component | Answers the question |
|---|---|
| `page.size` | What is the size of a page? |
| `page.number` | Which page are we currently on? |
| `page.totalElements` | How many elements are in the entire result? |
| `page.totalPages` | How many pages are there? |
| `_links.first` | Which URI goes to the first page? |
| `_links.prev` | Which URI goes to the previous page? |
| `_links.self` | What is the URI of the current page? |
| `_links.next` | Which URI goes to the next page? |
| `_links.last` | Which URI goes to the last page? |

Clients can use metadata to display "Page 2 of 3" or "47 results". When moving pages, they follow the URI of the corresponding link.

Clients should not be required to compute URIs themselves from `number`, `size`, or query string structure. Doing so forces clients to know the server's pagination conventions and makes them brittle when parameter names or endpoint structures change.

## 3. HAL structure of a page

When `PagedModel` is serialized into HAL JSON, element data lives in `_embedded`, links live in `_links`, and metadata lives in the `page` property.

Example of the first page of a 47-order collection, 20 elements per page:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 101,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.com/orders/101"
          }
        }
      }
    ]
  },
  "_links": {
    "first": {
      "href": "https://api.example.com/orders?page=0&size=20"
    },
    "self": {
      "href": "https://api.example.com/orders?page=0&size=20"
    },
    "next": {
      "href": "https://api.example.com/orders?page=1&size=20"
    },
    "last": {
      "href": "https://api.example.com/orders?page=2&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 47,
    "totalPages": 3,
    "number": 0
  }
}
```

The example shows only one element in `_embedded.orders` for readability; an actual response can contain up to 20 elements.

On the first page, the `prev` link is typically omitted because there is no previous page. On the last page, the `next` link is typically omitted. Clients should check for the presence of the relation rather than inferring URLs.

Embedded relation names like `orders` must stay consistent with the API contract. For custom models, you can declare `@Relation(collectionRelation = "orders")` on the representation type or configure an appropriate relation so HAL places the right name in `_embedded`.

## 4. Creating PageMetadata manually

When you already have a content list, metadata, and links, you can create `PagedModel` directly:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;

import java.util.List;

List<OrderRepresentation> content = loadCurrentPage();

PagedModel.PageMetadata metadata =
    new PagedModel.PageMetadata(
        20,  // size
        0,   // number
        47,  // totalElements
        3    // totalPages
    );

PagedModel<OrderRepresentation> model = PagedModel.of(
    content,
    metadata,
    Link.of("/orders?page=0&size=20", IanaLinkRelations.SELF),
    Link.of("/orders?page=1&size=20", IanaLinkRelations.NEXT),
    Link.of("/orders?page=2&size=20", IanaLinkRelations.LAST)
);
```

`PageMetadata` takes values in the order `size`, `number`, `totalElements`, `totalPages`. `PagedModel.of(...)` combines content, metadata, and links to construct the representation.

Manual construction is useful when data comes from a source that does not use Spring Data `Page`, or when the application has custom pagination logic. However, the application must ensure metadata and links remain consistent with the actual query. Do not hardcode page counts, total elements, or URLs like the illustrative example in a production API.

## 5. Using Spring Data Page and PagedResourcesAssembler

In Spring Data applications, repositories typically return `Page<T>`. `Page` holds the current page content, pagination info, and total element count. Spring HATEOAS integrates with Spring Data via `PagedResourcesAssembler<T>`, converting `Page<T>` into `PagedModel<D>` and generating navigation links.

Suppose we have a DTO:

```java
import java.math.BigDecimal;

public record OrderDto(
    Long id,
    String status,
    BigDecimal total
) {}
```

Assembler converting `Order` into `EntityModel<OrderDto>`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    private final OrderDtoMapper mapper;

    public OrderAssembler(OrderDtoMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = mapper.toDto(order);

        return EntityModel.of(
            dto,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );
    }
}
```

The controller can accept `Pageable` and use `PagedResourcesAssembler`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderAssembler orderAssembler;

    public OrderController(
            OrderService orderService,
            OrderAssembler orderAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    public PagedModel<EntityModel<OrderDto>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orderService.findAll(pageable);

        return pagedAssembler.toModel(page, orderAssembler);
    }
}
```

In this example, `OrderService.findAll(pageable)` returns `Page<Order>`. `PagedResourcesAssembler` uses metadata from Page, converts each element via `OrderAssembler`, and builds a `PagedModel` with pagination links.

Spring Boot usually auto-configures Spring Data web support and Spring HATEOAS when the corresponding dependencies are present. With manually configured applications, ensure Spring Data web support and related resolvers are registered.

## 6. Pageable and pagination parameters from requests

Spring Data Web can map query parameters into a `Pageable` object. Example:

```http
GET /orders?page=0&size=20&sort=createdAt,desc
Accept: application/hal+json
```

Commonly used parameters:

| Parameter | Meaning |
|---|---|
| `page` | Page index, starting from 0 |
| `size` | Maximum elements per page |
| `sort` | Sort property and sort direction |

You can set default values for an endpoint:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;

@GetMapping
public PagedModel<EntityModel<OrderDto>> all(
        @PageableDefault(
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

`@PageableDefault` defines default size and ordering when the client omits parameters. You can configure a maximum page size limit using `PageableHandlerMethodArgumentResolver` or the corresponding Spring Data Web configuration. This is necessary to prevent clients from requesting an excessively large page.

Sort property names must be controlled. Do not allow clients to arbitrarily sort by internal properties or unsupported fields. The service/repository should validate the list of allowed sort properties before executing a query.

## 7. Preserving filters and sorting when generating page links

A page of results is often produced from multiple parameters: keywords, order status, date range, sort, and page size. The `next` or `prev` link must preserve the query context so the client keeps browsing the same result set.

Example:

```http
GET /orders?status=PAID&from=2026-01-01&page=0&size=20&sort=createdAt,desc
```

The next page link needs to preserve filters and sort while updating the `page` value. When using `PagedResourcesAssembler` in a standard Spring MVC request, links are built based on the current request and pageable resolver. With custom filters, proxies, custom argument resolvers, or URL rewriting, test generated links to confirm query parameters are preserved properly.

If constructing links manually, use a URI builder and preserve meaningful query parameters. Do not concatenate query strings arbitrarily, as this can drop filters, break encoding, or produce invalid URLs.

## 8. Empty pages and edge cases

Paginated results may be empty because no records match or because the client requested an out-of-range page. The API must represent this situation clearly.

An empty page can still carry metadata:

- `size`: requested or applied page size.
- `number`: processed page index.
- `totalElements`: total matching results.
- `totalPages`: total pages for the results and size.

If a query yields no results, `totalElements` is typically 0 and `totalPages` is 0 for a positive page size. `_embedded` may contain an empty list. Do not fabricate a dummy element just to avoid an empty collection.

A policy for out-of-range pages must be defined. The application may return an empty page with metadata reflecting the query, or reject the request with an appropriate error per contract. Either way, never generate a `next` or `last` link leading to an endless navigation loop.

When data changes between two calls, total elements and page count can shift. Metadata is a snapshot at query time, not a guarantee that the result set remains immutable throughout the user's pagination session.

## 9. Page, Slice, and the cost of counting total elements

Spring Data provides both `Page<T>` and `Slice<T>`, but they do not carry the same information.

| Type | Available information | When to use |
|---|---|---|
| `Page<T>` | Content, page info, total elements, and total pages | When UI needs total results or page count |
| `Slice<T>` | Content and whether a next page exists | When only a load-more button is needed |

To compute `totalElements` and `totalPages`, a `Page<T>` query typically needs to run an extra count query. On large datasets or complex queries, the counting cost can be significant.

If the product only needs "Load more" or infinite scrolling, `Slice<T>` may fit better since it only needs to know whether further elements exist. Do not fake `totalPages` or `totalElements` when the data source does not provide reliable values. You can design a dedicated slice representation with a `next` link rather than using `PagedModel` as if total pages were known.

## 10. Testing pagination metadata and links

API tests should verify both metadata and links. For example, with MockMvc, assuming a query has 45 orders and page size is 20:

```java
mockMvc.perform(
        get("/orders?page=0&size=20")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.totalElements").value(45))
    .andExpect(jsonPath("$.page.totalPages").value(3))
    .andExpect(jsonPath("$._links.first.href").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists())
    .andExpect(jsonPath("$._links.prev").doesNotExist());
```

For middle or last pages, test the corresponding relations. For instance, the last page should not have `next`; a non-first page can have `prev`.

Additionally, cover these cases:

- Empty results: empty embedded content and zero total metadata.
- Last page having fewer elements than page size.
- Sort and filters preserved in navigation link URIs.
- Over-limit page size handled according to configuration.
- Out-of-range pages following the published policy.
- Clients unable to access out-of-scope data merely by altering query parameters or IDs.

Tests should compare observed URIs and metadata values in the response, rather than testing only an internal link-building method.

## 11. Common mistakes when designing PagedModel

| Mistake | Consequence | Remedy |
|---|---|---|
| Assuming `number` starts at 1 | Wrong page navigation | Use Spring Data's 0-based index |
| Computing URIs in the client | Client depends on URL conventions | Follow `next`, `prev`, `first`, `last` links |
| Using fake total element counts | UI displays incorrect page numbers | Use Page or a model without total counts |
| Ignoring filters when building links | Next page contains a different result set | Preserve query parameters of the query |
| Allowing unlimited page size | Heavy queries and huge responses | Set default page size and maximum limit |
| Not testing empty pages | Metadata or links may be wrong | Test the zero-results case |
| Using Page when totals are not needed | Unnecessary count query executed | Consider Slice or cursor pagination |

## 12. Workflow for designing pagination metadata

When building a paginated endpoint with Spring HATEOAS, follow this sequence:

1. Determine whether the client needs total result counts or only needs to know if a next page exists.
2. Choose `Page<T>` if total metadata is needed; choose `Slice<T>` if totals are not needed.
3. Define default page size and maximum limit.
4. Validate supported sort properties and filters.
5. Convert domain objects into DTO/representation models with an assembler.
6. Use `PagedResourcesAssembler` to build `PagedModel` when the data source is a Spring Data Page.
7. Verify metadata and links reflect the exact same query.
8. Test the first page, middle pages, last page, empty results, and filters/sorting.

`PagedModel.PageMetadata` clearly communicates the scale and position of the current page. Combined with navigation relations, clients can understand pagination state and continue traversing the collection via server-provided URIs. Spring Data `Page` together with `PagedResourcesAssembler` significantly reduces manual metadata and link creation, while choosing between Page and Slice balances total result information against query cost.
