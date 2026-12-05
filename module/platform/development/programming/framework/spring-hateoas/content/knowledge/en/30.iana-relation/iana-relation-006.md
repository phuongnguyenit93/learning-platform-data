# Relation first and last

In paginated APIs, clients often need two quick navigation shortcuts: returning to the first page and jumping straight to the last page. IANA defines two standard link relations for this purpose: `first` and `last`. Spring HATEOAS provides the constants `IanaLinkRelations.FIRST` and `IanaLinkRelations.LAST`; Spring Data provides `PagedResourcesAssembler` to build a `PagedModel` along with pagination links.

`first` points to the resource at the beginning of a sequence; `last` points to the resource at the end. In paginated APIs, the target resources are typically the first and last pages of the collection. Clients read the relation and follow the `href` provided by the server without needing to compute URLs or assume pagination parameter names.

## IANA semantics of first and last

The IANA Link Relation Registry defines:

- `first`: An IRI that refers to the furthest preceding resource in a series of resources.
- `last`: An IRI that refers to the furthest following resource in a series of resources.

Both relations are registered under RFC 8288 – Web Linking. A relation describes the relationship between the current resource (link context) and the target resource (link target). It does not describe the response media type, nor does it require the client to understand the target resource's URL structure.

In pagination, if a client is viewing the third page of a collection, `first` takes the client to the first page and `last` takes the client to the last page. These two relations describe the two ends of the sequence; `prev` and `next` describe the pages immediately before and after the current page.

| Relation | Meaning in pagination | Example when on page 2 |
|---|---|---|
| `first` | First page | `page=0` |
| `prev` | Immediately preceding page | `page=1` |
| `self` | Current page | `page=2` |
| `next` | Immediately following page | `page=3` |
| `last` | Last page | `page=4` if there are 5 pages |

The `page` values in the table assume the API uses zero-based page indices like Spring Data's default `Pageable`. If an API uses one-based indices or cursors, clients must still follow the actual `href` instead of applying the arithmetic in this example.

## Distinguishing first/last from prev/next

`first` and `last` let clients jump to the two ends of a sequence. `prev` and `next` support stepping sequentially. Clients should not infer that having `next` guarantees `last` exists, or increment `page` themselves to reach the next page. The server may use offset, cursor, or another pagination strategy; the relations and URIs advertised by the server form the navigation contract.

Example HAL response when on page 2 of a 5-page collection:

```json
{
  "_embedded": {
    "orders": [
      { "id": "ORD-2041", "status": "PENDING" },
      { "id": "ORD-2042", "status": "PAID" }
    ]
  },
  "_links": {
    "first": { "href": "/api/orders?page=0&size=2" },
    "prev": { "href": "/api/orders?page=1&size=2" },
    "self": { "href": "/api/orders?page=2&size=2" },
    "next": { "href": "/api/orders?page=3&size=2" },
    "last": { "href": "/api/orders?page=4&size=2" }
  },
  "page": {
    "size": 2,
    "totalElements": 10,
    "totalPages": 5,
    "number": 2
  }
}
```

Here `first` and `last` point to pages, not directly to the first or last element inside `_embedded.orders`. If navigation to a specific item is needed, the API should advertise a link to that item with an appropriate relation.

## Using IanaLinkRelations in Spring HATEOAS

Spring HATEOAS defines standard relations in `IanaLinkRelations`. Use these constants to avoid misspelling relation names:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link firstLink = Link.of("/api/orders?page=0&size=20", IanaLinkRelations.FIRST);
Link lastLink = Link.of("/api/orders?page=4&size=20", IanaLinkRelations.LAST);
```

Links can be added to a representation model:

```java
import org.springframework.hateoas.RepresentationModel;

public class OrderCollectionModel extends RepresentationModel<OrderCollectionModel> {
}

OrderCollectionModel model = new OrderCollectionModel();
model.add(firstLink, lastLink);
```

When serialized as HAL, the links appear in `_links` under the standard relation names `first` and `last`. Clients simply locate the relation and read its `href`.

## Building first and last links from pagination data

With offset pagination, `Page<T>` provides the information needed to determine the first and last pages:

- The first page has index `0` in Spring Data's default configuration.
- `getTotalPages()` returns the total number of pages.
- The last page has index `getTotalPages() - 1` if the collection has at least one page.
- `getPageable().getPageSize()` gives the current page size.

Do not compute URLs on the client. The server knows the exact query parameters, sorting, filters, and `Pageable` configuration, so the server constructs complete links and includes them in the response.

## Building PagedModel with PagedResourcesAssembler

In a Spring MVC application using Spring Data, `PagedResourcesAssembler` is a convenient way to convert `Page<T>` into a `PagedModel`. The assembler builds pagination metadata and navigation links according to the current request and the `PageableHandlerMethodArgumentResolver` configuration.

Example assembler for an order:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        UUID id = order.getId();

        return EntityModel.of(
                new OrderResponse(id, order.getStatus().name()),
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
```

Controller accepting `Pageable`, fetching `Page<Order>` from the service, and using `PagedResourcesAssembler` to build the response:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler orderAssembler;

    public OrderController(OrderService service, OrderModelAssembler orderAssembler) {
        this.service = service;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public PagedModel<EntityModel<OrderResponse>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler
    ) {
        Page<Order> page = service.findAll(pageable);

        pagedAssembler.setForceFirstAndLastRels(true);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
```

Spring Data Web provides `PagedResourcesAssembler` as a controller argument when Spring Data web support is configured. `toModel(page, orderAssembler)` converts each order into an `EntityModel<OrderResponse>` and builds a `PagedModel` containing pagination metadata and links.

Calling `setForceFirstAndLastRels(true)` instructs the assembler to always include the `first` and `last` relations. In the current API, this property defaults to `false`; in that default state, `first` and `last` links only appear alongside `prev` and `next` links. If the API contract requires the first/last relations to always be present, enable this option and test the first, middle, and last pages.

The assembler also builds URIs according to the current pagination configuration. If the application changes query parameter names, page index handling, or sort configuration, let the resolver/assembler generate the links instead of manually concatenating query strings.

## Reading responses at different positions in the sequence

With a 5-page collection and zero-based page indices, links are typically interpreted as follows when the API enables `first` and `last`:

| Current page | `first` link | `prev` link | `next` link | `last` link |
|---|---|---|---|---|
| Page 0 | Page 0 | Absent | Page 1 | Page 4 |
| Page 1 | Page 0 | Page 0 | Page 2 | Page 4 |
| Page 2 | Page 0 | Page 1 | Page 3 | Page 4 |
| Page 3 | Page 0 | Page 2 | Page 4 | Page 4 |
| Page 4 | Page 0 | Page 3 | Absent | Page 4 |

`prev` is absent on the first page and `next` is absent on the last page because no adjacent page exists in that direction. If the API enables forcing first/last, the first page may have `first` pointing back to itself and the last page may have `last` pointing back to itself. For a single-page collection, both links may point to the single page.

## Preserving filters and sorting in first/last links

A paginated request often contains multiple parameters:

```http
GET /api/orders?page=2&size=20&sort=createdAt,desc&status=PENDING&customerId=C-100
```

The `first` and `last` links must preserve the filter and sort conditions so clients still view the same result set on another page:

```text
first -> /api/orders?page=0&size=20&sort=createdAt,desc&status=PENDING&customerId=C-100
last  -> /api/orders?page=4&size=20&sort=createdAt,desc&status=PENDING&customerId=C-100
```

When using `PagedResourcesAssembler`, links are constructed from the request and the resolver, so configured parameters can be preserved automatically. When building links manually, replace only the page parameter and keep all relevant query parameters. Dropping `status` or `sort` can lead the client to a different collection than the one being browsed.

## Creating first and last links manually

Sometimes an API does not use `Pageable` or needs to build a custom paginated representation. In such cases, `IanaLinkRelations.FIRST` and `IanaLinkRelations.LAST` can be used to attach the relations explicitly.

For example, with the default `page` parameter, `ServletUriComponentsBuilder` takes the current request URI and replaces the page index. This preserves `size`, `sort`, and existing filter query parameters:

```java
import org.springframework.data.domain.Page;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

public void addFirstAndLastLinks(
        PagedModel<?> model,
        Page<?> page
) {
    if (page.getTotalPages() == 0) {
        return; // An empty collection has no last page.
    }

    String firstHref = ServletUriComponentsBuilder.fromCurrentRequest()
            .replaceQueryParam("page", 0)
            .build()
            .toUriString();

    String lastHref = ServletUriComponentsBuilder.fromCurrentRequest()
            .replaceQueryParam("page", page.getTotalPages() - 1)
            .build()
            .toUriString();

    model.add(
            Link.of(firstHref, IanaLinkRelations.FIRST),
            Link.of(lastHref, IanaLinkRelations.LAST)
    );
}
```

This snippet assumes the API uses the `page` query parameter and the current request contains the parameters to preserve. If `PageableHandlerMethodArgumentResolver` is configured with a different parameter name, use that configured name. Also avoid adding duplicate links if `PagedResourcesAssembler` already generated `first` and `last`; you can check `model.hasLink(IanaLinkRelations.FIRST)` and `model.hasLink(IanaLinkRelations.LAST)` before adding.

With cursor pagination, the last page may not be known in advance or new data may continue arriving. In that case, do not fabricate a fake `last` link by estimating a cursor. Only advertise `last` when the server can accurately determine the target URI according to the relation's semantics.

## Client navigation by relation

Clients should look up the `first` or `last` relation in `_links` and send requests to the corresponding `href`:

```javascript
const firstHref = document._links.first?.href;
const lastHref = document._links.last?.href;

if (firstHref) {
  const firstPage = await fetch(firstHref, {
    headers: { Accept: "application/hal+json" }
  });
}

if (lastHref) {
  const lastPage = await fetch(lastHref, {
    headers: { Accept: "application/hal+json" }
  });
}
```

This JavaScript example illustrates how a client follows links. Clients must handle cases where the relation is not advertised, requests fail, or the server returns a new representation with a different set of links. Clients should not derive URLs from `totalPages` or append `?page=0` when the server already provides links.

## Testing first and last with MockMvc

Integration tests should verify that the relations appear and that `href` points to the right page index. Suppose test data creates 5 pages of 20 items each:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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
class OrderPaginationLinksTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesFirstAndLastLinksForMiddlePage() throws Exception {
        mockMvc.perform(get("/api/orders")
                .param("page", "2")
                .param("size", "20")
                .param("status", "PENDING")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.first.href")
                    .value(containsString("page=0")))
            .andExpect(jsonPath("$._links.last.href")
                    .value(containsString("page=4")))
            .andExpect(jsonPath("$._links.prev.href")
                    .value(containsString("page=1")))
            .andExpect(jsonPath("$._links.next.href")
                    .value(containsString("page=3")));
    }
}
```

This test can also verify that the `status=PENDING` filter remains in the link:

```java
.andExpect(jsonPath("$._links.first.href")
        .value(containsString("status=PENDING")))
```

Add tests for the first page and last page to verify that `prev`/`next` appear conditionally as expected. If `setForceFirstAndLastRels(true)` is enabled, verify that `first` and `last` remain present at both boundaries. For an empty collection, specify clearly in the contract whether page links are advertised; do not generate `last` if no last page exists.

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `first` to refer to the first item | Clients misinterpret navigation links | Use `first` for the first resource/page in the sequence; use item links for items |
| Using `last` like another `next` link | Clients cannot jump to the end of the collection | Distinguish `last` from the adjacent `next` page |
| Appending `page=0` on the client | Clients become coupled to URL and parameter conventions | Follow `href` in the `first` relation |
| Forgetting to preserve filters or sorting | Clients jump into a different result set | Let the resolver/assembler build links or retain query parameters |
| Advertising `last` when the last page is unknown | Invalid or unstable links | Only generate when the server can determine the target |
| Assuming the assembler always adds first/last | Contract misses relations on boundary pages | Use `setForceFirstAndLastRels(true)` if they must always appear |
| Adding duplicate links alongside the assembler | Response has multiple unexpected links with the same relation | Designate one place to create links and check `hasLink(...)` |
| Assuming one-based page numbers in default Spring Data | `first` points to the wrong page | Use `page=0` with default `Pageable` or match the customized resolver |

## Implementation workflow

1. Determine whether the API has a sequence of pages with a known start and end.
2. Use the standard IANA `first` and `last` relations to advertise both ends of the sequence.
3. Distinguish these two relations from `prev`, `next`, and `self`.
4. For Spring Data `Page`, prefer `PagedResourcesAssembler` to build `PagedModel` and navigation links.
5. Enable `setForceFirstAndLastRels(true)` if the contract requires both links to always appear.
6. If building links manually, use `IanaLinkRelations.FIRST` and `IanaLinkRelations.LAST`, and preserve filters, sorting, and page size.
7. Test `href` values on the first page, middle pages, last page, and empty collections.
8. Ensure clients follow the advertised `href` instead of computing URIs themselves.

## Conclusion

`first` and `last` are two standard IANA relations for indicating the first and last resources in a sequence. In paginated APIs, they typically point to the first and last pages of a collection; `prev` and `next` remain dedicated to step-by-step navigation. Spring HATEOAS provides `IanaLinkRelations.FIRST` and `IanaLinkRelations.LAST`, while Spring Data's `PagedResourcesAssembler` builds `PagedModel` with pagination links and allows forcing the first/last relations to always be advertised. When links preserve filters and sorting, clients can jump to either end of the collection without depending on internal URL structures.

## References

- [IANA Link Relation Registry](https://www.iana.org/assignments/link-relations/): official definitions of the `first` and `last` relations.
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): model of link context, link relation type, and link target.
- [Spring HATEOAS – IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html): standard relation constants, including `FIRST` and `LAST`.
- [Spring Data – PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html): creating `PagedModel`, pagination links, and configuring `setForceFirstAndLastRels`.
