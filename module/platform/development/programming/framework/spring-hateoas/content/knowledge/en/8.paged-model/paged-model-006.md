# PageMetadata

When a REST API returns a paginated collection, clients need to know how many elements the current page contains, where it sits in the result set, and how much total data exists. In Spring HATEOAS, `PagedModel.PageMetadata` represents this information. Metadata is placed inside `PagedModel` alongside page content and hypermedia navigation links.

`PageMetadata` helps clients understand the pagination state of the response. It does not hold elements, does not generate URIs for the next page on its own, and does not replace `next`, `prev`, or `self` links. Content, metadata, and links work together to form a complete paged representation.

## 1. What is PageMetadata?

`PagedModel<T>` is the representation type for a collection with pagination information. Alongside elements and links, it can carry a `PagedModel.PageMetadata` object describing the current page and the scale of the result set.

`PageMetadata` has four main fields:

| Field | Meaning | Example |
| --- | --- | --- |
| `size` | Page size, i.e., the maximum number of elements requested for a page | `20` |
| `number` | Current page ordinal, starting from `0` | `1` is the second page |
| `totalElements` | Total number of elements matching the query across the entire result set | `43` |
| `totalPages` | Total number of pages required at the current page size | `3` |

For example, metadata `{ "size": 20, "number": 1, "totalElements": 43, "totalPages": 3 }` indicates the client is viewing the second page, each page has capacity for 20 elements, the entire query has 43 elements, and 3 pages are required.

Note that `number` is a zero-based page index. Thus, `number: 0` is the first page, and `number: 1` is the second page. This is the common convention of Spring Data `Pageable` and must be interpreted properly when reading responses.

## 2. Distinguishing content, metadata, and links

A paged representation has three components with distinct roles:

```mermaid
flowchart TD
    P[PagedModel] --> C[Content: resources in the page]
    P --> M[PageMetadata: page info]
    P --> L[Links: hypermedia navigation]
    C --> C1[EntityModel / RepresentationModel]
    M --> M1[size, number, totalElements, totalPages]
    L --> L1[self, first, prev, next, last]
```

- **Content** holds the resources belonging to the current page. Each element can be an `EntityModel<T>` or a subclass of `RepresentationModel` to carry its own links.
- **PageMetadata** describes the position and scale of the page, such as page size and total elements.
- **Links** allow clients to navigate to the collection, previous page, next page, or first/last page if advertised by the API.

Metadata only tells the client the current page index and total number of pages. Clients should follow `next` or `prev` links to navigate instead of assembling URIs from `number`. This decouples clients from the server's specific URL conventions and pagination parameters.

## 3. How to create PageMetadata manually

Spring HATEOAS defines `PageMetadata` as a nested type within `PagedModel`. You can construct metadata via its constructor with parameters in the order: page size, current page number, total elements, and total pages.

```java
import org.springframework.hateoas.PagedModel;

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        20,  // size
        1,   // number: second page, because indices start from 0
        43,  // totalElements
        3    // totalPages
);
```

The metadata object can be passed into `PagedModel.of(...)` alongside content and links:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import java.util.List;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Page<Order> page = orderRepository.findAll(pageable);
List<EntityModel<OrderRepresentation>> content = page.getContent().stream()
        .map(orderAssembler::toModel)
        .toList();

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        page.getSize(),
        page.getNumber(),
        page.getTotalElements(),
        page.getTotalPages());

PagedModel<EntityModel<OrderRepresentation>> model = PagedModel.of(
        content,
        metadata);
model.add(linkTo(methodOn(OrderController.class).all(pageable)).withSelfRel());
```

The example above illustrates assembling a page. `content` and metadata are both taken from the same `Page<Order>`, while the `self` link is built from the controller mapping with the `Pageable` parameter. Adding only the `self` link does not yet provide other navigation links; `first`, `prev`, `next`, and `last` must be added according to the application's pagination rules, or `PagedResourcesAssembler` can be used to generate them from `Page`.

Do not hardcode fixed numbers like in the example into real responses. They must reflect the query data at request processing time.

## 4. Calculating metadata fields

For standard offset pagination, values can be retrieved from Spring Data's `Page<T>` object:

```java
Page<Order> page = orderRepository.findAll(pageable);

long size = page.getSize();
long number = page.getNumber();
long totalElements = page.getTotalElements();
long totalPages = page.getTotalPages();
```

Meaning of each value:

- `getSize()` returns the applied page size, not the actual number of elements on the last page.
- `getNumber()` returns the current page index, starting from `0`.
- `getTotalElements()` returns the total number of elements matching the query, not just the elements on the current page.
- `getTotalPages()` returns the number of pages based on total elements and page size.

Mathematically, when `size` is greater than 0, total pages is typically calculated as:

\[
totalPages = \left\lceil \frac{totalElements}{size} \right\rceil
\]

For example, with 43 elements and size 20, the page count is 3: page 0 holds up to 20 elements, page 1 holds up to 20 elements, and page 2 holds the remaining 3 elements. When there are no elements, total pages is 0 in Spring Data's standard pagination model.

When fetching data from a source other than Spring Data, the application must ensure all four values are consistent. `totalElements` must be the total elements after applying filters, and `totalPages` must match the active page size. If metadata mismatches content, clients may display wrong page numbers or navigate to a non-existent page.

## 5. Integrating PageMetadata with Spring Data

In many applications, the simplest approach is to get `Page<T>` from a service or repository, then use `PagedResourcesAssembler` to convert it into `PagedModel`. This assembler builds metadata from `Page` and uses a `RepresentationModelAssembler` to construct each element's representation.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;
    private final PagedResourcesAssembler<Order> pagedAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler,
            PagedResourcesAssembler<Order> pagedAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
        this.pagedAssembler = pagedAssembler;
    }

    @GetMapping("/orders")
    PagedModel<EntityModel<OrderRepresentation>> all(Pageable pageable) {
        Page<Order> page = orderService.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
```

The example assumes the application already has `Order`, `OrderService`, `OrderModelAssembler`, and the corresponding Spring Data Web configuration. `PagedResourcesAssembler<Order>` accepts a `Page<Order>` along with the per-order assembler. It produces a `PagedModel` with metadata derived from the page result and appropriate navigation links.

If you need to customize the base URI or how pagination links are created, you can configure `PagedResourcesAssembler` and Spring Data Web's pagination resolver. This ensures links accurately reflect `page`, `size`, `sort`, and the query criteria supported by the endpoint.

## 6. PageMetadata structure in HAL

When `PagedModel` is serialized as HAL, element content typically lives in `_embedded`, navigation links live in `_links`, and page metadata is represented in the `page` object.

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-021",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-021"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/orders?page=1&size=20"
    },
    "prev": {
      "href": "https://api.example.test/orders?page=0&size=20"
    },
    "next": {
      "href": "https://api.example.test/orders?page=2&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 43,
    "totalPages": 3,
    "number": 1
  }
}
```

The example above shows the second page out of three total pages. The current element is embedded under the `orders` relation; `prev` and `next` links navigate to the two adjacent pages. The `_embedded` relation name depends on the model's relation configuration and can be customized with `@Relation`.

Clients can use `page.size`, `page.number`, `page.totalElements`, and `page.totalPages` to display "page 2/3" or "43 results". When loading the next page, the client follows `next.href` instead of computing `page=2` itself.

## 7. PageMetadata does not replace navigation links

A common misconception is thinking `totalPages` is enough for the client to navigate. Metadata only describes the page. To access the next page, the client needs a valid URI and the necessary query parameters. That is the role of hypermedia links.

For example, if the initial request is:

```http
GET /orders?status=PENDING&sort=createdAt,desc&page=1&size=20
Accept: application/hal+json
```

The `next` link should preserve `status=PENDING`, ordering `createdAt,desc`, and size `20`. If the client only reads `totalPages` and appends `?page=2` itself, it may accidentally drop the filter or sort and receive a different result set.

Commonly used navigation links:

| Relation | Meaning |
| --- | --- |
| `self` | Current page |
| `first` | First page |
| `prev` | Page immediately before the current page |
| `next` | Page immediately after the current page |
| `last` | Last page |

Not every response needs all five relations. The first page has no `prev`; the last page has no `next`. Clients should check that a link exists before displaying the navigation control.

## 8. Edge cases to handle

**Empty result set:** `totalElements` is 0 and `totalPages` is typically 0. `content` is an empty collection, yet the response can still include `self`. Do not create `next` or `prev` links when no corresponding page exists.

**Partial last page:** if `size` is 20 but only 3 elements remain, metadata can still report `size: 20`; `size` describes page capacity, while the actual element count is measured in `content`.

**Out-of-range page index:** a request may ask for a page beyond the last page. The API must have a clear policy, such as returning an empty page with current metadata or returning an error per contract. Never generate `prev`/`next` links leading to an invalid page.

**Invalid page size:** enforce minimum and maximum `size` limits to prevent overly large queries. With Spring Data `PageRequest`, page size must be greater than 0 and page index non-negative. Metadata must reflect the actual size applied after capping.

**Data changing between requests:** `totalElements` and `totalPages` are snapshots of the result at query time. When records are added or deleted, metadata in a subsequent request may change. Clients should not treat total page count as an immutable guarantee.

**Expensive total element count:** providing an exact `totalElements` may require a count query. On large datasets, count queries can be costly. If business requirements do not need total page counts, consider `Slice<T>` and only expose whether a next page exists, or design cursor pagination. Do not populate fake totals into `PageMetadata` just to satisfy the response structure.

## 9. Testing PageMetadata

Tests should verify that metadata accurately reflects `Page` and the corresponding navigation links. You can verify the HAL response with `MockMvc`:

```java
mockMvc.perform(get("/orders")
        .param("page", "1")
        .param("size", "20")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$.page.totalElements").value(43))
    .andExpect(jsonPath("$.page.totalPages").value(3))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.prev.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists());
```

This is an illustrative example; actual tests must prepare data or mock the service to return a page with 43 total elements and HAL configuration. Include test cases for:

- First page: `number` equals 0 and no `prev` link.
- Middle page: both `prev` and `next` present when adjacent pages exist.
- Last page: no `next` link; content may have fewer items than `size`.
- Empty collection: `totalElements` and `totalPages` equal 0, empty content.
- Filters and sorting preserved in navigation links.
- Over-limit page size handled according to endpoint policy.
- Metadata consistent with content and query results.

## 10. Common pitfalls

**Confusing `number` as 1-based:** Spring Data uses zero-based page indices. When displaying to users, the UI can add 1; do not alter the underlying metadata value.

**Using content element count as `totalElements`:** content only holds a single page. `totalElements` must be the total matching elements across the entire result set.

**Calculating `totalPages` with floor division:** when there is a remainder, an extra page is needed. Use `Page.getTotalPages()` or an appropriate ceiling division.

**Treating `size` as a guaranteed response item count:** the last page often has fewer elements than the page size. `size` describes page capacity, not actual content length.

**Constructing URIs from metadata:** clients should follow `next` and `prev` links rather than concatenating query parameters. Metadata and links serve different roles.

**Providing fake totals:** if total elements cannot be computed, choose an appropriate pagination model instead of emitting misleading metadata.

## 11. Implementation checklist

- Use `PagedModel` when the API needs a collection representation with pagination metadata.
- Obtain `size`, `number`, `totalElements`, and `totalPages` from the same query result.
- Understand `number` as a zero-based index.
- Ensure metadata matches current content and filters.
- Use `PagedResourcesAssembler` with Spring Data to reduce manual metadata and link creation.
- Provide `self`, `prev`, `next`, and first/last links when appropriate.
- Preserve filters, sorting, and page size in navigation links.
- Handle empty collections, last pages, and out-of-range page indices.
- Cap page size and consider count query cost.
- Test HAL JSON, metadata, links, and edge cases.

`PageMetadata` informs the client about the scale and position of the current page within the result set. By combining accurate metadata with content and appropriate hypermedia links, `PagedModel` provides a clear pagination contract, enabling clients to display and navigate without inferring the server's URI structure.
