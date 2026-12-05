# Assembler with Pageable

## Objectives

APIs returning large lists often need to split results into multiple pages. In Spring MVC, `Pageable` describes the page requested by the client; Spring Data uses `Pageable` to query and return `Page<T>`; Spring HATEOAS represents the result as `PagedModel<D>` with metadata and navigation links. `PagedResourcesAssembler` is the bridge between `Page` and `PagedModel`, while using `RepresentationModelAssembler` to convert each element into a representation with links.

After this lesson, you will be able to:

- Distinguish `Pageable`, `Page<T>`, `RepresentationModelAssembler`, and `PagedResourcesAssembler`.
- Receive `Pageable` from request query parameters.
- Convert `Page<T>` into `PagedModel<D>` using `PagedResourcesAssembler`.
- Attach links to each item using `RepresentationModelAssembler`.
- Understand page metadata, `first`/`prev`/`self`/`next`/`last` links, and the impact of sorting and filtering.
- Test paginated responses using MockMvc.

## Role of Each Component

Hypermedia pagination involves several collaborating components. Each component solves a distinct part:

| Component | Responsibility |
|---|---|
| `Pageable` | Describes the requested page: page number, size, and sort order. |
| `Page<T>` | Spring Data query result, containing content and total elements/pages metadata. |
| `RepresentationModelAssembler<T, D>` | Converts a single object `T` into representation `D`, typically attaching links for each item. |
| `PagedResourcesAssembler<T>` | Converts `Page<T>` into `PagedModel<D>`, creating page metadata and navigation links. |
| `PagedModel<D>` | Hypermedia representation containing converted items, pagination metadata, and collection-level links. |

Key point to remember: `Pageable` is typically received in the controller and passed down to the service/repository. `RepresentationModelAssembler` processes individual elements and does not need `Pageable` to create an item's `self` link. `PagedResourcesAssembler` receives the `Page` along with the item assembler and builds the outer paginated representation layer.

Processing flow:

~~~mermaid
flowchart TD
    A[HTTP request: page, size, sort] --> B[Spring MVC Pageable resolver]
    B --> C[Controller receives Pageable]
    C --> D[Service / Repository]
    D --> E[Page<Order>]
    E --> F[PagedResourcesAssembler]
    F --> G[RepresentationModelAssembler]
    G --> H[EntityModel<OrderResponse> for each item]
    H --> I[PagedModel with metadata and page links]
    I --> J[HAL JSON response]
~~~

## How Is Pageable Built from a Request?

Spring Data Web supports resolving query parameters into `Pageable`. With the default configuration, clients can send:

~~~http
GET /api/orders?page=0&size=20&sort=createdAt,desc
~~~

Commonly used parameters:

- `page`: page index, starting at 0 by default.
- `size`: maximum number of elements per page.
- `sort`: sort property and sort direction; can be repeated to specify multiple criteria.

Example request with multiple sort criteria:

~~~http
GET /api/orders?page=0&size=20&sort=status,asc&sort=createdAt,desc
~~~

The controller can set default values using `@PageableDefault`:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;

@GetMapping
PagedModel<EntityModel<OrderResponse>> findAll(
        @PageableDefault(
                size = 20,
                sort = "createdAt",
                direction = Sort.Direction.DESC)
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {
    // ...
}
~~~

`@PageableDefault` specifies defaults when the client omits the corresponding values. Clients can still send `page`, `size`, or `sort` according to endpoint policy. Limit the maximum page size and control allowed sort properties to prevent oversized queries or sorting on inappropriate fields.

`Pageable` is not a request body. Spring MVC extracts values from the query string and constructs a `Pageable` object for the controller. When an application does not use Spring Boot, enable Spring Data Web support with `@EnableSpringDataWebSupport`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class SpringDataWebConfiguration {
}
~~~

With Spring Boot, Spring Data Web configuration is typically auto-configured when the appropriate dependencies are present.

## From Page<T> to PagedModel<D>

The repository or service accepts `Pageable` and returns `Page<T>`. `Page` contains:

- Content: the elements belonging to the current page.
- Number: current page number, starting from 0.
- Size: page size.
- Total elements: total number of elements after applying filters.
- Total pages: total number of pages based on page size.

`PagedResourcesAssembler` converts `Page` into `PagedModel`. In the current Spring Data API, the class name remains `PagedResourcesAssembler`, while the resulting hypermedia type is called `PagedModel`.

Because `Page` provides total elements and total pages, the query usually requires an additional count query. For very large collections or expensive count queries, consider `Slice` or cursor-based pagination if clients do not need `totalElements`/`totalPages`. Those approaches have different metadata and navigation contracts; the `PagedResourcesAssembler` examples in this lesson are intended for `Page` results.

Controller example:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderResponse>> findAll(
            @RequestParam(required = false) OrderStatus status,
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orderService.findAll(status, pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
~~~

Spring MVC resolves `Pageable` from the request. `PagedResourcesAssembler` is provided by Spring Data Web support. The `toModel` method accepts `Page<Order>` and `RepresentationModelAssembler<Order, EntityModel<OrderResponse>>`; it converts each `Order` into an `EntityModel<OrderResponse>`, then creates a `PagedModel` containing the items, metadata, and page links.

The controller does not need to calculate `totalPages`, manually construct `page` query parameters, or stitch `next`/`prev` links together. That information is derived from the `Page` and the current request.

## RepresentationModelAssembler Converts Each Item

The item assembler is responsible for converting a domain object into a representation and creating links for that item itself:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        EntityModel<OrderResponse> model =
                EntityModel.of(OrderResponse.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null)).withRel("cancel"));
        }

        return model;
    }
}
~~~

`PagedResourcesAssembler` calls `toModel` for each element in the `Page`. Therefore, each item keeps its `self` link and action links appropriate for its state. For example, a page containing `PENDING` and `SHIPPED` orders can include a `cancel` link on the `PENDING` item while omitting it from the `SHIPPED` item.

Do not include the page number in an item's `self` link. An item's `self` link points to the specific resource; pagination links belong to the outer `PagedModel`. These two link levels serve different purposes:

- Item links: `self`, `cancel`, `detail`, or actions for each individual resource.
- Page links: `first`, `prev`, `self`, `next`, `last` for the current collection page.

## Metadata and Page Links

`PagedModel` typically serializes pagination metadata under the `page` property. Metadata includes `size`, `totalElements`, `totalPages`, and `number`. Navigation links are generated based on the current page and total pages:

| Link relation | Meaning |
|---|---|
| `first` | The first page. |
| `prev` | The page immediately before the current page, if it exists. |
| `self` | The current page with the active parameters. |
| `next` | The next page, if it exists. |
| `last` | The last page. |

Abbreviated HAL response example:

~~~json
{
  "_embedded": {
    "orderResponseList": [
      {
        "id": "order-42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/api/orders/order-42"
          },
          "cancel": {
            "href": "/api/orders/order-42/cancellation"
          }
        }
      }
    ]
  },
  "_links": {
    "first": {
      "href": "/api/orders?page=0&size=20"
    },
    "self": {
      "href": "/api/orders?page=1&size=20"
    },
    "prev": {
      "href": "/api/orders?page=0&size=20"
    },
    "next": {
      "href": "/api/orders?page=2&size=20"
    },
    "last": {
      "href": "/api/orders?page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 95,
    "totalPages": 5,
    "number": 1
  }
}
~~~

The relation name inside `_embedded` depends on the relation resolver or `@Relation` of the actual representation type. The example above uses `orderResponseList` for illustration; applications should define and test a stable relation name used by clients.

On the first page, `prev` usually does not appear; on the last page, `next` usually does not appear. When there is only one page or an empty collection, the set of links may differ from the example. Clients should check whether a relation exists before navigating, rather than assuming every response has all five links.

## Preserving Filters and Sorting During Navigation

A paginated request often combines multiple parameters:

~~~http
GET /api/orders?status=PENDING&page=1&size=10&sort=createdAt,desc
~~~

When moving to the next page, the client needs to keep applying the current filter and sort. `PagedResourcesAssembler` builds page links based on the current request and the `Pageable` resolver. Verify that custom filter parameters are preserved in the links according to your application configuration; if an endpoint has filters, tests should check that `next`/`self` hrefs contain the required filters.

If the API uses custom `Pageable` parameter names or a non-default page numbering scheme, configure the Spring Data Web resolver consistently. For example, you can change the `page`/`size` names or enable one-based numbering through the appropriate configuration. Do not let the controller accept one convention while links emit a different convention.

Sort should use property names that Spring Data understands in the persistence/query model. Do not allow clients to sort arbitrarily on any property; define a list of supported fields and test invalid sort cases.

## When Do You Need to Add Custom Collection Links?

`PagedResourcesAssembler` generates page links automatically. If the API needs a search link, creation link, or business navigation link at the collection level, you can add it after receiving the `PagedModel`:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

PagedModel<EntityModel<OrderResponse>> model =
        pagedAssembler.toModel(page, orderAssembler);

model.add(linkTo(methodOn(OrderController.class)
        .create(null)).withRel("create"));

return model;
~~~

The example illustrates a link to the order creation endpoint; `methodOn` only references the mapping and does not actually create an order. If the creation endpoint requires a request body, `null` is used in the body position when building the link. If the client needs to know the HTTP method or input schema, attach an affordance and choose a hypermedia format that supports affordances.

Do not manually re-add the page's `self` link if `PagedResourcesAssembler` already generated it. Check existing relations to avoid duplicate links or overwriting the proper pagination URI.

## Empty Collections and Out-of-Range Pages

`PagedResourcesAssembler` can still create a `PagedModel` when `Page` has no content. When the entire result set is empty, `totalElements` and `totalPages` equal `0`; `size` still reflects the page size and `number` reflects the page being processed.

An out-of-range page also has empty content, yet metadata can indicate that the collection still has data. For example, with 45 total elements, size 20, and the client requesting `page=5`: `totalElements` is still `45` and `totalPages` is `3`. Do not set metadata to `0` just because the current page's content is empty.

If using a custom representation and needing a stable HAL relation when the page is empty, test how the relation is resolved for an empty element type. When manually constructing an empty `PagedModel`, you may need to provide a fallback type; when converting from a `Page` with `PagedResourcesAssembler`, check the serializer and relation resolver behavior in the Spring HATEOAS version you are using.

## Testing an Assembler with Pageable

MockMvc can verify page metadata, navigation links, and each item's representation. Example fixture with three matching orders and page size 2:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
                .param("status", "PENDING")
                .param("page", "0")
                .param("size", "2")
                .param("sort", "createdAt,desc")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$.page.size").value(2))
        .andExpect(jsonPath("$.page.number").value(0))
        .andExpect(jsonPath("$.page.totalElements").value(3))
        .andExpect(jsonPath("$.page.totalPages").value(2))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.next.href").exists())
        .andExpect(jsonPath("$._embedded").exists());
~~~

Continue by testing `page=1` to confirm that the `prev` link appears and the `next` link does not appear if it is the last page. For the item assembler, verify that a `PENDING` item has the `cancel` link and a `SHIPPED` item does not. If the `status` filter must be preserved during navigation, verify that the `next` href contains `status=PENDING`.

Important scenarios:

- Requests omitting `page`/`size` use the correct defaults.
- Requests with a `size` exceeding the limit apply the max page size policy.
- First page, middle page, and last page have appropriate links.
- Empty collections preserve metadata and response status according to the contract.
- Filters and sorting are preserved in page links.
- Item links remain correct regardless of which page the item appears on.

## Common Pitfalls

- **Confusing `Pageable` with `PagedResourcesAssembler`:** `Pageable` describes the requested page; `PagedResourcesAssembler` converts `Page` into a hypermedia representation.
- **Returning `Page` directly as the HTTP contract:** `Page` is a Spring Data abstraction. Use `PagedModel` to expose metadata and hypermedia links.
- **Calculating `totalPages` manually in the controller:** read metadata from `Page` to avoid mismatches with the query.
- **Using the item assembler to build page links:** the item assembler only converts individual items. `PagedResourcesAssembler` builds page-level links.
- **Forgetting to pass the item assembler:** converting a `Page` without a `RepresentationModelAssembler` can leave items without their required links.
- **Losing filters or sorting:** `next`/`prev` links must continue querying the same result set per contract.
- **Not capping page size:** requests with huge sizes can spike query and memory load.
- **Assuming an empty page means an empty collection:** an out-of-range page can be empty while the overall collection still contains data.
- **Creating duplicate `self` links:** inspect the page links generated by `PagedResourcesAssembler` before adding links manually.

## Implementation Workflow

1. Receive `Pageable` in the controller and pass it down to the service/repository.
2. Retrieve `Page<T>` with content and total-element metadata.
3. Create a `RepresentationModelAssembler<T, D>` to convert each item and attach appropriate links.
4. Call `PagedResourcesAssembler<T>.toModel(page, itemAssembler)` to obtain `PagedModel<D>`.
5. Add collection-level links if the API needs specific actions or capabilities.
6. Verify metadata, page links, filters, sorting, empty pages, and size limits.
7. Use MockMvc to verify the HAL response and navigation behavior across pages.

When `Pageable`, `Page`, `RepresentationModelAssembler`, and `PagedResourcesAssembler` collaborate in their proper roles, the controller can return a `PagedModel` that holds item data while exposing metadata and navigation links. Clients can thereby traverse the collection using server-provided links without having to implement pagination rules themselves.
