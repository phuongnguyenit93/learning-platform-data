# Pageable Parameter

`Pageable` is Spring Data's abstraction describing a pagination and sorting request: which page to retrieve, how many elements per page, and the sort order. In Spring HATEOAS, a controller can accept `Pageable` from query parameters, use it to query data, and then convert `Page<T>` into a `PagedModel` containing metadata and navigation links.

Clients typically send the `page`, `size`, and `sort` parameters. For example, `GET /orders?page=0&size=20&sort=createdAt,desc` requests the first page, at most 20 orders, sorted by creation time descending. Spring Data Web automatically converts these query parameters into a `Pageable` object when web support is configured. Spring HATEOAS uses the paginated result to generate links such as `first`, `prev`, `self`, `next`, and `last`.

## 1. What Is Pageable?

`Pageable` belongs to Spring Data and represents a request for a portion of data. It provides information such as:

- `getPageNumber()`: the page number, zero-based by default.
- `getPageSize()`: the maximum number of elements per page.
- `getOffset()`: the starting position in the result set.
- `getSort()`: the sorting criteria.
- `next()`, `previousOrFirst()`, and related methods: create requests for the next or previous page.

Example:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Direction.DESC, "createdAt"));
```

This object requests the first page, size 20, sorted by the `createdAt` property descending. `PageRequest` is a common implementation of `Pageable`; in a controller, you normally do not need to construct it manually because Spring Data Web can parse the request to supply the `Pageable` parameter.

## 2. Basic Query Parameters

By default, Spring Data Web uses the following standard parameters:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `page` | Page index, starting at 0 by default | `page=0` |
| `size` | Maximum number of elements per page | `size=20` |
| `sort` | Sort property and direction | `sort=createdAt,desc` |

Full request:

```http
GET /orders?page=0&size=20&sort=createdAt,desc HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

`page=0` is the first page, not page 1. With size 20, the first page retrieves elements at positions 0 through 19; the second page starts at position 20. Conceptually, the offset is calculated as `page × size`.

If the client omits the parameters, Spring Data uses fallback values configured in the application or the resolver's default values. Clients should not rely on implicit defaults; the API should clearly document the default page size and maximum limit.

## 3. The sort Parameter

`sort` describes the property to sort by and the sort direction. The common syntax is:

```text
sort=property,direction
```

Where `direction` is typically `asc` or `desc`. Example:

```http
GET /orders?sort=createdAt,desc HTTP/1.1
```

Multiple `sort` parameters can be sent to build a multi-level sort order:

```http
GET /orders?page=0&size=20&sort=status,asc&sort=createdAt,desc HTTP/1.1
```

Results are sorted by `status` ascending; if multiple orders share the same status, they are further sorted by `createdAt` descending. You should add a stable, unique property as the final criterion when consistent ordering across pages is needed, such as `id`.

Property names in `sort` must correspond to properties understood by the query layer, usually properties of the domain model or projection. You should not assume physical database column names are what the API should expose.

## 4. Receiving Pageable in a Controller

When Spring Data Web is enabled, `PageableHandlerMethodArgumentResolver` parses request parameters and supplies a `Pageable` to the controller. With Spring Boot and Spring Data, this support is typically auto-configured when the appropriate dependencies are present.

Example controller accepting `Pageable`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.domain.Sort;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository orderRepository;

    OrderController(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @GetMapping
    Page<Order> all(
            @PageableDefault(
                    size = 20,
                    sort = "createdAt",
                    direction = Sort.Direction.DESC) Pageable pageable) {
        return orderRepository.findAll(pageable);
    }
}
```

`@PageableDefault` declares default values for this parameter when the client omits them. This example chooses size 20 and sorts newest first. If the client sends `size=5`, the resolver uses the requested size within the configured limits.

In this example, the repository needs to support `findAll(Pageable)`, which is usually available when using an appropriate Spring Data repository. A controller can return `Page<Order>` to illustrate querying; a later section converts the result into a `PagedModel` for exposure with Spring HATEOAS.

## 5. Configuring Defaults with Annotations

`@PageableDefault` lets you specify values such as `page`, `size`, `sort`, and `direction`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping
Page<Order> all(
        @PageableDefault(
                page = 0,
                size = 25,
                sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable) {
    return orderRepository.findAll(pageable);
}
```

These attributes specify fallbacks for the controller parameter. They do not force the client to always use that page or size; valid query parameters sent by the client override the defaults within the resolver's bounds.

If you need defaults for multiple sort criteria, use `@SortDefault`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.SortDefault;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping
Page<Order> all(
        @SortDefault.SortDefaults({
                @SortDefault(sort = "createdAt", direction = Sort.Direction.DESC),
                @SortDefault(sort = "id", direction = Sort.Direction.ASC)
        }) Pageable pageable) {
    return orderRepository.findAll(pageable);
}
```

The defaults are applied when the request does not specify a sort order. If the client provides `sort`, the resolver uses that request according to Spring Data Web's rules.

## 6. Page Size Limits and Resource Protection

Clients must not be allowed to request arbitrary page sizes. A request like `size=1000000` can cause the query, memory usage, and response serialization to consume excessive resources. Always configure a default page size and a maximum limit.

With Spring Boot, you can configure these in `application.yml`:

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
      sort:
        sort-parameter: sort
```

These properties tune Spring Data's web resolver in a Spring Boot application. `max-page-size` caps the size a client can request; `default-page-size` is used when `size` is absent; `one-indexed-parameters` determines how the external `page` parameter is interpreted. Verify exact property names for your Spring Boot version when upgrading.

In addition to size limits, restrict the properties allowed for sorting. Do not allow clients to sort by any internal property, especially unexposed fields or properties that trigger expensive queries. You can map public sort names to allowed properties in the service or validate `Sort` before calling the repository.

## 7. Page Indexing: Zero-Based and One-Based

Internally, `Pageable` in Spring Data uses zero-based page indexing: the first page is `0`, the next is `1`. Some APIs prefer a more user-friendly query interface where the first page is `1`.

You can configure the resolver to accept one-based parameters:

```yaml
spring:
  data:
    web:
      pageable:
        one-indexed-parameters: true
```

When this setting is enabled, clients send `page=1` to request the first page. Spring Data translates the request value to the corresponding internal index. Test both incoming requests and generated pagination links to ensure the API consistently follows one convention.

Do not manually subtract or add 1 in the controller if the resolver is already configured to handle it. Double conversion will cause clients to receive the wrong page.

## 8. Pageable, Page, Slice, and List

`Pageable` is the input request; the query return type determines the metadata the application can expose:

| Result Type | Contents | When to Use |
| --- | --- | --- |
| `Page<T>` | Page content, element count, total elements, and total pages | When clients need total result counts or page counts |
| `Slice<T>` | Page content and whether a next page exists | When only forward navigation is needed without total page counts |
| `List<T>` | List of elements for the page without full pagination metadata | When the application layer only needs the content and manages metadata itself |

`Page<T>` usually requires a query counting total elements to compute metadata. For large datasets or complex queries, the count cost can be significant. If the UI only needs a "Load more" button, `Slice<T>` may be a better fit.

Spring HATEOAS `PagedModel` is typically built from `Page<T>` via `PagedResourcesAssembler`. If you use `Slice<T>` or cursor-style pagination, design metadata and navigation links suited to that mechanism; do not assume `last` or total pages are always present.

## 9. Converting Page to PagedModel

In a hypermedia API, expose paged data with `PagedModel` so the response carries pagination metadata and navigation links. Spring Data Web's `PagedResourcesAssembler<T>` integrates with Spring HATEOAS and converts `Page<T>` into `PagedModel`.

Assembler for an order:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        return EntityModel.of(
                OrderRepresentation.from(order),
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel());
    }
}
```

Controller using `PagedResourcesAssembler`:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping
PagedModel<EntityModel<OrderRepresentation>> all(Pageable pageable) {
    Page<Order> page = orderRepository.findAll(pageable);
    return pagedResourcesAssembler.toModel(page, orderModelAssembler);
}
```

In this example, the controller needs `PagedResourcesAssembler<Order>`, `OrderRepository`, and `OrderModelAssembler` injected via its constructor. `toModel(...)` transforms each element in `Page<Order>` into an `EntityModel<OrderRepresentation>`, adds page metadata, and generates the corresponding navigation links.

When using `PagedResourcesAssembler`, Spring Data Web and Spring HATEOAS must be configured to integrate. In Spring Boot, the Spring Data and Spring HATEOAS starters typically provide auto-configuration; with manual configuration, enable appropriate Spring Data Web and hypermedia support.

## 10. Pageable Parameter in Filtered Requests

An endpoint often combines pagination with business filters:

```http
GET /orders?status=PAID&customerId=C-105&page=0&size=20&sort=createdAt,desc HTTP/1.1
Accept: application/hal+json
```

Controller accepting filters and `Pageable` separately:

This is a controller method snippet; the controller needs `OrderService`, `PagedResourcesAssembler<Order>`, and `OrderModelAssembler` injected as in the previous example.

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping
PagedModel<EntityModel<OrderRepresentation>> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) UUID customerId,
        Pageable pageable) {

    Page<Order> page = orderService.search(status, customerId, pageable);
    return pagedResourcesAssembler.toModel(page, orderModelAssembler);
}
```

`Pageable` only holds page, size, and sort. Query parameters such as `status` and `customerId` are separate endpoint filters and do not automatically become properties of `Pageable`.

When generating `next` or `prev` links, filters must be preserved so the client navigates within the same result set. Verify the generated links in actual responses, especially if the application uses a custom link base, a proxy, or constructs pagination links manually. If building links manually, preserve the current filters and sort order and change only the page accordingly.

## 11. Multiple Pageables in One Controller

In some screens, an endpoint may need to paginate two independent datasets. Spring Data Web supports distinguishing parameters using `@Qualifier`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;

// Method fragment inside a controller.
@GetMapping("/dashboard")
DashboardRepresentation dashboard(
        @Qualifier("orders") Pageable ordersPageable,
        @Qualifier("alerts") Pageable alertsPageable) {
    // Two Pageables with independent page/size/sort.
}
```

With the default `_` delimiter, the request can use parameter groups such as `orders_page`, `orders_size`, `orders_sort` and `alerts_page`, `alerts_size`, `alerts_sort`. Verify the delimiter and prefix against your application's resolver configuration.

Only use multiple `Pageable` parameters when the endpoint genuinely returns multiple independent collections. Otherwise, split into separate endpoints so the contract is easier to understand and pagination links remain clear.

## 12. Pagination Links in HAL

`PagedResourcesAssembler` produces a `PagedModel` with metadata and navigation links. A HAL response can look like:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-101",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-101"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/orders?page=1&size=20&sort=createdAt,desc"
    },
    "first": {
      "href": "https://api.example.test/orders?page=0&size=20&sort=createdAt,desc"
    },
    "prev": {
      "href": "https://api.example.test/orders?page=0&size=20&sort=createdAt,desc"
    },
    "next": {
      "href": "https://api.example.test/orders?page=2&size=20&sort=createdAt,desc"
    },
    "last": {
      "href": "https://api.example.test/orders?page=4&size=20&sort=createdAt,desc"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 85,
    "totalPages": 5,
    "number": 1
  }
}
```

This illustrates a middle page of a result set. The `next` link leads to the next page and `prev` leads back to the previous page; `first` and `last` can appear when sufficient metadata is available. The first page has no `prev` link, and the last page has no `next` link. `page.number` in Spring Data metadata is normally zero-based; if the resolver accepts one-based parameters, verify how metadata and links are presented according to the API contract.

Clients should follow links provided by the server rather than calculating `page + 1` and concatenating URLs themselves. That way, the server can change query parameter names, route structure, or pagination strategy while clients continue navigating via hypermedia.

## 13. Stable Ordering Across Pages

If a sort does not produce a unique order, elements sharing the same sort value can shift positions between requests. For example, sorting solely by `status` can cause orders with the same status to appear inconsistently across page boundaries.

Add a discriminating property, usually the ID:

```http
GET /orders?page=0&size=20&sort=status,asc&sort=id,asc
```

A stable sort order reduces duplicate or skipped elements as clients traverse pages while data changes infrequently. However, offset pagination can still shift results when new records are inserted or deleted between requests. For continuously updated datasets requiring stricter navigation stability, consider keyset/cursor pagination.

## 14. Testing Pageable Parameters and Links

Testing the controller with `MockMvc` can verify that request parameters are parsed properly and the response includes metadata/links:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPaginationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsRequestedPageAndNavigationLinks() throws Exception {
        mockMvc.perform(get("/orders")
                        .param("page", "0")
                        .param("size", "5")
                        .param("sort", "createdAt,desc")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page.size").value(5))
                .andExpect(jsonPath("$.page.number").value(0))
                .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

The test needs enough data to produce pages and a properly configured repository/service. If there is only one page, the `next` link may not appear; seed more than `size` elements when testing `next`.

You should also test:

- Omitting `page`, `size`, and `sort` uses the expected defaults.
- Multiple `sort` parameters are applied in the exact order specified.
- `size` exceeding the limit is capped according to the resolver configuration.
- `page` is interpreted accurately as zero-based or one-based.
- `next`, `prev`, `first`, and `last` links preserve filters and sorting.
- Item links inside `_embedded` have the correct `self` relation.
- First/last pages do not emit invalid navigation links.
- Sort properties outside the allow-list are rejected or handled according to API policy.

## 15. Common Mistakes

**Assuming pages start at 1:** Spring Data defaults to zero-based. Only use one-based indexing when the resolver is explicitly configured for it.

**Not capping size:** Clients can request excessive amounts of data. Set both a default and a maximum page size.

**Confusing Pageable with Page:** `Pageable` is the input request; `Page<T>` is the query result with metadata.

**Returning raw Page as a hypermedia contract:** The direct serialized structure of `Page` is not a stable hypermedia contract. Use `PagedModel` and an assembler to expose metadata/links.

**Sorting by arbitrary properties:** Not every property should be exposed for sorting. Check against an allow-list and evaluate query cost.

**Lacking a stable final sort tie-breaker:** Elements with identical sort values can swap positions between pages. Add an ID or unique property as a tie-breaker.

**Dropping filters in navigation links:** Clients may drift out of the result set they are viewing. Keep filters and sorting in `next`/`prev` links.

**Constructing page URLs on the client:** This couples clients to query parameter names and routes. Follow the links published by the server.

## 16. Implementation Checklist

- Accept `Pageable` directly in controllers instead of manually parsing page/size/sort.
- Clearly document whether pages are zero-based or one-based.
- Apply `@PageableDefault` with an appropriate default size and sort.
- Configure `default-page-size` and `max-page-size`.
- Only allow sorting on exposed properties with reasonable query cost.
- Add a unique tie-breaker for deterministic ordering.
- Choose `Page` when total counts are needed, and `Slice` when only knowing whether more data exists is sufficient.
- Convert `Page<T>` into `PagedModel` using `PagedResourcesAssembler`.
- Verify pagination metadata and links in HAL responses.
- Preserve filters, sorting, and context path in navigation links.
- Test defaults, limits, multi-field sorting, and first/last pages.
- Guide clients to follow server-provided links rather than computing URLs themselves.

`Pageable` standardizes how clients request a subset of data, while Spring HATEOAS helps expose that result as a collection resource with metadata and navigation links. With clearly configured parameters, size limits, and sort orderings, an API can provide consistent pagination and allow clients to navigate independently of how the server organizes its queries.
