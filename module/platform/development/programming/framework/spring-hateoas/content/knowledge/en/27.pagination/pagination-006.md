# The size Parameter

## Objectives

When an API returns a large collection, clients typically request data page by page. The `size` query parameter specifies the maximum number of elements the client wants to receive in a single page. In Spring Data, this parameter is resolved into the page size property of `Pageable`; the repository uses `Pageable` to query a `Page<T>`; Spring HATEOAS uses `Page` together with `PagedResourcesAssembler` to build a `PagedModel` containing metadata and navigation links.

Understanding `size` properly helps an API control response sizes, prevent overly large queries, and keep pagination links consistent. `size` must also be capped on the server because a client can send any arbitrary value in the query string.

After this lesson, you will be able to:

- Explain the meaning of the `size` query parameter in pagination.
- Distinguish page size from the actual element count and total result count.
- Configure default size values and maximum limits.
- Use `Pageable` and `@PageableDefault` in controllers.
- Understand how `PagedResourcesAssembler` preserves `size` in HAL links.
- Test `size`, metadata, and navigation links.

## What Does the size Parameter Mean?

A paginated request can look like this:

~~~http
GET /api/orders?page=0&size=20
Accept: application/hal+json
~~~

In this example:

- page=0 requests the first page using Spring Data's default numbering.
- size=20 requests at most 20 orders in the page.

Size is neither the total record count of the collection nor the page number. It is the upper limit on the number of elements in one page. If the last page only has 3 remaining results, a request with size=20 can still return 3 elements.

Distinguish these values:

| Value | Meaning | Example |
|---|---|---|
| Pageable.getPageSize() | The page size applied to the query. | 20 |
| Page.getNumberOfElements() | The actual number of elements in the current page's content. | 3 |
| Page.getTotalElements() | Total number of results after applying filter conditions. | 43 |
| Page.getTotalPages() | Total number of pages based on the current page size. | 3 |

With 43 results and size=20, the pages contain 20, 20, and 3 elements respectively. The last page still reports page size 20 in metadata, even though its content only contains 3 elements.

## Spring MVC Resolves size into Pageable

Spring Data Web provides a mechanism to resolve query parameters into `Pageable`. Controllers do not need to manually read `page` and `size` strings and instantiate `PageRequest`:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    @GetMapping("/api/orders")
    OrderPageResponse findAll(Pageable pageable) {
        return orderService.findAll(pageable);
    }
}
~~~

With default configuration, Spring Data accepts `page`, `size`, and `sort` parameters. This request:

~~~http
GET /api/orders?page=2&size=15&sort=createdAt,desc
~~~

is converted into a `Pageable` with page number 2, page size 15, and sorted by `createdAt` descending. Page numbers start at 0 by default.

In a Spring Boot application, Spring Data Web is typically auto-configured when the appropriate Spring Data dependency is present. When configuring Spring MVC manually, enable support with `@EnableSpringDataWebSupport`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class SpringDataWebConfiguration {
}
~~~

Do not parse `size` manually via `request.getParameter()` if the controller can accept `Pageable`. Using the standard resolver ensures endpoints share consistent defaults, limits, and parameter names.

## Default size Values

If the client omits `size`, Spring Data uses a default page size. The default can be configured application-wide or specified on a `Pageable` parameter.

### Per-Controller Configuration with @PageableDefault

The `@PageableDefault` annotation sets default values for an endpoint:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;

@GetMapping("/api/orders")
PagedModel<EntityModel<OrderResponse>> findAll(
        @PageableDefault(
                size = 25,
                sort = "createdAt",
                direction = Sort.Direction.DESC)
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
~~~

When the client omits `size`, the endpoint uses 25. If the client sends `size=10`, the resolver uses the client's requested value after applying the server's maximum limit. `@PageableDefault` can also set `page`, `sort`, and `direction`.

Per-endpoint defaults are useful when collections have different characteristics. For example, an orders list might default to 25 items, while an events list might default to 50 items.

### Application-Wide Defaults in Spring Boot

You can configure defaults in `application.properties`:

~~~properties
spring.data.web.pageable.default-page-size=20
spring.data.web.pageable.max-page-size=100
spring.data.web.pageable.page-parameter=page
spring.data.web.pageable.size-parameter=size
spring.data.web.pageable.one-indexed-parameters=false
spring.data.web.sort.sort-parameter=sort
~~~

Where:

- default-page-size is the default size when the request omits size and the method parameter has no custom default.
- max-page-size is the upper bound for the size requested by the client.
- page-parameter and size-parameter allow renaming the query parameters.
- one-indexed-parameters controls how page numbering in requests is interpreted.
- sort-parameter sets the query parameter name for sorting.

If `size` is configured to be named `limit`, clients send `limit=20` instead of `size=20`. Pagination links generated from the resolver must follow the same convention so clients can continue navigating.

## Capping size to Protect the Server

Never assume clients will always send a reasonable `size`. A request such as:

~~~http
GET /api/orders?page=0&size=1000000
~~~

can force the application to read and transform a massive amount of data, spiking database load, memory, CPU, and response size. The server must enforce a maximum page size.

With Spring Boot, set `max-page-size` in `application.properties`:

~~~properties
spring.data.web.pageable.default-page-size=20
spring.data.web.pageable.max-page-size=100
~~~

In Spring Data Web configuration, you can use `PageableHandlerMethodArgumentResolverCustomizer` to customize the resolver:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
class PageableConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableCustomizer() {
        return resolver -> {
            resolver.setMaxPageSize(100);
            resolver.setFallbackPageable(PageRequest.of(0, 20));
        };
    }
}
~~~

The customizer lets you configure limits and the fallback `Pageable` in applications using the resolver managed by Spring Data Web. If you have already configured the same properties via Spring Boot properties, avoid declaring conflicting values in multiple places.

Size limits are part of the API policy. Pick a maximum suited to query cost, DTO size, link count, and latency acceptable to clients. For endpoints returning heavy payloads, the maximum size may need to be lower than for endpoints returning summary DTOs.

## How size Affects Page and PagedModel

The service or repository accepts `Pageable` and returns `Page<T>`. `PagedResourcesAssembler` converts `Page` into `PagedModel` so the response includes item representations, page metadata, and links.

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;

@GetMapping("/api/orders")
PagedModel<EntityModel<OrderResponse>> findAll(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
~~~

Example request:

~~~http
GET /api/orders?page=1&size=10
Accept: application/hal+json
~~~

If there are 23 results, the current page holds 10 elements and there is one more page with 3 elements. `PagedModel` has metadata like:

~~~json
{
  "_embedded": {
    "orderResponseList": [
      {
        "id": "order-11",
        "status": "PAID"
      }
    ]
  },
  "_links": {
    "first": {
      "href": "/api/orders?page=0&size=10"
    },
    "prev": {
      "href": "/api/orders?page=0&size=10"
    },
    "self": {
      "href": "/api/orders?page=1&size=10"
    },
    "next": {
      "href": "/api/orders?page=2&size=10"
    },
    "last": {
      "href": "/api/orders?page=2&size=10"
    }
  },
  "page": {
    "size": 10,
    "totalElements": 23,
    "totalPages": 3,
    "number": 1
  }
}
~~~

This abbreviated example shows only one item for illustration. A real response would contain all 10 items on the page. The key point is that the page links preserve `size=10` so the client keeps navigating with the same page size.

When following the `next` link, the client does not need to increment `page` or append `size` itself. It simply follows the `href` supplied by the server. This also allows the server to change parameter names or pagination rules without breaking clients.

## Renaming the size Parameter

Some APIs prefer `limit` instead of `size` to align with existing conventions. You can configure:

~~~properties
spring.data.web.pageable.size-parameter=limit
spring.data.web.pageable.page-parameter=page
~~~

Requests will take the form:

~~~http
GET /api/orders?page=0&limit=25
~~~

The resolver constructs `Pageable` from `limit`. `PagedResourcesAssembler` uses the resolver's configuration to build corresponding links. Therefore, `next`/`prev` links will also contain `limit=25` instead of `size=25`.

Do not support multiple `size` parameter names simultaneously without a clear compatibility reason. Multiple input conventions complicate documentation and testing. If a rename is needed, treat it as an API contract change and update clients.

## Multiple Pageable Parameters in One Endpoint

An endpoint sometimes needs to paginate two independent collections. Spring Data Web supports `@Qualifier` to distinguish `Pageable` parameters:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/dashboard")
DashboardResponse dashboard(
        @Qualifier("orders") Pageable ordersPageable,
        @Qualifier("payments") Pageable paymentsPageable) {

    Page<Order> orders = orderService.findAll(ordersPageable);
    Page<Payment> payments = paymentService.findAll(paymentsPageable);

    return DashboardResponse.from(orders, payments);
}
~~~

With the default qualifier delimiter being an underscore, requests can use:

~~~http
GET /api/dashboard?orders_page=0&orders_size=10&payments_page=0&payments_size=5
~~~

Here, `orders_size` and `payments_size` control two distinct collections. Choose clear qualifier names and test each `Pageable` independently to avoid mixing up page sizes across datasets.

## Choosing a Suitable size for the Endpoint Type

There is no single optimal `size` for all APIs. When picking defaults and maximums, consider:

- **Item size:** Large DTOs or items with many embedded resources need a smaller `size`.
- **Query cost:** Complex joins, sorts, and filters can make large sizes very expensive.
- **Navigation frequency:** Too small a `size` forces clients to make many round trips; too large increases latency and payload size.
- **Display needs:** Small screens may only need 10–20 items; export workflows may require a separate mechanism.
- **Consistency:** Preserve `size` in links so clients continue using the same pagination pattern.

If a query does not need total result counts, consider `Slice` or cursor/keyset pagination instead of `Page`. `Page` usually needs `totalElements` and `totalPages`, which can trigger a count query. `Slice` focuses on content and whether a next page exists; cursor pagination may fit very large collections or rapidly changing data better. These alternatives have different metadata and link contracts than `Page`-backed `PagedModel`.

Do not use a huge `size` as a substitute for an export endpoint. If clients need to download all data, design a dedicated export flow with limits, asynchronous processing, or streaming appropriate to scale.

## Testing the size Parameter

MockMvc can verify that the `size` requested by the client is reflected in `PagedModel` metadata:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
                .param("page", "0")
                .param("size", "5")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.page.size").value(5))
        .andExpect(jsonPath("$._links.self.href").value(
                org.hamcrest.Matchers.containsString("size=5")));
~~~

To test the maximum cap, send a `size` larger than the configured `max-page-size` and verify that metadata and links reflect the effective size according to resolver policy. For instance, if the maximum is 100, a `size=500` request must not produce a 500-element page.

You should test:

- Omitting `size`: uses fallback or `@PageableDefault` properly.
- Sending `size` below max: honors the client's requested size.
- Sending `size` above max: enforces the server cap.
- Last page with fewer items than `size`: metadata `size` stays accurate.
- `next`/`prev` links preserve current `size` and `sort`.
- Renaming parameter to `limit`: both requests and links use `limit`.
- Multiple `Pageable` parameters: qualifiers separate parameters cleanly.

## Common Mistakes

- **Treating size as the total record count:** `size` is only the maximum number of elements in a single page.
- **Confusing size with actual element count:** The last page may have fewer items than `size`; check `Page.getNumberOfElements()` for the current item count.
- **Omitting a max page size:** Clients can request huge payloads and overload the database.
- **Setting defaults in multiple places:** Application properties, resolver customizers, and `@PageableDefault` can create confusing policies if inconsistent.
- **Manually assembling pagination links:** `PagedResourcesAssembler` can build links from `Pageable` and the resolver; clients should follow server-provided `href` values.
- **Renaming size while forgetting links:** The resolver and `PagedResourcesAssembler` must share configuration so `next`/`prev` links use the right parameter name.
- **Using Page for every query:** If total count is unnecessary, `Slice` or cursor pagination may be more efficient.
- **Using a large size for exports:** Exporting full datasets requires a separate workflow with resource bounds and controls.

## size Design Workflow

1. Choose a default `size` suited to payload size and query cost.
2. Set a maximum page size to protect the database and application.
3. Accept `Pageable` in controllers so Spring Data Web resolves `page`, `size`, and `sort`.
4. Use `@PageableDefault` when an endpoint needs its own default.
5. Return `Page<T>` from the service/repository and convert to `PagedModel` with `PagedResourcesAssembler`.
6. Verify page metadata and links preserve the effective `size`.
7. Test defaults, client-provided values, maximum limits, and last-page behavior.

The `size` parameter lets clients choose page sizes within server-permitted bounds. By clearly configuring defaults and maximums, consistently using `Pageable`, and letting `PagedResourcesAssembler` generate navigation links, a Spring HATEOAS API can deliver discoverable pagination while keeping system resources under control.
