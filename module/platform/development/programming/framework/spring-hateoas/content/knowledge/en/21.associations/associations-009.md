# Avoiding Oversized Payloads

In a hypermedia-driven REST API, one resource often relates to many other resources. For example, a customer has many orders; each order has many line items; each line item references a product, pricing, inventory, and fulfillment details. If the API embeds all of those relationships into a single response, the payload can grow rapidly, serialization and transfer times increase, and clients receive large amounts of data unnecessary for the current screen.

Spring HATEOAS helps design resource boundaries with Link, EntityModel, CollectionModel, and representation models. Instead of stuffing the entire object graph into one response, the API can expose links to related resources, embed only the summary actually needed, and paginate large collections. This design lets clients discover data on demand while keeping the API contract clear.

This lesson focuses on controlling payload size when representing associations: choosing between links and embedding, designing summary DTOs, limiting relationship depth, paginating collections, avoiding direct JPA entity serialization, preventing N+1 queries, and testing response size.

## 1. Why Do Associations Cause Payloads to Grow Quickly?

An association in the domain model does not have to become a full nested object in the API response.

Suppose a customer has 40 orders, each order has 8 line items, and each line item references a product. If the customer response embeds all orders, line items, and products, the number of serialized objects can grow exponentially as relationships expand further.

Example domain structure:

~~~text
Customer
  └── Orders (40)
        └── Items (8 per order)
              └── Product
                    ├── Category
                    ├── Supplier
                    └── Inventory
~~~

If the API embeds the entire graph, a request fetching customer details can accidentally load inventory and supplier data as well. This causes several problems:

- Large responses even when the client only needs the customer's name and ID.
- Increased query time, DTO mapping, serialization, and network transfer time.
- Structural changes to one entity can affect many responses.
- Bidirectional relationships can cause reference cycles during serialization.
- The ORM can trigger lazy association loading during serialization, causing many queries.
- Clients become coupled to a deep response structure that is difficult to evolve.

Payload size is not just byte count. It also impacts query count, CPU cost, memory, latency, and coupling between resources.

## 2. Choosing Links or Embedding Data?

An association can be represented with a link to a separate resource or with embedded data inside the current response. The two solve different needs.

| Criterion | Link to related resource | Embedded data |
|---|---|---|
| Current response | Smaller | Larger |
| Client request count | May require follow-up requests | Usually fewer requests |
| Related data | Loaded when the client needs it | Sent immediately |
| Resource lifecycle | Independent | Tied to the containing response |
| Data freshness | Client fetches latest version via link | Data may become stale relative to current response |
| Best suited for | Large resources, independently changing, rarely needed | Small data, frequently needed alongside the primary resource |

Example customer response containing only basic details and a link to orders:

~~~json
{
  "id": "CUS-7",
  "name": "Nguyen An",
  "status": "ACTIVE",
  "_links": {
    "self": {
      "href": "/customers/CUS-7"
    },
    "orders": {
      "href": "/customers/CUS-7/orders"
    }
  }
}
~~~

Clients can follow the orders relation when they need to view orders. If the UI only displays the customer's name, the client does not have to download the list of orders and all line items.

If clients frequently need a few related fields for immediate display, you can embed a summary DTO:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "total": 125000,
  "customer": {
    "id": "CUS-7",
    "name": "Nguyen An"
  },
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "customer": {
      "href": "/customers/CUS-7"
    }
  }
}
~~~

In this example, customer is just a summary. The customer link still points to the full customer resource. Clients can use the summary data for immediate display or follow the link for details.

You do not need to pick a single approach for every association. One representation can embed small data while still providing a link to the full resource.

## 3. Links in Spring HATEOAS Do Not Automatically Load Target Resources

An important point in hypermedia design: adding a Link to an EntityModel does not cause Spring HATEOAS to query or embed the target resource's contents.

Example:

~~~java
EntityModel<CustomerRepresentation> model =
    EntityModel.of(
        customerRepresentation,
        linkTo(methodOn(CustomerController.class).one(customerId))
            .withSelfRel(),
        linkTo(methodOn(CustomerOrderController.class).all(customerId))
            .withRel("orders")
    );
~~~

The model contains only customerRepresentation data and links. The client decides whether to follow the orders relation.

This establishes a clear boundary between the customer resource and the order collection. The orders endpoint can have its own filters, pagination, access control, and caching. Changing how orders are represented does not force the customer response to change.

Links do not reduce total data transferred if a client still proceeds to call every endpoint sequentially. They enable on-demand loading, avoid sending unnecessary data in every response, and let clients stop at the level of detail they need.

## 4. Creating Summary DTOs Instead of Serializing Full Entities

One of the most effective ways to bound payloads is defining use-case-specific representation DTOs.

For example, an order entity might contain multiple relationships:

~~~java
@Entity
public class Order {

    @Id
    private UUID id;

    private String status;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items;

    // Other fields and relationships
}
~~~

Do not return Order directly from the controller just because the serializer can convert it to JSON. The entity is the persistence model, whereas the response is the API's public contract.

Create a summary DTO:

~~~java
public record OrderSummary(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

And a line-item summary DTO:

~~~java
public record OrderItemSummary(
    UUID id,
    String productName,
    int quantity,
    BigDecimal lineTotal
) {}
~~~

An order representation can include a few core fields and a link to items:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total,
    String customerName
) {}
~~~

The assembler maps the source to a DTO and adds links:

~~~java
@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        var body = new OrderRepresentation(
            order.getId(),
            order.getStatus(),
            order.getTotal(),
            order.getCustomer().getName()
        );

        return EntityModel.of(
            body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel(),
            linkTo(methodOn(OrderItemController.class).all(order.getId()))
                .withRel("items")
        );
    }
}
~~~

The example above assumes the customer's name was already loaded in the query or is present in the persistence context. If customer is a lazy association, accessing getCustomer().getName() can trigger an extra query. DTOs restrict response fields but do not automatically solve fetch strategies; queries must be designed appropriately.

## 5. Splitting Large Collections into Separate Endpoints

For one-to-many relationships, it is usually best to create a dedicated endpoint for the child collection instead of embedding everything in the parent resource.

Examples:

- GET /customers/{id}: basic customer information.
- GET /customers/{id}/orders: the customer's collection of orders.
- GET /orders/{id}: details of a single order.
- GET /orders/{id}/items: the order's collection of line items.
- GET /products/{id}: product details.

Customer representation:

~~~java
public EntityModel<CustomerRepresentation> toModel(Customer customer) {
    var body = new CustomerRepresentation(
        customer.getId(),
        customer.getName(),
        customer.getStatus()
    );

    return EntityModel.of(
        body,
        linkTo(methodOn(CustomerController.class).one(customer.getId()))
            .withSelfRel(),
        linkTo(methodOn(CustomerOrderController.class)
            .all(customer.getId()))
            .withRel("orders")
    );
}
~~~

The collection endpoint can return CollectionModel:

~~~java
@GetMapping("/customers/{customerId}/orders")
public CollectionModel<EntityModel<OrderSummary>> all(
        @PathVariable UUID customerId) {

    List<OrderSummary> orders =
        service.findSummariesByCustomerId(customerId);

    return assembler.toCollectionModel(orders)
        .add(linkTo(methodOn(CustomerOrderController.class)
            .all(customerId))
            .withSelfRel());
}
~~~

If the collection can grow large, do not return the entire list. Use pagination or cursors to cap the number of items per response. CollectionModel represents a collection; when pagination metadata is needed, use PagedModel or the appropriate Spring Data pagination support.

## 6. Paginating to Limit Collection Size

A collection endpoint should cap the number of elements. If the API returns thousands of orders in one response, the payload remains large even when each order only has a few fields.

Spring Data supports Pageable and Page. Spring HATEOAS can turn Page into PagedModel with metadata and navigation links.

Example controller using PagedResourcesAssembler:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;

@RestController
public class CustomerOrderController {

    private final OrderService service;
    private final RepresentationModelAssembler<
        OrderSummary, EntityModel<OrderSummary>> orderSummaryAssembler;

    public CustomerOrderController(
            OrderService service,
            RepresentationModelAssembler<
                OrderSummary, EntityModel<OrderSummary>> orderSummaryAssembler) {
        this.service = service;
        this.orderSummaryAssembler = orderSummaryAssembler;
    }

@GetMapping("/customers/{customerId}/orders")
public PagedModel<EntityModel<OrderSummary>> all(
        @PathVariable UUID customerId,
        Pageable pageable,
        PagedResourcesAssembler<OrderSummary> pagedAssembler) {

    Page<OrderSummary> page =
        service.findOrderSummaries(customerId, pageable);

    return pagedAssembler.toModel(page, orderSummaryAssembler);
}
}
~~~

The assembler converts an OrderSummary into an EntityModel<OrderSummary>, adding a self link and required relations. PagedResourcesAssembler creates a PagedModel containing page metadata and navigation links such as first, prev, self, next, and last according to pagination state.

Clients follow the next or prev links published by the server instead of constructing query strings themselves. That allows the server to switch pagination from page/size to cursor-based while preserving navigation semantics if the contract is designed accordingly.

Always enforce a server-side maximum page size. If a client sends a huge size, the server can clamp it to the allowed maximum. Exposing a Pageable parameter without a cap can still let clients request an oversized response.

For continuously changing data or very large tables, cursor pagination can be more stable and efficient than offset pagination. The API can expose a next link containing a cursor for the client to continue querying.

## 7. Using Projections to Query Only Required Fields

Summary DTOs only reduce payload if the query layer also avoids loading unnecessary data. If the repository loads an entire entity graph and the assembler uses only three fields, the database and ORM still do extra work.

Spring Data JPA supports projections to query a subset of fields. Interface projection example:

~~~java
public interface OrderSummaryView {
    UUID getId();
    String getStatus();
    BigDecimal getTotal();
}
~~~

Repository:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, UUID> {

    Page<OrderSummaryView> findByCustomer_Id(
        UUID customerId,
        Pageable pageable
    );
}
~~~

The service can convert the projection into an API DTO or pass the projection directly as the source for the assembler:

~~~java
public record OrderSummary(
    UUID id,
    String status,
    BigDecimal total
) {
    static OrderSummary from(OrderSummaryView view) {
        return new OrderSummary(
            view.getId(),
            view.getStatus(),
            view.getTotal()
        );
    }
}
~~~

Another option is class-based projections or constructor expressions in JPQL when selecting fields across multiple tables. Choose projections based on your actual queries and use cases.

Projections provide two distinct benefits:

- Fewer columns loaded from the database.
- A tailored data source for compact responses.

They do not automatically create Links or hypermedia representations. Assemblers can still take projection DTOs as input to add self, customer, items, or other required links.

## 8. Avoiding N+1 and Lazy Loading When Building Representations

A small payload does not guarantee few queries. For example, an endpoint returns 50 orders; the assembler calls getCustomer().getName() for each order. If customer is not already loaded, the ORM may issue an extra query for every order.

This is the N+1 problem: one query to fetch the list, followed by many individual queries to load each element's relationship.

Ways to address it:

- Use projections that pre-fetch all fields needed for the summary.
- Use selective fetch joins when an endpoint truly needs the relationship.
- Use EntityGraph when you need to specify which associations to load for a use case.
- Use batch fetching when appropriate for the ORM and dataset size.
- Avoid accessing lazy relationships arbitrarily inside serializers or processors.
- Measure query counts in integration tests or observability tools.

JPQL constructor projection example:

~~~java
@Query("""
    select new com.example.api.OrderSummary(
        o.id,
        o.status,
        o.total
    )
    from Order o
    where o.customer.id = :customerId
    """)
Page<OrderSummary> findSummaries(
    UUID customerId,
    Pageable pageable
);
~~~

The package name and field types in the constructor expression must match the actual DTO class. This query fetches only the fields declared in OrderSummary; it does not load each order's full items collection or products.

Fetch joins must also be used carefully with pagination. Joining a one-to-many collection can duplicate result rows and break or inflate pagination cost. For large collections, it is usually better to paginate the parent resource first and load related data with a separate strategy.

## 9. Controlling Representation Depth

A nested payload can start from one small relationship and expand into many layers:

~~~text
Order
  └── Customer
        └── Orders
              └── Items
                    └── Product
                          └── Supplier
~~~

If every layer continues embedding the next relationship in full, responses bloat quickly and can introduce cycles.

A useful rule is to explicitly define embedding depth per endpoint:

- Root layer: the primary data the endpoint represents.
- First nested layer: embed only a small summary if clients routinely need it.
- Deeper layers: provide links to separate resources.
- Unbounded collections: split into dedicated endpoints and paginate.

For example, OrderRepresentation can embed CustomerSummary, but not the full Customer with all Orders. Order has an items link; each item has a product link. When a client needs product details, it follows the product link.

Do not impose one global embedding rule across all entities. Appropriate depth depends on the endpoint's use case and the data clients genuinely need.

## 10. Avoiding Reference Cycles When Serializing Associations

JPA entities often have bidirectional relationships:

~~~java
@Entity
class Customer {

    @OneToMany(mappedBy = "customer")
    private List<Order> orders;
}

@Entity
class Order {

    @ManyToOne
    private Customer customer;
}
~~~

If serialized directly, Customer has orders, each Order has customer, which in turn has orders. Depending on serializer and annotations, the result can be infinite recursion, serialization failures, or excessively deep JSON.

Do not rely on serializer annotations to turn an entity graph into a long-term API contract. A more stable approach uses distinct DTOs for each direction:

~~~java
public record CustomerSummary(
    UUID id,
    String name
) {}

public record OrderRepresentation(
    UUID id,
    String status,
    CustomerSummary customer
) {}
~~~

CustomerSummary does not contain a list of orders. The customer link in OrderModel leads to the full customer resource. Separating DTOs proactively controls depth and prevents reference cycles.

## 11. Designing Selective Embedding

Some clients may need extra data in specific scenarios. You can design query parameters like include or expand so clients request optional embedded sections.

Custom contract example:

~~~text
GET /orders/ORD-42
GET /orders/ORD-42?include=customer
GET /orders/ORD-42?include=customer,items
~~~

This is an application-designed API convention; Spring HATEOAS does not automatically provide include or expand parameters across endpoints.

If supporting include, define:

- Which relations are allowed to be embedded.
- Maximum nesting depth.
- Maximum number of elements per embedded collection.
- Access permissions for each relation.
- Behavior when a client requests an unsupported relation.
- How links are represented when a relation is not embedded.
- How total response size is bounded.

For example, a client might request customer summary, yet not be allowed to request the entire transaction history and all file attachments in the same response. The server must validate the supported include whitelist and reject or ignore invalid parameters according to the published contract.

Even when embedding data, keep links to the full resources. Links allow clients to navigate to the canonical source and fetch fresh data when needed.

## 12. Keeping Relations Stable When Changing Embedding Strategy

Clients should look up related resources by relation rather than depending on fixed JSON field positions or hand-crafted URL patterns.

Example initial response with links only:

~~~json
{
  "id": "ORD-42",
  "_links": {
    "customer": {
      "href": "/customers/CUS-7"
    }
  }
}
~~~

Later the API may add customer summary to the payload:

~~~json
{
  "id": "ORD-42",
  "customer": {
    "id": "CUS-7",
    "name": "Nguyen An"
  },
  "_links": {
    "customer": {
      "href": "/customers/CUS-7"
    }
  }
}
~~~

The customer relation still points to the same related resource. Existing clients can continue following the link; newer clients can take advantage of the summary if the contract permits.

When transitioning from link-only to embedded representation or vice versa, evaluate client compatibility. Do not remove the link just because data is embedded; clients may still need the canonical URI to fetch the full version or perform operations on the resource.

## 13. Setting Payload Budgets by Use Case

No single byte threshold fits every endpoint. A mobile summary endpoint may need to be tiny; an export endpoint may be designed to return large datasets via streaming or file download.

Set budgets by use case:

| Endpoint type | Strategy |
|---|---|
| Resource detail | Focused DTO, links to large associations |
| Resource list | Summary DTOs and bounded page size |
| Dashboard | Projections fetching only displayed fields |
| Details with relationships | Selective embedding, bounded depth |
| Transaction history | Dedicated collection, pagination or cursor |
| Export | Separate endpoint, streaming or asynchronous job |

Size should be measured at multiple layers:

- Field count and element count in the representation.
- Uncompressed JSON response bytes.
- Compressed bytes transferred over the network.
- Query and serialization duration.
- Number of database queries issued.
- Memory allocated to build the response.

Gzip or Brotli compression reduces bytes on the wire, yet does not solve loading too many entities, running too many queries, or serializing a massive object graph on the server. Payload optimization should start with representation and query design.

## 14. Testing Payloads and Associations with MockMvc

Integration tests should confirm that responses contain only needed data and include links to large associations.

~~~java
mockMvc.perform(get("/customers/{id}", customerId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(customerId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._embedded.orders").doesNotExist());
~~~

This test verifies that the customer endpoint provides the orders link without embedding the entire orders collection. If the contract includes a customer summary inside the order response, assert the exact published fields:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.customer.id").exists())
    .andExpect(jsonPath("$.customer.name").exists())
    .andExpect(jsonPath("$.customer.address").doesNotExist())
    .andExpect(jsonPath("$._links.customer.href").exists());
~~~

Checking that fields are absent helps prevent accidentally exposing extra relationships or sensitive fields when entities evolve.

## 15. Setting a Response Size Budget

If payload size is a critical performance requirement, you can measure response bytes in integration tests:

~~~java
MvcResult result = mockMvc.perform(
        get("/customers/{id}", customerId)
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andReturn();

int responseBytes =
    result.getResponse().getContentAsByteArray().length;

assertThat(responseBytes)
    .isLessThanOrEqualTo(16 * 1024);
~~~

The 16 KiB threshold is only an example. Set limits based on real data, client requirements, and endpoint performance targets. If responses include environment-dependent absolute URIs, timestamps, or dynamic fields, normalize test data or choose a threshold with reasonable headroom.

A size test does not replace structural testing. A payload might be small yet missing required links; conversely, a response might exceed the budget due to unrealistic test fixtures. Combine checks for:

- Required relations are present.
- Large collections are not accidentally embedded.
- DTOs contain no out-of-contract fields.
- Items per page do not exceed the limit.
- Byte size stays within the agreed budget.

## 16. Common Pitfalls When Handling Associations

| Pitfall | Consequence | Fix |
|---|---|---|
| Embedding entire one-to-many relationships | Response grows with element count | Split into collection endpoint and paginate |
| Returning JPA entities directly | Exposes persistence fields, triggers lazy loading and reference cycles | Use DTOs/representations |
| Limiting DTO fields while still loading full entity graph | Database and ORM still waste resources | Use projections or selective queries |
| Using links for every relationship even when clients always need summaries | Clients issue unnecessary extra requests | Embed small summary DTOs when justified |
| Omitting links when embedding summaries | Clients struggle to fetch full resources or navigate | Keep relation link to canonical resource |
| Allowing unbounded include parameters | Clients can request massive data graphs | Whitelist relations, limit depth and item counts |
| Carelessly fetch-joining collections with pagination | Duplicate rows or broken pagination | Paginate parent resource, load relationships separately |
| Relying solely on response compression | Reduces wire bytes but not query/serialization cost | Optimize representations, queries, and element counts |
| Not testing payload size | Entity changes silently bloat responses | Assert fields, relations, page sizes, and byte budgets |

## 17. Lightweight Association Design Workflow

When designing a response with multiple relationships, follow these steps:

1. Identify the endpoint's use case and which fields clients genuinely need immediately.
2. Choose links for large resources or those with independent lifecycles.
3. Embed small summary DTOs only when related data is routinely needed with the response.
4. Separate one-to-many collections into dedicated endpoints.
5. Paginate or use cursors for collections that can grow unbounded.
6. Use projections or selective queries to avoid loading unnecessary entity graphs.
7. Keep embedding depth bounded and avoid reference cycles.
8. If offering include/expand, define a whitelist, depth limit, permissions, and item cap.
9. Keep relations stable and link to canonical resources.
10. Test hypermedia structure, item counts, query counts, and byte budgets.

A compact payload does not mean the API lacks discoverability. With Spring HATEOAS, responses can carry core data, just-enough summaries, and links to large associations. Clients follow links when they need details; the server controls item counts, depth, and exposed fields. Combining representation DTOs, assemblers, projections, and pagination keeps responses lean, reduces query overhead, and allows each resource to evolve independently.

## References

- [Spring HATEOAS Reference Documentation – Representation Models and HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [EntityModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [CollectionModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [PagedModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring Data JPA Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [Spring Data Web Support and Pagination](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html)
