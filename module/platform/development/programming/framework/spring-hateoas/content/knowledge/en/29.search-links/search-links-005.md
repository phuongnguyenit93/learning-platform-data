# Search Pagination

A search endpoint often returns more results than a client needs to display at once. When a client searches orders by status or keyword, the API should support pagination to bound payload size, processing time, and memory usage. In a REST API built with Spring HATEOAS, the server can advertise a **search link** so clients discover the search operation, and then return results as a `PagedModel` with navigation links across pages.

A search link typically uses the `search` relation and can be a URI template containing variables such as `q`, `status`, `page`, `size`, and `sort`. The client expands the template with search criteria. The server returns a page of results with metadata and `self`, `first`, `prev`, `next`, and `last` relations depending on the current position. The client continues following the server-provided links to browse pages instead of manually assembling URIs or calculating the next page.

In the SPRING_HATEOAS module, search pagination combines two hypermedia capabilities: discovering search operations through link relations and navigating a paginated collection through page links. This lesson focuses on search URI templates, `PagedModel`, `PagedResourcesAssembler`, preserving filters and sorting across pages, following `next`/`prev` on the client, as well as edge cases and testing.

After this lesson, you will be able to:

- Explain the role of a search link in a collection resource.
- Create a search link with a URI template for filters and pagination parameters.
- Distinguish a search link from the `next` link of a result page.
- Return search results using `Page<T>` and `PagedModel<T>`.
- Use `PagedResourcesAssembler` to generate page metadata and navigation links.
- Preserve filters, sorting, and page size when moving between pages.
- Expand a search template and follow pagination links on the client.
- Handle empty collections, first pages, last pages, and invalid pages.
- Test both filtering behavior and the hypermedia contract.

## Search pagination in hypermedia

Suppose an order management API exposes a collection at `/orders`. The client needs to find paid orders:

~~~http
GET /orders/search?status=PAID&page=0&size=20
Accept: application/hal+json
~~~

The result set may contain hundreds of orders. If the server returned all records in a single response, the payload would be large and the client would process many items while only displaying one page. Pagination splits results into bounded pages.

A typical hypermedia flow:

~~~text
GET /orders
   |
   +-- search
         URI template: /orders/search{?q,status,page,size,sort}
                |
                | client expands with status=PAID, page=0, size=20
                v
        GET /orders/search?status=PAID&page=0&size=20
                |
                v
        PagedModel
          _embedded.orders
          page metadata
          _links.self
          _links.first
          _links.next
          _links.last
                |
                | client follows next
                v
        Next page with the same filter and sort
~~~

Search links and page links serve two distinct phases:

| Link | Role |
| --- | --- |
| `search` | Discover and initiate a query |
| `self` | URI of the current result page |
| `first` | First page of the same query |
| `prev` | Page immediately preceding the current page, if any |
| `next` | Page immediately following the current page, if any |
| `last` | Last page of the same query |

The search link helps the client start a query. Page links help the client navigate the results of that query.

## Advertising a search link with a URI template

A search link can describe the query variables supported by the endpoint. Spring HATEOAS represents links with `Link`; URI templates are detected from expressions in `href`.

Example:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link search = Link
    .of("/orders/search{?q,status,page,size,sort}")
    .withRel(IanaLinkRelations.SEARCH);
~~~

Spring HATEOAS recognizes the URI template directly inside `Link.of(...)`. You can inspect it with `search.isTemplated()` and view its variables via `search.getVariableNames()`. When serialized to HAL, the link is marked `templated: true`.

In the template:

- `q` is the search keyword.
- `status` is the status filter.
- `page` is the page number.
- `size` is the maximum number of items per page.
- `sort` is the sort criterion and direction.

Example collection representation with a search link:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

CollectionModel<OrderModel> model =
    CollectionModel.of(orderModels)
        .add(Link.of("/orders").withSelfRel())
        .add(Link.of("/orders/search{?q,status,page,size,sort}")
            .withRel(IanaLinkRelations.SEARCH));
~~~

This example illustrates the structure. In a real application, build `href` from controller mappings or Spring URI builders to preserve context path, servlet path, and proxy configuration. A manual URI template is suitable when the API has a stable target and explicitly managed variables.

### Why use the search relation?

The `search` relation has semantics registered in IANA Link Relations. Clients can locate the link by relation rather than depending on the `/orders/search` path name. The server can change the URI structure while keeping the relation and operation semantics intact.

Clients should treat `href` as a server-advertised target. Never assume search is always located at `/search`, is always a child of the collection, or always uses identical query parameter names across APIs.

### URI templates are not form bodies

GET searches typically place filters in the query string:

~~~http
GET /orders/search?q=keyboard&status=PAID
~~~

The `q` and `status` variables in the URI template expand the URI. They are not JSON body properties. If an API designs a POST search operation with a complex body, the input model and body media type must be described separately via affordances or form-capable media types.

## Designing a paginated search endpoint

In Spring MVC, Spring Data `Pageable` can bind `page`, `size`, and `sort` parameters. The repository or service returns `Page<T>`, and `PagedResourcesAssembler` converts that page into a `PagedModel<D>`.

Example domain and response DTO:

~~~java
public record Order(
    Long id,
    String orderNumber,
    OrderStatus status
) {}

public record OrderResponse(
    Long id,
    String orderNumber,
    String status
) {}
~~~

The assembler creates a representation with a `self` link for each order:

~~~java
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
            order.id(),
            order.orderNumber(),
            order.status().name());

        return EntityModel.of(content,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());
    }
}
~~~

Controller accepting filters along with `Pageable`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.domain.Sort;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/search", produces = MediaTypes.HAL_JSON_VALUE)
    PagedModel<EntityModel<OrderResponse>> search(
            @RequestParam(name = "q", required = false) String query,
            @RequestParam(name = "status", required = false) OrderStatus status,
            @PageableDefault(size = 20, sort = "createdAt", direction = Sort.Direction.DESC)
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> result = orderService.search(query, status, pageable);
        return pagedAssembler.toModel(result, assembler);
    }

    // Endpoint one(id) is used by the item assembler to build self links.
}
~~~

The example assumes `OrderService.search(query, status, pageable)` returns `Page<Order>` and `OrderStatus` is an enum. `PagedResourcesAssembler` converts each `Order` into an `EntityModel<OrderResponse>`, while generating page metadata and navigation links. The `one(id)` endpoint must be declared in the actual controller for the assembler to build `self` links.

For Spring MVC to resolve `Pageable` and provide `PagedResourcesAssembler`, the application must enable Spring Data Web support. Spring Boot normally auto-configures this when the appropriate dependencies are present; for manual configuration, use `@EnableSpringDataWebSupport` and the corresponding Spring HATEOAS integration.

By default, `pagedAssembler.toModel(result, assembler)` uses the current request URI as the base for generating page links. If you need to specify a different base link, use the overload accepting a `Link`:

~~~java
Link searchSelf = linkTo(methodOn(OrderController.class)
    .search(query, status, pageable, null)).withSelfRel();

return pagedAssembler.toModel(result, assembler, searchSelf);
~~~

The base link must contain the search target along with the current filters. The assembler adjusts pagination parameters according to `PageableHandlerMethodArgumentResolver`. This is useful when page links need to point to a different URI than the current request URI.

### Which parameters does Pageable accept?

Spring Data Web supports common parameters:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `page` | Page index, defaulting to 0 | page=0 |
| `size` | Requested number of items per page, typically defaulting to 20 | size=20 |
| `sort` | Sort field and direction; can be repeated for additional criteria | sort=createdAt,desc |

You can set defaults:

~~~java
@PageableDefault(
    size = 20,
    sort = "createdAt",
    direction = Sort.Direction.DESC
)
Pageable pageable
~~~

The snippet requires importing `org.springframework.data.domain.Sort` and `org.springframework.data.web.PageableDefault`. Spring Data Web sort syntax also allows repeated query parameters, such as `?sort=createdAt,desc&sort=id,desc`.

Default values must be consistent across the endpoint, search template, and API documentation. The search template can leave `page`, `size`, and `sort` as optional variables because the server can apply defaults when the client omits them.

### Limiting page size

Clients should not be allowed to request arbitrary page sizes. Configure a maximum limit in Spring Data Web configuration or in the service layer to protect the database and memory. For example:

~~~java
@PageableDefault(size = 20)
Pageable pageable
~~~

`@PageableDefault` sets the default value, not the maximum limit. Maximum limits require configuring the resolver or validating and normalizing `Pageable` before executing the query.

## PagedModel and page metadata

`PagedModel<T>` is the representation for a paginated collection. It contains the content, page metadata, and navigation links.

Example response:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "orderNumber": "ORD-0042",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders/search?status=PAID&page=1&size=20"
    },
    "first": {
      "href": "/orders/search?status=PAID&page=0&size=20"
    },
    "prev": {
      "href": "/orders/search?status=PAID&page=0&size=20"
    },
    "next": {
      "href": "/orders/search?status=PAID&page=2&size=20"
    },
    "last": {
      "href": "/orders/search?status=PAID&page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 85,
    "totalPages": 5,
    "number": 1
  }
}
~~~

The values above merely illustrate a middle page of results. In a real response, links may be absolute or relative URIs depending on configuration; relations that do not apply to the current position will not appear.

Page metadata typically reports:

- `size`: page size.
- `totalElements`: total number of items matching the query.
- `totalPages`: total number of pages.
- `number`: current page index.

Clients can use metadata to display "page 2 of 5" or "85 results". However, clients should follow the links for navigation because the server may change page numbering or switch to a different pagination strategy in the future.

### Role of each relation

| Relation | May appear when | Client usage |
| --- | --- | --- |
| `self` | The current page has a representation | Reload the current page |
| `first` | The collection has a first page | Jump back to the first page |
| `prev` | The current page has a preceding page | Move back one page |
| `next` | The current page has a following page | Advance one page |
| `last` | The last page can be determined | Jump to the last page |

The first page usually has no `prev`; the last page has no `next`. If there are no results, the response can still be an empty page with valid metadata, without `next`/`last` links.

`PagedResourcesAssembler` generates `prev` and `next` by default based on page state. `first` and `last` do not necessarily appear in every response; you can enable them with `setForceFirstAndLastRels(true)` if the API contract requires always advertising both relations. Therefore, clients must check for link presence before using them.

Example configuration when you always want `first` and `last`:

~~~java
pagedAssembler.setForceFirstAndLastRels(true);
return pagedAssembler.toModel(result, assembler);
~~~

Set the option on the `PagedResourcesAssembler` instance injected into the controller before calling `toModel`. To apply this uniformly across endpoints, encapsulate the option in shared configuration or a reusable application component.

## Preserving filters and sorting across pagination

A search request often carries multiple parameters:

~~~http
GET /orders/search?q=keyboard&status=PAID&sort=createdAt,desc&page=0&size=20
~~~

When the client follows the `next` link, query state must be preserved:

~~~http
GET /orders/search?q=keyboard&status=PAID&sort=createdAt,desc&page=1&size=20
~~~

Only `page` changes; `q`, `status`, `sort`, and `size` remain intact. If the `next` link drops filters, the client may receive a different dataset and page traversal becomes inconsistent.

`PagedResourcesAssembler` builds pagination links from the current request and `Pageable`. With standard Spring MVC/Spring Data configuration, other request query parameters are normally preserved when page links are created and pagination parameters are updated. If the application customizes URI building, sits behind a reverse proxy, or constructs page links manually, inspect actual responses to ensure filters and sorting are not lost.

### When filters change, restart from the first page

Suppose the client is on page 4 of the query `status=PAID`. The user changes the filter to `status=CANCELLED`. Do not reuse `next` from the old query. The client must expand the search template with the new filter and start from page 0:

~~~text
Old query:
/orders/search?status=PAID&page=4&size=20

New query:
/orders/search?status=CANCELLED&page=0&size=20
~~~

The reason is that the result set and total page count have changed. Page 4 may not even exist in the new result set.

### Sorting must be deterministic

If multiple records share the same sort value, their relative order can shift between queries. For stable pagination, add a unique tie-breaker field, typically the ID:

~~~http
sort=createdAt,desc&sort=id,desc
~~~

Deterministic sorting reduces the risk of items being duplicated or skipped when data changes between requests. For continuously changing data or very large collections, cursor/keyset pagination may be more suitable than offset pagination.

Field names in `sort` are client-supplied input. Spring Data resolves these property names from the request without automatically validating them against the domain model's public contract. The application must allowlist sortable fields and limit the number of sort criteria to prevent clients from sorting by internal properties or triggering expensive queries.

## Expanding the search link on the client

The client retrieves the `search` relation from the collection resource and expands the URI template:

~~~java
import java.util.Map;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.IanaLinkRelations;

CollectionModel<?> collection = ...;

Link search = collection.getRequiredLink(IanaLinkRelations.SEARCH);
Link firstSearch = search.expand(Map.of(
    "q", "keyboard",
    "status", "PAID",
    "page", 0,
    "size", 20,
    "sort", "createdAt,desc"));
~~~

`expand` substitutes variables in the URI template with the corresponding values. Values must be properly encoded per URI template rules; do not concatenate query strings manually with `+`.

Calling the endpoint with WebClient:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.server.core.TypeReferences;
import reactor.core.publisher.Mono;

Mono<PagedModel<EntityModel<OrderResponse>>> firstPage =
    webClient.get()
        .uri(firstSearch.getHref())
        .accept(MediaTypes.HAL_JSON)
        .retrieve()
        .bodyToMono(
            new TypeReferences.PagedModelType<EntityModel<OrderResponse>>() {});
~~~

The example assumes `webClient` already has a base URL configured or the search `href` is an absolute URI, and that hypermedia decoders are configured. The generic type reference preserves the content type of each item and its links.

## Following next and prev links

After receiving a `PagedModel`, the client looks up navigation links:

~~~java
import java.util.Optional;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

PagedModel<EntityModel<OrderResponse>> page = ...;

Optional<Link> next = page.getLink(IanaLinkRelations.NEXT);
Optional<Link> previous = page.getLink(IanaLinkRelations.PREV);
~~~

If the link exists, the client calls its exact `href`:

~~~java
Mono<PagedModel<EntityModel<OrderResponse>>> loadNext(
        PagedModel<EntityModel<OrderResponse>> current) {

    return current.getLink(IanaLinkRelations.NEXT)
        .map(link -> webClient.get()
            .uri(link.getHref())
            .accept(MediaTypes.HAL_JSON)
            .retrieve()
            .bodyToMono(
                new TypeReferences.PagedModelType<EntityModel<OrderResponse>>() {}))
        .orElseGet(Mono::empty);
}
~~~

This snippet demonstrates the navigation principle; applications must handle relative links with an appropriate base URL and translate HTTP errors into appropriate UI states or domain errors.

Clients should not:

- Manually increment `page + 1` to construct the next URL.
- Assume `size` is always 20.
- Drop active filters or sorting.
- Request `next` when the relation is absent.
- Append extra query parameters onto a server-provided `href` without understanding link semantics.

Following links lets the client adapt if the server changes URIs, default page sizes, or navigation strategies.

## Offset pagination vs. cursor pagination

`Pageable` and `PagedModel` are typically used for offset/page-number pagination. The request specifies `page` and `size`:

~~~http
GET /orders/search?status=PAID&page=3&size=20
~~~

Offset pagination suits many admin screens and medium-sized collections. However, when records are inserted or deleted while the client is paging, offsets can shift and cause results to drift across pages.

Cursor pagination uses a token representing the continuation position:

~~~http
GET /orders/search?status=PAID&cursor=eyJjcmVhdGVkQXQiOi...
~~~

The response advertises a `next` link containing the new cursor. The client does not need to understand or construct the token; it simply follows the link:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/search?status=PAID"
    },
    "next": {
      "href": "/orders/search?status=PAID&cursor=eyJjcmVhdGVkQXQiOi..."
    }
  }
}
~~~

Cursor pagination can be more stable and efficient for large or frequently mutated collections. `PagedModel` and `PagedResourcesAssembler` are designed around page metadata; a cursor API can use `CollectionModel` or a custom representation with `next`/`prev` links and dedicated cursor metadata. Do not force a cursor token into the `page` field if its semantics are not a page number.

## Empty collections and boundary pages

Search pagination must define clear behavior for edge cases:

| Case | Expected behavior |
| --- | --- |
| No filter | Return the first page with default sort and size |
| Filter matches multiple results | Return the page with navigation links |
| Filter matches no results | Return a valid empty page |
| First page | No `prev` link |
| Last page | No `next` link |
| Page exceeds total pages | Follow API policy: empty page or validation error |
| Size is 0 or negative | Reject or normalize according to published policy |
| Size exceeds maximum | Cap at the maximum allowed size |

Do not return 404 merely because a filter matches zero results. The search collection still exists; the query's result set simply happens to be empty. Distinguish between a nonexistent endpoint or parent resource and a valid query returning zero items.

### Total result counts can be expensive

`Page<T>` typically requires a total element count to populate `totalElements` and `totalPages`. For complex queries or very large tables, counting can be expensive. Consider `Slice<T>` with `SlicedModel<T>` and `SlicedResourcesAssembler` if the client only needs to know whether a next page exists. When changing pagination types, update the representation and metadata to reflect the new semantics accurately.

## Testing search pagination

Tests should verify search behavior, page metadata, and links together. Checking only the number of items in `_embedded` is not enough.

### Testing an endpoint returning PagedModel

~~~java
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
class OrderSearchPaginationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsPagedSearchResultsWithNavigationLinks() throws Exception {
        mockMvc.perform(get("/orders/search")
                .accept(MediaTypes.HAL_JSON)
                .param("status", "PAID")
                .param("page", "0")
                .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._embedded.orders").isArray())
            .andExpect(jsonPath("$.page.size").value(2))
            .andExpect(jsonPath("$.page.number").value(0))
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
~~~

The test assumes test fixtures contain at least one `PAID` order and the collection relation is configured as `orders`. If more than two matches exist, the first page can also contain `next`.

### Verifying filters are preserved in page links

With multi-page data, assert that the `next` href retains the filter and sort:

~~~java
mockMvc.perform(get("/orders/search")
        .accept(MediaTypes.HAL_JSON)
        .param("status", "PAID")
        .param("sort", "createdAt,desc")
        .param("page", "0")
        .param("size", "2"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.next.href").value(
        org.hamcrest.Matchers.allOf(
            org.hamcrest.Matchers.containsString("status=PAID"),
            org.hamcrest.Matchers.containsString("sort=createdAt")
        )));
~~~

In production tests, you can parse `href` into a `URI` and inspect individual query parameters to avoid sensitivity to parameter order or encoding.

### Verifying the search relation

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.href").exists());
~~~

If the API uses a URI template, verify the link is marked `templated` and includes the expected variables according to the media type output:

~~~json
{
  "_links": {
    "search": {
      "href": "/orders/search{?q,status,page,size,sort}",
      "templated": true
    }
  }
}
~~~

Cases to test:

1. The collection resource advertises the `search` relation.
2. The search template includes all filter, `page`, `size`, and `sort` variables.
3. Client template expansion produces the expected request URI.
4. The endpoint applies filters before pagination.
5. Page metadata accurately reflects the current page and total results.
6. `next` and `prev` appear only when the corresponding page exists.
7. Page links preserve filters, sort order, and page size.
8. A new filter starts querying from the first page.
9. An empty collection still returns a valid representation.
10. Page sizes exceeding the limit are handled according to policy.
11. Clients follow `href` instead of constructing URIs manually.
12. The response has a `Content-Type` matching `Accept`.

## Common mistakes

**Advertising a search endpoint without a relation.** Clients must know the concrete URI. Use the `search` relation so clients can discover the operation.

**Confusing the search link with the next link.** The search link starts a query; the `next` link continues the current query on the following page.

**Constructing the next page URL manually.** Follow the server-returned `next` or `prev` relation to avoid coupling to URI structure.

**Dropping filters when building page links.** Preserve the search query state in `self`, `first`, `prev`, `next`, and `last`.

**Changing filters while keeping the old page number.** When search criteria change, restart from the first page of the new result set.

**Using page metadata alone for navigation.** Metadata is useful for display, but links are the server-published navigation instructions.

**Failing to cap page size.** Clients could request excessively large payloads. Define explicit defaults and maximum limits.

**Non-deterministic sorting.** When multiple records share the same sort value, add a unique tie-breaker to reduce duplicate or skipped items between pages.

**Using Page for every collection.** If total counts are unnecessary, consider `Slice` or cursor pagination to avoid costly count queries.

**Returning 404 when search yields no results.** A valid query with no matching items should generally return an empty page.

## Conclusion

Search pagination combines the `search` relation with page navigation links. The search link advertises a URI template so clients can initiate queries with filters, sorting, `page`, and `size`; the endpoint returns a `PagedModel` containing embedded items, page metadata, and relations such as `self`, `first`, `prev`, `next`, and `last`. Spring Data `Pageable` binds pagination parameters, while `PagedResourcesAssembler` converts `Page<T>` into a hypermedia representation.

Preserve filters and sorting in page links, restart from the first page when filters change, enforce page size limits, and use deterministic sorting. Clients should expand the search template and follow server-returned `next`/`prev` links instead of building URLs themselves. Test filtered results, page metadata, relation presence, and query state preservation to ensure consistent result browsing.

References:

- [Spring HATEOAS Reference — Pagination](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.paging).
- [Spring HATEOAS Reference — Links and URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links).
- [Spring Data Commons Reference — Web support and Pageable](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html).
- [Spring Data Commons API — PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html).
- [IANA Link Relations — search](https://www.iana.org/assignments/link-relations/link-relations.xhtml).
