# Pagination Information PageMetadata

When a REST API returns a list with many elements, the server usually splits the results into pages to limit the amount of data transmitted over the network. Clients need to know the page size, current page position, total number of elements, and total number of pages to render UI controls or decide whether they can continue navigating.

Spring HATEOAS represents this information using PagedModel, where PageMetadata holds the page metadata. Metadata helps clients understand the pagination state at the moment the response was generated. Links such as first, prev, self, next, and last provide navigation paths to related pages.

This lesson focuses on PagedModel.PageMetadata: the meaning of each field, how Spring Data converts Page into PagedModel, how to construct metadata manually, how to read HAL responses, and how to test the pagination contract.

## 1. What Problem Does PageMetadata Solve?

Suppose the /api/orders endpoint has 53 orders and a client requests the second page with a size of 20 elements:

~~~http
GET /api/orders?page=1&size=20
Accept: application/hal+json
~~~

The client needs to know:

- What is the size of each page?
- What is the index of the current page?
- How many elements exist in the entire result set?
- How many total pages are there?
- Is there a previous or next page?

PageMetadata answers the first four questions. The navigation links in PagedModel answer the last question and give the client URIs to continue querying.

Clients should not be forced to infer the next page URI solely from the page number. The server may change how parameters are represented, add filters, or change endpoint structure. Clients should follow the links published by the server.

## 2. Structure of PageMetadata

PageMetadata is a nested type inside PagedModel:

~~~java
PagedModel.PageMetadata
~~~

It holds four values:

| Field | Meaning |
| --- | --- |
| size | The requested or applied page size |
| number | Current page index, starting from 0 |
| totalElements | Total number of elements across the entire result set matching the query |
| totalPages | Total number of pages required to hold those elements |

The constructor takes parameters in the order:

~~~java
new PagedModel.PageMetadata(
        size,
        number,
        totalElements,
        totalPages
);
~~~

This parameter order is easy to mix up because JSON typically displays totalElements and totalPages before number. When creating metadata manually, remember the constructor order is size, number, totalElements, totalPages.

## 3. Metadata Calculation Example

Suppose a query has 53 orders and the client requests 20 orders per page. The number of pages required is:

\[
\text{totalPages} =
\left\lceil \frac{\text{totalElements}}{\text{size}} \right\rceil
= \left\lceil \frac{53}{20} \right\rceil = 3
\]

The pages have indexes from 0 to 2:

| Page Index | Position Displayed to User | Element Count |
| ---: | ---: | ---: |
| 0 | Page 1 | 20 |
| 1 | Page 2 | 20 |
| 2 | Page 3 | 13 |

If the client is viewing the second page, the metadata is:

~~~java
PagedModel.PageMetadata metadata =
        new PagedModel.PageMetadata(
                20,  // size
                1,   // number: second page, zero-based index
                53,  // totalElements
                3    // totalPages
        );
~~~

size remains 20 on the last page even though the last page only contains 13 elements. This is the page size applied to the query, not the actual number of elements in the current collection.

## 4. Distinguishing Page, Pageable, PageMetadata, and PagedModel

These types are related but hold distinct responsibilities:

| Type | Role |
| --- | --- |
| Pageable | Describes pagination and sorting requests from the client |
| Page<T> | Spring Data paginated query result, including content and page info |
| PageMetadata | Pagination metadata exposed in the representation |
| PagedModel<T> | Hypermedia representation containing content, links, and page metadata |

Typical flow:

~~~mermaid
flowchart TD
    A["HTTP request: page, size, sort"] --> B["Pageable"]
    B --> C["Repository / Service"]
    C --> D["Page<Order>"]
    D --> E["PagedResourcesAssembler"]
    E --> F["PagedModel<EntityModel<OrderDto>>"]
    F --> G["HAL response: _embedded, _links, page"]
~~~

Pageable is the query input. Page is the result from the data layer. PagedResourcesAssembler converts that result into a hypermedia representation. PageMetadata is placed inside PagedModel to describe the response's pagination state.

Do not return raw Page<Entity> directly from a controller if the API needs a stable hypermedia contract. Using DTOs and assemblers separates persistence structure from the public representation.

## 5. How PageMetadata Appears in a HAL Response

A response for the second page can have this structure:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 21,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/21"
          }
        }
      }
    ]
  },
  "_links": {
    "first": {
      "href": "https://api.example.com/api/orders?page=0&size=20"
    },
    "prev": {
      "href": "https://api.example.com/api/orders?page=0&size=20"
    },
    "self": {
      "href": "https://api.example.com/api/orders?page=1&size=20"
    },
    "next": {
      "href": "https://api.example.com/api/orders?page=2&size=20"
    },
    "last": {
      "href": "https://api.example.com/api/orders?page=2&size=20"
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

The example above is abbreviated to clarify the structure. An actual response may contain more orders and additional links. The relation name inside _embedded depends on the application's relation provider configuration.

page is metadata, not an independent resource. _links contains the navigation URIs. The two parts complement each other:

- Metadata tells the client the current page and the scale of the overall result set.
- Links tell the client where to send the next request.

## 6. Creating PagedModel from Page with PagedResourcesAssembler

In Spring Data applications, the common approach is to use PagedResourcesAssembler to convert Page<T> into PagedModel. The assembler builds metadata and pagination links automatically.

Example controller:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderModelAssembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler orderModelAssembler
    ) {
        this.orderService = orderService;
        this.orderModelAssembler = orderModelAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public PagedModel<EntityModel<OrderDto>> all(
            @PageableDefault(size = 20) Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler
    ) {
        Page<Order> orders = orderService.findAll(pageable);
        return pagedAssembler.toModel(orders, orderModelAssembler);
    }
}
~~~

OrderModelAssembler converts each Order domain object into EntityModel<OrderDto>. PagedResourcesAssembler handles the collection wrapper, PageMetadata, and navigation links.

In Spring Boot with Spring Data web support, Pageable and PagedResourcesAssembler are typically registered so they can be injected into controllers. In standalone MVC configurations, enable Spring Data web support with @EnableSpringDataWebSupport if not already configured.

The service and repository can be declared as:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderService {
    Page<Order> findAll(Pageable pageable);
}
~~~

In the project, `OrderModelAssembler` needs to implement `RepresentationModelAssembler<Order, EntityModel<OrderDto>>`. It transforms each `Order` into a DTO and attaches the order's self link. This example assumes the domain type and assembler are already defined in an application package.

To avoid querying all data and slicing pages in memory, pass Pageable down to the repository or a query layer that supports pagination.

## 7. Creating PagedModel and PageMetadata Manually

Not every data source returns Page<T>. If data comes from an external API, custom query, or search service, you can construct PageMetadata and PagedModel directly.

~~~java
import java.util.List;

import org.springframework.hateoas.PagedModel;

List<OrderDto> content = List.of(
        new OrderDto(21L, "PAID"),
        new OrderDto(22L, "PENDING")
);

PagedModel.PageMetadata metadata =
        new PagedModel.PageMetadata(
                20,
                1,
                53,
                3
        );

PagedModel<OrderDto> model =
        PagedModel.of(content, metadata);
~~~

When creating them manually, the application is responsible for supplying accurate values. If clients need to navigate between pages, appropriate links must be added.

When building links manually, preserve the current filter and sort parameters in the next page URI. If filters are dropped, the client may navigate into a different result set. For controllers that have Pageable and an assembler, prefer letting PagedResourcesAssembler generate links rather than concatenating URIs manually.

## 8. Zero-Based Page Indexing Convention

Spring Data uses zero-based page indexing by default:

- page=0 is the first page.
- page=1 is the second page.
- page=2 is the third page.

PageMetadata.number follows this same convention. User interfaces typically display page numbers starting at 1, so the client can add 1 for display:

~~~javascript
const pageLabel = page.number + 1;
~~~

Do not send the +1 incremented value back to the server if the endpoint uses Spring Data's default convention. If the application customizes PageableHandlerMethodArgumentResolver to use one-based indexing, keep request parameters and metadata consistent; avoid forcing clients to guess.

## 9. Last Page and Empty Result Cases

With 53 elements and size 20, the last page has number=2, totalPages=3, totalElements=53. The content only has 13 elements, yet size remains 20.

When there are no results, metadata typically shows:

~~~json
{
  "size": 20,
  "totalElements": 0,
  "totalPages": 0,
  "number": 0
}
~~~

Exact values depend on the Page created and query rules. For an empty collection, clients should not assume next or last links are always present.

If a client requests an out-of-range page, the repository may return an empty Page with the requested page index. The API contract should standardize this behavior: either return an empty page with matching metadata or reject the request per custom rules. Do not silently clamp number to the last page if the self link still points to a different parameter.

Page size also needs limits. Clients should not be permitted to request hundreds of thousands of elements in one page simply by passing a large size. Default and maximum sizes can be configured for the pageable resolver.

## 10. PageMetadata Does Not Include Sort and Filters

PageMetadata holds only the four pagination fields. It does not describe:

- The sorted field.
- Ascending or descending sort direction.
- Search filters.
- Total query execution time.
- User access permissions.

If the API supports sorting or filtering, those parameters must be preserved in navigation links. For example:

~~~http
GET /api/orders?page=1&size=20&sort=createdAt,desc&status=PAID
~~~

The next link should retain size, sort, and status while updating page. That way, the client advances to the next page within the same result set.

Do not infer sort or filter state from PageMetadata. If the client needs to display them, the API can expose explicit query state or preserve those parameters in the self link.

## 11. PageMetadata and Navigation Links

A paginated response typically includes several relations:

| Relation | Role |
| --- | --- |
| first | The first page |
| prev | The page immediately before the current page |
| self | The current page |
| next | The page immediately after the current page |
| last | The last page |

Not every page has all links:

- The first page has no prev.
- The last page has no next.
- Empty results may have no prev, next, or last.

PageMetadata lets clients render "page 2 / 3" or "53 results". Links let clients issue the next request. If a client simply uses number + 1 to assemble URIs itself, it becomes coupled to URL conventions and risks dropping filters or sorting.

## 12. Unit Testing PageMetadata

When constructing metadata manually or writing a mapper, you can assert values directly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.PagedModel;

class PageMetadataTest {

    @Test
    void storesPageValuesInExpectedFields() {
        PagedModel.PageMetadata metadata =
                new PagedModel.PageMetadata(
                        20,
                        1,
                        53,
                        3
                );

        assertThat(metadata.getSize()).isEqualTo(20);
        assertThat(metadata.getNumber()).isEqualTo(1);
        assertThat(metadata.getTotalElements()).isEqualTo(53);
        assertThat(metadata.getTotalPages()).isEqualTo(3);
    }
}
~~~

This test is especially helpful for catching mistakes where constructor arguments are passed in the wrong order.

## 13. Testing Metadata and Links with MockMvc

For endpoints using PagedResourcesAssembler, verify metadata in the HAL response and the expected links:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import({OrderModelAssembler.class, PagingConfiguration.class})
class OrderPaginationTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void exposesPageMetadataAndNavigationLinks() throws Exception {
        Pageable pageable = PageRequest.of(1, 20);
        Page<Order> page = new PageImpl<>(
                List.of(Order.example(21L), Order.example(22L)),
                pageable,
                53
        );
        when(orderService.findAll(any(Pageable.class))).thenReturn(page);

        mockMvc.perform(get("/api/orders")
                        .param("page", "1")
                        .param("size", "20")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page.size").value(20))
                .andExpect(jsonPath("$.page.number").value(1))
                .andExpect(jsonPath("$.page.totalElements").value(53))
                .andExpect(jsonPath("$.page.totalPages").value(3))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.prev.href").exists())
                .andExpect(jsonPath("$._links.next.href").exists());
    }
}
~~~

This is an illustrative test slice. `Order.example`, `OrderModelAssembler`, and `OrderService` represent types defined in the application. If the test context does not auto-configure Spring Data web support, import the configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class PagingConfiguration {
}
~~~

This example puts two elements in content to keep the test fixture concise while totalElements is 53. In actual tests, match the element count to the page under test if you also need to verify content size.

You should also test:

- First page has first and next, and no prev.
- Middle page has prev and next.
- Last page has prev and last, and no next.
- Last page has fewer elements than size, while metadata size stays unchanged.
- Empty result has accurate totalElements and totalPages.
- Next link preserves sort and filter query parameters.
- Page number in metadata uses zero-based indexing.

## 14. Common Mistakes

**Mixing up PageMetadata parameter order.** The constructor takes size, number, totalElements, totalPages. Keep this order in mind when building it manually.

**Treating number as the displayed page number.** number starts at 0 by default in Spring Data. The UI can add 1 for user display.

**Using the current page's element count as totalElements.** Content only holds elements for the current page. totalElements must be the total across the entire matching result set.

**Using content.size() as size.** The last page may contain fewer elements than the requested page size. Metadata size still reflects the applied page size.

**Assuming PageMetadata holds navigation links.** Metadata only describes numbers. PagedModel holds both metadata and link relations for client navigation.

**Returning Page<Entity> directly from a controller.** This couples the API to Spring Data and entity structures. Use PagedResourcesAssembler with a representation assembler to build PagedModel.

**Building next links manually while dropping query parameters.** The next page link must retain sorting, filters, and other required parameters.

**Not capping size.** Clients can request huge page sizes, increasing query and response load. Configure an appropriate default and maximum page size.

**Testing only metadata and ignoring links.** A response with right numbers but broken links still prevents clients from navigating. Assert both page and _links.

## 15. Key Takeaways

PagedModel.PageMetadata describes four values: size, number, totalElements, and totalPages. The constructor accepts parameters in that exact order; number starts at 0 by default. Metadata helps clients understand the size and position of the current page, while links in PagedModel provide navigation paths.

With Spring Data, use Pageable to receive pagination requests, Page<T> to receive query results, and PagedResourcesAssembler to convert them into PagedModel with metadata and links. When data does not come from Spring Data, you can build PageMetadata and PagedModel manually while ensuring accurate numbers.

Do not confuse the element count of the current page with total elements or page size. The last page may have fewer elements than size; totalElements still covers the entire result set. PageMetadata does not store sorting or filters, so navigation links must preserve those query parameters.

Test both metadata and the first, prev, self, next, and last relations for first, middle, last, and empty pages. Clients should follow links published by the server to navigate instead of assembling URIs from page numbers.

## References

- [Spring HATEOAS Reference – Paged Resources](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
- [PagedModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
