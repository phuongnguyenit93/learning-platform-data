# Pageable and PagedModel

APIs often have to return collections with large numbers of elements such as orders, customers, or transaction histories. Returning all data in a single response causes payload size to grow over time, slows down clients, and consumes server memory. Pagination splits a collection into small chunks, letting clients request only the portion of data they need to view.

In Spring MVC, Pageable describes the client's pagination and sorting request. Spring Data uses that information to produce Page<T>, which holds page content along with metadata about total element counts. Spring HATEOAS provides PagedModel<T> to represent a collection with pagination and navigation links. PagedResourcesAssembler connects Page<T> with a resource assembler, creating PagedModel<EntityModel<...>> along with links such as first, prev, next, and last.

This lesson explains how these types work together, how to integrate pagination into controllers, how to read HAL responses, and how to test metadata as well as navigation links.

## 1. Why does an API need pagination?

Suppose a system has hundreds of thousands of orders. If the GET /api/orders endpoint returns all orders in a single call, the server must query and serialize a huge collection. The client must also download and process data that the user may never view.

Pagination limits the number of elements in one response. A client can request:

~~~http
GET /api/orders?page=0&size=20
Accept: application/hal+json
~~~

The request above asks for the first page, with up to 20 elements per page. The client can follow the next link in the response to reach the subsequent page.

Pagination helps:

- Limit response size and the amount of data processed each time.
- Reduce latency when the client only needs to view part of a collection.
- Allow the server to query data in chunks rather than loading everything.
- Expose metadata so clients know how much data remains.
- Provide navigation links so clients can continue without manually building URLs.

Pagination does not automatically make queries fast. If a query lacks suitable indexes, sorts on an expensive column, or uses a very large offset, performance can still degrade. Design queries and indexes to match how the API filters, sorts, and paginates.

## 2. Pageable, Page, and PageMetadata

Spring Data and Spring HATEOAS provide types with distinct roles:

| Type | Role |
| --- | --- |
| Pageable | Describes page number, page size, and sort order to fetch |
| PageRequest | A way to construct a concrete Pageable object |
| Page<T> | Holds page content, pagination info, and total element count |
| Slice<T> | Holds a slice of data and whether a next page exists |
| PagedModel<T> | Hypermedia model holding content, page metadata, and navigation links |
| PagedResourcesAssembler<T> | Converts Page<T> into PagedModel and generates pagination links |

### Pageable

Pageable describes a pagination request. The main fields include:

- pageNumber: page index, starting from 0.
- pageSize: maximum desired elements per page.
- sort: sort criteria, consisting of property and ascending or descending direction.

Pageable can be created in code:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Direction.DESC, "createdAt")
);
~~~

This snippet requests the first page, at most 20 elements, sorted by createdAt descending. In a Spring MVC controller, Spring Data Web can convert query parameters into Pageable automatically.

### Page

Page<T> holds the current page's data and overall information about the result set. Commonly used methods:

| Method | Meaning |
| --- | --- |
| getContent() | List of elements on the page |
| getNumber() | Current page index, starting from 0 |
| getSize() | Requested page size |
| getNumberOfElements() | Actual number of elements on the page |
| getTotalElements() | Total number of elements matching the query |
| getTotalPages() | Total number of pages |
| hasNext() | Whether a next page exists |
| hasPrevious() | Whether a previous page exists |

For example, a query has 53 orders, page size is 20, and the client requests page number 1. The result may contain 20 orders, 53 total elements, and 3 pages. Since page indices start at 0, page number 1 is the second page in ordinary counting.

### PageMetadata in PagedModel

PagedModel exposes page metadata via PageMetadata. Main fields include:

| Field | Meaning |
| --- | --- |
| size | Page size |
| totalElements | Total number of elements |
| totalPages | Total number of pages |
| number | Current page index, starting from 0 |

Metadata helps clients display page numbers, result counts, and navigation state. Clients do not need to compute total pages from available data if the server already advertises that information.

## 3. How do PagedModel and CollectionModel differ?

CollectionModel<T> represents a collection of resources and can carry links. It does not require pagination metadata.

PagedModel<T> is specifically for paginated collections. In addition to content and links, it carries metadata about page size, total elements, total pages, and current page.

| Characteristic | CollectionModel | PagedModel |
| --- | --- | --- |
| Collection representation | Yes | Yes |
| Hypermedia links | Yes | Yes |
| Standard pagination metadata | Optional | Yes |
| Suitable for large collections | Usable if managing pagination manually | Suitable when metadata and page navigation are needed |

When an endpoint returns an unpaginated list, CollectionModel<EntityModel<OrderDto>> is the right choice. When an endpoint accepts Pageable and needs to expose page information, use PagedModel<EntityModel<OrderDto>>.

## 4. Creating an assembler for page elements

PagedResourcesAssembler needs a RepresentationModelAssembler to convert each object in Page<T> into a hypermedia model. Therefore, first build an assembler for a single resource.

Order DTO:

~~~java
import java.time.Instant;

import org.springframework.hateoas.server.core.Relation;

@Relation(collectionRelation = "orders")
public record OrderDto(
        Long id,
        String status,
        Instant createdAt
) {
}
~~~

The Relation annotation specifies the collection relation name in the hypermedia representation. This name lets the HAL response use _embedded.orders instead of relying on a default name inferred from the data type.

Assembler:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.id(),
                order.status().name(),
                order.createdAt()
        );

        return EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel()
        );
    }
}
~~~

The example assumes the Order class has id(), status(), and createdAt() methods. OrderController.one(id) is the detail endpoint. Each element on the page will be converted by the assembler into EntityModel<OrderDto> with a self link.

The assembler only builds representations and links. Querying data, checking permissions, and enforcing business rules belong in the service.

## 5. Integrating Pageable and PagedResourcesAssembler into a controller

Suppose the service has a method returning Page<Order>:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderService {
    Page<Order> findAll(Pageable pageable);
    Order getRequired(Long id);
}
~~~

The controller can accept Pageable and PagedResourcesAssembler as method parameters:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.data.web.PageableDefault;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler
    ) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderDto> one(@PathVariable Long id) {
        return orderAssembler.toModel(orderService.getRequired(id));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public PagedModel<EntityModel<OrderDto>> all(
            @PageableDefault(
                    size = 20,
                    sort = "createdAt",
                    direction = Sort.Direction.DESC
            ) Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler
    ) {
        Page<Order> page = orderService.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
~~~

Spring Data Web converts query parameters into Pageable. PageableDefault sets default values when the client omits parameters: size 20, sorted by createdAt descending. If the client supplies page, size, or sort, the resolver uses those valid values according to configuration.

PagedResourcesAssembler<Order> receives Page<Order> and OrderModelAssembler. It converts elements into EntityModel<OrderDto>, creates a PagedModel, and adds page navigation links based on the current request.

Clients can call:

~~~http
GET /api/orders?page=1&size=20&sort=createdAt,desc
Accept: application/hal+json
~~~

page=1 is the second page since indexing starts at 0. size=20 requests up to 20 elements. sort=createdAt,desc requests sorting by creation time descending.

## 6. HAL representation of PagedModel

When Spring HATEOAS serializes PagedModel to HAL, the response usually has three parts:

- _embedded: resources on the current page.
- _links: links to the current page and related pages.
- page: pagination metadata.

Illustrative response example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 101,
        "status": "PAID",
        "createdAt": "2026-11-20T08:30:00Z",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/101"
          }
        }
      },
      {
        "id": 102,
        "status": "PENDING",
        "createdAt": "2026-11-20T08:10:00Z",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/102"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders?page=1&size=20&sort=createdAt,desc"
    },
    "first": {
      "href": "https://api.example.com/api/orders?page=0&size=20&sort=createdAt,desc"
    },
    "prev": {
      "href": "https://api.example.com/api/orders?page=0&size=20&sort=createdAt,desc"
    },
    "next": {
      "href": "https://api.example.com/api/orders?page=2&size=20&sort=createdAt,desc"
    },
    "last": {
      "href": "https://api.example.com/api/orders?page=2&size=20&sort=createdAt,desc"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 53,
    "totalPages": 3,
    "number": 1
  }
}
~~~

This is a structural example, not fixed URLs or numbers. PagedResourcesAssembler generates links based on the actual page. The first page has no prev; the last page has no next. The first, prev, next, and last links only appear when meaningful for the current position.

Metadata in page indicates the current page has index 1, size 20, 53 total orders, and 3 pages. The client can use _links.next.href to continue without calculating the URL itself.

## 7. Clients navigating via pagination links

Hypermedia clients should use link relations rather than constructing URLs themselves. Typical workflow:

1. Call a known collection URI or a provided entry-point URI.
2. Read _embedded.orders to display the current page's orders.
3. Read page to display page numbers and total results if needed by the UI.
4. If _links.next is present, allow the user to advance to the next page.
5. When going back, use _links.prev or _links.first.

Not every page has all links. Clients must check for relation presence before showing navigation controls. If a client does not recognize an extension relation, it can ignore it while still processing standard relations it understands.

An important point is that links may carry query parameters, context paths, or hosts different from what the client assumes. Use the URI returned by the server according to the application's security policy. Avoid simply replacing the page value in the current URL string, as that can drop size, sort, or filters.

## 8. Combining pagination with filtering and sorting

A collection often needs filtering by status, customer, or date range. Example:

~~~http
GET /api/orders?status=PENDING&page=0&size=20&sort=createdAt,desc
Accept: application/hal+json
~~~

The controller can accept filters and Pageable:

~~~java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
public PagedModel<EntityModel<OrderDto>> all(
        @RequestParam(required = false) OrderStatus status,
        @PageableDefault(size = 20) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler
) {
    Page<Order> page = orderService.findAll(status, pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
~~~

The service applies filters before paginating:

~~~java
Page<Order> findAll(OrderStatus status, Pageable pageable);
~~~

Logically, the order of operations is to filter the result set, sort the result set, and then take the elements of the requested page. Total elements in Page must reflect the filtered set, not the total number of orders across the entire system.

When using filters, verify that assembler-generated links retain required filter parameters under your application's Spring Data Web configuration. Test next and prev links with real query filters. If the application uses custom link generation or custom parameters, ensure pagination links keep carrying that query context.

## 9. Capping page size and controlling sorting

Clients should not be allowed to request arbitrary page sizes. A request with size=1000000 can force the server to query, allocate memory, and serialize an excessively large volume of data.

Set a maximum size limit on the Pageable resolver or validate input values at the API layer. Default values should align with representation size and system query capacity. For public endpoints, document the limit in API docs and return consistent input errors when clients exceed it if that is application policy.

Sorting must also be controlled. sort typically references properties of the persistence or domain model. Do not let clients arbitrarily sort by any internal property. Allow only API-supported fields, map public sort names to appropriate query properties, and reject or ignore invalid criteria according to defined policy.

For large datasets, offset pagination can become expensive on very deep pages. In such cases, keyset pagination or cursor pagination may be more suitable. These approaches use sort key values as continuation points instead of skipping large numbers of records. However, cursor contracts must be designed separately; page-number-based Pageable and PagedModel do not automatically turn into cursor pagination.

## 10. Page and Slice: choosing the right query type

Page<T> usually requires the total element count to provide totalElements and totalPages. With relational databases, this normally entails an extra count query alongside the query fetching page content. On large datasets or complex queries, counting cost can be significant.

Slice<T> only needs to know whether a next element exists. It typically fetches one extra element to determine hasNext, without calculating total elements or total pages. This can lower cost when the UI only needs a "Next" button or infinite scrolling.

| Need | Suitable type |
| --- | --- |
| Need total result count and total pages | Page<T> |
| Only need to know if a next page exists | Slice<T> |
| Need hypermedia representation with total page metadata | PagedModel<T> built from Page<T> |
| Using cursor to advance through very large datasets | Design custom cursor model and links |

PagedResourcesAssembler is designed to convert Page<T> into PagedModel. If using Slice<T>, the application can create its own hypermedia model with appropriate navigation links, but must not populate total elements or total pages when the system lacks that information.

## 11. Testing PagedModel with MockMvc

Testing paginated endpoints should verify status code, media type, page content, metadata, and navigation links.

Example test slice:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void returnsPagedOrdersWithMetadataAndNavigationLinks() throws Exception {
        Order order = new Order(
                101L,
                OrderStatus.PAID,
                Instant.parse("2026-11-20T08:30:00Z")
        );

        Pageable pageable = PageRequest.of(
                1,
                20,
                Sort.by(Sort.Direction.DESC, "createdAt")
        );
        Page<Order> page = new PageImpl<>(
                List.of(order),
                pageable,
                53
        );
        when(orderService.findAll(any(Pageable.class))).thenReturn(page);

        mockMvc.perform(get("/api/orders")
                        .param("page", "1")
                        .param("size", "20")
                        .param("sort", "createdAt,desc")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.page.number").value(1))
                .andExpect(jsonPath("$.page.size").value(20))
                .andExpect(jsonPath("$.page.totalElements").value(53))
                .andExpect(jsonPath("$.page.totalPages").value(3))
                .andExpect(jsonPath("$._embedded.orders[0].id").value(101))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.first.href").exists())
                .andExpect(jsonPath("$._links.prev.href").exists())
                .andExpect(jsonPath("$._links.next.href").exists())
                .andExpect(jsonPath("$._links.last.href").exists());
    }
}
~~~

This is an illustrative example. Order, OrderStatus, OrderService, controller, and assembler need to be defined in the application package. @Import registers the assembler in the test slice; the service is mocked to control query results.

Boundary tests should be added:

| Case | What to verify |
| --- | --- |
| First page | No prev link; next link present if more data exists |
| Middle page | Both prev and next present |
| Last page | No next link |
| Empty collection | Metadata reflects zero results and HAL structure is valid |
| Over-limit size | Behavior matches page size cap policy |
| Filters combined with pagination | Metadata and links preserve filter criteria |
| Invalid sort | Rejected or handled per published allowlist |

Avoid locking tests to hardcoded hostnames or ports. Assert relation existence and key query parameters in links. For navigation links, verify the URI actually points to the collection endpoint and preserves pagination or filter context.

## 12. Common pitfalls

**Returning the entire collection unbounded.** Large data increases query cost, memory usage, and transfer time. Cap results and provide pagination when appropriate.

**Confusing page index as 1-based.** Spring Data uses zero-based page indexing. Page 0 is the first page, and page 1 is the second page.

**Using CollectionModel when pagination metadata is needed.** CollectionModel does not provide standard page metadata. Use PagedModel when total elements, total pages, and navigation links are required.

**Manually assembling next and prev links.** Hand-crafting URLs easily drops sorting, filters, or context paths. Use PagedResourcesAssembler to generate links from the request and page result.

**Not capping page size.** Clients could request too much data. Configure appropriate default and maximum sizes.

**Allowing sorting on any property.** Persistence property names are not necessarily part of the public contract. Control the list of sortable fields and map them to queries.

**Using Page even when total element count is unnecessary.** Count queries can be costly. If the client only needs to know whether more items follow, consider Slice or cursor pagination.

**Not testing links on first and last pages.** Navigation relations depend on page position. Test each boundary case explicitly.

## 13. Key takeaways

Pageable describes the page, size, and sort requested by the client. Spring Data uses it to produce Page<T>, holding content and total element count. Spring HATEOAS uses PagedModel<T> to represent a collection with page metadata and navigation links. PagedResourcesAssembler<T> converts Page<T> into PagedModel by combining results with a per-resource RepresentationModelAssembler.

In the controller, accept Pageable and PagedResourcesAssembler, query the service for Page<T>, and call toModel(page, assembler). HAL represents content in _embedded, navigation links in _links, and metadata in page. Clients should follow first, prev, next, or last advertised by the server instead of building URLs themselves.

Cap page sizes, control sortable fields, preserve filters in pagination links, and choose Page, Slice, or cursor pagination based on metadata needs and query cost. Test content, metadata, and link behavior on the first page, middle pages, and last page so the pagination contract works reliably.
