# The page Parameter

## Objectives

After this lesson, you will be able to design and interpret pagination parameters in a REST API using Spring Data and Spring HATEOAS, understand the roles of `page`, `size`, and `sort`, map them to `Pageable`, produce paginated responses with `PagedResourcesAssembler`, and test metadata and navigation links in HAL.

## 1. What Is the page Parameter Used For?

A collection can contain thousands or millions of resources. Returning all data in a single response increases query duration, payload size, and memory usage on both server and client. Pagination divides a collection into smaller chunks so each request retrieves a single page.

In Spring Data Web, commonly used query parameters are:

- `page`: the page number the client wants to retrieve.
- `size`: the maximum number of elements per page.
- `sort`: the property and sort direction applied before slicing the page.

Example:

```http
GET /orders?page=0&size=20&sort=createdAt,desc
Accept: application/hal+json
```

The request asks for the first page, up to 20 orders, sorted by `createdAt` descending.

By default, Spring Data uses zero-based page indexing:

| Value | Meaning |
|---|---|
| `page=0` | First page |
| `page=1` | Second page |
| `page=2` | Third page |
| `size=20` | Up to 20 elements per page |
| `sort=createdAt,desc` | Sorted by creation time, newest first |

The `page` index represents the position of the page, not the ordinal number of a record. With `page=2` and `size=20`, the logical offset is 40: the query starts from the 41st element in the sorted order.

## 2. How Does Spring Convert page into Pageable?

Spring Data Web has an argument resolver that turns request parameters into a `Pageable` object. When a controller declares a parameter of this type, Spring automatically reads the query parameters and creates the pagination object:

```java
@GetMapping("/orders")
public Page<Order> getOrders(Pageable pageable) {
    return orderRepository.findAll(pageable);
}
```

With the request:

```http
GET /orders?page=2&size=20&sort=createdAt,desc
```

Spring creates a `Pageable` equivalent to:

```java
PageRequest.of(
        2,
        20,
        Sort.by(Sort.Direction.DESC, "createdAt")
);
```

The `Pageable` object provides:

- `getPageNumber()`: the internal page index, zero-based by default.
- `getPageSize()`: the requested number of elements per page.
- `getOffset()`: the starting position in the sorted collection.
- `getSort()`: the sorting information.

Accept `Pageable` in the controller rather than manually reading `page` and `size` with multiple `@RequestParam` annotations. Spring Data's mechanism handles parameter parsing, default values, and configured limits consistently.

## 3. Setting Default Values with @PageableDefault

If the client omits `page` or `size`, the application needs default values. You can use `@PageableDefault` to define a per-endpoint policy:

```java
@GetMapping("/orders")
public Page<Order> getOrders(
        @PageableDefault(
            page = 0,
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ) Pageable pageable) {

    return orderRepository.findAll(pageable);
}
```

With this configuration:

- Omitting `page` retrieves page 0.
- Omitting `size` retrieves up to 20 elements.
- Omitting `sort` sorts by `createdAt` descending.
- Clients can still supply valid parameters to request a different page or sort order.

You can use `@PageableDefault(size = 20)` if you only want to change the default size. For more complex default sorting policies, combine with `@SortDefault` or `@SortDefaults`.

Do not treat the default value as a maximum limit. `@PageableDefault(size = 20)` only determines the size when the client omits `size`; a client can still request a larger size if the server has not configured a maximum cap.

## 4. Configuring page and size at the Application Level

Spring Boot lets you configure shared pagination parameters in `application.yml`:

```yaml
spring:
  data:
    web:
      pageable:
        default-page-size: 20
        max-page-size: 100
        page-parameter: page
        size-parameter: size
        one-indexed-parameters: false
```

Meaning:

| Property | Effect |
|---|---|
| `default-page-size` | Default size when the request omits `size` |
| `max-page-size` | Maximum page size accepted by the server |
| `page-parameter` | Name of the query parameter carrying the page number |
| `size-parameter` | Name of the query parameter carrying the page size |
| `one-indexed-parameters` | Whether external page numbers are treated as starting at 1 |

With the configuration above, a client requesting `size=500` is still capped at 100 elements. This limit prevents a single request from asking for too much data.

If you want to rename the parameters, such as `pageNumber` and `pageSize`, configure:

```yaml
spring:
  data:
    web:
      pageable:
        page-parameter: pageNumber
        size-parameter: pageSize
```

When renaming parameters, update API documentation and ensure pagination links generated by Spring HATEOAS use the same resolver configuration. Do not assemble URLs with old parameter names inside assemblers.

## 5. Zero-Based or One-Based Page Indexing?

By default, Spring Data uses zero-based indexing. This means the first page is `page=0`. This convention matches `PageRequest.of(0, size)` and `Pageable`'s internal numbering.

Some APIs or user interfaces prefer the first page to be `page=1`. You can enable:

```yaml
spring:
  data:
    web:
      pageable:
        one-indexed-parameters: true
```

When enabled, the resolver converts 1-based request page numbers to zero-based internal indexes. For example:

| Query parameter | Internal index |
|---|---:|
| `page=1` | 0 |
| `page=2` | 1 |
| `page=3` | 2 |

This change happens at the HTTP boundary. In code, `Pageable.getPageNumber()` and `PageRequest` still use zero-based indexing.

Do not mix both conventions in the same API. If switching from zero-based to one-based, test the generated `first`, `prev`, `self`, `next`, and `last` links so clients are not navigated to the wrong page.

## 6. Using Pageable with Spring Data Repositories

Spring Data repositories support querying with `Pageable`. Example with `JpaRepository`:

```java
public interface OrderRepository
        extends JpaRepository<Order, UUID> {
}
```

The service accepts `Pageable` and returns `Page<Order>`:

```java
@Service
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Page<Order> findOrders(Pageable pageable) {
        return repository.findAll(pageable);
    }
}
```

The controller receives the request and passes the result to Spring HATEOAS:

```java
@GetMapping(value = "/orders", produces = MediaTypes.HAL_JSON_VALUE)
public PagedModel<EntityModel<Order>> getOrders(
        @PageableDefault(size = 20, sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findOrders(pageable);

    return pagedAssembler.toModel(page, orderModelAssembler);
}
```

In this example, `orderModelAssembler` implements `RepresentationModelAssembler<Order, EntityModel<Order>>`. `PagedResourcesAssembler` invokes the assembler for each element and then builds a `PagedModel` containing content, page metadata, and navigation links.

Common imports:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
```

Spring Boot with the Spring Data Web and Spring HATEOAS starters typically auto-configures the resolver and required components. If configuring Spring manually, register the appropriate Spring Data Web and Spring HATEOAS infrastructure so `Pageable` parameters and `PagedResourcesAssembler` work properly.

## 7. What Metadata Does PagedModel Contain?

When `PagedResourcesAssembler` converts a `Page<T>` into a `PagedModel<D>`, the HAL response includes the list of items, pagination metadata, and navigation links.

Example response:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-41",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/orders/order-41"
          }
        }
      },
      {
        "id": "order-42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/orders/order-42"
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
      "href": "/orders?page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 95,
    "totalPages": 5,
    "number": 1
  }
}
```

Metadata meaning:

- `size`: the current page size.
- `totalElements`: the total number of elements matching the query.
- `totalPages`: the total number of pages.
- `number`: the current page index, following the internal zero-based convention.

Roles of the links:

| Relation | Meaning |
|---|---|
| `first` | First page |
| `prev` | Previous page, if present |
| `self` | Current page |
| `next` | Next page, if present |
| `last` | Last page |

Navigation links are generated from the current request and the pagination resolver. Parameters such as `size` and `sort` can be preserved across page transitions so clients continue viewing the same result set in the same order.

The JSON example above illustrates a middle page. On the first page, `prev` does not need to appear; on the last page, `next` does not need to appear. Clients should inspect available relations rather than computing URLs themselves or assuming every link is always returned.

## 8. Preserving Filters and Sorting Across Pages

Real-world collections often have search filters. For example:

```http
GET /orders?status=PENDING&page=0&size=10&sort=createdAt,desc
```

When the client follows the `next` link, the request must preserve `status=PENDING`, `size=10`, and `sort=createdAt,desc`. If a filter is dropped, the next page could contain data from a different result set.

`PagedResourcesAssembler` uses the current request and pageable resolver configuration to generate appropriate pagination links. If the endpoint accepts extra search query parameters, ensure link generation retains those parameters. Assert the actual `href` values in responses rather than checking only that the `next` relation exists.

Sorting must also be stable. If a client sorts only by a property that has duplicate values, the order among tied records can shift between requests. Add a unique key as a secondary criterion, for example:

```text
sort=createdAt,desc&sort=id,asc
```

A stable order reduces the chance of items repeating or being skipped when data changes while the client pages through results. For continuously mutating datasets, offset pagination can still shift between requests; when stricter traversal stability is needed on large datasets, consider cursor/keyset pagination.

## 9. How Does Page Differ from Slice?

Spring Data offers two commonly used result types:

| Type | Available Information | Typical Cost |
|---|---|---|
| `Page<T>` | Content, page number, total elements, and total pages | May require a count query for total elements |
| `Slice<T>` | Content and whether a next page exists | Usually does not need the total element count |

`PagedResourcesAssembler` accepts `Page<T>` to produce `PagedModel` with full total-page metadata. If an endpoint only needs to know whether more data exists, `Slice<T>` may be more suitable, though the application must design representations and navigation links according to those semantics.

Do not use `Page<T>` just to show a "Load more" button if counting total records is expensive and clients do not need total page counts. Conversely, if the UI needs the last page number or total result count, `Page<T>` provides the required metadata.

## 10. Parameter Limits and Validation

Pagination parameters come from clients, so they should be constrained:

- Set `max-page-size` to prevent requests from asking for excessive sizes.
- Choose a sensible default size for the endpoint.
- Only allow sorting by properties exposed by the API.
- Validate custom query filters to avoid expensive queries.
- Define clearly how negative page numbers, zero sizes, or invalid parameters are handled according to your Spring Data version and configuration.

Never concatenate `sort` values directly into SQL or JPQL. Use `Sort` and Spring Data's repository abstraction, and whitelist allowed sort fields if the API should not expose every persistence property.

Example limit configuration:

```yaml
spring:
  data:
    web:
      pageable:
        default-page-size: 20
        max-page-size: 100
```

If an endpoint has special rules, validate `Pageable` in the service or controller and return a validation error matching the API contract. Keep error handling consistent for out-of-bounds page/size values so clients can react predictably.

## 11. Testing the page Parameter with MockMvc

HTTP tests verify that query parameters map to the expected page and that the response carries corresponding metadata. For example, for `GET /orders`:

```java
mockMvc.perform(get("/orders")
        .param("page", "1")
        .param("size", "10")
        .param("sort", "createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$.page.size").value(10))
    .andExpect(jsonPath("$._links.self.href")
            .value(containsString("page=1")))
    .andExpect(jsonPath("$._links.self.href")
            .value(containsString("size=10")))
    .andExpect(jsonPath("$._links.next.href").exists());
```

This test assumes the dataset has at least one more page and the application uses zero-based parameters. You can also test a request without parameters:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.size").value(20));
```

If `@PageableDefault` or `default-page-size` is configured differently, update the expected values to match the endpoint policy.

Testing the size limit:

```java
mockMvc.perform(get("/orders")
        .param("size", "500")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(100));
```

This test assumes `max-page-size: 100`. In addition, verify:

1. The first page does not expose `prev` when no previous page exists.
2. The last page does not expose `next`.
3. The `next` link increments `page` by exactly one.
4. Links preserve `size`, `sort`, and filters.
5. Multi-property sorting is reflected in the next request link.
6. When one-indexed parameters are enabled, link queries start at 1 while internal metadata still reflects Spring Data's page index.

## 12. Common Mistakes

**Assuming page starts at 1 by default.** Spring Data defaults to index 0. If the API should start at 1, configure it explicitly and test both the resolver and generated links.

**Manually assembling next/prev URLs.** Manually incrementing `page` can drop `size`, `sort`, or filters. Use links generated by `PagedResourcesAssembler`.

**Confusing default size with max size.** `@PageableDefault(size = 20)` does not cap clients at 20 elements. Use `max-page-size` to restrict requests.

**Using Page when total element counts are unnecessary.** `Page<T>` may require a count query. Consider `Slice<T>` or cursor pagination if you only need to know whether more data exists.

**Unstable sorting.** Sorting by a field with duplicate values can cause results between pages to shift. Add a unique key as a secondary sort criterion.

**Dropping query filters from links.** Clients following `next` may leave the initial result set. Verify navigation links with real filters and sorting.

**Testing only the service.** The service may receive the right `Pageable`, yet the controller or assembler might still generate wrong links. Verify HAL responses with MockMvc.

## 13. Design Principles

- Use `Pageable` so Spring Data resolves `page`, `size`, and `sort`.
- Use `@PageableDefault` for endpoint-specific default values.
- Configure `max-page-size` on the server to protect resources.
- Standardize zero-based or one-based conventions across the entire API.
- Use `PagedResourcesAssembler` to build `PagedModel` and navigation links.
- Preserve filters and sorting when clients traverse pages.
- Choose `Page<T>` when total pages are needed; consider `Slice<T>` when only knowing whether more data remains is required.
- Test metadata, `href` values, and first/last page boundaries as part of the hypermedia contract.

## Conclusion

The `page` parameter identifies the page a client wants to fetch; `size` bounds the number of elements in a page, and `sort` defines ordering prior to pagination. Spring Data maps these parameters into `Pageable`, while `PagedResourcesAssembler` turns `Page<T>` into `PagedModel` with metadata and `first`, `prev`, `self`, `next`, and `last` links. Keep page indexing consistent, enforce size limits, preserve filters during navigation, and test HAL responses so clients traverse collections reliably.

## References

- [Spring Data Commons Reference – Web support and Pageable](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [Spring HATEOAS Reference – Pagination](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
- [Spring Boot Reference – Spring Data Web properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html#appendix.application-properties.data)
