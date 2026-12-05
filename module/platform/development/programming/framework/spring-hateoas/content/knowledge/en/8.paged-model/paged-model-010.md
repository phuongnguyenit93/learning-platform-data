# When to Use PagedModel?

`PagedModel<T>` is the representation type in Spring HATEOAS for a paginated collection. It inherits the element- and link-holding capabilities of `CollectionModel<T>`, while adding metadata describing the current page such as page number, page size, total elements, and total pages.

Use `PagedModel` when an API needs to expose page-based pagination results and clients need to know their current position within the overall result set. For example, an order management page displays 20 orders at a time and needs to know how many orders exist in total and how many pages exist to render navigation controls.

Not every collection needs `PagedModel`. Small lists can use `CollectionModel`; large data streams that only need to know whether more elements follow may fit `Slice` or cursor pagination with custom navigation links better. Decide based on client needs, query cost, and how data is accessed.

After this lesson, you will be able to:

- Recognize when an API needs the pagination metadata of `PagedModel`.
- Distinguish `PagedModel`, `CollectionModel`, `Page`, and `Slice`.
- Understand page metadata and `first`, `prev`, `self`, `next`, and `last` links.
- Integrate Spring Data `Page<T>` with `PagedResourcesAssembler`.
- Return `PagedModel` from a controller and serialize it to HAL.
- Test metadata, pagination links, and first-page, last-page, and empty-collection cases.

## The pagination problem in REST APIs

An endpoint returning all orders can become slow as data grows. If a client downloads tens of thousands of elements in a single response, the server has to query and serialize a large amount of data, the network transfers many bytes, and the client has to hold and process a large dataset.

Pagination divides results into small chunks. With offset pagination, clients typically specify page number and page size:

```text
GET /orders?page=0&size=20
GET /orders?page=1&size=20
GET /orders?page=2&size=20
```

The API returns a slice of the result set in each response. Clients need additional information to navigate: which page the current one is, how many elements it has, how many pages exist in total, and whether a previous or next page exists.

A plain JSON array containing only items does not convey page-level metadata and links. `PagedModel` provides a structured representation for that need.

## What is PagedModel?

`PagedModel<T>` is a hypermedia type for a page of results. It has two groups of information:

- **Content:** the elements belonging to the current page, each of type `T`.
- **Page metadata:** information about page number, page size, total elements, and total pages.
- **Links:** links to the current page and relevant navigation pages.

Its structure can be visualized as follows:

```text
PagedModel<EntityModel<OrderResponse>>
├── content
│   ├── order 42
│   └── order 43
├── page
│   ├── size: 20
│   ├── number: 0
│   ├── totalElements: 57
│   └── totalPages: 3
└── links
    ├── self  -> /orders?page=0&size=20
    ├── next  -> /orders?page=1&size=20
    └── last  -> /orders?page=2&size=20
```

`T` is the element type of the page. If individual links are needed for each order, use `PagedModel<EntityModel<OrderResponse>>`. If items are just DTOs without individual links, `PagedModel<OrderResponse>` can be used.

`PagedModel<T>` extends `CollectionModel<T>`, so it still carries collection-level links. The key addition is page metadata.

## When should PagedModel be used?

Use `PagedModel` when the following conditions match the API:

1. Results are a collection divisible into pages by page number and page size.
2. Clients need to know the current page number, total elements, or total pages.
3. Clients need explicit navigation to the previous, next, first, or last page.
4. The server can provide total element metadata at an acceptable query cost.
5. The API contract aims to express pagination metadata and links in a stable hypermedia structure.

Suitable examples:

- An admin dashboard needing to show "Page 2 of 15" and the total order count.
- A search page needing to show total result counts and jump to a specific page.
- A reporting API needing to return records on the page alongside the total records matching filter criteria.
- Clients needing to build a page navigator from server-provided links.

In these cases, `PagedModel` metadata keeps clients from calculating the last page themselves or guessing the URI of the next page.

## When is CollectionModel more suitable?

`CollectionModel<T>` is suitable when an API needs to represent a collection and related links without pagination metadata such as total elements or total pages.

Examples:

- Small lists with a bounded number of elements returned in a single response.
- A set of related resources embedded in a parent resource's response.
- A collection with a `self` link and several related links, without the concept of page numbers.
- An API using a cursor or `Slice` to advance forward without advertising total record counts.

If only a `next` link is needed for clients to keep fetching data, you can return `CollectionModel<T>` and add that link yourself based on a cursor or query state. There is no need to generate total-page metadata if the server lacks or does not wish to compute that information.

## Distinguishing Page, Slice, CollectionModel, and PagedModel

These types address different parts of the problem:

| Type | Belongs to | Main content | Pagination metadata | Hypermedia links |
| --- | --- | --- | --- | --- |
| `Page<T>` | Spring Data | Queried page content | Has total elements, total pages, page number | Not a HATEOAS representation |
| `Slice<T>` | Spring Data | A slice of results | Has next/previous page info; no total elements required | Does not generate HATEOAS links itself |
| `CollectionModel<T>` | Spring HATEOAS | Collection of elements | No dedicated page metadata | Yes |
| `PagedModel<T>` | Spring HATEOAS | Page content | Yes | Yes |

### Page<T>

`Page<T>` is Spring Data's abstraction for paginated query results. It provides page content, `getNumber()`, `getSize()`, `getTotalElements()`, `getTotalPages()`, `hasNext()`, and related information.

`Page` fits the service or repository layer when the application needs total count metadata. However, `Page` is a Spring Data type, not a hypermedia representation. `PagedModel` is the API representation type with metadata and links.

### Slice<T>

`Slice<T>` fits when the application only needs to know whether further data exists. It does not require computing total records or total pages. This can lower cost, especially for large datasets or complex queries.

If the client does not need "10,000 total results" and only needs a "Load more" button, `Slice<T>` or cursor pagination is often a better choice. You can represent the result with `CollectionModel<T>` and emit a `next` link when `hasNext()` is true.

### CollectionModel<T>

`CollectionModel<T>` represents a collection together with links. It makes no claim that the collection is paginated and does not provide `totalElements` or `totalPages`.

### PagedModel<T>

`PagedModel<T>` represents a page with metadata and links. It is suitable when the API needs to clearly describe a page's position within the result set and support page-based navigation.

## PagedModel Metadata

`PagedModel` provides `PageMetadata` with four basic values:

| Property | Meaning |
| --- | --- |
| `size` | Page size used for the current query |
| `number` | Current page index, typically starting from 0 with Spring Data `Pageable` |
| `totalElements` | Total number of elements matching the query |
| `totalPages` | Total number of pages based on page size and total elements |

For example, with 57 orders and 20 elements per page:

```text
size          = 20
number        = 0
totalElements = 57
totalPages    = 3
```

Page 0 holds up to 20 elements; page 1 holds up to 20 elements; page 2 holds 17 elements. Page indices in `Pageable` are zero-based, whereas a user interface may display pages 1, 2, 3 by adding 1 during presentation.

Total pages depend on total elements and page size. When there are zero elements, total pages is typically 0. Clients should not assume the final page always contains a full `size` elements.

## Pagination links

A `PagedModel` typically advertises several link relations for client navigation:

| Relation | Meaning | When typically present |
| --- | --- | --- |
| `self` | Current page | Present on page responses |
| `first` | First page | When the assembler emits the first link |
| `prev` | Previous page | When the current page is not the first page |
| `next` | Next page | When the current page is not yet the last page |
| `last` | Last page | When the assembler emits the last link |

These links let clients follow server-generated URIs. Clients do not need to increment `page` or manually append `size` to URLs. If filtering or sorting is present, check that generated links preserve query context according to contract.

On the first page, `prev` has no meaning; on the last page, `next` has no meaning. For an empty collection, the response can still have a `self` link without navigation links to data pages.

## Using PagedResourcesAssembler with Spring Data

In Spring Data applications, the common way to convert `Page<T>` into `PagedModel<D>` is to use `PagedResourcesAssembler<T>`. This assembler takes a page from a service/repository, converts each element into a representation model, and generates metadata along with pagination links.

Suppose we have a model and service:

```java
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public record Order(Long id, String description, String status) {}

public record OrderResponse(Long id, String description, String status) {}

public interface OrderService {
    Page<Order> findAll(Pageable pageable);
    Optional<Order> findById(Long id);
}
```

Assembler converting an order into `EntityModel<OrderResponse>`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse content = new OrderResponse(
            order.id(), order.description(), order.status());

        return EntityModel.of(content,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());
    }
}
```

Controller accepting `Pageable`, fetching `Page<Order>`, and using `PagedResourcesAssembler`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderModelAssembler;
    private final PagedResourcesAssembler<Order> pagedResourcesAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderModelAssembler,
            PagedResourcesAssembler<Order> pagedResourcesAssembler) {
        this.orderService = orderService;
        this.orderModelAssembler = orderModelAssembler;
        this.pagedResourcesAssembler = pagedResourcesAssembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderResponse>> all(Pageable pageable) {
        Page<Order> page = orderService.findAll(pageable);
        return pagedResourcesAssembler.toModel(page, orderModelAssembler);
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> one(@PathVariable Long id) {
        Order order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return orderModelAssembler.toModel(order);
    }
}
```

The example assumes `Order`, `OrderResponse`, and `OrderService` types reside in the application package. Spring Boot with Spring Data Web supports resolving `Pageable` from query parameters; `PagedResourcesAssembler` is provided in the corresponding Spring Data Web/HATEOAS integration.

Clients can call:

```text
GET /orders?page=0&size=20&sort=id,asc
```

`PagedResourcesAssembler` uses page metadata to build `PagedModel` and navigation links. It also uses `OrderModelAssembler` to convert each `Order` into `EntityModel<OrderResponse>`. Consequently, each item has a `self` link, while the page response has metadata and pagination links.

## Creating PagedModel manually

Not every data source returns `Page<T>`. If the application already has content and page metadata from another service, you can create `PagedModel` directly with `PagedModel.of(...)`:

```java
List<OrderResponse> content = ...;

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
    20, 0, 57, 3);

PagedModel<OrderResponse> model = PagedModel.of(
    content,
    metadata,
    selfLink,
    nextLink,
    lastLink);
```

The parameter order of `PageMetadata` is `size`, `number`, `totalElements`, `totalPages`. Links must be calculated from metadata and the URI of the actual endpoint. Do not set `totalElements` or `totalPages` based on estimates, because clients may rely on them for display or navigation.

Manual construction is suitable when metadata comes from a search service, an upstream API, or a non-Spring-Data source. If a source already returns `Page<T>`, prefer the built-in assembler to avoid re-implementing link and metadata generation logic.

## HAL JSON of PagedModel

When serialized to HAL, `PagedModel` typically has three data groups: `_embedded` holding elements, `_links` holding links, and `page` holding metadata.

Example response:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "description": "Mechanical keyboard",
        "status": "PAID",
        "_links": {
          "self": { "href": "https://api.example.com/orders/42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "https://api.example.com/orders?page=0&size=20" },
    "next": { "href": "https://api.example.com/orders?page=1&size=20" },
    "last": { "href": "https://api.example.com/orders?page=2&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 57,
    "totalPages": 3,
    "number": 0
  }
}
```

This is an illustrative response. Embedded relation names depend on the relation provider; actual links depend on the request, resolver configuration, base URI, and current page. Clients should read relations rather than relying on link position or order.

## Performance and pagination limit considerations

`Page<T>` typically requires total element counts to calculate total pages. With many repositories, that may require an extra count query. Count queries can be expensive on large datasets, complex filter criteria, or multi-table joins.

Before choosing `PagedModel`, consider:

- Do clients genuinely need total results and total page counts?
- Is the count query cost acceptable?
- Are page sizes reasonably bounded?
- Are there indexes supporting sorting and filtering?
- Does data change frequently while clients browse pages?
- Do deep offsets slow down queries?

Set default and maximum page sizes. Do not let clients request hundreds of thousands of elements in one page. Use `@PageableDefault` for default values and configure the resolver to cap `maxPageSize` according to your Spring Boot/Spring Data version.

Offset pagination can experience element shifting across pages if data is inserted or deleted while a client is browsing. Sorting by a stable field with a unique tie-breaker reduces inconsistencies. For large or continuously updated data streams, cursor/keyset pagination may be more suitable because it resumes from the last read key rather than calculating a large offset.

If total element count is not needed, consider `Slice<T>` and a `next` link. If cursor navigation is needed, advertise an opaque cursor inside links and let the server decode/validate the cursor; clients should not compute cursors from displayed data.

## When should PagedModel NOT be used?

Avoid using `PagedModel` in the following cases:

- **A single resource:** use `EntityModel<T>`.
- **Small, unpaginated collections:** use `CollectionModel<T>` or `CollectionModel<EntityModel<T>>`.
- **Only needing to know if more data follows:** consider `Slice<T>` and `CollectionModel` with a `next` link.
- **Traversing large datasets via cursor/keyset:** model cursor links inside a collection; do not force page numbers if page semantics do not apply.
- **Total element count is too expensive to compute and unneeded by clients:** avoid running count queries solely to populate page metadata.

Choose `PagedModel` because the contract needs page metadata, not merely because a repository returns a list with many elements.

## Testing PagedModel

Tests should verify content, metadata, and navigation links. On the first page, check `self`, `next`, `last`, and metadata; on the last page, check `prev` and verify `next` is absent.

Example with Spring MVC Test:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPagingControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void firstPageContainsMetadataAndNextLink() throws Exception {
        mockMvc.perform(get("/orders?page=0&size=20")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.page.number").value(0))
            .andExpect(jsonPath("$.page.size").value(20))
            .andExpect(jsonPath("$.page.totalElements").exists())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.next.href").exists());
    }
}
```

The test assumes test data has more than 20 orders. If the dataset only has one page, `next` will not appear and the test must prepare an appropriate dataset. Write separate tests for the last page and empty results.

Cases to test:

1. First page has accurate metadata and a `next` link when more pages exist.
2. Middle page has both `prev` and `next` links.
3. Last page has no `next` link.
4. Empty page returns valid metadata and a `self` link.
5. Pagination links preserve filter and sort conditions per contract.
6. Over-limit `size` is handled according to configuration.
7. Sort order remains stable when multiple records share the same sort value.
8. Content fields and per-item links remain accurate when using `PagedModel<EntityModel<T>>`.

## Common pitfalls

**Using PagedModel for every list.** PagedModel makes sense when page metadata is needed. Small collections or cursor navigation can use CollectionModel.

**Confusing Page with PagedModel.** `Page<T>` is Spring Data's pagination result; `PagedModel<T>` is the hypermedia representation. `PagedResourcesAssembler` converts from Page to PagedModel.

**Building links by string-concatenating page numbers.** Links may depend on base URI, prefix, sorting, filters, and resolver configuration. Use `PagedResourcesAssembler` or an appropriate URI builder.

**Not capping page size.** Excessively large requested sizes can place heavy load on the database, server, and client. Set default and maximum limits.

**Ignoring total record count cost.** `Page` usually requires a count query. If clients do not need totals, consider `Slice` or cursor pagination.

**Skipping stable sorting.** If sorting does not define a unique order, elements may duplicate or be skipped between pages. Add a stable tie-breaker field such as ID.

**Testing only item count.** The PagedModel contract includes metadata, page links, and item links. Tests must verify everything clients consume.

## Conclusion

`PagedModel<T>` is appropriate when an API needs to represent a page of results alongside metadata such as page number, size, total elements, and total pages, while providing navigation links. With Spring Data, `PagedResourcesAssembler<T>` serves as a convenient bridge from `Page<T>` to `PagedModel<D>` and can use a `RepresentationModelAssembler` to generate links for each item.

Choose `PagedModel` when clients need page-based navigation and total metadata adds value. Use `CollectionModel` for collections not needing page metadata, or when only a `next` link in a `Slice`/cursor style is needed. Before deciding, weigh count query cost, page size limits, stable sorting, and how data changes while clients browse pages. Test both metadata and links to ensure the pagination contract can be consumed reliably by clients.
