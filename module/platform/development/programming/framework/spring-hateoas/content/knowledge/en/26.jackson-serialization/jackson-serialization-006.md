# Serializing page metadata in Spring HATEOAS

When a REST API returns a paginated collection, clients usually need to know the current page, page size, total elements, and total pages. Spring HATEOAS represents this information with `PagedModel.PageMetadata`. When `PagedModel` is serialized into HAL JSON using Jackson and the proper hypermedia configuration, the metadata is exposed in the `page` property alongside `_embedded` and `_links`.

The important step is choosing the right representation before serializing. Spring Data's `Page<T>` is a server-side query result; `PagedModel<T>` is the hypermedia representation intended for clients. `PagedResourcesAssembler` converts `Page<T>` into `PagedModel<T>`, generating page metadata and navigation links. Jackson then serializes the model according to the media type advertised by the API.

## 1. What is page metadata?

Page metadata describes the position and size of a page within the overall result set. In Spring HATEOAS, this metadata is represented by `PagedModel.PageMetadata`.

Primary fields:

| Field | Meaning |
| --- | --- |
| `size` | Maximum number of elements per page. |
| `number` | Current page index, starting from `0` by default. |
| `totalElements` | Total number of elements across the entire result set. |
| `totalPages` | Total number of pages based on page size and element count. |

For example, if there are 53 orders and each page holds at most 20 orders, the metadata for the second page could be:

```json
{
  "size": 20,
  "totalElements": 53,
  "totalPages": 3,
  "number": 1
}
```

`number` is `1` because Spring Data uses 0-based page indexing; this is the second page in ordinary counting. Metadata describes the current page, while links such as `prev` and `next` tell the client how to change pages.

## 2. Distinguishing Page, PageMetadata, and PagedModel

Three types frequently appear in a pagination flow, each with a different responsibility:

| Type | Role |
| --- | --- |
| `Page<T>` | Paginated query result from the data access layer, usually returned by Spring Data. |
| `PagedModel.PageMetadata` | Numbers describing the page: size, number, totalElements, and totalPages. |
| `PagedModel<T>` | Hypermedia representation containing items, page metadata, and collection-level links. |

Do not treat `Page<T>` as a public JSON contract. The internal structure of `Page` can change across Spring Data versions and does not automatically express all hypermedia relations clients need. Convert `Page<T>` into `PagedModel<T>` before returning the response.

`PagedModel` inherits Spring HATEOAS's ability to represent collections and links while retaining page metadata. When serialized as HAL, items usually appear under `_embedded`, links under `_links`, and metadata under `page`.

## 3. HAL JSON structure with page metadata

A HAL response for an order collection might look like:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "first": { "href": "/orders?page=0&size=20" },
    "prev": { "href": "/orders?page=0&size=20" },
    "self": { "href": "/orders?page=1&size=20" },
    "next": { "href": "/orders?page=2&size=20" },
    "last": { "href": "/orders?page=2&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 53,
    "totalPages": 3,
    "number": 1
  }
}
```

This is an illustrative response; the number of items in `_embedded.orders` depends on actual page data, and links depend on the request and query results. Each of the three parts has a distinct purpose:

- `_embedded.orders` contains the representation of each order.
- `_links` lets the client navigate between the collection and pages.
- `page` provides quantitative metadata for the current page.

Clients should use the `next` or `prev` links when changing pages and use the metadata to display information such as "page 2 of 3". They should not compute the next URI solely from `number` and `size`.

## 4. Creating PagedModel manually with PageMetadata

You can create a `PagedModel` directly when you already have a list of representations and metadata:

```java
List<EntityModel<OrderView>> items = orders.stream()
        .map(orderAssembler::toModel)
        .toList();

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        20,  // size
        1,   // number: second page, 0-indexed
        53,  // totalElements
        3    // totalPages
);

PagedModel<EntityModel<OrderView>> model =
        PagedModel.of(items, metadata);
```

The constructor parameter order is `size`, `number`, `totalElements`, `totalPages`. Be careful not to swap `number` and `size`, because both are numeric and the compiler cannot catch this semantic mistake.

When creating the model manually, you are responsible for adding collection-level links:

```java
model.add(Link.of("/orders?page=1&size=20", "self"));
```

The example uses a fixed URI solely to illustrate attaching a link. In a real application, build URIs from controller mappings or an appropriate builder while preserving current filter and sort parameters.

Creating `PageMetadata` manually is appropriate when paginated data comes from a source other than a Spring Data `Page`, or when the application manages its own pagination algorithm. If you already have a `Page<T>`, prefer the assembler to avoid miscalculating metadata and links.

## 5. Converting Page to PagedModel with PagedResourcesAssembler

In Spring MVC integrated with Spring Data, `PagedResourcesAssembler<T>` converts `Page<T>` into `PagedModel` and creates the corresponding navigation links. You can pass a `RepresentationModelAssembler` to convert each element.

Example item assembler:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel()
        );
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderView>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orderService.findAll(pageable);
        return pagedAssembler.toModel(page, assembler);
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

`toModel(page, assembler)` converts each `Order` into an `EntityModel<OrderView>`, creates the `PagedModel`, attaches page metadata, and builds pagination links. This allows the controller to focus on fetching `Page` from the service and returning the representation.

`PagedResourcesAssembler` is provided by Spring Data Web when `Pageable` resolution is enabled. In a typical Spring Boot application, this feature is usually auto-configured; with custom configurations, verify that Spring Data Web is registered.

## 6. How does Jackson serialize page metadata?

When a controller returns `PagedModel` and the request selects HAL JSON, Spring HATEOAS's HTTP converter uses the hypermedia-capable Jackson configuration to serialize the model. `PageMetadata` is represented as a `page` object with `size`, `totalElements`, `totalPages`, and `number` properties.

Overview flow:

```mermaid
flowchart TD
    A[Spring Data Page<Order>] --> B[PagedResourcesAssembler]
    B --> C[PagedModel<EntityModel<OrderView>>]
    C --> D[PageMetadata + links + content]
    D --> E[Jackson HAL serializer]
    E --> F[HAL JSON: _embedded, _links, page]
```

Jackson does not need to serialize `PageImpl` directly to produce the `page` section. The metadata is already explicitly represented in `PagedModel`. This is a useful boundary: the query layer supplies page results; Spring HATEOAS builds the representation; Jackson serializes the representation according to the media type.

If the response only contains a JSON array or a structure lacking `_links`, `_embedded`, and `page` as expected, check the controller's return type, the `Accept` header, and the hypermedia converter handling the response.

## 7. Configuring the HAL converter and Jackson module

Spring HATEOAS requires hypermedia configuration so Jackson knows how to serialize `RepresentationModel`, `Link`, `CollectionModel`, and `PagedModel`. With Spring Boot using the HATEOAS starter, auto-configuration normally registers converters and Jackson modules suitable for the supported media types.

In manual configuration, HAL can be enabled via:

```java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

Client requesting HAL JSON:

```http
GET /orders?page=1&size=20 HTTP/1.1
Accept: application/hal+json
```

The response should have a content type compatible with `application/hal+json`. Do not manually create a new `ObjectMapper` and use it to serialize `PagedModel` if that mapper has not been registered with the required hypermedia modules and configuration. Doing so can cause links and metadata to be serialized as ordinary Java objects or in a non-HAL format.

If the application needs Jackson customization, extend the mapper/converter configuration managed by Spring Boot or Spring HATEOAS instead of replacing the entire default configuration without re-registering hypermedia support.

## 8. Meaning and rules of each metadata value

`size` is the page size used in the query. The last page may contain fewer items than this value; `size` is not the actual number of items present in the response.

`number` is the current page index. With Spring Data's default configuration, the first page is `0`. If an API changes page numbering at the web layer, verify the resolver and generated links so clients receive a consistent convention.

`totalElements` is the total number of elements matching the query, typically calculated after filters are applied. It is not necessarily the total number of rows in the entire table.

`totalPages` is the total number of pages given the page size and total elements. For an empty collection, the page count can be `0`; check your application's empty response and do not assume there is always at least one page.

Metadata and links complement each other. `page` provides numbers for display or calculation; `_links` is the actual source of navigation. When an API uses cursor pagination or URIs with complex query parameters, it is even more important for clients to follow links instead of guessing URLs.

## 9. Metadata does not contain all query information

`PageMetadata` describes page size, page index, total elements, and total pages. It is not a complete description of the entire query.

For example, metadata does not necessarily include:

- Filter conditions such as `status=PENDING`.
- Sort criteria such as `createdAt,desc`.
- Tenant name or data scope.
- Custom query cursors or tokens.

This information is typically reflected in the URIs of pagination links or in data the API exposes separately. When building links manually, preserve query parameters that affect the result. When using `PagedResourcesAssembler`, inspect generated links on requests with filters and sorting to verify that query context is preserved properly.

## 10. Handling empty collections and the last page

For an empty collection, the response can still be a `PagedModel` containing metadata and a self link. Do not return an entirely different JSON shape just because there are no items if the endpoint contract specifies that responses are always paged representations.

On the first page, `prev` is normally absent; on the last page, `next` is normally absent. The `first`, `last`, and `self` links depend on how the assembler builds pagination links and the result state. Base tests on actual responses rather than assuming every relation always appears.

Example test matrix:

| Scenario | number | prev | next |
| --- | ---: | --- | --- |
| First page, multiple pages | `0` | Absent | Present |
| Middle page | `1` or greater | Present | Present |
| Last page | `totalPages - 1` | Present | Absent |
| Single page only | `0` | Absent | Absent |
| No elements | Per empty page metadata | No previous page | No next page |

If a client needs to display "no results", rely on empty content or `totalElements == 0`, not merely on the absence of `next`.

## 11. Customizing serialization of page metadata

In most cases, keep `PagedModel`'s standard `page` structure so clients can rely on a stable contract. If you only need to rename or add a display field, consider creating a separate representation instead of modifying framework classes directly.

For example, if the API needs to add information describing the active filter, a separate metadata wrapper or DTO can be created:

```java
public record OrderPageInfo(
        long size,
        long number,
        long totalElements,
        long totalPages,
        String appliedStatus
) {}
```

A wrapper representation can contain `PagedModel` or use a dedicated model to expose additional information. Carefully consider the final HAL structure so you do not lose `_links`, `_embedded`, or collection relations.

Do not arbitrarily apply `@JsonIgnore` or a custom serializer onto `PagedModel` to hide `page`, as clients may rely on that metadata. If major structural changes are required, treat them as breaking API contract changes and test all affected clients.

## 12. Do not serialize PageImpl directly as an API contract

A controller might return `Page<Order>` directly and Jackson can serialize some properties of that implementation. However, this couples the response to Spring Data internals instead of a deliberately designed hypermedia representation.

Common issues:

- Responses can expose internal details of `PageImpl`.
- Appropriate hypermedia navigation relations are missing.
- The JSON structure can change across library versions.
- Clients must understand Spring Data's structure rather than the API contract.
- It is difficult to add `self`, `next`, `prev`, and business relations consistently.

Convert `Page<T>` to `PagedModel<D>` using `PagedResourcesAssembler` or create `PagedModel` manually when there is a clear reason. This defines a public contract independent of the query result type.

## 13. Testing page metadata with MockMvc

HTTP tests verify that Jackson and the converter serialized `PagedModel` in the right media type. Example:

```java
mockMvc.perform(get("/orders")
        .param("page", "1")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$.page.totalElements").value(53))
    .andExpect(jsonPath("$.page.totalPages").value(3))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray());
```

The relation name `orders` should match the collection relation configured by the application. If page metadata does not appear, check whether the controller returns `PagedModel`, the request selects HAL JSON, and the hypermedia converter is registered.

Additional tests to include:

- First page, middle page, and last page.
- Empty collection and single-page collection.
- Filters and sorts preserved in `prev`/`next` links.
- Self links for individual items and self link for the collection.
- URIs generated correctly behind a reverse proxy if the application uses absolute URIs.
- Clients reading `page` metadata and following links to change pages.

## 14. Checking metadata in unit tests

In addition to HTTP tests, `PagedModel` can be verified in memory before serialization:

```java
PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        20, 1, 53, 3
);

PagedModel<OrderModel> model = PagedModel.of(orderModels, metadata);

assertThat(model.getMetadata().getSize()).isEqualTo(20);
assertThat(model.getMetadata().getNumber()).isEqualTo(1);
assertThat(model.getMetadata().getTotalElements()).isEqualTo(53);
assertThat(model.getMetadata().getTotalPages()).isEqualTo(3);
```

Unit tests confirm that metadata is constructed accurately in the model. They do not replace serialization tests because JSON output also depends on Jackson modules, converters, and media types. Use both test levels to separate model-building errors from serialization errors.

## 15. Common mistakes when serializing page metadata

**Returning `Page<T>` directly.** Use `PagedModel<T>` as the public representation to control metadata and hypermedia links.

**Confusing 1-based page indexing.** Spring Data defaults to `0` for the first page. Check `number` and the `page` URI parameter in the response.

**Swapping PageMetadata parameter order.** The constructor takes `size`, `number`, `totalElements`, `totalPages`. Write assertions for each field to catch mistakes.

**Checking only `page` and ignoring links.** Metadata does not replace `prev`, `next`, or `self`. Clients should navigate via advertised URIs.

**Creating an ObjectMapper manually without HATEOAS modules.** The mapper may fail to serialize links and models as HAL. Use the Spring-managed converter/configuration or register full hypermedia support.

**Confusing `size` with actual item count.** The last page may have fewer items than `size`; `size` describes the page capacity.

**Assuming page metadata carries filters and sorts.** Those parameters are typically preserved in links or described separately, not inside the four basic metadata fields.

**Not testing empty pages.** Empty responses still need to conform to the representation contract and omit navigation links to nonexistent pages.

## 16. Practice exercise and completion criteria

Build a paginated `GET /orders` endpoint and serialize metadata using Jackson:

1. Create a service returning `Page<Order>` from a Spring Data repository.
2. Create an `OrderModelAssembler` converting each `Order` into an `EntityModel<OrderView>` with a self link.
3. Use `PagedResourcesAssembler.toModel(page, assembler)` in the controller.
4. Request `application/hal+json` and verify the response contains `_embedded`, `_links`, and `page`.
5. Confirm `size`, `number`, `totalElements`, and `totalPages` match the source `Page`.
6. Test the first page, middle page, last page, and empty collection.
7. Add filtering and sorting, verifying pagination links preserve query parameters.
8. Write unit tests for `PageMetadata` and integration tests for JSON output.
9. Try returning `Page<T>` directly in a test to observe the difference compared to `PagedModel`.
10. Verify clients can follow `next` and `prev` links without assembling URLs manually.

You have mastered serializing page metadata when you can convert `Page<T>` into `PagedModel`, construct metadata in the right parameter order, configure the Jackson/HAL converter, inspect the `page` object in JSON, and test both metadata and pagination links together. This enables your API to expose pagination data that is stable, easy to consume, and decoupled from Spring Data internals.

## Official references

- [Spring HATEOAS Reference Documentation – Paged Resources](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
- [PagedModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
- [PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring HATEOAS Reference Documentation – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
