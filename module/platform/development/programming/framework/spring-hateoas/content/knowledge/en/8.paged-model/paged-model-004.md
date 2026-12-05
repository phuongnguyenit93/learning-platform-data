# First and Last Links

When an API returns a paginated dataset, clients often need to move to the immediately preceding or following page. However, the UI may also need to jump directly back to the first page or forward to the last page. Spring HATEOAS represents these two navigation anchors using the `first` and `last` link relations in `PagedModel`.

`first` points to the first page of the current result set; `last` points to the final page. Clients read `href` from these relations to navigate, without needing to compute URIs or manually assemble the `page` parameter. With Spring Data, `PagedResourcesAssembler` can generate pagination links based on `Page<T>` and the current request. This lesson belongs to the **PagedModel** chapter of the **SPRING_HATEOAS** module, focusing on the meaning, generation, configuration, and testing of `first` and `last`.

After this lesson, you will be able to:

- Distinguish `first` and `last` from `prev`, `next`, and `self`.
- Understand the relationship between page index, page size, and the last page.
- Use `PagedResourcesAssembler` to generate navigation links.
- Control always emitting `first` and `last` via `setForceFirstAndLastRels`.
- Preserve filter, sort, and page size parameters in links.
- Test boundary page links and handle empty datasets or datasets with unknown total page counts.

## 1. Meaning of first and last

A `PagedModel` represents the content of the current page, pagination metadata, and navigation links. Common relations have the following meanings:

| Relation | Meaning | Typical client behavior |
|---|---|---|
| `self` | Current page | Refresh or share the URL of the currently viewed page. |
| `first` | First page | Return to the start of the result set. |
| `prev` | Immediately preceding page | Move back one page. |
| `next` | Immediately following page | Advance one page. |
| `last` | Last page | Jump to the end of the result set. |

For example, a client is on the third page of a five-page set. The response may provide:

```json
{
  "_links": {
    "self":  { "href": "https://api.example.com/orders?page=2&size=10" },
    "first": { "href": "https://api.example.com/orders?page=0&size=10" },
    "prev":  { "href": "https://api.example.com/orders?page=1&size=10" },
    "next":  { "href": "https://api.example.com/orders?page=3&size=10" },
    "last":  { "href": "https://api.example.com/orders?page=4&size=10" }
  },
  "page": {
    "size": 10,
    "totalElements": 47,
    "totalPages": 5,
    "number": 2
  }
}
```

In the example, `number` is `2`, because Spring Data numbers pages starting from `0` by default. The client does not need to deduce that the last page is `4`; it simply follows the `last` link.

`first` and `last` are useful when the client provides "First Page" or "Last Page" controls, when skipping multiple intermediate pages, or when users want to return to a stable anchor of search results. These two relations also decouple clients from how the server structures its URLs.

## 2. How to calculate the first and last pages

With page-number-based pagination (`Page<T>`), the fundamental values are:

- `page`: page index, starting from `0` in the default configuration.
- `size`: maximum number of elements in a page.
- `totalElements`: total number of elements matching the query.
- `totalPages`: total number of pages needed to hold the elements.

When `size` is greater than `0`, the page count is typically calculated as:

\[
totalPages = \left\lceil \frac{totalElements}{size} \right\rceil
\]

If there is at least one page, the index of the last page is:

\[
lastPage = totalPages - 1
\]

For example, with `totalElements = 47` and `size = 10`, there are five pages indexed `0`, `1`, `2`, `3`, `4`. The first page is `0`, and the last page is `4`.

| Current page | `first` | `prev` | `next` | `last` |
|---:|---:|---:|---:|---:|
| 0 | 0 | Absent | 1 | 4 |
| 1 | 0 | 0 | 2 | 4 |
| 2 | 0 | 1 | 3 | 4 |
| 3 | 0 | 2 | 4 | 4 |
| 4 | 0 | 3 | Absent | 4 |

The table describes the target of each relation when the result set has five pages. A relation may be omitted from the response depending on assembler configuration; clients should check for the presence of a relation before using it.

## 3. Letting PagedResourcesAssembler generate first and last

When using Spring Data, the standard approach is to have the repository return `Page<T>` and convert it into `PagedModel` via `PagedResourcesAssembler`. The assembler uses the current request and `Pageable` configuration to build pagination links.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderRepository repository;
    private final OrderModelAssembler orderAssembler;

    public OrderController(
            OrderRepository repository,
            OrderModelAssembler orderAssembler) {
        this.repository = repository;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    public PagedModel<EntityModel<OrderResponse>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = repository.findAll(pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
```

`OrderModelAssembler` is a `RepresentationModelAssembler<Order, EntityModel<OrderResponse>>`, responsible for converting each order into a representation with its own links. `PagedResourcesAssembler` is responsible for creating `PagedModel`, page metadata, and collection-level navigation links. These two assemblers handle two different levels: a single element and an entire page.

With the default configuration, `PagedResourcesAssembler` does not necessarily always emit `first` and `last`. According to the Spring Data API, `setForceFirstAndLastRels` defaults to `false`; these relations are only added alongside the `prev` and `next` navigation links group. This means clients should not assume both links always appear on every page.

## 4. Always emitting first and last

If the API contract requires `first` and `last` to always be present, even when the client is on the first or last page, you can enable the `forceFirstAndLastRels` flag before calling `toModel`:

```java
@GetMapping
public PagedModel<EntityModel<OrderResponse>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = repository.findAll(pageable);

    pagedAssembler.setForceFirstAndLastRels(true);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

`setForceFirstAndLastRels(true)` instructs the assembler to always add the `first` and `last` relations to the generated `PagedModel`. This method has been available since Spring Data Commons 1.11. When this option is enabled, clients can rely on these two relations as a stable part of the contract, even on the first or last page.

Only enable this option when the UI or client genuinely needs both links to always be present. If the API aims to reflect available navigation steps minimally, the default configuration may be more appropriate. Whichever option you choose, the API documentation and tests must clearly state the link-emission rules.

## 5. Preserving filters, sorting, and page size

The `first` and `last` links must lead to the same result set the client is browsing. For example, a client filters orders by status and sorts by creation date:

```http
GET /orders?status=PAID&page=2&size=10&sort=createdAt,desc
```

The first and last links must preserve filtering, sorting, and page size criteria, changing only the `page` value:

```text
first -> /orders?status=PAID&page=0&size=10&sort=createdAt,desc
last  -> /orders?status=PAID&page=4&size=10&sort=createdAt,desc
```

When using `PagedResourcesAssembler` with the current request, the assembler collaborates with `HateoasPageableHandlerMethodArgumentResolver` to construct page links. If an endpoint uses custom parameters or a different base URI, configure the resolver appropriately and pass an explicit self link to the `toModel` overload:

```java
import org.springframework.hateoas.Link;

Link collectionLink = Link.of("https://api.example.com/orders?status=PAID")
        .withSelfRel();

return pagedAssembler.toModel(page, orderAssembler, collectionLink);
```

This is an example of the overload accepting a custom base link; in a real application, generate the link from the route and deployment configuration instead of hardcoding the host. Do not pass a URL that has lost filters or sort parameters, because page links are constructed based on that base link.

In practice, do not manually concatenate query parameter strings. Use resolvers and link builders to avoid value encoding bugs, loss of repeated parameters, incorrect custom parameter names, or wrong base paths when deployed behind a reverse proxy.

## 6. Creating PagedModel manually

`PagedModel` is a representation type containing elements, `PageMetadata`, and application-provided links. When constructing `PagedModel` manually without `PagedResourcesAssembler`, you must build the `first` and `last` links yourself and add them to the model. Page metadata by itself does not automatically generate navigation URIs.

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;

PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        page.getSize(),
        page.getNumber(),
        page.getTotalElements(),
        page.getTotalPages()
);

PagedModel<EntityModel<OrderResponse>> model = PagedModel.of(
        orderModels,
        metadata
);

if (page.getTotalPages() > 0) {
    Link firstLink = Link.of(firstUri).withRel(IanaLinkRelations.FIRST);
    Link lastLink = Link.of(lastUri).withRel(IanaLinkRelations.LAST);
    model.add(firstLink, lastLink);
}
```

In this example, `firstUri` and `lastUri` are URIs generated from the collection route, preserving current filters and sorting, with page indices `0` and `page.getTotalPages() - 1` respectively. The example omits generating those URIs directly to avoid obscuring base path, query parameter, and encoding handling. In a Spring MVC application, you can use `WebMvcLinkBuilder` alongside the pageable resolver configuration to build these URIs.

The `totalPages > 0` condition prevents computing a last page index of `-1` when results are empty. For empty pages, clearly define the intended contract: whether to emit `first` pointing to the empty query page or omit both `first` and `last`. If using `PagedResourcesAssembler`, test the actual behavior under your application's version and configuration.

## 7. Distinguishing Page and Slice when last is needed

`first` and `last` have different levels of data dependency:

- The first page can be determined by index `0` without knowing the total record count.
- The last page requires knowing the total page count or another rule to determine the end boundary.

`Page<T>` provides total elements and total pages, so the target of `last` can be determined. Depending on the repository type, total count information may require an additional count query.

`Slice<T>` only indicates the current slice of data and whether a next page exists. It does not expose total elements or total pages. Thus, with `Slice<T>`, the application can provide `next` or `prev` based on known state, but cannot build an accurate `last` link without querying total information or determining the last page by other means.

If the API only needs to scroll through chunks of data without jumping to the end, `Slice` can be more efficient. If the UI requires a "Last Page" button or total page count, `Page` is usually more suitable.

## 8. Testing first and last

Tests should use a dataset with more than one page to verify both relations and target URIs. The example below assumes at least five orders and a page size of two; the controller enables `setForceFirstAndLastRels(true)`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPaginationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void firstAndLastLinksPointToBoundaryPages() throws Exception {
        mockMvc.perform(get("/orders")
                        .param("page", "1")
                        .param("size", "2")
                        .param("sort", "createdAt,desc")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.first.href", containsString("page=0")))
                .andExpect(jsonPath("$._links.last.href", containsString("page=2")))
                .andExpect(jsonPath("$._links.first.href", containsString("size=2")))
                .andExpect(jsonPath("$._links.last.href", containsString("sort=createdAt")));
    }
}
```

With five elements and page size two, there are three pages numbered `0`, `1`, `2`; therefore `last` must point to `page=2`. Test fixtures must ensure a stable order that does not change during the test.

Boundary tests should also be added:

| Case | What to verify |
|---|---|
| First page, multiple pages | `first` points to page `0`; `last` points to the final page per metadata. |
| Middle page | `first` and `last` preserve filters, sorting, and size. |
| Last page | `last` points to the final page itself; no `next`. |
| Single page only | Verify configuration rule: first/last may always be emitted when force is enabled. |
| No results | Does not produce a negative last page index; responds per the empty-page contract. |
| Filter returns a different page count | `last` is computed over the filtered set, not the entire table. |

Beyond JSONPath, tests can extract the link URI and parse query parameters to confirm all search criteria are preserved. Avoid comparing full absolute URLs if the host or context path changes across environments.

## 9. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Assuming `first` and `last` always appear | Client fails when relations are omitted under default config. | Check link existence or enable `setForceFirstAndLastRels(true)`. |
| Calculating last page from current element count | Wrong last page when current page isn't last or last page isn't full. | Use `totalPages - 1` from `Page` or follow assembler-generated links. |
| Forgetting to preserve filters and sorting | Jumps to a different result set than the client is browsing. | Use assembler/resolver or build URIs from all current query parameters. |
| Using `Slice` while still advertising `last` | Client receives a target that cannot be accurately determined. | Use `Page` or add a mechanism to determine total count/last page. |
| Computing `totalPages - 1` when there are no results | Can produce a `-1` page index. | Check `totalPages > 0` before creating the last link. |
| Relying on `page.number` instead of relations | Client must build URLs itself and depends on page numbering. | Follow `href` of `first` or `last`. |
| Not testing the force configuration | Assembler config changes alter the link contract undetected. | Test first, middle, last, and single pages under actual configuration. |

## 10. Implementation workflow

When exposing `first` and `last` links for a paginated API, follow this sequence:

1. Determine whether the API uses `Page` or `Slice`; only advertise `last` when the target can be determined.
2. Use `PagedResourcesAssembler` to convert `Page` into `PagedModel` and generate navigation links.
3. Decide whether `first` and `last` must appear on every page or follow the assembler's default behavior.
4. If both relations must always be present, enable `setForceFirstAndLastRels(true)` before calling `toModel`.
5. Ensure links preserve filters, sorting, page size, and endpoint routing parameters.
6. Test first and last page URIs with multi-page, single-page, and empty datasets.
7. Guide clients to read relations and follow `href`, rather than manually appending page parameters.

`first` and `last` turn the two boundary points of a dataset into discoverable hypermedia relations. When built from accurate pagination metadata and preserving query criteria, they let clients jump to the beginning or end of a result set without knowing how the server constructs URIs.

## References

- [Spring Data Commons – PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring Data Commons – Pageable and Page API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html)
- [Spring HATEOAS – PagedModel and representation models](https://docs.spring.io/spring-hateoas/reference/server/representation-models.html)
- [IANA – Link Relation Types](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
