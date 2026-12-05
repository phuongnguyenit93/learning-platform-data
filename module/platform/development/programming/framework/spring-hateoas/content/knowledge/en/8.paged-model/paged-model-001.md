# What is PagedModel

`PagedModel<T>` in Spring HATEOAS represents a collection of resources split across multiple pages. In addition to the elements of the current page, the model can carry pagination metadata and links for the client to navigate to the first, previous, current, next, or last page.

When building a REST API with Spring HATEOAS, `PagedModel` helps return large lists in chunks and advertises how to navigate right inside the response. The client reads the pagination links provided by the server, rather than constructing query parameters itself or guessing the next page.

## Objectives

After this lesson, you will be able to:

- Explain the role of `PagedModel<T>` and pagination metadata.
- Distinguish between `PagedModel`, `CollectionModel`, and Spring Data's `Page<T>`.
- Manually create a `PagedModel` from content, metadata, and links.
- Use `PagedResourcesAssembler` to convert `Page<T>` into `PagedModel`.
- Integrate pagination into a Spring MVC controller and return HAL.
- Test page metadata, content, and navigation links.

## Why does an API need pagination?

Suppose a system has hundreds of thousands of orders. If the `GET /orders` endpoint returns all records in a single response, the server has to read and serialize a large amount of data, the network transfers a lot of data, and the client has to process a collection that may exceed its display needs.

Pagination limits each response to a portion of the collection. For example, a client requests the first page with 20 orders:

```http
GET /orders?page=0&size=20 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

The next page can be requested using `page=1`. However, the client does not need to infer that URI if the response already provides the `next` relation. The server can change how URLs are built, cap page sizes, or add filter parameters while the client still navigates by following links.

## What is `PagedModel<T>`?

`PagedModel<T>` is a Spring HATEOAS representation type for a paginated collection. It extends `CollectionModel<T>`, so in addition to elements it can also carry links. The key addition is metadata describing the current page and the entire collection.

A `PagedModel` typically contains three parts:

- **Content:** the elements belonging to the current page. Each element can be an `EntityModel<T>` to carry its own links.
- **Page metadata:** page size, current page index, total number of elements, and total number of pages.
- **Pagination links:** navigation links such as `first`, `prev`, `self`, `next`, and `last`.

Example metadata structure:

```json
{
  "page": {
    "size": 20,
    "totalElements": 53,
    "totalPages": 3,
    "number": 0
  }
}
```

In Spring Data, the `page` index usually starts at `0`. With 53 elements and a page size of 20, the server has 3 pages: page 0 contains up to 20 elements, page 1 contains up to 20 elements, and page 2 contains 13 elements.

## Distinguishing `Page`, `PagedModel`, and `CollectionModel`

These types have related roles but belong to different layers of responsibility:

| Type | Role | Where typically used |
|---|---|---|
| `Page<T>` | Query result containing content and Spring Data pagination metadata | Repository and service layer |
| `PagedModel<T>` | Hypermedia representation containing content, page metadata, and links | API response |
| `CollectionModel<T>` | Representation for a collection with links, not requiring pagination metadata | API response for a collection |
| `Slice<T>` | A slice of data, typically indicating whether a next page exists without requiring total element count | Query layer when total page count is not needed |

`Page<T>` is a data query result. `PagedModel<T>` is how that result is exposed over a hypermedia API. `PagedResourcesAssembler` bridges these two layers. Do not use `CollectionModel` when the client needs to know the total number of pages or needs pagination navigation links.

## Creating `PagedModel` manually

Once you have a content list and metadata, you can create a model using `PagedModel.of(...)`:

```java
import java.util.List;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
record OrderView(long id, String status, long total) {
}

List<OrderView> content = List.of(
    new OrderView(42L, "NEW", 1_250_000L),
    new OrderView(43L, "CONFIRMED", 980_000L)
);

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
    2,   // size: maximum number of elements per page
    0,   // number: current page index, starting from 0
    4,   // totalElements: total number of elements
    2    // totalPages: total number of pages
);

PagedModel<OrderView> model = PagedModel.of(
    content,
    metadata,
    Link.of("https://api.example.test/orders?page=0&size=2", "self"),
    Link.of("https://api.example.test/orders?page=1&size=2", "next"),
    Link.of("https://api.example.test/orders?page=1&size=2", "last")
);
```

The `PageMetadata` constructor takes `size`, `number`, `totalElements`, and `totalPages` in that order. Each `Link` provides a URI together with a relation. This example has two elements on the first page, four elements in total, and two pages. This is the manual way of creating a model; the application must ensure the metadata is accurate and only add valid links. The example above is on the first page, so there is no `prev`.

In applications using Spring Data, you should generally obtain metadata directly from `Page<T>` and use `PagedResourcesAssembler` to generate pagination links. This reduces the risk of miscalculating page counts or omitting query parameters.

## Integrating Spring Data and `PagedResourcesAssembler`

With Spring Boot, add the HATEOAS dependency and a Spring Data starter matching your datastore. For example, using JPA:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
}
```

Spring Data provides `Page<T>`, `Pageable`, `PageRequest`, and `PagedResourcesAssembler`. Spring Data web integration registers the mechanism for parsing `page`, `size`, and `sort` parameters and provides the assembler to controllers. Spring Boot usually auto-configures this when the corresponding starter is present; manually configured Spring MVC applications may need to enable `@EnableSpringDataWebSupport`.

### Declaring the entity, DTO, and assembler for the example

The following example uses a JPA entity with fields `id`, `status`, `createdAt`, and `total`. The DTO is annotated with `@Relation` to name the collection in HAL. The assembler converts the entity into `EntityModel<OrderView>` and builds the detail link for each order.

```java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String status;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private long total;

    protected Order() {
    }

    Long getId() { return id; }
    String getStatus() { return status; }
    Instant getCreatedAt() { return createdAt; }
    long getTotal() { return total; }
}

```

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
            order.getId(), order.getStatus(), order.getTotal()
        );

        return EntityModel.of(
            view,
            linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel()
        );
    }
}
```

### Repository returning `Page<T>`

Example repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<Order, Long> {
    Page<Order> findByStatus(String status, Pageable pageable);
}
```

Spring Data accepts `Pageable` to query a portion of the data. The `Page<Order>` object contains the content of the current page, page number, page size, total number of elements, and total number of pages. With JPA queries, retrieving the total number of elements usually requires an additional count query.

### Converting `Page<T>` into `PagedModel<T>`

`PagedResourcesAssembler<T>` resides in the `org.springframework.data.web` package. The class name remains `PagedResourcesAssembler` even though the current representation type is `PagedModel`.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.data.web.PageableDefault;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository orders;
    private final OrderModelAssembler orderAssembler;

    OrderController(OrderRepository orders, OrderModelAssembler orderAssembler) {
        this.orders = orders;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderView>> all(
            @PageableDefault(size = 20, sort = {"createdAt", "id"}, direction = Sort.Direction.DESC)
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orders.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        return orderAssembler.toModel(orders.findById(id).orElseThrow());
    }
}
```

`OrderModelAssembler` is a `RepresentationModelAssembler<Order, EntityModel<OrderView>>`: it converts each `Order` into an `EntityModel<OrderView>` and creates a `self` link for each order. `PagedResourcesAssembler` takes `Page<Order>`, invokes the assembler for each element, preserves pagination metadata, and adds navigation links.

`@PageableDefault` sets default values for requests that omit parameters. Clients can still request a different page, for example `/orders?page=1&size=10`. If filtering by status is needed, you can accept an additional `status` parameter and call `findByStatus(status, pageable)`.

### HAL response structure

The response for the first page might have the following structure (the collection relation name depends on the model's relation configuration):

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "NEW",
        "_links": {
          "self": { "href": "https://api.example.test/orders/42" }
        }
      },
      {
        "id": 43,
        "status": "CONFIRMED",
        "_links": {
          "self": { "href": "https://api.example.test/orders/43" }
        }
      }
    ]
  },
  "_links": {
    "first": { "href": "https://api.example.test/orders?page=0&size=20" },
    "self": { "href": "https://api.example.test/orders?page=0&size=20" },
    "next": { "href": "https://api.example.test/orders?page=1&size=20" },
    "last": { "href": "https://api.example.test/orders?page=2&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 53,
    "totalPages": 3,
    "number": 0
  }
}
```

On the first page, the response does not have `prev`; on the last page, the response does not have `next`. The `first`, `prev`, `self`, `next`, and `last` links are generated based on the current page position. The relation name inside `_embedded` can be customized with the `@Relation` annotation on the representation type or with appropriate relation configuration.

Example relation definition for the DTO:

The `OrderView` DTO was already annotated with `@Relation(itemRelation = "order", collectionRelation = "orders")` in the manual model creation section. Therefore, the collection relation is advertised as `orders`, allowing clients to read elements in `_embedded.orders` consistently.

## How clients navigate pages

Clients should start from the entry point or the provided list URI, and then read the `next` relation to fetch the subsequent page. When the server changes URI structure or adds query parameters, the client still uses the links returned by the server.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring API
    C->>S: GET /orders?page=0&size=20
    S-->>C: PagedModel with self, next, last, and page metadata
    C->>S: GET href of next
    S-->>C: PagedModel of next page with prev, self, next (if more)
    C->>S: GET href of next
    S-->>C: PagedModel of last page with prev, self, and last
```

Clients should not assume every response has `next` or `prev`. If there is no `next` link, there are no further pages for the current result. If there is no `prev` link, the client is on the first page or the server does not advertise that link.

## Pagination and sorting parameters

Spring Data Web typically maps the following query parameters:

| Parameter | Meaning | Example |
|---|---|---|
| `page` | Page index, starting from 0 | `page=2` |
| `size` | Requested number of elements per page | `size=25` |
| `sort` | Sort field and direction | `sort=createdAt,desc` |

Multiple `sort` parameters can be passed, for example `sort=status,asc&sort=createdAt,desc`. Stable sort order is very important: if multiple records share the same `createdAt`, you should add a discriminating field like `id` as a secondary criterion to prevent records from jumping between pages.

The server needs to cap the maximum page size so clients cannot request an excessively large page. You can configure `PageableHandlerMethodArgumentResolver` or set `spring.data.web.pageable.max-page-size` depending on the Spring Boot version in use. Only allow sorting by fields supported by the API; do not pass arbitrary client-supplied property names directly into dynamic queries without validation.

Example request with filtering and sorting:

```http
GET /orders?status=NEW&page=0&size=10&sort=createdAt,desc&sort=id,desc
Accept: application/hal+json
```

When following the `next` link, the client should use the exact URI provided by the server to preserve filter and sort parameters. Do not rebuild the URI from only `page` and `size`, as that can drop other query criteria.

## `Page<T>` or `Slice<T>`?

`Page<T>` typically provides the total number of elements and total number of pages. To obtain those numbers, the database usually needs to execute a count query. For very large tables or complex queries, a count query can incur significant cost.

`Slice<T>` usually only needs to know whether a next slice of data exists. It fits well when the UI only needs a "Load more" or "Next" button, without displaying "page 2 of 30". Because `PagedModel` has total page metadata, do not fill in a fake total count when the data source only returns `Slice`. You can expose a collection model with a manually built `next` link, or design a cursor-based pagination representation suited to your needs.

Offset pagination (`page`, `size`) is easy to integrate and navigate to any page, but data changes between queries can cause elements to be duplicated or skipped. For continuously changing data streams or very large datasets, cursor/keyset pagination may be more suitable. In that case, the cursor is a server-issued continuation token and the client continues using the link URI returned by the server.

## Testing `PagedModel` with MockMvc

Testing a paginated endpoint should verify metadata, content, and links. The example below assumes the test application has loaded 53 orders and the endpoint uses the `orders` relation:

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
class OrderPaginationIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsPagedOrdersWithNavigationLinks() throws Exception {
        mockMvc.perform(get("/orders")
                .param("page", "0")
                .param("size", "20")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.page.size").value(20))
            .andExpect(jsonPath("$.page.number").value(0))
            .andExpect(jsonPath("$.page.totalElements").value(53))
            .andExpect(jsonPath("$.page.totalPages").value(3))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.next.href").exists())
            .andExpect(jsonPath("$._links.last.href").exists())
            .andExpect(jsonPath("$._embedded.orders").isArray());
    }
}
```

This is an integration test; the test fixture must load exactly 53 orders before the request is made and configure the collection relation as `orders`. You should also test middle and last pages: a middle page has both `prev` and `next`, the last page has no `next`, and the first page has no `prev`. If data is loaded via a repository, isolate the fixture so results do not depend on data from other environments.

A full navigation test can read the `next` URI from the first response, send a request to that URI, and assert that the `number` metadata increments. This tests that the client can follow hypermedia links, rather than just checking a hardcoded URL string.

## Common pitfalls

| Pitfall | Consequence | How to handle |
|---|---|---|
| Returning the entire collection in one response | Large response, high memory and bandwidth usage | Paginate from the query layer |
| Confusing `Page<T>` with `PagedModel<T>` | Mixing query results with API representation | Use `PagedResourcesAssembler` to convert Page into PagedModel |
| Calculating `totalPages` inconsistently by hand | Metadata does not match actual element count | Use metadata from `Page<T>` |
| Generating a `next` link on the last page | Client navigates to an unexpectedly empty page | Only advertise valid links for the current page |
| Dropping query filters when building the next page link | Client loses search criteria | Use `PagedResourcesAssembler` or preserve query parameters |
| Allowing an excessively large `size` | Queries and responses can become too heavy | Enforce a page size limit |
| Unstable sorting | Records may be duplicated or skipped across pages | Add a unique sort criterion as a tie-breaker |
| Using `Page` when total page count is not needed | Unnecessary count query is executed | Consider `Slice` or cursor pagination |

## Key takeaways

`PagedModel<T>` is the hypermedia representation for a page of data, consisting of content, metadata, and navigation links. Spring Data's `Page<T>` holds the query result and pagination info; `PagedResourcesAssembler` converts that result into `PagedModel`, creates page links, and uses a dedicated assembler to represent each element. Clients should follow `first`, `prev`, `self`, `next`, and `last` from the response, while preserving filters and sort order. Cap page sizes, choose a stable sort order, and consider `Slice` or cursor pagination when total page counts are unnecessary or data changes continuously.
