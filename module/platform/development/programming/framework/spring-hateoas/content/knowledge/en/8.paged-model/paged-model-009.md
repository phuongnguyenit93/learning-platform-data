# Empty Pages

## Objectives

A paginated API can return a page with zero elements. This occurs when filters find no matching records, a collection has no data yet, or a client requests a page number beyond the current range. With Spring HATEOAS, PagedModel can represent an empty page alongside pagination metadata and appropriate navigation links.

After this lesson, you will be able to:

- Distinguish an empty collection, an empty page, and a request to a non-existent resource.
- Create an empty PagedModel while preserving PageMetadata.
- Provide a fallback type so the serializer can resolve element types and HAL relations.
- Handle zero-result pages and out-of-range pages.
- Test metadata, links, and HAL structure of empty responses.

## Scenarios that produce an empty page

An empty page does not necessarily mean an error. There are two common cases:

| Case | Example | Metadata |
|---|---|---|
| No matching records | Searching orders with status CANCELLED when no orders have been cancelled yet. | totalElements = 0, totalPages = 0; page number is usually the page requested by the client. |
| Requested page exceeds range | There are 45 orders, 20 elements per page, and the client requests page=5. | totalElements = 45, totalPages = 3, number = 5; empty content. |

Both cases have empty content, but their meanings differ. The first case has no matching elements across the entire result set. The second case has data, but no elements at the requested page position. Keeping accurate metadata helps clients understand the difference and decide whether to return to the first page, adjust filters, or report no results.

A collection resource still exists even when it has no elements yet. Therefore, for list endpoints, a 200 OK response with an empty PagedModel is generally more appropriate than 404 Not Found. 404 is normally reserved for the URI of a non-existent resource. An API may adopt a specific policy for out-of-bounds page indices, but it must be consistent and documented in the contract.

Do not use 204 No Content if the client needs to receive page metadata or links. Status 204 carries no response body, whereas an empty page typically needs a body to describe page size, page number, total elements, and navigation paths.

## Empty PagedModel still needs metadata

PagedModel<T> is a collection representation with additional pagination metadata. Metadata is represented by PagedModel.PageMetadata with four values:

| Property | Meaning |
|---|---|
| size | Maximum number of elements per page according to the pagination request. |
| number | Current page ordinal, starting from 0 in Spring Data's Pageable model. |
| totalElements | Total number of elements across the entire result after applying filters. |
| totalPages | Total number of pages based on page size and total elements. |

With zero-record results, totalElements and totalPages equal 0. size still retains the requested page size. number still reflects the page being processed, usually 0 when the client requests the first page.

Example metadata for a first page with no results:

~~~java
PagedModel.PageMetadata metadata =
        new PagedModel.PageMetadata(20, 0, 0, 0);
~~~

For an out-of-range page, metadata must reflect the actual query result. For example, a client requests page 5 when results have 45 elements and page size is 20:

~~~java
PagedModel.PageMetadata metadata =
        new PagedModel.PageMetadata(20, 5, 45, 3);
~~~

This page's content may be empty, but you must not change totalElements and totalPages to 0. Doing so would mislead the client into thinking the entire collection has no data.

## Creating an empty PagedModel

When creating PagedModel manually, you can use the empty factory method with PageMetadata. If the serializer needs to know the element type to resolve the relation for an empty collection, provide a fallback type:

~~~java
import org.springframework.hateoas.PagedModel;

PagedModel.PageMetadata metadata =
        new PagedModel.PageMetadata(pageSize, pageNumber, 0, 0);

PagedModel<OrderModel> response =
        PagedModel.empty(metadata, OrderModel.class);
~~~

In the example, OrderModel is the expected element type of the page. If OrderModel carries the @Relation annotation, the fallback type gives the relation resolver sufficient type information even when content has no elements. This is useful when an API requires consistent relations across populated and empty pages.

The fallback type provides type information for serialization; it does not fabricate dummy elements and does not alter totalElements. Also do not assume the serializer always emits an empty _embedded array. The exact shape depends on the serializer and configured relations; test the actual JSON published by the API.

If you need to create page-level links manually, you can add them to PagedModel:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

PagedModel<OrderModel> response =
        PagedModel.empty(metadata, OrderModel.class);

response.add(linkTo(methodOn(OrderController.class)
        .findAll(pageable)).withSelfRel());
~~~

In the example, findAll is a handler method accepting Pageable. When adding links, preserve relevant page, size, sort, and filter parameters so clients can reproduce the corresponding request. For real paginated collections, prefer PagedResourcesAssembler to generate the model and links from Page, Pageable, and controller mappings rather than constructing all links manually.

## Using Spring Data PagedResourcesAssembler

When a service or repository returns org.springframework.data.domain.Page<T>, PagedResourcesAssembler can convert Page into PagedModel and generate metadata and pagination links:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;
    private final PagedResourcesAssembler<Order> pagedAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler,
            PagedResourcesAssembler<Order> pagedAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
        this.pagedAssembler = pagedAssembler;
    }

    @GetMapping("/api/orders")
    PagedModel<OrderModel> findAll(Pageable pageable) {
        Page<Order> page = orderService.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
~~~

When Page has no content, the assembler can still extract page size, page number, totalElements, and totalPages from Page to construct metadata. The assembler also creates navigation links corresponding to the current page. This is usually the right approach when the application already uses Spring Data and wants links kept in sync with Pageable.

If the application does not use Spring Data, you can create PagedModel manually from query results and PageMetadata. In that case, the application itself is responsible for accurately computing totalElements, totalPages, page number, and navigation links. Do not compute totalPages solely from the number of elements in the current page, because an empty page does not provide enough information about the total result set.

## Links on an empty page

An empty page can still have a self link. The first, prev, next, and last links should only appear when they are meaningful according to the pagination policy and page position:

- The first page of an empty collection usually only needs self; there is no previous or next page.
- An empty page caused by a filter with no results may still include a link to the collection endpoint or a link to clear/remove filters if the API provides such navigation.
- An out-of-range page may provide self and a link back to the nearest valid page or the first page, if the API adopts that navigation policy.
- The last page with data usually has no next; the first page usually has no prev.

Do not generate a next link for an empty page merely because the client requested a large page index. Doing so can trigger an infinite chain of requests to subsequent pages that are also empty. Links must reflect the actual result set and current pagination policy.

Illustrative HAL representation example for an empty result:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders?page=0&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 0,
    "totalPages": 0,
    "number": 0
  }
}
~~~

This is an illustrative shape when a collection has no elements; the _embedded section may not appear. For an out-of-range page, page metadata retains the actual total elements and total pages, rather than using the metadata of a completely empty collection.

## Testing empty pages

Tests must verify status, media type, metadata, and links. Example with MockMvc:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
                .param("page", "0")
                .param("size", "20")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$.page.size").value(20))
        .andExpect(jsonPath("$.page.totalElements").value(0))
        .andExpect(jsonPath("$.page.totalPages").value(0))
        .andExpect(jsonPath("$.page.number").value(0));
~~~

Add tests for out-of-range pages as well. With 45 elements and page size 20, requesting page=5 has empty content, yet metadata must retain totalElements=45 and totalPages=3. If the application chooses to return 404 for out-of-range pages, test that policy and ensure clients can distinguish it from a collection with zero results.

If using @Relation or a fallback type to control HAL relations, test the serializer on both populated pages and empty pages. Do not only check status 200; a changed relation or missing page metadata can break clients even when the endpoint returns success.

## Common mistakes

- **Treating an empty page as a non-existent resource:** a collection may exist while having no matching elements. Use an empty response with metadata matching the contract.
- **Setting totalPages to 0 for every page without content:** an out-of-range page can still belong to a multi-page collection. Preserve real metadata from the query result.
- **Omitting page metadata:** clients will not know page size, total elements, or current page for navigation.
- **Omitting fallback type:** the serializer may fail to resolve the desired relation when the collection has no items.
- **Fabricating dummy elements to preserve the relation:** dummy data corrupts totalElements and causes clients to display non-existent records. Use a fallback type.
- **Generating endless next links for empty pages:** links must be based on actual page bounds and navigation policy.
- **Using 204 when clients need metadata:** a 204 response has no body, so it cannot carry PageMetadata or links.
- **Calculating total pages from current content:** an empty page does not reveal the total element count. Use the query total count or Page metadata.

## Workflow for handling empty pages

1. Determine whether the collection has totalElements equal to 0 or only the requested page is out of range.
2. Preserve page size, page number, totalElements, and totalPages from the query result.
3. Build an empty PagedModel with PageMetadata; provide a fallback type if needed to resolve HAL relations.
4. Add self and only add pagination links that are meaningful for the page position.
5. Prefer PagedResourcesAssembler when converting Spring Data Page into PagedModel.
6. Test zero-data collections, out-of-range pages, and the serialized HAL representation.

An empty page is a normal state for a paginated collection. When PagedModel preserves accurate metadata, fallback type, and navigation links, clients still understand the query result and can continue interacting with the API without guessing from a response with zero elements.
