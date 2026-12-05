# Pagination Links

An API returning a large list typically splits data into multiple pages to reduce response size and query cost. When using Spring HATEOAS, responses can publish `first`, `prev`, `self`, `next`, and `last` links so clients can navigate between pages. Clients simply follow the `href` returned by the server without calculating page numbers or assembling query parameters themselves.

Spring Data provides `Page<T>` to represent a page of data along with total elements and total page counts. Spring HATEOAS provides `PagedModel<T>` to represent the content, pagination metadata, and navigation links. `PagedResourcesAssembler<T>` converts `Page<T>` into `PagedModel` and generates links based on the current request and `Pageable` configuration.

This lesson belongs to the **Pagination** chapter in the **SPRING_HATEOAS** module and focuses on how to create and use pagination links, the roles of `PagedModel`, `PageMetadata`, and `PagedResourcesAssembler`, how to preserve filters/sorting during navigation, and how clients follow links to fetch the next page.

After this lesson, you will be able to:

- Explain why paginated APIs should publish hypermedia links.
- Distinguish `Page`, `Slice`, `PagedModel`, and `SlicedModel`.
- Generate `first`, `prev`, `self`, `next`, and `last` links using `PagedResourcesAssembler`.
- Customize the assembler to use a custom self link and control `first`/`last` links.
- Understand `size`, `number`, `totalElements`, and `totalPages` metadata.
- Preserve query parameters, sorting, and filters across page transitions.
- Write clients that follow `next.href` instead of constructing URLs manually.
- Test pagination links, first page, last page, and empty collections.

## 1. Why Are Pagination Links Needed?

Suppose an API has 2,500 orders. Returning all data in a single response forces the server to read and serialize many records, while the client must download, parse, and hold a large payload. Pagination bounds the number of elements in each response.

A request might look like:

```http
GET /orders?page=0&size=20&sort=createdAt,desc
Accept: application/hal+json
```

The response can include 20 orders, page metadata, and navigation links. The example below shows a `self` link exposed by the application along with pagination links:

```json
{
  "_embedded": {
    "orders": [
      { "id": 42, "status": "PENDING" },
      { "id": 41, "status": "PAID" }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/orders?page=0&size=20&sort=createdAt,desc"
    },
    "next": {
      "href": "https://api.example.com/orders?page=1&size=20&sort=createdAt,desc"
    },
    "last": {
      "href": "https://api.example.com/orders?page=124&size=20&sort=createdAt,desc"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 2500,
    "totalPages": 125,
    "number": 0
  }
}
```

This is an illustrative HAL-structured response; the example assumes the application enabled `setForceFirstAndLastRels(true)` to include `last` on the first page and explicitly published `self`. Actual links depend on page state and application configuration. The first page has no `prev`; the last page has no `next`. Clients do not need to infer the last page URL from `totalPages`; if the server provides the `last` relation, simply follow that link.

Pagination links provide three benefits:

- **Decouple clients from pagination rules:** clients do not need to know query parameter names, whether page indexes start at 0 or 1, or how sorting is encoded.
- **Preserve query context:** the server can generate subsequent links with the current filters, sorting, and parameters.
- **Support API evolution:** the server can change routes or parameter representations while clients keep navigating via links.

## 2. Page, Slice, and PagedModel

These types serve different roles:

| Type | Package | Role |
|---|---|---|
| `Page<T>` | `org.springframework.data.domain` | Paginated query result with content, current page number, and total element/page info. |
| `Slice<T>` | `org.springframework.data.domain` | A slice of data indicating whether a previous/next page exists; does not require total elements or total pages. |
| `PagedModel<T>` | `org.springframework.hateoas` | Representation model holding content, page metadata, and hypermedia links. |
| `SlicedModel<T>` | `org.springframework.hateoas` | Representation model for `Slice`, focused on metadata and previous/next navigation. |

`Page<T>` usually requires a count query to determine `totalElements` and `totalPages`. `Slice<T>` can avoid the count query if the application only needs to know whether more data follows. Therefore, `Page` fits when the UI needs total page counts or a `last` link; `Slice` fits when only a next/load-more button is needed.

`PagedModel` is not a repository result. It is Spring HATEOAS's HTTP representation class, which can wrap `EntityModel<T>` or another representation type. `PagedResourcesAssembler` converts `Page` into `PagedModel` and attaches the appropriate links.

## 3. PageMetadata Describes the Current Page

`PagedModel` includes `PageMetadata` to describe the size and position of the page:

| JSON Property | Meaning |
|---|---|
| `size` | Maximum number of elements requested per page. |
| `number` | Current page index, starting at 0 by default. |
| `totalElements` | Total number of elements matching the query. |
| `totalPages` | Total number of pages at the current page size. |

Example metadata:

```json
{
  "page": {
    "size": 20,
    "number": 2,
    "totalElements": 2500,
    "totalPages": 125
  }
}
```

Metadata lets clients display text like "page 3 of 125" or "2,500 results". However, metadata does not replace links. When the server changes page numbering or routes, clients should use published links for navigation.

`number` in metadata is zero-based according to default `Page`/`Pageable`: `0` is the first page. If the application configures 1-based page indexing for HTTP requests, distinguish the query parameter value from how the `Page` object's metadata is constructed. Check your application's actual contract and avoid manually adding or subtracting 1 on the client.

## 4. Relations Used in Pagination

Common relations for page navigation:

| Relation | Meaning | Typically Appears When |
|---|---|---|
| `first` | First page | There is a first page to navigate to; may depend on assembler configuration. |
| `prev` | Page immediately before the current page | Current page is not the first page. |
| `self` | Current page | Application may expose it explicitly; do not assume the assembler always adds this relation. |
| `next` | Page immediately after the current page | Current page is not yet the last page. |
| `last` | Last page | There is a last page to navigate to; may depend on assembler configuration. |

For example, a middle page might contain:

```json
{
  "_links": {
    "first": { "href": "/orders?page=0&size=20" },
    "prev": { "href": "/orders?page=1&size=20" },
    "self": { "href": "/orders?page=2&size=20" },
    "next": { "href": "/orders?page=3&size=20" },
    "last": { "href": "/orders?page=9&size=20" }
  }
}
```

`first`, `prev`, `self`, `next`, and `last` are relation keys under `_links`. Each `href` is a URI for the client to call. `PagedResourcesAssembler` focuses on generating `prev`/`next` pagination links and optionally `first`/`last`; if the contract requires `self`, ensure the representation includes that relation. Do not place these links as top-level properties like `nextPageUrl` when designing responses in HAL.

## 5. Using PagedResourcesAssembler in a Controller

With Spring Data, the standard pattern is to accept `Pageable` and `PagedResourcesAssembler<T>` as controller parameters. Spring Data Web supplies these objects via argument resolvers; in Spring Boot, configuration is typically auto-enabled when the appropriate starter is used.

In a Spring MVC application without Spring Boot auto-configuration, enable web support with `@EnableSpringDataWebSupport`. When Spring HATEOAS is on the classpath, this configuration detects and registers HATEOAS integration components, including the resolver that assists with building pagination URIs.

Example repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<Order, Long> {
}
```

The controller can convert `Page<Order>` into `PagedModel<EntityModel<OrderResponse>>`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository repository;
    private final OrderModelAssembler orderAssembler;

    OrderController(OrderRepository repository, OrderModelAssembler orderAssembler) {
        this.repository = repository;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderResponse>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = repository.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
```

`OrderModelAssembler` is a `RepresentationModelAssembler<Order, EntityModel<OrderResponse>>` responsible for converting each entity into an order representation. `PagedResourcesAssembler` handles the outer wrapper: page content, `PageMetadata`, and pagination links.

When `toModel(page, orderAssembler)` is called, the assembler uses the current request URI and `Pageable` configuration to generate links. Query parameters are preserved according to the current request, including page, size, sort, and any filters already present in the URI.

## 6. Which Links Does PagedResourcesAssembler Generate?

`PagedResourcesAssembler` has commonly used `toModel` overloads:

| Method | Purpose |
|---|---|
| `toModel(page)` | Creates `PagedModel<EntityModel<T>>`, wrapping each element in `EntityModel`. |
| `toModel(page, assembler)` | Uses `RepresentationModelAssembler<T, R>` to build the representation for each element. |
| `toModel(page, selfLink)` | Uses the provided self link as the base URI to generate pagination links. |
| `toModel(page, assembler, selfLink)` | Combines a custom item assembler with a custom self link. |
| `toEmptyModel(page, type)` | Creates an empty page model carrying embedded resource type information. |

For a multi-page `Page`, `PagedResourcesAssembler` can generate `prev` and `next` based on page state. By default, `first` and `last` links appear only alongside `prev` and `next`; this behavior can be changed via `setForceFirstAndLastRels(true)`.

To enable `first` and `last`, call `setForceFirstAndLastRels(true)` on the application-managed `PagedResourcesAssembler` instance during configuration. This is an assembler option, not a query parameter. When instantiating an assembler manually, pass the same `HateoasPageableHandlerMethodArgumentResolver` that parses `Pageable`; do not create a differently configured resolver, or the two sides may emit and parse query parameters inconsistently. How the bean is registered depends on your application's Spring Data Web configuration and version.

## 7. Using a Custom Self Link as the Pagination Base

By default, the assembler uses the current request's URI to build links. If the paged response should use a different endpoint as its base, pass a self link to `toModel`:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link pageSelfLink = Link.of("https://api.example.com/public/orders")
        .withSelfRel();

PagedModel<EntityModel<OrderResponse>> model =
        pagedAssembler.toModel(page, orderAssembler, pageSelfLink);

if (!model.hasLink(IanaLinkRelations.SELF)) {
    model.add(pageSelfLink);
}

return model;
```

`first`, `prev`, `next`, and `last` links will be built from that base URI. `selfLink` acts as the base URI for computing pagination links; if the response should include a `self` relation, the snippet checks and adds it when the assembler has not already done so. This is useful when the public endpoint differs from the internal request URI, or when the representation is produced from a dedicated canonical route.

The self link must include filters and sorting relevant to the result set. Passing a URI missing required query parameters can cause pagination links to drop query context. Verify the resulting URIs rather than just checking that the relation exists.

Do not hard-code production hosts in shared assemblers. If a different base URI is needed, obtain it from configuration or forwarded-header handling configured properly for your reverse proxy.

## 8. Preserving Filters and Sorting Across Pages

A request can include multiple parameters beyond `page` and `size`:

```http
GET /orders?page=2&size=20&sort=createdAt,desc&status=PAID&customerId=7
```

When generating the `next` link, clients expect the server to retain `sort`, `status`, and `customerId` so the next page belongs to the same result set. `PagedResourcesAssembler` uses the current request URI as the base and the pageable resolver configuration to build the corresponding pagination parameters.

The controller must accept and apply filters to the actual query. Example:

```java
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping
PagedModel<EntityModel<OrderResponse>> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) Long customerId,
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.search(status, customerId, pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

Here the service must use `status` and `customerId` when querying. Preserving query parameters in `href` does not automatically cause the repository to filter; the controller/service must understand and execute those parameters.

Testing `next.href` should assert that filters and sorting remain intact. If clients construct URLs manually from a new page index, it is easy to drop a parameter and switch to a different result set.

## 9. Pageable Configuration and Query Parameter Formatting

By default, Spring Data Web typically uses `page`, `size`, and `sort` to receive pagination parameters:

```text
/orders?page=0&size=20&sort=createdAt,desc
```

`PageableHandlerMethodArgumentResolver` converts these parameters into `Pageable`. `PagedResourcesAssembler` uses the same resolver mechanism to build links that can be resolved on the next request. If the application renames parameters, changes page numbering, or caps page sizes, ensure the resolver accepting requests and the assembler generating links share the exact same configuration.

Example setting defaults for an endpoint:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;

@GetMapping
PagedModel<EntityModel<OrderResponse>> all(
        @PageableDefault(size = 30, sort = "createdAt") Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = repository.findAll(pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

`@PageableDefault` sets default values when the client omits parameters; it does not force the client to always use that page size. Configure page size limits on the resolver to prevent requests asking for excessive sizes.

If customizing pagination parameters globally, use the Spring Data Web configuration mechanism for your project's version. Do not simply rename query parameters in a controller or manually rewrite `href` strings after the assembler builds links, as that easily causes links to mismatch how the server parses requests.

## 10. Links on First, Middle, and Last Pages

Links depend on the state of the `Page`:

| State | Typical Links |
|---|---|
| First page, more pages exist | `next`; `first`/`last` depending on config; `self` if published by the app. |
| Middle page | `prev`, `next`; `first`/`last` per config; `self` if published by the app. |
| Last page | `prev`; `first`/`last` per config; `self` if published by the app. |
| Single page only | `first`/`last` may be enabled per config; `self` if published by the app. |
| No elements | Metadata reflects an empty page; links depend on page state and config. |

Do not assume a response always includes all five relations. For example, `next` is absent on the last page and `prev` is absent on the first page. Clients should check whether a link exists before rendering navigation buttons.

If `setForceFirstAndLastRels(true)` is enabled, the assembler can emit `first` and `last` even when the current page lacks `prev` or `next`. That is a contract choice; clients should still handle missing relations gracefully.

## 11. Client Navigation Using href

Clients should look up the `next` relation in `_links` and follow its `href`. JavaScript example:

```javascript
async function loadNextPage(document) {
  const nextHref = document?._links?.next?.href;

  if (!nextHref) {
    return null;
  }

  const response = await fetch(nextHref, {
    headers: { Accept: "application/hal+json" }
  });

  if (!response.ok) {
    throw new Error(`Failed to load next page: HTTP ${response.status}`);
  }

  return response.json();
}
```

The client does not need to know how much `page` increments, what pagination parameters are named, or whether the server uses offset pagination. If the `next` link is absent, there is no next page according to the current representation.

For a "Previous page" button, use the `prev` relation; to go to the start of the list, use `first`; to jump to the end, use `last`. For a load-more interface, only `next` is needed, and the client can keep following the new link in each subsequent response.

Clients should also preserve required headers when following links, such as `Accept`, authorization, or correlation IDs. Never forward credentials automatically to another origin if a link points outside a trusted domain.

## 12. Slice and SlicedModel When Total Pages Are Unneeded

If you only need to know whether more data follows, using `Slice<T>` instead of `Page<T>` can avoid count query overhead. Spring HATEOAS provides `SlicedResourcesAssembler<T>` to convert `Slice<T>` into `SlicedModel`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.web.SlicedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.SlicedModel;

@GetMapping("/recent")
SlicedModel<EntityModel<OrderResponse>> recent(
        Pageable pageable,
        SlicedResourcesAssembler<Order> slicedAssembler) {

    Slice<Order> slice = orderService.findRecent(pageable);
    return slicedAssembler.toModel(slice, orderAssembler);
}
```

`SlicedModel` can supply `prev` and `next` links based on `Slice` capabilities. Because `Slice` does not have `totalElements` or `totalPages`, clients should not display total page counts or a "go to last page" button if the server does not provide that information.

Choose `Page` when total result counts are an important part of the experience and count cost is acceptable. Choose `Slice` when the UI only needs sequential navigation and wants to avoid querying total record counts.

## 13. Manual Pagination with PagedModel

If data does not come from a Spring Data `Page`, you can construct `PagedModel` directly. Example:

```java
import java.util.List;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;

List<EntityModel<OrderResponse>> content = orders.stream()
        .map(orderAssembler::toModel)
        .toList();

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        pageSize,
        pageNumber,
        totalElements,
        totalPages
);

PagedModel<EntityModel<OrderResponse>> model = PagedModel.of(content, metadata);
```

After creating metadata, manually add the appropriate navigation links:

```java
model.add(Link.of("/orders?page=0&size=20").withRel("first"));
model.add(Link.of("/orders?page=2&size=20").withRel("prev"));
model.add(Link.of("/orders?page=3&size=20").withRel("next"));
model.add(Link.of("/orders?page=9&size=20").withRel("last"));
```

This only illustrates the `PagedModel.of` API; the application must compute links accurately based on page state, filters, sorting, base URI, and page numbering configuration. For Spring Data results, prefer `PagedResourcesAssembler` to avoid reimplementing these rules.

## 14. Distinguishing PagedModel in Spring HATEOAS vs. Spring Data

There are two `PagedModel` classes with the same name but in different packages with different purposes:

| Type | Package | Characteristics |
|---|---|---|
| Hypermedia `PagedModel` | `org.springframework.hateoas.PagedModel` | Representation model carrying metadata and optional hypermedia links. |
| Simplified `PagedModel` | `org.springframework.data.web.PagedModel` | DTO wrapper for `Page`, mainly exposing content and page metadata without built-in HATEOAS navigation links. |

When the goal is pagination links like `first`, `prev`, `next`, and `last`, use `org.springframework.hateoas.PagedModel` with `PagedResourcesAssembler`. Avoid accidentally importing `org.springframework.data.web.PagedModel` just because the class names match.

## 15. Testing Pagination Links

Tests should verify content, metadata, relations, and query parameters. MockMvc example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPaginationLinksTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void firstPageContainsNextLinkAndKeepsFilterAndSort() throws Exception {
        mockMvc.perform(get("/orders")
                        .param("page", "0")
                        .param("size", "20")
                        .param("sort", "createdAt,desc")
                        .param("status", "PAID")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href", containsString("page=0")))
                .andExpect(jsonPath("$._links.next.href", containsString("page=1")))
                .andExpect(jsonPath("$._links.next.href", containsString("size=20")))
                .andExpect(jsonPath("$._links.next.href", containsString("status=PAID")))
                .andExpect(jsonPath("$._links.next.href", containsString("sort=createdAt")));
    }
}
```

This example assumes the endpoint returns HAL JSON, the test fixture has more than one page, and the `status` filter is applied in the service. When testing URLs, assert the expected query parameters rather than coupling to host or port.

Add tests for:

- First page has no `prev`.
- Last page has no `next`.
- Middle page has both `prev` and `next`.
- `first`/`last` according to `setForceFirstAndLastRels` configuration.
- Empty collections and single-page datasets.
- Filters, sorting, and page size preserved in `href` values.
- `Slice` exposes only appropriate navigation capabilities.
- Clients do not call a `next` link when the relation does not exist.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning `Page<T>` directly and expecting HAL links | Response may just be a page DTO structure or have unstable serialization. | Use `PagedResourcesAssembler` to build `org.springframework.hateoas.PagedModel`. |
| Incrementing `page` manually in the client | Can drop filters, sorting, or use wrong parameter names. | Follow `next.href` returned by the server. |
| Assuming first/prev/next/last are always present | Client fails on the first page, last page, or single-page datasets. | Check each relation before rendering buttons. |
| Forgetting to apply filters in the service | Links keep filters while page data is unfiltered. | Controller/service must enforce all filters. |
| Using a resolver configured differently from the assembler | Generated links are not parsed correctly by the request resolver. | Share the same `Pageable` resolver configuration. |
| Using `Page` when total page counts are unnecessary | Triggers unnecessary count queries. | Consider `Slice` and `SlicedResourcesAssembler`. |
| Importing Spring Data's `PagedModel` by mistake | Response lacks pagination links. | Import `org.springframework.hateoas.PagedModel`. |
| Hard-coding base URI or query strings | Broken links in other environments or lost query context. | Use the request URI, forwarded headers, or a configured self link. |
| Not capping page size | Clients can request huge payloads. | Configure page size limits in the resolver/service. |

## 17. Workflow for Designing Pagination Links

When building a paginated endpoint with Spring HATEOAS, follow these steps:

1. Choose `Page<T>` if total page counts are needed or `Slice<T>` if only knowing whether more data remains is sufficient.
2. Accept `Pageable` from Spring Data Web and execute the query with page, size, sort, and filters.
3. Create an item assembler if per-element DTOs and links are needed.
4. Use `PagedResourcesAssembler.toModel(page, itemAssembler)` to build `PagedModel`.
5. If a custom base URI is needed, pass a self link to the `toModel` overload.
6. Configure `first` and `last` according to client needs; never assume every relation is always present.
7. Ensure query parameters and pageable resolver configuration stay consistent.
8. Instruct clients to follow `next`, `prev`, `first`, or `last` relations instead of assembling URLs themselves.
9. Test first, middle, last, and empty pages, plus filters and sorting, in HAL responses.

Pagination links turn pagination into a hypermedia navigation flow. When the server publishes accurate relations and `href` values for each page state, clients can keep querying independently of how the server numbers pages, names parameters, or structures routes.

## References

- [Spring Data – Hypermedia Support for Page and Slice](https://docs.spring.io/spring-data/rest/reference/data-commons/repositories/core-extensions.html)
- [Spring Data – PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring HATEOAS – PagedModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
- [Spring Data – PageableHandlerMethodArgumentResolver API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableHandlerMethodArgumentResolver.html)
