# Adding Collection Models

After defining the Order resource and collection URI, the next step is to return a representation that describes both the list and its navigation links. A `List<Order>` only contains data; clients do not know the URI of each order, the current collection, or how to move to the next page unless the server exposes that information. Spring HATEOAS provides CollectionModel to represent a group of resources alongside collection-level hypermedia links.

In this hands-on exercise, you will build the `GET /api/orders` endpoint. Each order in the collection has a self link, the collection has a self link that preserves filters, and the response has a stable embedded relation. Afterward, you will extend the endpoint to paginate using PagedModel and PagedResourcesAssembler so you do not load all data when collections grow large.

## Goals and Deliverables

Complete this lesson when the API can:

- Return a collection resource as HAL JSON.
- Place items inside `_embedded.orders`.
- Provide a self link for each order.
- Provide a self link for the collection and preserve active filters.
- Return a valid response when the collection is empty.
- Support pagination with first, prev, self, next, and last links when data is large.
- Test relations, hrefs, content type, and pagination with MockMvc.

The scope remains the order management API using Spring HATEOAS. The collection only contains orders the caller is allowed to read; the query service must apply tenant and authorization scopes before returning data. Links in the response do not replace server-side permission checks.

## Why Do We Need CollectionModel?

Suppose a controller returns `List<OrderSummary>`:

~~~java
@GetMapping("/api/orders")
List<OrderSummary> all() {
    return orderQueryService.findAll();
}
~~~

The JSON response may contain a data array, but it lacks a standard hypermedia structure for clients to discover the collection or follow individual items. Clients easily end up constructing URIs by convention like `/api/orders/{id}`. When routes change, clients must update their code even though the server could have supplied the right paths.

`CollectionModel<T>` is a RepresentationModel containing multiple elements along with collection-level links. Each element can be an `EntityModel<T>` or a dedicated model type extending RepresentationModel. Collections and items can therefore carry links at the appropriate level:

~~~text
CollectionModel<OrderModel>
  |
  +-- _links.self       -> current collection
  |
  +-- _embedded.orders
        |
        +-- OrderModel
        |     +-- _links.self -> first order
        |
        +-- OrderModel
              +-- _links.self -> second order
~~~

There is no need to add identical links to every item if a link only makes sense at the collection level. Conversely, each item's self link should live on the item's own representation.

## Preparing the Model for an Order

Suppose the query service returns a projection containing only the data needed for list display:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderSummary(
        UUID id,
        String status,
        BigDecimal total,
        Instant createdAt) {
}
~~~

Create a dedicated API model to control exposed data:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal total;
    private final Instant createdAt;

    public OrderModel(
            UUID id,
            String status,
            BigDecimal total,
            Instant createdAt) {
        this.id = id;
        this.status = status;
        this.total = total;
        this.createdAt = createdAt;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
~~~

OrderModel extends `RepresentationModel<OrderModel>` so it can carry links. The @Relation annotation specifies the relation names for items and collections when Spring HATEOAS serializes embedded resources: each item has relation order, while the collection uses relation orders. This keeps clients independent of Java class names or default serializer naming rules.

These are relation names per the API contract. If the project uses custom relation URIs/CURIEs, configure and document them consistently. This example uses the short relation orders to focus on collections.

## Creating an Assembler for Each Item

The assembler converts the projection into an OrderModel and attaches a self link. Use WebMvcLinkBuilder with methodOn to build the href from the controller mapping:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderSummary, OrderModel> {

    @Override
    public OrderModel toModel(OrderSummary order) {
        OrderModel model = new OrderModel(
                order.id(),
                order.status(),
                order.total(),
                order.createdAt());

        model.add(linkTo(methodOn(OrderController.class)
                .one(order.id())).withSelfRel());

        return model;
    }
}
~~~

The assembler is only responsible for building representations and links. Loading data, filtering by tenant, and checking whether the caller can view the order belong to the query/application service. Do not place repository queries inside toModel, because collections with many items could trigger N+1 queries.

## Creating the Collection Endpoint with CollectionModel

The query service can return a list of projections scoped by filters:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
class OrderQueryService {

    private final OrderRepository orderRepository;

    OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    List<OrderSummary> findAll(String status) {
        return orderRepository.findSummaries(status);
    }

    OrderSummary findById(UUID id) {
        return orderRepository.findSummaryById(id);
    }
}
~~~

OrderRepository.findSummaries and findSummaryById are projection methods implemented by the application. They must apply tenant/security scoping at the query or application service layer, and load only the fields needed for lists and items.

The controller converts projections into item models, then wraps them in CollectionModel:

~~~java
import java.util.List;
import java.util.UUID;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderQueryService queryService;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderQueryService queryService,
            OrderModelAssembler assembler) {
        this.queryService = queryService;
        this.assembler = assembler;
    }

    @GetMapping(
            path = "/api/orders",
            produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<OrderModel> all(
            @RequestParam(required = false) String status) {

        List<OrderModel> orders = queryService.findAll(status).stream()
                .map(assembler::toModel)
                .toList();

        Link self = linkTo(methodOn(OrderController.class)
                .all(status)).withSelfRel();

        if (orders.isEmpty()) {
            return CollectionModel.empty(OrderModel.class).add(self);
        }

        return CollectionModel.of(orders, self);
    }

    @GetMapping("/api/orders/{id}")
    OrderModel one(@PathVariable UUID id) {
        return assembler.toModel(queryService.findById(id));
    }
}
~~~

`MediaTypes.HAL_JSON_VALUE` requires the endpoint to produce HAL JSON. The application needs the HAL message converter registered by Spring HATEOAS auto-configuration; clients also need to send `Accept: application/hal+json`.

`CollectionModel.empty(OrderModel.class)` provides a fallback element type when the collection has no items. This allows the embedded collection's relation to still be resolved from the declared model type. An empty collection still has a self link so clients understand the collection resource exists and can navigate or adjust filters.

## Understanding the HAL Collection Response

With two orders, the response might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "6c4b2b1a-5f0f-4bd2-9e12-8b1b5c61a001",
        "status": "PENDING",
        "total": 1250000.00,
        "createdAt": "2026-11-26T08:30:00Z",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/6c4b2b1a-5f0f-4bd2-9e12-8b1b5c61a001"
          }
        }
      },
      {
        "id": "d62e36c1-7e84-47c0-99d2-1c99d1f04002",
        "status": "APPROVED",
        "total": 890000.00,
        "createdAt": "2026-11-25T14:10:00Z",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/d62e36c1-7e84-47c0-99d2-1c99d1f04002"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
~~~

`_embedded.orders` is the collection item relation configured by @Relation. Each order has its own self link. `_links.self` at the outer level represents the collection itself. Clients can obtain the collection from the API root, read items, and follow an item's self link to retrieve the detailed representation.

If the request uses `?status=PENDING`, the collection self link must preserve that query parameter. Do not generate a collection link pointing only to `/api/orders` if it drops the filter context the client is viewing.

## Adding Navigation Relations at the Collection Level

A collection can expose links to related collections or resources:

~~~java
Link customers = linkTo(methodOn(CustomerController.class)
        .all()).withRel("customers");

Link products = linkTo(methodOn(ProductController.class)
        .all()).withRel("products");

CollectionModel<OrderModel> collection =
        CollectionModel.of(orders, self, customers, products);
~~~

Only add relations that are genuinely useful for client flows. If a collection has many links repeated identically on every item, place them at the collection level to reduce payload size and avoid duplicating semantics. Custom relations should use stable URIs or CURIEs per API conventions.

For action links such as create, you can expose them on the collection when the caller has permission to create orders. Still, a link is only navigation metadata; the POST endpoint must still verify permissions and validate the request.

## Handling Empty Collections

A collection with no items is still a valid resource. The response should keep status 200 and the collection's self link; do not return 404 simply because no elements match a filter.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders?status=UNKNOWN"
    }
  }
}
~~~

Do not fabricate dummy items to make the serializer emit `_embedded.orders`. Use the fallback type when creating `CollectionModel.empty(OrderModel.class)`. Test empty collections specifically to ensure the API does not throw an error from failing to infer the relation.

## When Collections Grow Large: Switching to PagedModel

CollectionModel suits small lists or bounded results. Never load tens of thousands of orders into memory just to wrap them in a collection. When pagination is needed, the query service returns `Page<OrderSummary>` and Spring Data provides PagedResourcesAssembler to build `PagedModel<OrderModel>` with page metadata and navigation links.

Query service:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

@Service
class PagedOrderQueryService {

    private final OrderRepository orderRepository;

    PagedOrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    Page<OrderSummary> findAll(String status, Pageable pageable) {
        return orderRepository.findSummaries(status, pageable);
    }
}
~~~

Controller using PagedResourcesAssembler:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.data.web.PageableDefault;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@RestController
class PagedOrderController {

    private final PagedOrderQueryService pagedOrderQueryService;
    private final OrderModelAssembler assembler;

    PagedOrderController(
            PagedOrderQueryService pagedOrderQueryService,
            OrderModelAssembler assembler) {
        this.pagedOrderQueryService = pagedOrderQueryService;
        this.assembler = assembler;
    }

    @GetMapping(
            path = "/api/orders",
            produces = MediaTypes.HAL_JSON_VALUE)
    PagedModel<OrderModel> all(
            @RequestParam(required = false) String status,
            @PageableDefault(
                    size = 20,
                    sort = "createdAt",
                    direction = Sort.Direction.DESC)
            Pageable pageable,
            PagedResourcesAssembler<OrderSummary> pagedAssembler) {

        Page<OrderSummary> page =
                pagedOrderQueryService.findAll(status, pageable);
        return pagedAssembler.toModel(page, assembler);
    }
}
~~~

PagedOrderController is a variant replacing the earlier non-paginated collection handler; register only one controller handling `GET /api/orders` in the application. If switching to this version, remove the all method from OrderController while keeping the one method so the assembler can continue generating self links for each item. PagedResourcesAssembler uses page metadata to create navigation links and converts each element via OrderModelAssembler.

Spring Boot usually auto-configures Spring Data web support when the appropriate Spring Data dependency is present. In custom MVC configurations, enable @EnableSpringDataWebSupport if needed to register Pageable resolvers and assemblers. Repositories must perform pagination at the database level, not fetch the entire list and slice pages in Java.

A paginated HAL response typically includes metadata and links:

~~~json
{
  "_embedded": {
    "orders": []
  },
  "page": {
    "size": 20,
    "totalElements": 63,
    "totalPages": 4,
    "number": 1
  },
  "_links": {
    "first": {
      "href": "/api/orders?page=0&size=20"
    },
    "prev": {
      "href": "/api/orders?page=0&size=20"
    },
    "self": {
      "href": "/api/orders?page=1&size=20"
    },
    "next": {
      "href": "/api/orders?page=2&size=20"
    },
    "last": {
      "href": "/api/orders?page=3&size=20"
    }
  }
}
~~~

This is an illustrative response for the second page. Actual links must also preserve filters, sorting, and related parameters. Clients should follow the next or prev href from the response rather than incrementing page numbers and building URLs themselves.

## Preserving Filters and Sorting in Pagination Links

When the collection is filtered by status:

~~~http
GET /api/orders?status=PENDING&page=0&size=20&sort=createdAt,desc
~~~

The next link must preserve `status=PENDING` and the corresponding sort. PagedResourcesAssembler builds navigation links based on the current request; test this behavior rather than assuming it. The query service must still receive the same filter and apply it to the query.

The controller example above sets a default page of 20 items sorted descending by createdAt. You can enforce a maximum page size through Spring Data web configuration or validate `pageable.getPageSize()` at the boundary. Do not allow clients to request excessively large pages that inflate memory and query costs.

## Testing Collection Responses with MockMvc

Tests should verify media types, embedded relations, item self links, and collection self links. Example using WebMvcTest:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderCollectionTests {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderQueryService queryService;

    @Test
    void returnsEmbeddedOrdersWithLinks() throws Exception {
        UUID id = UUID.fromString(
                "6c4b2b1a-5f0f-4bd2-9e12-8b1b5c61a001");
        given(queryService.findAll("PENDING")).willReturn(List.of(
                new OrderSummary(
                        id,
                        "PENDING",
                        new BigDecimal("1250000.00"),
                        Instant.parse("2026-11-26T08:30:00Z"))));

        mockMvc.perform(get("/api/orders")
                        .param("status", "PENDING")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("status=PENDING")))
                .andExpect(jsonPath("$._embedded.orders[0].id")
                        .value(id.toString()))
                .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
                        .value(endsWith("/api/orders/" + id)));
    }
}
~~~

The test uses `@Import(OrderModelAssembler.class)` to load the real assembler into the MVC slice. If the application enables Spring Security, configure an appropriate test principal or use `@WithMockUser`; do not disable authorization in contract tests without reason.

Testing an empty collection:

~~~java
@Test
void returnsAnEmptyCollectionWithSelfLink() throws Exception {
    given(queryService.findAll("UNKNOWN")).willReturn(List.of());

    mockMvc.perform(get("/api/orders")
                    .param("status", "UNKNOWN")
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists());
}
~~~

You do not have to assert that `_embedded.orders` exists when the collection is empty; the HAL serializer may omit empty embedded sections. What must hold is a valid response, the right status, and the collection's self link remaining present.

## Testing Pagination

For the endpoint using PagedResourcesAssembler, write tests with multiple pages and assert both page metadata and navigation relations:

~~~java
mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(2))
    .andExpect(jsonPath("$.page.totalElements").value(5))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists());
~~~

The test fixture must return a `Page<OrderSummary>` with corresponding metadata and configure PagedResourcesAssembler in the application context. Add a last-page test to assert next is absent, and a middle-page test to check prev. Extract hrefs from the response and perform follow-up calls with MockMvc or an HTTP test client; verify that filters and sorting are not lost.

Do not hardcode entire hrefs if hosts, context paths, or proxy configurations may vary. Verify relation existence, parse the URI, and assert the necessary path/query semantics.

## Common Mistakes When Adding Collection Models

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Returning List instead of CollectionModel | Clients lack collection-level navigation links. | Wrap items in CollectionModel and add collection links. |
| Not attaching self links to each item | Clients must construct URIs manually to view details. | Attach self links in the item assembler. |
| Not defining the embedded relation | `_embedded` key depends on conventions or is unstable. | Use @Relation or a configured relation provider. |
| Empty collection without a fallback type | Serializer cannot determine the embedded relation. | Use `CollectionModel.empty(OrderModel.class)`. |
| Putting every link on every item | Duplicated payloads and unclear link scope. | Place collection links at the outer level. |
| Loading all data before paginating | Wastes memory and database/network resources. | Use Page and PagedResourcesAssembler. |
| Building next href by incrementing page manually | Easily loses filters/sorts and couples to URI conventions. | Follow pagination links returned by the server. |
| Not capping page size | Clients can request overly large responses. | Set default/max page sizes on the server. |
| Relying on links to protect actions | Clients can call endpoints directly. | Check authorization in the application service/controller. |
| Assembler queries repository per item | N+1 queries when building collections. | Query projections in batch and keep the assembler pure mapping. |

## Hands-on Exercise

Complete the collection for the Orders API:

1. Create OrderModel extending RepresentationModel and set the order/orders relations.
2. Create OrderModelAssembler attaching a self link to each item.
3. Create `GET /api/orders` returning `CollectionModel<OrderModel>`.
4. Add a status filter and ensure the self link preserves the filter.
5. Handle empty collections with a fallback type.
6. Use MockMvc to test HAL content type, `_embedded.orders`, and self links.
7. Extend the query to `Page<OrderSummary>` and return `PagedModel<OrderModel>`.
8. Verify next/prev links preserve filters and sorting.

## Acceptance Criteria

The collection model is ready when:

- The endpoint returns the proper HAL media type matching the advertised Accept header.
- The collection has a self link.
- Each item has a self link pointing to its canonical item URI.
- The embedded relation is stable and accurately named orders.
- Empty collections still return 200 with a self link.
- Current filters are preserved in collection links.
- Pagination uses server-generated page metadata and links.
- The query service enforces tenant/authorization scope before building the collection.
- The assembler does not query the database and contains no business transition logic.
- Tests verify item links, collection links, empty collections, and pagination behavior.

## Lesson Outcome

After this lesson, `GET /api/orders` no longer returns just a plain list of data. It returns a collection resource containing embedded order representations and links for clients to continue navigating. CollectionModel fits finite collections; PagedModel with PagedResourcesAssembler fits when pagination is needed at larger data scales.

Test the response like a client: start from the collection link, read the orders relation, follow an item's self link, and use pagination links advertised by the server. When clients can discover collections without guessing URIs, the Orders API resource model has a clear hypermedia foundation.
