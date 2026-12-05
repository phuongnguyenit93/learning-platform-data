# Page Size Limits in Spring HATEOAS

Pagination lets an API return a subset of data in each response instead of loading an entire collection. However, if clients are free to request excessively large page sizes, a single request can force the database to scan many records, cause the application to build huge representations, and require Jackson to serialize massive JSON payloads. Therefore, an API should define both a default page size and a maximum page size accepted by the server.

In Spring Data Web, the `Pageable` parameter is resolved from query parameters such as `page` and `size`. Spring Data provides `defaultPageSize` and `maxPageSize` configuration options to set the default and cap the accepted size. Spring HATEOAS uses the resulting `Page` to build `PagedModel`, page metadata, and navigation links. When limits are enforced upfront, metadata and links reflect the effective page size processed by the server.

## 1. What Is Page Size?

Page size (`size`) is the maximum number of elements a client requests in one page. For example:

```http
GET /orders?page=0&size=20
```

This request asks for the first page with up to 20 orders. `page` is typically zero-indexed; `size` defines the maximum number of elements in a page.

Page size is neither the total number of records in the collection nor the exact number of items guaranteed to appear in every response. If the last page only has 3 orders remaining, the response contains 3 items while the page size can still be 20.

| Concept | Example | Meaning |
| --- | ---: | --- |
| `page` | `2` | Zero-based index of the third page. |
| `size` | `20` | Up to 20 items in one page. |
| Actual item count | `7` | Number of elements actually present in the current page. |
| `totalElements` | `47` | Total number of elements matching the query. |
| `totalPages` | `3` | Total number of pages given the page size and results. |

## 2. Why Limit Page Size?

If an API permits `size=1000000`, a single request can ask for far too much data. This increases costs across multiple layers:

- The database must read, sort, and return more records.
- The application must hold many objects in memory while mapping to DTOs and representation models.
- The assembler builds links for every item.
- Jackson must serialize a much larger payload.
- The network transmits a large response, increasing latency and bandwidth usage.
- A buggy or malicious client sending huge requests can exhaust resources.

Capping page size is a resource-control measure. It does not replace database indexes, query timeouts, sort/filter controls, or rate limiting, but it blocks one major source of load right at the HTTP boundary.

## 3. Distinguishing Default Page Size and Maximum Page Size

These two settings serve different purposes:

| Setting | Role | Example |
| --- | --- | --- |
| Default page size | Size used when the client omits the `size` parameter. | `20` |
| Maximum page size | Upper ceiling permitted by the server when the client requests a larger size. | `100` |

Suppose the server configures a default of 20 and a maximum of 100:

| Request | Processed Size |
| --- | ---: |
| Missing `size` | 20 |
| `size=10` | 10 |
| `size=100` | 100 |
| `size=5000` | Capped at 100 |

Spring Data Web may normalize or cap input values when constructing `Pageable`. Test the actual behavior of your application's version and configuration, especially for `size=0`, negative numbers, or invalid values.

## 4. Configuring in Spring Boot with application.yml

In a Spring Boot application with Spring Data Web, you can configure default and maximum sizes in `application.yml`:

```yaml
spring:
  data:
    web:
      pageable:
        default-page-size: 20
        max-page-size: 100
```

In this example:

- Requests omitting `size` use the default size of 20.
- Requests passing `size` greater than 100 are capped at 100 by the resolver.
- Requests passing `size` below the limit are processed with the client's requested value, if valid.

Setting the limit on the resolver ensures every controller accepting `Pageable` follows a shared policy. This is useful when an API has multiple paginated endpoints that need a consistent ceiling.

Property names and behavior may vary by Spring Boot/Spring Data version. If the application does not use Boot auto-configuration, configure the resolver in Java according to Spring Data Web conventions.

## 5. Configuring with PageableHandlerMethodArgumentResolverCustomizer

When Java configuration is needed, Spring Data Web provides `PageableHandlerMethodArgumentResolverCustomizer` to customize the resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
class PaginationConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableCustomizer() {
        return resolver -> {
            resolver.setFallbackPageable(PageRequest.of(0, 20));
            resolver.setMaxPageSize(100);
        };
    }
}
```

`setFallbackPageable(...)` defines the `Pageable` used when a request does not supply valid pagination details. `setMaxPageSize(100)` sets the upper ceiling for page sizes accepted by the resolver.

Choose either properties or a customizer based on your needs. Avoid configuring the same policy in multiple places unnecessarily; if multiple configuration sources exist, verify precedence and the final behavior in integration tests.

## 6. @PageableDefault Only Sets Defaults

You can place `@PageableDefault` on a controller parameter to set an endpoint's default page size:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(
        @PageableDefault(size = 20, sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
```

This annotation applies when the request does not specify the corresponding values. It is not a maximum limit. If a client sends `?size=5000`, the cap must still be enforced by `PageableHandlerMethodArgumentResolver` or checked separately in the application layer.

This is a critical distinction: `@PageableDefault(size = 20)` does not protect an endpoint from requests with huge page sizes. Use `max-page-size` or `setMaxPageSize(...)` to enforce the ceiling.

## 7. Using Pageable with Repositories and PagedResourcesAssembler

Controllers should accept `Pageable`, pass it down to the service/repository, and convert the `Page<T>` result into `PagedModel<T>` via `PagedResourcesAssembler`.

Repository:

```java
interface OrderRepository extends JpaRepository<Order, UUID> {
    Page<Order> findByStatus(OrderStatus status, Pageable pageable);
}
```

Service:

```java
@Service
class OrderService {

    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    Page<Order> findByStatus(OrderStatus status, Pageable pageable) {
        return repository.findByStatus(status, pageable);
    }
}
```

Controller:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(
        @RequestParam(required = false) OrderStatus status,
        @PageableDefault(size = 20) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = status == null
            ? orderService.findAll(pageable)
            : orderService.findByStatus(status, pageable);

    return pagedAssembler.toModel(page, assembler);
}
```

The resolver already applies the default and maximum page size before `Pageable` reaches the controller. The repository receives the normalized page request, so the database is never asked to return more items than the configured cap.

This example assumes the service provides both `findAll(Pageable)` and `findByStatus(...)`. When an API supports filters, pagination links must preserve filter criteria so clients do not accidentally drift into a different result set.

## 8. How Is Page Size Reflected in PagedModel?

When `PagedResourcesAssembler` converts `Page<T>` into `PagedModel<T>`, page metadata is derived from the page result. The `page.size` field reflects the size of the executed page; `self`, `next`, `prev`, `first`, and `last` links are generated from the pagination info and request.

Illustrative HAL JSON example:

```json
{
  "_embedded": {
    "orders": []
  },
  "_links": {
    "self": { "href": "/orders?page=0&size=100" },
    "next": { "href": "/orders?page=1&size=100" }
  },
  "page": {
    "size": 100,
    "number": 0,
    "totalElements": 240,
    "totalPages": 3
  }
}
```

This is a structural example; an actual collection contains items and links depending on the current page. If a client sends `size=5000` while the server caps it at 100, the response and pagination links must reflect the effective page size. Clients should follow the `next` link instead of building URIs themselves.

## 9. Capping Page Size in the Service Layer to Protect Multiple Callers

The resolver protects requests passing through Spring MVC argument resolution. However, a service can be invoked from schedulers, message listeners, batch jobs, or other components outside controllers. If every caller must obey the same limit, enforce the policy in the service layer or in a shared `Pageable` factory.

Example helper for a paged `Pageable`:

```java
Pageable limitPageSize(Pageable requested, int maximum) {
    if (requested.isUnpaged()) {
        return PageRequest.of(0, maximum, requested.getSort());
    }

    int effectiveSize = Math.min(requested.getPageSize(), maximum);
    return PageRequest.of(
            requested.getPageNumber(),
            effectiveSize,
            requested.getSort()
    );
}
```

This helper illustrates an application-layer policy; decide clearly how `Pageable.unpaged()` should be handled in your domain. Some systems should reject unpaged requests rather than silently converting them to the first page. Never silently alter semantics if the caller expects the full result set.

When the resolver already bounds sizes for HTTP requests, a service guard serves as an extra layer of protection for non-HTTP callers. Avoid duplicating the same constant in multiple places; store the limit in configuration or a shared policy so values do not drift.

## 10. Global Limits vs. Per-Endpoint Limits

`max-page-size` on the resolver is normally a global limit for `Pageable` parameters handled by that resolver. Some endpoints may need lower limits due to heavy payloads or expensive queries.

Examples:

| Endpoint | Default | Appropriate Maximum in Example |
| --- | ---: | ---: |
| `GET /orders` | 20 | 100 |
| `GET /orders/{id}/events` | 10 | 50 |
| `GET /audit-logs` | 25 | 100 |
| `GET /reports/rows` | 10 | 25 |

`@PageableDefault` can set different defaults per endpoint, but it cannot set separate maximums. If different maximums are required, you can:

- Accept `page` and `size` explicitly via `@RequestParam`, validate per-endpoint limits, and construct `PageRequest`.
- Create a custom argument resolver or policy for the group of endpoints needing special limits.
- Normalize `Pageable` in the service layer using a policy that takes the appropriate maximum.

With explicit parameters, validate `page >= 0` and `1 <= size <= endpointMax` and handle errors according to the API contract. If using Bean Validation on method parameters, ensure method validation is enabled in the application.

## 11. Page Size Limits Do Not Limit Page Number or Offset

Limiting `size` only controls the number of items per page. It does not automatically limit the page index or offset. A request such as `?page=10000000&size=20` can still force the database to scan a huge offset, depending on database engine, query, and indexes.

For very large collections, offset pagination can degrade as page numbers grow high. Consider:

- Limiting maximum page depth if business rules permit.
- Using keyset/seek pagination based on stable sort keys.
- Using cursors or continuation tokens instead of page numbers.
- Ensuring sorts are backed by indexes and include a stable secondary criterion to avoid items shifting across pages.

Do not treat max page size as complete protection for every paginated query. Evaluate query plans, sorting, filters, offsets, and representation sizes as a whole.

## 12. Constraining Sorting and Filters Alongside Page Size

A small request can still be expensive if the client requests sorting on an unindexed column or supplies complex filters. Therefore, APIs should restrict allowed sort criteria and validate filters.

Example request:

```http
GET /orders?page=0&size=20&sort=createdAt,desc
```

Define an allow-list of permitted sort properties such as `createdAt`, `status`, or `id`. Do not let clients arbitrarily sort by any entity field, especially when some fields involve relations or costly query expressions.

When generating pagination links, preserve current sorting and filters. `PagedResourcesAssembler` can use the request context to build links, though you should still verify responses when controllers have custom query parameters or complex URI mappings.

## 13. Handling Invalid Page Sizes

An API should define explicit behavior for values such as:

- Omitting `size`: use the default.
- `size` less than or equal to 0: normalize or reject according to policy.
- `size` greater than max: clamp to max or return an error if the contract chooses rejection.
- Non-numeric `size`: return a binding error via Spring MVC or map to a structured API error.
- Negative or excessively large `page`: handle per page resolver and application policy.

Spring Data's resolver typically normalizes certain inputs and clamps values above max. If you want the API to return `400 Bad Request` instead of silently clamping, validate parameters yourself or build a custom resolver. What matters is that behavior is consistent and documented; clients need to know whether the server clamps or rejects requests.

## 14. Testing Default and Maximum Page Size with MockMvc

HTTP tests confirm that the resolver applies configuration before querying and that the response contains accurate metadata. Example assuming default is 20 and max is 100:

```java
@Test
void usesDefaultPageSizeWhenSizeIsMissing() throws Exception {
    mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page.size").value(20));
}

@Test
void capsRequestedPageSizeAtConfiguredMaximum() throws Exception {
    mockMvc.perform(get("/orders")
                    .param("page", "0")
                    .param("size", "5000")
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page.size").value(100));
}
```

These tests assume the controller returns `PagedModel` and HAL is configured. If the API chooses to return an error for oversized requests instead of clamping, the second assertion should check the error status defined by the contract.

Also verify that the repository receives `Pageable` with the effective page size. Use mocks or argument captors to confirm the service never passes values above max down to the repository. In database integration tests, assert that the number of items in content does not exceed the page size and that pagination links retain `size=100`.

## 15. Testing Boundaries and Navigation Links

Beyond the default and maximum cases, test boundary conditions:

| Case | What to Verify |
| --- | --- |
| `size=1` | Page contains at most one item. |
| `size=max` | Server accepts the exact ceiling. |
| `size=max+1` | Server clamps or rejects per contract. |
| `size=0` | Normalized behavior or error is clearly defined. |
| `size=-1` | Does not trigger an unintended unbounded query. |
| No results | Page metadata and links conform to empty-collection contract. |
| Last page | Content may have fewer items than `size`; metadata stays accurate. |
| With filters/sorting | `next` and `prev` links preserve query context. |

Example checking that the `next` link preserves page size:

```java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "100")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href", containsString("size=100")));
```

If link URIs are encoded or query parameter order varies, assert by parsing the URI instead of full-string comparison. The goal is to confirm `size` and required filters/sorting are preserved.

## 16. Common Mistakes

**Using only `@PageableDefault` and thinking a max is set.** The annotation sets a default, not a cap on client-requested values. Configure `max-page-size` on the resolver.

**Enforcing limits only in the client UI.** Clients can call the API directly. The server must enforce limits in the resolver or application layer.

**Returning `Page<T>` directly and skipping hypermedia representations.** Use `PagedResourcesAssembler` to generate `PagedModel`, metadata, and navigation links.

**Forgetting to preserve page size in links.** Clients might move to the next page with the default size or an unintended size. Test `next` and `prev` links.

**Assuming max page size bounds page numbers.** It only bounds items per page; large offsets can still be expensive.

**Allowing unrestricted sorting/filtering.** A small page size does not guarantee a cheap query. Restrict sort properties and validate filters.

**Protecting only the controller while ignoring other service callers.** If a service can be invoked from batch jobs or message listeners, consider enforcing limits in the service layer.

**Leaving invalid size behavior undefined.** Decide whether to clamp or reject, and test `0`, negative, oversized, and non-numeric values.

## 17. Practice Exercise and Completion Criteria

Configure an orders API with a default page size of 20 and a maximum of 100:

1. Set `spring.data.web.pageable.default-page-size` to `20`.
2. Set `spring.data.web.pageable.max-page-size` to `100`.
3. Create an endpoint accepting `Pageable` and returning `PagedModel` via `PagedResourcesAssembler`.
4. Add `@PageableDefault(size = 20)` if the endpoint needs an explicit default.
5. Send requests with no `size`, `size=10`, `size=100`, and `size=5000`.
6. Verify the effective page size and `page.size` in the HAL response.
7. Verify `next`/`prev` links preserve `size`, filters, and sorting.
8. Test size `0`, negative numbers, and non-numeric values according to API policy.
9. Evaluate queries with large page numbers and restrict allowed sort/filter fields.
10. If the service is called outside HTTP, apply the corresponding limit policy or reject unpaged requests.

You now know how to enforce page size limits by distinguishing defaults from maximums, configuring the resolver, understanding `@PageableDefault`, passing normalized `Pageable` instances down to the repository, building `PagedModel` with `PagedResourcesAssembler`, and testing page metadata and pagination links. Clear limits keep API responses predictable in size and reduce the risk of a single request exhausting system resources.

## Official References

- [Spring Data Web – PageableHandlerMethodArgumentResolver API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableHandlerMethodArgumentResolver.html)
- [Spring Data Web – PageableHandlerMethodArgumentResolverCustomizer API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/config/PageableHandlerMethodArgumentResolverCustomizer.html)
- [Spring Data Commons Reference Documentation – Web support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [Spring HATEOAS Reference Documentation – Paged resources](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
