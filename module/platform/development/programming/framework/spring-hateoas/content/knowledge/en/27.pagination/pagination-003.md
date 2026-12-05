# PagedResourcesAssembler

When an API returns a large collection, the server typically splits the data into multiple pages. Clients need to know the current page, total number of elements, page count, and URIs to navigate to the previous or next page. In Spring Data and Spring HATEOAS, `PagedResourcesAssembler` converts a `Page<T>` into a `PagedModel<R>` containing pagination metadata and the corresponding hypermedia links.

Instead of manually building JSON for `page`, concatenating query strings for `next`, or computing `first`/`last` links, the controller can delegate this work to `PagedResourcesAssembler`. When combined with a `RepresentationModelAssembler`, each item is converted into a resource model with a self link, and the collection is wrapped in a `PagedModel` with metadata and navigation links.

## From Page to PagedModel

Spring Data provides the core pagination types:

- `Pageable` describes the client's pagination and sorting request: page number, page size, and sort order.
- `Page<T>` holds the current page's data along with metadata such as total elements and total pages.
- `PagedResourcesAssembler<T>` converts a `Page<T>` into a hypermedia model.
- `PagedModel<R>` is the collection representation containing page metadata and navigation links.

Overall processing flow:

```mermaid
flowchart TD
    A[HTTP request: page, size, sort] --> B[Pageable argument resolver]
    B --> C[Controller receives Pageable]
    C --> D[Service/Repository returns Page<Order>]
    D --> E[RepresentationModelAssembler maps each Order]
    E --> F[PagedResourcesAssembler]
    F --> G[PagedModel + page metadata + navigation links]
    G --> H[HAL response]
```

The name `PagedResourcesAssembler` is still used in the Spring Data API, while the modern return type is `PagedModel`. In older Spring HATEOAS versions, documentation may use the name `PagedResources`; when reading older examples, distinguish historical type names from the current API.

## Resource Model and Item Assembler

First, define the representation the API exposes for each order. The resource model extends `RepresentationModel` to carry links:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderResource extends RepresentationModel<OrderResource> {

    private final UUID id;
    private final String status;
    private final BigDecimal totalAmount;

    public OrderResource(UUID id, String status, BigDecimal totalAmount) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

`@Relation` declares the item relation name as `order` and the collection relation as `orders`. This enables HAL to use `_embedded.orders` to hold the items. Relation names are part of the API contract; they do not depend on database table names or persistence class names.

The assembler converts the domain object into an `OrderResource` and creates a self link for each item:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderResourceAssembler
        implements RepresentationModelAssembler<Order, OrderResource> {

    @Override
    public OrderResource toModel(Order order) {
        OrderResource resource = new OrderResource(
                order.getId(),
                order.getStatus().name(),
                order.getTotalAmount());

        resource.add(linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());

        return resource;
    }
}
```

`Order` is the application's domain entity. The assembler does not paginate or query the repository; it only converts an already-loaded entity into a representation. `PagedResourcesAssembler` invokes the assembler for each item in the `Page`.

## Using PagedResourcesAssembler in a Controller

Spring Data Web supports binding query parameters into a `Pageable`. `PagedResourcesAssembler` can be injected by Spring into the controller:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderResourceAssembler orderAssembler;
    private final PagedResourcesAssembler<Order> pagedAssembler;

    OrderController(
            OrderService service,
            OrderResourceAssembler orderAssembler,
            PagedResourcesAssembler<Order> pagedAssembler) {
        this.service = service;
        this.orderAssembler = orderAssembler;
        this.pagedAssembler = pagedAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    PagedModel<OrderResource> all(Pageable pageable) {
        Page<Order> page = service.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    OrderResource one(@PathVariable UUID id) {
        return orderAssembler.toModel(service.findById(id));
    }
}
```

Key points of the controller:

1. `Pageable pageable` is created by Spring Data Web from the request's query parameters.
2. The service returns `Page<Order>` from the repository or data access layer.
3. `toModel(page, orderAssembler)` maps each `Order` into an `OrderResource`.
4. The paged assembler produces a `PagedModel<OrderResource>` containing items, page metadata, and navigation links.

In this example, `OrderService.findAll(Pageable)` represents the business method calling a paginated repository. The controller does not calculate `totalPages`, manually append `?page=...`, or write loops to convert each item.

`PagedResourcesAssembler` belongs to Spring Data Commons (`org.springframework.data.web`). The application needs the Spring Data dependency matching its datastore along with Spring HATEOAS. Spring Boot auto-configures Spring Data Web support in applications with appropriate repository configurations; for manual Spring configurations without auto-configuration, enable support with `@EnableSpringDataWebSupport` to register the `Pageable` resolver and related components.

## HAL Shape of PagedModel

A paginated HAL response has the following general structure:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "status": "PAID",
        "totalAmount": 125000,
        "_links": {
          "self": {
            "href": "https://shop.example/api/orders/o-42"
          }
        }
      },
      {
        "id": "o-43",
        "status": "PENDING",
        "totalAmount": 85000,
        "_links": {
          "self": {
            "href": "https://shop.example/api/orders/o-43"
          }
        }
      }
    ]
  },
  "_links": {
    "first": {
      "href": "https://shop.example/api/orders?page=0&size=2"
    },
    "self": {
      "href": "https://shop.example/api/orders?page=0&size=2"
    },
    "next": {
      "href": "https://shop.example/api/orders?page=1&size=2"
    },
    "last": {
      "href": "https://shop.example/api/orders?page=4&size=2"
    }
  },
  "page": {
    "size": 2,
    "totalElements": 10,
    "totalPages": 5,
    "number": 0
  }
}
```

Important fields:

| Component | Meaning |
| --- | --- |
| `_embedded.orders` | Item resources for the current page. |
| `_links.self` | URI of the current page query. |
| `_links.first` | URI of the first page. |
| `_links.prev` | URI of the previous page, if one exists. |
| `_links.next` | URI of the next page, if one exists. |
| `_links.last` | URI of the last page. |
| `page.size` | Current page size. |
| `page.totalElements` | Total number of elements matching the query. |
| `page.totalPages` | Total number of pages. |
| `page.number` | Current page index, zero-based by default. |

Boundary links depend on page position. The first page has no `prev`; the last page has no `next`. For an empty collection, there are no items in `_embedded`, though page metadata and a self link can still be published.

## Common Overloads

`PagedResourcesAssembler` can build a model from `Page<T>` in several ways:

```java
// Use default EntityModel to wrap each item.
PagedModel<EntityModel<Order>> model = pagedAssembler.toModel(page);

// Use a custom assembler to convert items into resources.
PagedModel<OrderResource> model = pagedAssembler.toModel(page, orderAssembler);
```

When an explicit collection link is needed, you can pass a `Link`:

```java
Link self = linkTo(methodOn(OrderController.class).all(pageable))
        .withSelfRel();

PagedModel<OrderResource> model = pagedAssembler.toModel(
        page, orderAssembler, self);
```

This example assumes the controller has an `all(Pageable)` method and the link builder can extract the mapping and query parameters from it. In standard cases, the `toModel(page, orderAssembler)` overload suffices for the paged assembler to build links from the current request; only pass a custom link when overriding the base URI or link rules.

## Empty Pages and Relation Metadata

A page may be empty because there is no data yet or because the client requested an out-of-range page. `Page<T>` still carries page request info and total elements. `PagedResourcesAssembler` offers `toEmptyModel(...)` to create an empty representation when you need to explicitly specify the resource type for determining the collection relation:

```java
PagedModel<?> empty = pagedAssembler.toEmptyModel(
        page,
        OrderResource.class);
```

The `OrderResource.class` type helps the relation provider determine the collection name even when there are no items to infer the type from. This is important when the contract requires a stable relation name for empty collections. If the response does not need to specify the embedded resource type, you can use the `toModel(page, orderAssembler)` flow and verify the empty shape the application exposes.

Do not return `[]` instead of `PagedModel` if clients expect page metadata or navigation links. An empty collection can still be a valid result of a paginated query and still requires page information.

## Pageable Query Parameters

Spring Data Web typically binds `page`, `size`, and `sort` query parameters into a `Pageable`:

```http
GET /api/orders?page=1&size=20&sort=createdAt,desc
Accept: application/hal+json
```

Meaning:

- `page=1`: the second page when zero-indexed.
- `size=20`: at most 20 items per page.
- `sort=createdAt,desc`: sorted by `createdAt` descending.

Defaults can be set on the controller with `@PageableDefault`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;

@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
PagedModel<OrderResource> all(
        @PageableDefault(
                size = 20,
                sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable) {
    return pagedAssembler.toModel(service.findAll(pageable), orderAssembler);
}
```

When the client omits `page`, `size`, or `sort`, the resolver uses the configured defaults. Links generated by the assembler reflect the request's pageable, including the parameters needed for the client to continue navigating.

## Preserving Filters and Sorting in Pagination Links

Collections often have filters alongside pagination, for example:

```text
/api/orders?status=PAID&customerId=c-17&page=0&size=20&sort=createdAt,desc
```

When the client follows the `next` link, the `status`, `customerId`, sort, and size parameters must be preserved; only the page index changes. `PagedResourcesAssembler` builds links from the current request and pageable, so query parameters in the request context can be retained in pagination links.

The controller should declare filters explicitly and ensure the service applies the same filters when querying:

```java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
PagedModel<OrderResource> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) UUID customerId,
        Pageable pageable) {

    Page<Order> page = service.search(status, customerId, pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

Check the `href` of `next` in tests to confirm filters and sorting are actually preserved. If the application builds custom base links or runs behind a reverse proxy/context path, configure forwarded headers and the base URI properly so links do not point to an internal host.

## Configuring Pageable and Size Limits

Do not allow clients to request arbitrary unbounded page sizes. A request with `size=1000000` can put heavy load on the database and memory. Cap the maximum page size and pick a reasonable default for the payload.

In Spring Boot, you can customize `PageableHandlerMethodArgumentResolver` via the customizer provided by Spring Data. For example, configuration can cap the size and enable 1-based page numbering if required by the API contract:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
class PageableConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableCustomizer() {
        return resolver -> {
            resolver.setMaxPageSize(100);
            resolver.setOneIndexedParameters(true);
        };
    }
}
```

When `setOneIndexedParameters(true)` is enabled, clients send `page=1` for the first page, while Spring Data still represents the internal page index according to `Pageable` rules. Links generated by the assembler must reflect the same resolver configuration. Only enable one-indexed numbering when the API contract explicitly specifies it and all clients understand the numbering scheme.

You can configure query parameter names for page and size if the API uses a different convention. Whenever parameter names or indexing change, test the generated links because clients rely on them for navigation.

## Stable Ordering Across Pages

Offset pagination can produce duplicate or skipped results when data changes between two requests. For example, a client reads page 0 and then a new record is inserted at the top of the list before the client reads page 1; the last element of page 0 may appear again on page 1.

To reduce issues caused by unstable ordering:

- Sort by a meaningful field and add a unique key as a tie-breaker, such as `createdAt,desc` followed by `id,desc`.
- Choose an explicit default order if the client does not send a sort.
- Do not allow clients to sort by arbitrary property names; whitelist allowed sort fields.
- For continuously changing or very large datasets, consider keyset/seek pagination instead of offset pagination.

`PagedResourcesAssembler` works naturally with Spring Data's `Page<T>`. If switching to keyset pagination or cursor tokens, the response can still use `CollectionModel` and custom `next`/`prev` links, but should not assume `totalPages` metadata is always available.

## Page, Slice, and Unpaginated Collections

`Page<T>` provides total elements and total pages; to obtain this, the repository usually runs a count query. `Slice<T>` only indicates whether a next page exists and typically avoids the count query. A `List<T>` carries no pagination metadata.

| Result Type | Metadata | Directly Usable with PagedResourcesAssembler? |
| --- | --- | --- |
| `Page<T>` | Content, page number, size, total elements, total pages | Yes. |
| `Slice<T>` | Content, page number/size, and `hasNext`/`hasPrevious` flags | Not directly via the `Page<T>` overload; requires building links/collection model separately. |
| `List<T>` | Items only | No; page info must be supplied manually or returned as a plain collection. |

If the count query is too expensive, choose `Slice<T>` and expose `self`, `next`, or `prev` links based on `hasNext()`/`hasPrevious()`. Do not populate fake `totalElements` or `totalPages` values just to fit the `PagedModel` structure.

## Testing Pagination Links with MockMvc

Testing HAL responses should verify page metadata, embedded relations, and navigation links. Example with test data containing 5 orders and page size 2:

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
class OrderPaginationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void firstPageContainsNextAndLastLinks() throws Exception {
        mockMvc.perform(get("/api/orders")
                        .param("page", "0")
                        .param("size", "2")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.page.size").value(2))
                .andExpect(jsonPath("$.page.totalElements").value(5))
                .andExpect(jsonPath("$.page.totalPages").value(3))
                .andExpect(jsonPath("$.page.number").value(0))
                .andExpect(jsonPath("$._embedded.orders").isArray())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.first.href").exists())
                .andExpect(jsonPath("$._links.next.href").exists())
                .andExpect(jsonPath("$._links.last.href").exists())
                .andExpect(jsonPath("$._links.prev").doesNotExist());
    }

    @Test
    void lastPageDoesNotContainNextLink() throws Exception {
        mockMvc.perform(get("/api/orders")
                        .param("page", "2")
                        .param("size", "2")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page.number").value(2))
                .andExpect(jsonPath("$._links.prev.href").exists())
                .andExpect(jsonPath("$._links.next").doesNotExist());
    }
}
```

These assertions assume the fixture has exactly 5 orders and the endpoint uses zero-based page indexing. If test data changes, update `totalElements` and `totalPages` to match the fixture. Add tests for empty collections, filters/sorting preserved in the `next` link, and page sizes exceeding the configured limit.

## Common Mistakes

| Issue | Consequence | Fix |
| --- | --- | --- |
| Manually building page JSON and string-concatenated links | Links miss parameters or break when routes change. | Use `PagedResourcesAssembler` with `Page<T>`. |
| Returning `List<T>` when clients need page metadata | Clients cannot determine total pages or how to advance. | Query `Page<T>` and convert to `PagedModel`. |
| Treating `Slice<T>` like `Page<T>` | Lacks total elements/pages to report accurately. | Use separate `next`/`prev` links or use `Page` when counts are required. |
| Not capping `size` | Requests can load excessive amounts of data. | Configure a sensible max page size and default. |
| Sorting without a tie-breaker | Items can duplicate or disappear across pages on equal sort values. | Add a unique field to the sort order. |
| Collection relation varies by class | Clients lack a stable `_embedded` key. | Declare `@Relation` on the resource model. |
| Testing only page metadata | Can miss broken `next`, `prev`, or wrong `href` values. | Assert both `_links` and `_embedded`. |

## Design Principles

- Use `Pageable` to accept pagination requests and `Page<T>` when total element/page counts are needed.
- Use `PagedResourcesAssembler<T>` to convert `Page<T>` into `PagedModel<R>`.
- Pass a `RepresentationModelAssembler<T, R>` so each item carries its own data and links.
- Use a stable collection relation for embedded items, such as `orders`.
- Preserve filters, sorting, and page size in navigation links.
- Cap page size, pick a stable default sort, and whitelist sort fields.
- Use `toEmptyModel(...)` when you need to specify the relation for an empty collection.
- Choose `Slice` or cursor pagination when counts are unneeded or datasets are very large.
- Test page metadata, `_embedded`, boundary links, and actual `href` values.

`PagedResourcesAssembler` bridges Spring Data pagination with Spring HATEOAS hypermedia. It transforms a `Page<T>` into a `PagedModel` containing data, metadata, and links so clients can continue navigating. When a controller pairs it with a resource assembler, clients do not have to calculate the next page or assemble query strings; the server exposes URIs aligned with the current query and pagination configuration.
