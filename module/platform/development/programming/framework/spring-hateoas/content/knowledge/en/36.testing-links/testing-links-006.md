# Testing pagination links

An endpoint that returns a list of orders can split results across multiple pages. When the client is viewing the first page, the response needs to indicate where the next page is; when on the last page, the client needs to know the previous and first pages. Checking only the HTTP `200` status or the number of items in the response does not prove that navigation links were generated correctly. Testing pagination links must verify page metadata, relations, target URIs, and the ability to follow a link to the next page.

Spring HATEOAS integrates with Spring Data to represent paginated results with `PagedModel` and generate `first`, `prev`, `self`, `next`, and `last` links through `PagedResourcesAssembler`. In HAL, links live inside `_links` and pagination details live inside `page`. MockMvc can verify the response after Spring MVC serializes the model into HAL.

## Pagination contract in HAL

A paginated response has two independent yet complementary parts:

- **Page metadata:** reports the current page number, page size, total element count, and total page count.
- **Pagination links:** provides URIs so clients can navigate to the first, previous, current, next, or last page.

Example of the first page of a collection with five orders and two orders per page:

```json
{
  "_embedded": {
    "orders": [
      { "id": "ord-1042", "status": "PENDING" },
      { "id": "ord-1043", "status": "PAID" }
    ]
  },
  "_links": {
    "self": { "href": "https://api.example.com/api/orders?page=0&size=2" },
    "first": { "href": "https://api.example.com/api/orders?page=0&size=2" },
    "next": { "href": "https://api.example.com/api/orders?page=1&size=2" },
    "last": { "href": "https://api.example.com/api/orders?page=2&size=2" }
  },
  "page": {
    "size": 2,
    "totalElements": 5,
    "totalPages": 3,
    "number": 0
  }
}
```

In this example:

| Element | Meaning |
| --- | --- |
| `_embedded.orders` | Items on the current page. |
| `_links.self` | URI of the currently viewed page, including the current query. |
| `_links.first` | URI of the first page. |
| `_links.prev` | URI of the previous page, if available. |
| `_links.next` | URI of the next page, if available. |
| `_links.last` | URI of the last page. |
| `page.number` | Current page index, typically zero-based with Spring Data. |
| `page.size` | Applied page size. |
| `page.totalElements` | Total number of elements matching the query. |
| `page.totalPages` | Total number of pages for the page size. |

The `prev` relation navigates to the previous page. Do not confuse `next` with the next item in a collection: these relations navigate between pages, whereas an embedded item's self link points to a specific item.

## Creating pagination links with Spring HATEOAS

In a Spring MVC controller using Spring Data, `Pageable` accepts `page`, `size`, and `sort` query parameters. `PagedResourcesAssembler` converts `Page<T>` into `PagedModel<R>` and generates both metadata and page links.

Example item assembler:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        return EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());
    }
}
```

Controller using `PagedResourcesAssembler`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    OrderController(OrderService orderService,
                    OrderModelAssembler orderAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping(path = "/api/orders", produces = MediaTypes.HAL_JSON_VALUE)
    PagedModel<EntityModel<OrderView>> findOrders(
            @RequestParam(name = "status", required = false) OrderStatus status,
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orderService.search(status, pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
```

This example assumes Spring Data web support is configured and `OrderService.search(...)`, `OrderModelAssembler`, and the `OrderView` DTO exist. In Spring Boot, Spring Data web support is typically auto-configured when the required dependencies are on the classpath. In a plain MVC application, you need to register the corresponding argument resolvers.

`PagedResourcesAssembler` uses the current request as the base for generating pagination links. Filters such as `status` and sorting criteria need to be preserved when clients follow `next` or `prev`. Therefore, tests must verify the query context inside `href`, not just check that the relation exists.

## What to test

A strong pagination link test suite verifies at least four aspects:

1. **Representation:** the response has HAL `Content-Type`, `_embedded`, and accurate `page` metadata.
2. **Relations:** `first`, `prev`, `self`, `next`, and `last` appear or are omitted appropriately for the page position.
3. **Target URI:** `page`, `size`, `sort`, and filter queries are preserved properly in `href`.
4. **Traversal:** clients can take `next.href`, send a request to that URI, and receive the right next page.

Do not merely check a raw full URL string. Host, query parameter ordering, or encoding details can vary by environment. Parse the URI and assert each meaningful component.

## Preparing deterministic test data

Suppose a test fixture has five orders matching `status=PENDING`, and requests use `size=2`. Then:

- Page `0` has two items, `totalElements=5`, `totalPages=3`.
- Page `1` has two items.
- Page `2` has one item.

Data must stay deterministic across runs. If multiple orders share the same `createdAt`, add a unique tie-breaker sort key such as `id` so ordering never shifts across pages:

```http
GET /api/orders?status=PENDING&page=0&size=2&sort=createdAt,desc&sort=id,asc
```

Deterministic sorting prevents items from repeating or being skipped when clients move between pages while data is unchanged. Without a fixed ordering, pagination tests can fail intermittently even when links are correct.

## Testing the first page

The first page must have links to the current page, first page, next page, and last page when the collection spans multiple pages. Since there is no prior page, the `prev` relation should be absent under the common contract.

MockMvc example:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "2")
        .param("sort", "createdAt,desc")
        .param("sort", "id,asc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.size").value(2))
    .andExpect(jsonPath("$.page.totalElements").value(5))
    .andExpect(jsonPath("$.page.totalPages").value(3))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.first.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists())
    .andExpect(jsonPath("$._links.prev").doesNotExist());
```

This test assumes the endpoint returns HAL and the fixture has exactly five matching results after filtering. If the API uses a different convention for first/last links or unavailable relations, assert according to the published contract.

## Testing a middle page

A middle page must allow navigating both backward and forward. With three pages, page `1` is the middle page:

```java
mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "1")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.first.href").exists())
    .andExpect(jsonPath("$._links.prev.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists());
```

This test focuses on link topology. If an API has more than three pages, a middle page still must expose `prev` and `next`; avoid hardcoding `last` to a specific page number unless required by the fixture and test contract.

## Testing the last page

The last page has links to go back and to jump to the first page, but no next page:

```java
mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "2")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.number").value(2))
    .andExpect(jsonPath("$.page.totalElements").value(5))
    .andExpect(jsonPath("$._links.first.href").exists())
    .andExpect(jsonPath("$._links.prev.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists())
    .andExpect(jsonPath("$._links.next").doesNotExist());
```

The last page can contain fewer items than `page.size`. In this example, `page.size` remains `2` while `_embedded.orders` has only one item. Do not infer the requested page size from the number of items on the last page.

## Checking query parameters in href

A pagination link is only useful if it keeps the query context. When a request includes filters and sorting, the `next` link must carry those criteria along with the new page number.

Instead of comparing the entire URL as a string, extract `href` and parse its query:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static com.jayway.jsonpath.JsonPath.read;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.util.MultiValueMap;
import org.springframework.web.util.UriComponentsBuilder;

MvcResult result = mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "2")
        .param("sort", "createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

String body = result.getResponse().getContentAsString();
String nextHref = read(body, "$._links.next.href");

MultiValueMap<String, String> query = UriComponentsBuilder
    .fromUri(URI.create(nextHref))
    .build()
    .getQueryParams();

assertThat(query.getFirst("page")).isEqualTo("1");
assertThat(query.getFirst("size")).isEqualTo("2");
assertThat(query.getFirst("status")).isEqualTo("PENDING");
assertThat(query.get("sort")).contains("createdAt,desc");
```

This snippet assumes the API uses Spring Data's default parameter names (`page`, `size`, `sort`) and the `status` filter. If the application renames parameters via a custom resolver, assert the configured public names.

Query parameters may be encoded in the URI. `UriComponentsBuilder` reads the parsed query; avoid comparing raw strings like `?page=1&size=2&sort=createdAt,desc` because parameter order or comma encoding may differ while the URIs remain equivalent.

You can use a small helper to inspect the page number of each relation:

```java
private static int pageNumber(String href) {
    String value = UriComponentsBuilder.fromUriString(href)
        .build()
        .getQueryParams()
        .getFirst("page");
    return Integer.parseInt(value);
}
```

After parsing the response body as JSON, verify the targets of the links:

```java
String firstHref = read(body, "$._links.first.href");
String selfHref = read(body, "$._links.self.href");
String nextHref = read(body, "$._links.next.href");
String lastHref = read(body, "$._links.last.href");

assertThat(pageNumber(firstHref)).isZero();
assertThat(pageNumber(selfHref)).isZero();
assertThat(pageNumber(nextHref)).isEqualTo(1);
assertThat(pageNumber(lastHref)).isEqualTo(2);
```

This example uses a three-page fixture and the first-page response. For the middle page, verify `prev` is page `0` and `next` is page `2`; for the last page, verify `prev` is page `1` and `last` is page `2`.

## Following the next link to the next page

A stronger test takes `next.href` from the first response, sends a request to that URI, and inspects the page metadata of the new response. This proves the link genuinely navigates to the next page.

```java
import static com.jayway.jsonpath.JsonPath.read;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;

MvcResult firstPage = mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

String nextHref = read(
    firstPage.getResponse().getContentAsString(), "$._links.next.href");

mockMvc.perform(get(URI.create(nextHref)).accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$._links.prev.href").exists());
```

MockMvc accepts the target URI taken directly from the response. If the test environment uses a different host or an absolute URI incompatible with the mock servlet context, parse the `URI` and use `get(uri.getRawPath()).queryParams(...)`; what matters is taking query values from the advertised link itself rather than reconstructing the page number from test assumptions.

## Verifying the self link preserves the current query

`self.href` must represent the current page with the active filters, sort, and page size. For example, for request `status=PENDING&page=1&size=2`, the self link must retain those parameters.

Testing `self` separately catches bugs where the server builds `next` properly while `self` drops filters, or vice versa. You can reuse the same `UriComponentsBuilder` query parsing helper for both relations.

## Testing single-page and empty collections

When the total element count is less than or equal to the page size, there is no previous or next page. For example, one page with three items and `size=5`:

- `page.number` equals `0`.
- `page.totalElements` equals `3`.
- `page.totalPages` equals `1`.
- `self` points to the current page.
- `next` and `prev` do not appear if that is the API convention.

For empty results, tests must confirm `_embedded` is empty or omits the collection relation according to the chosen serializer, metadata reports total elements as `0`, and links follow API policy. Do not assume every Spring Data/Spring HATEOAS version emits identical first/last links for zero pages; lock down the desired behavior in the contract and test that exact behavior.

## Testing out-of-range page indexes

A request may ask for a `page` past the last page. Spring Data typically returns an empty page for out-of-range indexes, though an API may choose to normalize to the last page or return an error per its own policy.

Decide on and test one clear behavior:

- Return an empty page with metadata reflecting the request, or
- Redirect/normalize to the last page, or
- Reject the request with a documented status code and error representation.

If returning an empty page, verify that `self`, `last`, and metadata do not trap clients in a loop. If normalizing the page, the response body and `self.href` must agree on the actual page number. Do not let the body report page `8` while the self link points to page `2` without an explicit rule explaining why.

## Testing deterministic sorting and multiple sort values

Spring Data allows repeating the `sort` parameter:

```http
GET /api/orders?page=0&size=2&sort=createdAt,desc&sort=id,asc
```

Pagination links must preserve the full sort order. Tests should parse the query and assert the list of sort values rather than merely checking that a string contains `sort=`.

At the same time, the server must allowlist supported sort properties. Never let clients pass arbitrary column names to build dynamic SQL or JPQL. Sort link tests should be paired with validation tests for invalid fields.

## Testing filters preserved across pages

If a collection is filtered by status, customer, or date, page links must continue querying the same result set. For example:

```http
GET /api/orders?status=PENDING&customerId=cus-73&page=0&size=2
```

The `next` link must preserve `status=PENDING` and `customerId=cus-73`. If a filter is lost, the next page can return orders outside the original result set even when the page number is right.

Test at least one single filter, multiple combined filters, and filters containing characters that require encoding. If the API supports repeated parameters, verify all values are preserved in `href`.

## Pagination links with custom parameters

An application may configure a page parameter name other than `page`, a size parameter name other than `size`, or a custom resolver. In that case, tests must assert the exact parameter names in the published links.

For example, if the API publishes `offset` and `limit`, do not merely check `page` and `size`. Contract tests should reflect the exact convention seen by clients rather than depending on Java variable names or framework defaults.

If a controller uses `@PageableDefault`, also test requests where the client omits page/size to verify the defaults are applied and `self.href` reflects the actual page size.

## Resilient verification of relations and URIs

The `first`, `prev`, `self`, `next`, and `last` relations describe page positions. Do not assert that the host is always `localhost` or that query parameters always appear in one fixed order. Those details can change across local, staging, reverse proxy, and production environments.

Verify instead:

- Whether relations are present or absent based on page position.
- That the path points to the right collection endpoint.
- That the `page` query parameter points to the expected page number.
- That `size`, `sort`, and filters are preserved.
- That the link can be followed and returns the expected page metadata.

If the application uses CURIEs for custom relations, verify the CURIE declaration and relation keys per the HAL configuration; standard pagination relations are typically serialized directly.

## Security and data inside pagination links

Pagination links can retain query parameters from the current request. Therefore, never place access tokens, passwords, secrets, or sensitive data in query strings. URIs frequently appear in access logs, proxy logs, tracing, and browser history.

Tests should ensure:

- Links do not leak tokens or secrets.
- Filters do not bypass tenant scope or authorization.
- Sort fields are restricted to an allowlist.
- `size` has a maximum cap to prevent oversized payloads.
- Cache keys account for filters, sort, page, and user scope when responses depend on permissions.
- The endpoint enforces authorization on every page request rather than relying on the client having received a link previously.

Links are not an authorization mechanism. Clients can modify page, size, or filters manually; the server must validate and authorize every incoming request.

## Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Checking only status `200` | Misses missing or broken pagination links. | Verify page metadata and each relation. |
| Checking only that `next` exists | Misses links carrying wrong page/filter/sort values. | Parse `href` and assert query values. |
| Comparing full URLs as strings | Tests break when host, encoding, or query order changes. | Parse the URI and check path and query. |
| Not testing first/middle/last pages | Misses boundary bugs like `prev` on page 0 or `next` on the last page. | Write tests for each page position. |
| Test data without deterministic sorting | Items can duplicate or disappear across pages. | Use a unique secondary sort key and deterministic fixtures. |
| Filters lost on the next page | Results mix with unrelated data. | Verify filters are preserved in `next` and `prev` hrefs. |
| Assuming the last page is always full | Tests fail when remaining items are fewer than page size. | Distinguish page size from actual item count. |
| Not defining empty/out-of-range behavior | Clients do not know how to stop or navigate. | Document policy and write matching tests. |
| Putting secrets in query strings | Secrets can leak into logs and browser history. | Use auth headers and keep secrets out of hrefs. |
| Trusting links instead of authorization | Direct requests can bypass security expectations. | Validate and authorize every page request on the server. |

## Takeaways

- A paginated response consists of page metadata and navigation links.
- HAL typically places metadata in `page`, links in `_links`, and items in `_embedded`.
- Use `PagedModel` and `PagedResourcesAssembler` to build paginated responses with Spring HATEOAS/Spring Data.
- Test `first`, `prev`, `self`, `next`, and `last` on first, middle, and last pages.
- Verify `page.number`, `page.size`, `page.totalElements`, and `page.totalPages`.
- Parse `href` to assert page, size, sort, and filters; avoid raw URL string comparisons.
- Follow `next.href` in integration tests to verify the link navigates to the right page.
- Test single-page, empty, and out-of-range page indexes per the chosen contract.
- Use deterministic sorting to avoid duplicated or skipped items across pages.
- Secure endpoints, cap page size/sort fields, and keep secrets out of query strings.

## References

- [Spring HATEOAS Reference Documentation – Pagination](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paging)
- [Spring HATEOAS API – PagedModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
- [Spring Data Commons API – PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring Data Web Support – Pageable and Sort](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [Spring Framework Reference – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [HAL Specification](https://stateless.group/hal_specification.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
